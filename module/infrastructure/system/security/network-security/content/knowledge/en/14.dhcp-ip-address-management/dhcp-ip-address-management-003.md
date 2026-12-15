# Static and Dynamic Addressing: Designing, Allocating, and Securing IP Addresses

A database server typically requires a predictable address for configuring monitoring and network policies. Meanwhile, hundreds of laptops, phones, or guest devices may join and leave the network daily, making manual IP administration impractical. **Static addressing** and **dynamic addressing** are two ways to meet these needs, each with distinct trade-offs in administration, scalability, availability, and security.

In the **DHCP and IP management** chapter of the **SECURITY_NETWORK_SECURITY** module, choosing how addresses are assigned is not merely a host-configuration step. It directly impacts VLAN/subnet segmentation, firewalls and security groups, VPN access, DNS protection, device identification, IDS/IPS monitoring, and Wi-Fi/cloud network operations. Receiving a valid address **does not mean the device is authenticated**; an address change **does not mean the device changed identity**.

This lesson explains static IP assignment, DHCPv4, DHCP reservations, IPv6 SLAAC/DHCPv6, and related security issues. After studying it, you will be able to:

- Distinguish **static IP**, **dynamic IP**, **DHCP reservation**, and **cloud infrastructure-layer fixed IP**.
- Interpret address configuration, prefix/subnet, default gateway, DNS resolver, and lease parameters; understand why missing one field can break network access.
- Explain DHCPv4 DORA, lease duration, renewal, relay, and allocation across multiple VLANs.
- Differentiate manual IPv6 assignment, SLAAC, DHCPv6, Router Advertisements, and link-local addresses.
- Design a scalable IP plan/IPAM and trace addresses over time.
- Identify rogue DHCP servers, wrong-network allocations, IP conflicts, and DNS/DHCP mismatches, and apply appropriate Layer-2 defenses.
- Diagnose faults using verification tables, lease data, DHCP logs, packet captures, and route/firewall checks.

## 1. What Are Static and Dynamic Addresses?

A **static IP address** is an address configured persistently through an administrative mechanism. In the most common model, an administrator configures the address and prefix directly on an interface, along with the necessary gateway/DNS. The address persists until the configuration is modified, the interface/resource is replaced, or another infrastructure factor intervenes.

A **dynamic IP address** is an address selected/assigned via an automated mechanism—typically **DHCPv4** for IPv4, or **SLAAC/DHCPv6** for IPv6. A dynamic address may be retained across multiple connections/renewals, but should not be treated as permanent without explicit administrative guarantees.

A **DHCP reservation** is an important middle ground: the client still uses DHCP to retrieve configuration, while the server enforces a policy attempting to assign a specific address to a suitably identified client. As a result, the address remains relatively stable within the reservation scope while the delivery mechanism stays DHCP.

| Criterion | Static Configured on Host | Dynamic via DHCP | DHCP Reservation |
|---|---|---|---|
| Address source | Administered on device/OS/IaC | DHCP server selects from scope/pool per policy | DHCP server maps client identifier to expected address |
| Can the address change? | When config/resource or platform conditions change | Yes; a lease is not a permanent commitment | Usually stable while reservation and client recognition remain valid |
| Gateway/DNS | Usually configured separately or via another mechanism | Can be distributed via DHCP options | Still received via DHCP options |
| Adding hundreds of devices | Labor-intensive, prone to duplicate configs | Well suited to automation | Requires managing a reservation per device |
| Network-wide DNS/gateway change | Update each host or via configuration management | Adjust server; clients receive updates during renewal | Same as dynamic DHCP |
| Historical IP investigation | Requires maintaining a change inventory | Requires lease logs, timestamps, and client identifiers | Requires reservation records and lease/identity logs |
| Key risks | IP conflict, stale config, human error | Rogue DHCP, pool exhaustion, lease/relay faults | Client identifier changes, wrong or duplicate reservation |

There is no "absolute security" achieved merely by fixing IPs. Security depends on **who is authorized onto the network, whether addresses are verified, which traffic is permitted, and how systems are monitored**.

### 1.1. Static/Dynamic Does Not Equal Public/Private

These two axes are **independent**:

1. **Static vs. dynamic** describes how an address is allocated and how stable it is.
2. **Public vs. private** describes routing scope and Internet reachability under an addressing plan.

A laptop can receive private address `10.20.10.55` via DHCP. A server can use statically assigned private address `10.20.40.10`. A router's public address can likewise be assigned dynamically or statically by an ISP.

Having a public IP does not guarantee a host can accept connections from everywhere; ingress firewalls, NAT, routing, providers, and service configuration all apply. Conversely, a private address can be reached by external networks over VPN, peering, or private links if routing/policy permits.

### 1.2. An IP Is Not a User Identity

A machine can:

- Receive a new IP when its lease changes, when moving to another VLAN, or when switching interfaces.
- Use multiple IPv6 addresses on the same interface.
- Share a public IP with many hosts behind NAT.
- Use spoofed addresses in environments lacking anti-spoofing controls.

Therefore, **IP-based allowlists** are useful to restrict network sources, but do not replace device/user authentication, mTLS certificates, IAM, or application authorization.

## 2. What Does a Working IP Configuration Require?

For IPv4, the three common foundational elements are **address**, **subnet mask/prefix**, and **default gateway**. A DNS resolver translates domain names into addresses, but does not determine whether a host has an IP path to the destination.

Example employee network:

```text
VLAN:             10 (CORP)
Network:          10.20.10.0/24
Host IPv4:        10.20.10.55
Subnet mask:      255.255.255.0
Default gateway:  10.20.10.1
DNS resolver:     10.20.40.53
Search domain:    corp.example.test (if policy requires)
```

In this `/24` example, the first 24 bits form the network prefix, equivalent to mask `255.255.255.0`. In this typical IPv4 subnet:

- `10.20.10.0`: network address.
- `10.20.10.1`: gateway chosen by design—not a mandatory rule that gateways must always be `.1`.
- `10.20.10.55`: host address.
- `10.20.10.255`: broadcast address.

`/31`, `/32`, and several special subnet structures follow different rules, so do not mechanically apply the "subtract two addresses" rule to every prefix. What matters is following the subnet design and OS/router capabilities.

### 2.1. How Does a Host Decide Local vs. Remote?

Suppose `10.20.10.55/24` sends packets to:

| Destination | Path Selection in Typical Model |
|---|---|
| `10.20.10.80` | Within same prefix: resolve destination MAC via ARP and send inside the corresponding VLAN. |
| `10.20.40.53` | Outside prefix: route via gateway `10.20.10.1` or a more specific route. |
| `198.51.100.20` | Sent via default route if no more specific route exists. |

If an incorrect `/16` mask is configured instead of `/24`, the host may assume `10.20.40.53` is on-link and try ARPing directly, making DNS appear "broken" even though the DNS name itself has no issue. If the wrong gateway is configured, the host may communicate within its subnet but fail to reach other subnets.

**An IP address is only one piece of connectivity.** VLANs/trunks, ARP/NDP, routes, firewalls, listeners, and target services are still required.

### 2.2. What Happens When Two Devices Use the Same IP?

An **IP address conflict** occurs when two active devices in the same network domain use the same address without a valid address-sharing mechanism. ARP caches/neighbor states may fluctuate abnormally, connectivity becomes intermittent, logs misattribute assets, and services become unreachable.

Common causes:

- Assigning a static IP that overlaps the DHCP pool.
- Cloning VM configurations or images containing hardcoded IPs.
- Two DHCP servers issuing the same address due to flawed pool/failover design.
- Duplicate reservations or changed client identifiers.
- A device moving to another VLAN/subnet while retaining an old configuration.

Conflicts must be resolved at the **allocation source and inventory**, not merely by flushing ARP caches and assuming the root cause is fixed.

## 3. Choosing Static vs. Dynamic by Asset Type

It is not a universal rule that "servers must be static" or "clients must be dynamic" across all platforms. Some cloud services have **fixed private IPs managed by the control plane** while the guest OS receives configuration automatically; some server applications discover each other via DNS/service discovery and do not require hardcoded OS-level IPs.

| Asset | Commonly Suitable Approach | Rationale / Exceptions |
|---|---|---|
| Employee laptops, phones | DHCPv4; IPv6 SLAAC/DHCPv6 per network | Self-service on join/leave, roaming, receiving updated DNS/gateway. |
| Guest Wi-Fi | Dynamic, dedicated scope per VLAN/SSID | Rapid device turnover; requires lease/pool sizing matched to density. |
| Cameras, printers, IoT | DHCP reservation or static backed by IPAM | Predictable address while centrally managed; account for MAC randomization and NIC swaps. |
| DNS resolvers/DHCP servers/routers/gateways | Strictly controlled, usually fixed addresses | Must be stable for dependencies; VIP/HA may be used instead of a single IP. |
| Internal databases | Stable IP/reservation by design or platform-managed endpoint | Clients should use service names; avoid pinning an instance IP if failover occurs. |
| Pod/container workloads | Dynamic via orchestrator/CNI | Pod IPs are recyclable; use Services/DNS and identity/label-based policies. |
| Cloud VMs/ENIs | Cloud control plane manages IPs; private IP can be pinned | Distinguish resource-attached IP, guest OS DHCP, and IaC configuration. |
| WAN/ISP routers | Static or dynamic per contract and ISP capability | Site-to-site VPN, dynamic DNS, or failover impose different requirements. |

### 3.1. Practical Guideline

**Prefer dynamic assignment** when managing many endpoints, handling frequent network changes, and having no requirement to hardcode an IP on the interface. **Prefer managed address stability** (static, reservation, or virtual endpoint) when critical infrastructure genuinely depends on IP reachability. Either way, IPAM, DNS/service discovery, change tracking, and matching segmentation policies are required.

## 4. DHCPv4: How Are Dynamic Addresses Assigned?

**Dynamic Host Configuration Protocol for IPv4 (DHCPv4)** allows a client to obtain an IPv4 address and network parameters from a DHCP server or through a DHCP relay. The flow is commonly described as **DORA**: Discover → Offer → Request → Acknowledgment.

```mermaid
sequenceDiagram
    participant C as DHCP Client
    participant R as DHCP Relay (if different subnet)
    participant S as DHCP Server
    C->>R: DHCPDISCOVER
    R->>S: Forward DISCOVER (relay info)
    S-->>R: DHCPOFFER (address and options)
    R-->>C: Forward OFFER
    C->>R: DHCPREQUEST (select offer)
    R->>S: Forward REQUEST
    S-->>R: DHCPACK (confirm lease)
    R-->>C: Forward ACK
    Note over C,S: If on the same broadcast domain, client can exchange directly with server
```

### 4.1. The Four DORA Steps

1. **DHCPDISCOVER:** A client without a valid configuration may broadcast to locate a DHCP server. In typical IPv4 networks, initial packets use source IP `0.0.0.0`, destination `255.255.255.255`, UDP source port `68`, and destination port `67`.
2. **DHCPOFFER:** One or more DHCP servers may offer an address from a scope along with lease/options suitable for the client's network.
3. **DHCPREQUEST:** The client chooses an offer and signals its request for the corresponding address/server; broadcast vs. unicast depends on client state and protocol rules.
4. **DHCPACK:** The server confirms the lease and applicable parameters. In some cases, the server returns **DHCPNAK** to reject an invalid request, prompting the client to restart configuration discovery.

This is the typical initial-allocation model; **lease renewals do not always repeat the full DORA sequence**. Clients can send DHCPREQUEST directly to the issuing server or broadcast again when rebinding.

### 4.2. DHCP Options That Commonly Affect Connectivity

| DHCPv4 Option | Meaning | Example |
|---|---|---|
| `1` | Subnet Mask | `255.255.255.0` |
| `3` | Router(s) / proposed default gateway | `10.20.10.1` |
| `6` | DNS Server(s) | `10.20.40.53`, `10.20.40.54` |
| `15` | Domain Name | `corp.example.test` |
| `51` | IP Address Lease Time | `86400` seconds |
| `53` | DHCP Message Type | Discover, Offer, Request, ACK... |
| `54` | DHCP Server Identifier | Server identifier in DHCP exchange |
| `58`, `59` | Renewal (T1) and Rebinding (T2) Time | Timers related to renewal/rebind |
| `82` | Relay Agent Information (when relay/trust domain supports) | Relay path/port info to enforce allocation policy |

Values in the table are illustrative; **DHCP option 82** is not used in every network and must respect switch/relay/server trust boundaries. Many vendors also support specialized options; clients only apply them when features and configurations align.

### 4.3. Scopes, Pools, and Excluded Addresses

Suppose VLAN 10 uses `10.20.10.0/24`:

```text
Network:         10.20.10.0/24
Gateway:         10.20.10.1
Infrastructure:  10.20.10.2 - 10.20.10.30 (not dynamically assigned)
DHCP pool:       10.20.10.50 - 10.20.10.220
Reservations:    per managed list, avoiding pool overlap or per server capability
DHCP options:    router 10.20.10.1, DNS 10.20.40.53
```

Do not include statically used addresses inside the dynamic pool unless under an explicit, controlled design. When placing reservations inside a pool, duplicate-prevention behavior **depends on the DHCP server's features and configuration**; verify before deployment.

## 5. Leases: Dynamic Addresses Do Not Change on Every Access

A **DHCP lease** is the right granted by a server allowing a client to use an address for a period of time. A client may retain the same address across many renewals. Conversely, when a host switches networks, the server modifies pools, the lease expires, or the client identity changes, it may receive a new address.

### 5.1. Common Lease Lifecycle

```text
Receive DHCPACK -> use address within lease
       |
       | T1: attempt RENEW with issuing server
       v
If renewal fails and T2 is reached:
       | REBIND with reachable DHCP servers
       v
If expired without a valid lease:
       | Client stops using expired address and seeks new configuration
```

In DHCPv4, typical milestones if no override is provided are **T1 around 50%** and **T2 around 87.5%** of total lease duration. These are common protocol defaults/practices, **not mandatory constants** for every lease/client; inspect actual options and device behavior.

One-day lease example:

- Client receives `10.20.10.55` with a `24-hour` lease.
- At the appropriate T1 milestone, the client attempts renewal via DHCPREQUEST.
- If the server does not respond and T2 arrives, the client may rebind.
- If the lease expires unrenewed, the client must follow protocol state rules rather than assuming it can keep using the expired IP as valid.

### 5.2. When No DHCP Server Is Reachable

Depending on OS and configuration, a client may:

- Continue using a **still-valid** lease within permitted bounds and states.
- Retry at backoff intervals to locate a DHCP server.
- Fall back to **IPv4 link-local** in `169.254.0.0/16` per implementation capabilities, often termed APIPA in some Windows environments.
- Fail to obtain a usable IPv4 configuration, producing a "connected, no Internet" state.

IPv4 link-local is not equivalent to an enterprise subnet address. It has no normal default router for Internet communication and does not bypass DHCP failures at the gateway. **Not all clients select APIPA** after the same timeout interval.

### 5.3. Should Lease Durations Be Long or Short?

| Environment | Typical Preference | Notes |
|---|---|---|
| Stable office | Relatively long lease | Reduces renewal traffic; manage moves/device re-issuance. |
| Guest Wi-Fi or high-density events | Shorter leases to recycle IPs | Too short increases DHCP load and outage sensitivity if server fails. |
| Fixed IoT | Reservation or lease suited to device stability | Watch for MAC randomization / hardware replacement. |
| Infrastructure undergoing failover/scope change | Adjust lease according to migration plan | DNS TTL and IP lease are **two separate mechanisms**. |

Choose lease times using empirical metrics: peak concurrent clients, device turnover rate, dwell time, server capacity, failover capability, and audit goals.

## 6. DHCP Reservations Differ from Static IPs on Devices

A printer can be assigned `10.20.30.20` in two ways:

**Option A — Static on the printer:**

```text
IP             10.20.30.20/24
Gateway        10.20.30.1
DNS            10.20.40.53
Address mode   Manual/static
```

**Option B — Reservation on the DHCP server:**

```text
Client identifier / MAC per supported identification method
       -> Reserved IPv4 10.20.30.20
Client mode: DHCP
       -> DHCPACK returns IP and appropriate options
```

With a reservation, changing DNS/gateway on the DHCP server propagates to the client during subsequent configurations/renewals per the DHCP workflow, reducing stale per-device settings. However, if the client changes MAC, enables **MAC randomization**, replaces its NIC, clones a VM, or alters its client identifier, the server may treat it as a different client.

**Never treat a MAC address as cryptographic or security proof of identity.** MACs can change or be spoofed. If IP-allocation policy relies on MACs, pair it with 802.1X/NAC, port controls, inventory, and appropriate anti-spoofing measures.

### 6.1. A Reservation Is Not Network Authorization

A router rule permitting only `10.20.30.20` into a management server can be undermined if IP/MAC bindings are not enforced or the endpoint is compromised. IP reservations aid operational stability, but do not replace host firewalls, TLS/mTLS, accounts, and application roles.

### 6.2. Centrally Managed IP Changes

When moving a printer to a new VLAN, inspect all of the following together:

1. DHCP scope and reservation in the new VLAN.
2. Correct switch port/SSID VLAN, trunking, and DHCP relay.
3. Default gateway, subnet mask, and DNS received by the client.
4. DNS `A`/`PTR` records, print servers, monitoring, and firewall allowlists that may still reference the old IP.
5. IPAM/history, old leases, and the possibility that the old IP is re-allocated to another device.

A "forgotten" fixed IP in a firewall rule can create hard-to-spot gaps after an asset moves.

## 7. Configuring Static IPs: Setup and Verification

For systems requiring static IPs, **do not enter just the IP address**. Administrators must ensure the address/prefix/gateway/DNS match the design, do not overlap the DHCP pool or other devices, and are recorded in IPAM.

### 7.1. Descriptive Linux Configuration Example Using Netplan

The following YAML is **illustrative only** for a system running Netplan and a compatible renderer. Verify the interface name `enp1s0` on the actual machine; do not apply directly to production without an out-of-band management channel and rollback plan.

```yaml
network:
  version: 2
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 10.20.40.20/24
      routes:
        - to: default
          via: 10.20.40.1
      nameservers:
        addresses:
          - 10.20.40.53
          - 10.20.40.54
        search:
          - corp.example.test
```

Notes:

- Not all Linux distributions use Netplan; some use NetworkManager, systemd-networkd, ifupdown, or other mechanisms.
- `dhcp4: false` only disables DHCPv4 for this interface in this example; IPv6 operates independently and may continue accepting RA/SLAAC if unconfigured.
- All IPs/gateways/DNS here are hypothetical examples and must be replaced with an approved network plan.
- In practice, use the syntax-validation and safe-rollback mechanisms of your network management tool.

### 7.2. Safe Read-Only Observation Commands on Linux

```bash
# List interfaces and addresses.
ip -br address

# Active routes and default gateway used by the OS.
ip route
ip -6 route

# IPv4 ARP and IPv6 Neighbor Discovery cache.
ip neigh show

# Resolver config as seen in the current environment.
cat /etc/resolv.conf

# If systemd-resolved is present.
resolvectl status

# On hosts running NetworkManager.
nmcli device show
```

A single inspection command may not show the complete picture. For example, `/etc/resolv.conf` may point to a local stub resolver while actual upstream servers reside in `systemd-resolved` or another service's config.

### 7.3. Windows: Reading Addresses, DHCP, and Gateways

```powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
Get-DnsClientServerAddress
ipconfig /all
```

In `ipconfig /all`, verify which adapter is active, `DHCP Enabled`, `IPv4 Address`, subnet mask, default gateway, DHCP server, lease obtained/expires, and DNS servers where populated. Machines with VPNs or virtual adapters have multiple interfaces; avoid reading the IP of an interface unrelated to the path under investigation.

## 8. DHCP Relay: Assigning Dynamic IPs Across Multiple VLANs/Subnets

An initial DHCPv4 Discover normally broadcasts within the local subnet. **Routers do not forward Layer-2 broadcasts like ordinary IP packets**. When the DHCP server resides on a different subnet, a **DHCP relay** can be configured on a router, Layer-3 switch, firewall, or supporting appliance.

```text
VLAN 10: 10.20.10.0/24
  Laptop -- switch -- gateway/relay 10.20.10.1
                                    |
                              IP routing/policy
                                    |
                          DHCP server 10.20.40.5

VLAN 20: 10.20.20.0/24
  Guest ---- switch -- gateway/relay 10.20.20.1
                                    |
                              IP routing/policy
                                    |
                          DHCP server 10.20.40.5
```

The relay forwards messages between client and server, supplying information about the **client's source network** so the server can select the proper scope. In DHCPv4, the `giaddr` (gateway IP address) field indicates the network/interface for the server's reply. Advanced deployments may use Option 82.

### 8.1. Why Might a Client Receive the Wrong IP Even When the Scope Is Correct?

Possibilities include:

- The client is actually connected to a **different VLAN** than intended.
- The relay/SVI is configured on the wrong interface or with wrong forwarding details.
- The DHCP server selects the wrong scope based on relay/policy conditions.
- A **rogue DHCP server** exists on the same broadcast domain.
- A DHCP reservation or client identifier produces an unexpected assignment.

To resolve, confirm the **client's true VLAN, Discover/Offer seen on both ends, server identifier, and selected scope** before editing configurations.

### 8.2. Firewalls for DHCP Relay

Relayed DHCP traffic can have different source/destination characteristics than initial broadcast packets. Policies must permit exact traffic **between the relay and server** using the protocol, ports, and paths actually used by the devices. Never open UDP `67/68` from all sources to the entire network just to fix timeouts.

In particular, clients in VLAN 20 (guest) do not need direct access to the server subnet beyond approved services merely because the centralized DHCP server sits in VLAN 40. Relays and firewalls must preserve security boundaries.

## 9. IPv6: Static, SLAAC, and DHCPv6

IPv6 supports more ways of forming addresses than IPv4's "DHCP or manual entry" model. A single interface can hold a **link-local address**, one or more global/ULA addresses, temporary privacy addresses, and addresses assigned by DHCPv6/SLAAC simultaneously.

### 9.1. Link-Local IPv6 and Neighbor Discovery

IPv6 link-local addresses in `fe80::/10` are used for on-link communication and foundational functions such as Neighbor Discovery. They are **not forwarded by routers across links like global addresses**. A link-local IPv6 address exists even when a host has no global IPv6 address for reaching external networks.

IPv6 uses **ICMPv6 Neighbor Discovery (NDP)** for many functions that IPv4 handles with ARP and separate protocols. Blocking all ICMPv6 is a common mistake that breaks Neighbor Solicitation/Advertisement, Router Advertisements, and Path MTU Discovery.

### 9.2. SLAAC and Router Advertisements

**Stateless Address Autoconfiguration (SLAAC)** allows hosts to generate IPv6 addresses from prefixes and parameters received in **Router Advertisements (RA)** combined with an OS-supported interface-identifier mechanism. RAs also supply default router information, and DNS attributes can be advertised via RA options when supported.

```text
IPv6 Router
   |
   |  Router Advertisement:
   |  Prefix = 2001:db8:20:10::/64
   |  Default router lifetime and appropriate flags
   v
Host:
   Link-local:  fe80::.../64 (on-link)
   Global:      2001:db8:20:10::<interface-id>
   Default router learned via RA if validly configured/received
```

The `2001:db8::/32` prefix here is strictly for documentation. Hosts may generate **stable privacy** or **temporary IPv6 addresses** rather than defaulting to MAC-derived EUI-64. Rotating temporary IPv6 addresses is a privacy feature, not necessarily an indicator of attack.

### 9.3. Stateful and Stateless DHCPv6

**DHCPv6** uses different mechanisms and message types from DHCPv4; it does not mirror DORA identically. Typical exchanges include `SOLICIT`, `ADVERTISE`, `REQUEST`, `REPLY`, or rapid-commit flows where supported.

Two common usage models:

- **Stateful DHCPv6:** DHCPv6 assigns IPv6 addresses and/or other information via the appropriate exchange.
- **Stateless DHCPv6:** hosts self-form addresses via SLAAC while obtaining supplemental parameters, such as DNS resolvers, via DHCPv6.

**Key distinction:** IPv6 default routers are normally learned through **Router Advertisements**, not through DHCPv6 akin to DHCPv4's router option. The `M` and `O` flags in RAs guide hosts on using DHCPv6, but exact behavior varies by OS and policy; do not treat them as guaranteed switches forcing identical configuration across every client.

| Mechanism | Address | Default Gateway | DNS and Supplemental Config |
|---|---|---|---|
| IPv6 static | Manual/management system config | Manual route or learned via RA per design | Configured separately or via another mechanism |
| SLAAC | Host generates address from prefix/RA | RA | RA RDNSS or another source if supported |
| Stateful DHCPv6 | Server assigns IPv6 and requested info | Typically still from RA | Appropriate DHCPv6 options |
| SLAAC + stateless DHCPv6 | SLAAC creates address | RA | DHCPv6 provides parameters such as DNS |

DHCPv6 typically uses **UDP 546 on the client** and **UDP 547 on the server/relay** alongside corresponding multicast/relay mechanisms; do not assume IPv4-style broadcast exists in IPv6.

### 9.4. Duplicate Address Detection and Limitations

IPv6 uses **Duplicate Address Detection (DAD)** to check whether a candidate address is already in use on the link per protocol rules. However, DAD is not a device authentication system; a host can still receive spoofed RA or NDP messages on a Layer-2 segment lacking defenses.

RA Guard, DHCPv6 Guard, and switch controls help mitigate certain threats, but must be configured with attention to IPv6 extension headers and platform specifics rather than treated as standalone defenses.

## 10. IP Address Management (IPAM): Managing the Full Address Lifecycle

**IPAM** is the set of processes/tools for managing address space, subnets, allocations, reservations, usage state, asset linkages, and change history. A spreadsheet saying "this IP belongs to machine A" becomes inadequate when networks use DHCP, NAT, IPv6 privacy addresses, and dynamically created/destroyed cloud workloads.

### 10.1. Minimum IPAM Data

| Field | Example | Purpose |
|---|---|---|
| Network/prefix | `10.20.10.0/24` | Avoid overlaps; support routing/ACLs and capacity planning. |
| VLAN/VRF/VPC/zone | `VLAN10-CORP` | Identify which network boundary the address belongs to. |
| Allocation type | `static`, `dynamic`, `reservation`, `cloud-managed` | Identify issuing authority and lifecycle. |
| IP/lease interval | `10.20.10.55`, lease window | Know who held the IP at a **specific point in time**. |
| Owner/asset ID | `laptop-asset-042` | Trace device and responsible party. |
| Client ID/MAC/DUID (as needed) | Access-controlled value | Correlate DHCP and handle identifier changes. |
| Gateway/DNS/scope | `10.20.10.1`, `10.20.40.53` | Diagnose configuration errors. |
| Lifecycle | `reserved`, `assigned`, `available`, `retired` | Prevent reuse prior to valid reclamation/decision. |
| Change history | Who/what/when/ticket | Auditing, rollback, and configuration governance. |

Depending on privacy requirements, not every identifier field should be stored indefinitely. Restrict read access to MAC/user/IP histories according to organizational data policy.

### 10.2. Why Timestamped Lease Logs Matter

A firewall log at `09:30` records source `10.20.20.88`. If a dynamic DHCP pool reuses addresses, by `17:00` that IP may belong to another device. Investigating the event requires checking:

1. Timestamps with timezones and clock skew accounted for.
2. The DHCP lease **at the time of the event**, not just the current lease.
3. VLAN/SSID, switch port or AP, and NAC/VPN records.
4. NAT translation logs if only a public IP/port is logged.
5. User/device identity from authoritative sources.

**Never attribute a user solely from a current IP.** NAT, IP reuse, randomized MACs, and shared devices can all invalidate naive attribution.

### 10.3. Pool Capacity Planning

If a guest VLAN has a 180-address pool while 250 devices may connect concurrently, DHCP exhaustion is a design flaw. Track:

- Peak concurrent devices, not merely registered device count.
- Unexpired leases, reservations, excluded addresses, and headroom.
- Guest arrival/departure churn, lease duration, and MAC randomization.
- Feasibility of adding subnets or re-architecting VLANs/subnets and client impact.

**Shortening leases** helps recycle IPs once guests leave, but does not create additional addresses for devices active at the same time. If concurrent demand exceeds capacity, redesign the prefix/pool or segmentation.

## 11. DHCP, DNS, and Firewalls Must Remain Consistent

### 11.1. Correct Address Assigned but Wrong DNS

A client might receive:

```text
IP:       10.20.10.55/24
Gateway:  10.20.10.1
DNS:      192.0.2.53   (illustrative address only; unreachable in this lab)
```

The machine can ping the gateway or connect by IP, yet cannot resolve service names. The cause lies in the **DHCP DNS option**, routing/firewall paths to the resolver, or resolver settings—not necessarily "no Internet."

When switching networks or connecting to a VPN, split DNS and search domains can change; verify which effective resolver the application actually queries.

### 11.2. DHCP and Dynamic DNS (DDNS)

In some networks, the DHCP server or client updates DNS records per policy, for example:

```text
host-042.corp.example.test  ->  10.20.10.55
```

**DDNS** helps keep hostnames stable while IPs change. However, record updates must be authenticated/authorized, restricted by zone, and monitored for stale entries. Untrusted clients must not be permitted to arbitrarily overwrite hostnames of critical machines.

DNS TTL and DHCP lease duration serve different purposes; lowering DNS TTL does not force DHCP renewal, and obtaining a new lease does not guarantee the DNS record has updated.

### 11.3. IP-Based Firewall Policies and Address Reuse

A rule `10.20.10.55 → database:5432 ALLOW` can inadvertently grant access to another device if the IP is later reassigned dynamically. For sensitive environments:

- Prefer policies based on **identity/workload security groups** where supported by the platform.
- Restrict sources to the appropriate subnet/segment and enforce application authentication.
- Monitor IPAM/leases and update policies when assets change.
- Do not treat DHCP reservations as an anti-spoofing control.

## 12. Security Risks in Automated Address Allocation

### 12.1. Rogue DHCP Server

An unauthorized device can send DHCPOFFER on the same broadcast domain, causing clients to adopt rogue settings such as an attacker-controlled gateway or DNS resolver. Consequences include outages, altered traffic paths, or opportunities for traffic interception/redirection.

**Mitigations:** DHCP snooping, trusted port controls, 802.1X/NAC, guest/IoT segmentation, monitoring anomalous DHCPOFFERs, and protecting switch/AP admin privileges. Do not rely solely on the server name self-reported in packets.

### 12.2. DHCP Starvation and Pool Exhaustion

A high volume of address requests or spoofed client identifiers can deplete a pool, preventing legitimate devices from obtaining IPs. Yet **pool exhaustion can also be an operational incident** caused by guest spikes, wrong reservations, or overly long leases.

Mitigations include port security/rate limiting per switch capability, DHCP snooping, network admission control, utilization monitoring, and capacity planning. Investigations must separate attack traffic from legitimate demand peaks.

### 12.3. DHCP Snooping and Trust Boundaries

**DHCP snooping** on supporting switches designates:

- **Untrusted ports:** typically client-facing ports, restricting or dropping unexpected DHCP server messages.
- **Trusted ports:** typically uplinks toward authorized DHCP servers/relays, permitted to forward DHCP server messages.

The switch can construct a **binding table** mapping IP–MAC–port–VLAN–lease. This table supports features such as Dynamic ARP Inspection (DAI) or IP Source Guard where supported.

**Misconfiguring trusted ports** can break DHCP or allow rogue servers to send offers. Never mark all ports trusted simply to "fix" network outages. Across trunks, relays, and complex topologies, verify exact platform behavior.

### 12.4. ARP Spoofing, IP Spoofing, and Statically Configured Devices

DHCP snooping only inspects supported DHCP exchanges; it **does not prevent all IP spoofing**. A host can still statically configure an IP or emit spoofed ARPs depending on Layer-2 defenses deployed.

Combine it with:

- **Dynamic ARP Inspection:** validates ARP using bindings or suitable authentication to detect abnormal ARP.
- **IP Source Guard:** checks source IP/MAC/port per switch capabilities.
- **802.1X/NAC:** authenticates device/user admission and can dynamically assign VLANs.
- **Host firewalls, segmentation, and identity-aware policies:** constrain traffic even when addresses are validly assigned.
- **Logging/SIEM/NDR:** detect IP/MAC churn, rogue offers, DHCP errors, policy violations, and related events.

A statically configured device may **lack a DHCP snooping binding**. When enabling DAI/IP Source Guard, configure controlled static bindings/exceptions for legitimate static assets to avoid locking out printers, routers, or IoT devices.

### 12.5. IPv6 RA and Rogue DHCPv6

On dual-stack networks, DHCPv4 controls do not cover IPv6. A device can emit **unauthorized Router Advertisements**, causing hosts to learn incorrect default routers or prefixes. Unauthorized DHCPv6 servers/relays pose additional risk.

Appropriate controls include **RA Guard, DHCPv6 Guard, port controls, NAC, IPv6 firewalls, and NDP monitoring**, matched to switch capability and topology. Never disable all ICMPv6, as RA/NDP/PMTU are foundational to IPv6.

## 13. Static/Dynamic Addressing in Segmented and Cloud Architectures

Example enterprise network design:

| Zone | Subnet | Devices | Addressing Mechanism | Related Controls |
|---|---|---|---|---|
| VLAN 10 CORP | `10.20.10.0/24` | Employee laptops | DHCP scope, lease per need | 802.1X, DHCP snooping, firewall to internal apps. |
| VLAN 20 GUEST | `10.20.20.0/24` | Guest Wi-Fi | Dedicated DHCP scope, adequate capacity | Guest isolation, deny guest → corp/server, DNS policy. |
| VLAN 30 IOT | `10.20.30.0/24` | Cameras/printers | Reservation or IPAM-backed static | Block IoT → sensitive networks, suitable NAC/DAI. |
| VLAN 40 SERVER | `10.20.40.0/24` | API/DB/DNS/DHCP | Role-based stable address or service endpoint | Firewall, TLS/mTLS, authN/authZ, monitoring. |
| VLAN 50 MGMT | `10.20.50.0/24` | Switches/routers/firewalls | Usually static/fixed management addresses | Only from authorized VPN/bastion, admin logging. |

### 13.1. Segmentation Differs from Address Allocation

Creating `VLAN 20` and DHCP scope `10.20.20.0/24` **does not automatically block guests from accessing servers**. When inter-VLAN routing exists, enforce ACLs/firewalls at choke points; when hosts in the same VLAN must be separated, apply port/client isolation, host firewalls, or microsegmentation.

A database's static address likewise does not make the database "private." Privacy depends on subnet/routing, public exposure, security groups, host firewalls, authentication, and authorization.

### 13.2. DHCP in Cloud and Containers

Cloud platforms typically have a **control plane assigning private IPs to network interfaces**. The guest OS may obtain configuration via DHCP or platform-provided automation. Consequently:

- A private IP can be **held fixed on the cloud ENI** while the guest VM interface shows DHCP enabled.
- Public IPs may be ephemeral or bound to cloud static/reserved IP objects depending on the service.
- Avoid setting IPs manually inside the guest OS contrary to cloud-supported mechanisms, which can cause connectivity loss and config drift.
- In Kubernetes, Pod IPs are managed by the CNI and can rotate/be reused; applications should rely on Services/DNS and workload-based policies.

Do not assume an address comes from a traditional DHCP pool merely because a VM reports `DHCP Enabled: Yes`. Determine **which entity holds IP allocation authority at the infrastructure layer**.

### 13.3. VPNs and Remote Users

VPNs may allocate tunnel addresses from dedicated pools distinct from Wi-Fi/LAN IPs; users may also traverse NAT and connect from multiple devices. When designing access policies and logging, distinguish:

1. Pre-VPN public IP.
2. Tunnel/client IP assigned for the session.
3. Inner source IP after tunnel decryption.
4. User/device identity authenticated by the VPN.

A `10.x.x.x` address in a backend log is insufficient to attribute a user without time-aligned VPN session/NAT/lease mappings.

## 14. Troubleshooting Static and Dynamic Addressing

### 14.1. Layered Diagnostic Flow

```mermaid
flowchart TD
    A["Client cannot reach service"] --> B{"Link and VLAN/SSID correct?"}
    B -- No --> C["Check port/AP, authentication, trunk, L2"]
    B -- Yes --> D{"Valid IP and prefix present?"}
    D -- No --> E["DHCP DORA/relay/scope or static config"]
    D -- Yes --> F{"Gateway/route appropriate?"}
    F -- No --> G["Check mask/prefix, gateway, RA, routes"]
    F -- Yes --> H{"DNS resolver working?"}
    H -- No --> I["DHCP DNS options, resolver path, split DNS"]
    H -- Yes --> J{"Transport/TLS/app working?"}
    J -- No --> K["Firewall, NAT, listener, cert, auth, logs"]
    J -- Yes --> L["Verify stability and document findings"]
```

### 14.2. Symptom Matrix

| Symptom | Possibilities to Check | Evidence |
|---|---|---|
| Host has `169.254.x.x` | Failed to receive valid IPv4 DHCP config; client fell back to link-local | Discover/Offer, VLAN, DHCP relay, server, scope, port, and logs. |
| IP in right subnet but cannot reach gateway | Wrong VLAN/mask, ARP, broken gateway, L2 policy | MAC/ARP tables, port VLAN, routes, interface counters. |
| Received `10.20.20.x` instead of `10.20.10.x` | Wrong VLAN assignment, faulty relay/scope, rogue DHCP | DHCP server identifier, port, offers, IPAM. |
| Two hosts work intermittently on same IP | IP conflict, ARP flapping, address reuse | ARP/neighbor tables, DHCP leases, IPAM, and MACs over time. |
| Lease fails to renew | Server unresponsive, broken route/relay, blocked by policy, or timeout | DHCPREQUEST/ACK/NAK logs, T1/T2, and matching packets. |
| New IP assigned, hostname still points to old IP | DNS/DDNS/cache out of sync | A/PTR records, negative/positive cache, DNS update logs, leases. |
| IP connectivity works, domain names fail | DNS resolver or policy issue | DHCP option 6, route/firewall to resolver, DNS RCODE. |
| Only IPv6 broken | RA/SLAAC/DHCPv6/NDP/IPv6 firewall | RAs, prefixes, default route, DAD, ICMPv6, UDP 546/547. |
| DHCP pool exhausted despite few online devices | Long leases, many client IDs, wrong reservations/exclusions, or anomalous traffic | Pool utilization, lease history, MAC/ID churn, client join/leave times. |
| Cloud VM shows DHCP but needs stable IP | Control plane fixed the private IP or IP changed upon ENI swap | Cloud interface metadata, IaC, network assignments. |

### 14.3. Observing DHCPv4 via Packet Capture

On an authorized Linux host or sensor, for example:

```bash
# Record DHCPv4 exchanges on the appropriate interface.
sudo tcpdump -ni eth0 -e -vv '(udp port 67 or udp port 68)'

# Save to PCAP for a brief window for investigation.
sudo tcpdump -ni eth0 -s 0 -w dhcp-debug.pcap \
  '(udp port 67 or udp port 68)'
```

`eth0` is illustrative only. On a client, Discover/Request and Offer/ACK appear if traffic passes the capture point; on a server behind a relay, source/destination addresses and relay metadata differ. Capturing on the wrong interface or hitting VLAN/offload/capture-filter effects **does not prove the server never sent an Offer**.

Wireshark can filter with `bootp` to inspect DHCPv4 in common versions/dissectors, checking Transaction ID (`xid`), `chaddr`, message type, offered address (`yiaddr`), server identifier, lease time, router/DNS options, and relay `giaddr` if present.

### 14.4. Inspecting DHCPv6 and Router Advertisements

```bash
# Observe DHCPv6 (UDP 546/547) and IPv6-related ICMPv6.
sudo tcpdump -ni eth0 '(udp port 546 or udp port 547 or icmp6)'

# Current IPv6 addresses and routes.
ip -6 address show
ip -6 route show
```

When diagnosing IPv6, distinguish **link-local**, **global/ULA**, temporary addresses, DAD status, and default routes from RA. Having an IPv6 address does not prove the host has IPv6 Internet reachability.

### 14.5. Windows Inspection Commands

```powershell
ipconfig /all
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute
Get-DnsClientServerAddress
```

During investigation a lease renewal may be required, but **release/renew can drop connectivity temporarily**. Perform this only on authorized interfaces and systems, avoiding remote execution on critical servers lacking a fallback channel.

## 15. Real-World Scenarios to Distinguish

### Scenario A — Employee Machine Lands in Guest VLAN

**Symptom:** Laptop gets IP `10.20.20.80`, gateway `10.20.20.1`, while policy specifies VLAN 10.

**Hypothesis:** Access port or SSID/RADIUS assigned VLAN 20, DHCP relay forwarded from the guest subnet, or the client connected to the wrong SSID.

**Verification:** Confirm port/SSID, 802.1X/NAC state, switch/AP VLAN info, DHCP transaction, and server identifier. Never alter the guest scope to hand out corporate IPs to a client sitting in the guest VLAN.

### Scenario B — Static Printer Collides with DHCP Pool

**Symptom:** Printer `10.20.30.20` is intermittently reachable; the DHCP server shows an active lease for the same IP to a laptop.

**Likely cause:** Printer IP was entered manually without being properly excluded/reserved on the DHCP server.

**Remediation:** Audit IPAM, establish IP ownership, fix pool/exclusion/reservation ranges, ensure no other client holds a conflicting lease, and verify ARP afterward.

### Scenario C — DHCP Server Running Properly Yet One VLAN Gets No Addresses

**Symptom:** VLAN 10 receives IPs normally, while all clients in VLAN 20 lack usable IPv4.

**Hypothesis:** VLAN 20 missing on trunk, wrong SVI/relay, VLAN 20 scope exhausted, or ACL blocking relay–server traffic.

**Verification:** Trace Discover at the client, forwarded messages at the relay, and Offer/ACK at the server; check scopes, logs, and routes/policies along the path. Do not assume the server is down simply because one VLAN fails.

### Scenario D — Device Loses Old Reservation After NIC Replacement

**Symptom:** A camera using DHCP previously held `10.20.30.20`; after a NIC swap or MAC change, it gets a different IP.

**Explanation:** The reservation was bound to the old MAC/client identifier. Update device identification under change control, reclaim unused leases/reservations, and verify asset-based policies/monitoring do not point to another client.

### Scenario E — New Users Cannot Get IPv4 During an Event

**Symptom:** Guest Wi-Fi pool reaches 100% utilization; new devices time out on DHCP.

**Verification:** Count concurrent clients, active/expired leases, usable pool size, excluded/reserved IPs, and usage logs; distinguish legitimate demand from DHCP starvation. If many clients are genuinely active concurrently, **reducing lease duration will not solve insufficient capacity**; expand prefixes or segment further.

### Scenario F — Cloud VM Has "Static" IP Yet OS Reports DHCP

**Symptom:** Cloud console shows the ENI's private IP is fixed, while inside the guest OS `DHCP Enabled: Yes`.

**Explanation:** The control plane pins a stable IP to the interface while the guest acquires settings automatically. Do not force the OS to manual mode just to make it say "static." Verify platform behavior, ENI/VM lifecycle, and supported cloud mechanisms.

### Scenario G — IPv6 Address Present Yet External Networks Unreachable

**Symptom:** Host has `fe80::...` but no global/ULA route or valid default router.

**Hypothesis:** RAs not reaching host, prefix not advertised, IPv6 firewall blocking ICMPv6, or DHCPv6 misassumed to supply the gateway.

**Verification:** Inspect RAs, prefixes, default routes, NDP/DAD, and DHCPv6 as needed. DHCPv6 does not replace RA as the usual source of default router information.

## 16. Lab Exercise: Verifying an Allocation Design

**Context:** Lab with two VLANs:

```text
VLAN 10 CORP:      10.20.10.0/24
   Gateway:        10.20.10.1
   DHCP pool:      10.20.10.50–10.20.10.220

VLAN 30 IOT:       10.20.30.0/24
   Gateway:        10.20.30.1
   Printer:        10.20.30.20 (reservation or static)

Central DHCP:      10.20.40.5
Internal DNS:      10.20.40.53
```

### 16.1. Steps in an Authorized Environment

1. Build an IPAM table for both subnets, gateways, pool/excluded ranges, and the printer address.
2. Verify switch ports/SSIDs and trunks carry the proper VLANs; verify relay to DHCP server if across subnets.
3. Set a VLAN 10 client to DHCPv4 and inspect IP, prefix, gateway, DNS, and lease details.
4. Inspect DHCP logs and/or captures to confirm DORA matches the client, server identifier, and selected scope.
5. Verify the VLAN 30 printer receives `10.20.30.20` per the chosen mechanism; confirm the address is not reassigned to another client.
6. From the VLAN 10 client, test gateway and DNS reachability, then test an authorized service connection.
7. Test an **unauthorized** flow from VLAN 30 toward a sensitive system within lab scope and inspect firewall logs; do not infer security isolation solely from different VLAN IDs.
8. Simulate a **controlled failure** (e.g., temporarily removing relay config in a lab with rollback), observe symptoms, and restore; never run on a network serving real users.
9. Record outcomes, configuration versions, and evidence; then return the lab to normal operation.

### 16.2. Verification Matrix to Record

| Check | Expectation | Evidence |
|---|---|---|
| VLAN 10 laptop receives DHCP | IPv4 `10.20.10.50–220`, `/24` prefix, valid gateway | Client lease, ACK log, and scope. |
| VLAN 30 printer uses stable IP | `10.20.30.20`, no duplicate device | IPAM, reservation/static config, ARP/lease. |
| Client can use internal DNS | Valid lab names resolve | Resolver settings, DNS logs/responses. |
| Guest/IoT blocked from sensitive zones | Denied per policy | Firewall logs, observation point, and test results. |
| During lab relay fault | New clients struggle to get DHCP, appropriate logs appear | Captures before/after relay and recovery steps. |
| Post-recovery | Normal allocation resumes, no IP conflicts | Client leases and pool state. |

**Note:** A client holding an unexpired lease can continue functioning during a temporary DHCP server outage. To test new-client behavior, use a dedicated test device/lease without disrupting administrative hosts.

## 17. Guided Review Exercises

### Exercise 1. Is Static Safer Than Dynamic?

An organization configures static IPs on all laptops and claims rogue devices cannot join the network because "there is no DHCP." How do you assess this claim?

**Hint:** Static IPs do not authenticate devices. An untrusted actor can still configure an IP manually if granted Layer-2 access. You need 802.1X/NAC, segmentation, host/firewall policies, anti-spoofing, and application access control.

### Exercise 2. Comparing DHCP Reservation vs. Static IP

A printer needs to keep IP `10.20.30.20`, while the enterprise frequently changes DNS resolvers. State the benefits and risks of a reservation.

**Hint:** Reservations let DHCP deliver updated gateway/DNS options via leases while centralizing the IP plan. Risks include DHCP dependency, client identity/MAC changes, and server reservation errors; do not treat MACs as trusted identity.

### Exercise 3. DORA and Renewal

A client holds a 24-hour DHCP lease and reaches its renewal window. Must it always send DHCPDISCOVER, wait for OFFER, and then send REQUEST?

**Hint:** No. In renew/rebind states, DHCPREQUEST can be used without repeating full DORA; when renewal fails or the lease expires, behavior changes according to protocol state.

### Exercise 4. Where Does the IPv6 Default Gateway Come From?

A client receives an IPv6 address via DHCPv6 but has no default route. Did the DHCPv6 server forget to send "option 3 like DHCPv4"?

**Hint:** No. IPv6 default routers are typically learned from RAs; check RAs, ICMPv6, routes, prefixes, and OS support.

### Exercise 5. Distinguishing DHCP Failure from DNS Failure

A host receives `10.20.10.55/24`, gateway `10.20.10.1`; it reaches servers by IP but cannot resolve `api.corp.example.test`. Where do you start?

**Hint:** Check resolvers in DHCP options, route to the DNS server, split DNS, DNS responses, and caches. Receiving a valid IP confirms address allocation mostly succeeded, not that DNS works.

### Exercise 6. IP Conflict in a Printer Network

The DHCP pool includes `.20`, and a printer is statically configured with `.20`. Later the DHCP server assigns `.20` to a laptop. What should change?

**Hint:** Remove/exclude the printer's address from the pool or use a server-supported reservation, fix inventory, inspect leases/conflicts, and verify no other host still uses that IP.

### Exercise 7. Why Investigating Solely by Current IP Is Dangerous

Firewall logs at 08:00 show `10.20.20.88` accessing a system. By 18:00, that IP belongs to another laptop. Can 18:00 data prove who generated traffic at 08:00?

**Hint:** No. You need DHCP lease history at 08:00, MAC/client ID, switch/AP/NAC/VPN identity, NAT mappings, and accurate timestamps. IPs get re-allocated.

### Exercise 8. Why Shortening Leases Does Not Always Fix Pool Exhaustion

A Wi-Fi pool has 150 usable IPs while 220 devices are online simultaneously. Will shortening the lease from 24 hours to 1 hour suffice?

**Hint:** No, if 220 devices need IPs at the same time. Shorter leases only recycle IPs of departed devices faster; serving more concurrent active devices requires increasing capacity or partitioning.

## 18. Checklist for Secure, Reliable IP Allocation

- [ ] Maintain subnet/prefix, VLAN/VRF/VPC, gateway, DNS, owner, and scope records in IPAM.
- [ ] Explicitly choose static, dynamic, reservation, or cloud-managed IPs according to asset lifecycle.
- [ ] Ensure no static IP overlaps DHCP pools or other leases/reservations within the same network domain.
- [ ] Configure DHCPv4 servers with accurate scopes, excluded/reserved ranges, lease times, and business options.
- [ ] Align DHCP relays, routing, and relay–server ACLs/firewalls with actual datapaths.
- [ ] Verify switch/AP VLAN/SSID mappings; validate DHCP snooping and trusted ports without breaking legitimate DHCP.
- [ ] Enforce rogue DHCP, pool exhaustion, and spoofing defenses; handle static-IP devices properly under DAI/IP Source Guard.
- [ ] Evaluate DHCPv6/SLAAC, RA, NDP, and ICMPv6 separately from DHCPv4; never apply IPv4 assumptions mechanically to IPv6.
- [ ] Keep DNS/DDNS/private zones consistent with IPAM, reservations, and lease/asset changes.
- [ ] Place critical IP allowlists under change control; never substitute "fixed IP" for authN/authZ.
- [ ] Manage cloud ENI/VM, Pod/CNI, and VPN tunnel IPs via their control planes rather than forcing contradictory host settings.
- [ ] Retain lease history and time-aligned NAT/identity mappings with synchronized timestamps, log protection, and proper retention.
- [ ] Monitor DHCP availability, pool utilization, renewal failures, rogue offers, IP conflicts, and stale addresses.
- [ ] Test both valid configurations and controlled faults; maintain rollback plans when altering DHCP/relay/network settings.
- [ ] Enforce a reclamation workflow for IPs, reservations, DNS records, and firewall rules when assets move or retire.

**Takeaway:** Static and dynamic addressing are **address-administration choices**, not identity-authentication mechanisms. A secure network requires assigning the right address to the right asset, managing leases/reservations and IP history in IPAM, protecting DHCP/RA on access networks, and combining segmentation/firewalls with DNS and application-layer authentication. Done properly, IP addressing supports both scalability and trustworthy operational and incident-investigation data.
