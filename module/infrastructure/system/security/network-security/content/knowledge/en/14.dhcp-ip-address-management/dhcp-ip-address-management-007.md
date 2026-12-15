# Reserved Addresses in DHCP and IP Address Management

A **reserved address** in DHCP administration is typically an **IP address pre-assigned to a specific client** (*DHCP reservation*, also called a *fixed assignment* or *static lease* depending on the product). Instead of letting the DHCP server pick any free address from a dynamic pool, the administrator defines a mapping between a **client identifier** and an **approved IP address**. When the device uses DHCP properly, the server prioritizes assigning that bound address to that identifier within the active policy scope.

Reservations are commonly used for printers, cameras, IoT devices, dedicated workstations, telemetry equipment, monitoring systems, and certain servers needing stable IPs for DNS, access from other services, or management. However, **a reservation does not by itself authenticate device identity**. Another device can manually configure the same IP or spoof certain identifying attributes if the network lacks protections.

Within the **SECURITY_NETWORK_SECURITY** module, knowledge of reserved addresses is applied alongside **DHCP/IPAM, network segmentation, firewalls, 802.1X/NAC, DHCP snooping, VPNs, DNS, and traffic monitoring**. This lesson explains how to distinguish different types of "reserved addresses," design a non-conflicting scope, manage reservations across their lifecycle, investigate IP conflicts, and test system behavior.

## 1. Learning Objectives

Upon completing this lesson, learners should be able to:

1. Distinguish **DHCP reservation**, **static IP**, **excluded address/range**, dynamic leases, and protocol-reserved IP address types.
2. Describe the DHCPv4 address allocation process and where the DHCP server looks up reservations.
3. Understand **MAC/`chaddr`, DHCPv4 Client Identifier, DHCPv6 DUID, and IAID**, along with their limitations.
4. Build a subnet with a gateway, static infrastructure addresses, dynamic pool, and reservations without conflicts.
5. Tie reservations to **IPAM, DNS, DHCP relays, scope policies, failover, and change management**.
6. Gather evidence when a device fails to receive its reserved IP, receives the wrong gateway/DNS, encounters an IP conflict, or swaps NICs.
7. Never confuse a reserved address with **device authentication evidence or network access authorization**.

## 2. Do Not Confuse Different Meanings of "Reserved Address"

| Term | Who Selects the Address? | How It Works | Notes |
| --- | --- | --- | --- |
| **DHCP reservation** | Administrator sets mapping on DHCP server | Client still requests IP via DHCP and server assigns per identifier | Address is usually stable, but still subject to leases and config |
| **Static IP** | Device administrator or config tool | Client uses an address configured directly on the NIC | Does not require DHCP to configure that IP |
| **DHCP exclusion** | DHCP scope administrator | An IP or range is excluded from automatic pool distribution | **Does not specify which host** is permitted to use the IP |
| **Dynamic DHCP lease** | DHCP server per pool and policy | IP may change over time | Has lease time, renew/rebind |
| **Protocol-"reserved" IP** | IP addressing standards | An IP/prefix serves a special technical role | Not a DHCP reservation |
| **IPAM allocation/reserved status** | Address management system | Records that an IP is held for a project, device, or purpose | Does not prove DHCP has configured the reservation |

Saying **"the IP is reserved"** is not specific enough for deployment. Ask: Is the IP mapped to a client on the DHCP server? Was it merely excluded from the pool? Or is the device actually configured with a static IP?

### 2.1. Why Does a Reservation Still Have a Lease?

A device using a DHCP reservation normally still follows the lease mechanism. It may acquire its IP at boot, renew when the lease nears expiration, and confirm the address upon moving networks. A reservation preserves **the intent of stable assignment**; it does not guarantee the DHCP server/relay, VLAN, or every involved device is always available.

Risks include: Client Identifier changes, a new NIC, reservation placed in the wrong scope, IP claimed by another statically configured host, unsynchronized failover servers, or the client moving to another VLAN. Therefore, never claim "a reserved IP will never change."

### 2.2. Special-Purpose IPv4 Addresses Are Not Host Reservations

In subnet **10.20.30.0/24**, **10.20.30.0** is normally the network address and **10.20.30.255** is the directed broadcast for that subnet. **10.20.30.1** may be selected as the gateway, while **10.20.30.150** is a valid host address.

The meaning of `.0` and `.255` **depends on prefix length**, not a universal rule for all networks; `/31` and `/32` subnets have specialized uses. Ranges such as **127.0.0.0/8** (loopback), **169.254.0.0/16** (IPv4 link-local), or **192.0.2.0/24** (documentation) serve distinct standard purposes and must not be used as ordinary enterprise client pools. **10.0.0.0/8** is private address space; every IP within it must still be planned into proper subnets.

## 3. How Do DHCP Reservations Participate in DHCPv4?

When a DHCPv4 client lacking a valid IP needs network configuration, the flow typically follows **Discover → Offer → Request → Acknowledge (DORA)**.

```mermaid
sequenceDiagram
    participant C as DHCPv4 Client
    participant R as DHCP Relay (if present)
    participant S as DHCP Server
    C->>R: DHCPDISCOVER (MAC / Client Identifier)
    R->>S: Relay request to server
    Note over S: Select scope and look up reservation
    S-->>R: DHCPOFFER (IP + options)
    R-->>C: Forward OFFER
    C->>R: DHCPREQUEST (server and proposed IP)
    R->>S: Forward REQUEST
    S-->>R: DHCPACK (valid lease)
    R-->>C: Forward ACK
    Note over C: Apply IP, mask, gateway, DNS
```

The diagram illustrates the relayed case. If the client shares a broadcast domain with the server, no relay is needed; packets may be broadcast or unicast depending on state and protocol rules. During renew/rebind or reboot, the client does not necessarily repeat full DORA.

### 3.1. What Information Does the DHCP Server Typically Rely On?

1. **Scope/subnet context**: receiving interface, relay address, VLAN/policy constraints, and metadata supplied by trusted devices.
2. **Client identity**: MAC/`chaddr` or Client Identifier depending on the server engine.
3. **Reservation mapping**: is there a rule binding this identity to a valid IP within the corresponding scope?
4. **Lease and pool state**: is the address in conflict, already leased to another client, or excluded by policy?
5. **DHCP options**: subnet mask, router, DNS, search domain, lease time, and any custom options.

The server will not unconditionally issue a reserved IP if configuration is invalid. It may also check whether the address is already in use before sending ACK, or handle clients requesting an inappropriate address.

### 3.2. Renew and Rebind

After receiving a lease, the client normally tries to **renew** with the issuing server before expiration. If unsuccessful, it transitions to **rebind** per DHCP rules. T1 and T2 may be provided by the server; never assume every client uses identical renewal intervals. The fact that a client keeps using an IP briefly when the server loses connectivity does not prove DHCP has full HA.

## 4. Designing a Subnet with Reserved Addresses

Suppose an enterprise builds VLAN 30 for printers and specialized devices.

```text
Subnet:      10.20.30.0/24
Gateway:     10.20.30.1
Infra static:10.20.30.2 - 10.20.30.20
DHCP pool:   10.20.30.100 - 10.20.30.199
Reservation: 10.20.30.150  <->  Printer-HQ
Dynamic IP:  10.20.30.176  <->  Laptop-test (example)
Broadcast:   10.20.30.255
```

**10.20.30.0/24** belongs to private space and serves as an illustrative design. IPAM tracks the entire subnet while the DHCP server assigns addresses per policy.

| Component | Address | Management Mechanism |
| --- | --- | --- |
| Network | 10.20.30.0/24 | IPAM, routing |
| VLAN gateway | 10.20.30.1 | Static/network configuration |
| Infrastructure range | 10.20.30.2–20 | Excluded from dynamic pool if statically assigned |
| DHCP pool | 10.20.30.100–199 | DHCP scope |
| Printer-HQ | **10.20.30.150** | DHCP **reservation** |
| Laptop-test | 10.20.30.176 | Dynamic DHCP lease |
| IPv4 /24 broadcast | 10.20.30.255 | Not assigned to normal hosts |

### 4.1. Reservation Inside the Pool or Outside the Pool?

This **depends on the DHCP server**. Some products require reservations to sit inside the active scope/pool; others allow addresses outside the dynamic range (yet still inside the subnet/scope) under specific rules. In the example, **10.20.30.150 lies inside pool .100–.199** and must be enforced by the server as dedicated to Printer-HQ.

Before deployment, verify:

- How the product prioritizes reservations relative to dynamic ranges and exclusions.
- Whether the server prevents issuing **10.20.30.150** to another client.
- Whether an old lease or statically configured host currently holds the address.
- Whether failover servers share identical mappings and state.
- Whether the target device is set to **DHCP mode** rather than static IP.

Never treat an IPAM status showing "reserved" as proof that DHCP is configured properly.

## 5. DHCPv4 Identification: MAC, chaddr, and Option 61

Most DHCP management interfaces prompt for a **MAC address** when creating a reservation. However, DHCPv4 includes other identification fields.

- **`chaddr`**: client hardware address in the DHCPv4 header, paired with hardware type and hardware length.
- **Client Identifier (Option 61)**: an identifier a client may supply; its structure can differ from a raw MAC.
- **Circuit/Relay metadata**: access-path info supplied by a trusted relay, depending on product and policy.

A server may prioritize one field over another depending on configuration and implementation. If a client sends Option 61 while the reservation was created against a non-matching identity, the device may receive a dynamic IP instead of its reserved IP.

### 5.1. Why Can a MAC or Client Identifier Change?

| Scenario | Consequence for Reservation |
| --- | --- |
| Laptop enables Wi-Fi MAC randomization | Identifier on SSID differs from original MAC |
| Plugging in USB-C Ethernet or dock | Active NIC has a different MAC than Wi-Fi |
| Replacing a NIC | Old reservation still points to failed NIC's MAC |
| Cloning a VM | MAC or Client Identifier may collide or regenerate |
| OS vs. PXE boot uses different client IDs | Same hardware sends requests with different identifiers |
| Device has both Ethernet and Wi-Fi | Each interface may present a distinct identifier |
| Firmware or DHCP client update | How Client Identifier is formatted/sent may change |

**The most critical verification step:** read the client identity directly from **actual DHCP requests and server logs**, rather than trusting the printed MAC label on hardware or an IPAM record alone.

### 5.2. A MAC Is Not a Trustworthy Identity

MAC addresses and certain DHCP identifiers can be altered or spoofed. A reservation merely selects an IP for an observed identifier; it **does not provide cryptographic authentication** of the host. For devices accessing sensitive zones, combine **802.1X/EAP-TLS, NAC, managed devices, and service-level authentication**.

## 6. How Does a Reservation Differ from a Static IP on the Host?

| Criterion | DHCP Reservation | Static IP on Host |
| --- | --- | --- |
| Stable IP | Yes, when mapping, client, and server operate properly | Yes, while host config remains unchanged |
| Primary configuration point | DHCP server / IPAM | OS/device or config management |
| Centralized gateway/DNS updates | Typically convenient | Requires separate host config / automation |
| Depends on DHCP at boot/renewal | Yes | Not for configuring the static IP |
| Depends on MAC/Client ID | Yes, per matching model | No |
| Conflict risk | Still exists if another host hardcodes IP or misconfigures | Still exists without IPAM enforcement |
| Centralized auditability | Strong when DHCP/IPAM integrated | Requires auditing actual host configs |
| Device identity authentication | **No** | **No** |

Printers, cameras, and certain IoT devices often fit reservations well. Gateway routers, core DNS/DHCP components, or systems that must function when DHCP servers are unreachable may be better served by static IPs or vendor-supported mechanisms.

There is no universal rule that "all servers must use static" or "all fixed devices should use reservations." The choice depends on **SLOs, HA design, and boot-time dependencies**.

## 7. DHCP Scopes, VLANs, VRFs, and Relays

A reservation must reside in the **scope matching the client's actual network location**. If Printer-HQ moves from VLAN 30 to VLAN 40 with a different subnet, the server should not hand out a VLAN 30 address as though it belonged on the new network.

```mermaid
flowchart LR
    P["Printer-HQ\nMAC / Client ID"]
    VLAN["VLAN 30\n10.20.30.0/24"]
    Relay["L3 gateway\nDHCP relay"]
    S["DHCP server\nscope / reservation"]
    IPAM[("IPAM / CMDB")]
    DNS["Enterprise DNS"]
    P --> VLAN --> Relay --> S
    S -. "lease/reservation metadata" .-> IPAM
    S -. "DDNS if configured" .-> DNS
    S -->|"Lease 10.20.30.150"| Relay
    Relay --> P
```

A **DHCP relay** enables clients on VLANs separate from the server's network to reach DHCP. In DHCPv4, **`giaddr`** normally helps the server identify the subnet and return path. **Option 82 (Relay Agent Information)** can carry circuit/remote ID context when relay and server are configured accordingly.

Option 82 **is not a device certificate**: trust metadata only from relays/ports explicitly configured as trusted sources. Test cases where clients move ports or intermediate gear changes.

### 7.1. Common Scope/Relay Faults

- Relay points to the wrong DHCP server, or return routing is broken.
- Client moved VLANs while the reservation stayed in the old scope.
- Two servers serve the VLAN, but only one holds the reservation.
- Scope has wrong mask, gateway, or DNS.
- DHCP server handles Option 82 differently from the relay design.
- Firewall blocks DHCP relay traffic or required infrastructure paths.
- Actual network location disagrees with IPAM records.

Collect **port/SSID/VLAN, relay address, server identifier, client identity, IP in OFFER/ACK, and timestamp** to pinpoint the fault.

## 8. DHCP Options Remain Critical for Reserved Addresses

A machine receiving the exact right IP can still fail if accompanying options are wrong.

| DHCPv4 Info | Function | Symptom When Wrong |
| --- | --- | --- |
| IP address | Client's address | Mismatches design, duplicates another host |
| Subnet mask | Determines on-link range | Fails to reach gateway/peers |
| **Router (Option 3)** | Default gateway | Same-VLAN works, inter-VLAN/Internet fails |
| **DNS Server (Option 6)** | Recursive resolver | IP connectivity works, hostnames fail |
| Search domain | Assists short-name lookup | Internal names fail or resolve wrongly |
| **Lease time (Option 51)** | Lease validity period | Churn, stale state, or timeouts |
| **Server Identifier (Option 54)** | DHCP server identity | Client contacts wrong server |
| **Client Identifier (Option 61)** | Client identity | Reservation fails to match |

Some DHCP servers allow setting custom options at the **reservation**, **scope**, **policy**, or **server** level. Inheritance/precedence rules vary: always **verify actual DHCPACK** packets and product docs rather than assuming from one UI screen.

### 8.1. Reservations Do Not Fix DNS Failures

For example, Printer-HQ receives **10.20.30.150** cleanly yet cannot resolve `print-server.corp.example.net`. Causes include wrong DNS server, split DNS, ACLs blocking DNS, or stale A records. Changing the reservation to another IP will not fix those issues.

## 9. IPv6: DHCPv6 Reservations, DUID/IAID, and SLAAC

IPv6 is not simply DHCPv4 with longer addresses. Hosts may use **SLAAC**, DHCPv6, or both depending on design and OS.

### 9.1. DHCPv6 Identifiers

In DHCPv6:

- **DUID (DHCP Unique Identifier)** identifies a client or server per protocol model.
- **IAID (Identity Association Identifier)** distinguishes identity associations on a client.
- **`IA_NA`** typically handles requesting/assigning non-temporary IPv6 addresses via DHCPv6.
- **`IA_PD`** handles prefix delegation, which is **different** from reserving a single host address.

A DHCPv6 reservation may match on **DUID + IAID + subnet/association** or a vendor-specific mechanism. Never assume you can copy a MAC from a DHCPv4 reservation straight into DHCPv6.

```mermaid
sequenceDiagram
    participant C as DHCPv6 client
    participant R as DHCPv6 relay (if present)
    participant S as DHCPv6 server
    C->>R: Solicit (DUID, IAID)
    R->>S: Relay-forward
    S-->>R: Advertise
    R-->>C: Advertise
    C->>R: Request
    R->>S: Request
    S-->>R: Reply (IPv6 and options)
    R-->>C: Reply
```

This is the standard flow; DHCPv6 can also use **Rapid Commit** or other exchanges, so not every transaction has all four messages shown.

### 9.2. SLAAC Does Not Go Through DHCPv6 Reservations

If a host self-configures IPv6 via **Router Advertisement and SLAAC**, a DHCPv6 reservation on the server may **not determine** the address actually used by applications. A client can hold multiple IPv6 addresses on the same NIC, including temporary/privacy addresses.

Inspect RA/prefixes, M/O policies, OS behavior, and actual client config; do not assume every OS follows identical DHCPv6 rules.

### 9.3. Reserved IPv6 Prefixes Are Not DHCP Reservations

- **`fe80::/10`**: link-local.
- **`ff00::/8`**: multicast.
- **`2001:db8::/32`**: prefix reserved for documentation.
- **`::1`**: loopback.

IPv6 **has no broadcast** like IPv4. Pre-assigning an address within a valid IPv6 prefix to a device is an administrative choice, not something that turns the prefix into a protocol-reserved range.

## 10. IPAM: Managing Reservations Across Their Lifecycle

**IP Address Management (IPAM)** tracks subnets, IPs, owners, states, and DNS/DHCP relationships. IPAM helps prevent orphaned reservations, duplicate IPs, replaced hardware leaving stale records, or firewall rules still referencing retired assets.

### 10.1. Minimum Administrative Record

| Field | Example | Governance Value |
| --- | --- | --- |
| Reservation ID | RES-VLAN30-PRINTER-HQ | Ticket cross-reference |
| VRF/VLAN/subnet | Corporate / VLAN 30 / 10.20.30.0/24 | Defines routing/network context |
| Reserved IP | 10.20.30.150 | Expected address |
| Identity type/value | DHCPv4 MAC / 02:42:ac:11:00:50 | Matching rule |
| Asset ID and name | ASSET-PRINT-025 / Printer-HQ | Assigned entity |
| DNS hostname | printer-hq.corp.example.net | Tracks A/PTR records |
| Owner | Facilities | Accountable party |
| DHCP server/scope | dhcp-core / vlan30 | Enforcement point |
| ACL dependency | Printer → print service | Impact of changing IP |
| Change ticket | NET-CHANGE-2026-014 | Approval trail |
| Lifecycle state | Active / Retired | Reclamation management |

Example MAC **02:42:ac:11:00:50** is illustrative only and does not identify a real device.

### 10.2. Pseudoconfiguration for IPAM

```yaml
# Administrative record model only, NOT an executable DHCP server config.
reservation_id: RES-VLAN30-PRINTER-HQ
scope:
  vlan: 30
  vrf: corporate
  subnet: 10.20.30.0/24
  dynamic_pool: 10.20.30.100-10.20.30.199
  gateway: 10.20.30.1
  dhcp_server_group: dhcp-corporate-ha
reservation:
  address: 10.20.30.150
  identity_type: dhcpv4-mac
  identity_value: "02:42:ac:11:00:50"
  expected_client_mode: dhcp
asset:
  id: ASSET-PRINT-025
  hostname: printer-hq.corp.example.net
  owner: facilities
security:
  segment: printer
  nac_role: managed-iot
  acl_dependencies:
    - printer-to-print-service
lifecycle:
  state: active
  change_ticket: NET-CHANGE-2026-014
  review: quarterly
```

This schema is vendor-neutral with illustrative field names; it cannot be pasted into Kea, ISC DHCP, Windows DHCP, or cloud services without translating to product-specific syntax.

### 10.3. Full Lifecycle Workflow

```mermaid
flowchart TD
    A["Receive request for stable IP"]
    B["Verify owner, asset,\nVLAN, and purpose"]
    C["Check IPAM, pool,\nleases, DNS, ACLs"]
    D{"Change approved?"}
    E["Create/sync reservation,\nHA, and IPAM record"]
    F["Client obtains lease,\nverify DHCPACK"]
    G["Verify DNS, routing,\nNAC, and application"]
    H["Monitor and review"]
    I["Reclaim when asset retired"]
    A --> B --> C --> D
    D -- Yes --> E --> F --> G --> H --> I
    D -- No --> A
```

**Do not merely create a reservation and close the ticket.** The address must actually be leased, free of conflicts, properly reachable, owned, and governed by a retirement workflow.

## 11. DHCP Reservations and DNS/DDNS

Stable IPs simplify hostname management and monitoring. For example:

- DHCP reservation: **Printer-HQ → 10.20.30.150**.
- DNS A: **printer-hq.corp.example.net → 10.20.30.150**.
- Print management connects via hostname.
- Network logs record IP, port, zone, and timestamp.

Some systems enable **Dynamic DNS (DDNS)** upon lease issuance, but you must define **whether the client or DHCP server** is authorized to update DNS and under what rules. When a reservation is deleted or renumbered, clean up stale A/AAAA/PTR records.

### 11.1. Controls to Verify

1. Does the device name match asset inventory?
2. Do A/AAAA records accurately reflect the current IP?
3. Are PTR records required for monitoring/auditing?
4. If clients submit hostnames themselves, does the system allow unvalidated DNS updates?
5. Who updates DNS upon NIC replacement or VLAN migration?
6. For DHCPv6/SLAAC, who manages AAAA when addresses rotate?

**DNS is not proof of device authentication.** Reverse DNS and DHCP leases assist investigations, but do not replace certificates, NAC, or application authorization.

## 12. A Stable Address Does Not Equal a Trusted Identity

A firewall rule permitting only **10.20.30.150** to reach a management system may create a false sense of security because that IP is "reserved for the printer." Yet a reservation does not stop another host from hardcoding that IP or sending DHCP requests with a spoofed identifier.

### 12.1. Possible Risks

- **IP spoofing / static IP** inside the same segment lacking port bindings/controls.
- **MAC spoofing/cloning** tricking servers or switches into misidentifying devices.
- **Rogue DHCP server** handing clients bogus addresses and gateways/DNS.
- **ARP spoofing or IPv6 Neighbor Discovery abuse** diverting traffic paths.
- **Stale IPAM mappings** after NIC swaps or asset replacements.
- **NAT/shared IPs** breaking 1:1 user attribution.
- **Compromised devices** operating legitimately from their valid reserved IP.

### 12.2. Complementary Defense Layers

| Technology | Protective Role | Caveats |
| --- | --- | --- |
| **802.1X/NAC** | Authenticates/authorizes before granting network access | IoT may require risk-assessed exceptions |
| **DHCP snooping** | Restricts trusted DHCP sources and builds bindings where supported | Depends on VLAN/port config and relay model |
| **IP Source Guard** | Enforces IP/MAC/port bindings/policies | Needs planning for static devices and special setups |
| **Dynamic ARP Inspection** | Detects/blocks ARPs violating bindings | Only reliable when bindings and trusted ports are designed right |
| **Firewall/ACL segmentation** | Constrains flows across trust zones | May not inspect intra-VLAN L2 traffic |
| **Device certificates / service auth** | Verifies device or service identity | Requires key management, lifecycle, and revocation |
| **IPAM/DNS/CMDB audits** | Tracks changes, detects stale mappings | Inventory records may lag runtime |

**DHCP snooping does not turn reservations into cryptographic authentication.** When switches enforce bindings, valid static-IP hosts may also require administrator-defined static bindings; misconfiguration can break legitimate connectivity.

### 12.3. Option 82 and Trust Boundaries

**DHCP Option 82** can include relay-inserted circuit/remote IDs for location-based policies. Trust it only when **relays and trusted ports are properly governed**; never treat an arbitrary Option 82 string as user authentication.

## 13. Firewall and Network Segmentation Dependencies

Reservations simplify writing firewall rules with predictable sources or destinations, yet security policies should not rely on IP alone.

Example stronger policy for Printer-HQ:

- Place device in a managed **printer zone/VLAN**.
- Enforce appropriate **NAC or L2 controls** on the access port.
- Permit only printing or management flows to **exact required destinations and business ports**.
- Require separate authentication on the device's management UI; never "trust by IP."
- Log source/destination, timestamp, rule ID, zone, and asset mapping for investigations.

When changing a reservation, check **ACLs referencing the old IP**, DNS records, monitoring, service allowlists, and integrations. Otherwise DHCP works cleanly while the application fails due to stale firewall rules.

## 14. DHCP Server HA and Avoiding Overlapping Allocations

A subnet served by multiple DHCP servers requires an **explicit address-coordination model**, not two servers independently serving the same pool.

Common platform models:

- Vendor-supported **DHCP failover** sharing lease/state synchronization.
- **Active/standby** synchronizing reservations/policies.
- **Scope splitting** with non-overlapping ranges by design.
- **Cloud-managed DHCP** with platform-specific constraints and redundancy.

If one server treats **10.20.30.150** as a reservation while a second server treats it as dynamically allocatable, conflicts can arise.

### 14.1. Testing HA

- When the primary server is down, does the standby issue the right reserved IP to a newly booting client?
- Do active clients renew/rebind smoothly?
- Are DHCP options, VLANs, and scope policies identical?
- Are there any IP allocation conflicts or inconsistent lease states?
- When the primary returns, do records synchronize cleanly?
- Are alerts/logs generated if HA replication fails?

**Never kill production DHCP arbitrarily to test HA.** Perform tests in a lab or approved change window.

## 15. IP Address Conflicts: Finding the True Root Cause

A reserved address can still be **claimed by another host**. When a workstation cannot load a site or an IoT device drops offline, the root cause may be an **IP conflict** rather than a broken reservation itself.

| Symptom | Possibilities | Evidence |
| --- | --- | --- |
| Client gets a different IP | Client ID/MAC mismatch, wrong scope, answered by another server | DHCPACK, server ID, lease table |
| Address is reserved yet server reports "in use" | Stale lease or host statically set IP | DHCP logs, IPAM, ARP/ND |
| Intermittent connectivity to IP | Two hosts share IP or ARP mapping flips | ARP history, switch MAC/port |
| Right IP, no network access | Wrong VLAN, mask, gateway, DNS, or NAC | DHCP options, routes, port/VLAN, policy logs |
| Client IP changes after NIC swap | Reservation bound to old identity | Asset change log and request identity |
| Wrong address after moving networks | Reservation sits in old scope | Relay/`giaddr`, VLAN, scope |
| IPv6 ignores reserved IP | SLAAC or different DHCPv6 ID | RA, DUID/IAID, live IPv6 addresses |

Useful incident reports record **timestamps, client identity, VLAN/port, live IP, DHCP server, OFFER/ACK, lease time, ARP/ND mappings, and recent changes**.

### 15.1. Investigation Workflow

1. Confirm the **client is in DHCP mode** and check which interface is active.
2. Extract MAC/`chaddr` and Client Identifier from requests or server logs.
3. Locate the exact DHCP server/scope contacted by the client.
4. Check the IP in OFFER/ACK, reservation, lease history, and IPAM.
5. Check whether a static host or second server created a duplicate assignment.
6. Verify mask/gateway/DNS/VLAN/firewalls after IP acquisition.
7. Remediate identity, lease, or conflict via a **controlled change**.
8. Renew on **one authorized test device**, then verify end-to-end application connectivity.

**Never wipe the entire lease database or mass-reboot devices** to clear an undiagnosed IP conflict.

```mermaid
flowchart TD
    A["Client does not receive expected IP"]
    B{"Is client using DHCP?"}
    C["Fix client mode"]
    D{"ACK from right server/scope?"}
    E["Check relay, VLAN,\nserver, DHCP policy"]
    F{"Identity matches reservation?"}
    G["Update mapping\nafter approval"]
    H{"Is IP conflicted?"}
    I["Investigate lease/ARP/port,\nclear conflict safely"]
    J["Renew and verify\nDNS, routes, application"]
    A --> B
    B -- No --> C --> J
    B -- Yes --> D
    D -- No --> E --> J
    D -- Yes --> F
    F -- No --> G --> J
    F -- Yes --> H
    H -- Yes --> I --> J
    H -- No --> J
```

## 16. Read-Only Inspection Commands

The commands below target **devices, DHCP servers, and networks you are authorized to administer**. They neither create nor delete reservations.

### 16.1. Linux Client

```bash
# Addresses and interfaces
ip -br address
ip link show dev eth0

# Routes and DNS client
ip route
ip -6 route
resolvectl status

# If host uses NetworkManager
nmcli device show

# NetworkManager logs within a time window
journalctl -u NetworkManager --since "2026-11-28 08:00:00" --no-pager
```

DHCP lease storage on Linux depends on services such as NetworkManager, systemd-networkd, or `dhclient`. There is no single lease-file path across all distributions.

### 16.2. Windows Client

```powershell
# Overview of lease, DHCP server, gateway, and DNS
ipconfig /all

# Addresses, interfaces, and resolvers
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-DnsClientServerAddress
```

Inspect **DHCP Enabled**, lease obtained/expires timestamps, and DHCP server IP per NIC, rather than relying solely on ping results.

### 16.3. Windows DHCP Server (Reading Reservations and Leases)

If the DHCP Server PowerShell module is installed and you hold appropriate permissions:

```powershell
Get-DhcpServerv4Reservation -ComputerName "dhcp-core.example.net" -ScopeId 10.20.30.0
Get-DhcpServerv4Lease -ComputerName "dhcp-core.example.net" -ScopeId 10.20.30.0
Get-DhcpServerv4Scope -ComputerName "dhcp-core.example.net" -ScopeId 10.20.30.0
```

The server name is illustrative. These commands are **read-only**; other modules or implementations may expose different fields and permissions.

### 16.4. Filtered Packet Captures

```bash
# Capture at most 100 DHCPv4 packets on an authorized interface
sudo tcpdump -ni eth0 -c 100 '(udp port 67 or udp port 68)'

# DHCPv6 uses UDP 546/547, distinct from DHCPv4
sudo tcpdump -ni eth0 -c 100 '(udp port 546 or udp port 547)'
```

Capture only within authorized scope, limiting packet count and duration. PCAPs can contain **MACs, hostnames, Client Identifiers, and infrastructure details**; never publish or retain them unnecessarily.

## 17. Safe Acceptance Testing for Reservations

Your test matrix should include both **positive IP-assignment scenarios and negative denial scenarios**, verifying that network authorization does not rest on IP alone.

| Test | Scenario | Expected Verification Result |
| --- | --- | --- |
| **T01** | Printer-HQ boots in VLAN 30 in DHCP mode | Receives 10.20.30.150 via DHCPACK |
| **T02** | Another laptop in the same pool | Never assigned 10.20.30.150 |
| **T03** | Printer-HQ renews/rebinds | Retains IP under valid reservation |
| **T04** | Printer-HQ moves to a VLAN with a different scope in lab | Does not misuse VLAN 30's address |
| **T05** | Primary server unavailable in HA test | Standby holds matching reservation/options |
| **T06** | Approved DNS option change | Client receives updated option and resolves names |
| **T07** | Duplicate IP tested in isolated lab | Conflict signal fires and safe resolution workflow executes |
| **T08** | Unauthorized device uses printer's IP in lab | NAC/L2/firewall/service auth still enforces deny |
| **T09** | Device decommissioned | IPAM, DNS, reservation, and ACLs reviewed/reclaimed |
| **T10** | DHCPv6 client with matching DUID/IAID | Receives expected IPv6 per DHCPv6 policy |
| **T11** | Client using SLAAC | Do not assume DHCPv6 reservation controls all IPv6 |
| **T12** | Device gets right IP but wrong DNS/gateway | Acceptance catches option error and broken app connectivity |

Never spoof addresses or trigger conflicts in production just to prove a rule works. Run negative tests inside an **authorized lab** with designated accounts, assets, and recovery steps.

## 18. Three Operational Scenarios

### 18.1. Printer Has a Reservation Yet Receives a Dynamic IP

**Context:** IPAM states Printer-HQ uses **10.20.30.150**, but after a NIC replacement it receives **10.20.30.176**.

**Evidence:** The DHCP server sent ACK to the new Client Identifier/MAC. The old reservation still matched the failed NIC's MAC. There is not necessarily an IP conflict.

**Remediation:** verify the new asset/NIC; update the reservation and IPAM via change ticket; check old leases and DNS; renew on the printer, then test printing/scanning services.

**Lesson learned:** a reservation does not automatically follow a hostname or owner once hardware and DHCP identifiers change.

### 18.2. Camera Has a Reserved IP Yet Gets Impersonated

**Context:** a camera holds a reserved IP, and a firewall rule trusts that source IP to access an internal system.

**Problem:** another host can manually configure that IP if the network lacks protections, and a reservation does not authenticate the device.

**Proper design:** dedicated IoT VLAN, NAC/802.1X or device-appropriate onboarding, DHCP snooping, IP Source Guard/DAI where supported, least-privilege firewalling, and service-level authentication. Relying solely on IP for administrative access is insufficient.

### 18.3. DHCP Failover Issues Duplicate IPs

**Context:** two DHCP servers serve one subnet without proper coordination. One reserves **10.20.30.150**, while the other treats it as dynamically allocatable.

**Symptoms:** intermittent printer connectivity, fluctuating ARP/MAC mappings, and conflicting lease records across servers.

**Investigation:** compare ACK/lease logs on both servers, failover config, Option 54/relays, reservation replication, and IPAM. Identify which host holds the IP before reclaiming.

**Remediation:** fix failover or design non-overlapping split scopes, clean up duplicate leases safely, synchronize reservations, and re-verify. **Increasing lease time or rebooting the printer** will not fix two servers independently handing out the same IP.

## 19. Design and Operations Checklist

- [ ] Distinguished reservation, static IP, DHCP exclusion, and special-purpose IP.
- [ ] Inventoried subnets/prefixes, gateways, VLANs/VRFs, DHCP scopes, and pool ranges.
- [ ] Reserved IP belongs to a valid scope/subnet aligned with DHCP server capabilities.
- [ ] No overlap with active leases, statically configured hosts, or another server's scope.
- [ ] Reservation matches exact MAC/`chaddr`, Client Identifier, or DHCPv6 DUID/IAID per product.
- [ ] Verified client actually receives the lease rather than checking config files alone.
- [ ] Client receives accurate subnet mask, gateway, DNS, and required DHCP options.
- [ ] Relays, `giaddr`, Option 82, and trusted-path policies explicitly designed.
- [ ] DHCP HA/failover synchronizes policies, reservations, and lease state per supported model.
- [ ] IPAM stores device ID, owner, hostname, IP, scope, change ticket, and lifecycle status.
- [ ] DNS A/AAAA/PTR/DDNS stay consistent with assigned addresses where needed.
- [ ] For IPv6, distinguished SLAAC, DHCPv6, DUID/IAID, and prefix delegation.
- [ ] Never treat IP/MAC as strong identity proof for sensitive policies.
- [ ] 802.1X/NAC, DHCP snooping, IP Source Guard/DAI, and firewall segmentation deployed as appropriate.
- [ ] Unauthorized devices cannot access sensitive resources even when spoofing an approved IP.
- [ ] Monitored pool utilization, DHCP failures, duplicate IPs, DHCP relays, and HA health.
- [ ] Runbooks exist for NIC swaps, VM cloning, lease conflicts, and VLAN moves.
- [ ] Reservation changes/reclamations include audits, backups, and rollback capability.
- [ ] Logs/PCAPs collected minimally and device identifiers protected.
- [ ] Tests run strictly within authorized scope, covering both allowed and prohibited flows.

## 20. Summary

A **DHCP reserved address** maps a **client identifier** to an **IP address issued by a DHCP server under policy**. It differs from a **static IP configured on a host**, an **excluded address withheld from dynamic pools**, and **special-purpose address ranges** defined by IP standards. In DHCPv4, understand MAC/`chaddr` and Client Identifiers; in DHCPv6, account for DUID/IAID and interactions with SLAAC.

Reservations deliver **address stability with centralized management**, aiding DNS, monitoring, and IPAM while reducing per-device configuration drift. To operate securely, pair reservations with **DHCP relay/HA, IPAM/DNS, 802.1X/NAC, DHCP snooping, L2 controls, firewall/ACL segmentation, and service authentication**. A reserved address specifies where an IP should be allocated—**it does not guarantee that whoever uses that IP is the authorized device**.
