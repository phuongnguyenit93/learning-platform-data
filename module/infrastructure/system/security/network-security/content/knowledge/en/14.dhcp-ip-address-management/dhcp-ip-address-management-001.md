# DHCP Lease: IP Address Allocation Lifecycle, Renewal, and Security Controls

## 1. Concepts and Objectives

**DHCP (Dynamic Host Configuration Protocol)** is a protocol that enables devices to receive network configuration from a centrally managed service. A **DHCP lease** is the right to use an IP address for a **duration confirmed by the DHCP server**, typically accompanied by parameters such as subnet mask, default gateway, DNS, and other network options. With DHCPv4, a client does not inherently own an IP permanently after receiving an allocation offer.

This topic belongs to the **DHCP and IP management** chapter of the **SECURITY_NETWORK_SECURITY** module. Lease administration enables segmented networks, firewalls, VPNs, DNS, NAC/802.1X, and IDS/IPS monitoring to operate reliably: devices receive IPs in the correct subnet, network logs can be correlated against address history, and the infrastructure remains resilient when a DHCP server or relay experiences an outage.

**Example:** a laptop joins the corporate Wi-Fi and is assigned an address in the employee VLAN, along with a subnet mask, gateway, and DNS. After a period of time, it must renew or re-acquire its configuration; that address can be allocated to another device once there is no longer a valid lease.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the **DORA** (Discover, Offer, Request, Acknowledge) process of DHCPv4.
2. Distinguish between **lease duration**, **T1/renewal**, **T2/rebinding**, **expiry**, and client reboot behavior.
3. Design **scope/pool, reservation, exclusion, and relay** configurations and connect them to IP Address Management (IPAM).
4. Differentiate between DHCPv4, DHCPv6, and IPv6 SLAAC.
5. Diagnose IP allocation or renewal failures without disrupting running hosts.
6. Analyze the risks of rogue DHCP, pool exhaustion, and IP conflict, along with defensive controls on switches and servers.

## 2. Components of a DHCP System

| Concept | Function | Example |
| --- | --- | --- |
| DHCP client | Device requesting network configuration | Laptop, VM, workstation |
| DHCP server | Allocates, manages, and renews leases | Centralized DHCP service |
| Scope/subnet | Configuration range for an IP network | 192.0.2.0/24 |
| Dynamic pool | Set of dynamically assigned addresses | 192.0.2.100–192.0.2.199 |
| Exclusion | Addresses excluded from dynamic pool allocation | Gateway or statically used addresses |
| Reservation | Rule binding an address to a client identifier | Printer with an expected fixed address |
| Lease duration | Validity period of IP usage after confirmation | 8 hours |
| DHCP relay | Forwards DHCP messages across subnets | IP helper on a gateway |
| IPAM | Manages subnets, pools, allocations, and IP history | Address resource management system |

The addresses **192.0.2.0/24**, **198.51.100.0/24**, and **203.0.113.0/24** used in this lesson belong to IPv4 ranges reserved for documentation under RFC 5737. They are **not real deployment addresses**; in a lab, they must be replaced with validly allocated addresses.

### 2.1. Dynamic Lease, Reservation, and Static Address

- **Dynamic lease:** the server assigns from the pool of available addresses for a limited duration; the client may receive a different IP on the next allocation.
- **DHCP reservation:** the server intends to assign the same IP to a client with a matching identifier; the client can still receive a **DHCP lease** and renew normally.
- **Static configuration:** the IP is configured directly on the device, not as a DHCP lease.
- **Exclusion:** prevents an address from being distributed via the dynamic pool; rules for combining exclusions and reservations depend on the server software.

Do not equate a DHCP identifier with a physical MAC address: DHCPv4 has a **Client Identifier (Option 61)**; VMs, operating systems, and Wi-Fi devices may change identifiers/MACs according to their own policies. One device can appear with multiple client identifiers, and one IP may have been used by multiple devices at different times.

### 2.2. A Lease Is Not Proof of Access Authorization

Being assigned an IP by DHCP **does not prove** that the user has been authenticated or that the device is secure. Network Access Control, VLAN/VRF, host firewalls, internal firewalls, VPNs, application authentication, and identity controls are separate layers. DHCP primarily provides **address configuration and network parameters**.

## 3. DHCPv4: The DORA Process

DHCPv4 typically uses **UDP 68 on the client side** and **UDP 67 on the server side**. When lacking an IPv4 configuration, a client can broadcast within the subnet; if the server resides on another subnet, a **DHCP relay** forwards messages across the router.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as Relay (if present)
    participant S as DHCP server
    C->>R: DHCPDISCOVER
    R->>S: Forward Discover
    S-->>R: DHCPOFFER
    R-->>C: Forward Offer
    C->>R: DHCPREQUEST
    R->>S: Forward Request
    S-->>R: DHCPACK
    R-->>C: Forward ACK
    Note over C: Verify and use assigned IPv4
~~~

The relay is included in the diagram to illustrate a multi-subnet network. When the client and server reside on the same appropriate network, a relay is not necessarily required.

### 3.1. DHCPDISCOVER: Finding a Server

A client without a valid IPv4 address typically sends DHCPDISCOVER from **0.0.0.0:68** to **255.255.255.255:67**. The packet may contain the client identifier and a list of requested options. This broadcast does not automatically traverse all routers; a relay must be properly configured to forward it to a centralized server.

### 3.2. DHCPOFFER: Offering Configuration

The server offers an IP along with parameters such as subnet mask, router, DNS, and lease duration according to policy. A client may see multiple offers and select an appropriate one.

**An OFFER is not yet evidence that the client has successfully used the IP.** The allocation state is only complete after the server confirms and the client accepts a valid configuration.

### 3.3. DHCPREQUEST: Selecting or Requesting Renewal

The client selects an offer and requests the address via DHCPREQUEST. During the initial offer-selection stage, the client typically broadcasts REQUEST so other servers know its choice. **Requested IP Address (Option 50)** and **DHCP Server Identifier (Option 54)** carry specific meanings depending on the protocol state.

**The same DHCPREQUEST message type is also used in INIT-REBOOT, RENEWING, and REBINDING**, but it does not have the same destination address and option requirements in every state. Do not assume every REQUEST starts a new DORA exchange.

### 3.4. DHCPACK: Confirming the Lease

The server confirms the assigned address and options with DHCPACK. The client performs appropriate checks—such as IPv4 address conflict detection depending on operating system capabilities—and then uses the address for the valid duration.

The server may return **DHCPNAK** if the address requested by the client is invalid in the specific context. The client must return to the process of obtaining a valid configuration according to the DHCP state machine.

### 3.5. Supplementary Messages

| Message | Purpose |
| --- | --- |
| DHCPDISCOVER | Discover DHCP service |
| DHCPOFFER | Offer address and options |
| DHCPREQUEST | Select/renew/confirm address based on state |
| DHCPACK | Confirm lease parameters |
| DHCPNAK | Notify that the address request is invalid in the given context |
| DHCPDECLINE | Client reports that the assigned/offered address appears to be in conflict |
| DHCPRELEASE | Client proactively returns the address when no longer in use |
| DHCPINFORM | Client that already has an IP via another method requests certain configuration parameters |

Not every client always sends RELEASE when losing power, switching Wi-Fi, or shutting down. The server must manage expiry and address reuse without relying solely on RELEASE.

## 4. Lease Lifecycle: T1, T2, and Expiry

After receiving DHCPACK, the client enters the **BOUND** state. The client is permitted to use the IP during the valid lease and typically attempts to renew **before** expiration.

~~~mermaid
flowchart LR
    Init[INIT or INIT-REBOOT] --> Select[SELECTING / REQUESTING]
    Select --> Bound[BOUND]
    Bound -->|T1| Renew[RENEWING]
    Renew -->|ACK| Bound
    Renew -->|T2 without ACK| Rebind[REBINDING]
    Rebind -->|ACK| Bound
    Rebind -->|Expiry without renewal| Expired[Stop using expired IP]
    Expired --> Init
~~~

This diagram is simplified and does not depict all DHCPNAK branches, conflict checks, or network failures. Each successful renewal DHCPACK can establish a new duration and new parameters.

### 4.1. Meaning of the Three Milestones

- **Lease duration:** the validity period of the right to use the address starting from the corresponding successful allocation/renewal.
- **T1 — renewal:** the client attempts to renew with the **original server**; in DHCPv4 this typically uses **unicast** DHCPREQUEST when reachable.
- **T2 — rebinding:** if renewal has not succeeded, the client tries with **any suitable server**; DHCPv4 typically broadcasts DHCPREQUEST.
- **Expiry:** if the lease expires without a new valid confirmation, the client **must stop using the old IP** and transition to the appropriate address acquisition process.

The relevant DHCPv4 options are **51 (lease time)**, **58 (renewal time/T1)**, and **59 (rebinding time/T2)**. When T1/T2 are not supplied by the server and there are no special conditions, the common defaults per RFC 2131 are **T1 = 50%** and **T2 = 87.5%** of the lease duration. Do not treat these as hard-coded values for every DHCP client, every policy, or DHCPv6.

### 4.2. Example of an 8-Hour Lease Starting at 08:00

| Milestone | Calculation | Corresponding Time |
| --- | --- | --- |
| DHCPACK / BOUND | Lease start | **08:00** |
| **T1** | 8 h × 0.5 = 4 h | **12:00** |
| **T2** | 8 h × 0.875 = 7 h | **15:00** |
| **Expiry** | 08:00 + 8 h | **16:00** |

If the client receives a renewal DHCPACK at **12:01**, the milestones are reset according to the newly issued lease. The client **does not** have to stop using the IP at 16:00 of the old lease if it has successfully renewed and the new lease remains valid.

### 4.3. If the DHCP Server Loses Connectivity

Suppose a machine has a valid lease until 16:00, but the server becomes temporarily unreachable:

1. Before expiration, the machine generally continues using its current address; losing contact with the DHCP server **does not automatically expire the lease immediately**.
2. At T1, the client attempts to renew with the server that previously assigned the address.
3. At T2, the client attempts to rebind using the DHCPv4 mechanism to find a suitable server.
4. If it still fails to renew by expiry, the machine must not continue using the expired address.

A machine **newly joining the network** while DHCP is unavailable may fail to obtain an address initially, whereas machines already holding valid leases continue operating temporarily. Lease duration affects tolerance to this type of outage.

### 4.4. INIT-REBOOT

A client that reboots and remembers a previously used address can try **INIT-REBOOT** to request confirmation that the address is still valid on the current network. One must not assume the old IP remains usable when the machine changes subnet/VLAN/VPN, or when the lease/client identifier has changed.

## 5. DHCPv4 Options and How to Read a Lease

| Field/Option | Meaning | Troubleshooting Check |
| --- | --- | --- |
| yiaddr | IPv4 address offered/assigned by the server in the appropriate message | Does it match the subnet and pool? |
| chaddr / Option 61 | Hardware address / client identifier | Was the identifier changed or duplicated? |
| Option 1 | Subnet Mask | Does the mask match the client's network? |
| Option 3 | Router / Default Gateway | Is the gateway in the right VLAN and reachable? |
| Option 6 | DNS servers | Are valid and trusted resolvers assigned? |
| Option 15 | Domain name | Is the correct domain suffix assigned per design? |
| Option 50 | Requested IP Address | Which address is the client requesting in the current state? |
| Option 51 | IP Address Lease Time | How long is the lease (seconds)? |
| Option 54 | DHCP Server Identifier | Which server was selected per DHCP state? |
| Option 58 | Renewal Time Value | When does the client start renewing? |
| Option 59 | Rebinding Time Value | When does the client start rebinding? |
| Option 82 | Relay Agent Information | Is the relay sending location/circuit info per policy? |

**Option 82** is typically added by a supporting relay or network device and is not a cryptographic signature authenticating the client. If relay information from an untrusted port is trusted blindly, the server may make allocation decisions based on untrusted data.

### 5.1. Valid IP Configuration Does Not Guarantee Network Functionality

Even when a client successfully receives DHCPACK:

- The assigned DNS may be broken, belong to the wrong domain zone, or reside outside permitted access zones.
- The gateway may be wrong, forward/return routes may be asymmetric or broken, or a firewall may block traffic.
- The machine may be using an address that conflicts with a statically configured device.
- NAC/802.1X may only allow traffic to certain services until authentication completes.
- A VPN, proxy, or segmentation policy may alter the path after the interface obtains an IP.

**DHCP supplies configuration parameters**; it does not guarantee application success or resource access authorization.

## 6. DHCP Relay: When the Server Resides on Another Subnet

The initial DHCPDISCOVER is typically a broadcast on the client's network; routers do not automatically forward all IPv4 broadcasts. A **DHCP relay agent** receives DHCP messages on the client network and forwards them to a DHCP server on another network as configured.

~~~mermaid
flowchart LR
    C[Client VLAN 20] -->|DHCP broadcast| R[Gateway / DHCP relay]
    R -->|Forward to server| S[DHCP server]
    S -->|Offer / ACK| R
    R -->|Forward to client| C
~~~

DHCPv4 relays typically use **giaddr** to inform the server of the client/relay-side network so the server can select the appropriate allocation subnet. Some architectures use Option 82 to append port/circuit metadata; this feature must be designed consistently across relays, switches, and servers.

### 6.1. Example of a Centralized Allocation Diagram

| Component | Illustrative Address or Data |
| --- | --- |
| Employee VLAN | **192.0.2.0/24** |
| Employee VLAN gateway/relay | **192.0.2.1** |
| Centralized DHCP server in another VLAN | **198.51.100.10** |
| Employee dynamic pool | **192.0.2.100–192.0.2.199** |
| DNS resolver | **192.0.2.53** |
| Lease duration | **8 hours** |

If the relay is not configured to forward to the server, a firewall blocks traffic between the relay and server, or the server lacks a matching scope, the client will not receive the proper lease. If the relay inserts an incorrect source network address, the server may select the wrong scope.

### 6.2. DHCP and Firewall Policy

DHCPv4 flows use client port **UDP 68** and server port **UDP 67**; relay-to-server traffic uses specific ports and addresses depending on the protocol and implementation. Policies must be applied **directionally and for the exact relay/server pairs**, rather than opening UDP 67/68 unconditionally across all VLANs.

A rule allowing employees HTTPS access to an application **does not replace** the DHCP/relay rules needed for address allocation. Conversely, the DHCP server must belong to the permitted infrastructure service group—not just any machine should be allowed to answer DHCP for all clients.

## 7. Selecting Lease Duration Based on Operational Conditions

Lease duration is a trade-off between IP reuse capability, DHCP transaction volume, and availability during server loss.

| Network | Characteristics | Duration Considerations |
| --- | --- | --- |
| Guest/event Wi-Fi | Devices join and leave continuously; pool easily occupied long-term | Can be shorter to reuse addresses; must test with real devices |
| Office workstations | Clients relatively stable and reconnect frequently | Medium/long values depending on count and server availability |
| Fixed devices | Require predictable addresses | Managed reservation or properly governed static IP |
| Short-lived VMs/devices | Continuous creation/destruction, dynamic IPAM | Integrate lease lifecycle with management systems |
| Unstable WAN networks | Intermittent loss of reachability to DHCP server | Avoid overly short leases that cause simultaneous mass expiry |

### 7.1. When Leases Are Too Short

- Clients must renew more frequently, increasing DHCP traffic and the number of events to monitor.
- Prolonged loss of connectivity to the server/relay can cause many devices to reach expiry.
- IoT devices or older firmware may exhibit unstable renewal behavior and require testing.
- When reducing lease time on the server, clients that already hold leases **do not immediately change their expiration** until they receive the new parameters.

### 7.2. When Leases Are Too Long

- Devices that have left the network may continue occupying leases until expiry or client-initiated release.
- Pools with limited IP counts can be exhausted in networks with high client churn.
- Gateway/DNS changes pushed via DHCP may propagate slowly to clients that have not yet renewed.
- Lease logs may retain clients that already left the network while their leases remain valid.

There is no single lease duration right for every subnet. Selection must account for **pool size, concurrent device count, client churn, server recovery time, network stability, and option-change requirements**.

## 8. Managing DHCP Leases with IPAM

**IP Address Management (IPAM)** manages an organization's address ranges and allocation states: subnets, pools, static addresses, reservations, devices, lease history, and DNS relationships. DHCP leases are **one important data source** for IPAM, not a user identity directory or the sole source of truth for online hosts.

### 8.1. Address Range and Calculation Example

~~~text
Subnet:           192.0.2.0/24
Gateway:          192.0.2.1
DNS resolver:     192.0.2.53
Dynamic pool:     192.0.2.100 - 192.0.2.199
Pool capacity:    199 - 100 + 1 = 100 IPv4
Lease duration:   8 hours = 28,800 seconds
Default T1:       14,400 seconds
Default T2:       25,200 seconds
~~~

Do not equate the **256 values of a /24 subnet** with the number of dynamically assignable addresses. A pool may occupy only part of the subnet and must account for unusable addresses, infrastructure addresses, reservations, exclusions, conflicts, and deployment policies.

### 8.2. Address States to Monitor

| State | Operational Meaning | Notes |
| --- | --- | --- |
| Available / free | Can be assigned per policy | Depends on actual server state |
| Offered / pending | Offer issued or allocation in progress | Does not prove the client received the IP |
| Active / leased | Lease recorded as valid by server | Does not prove the client is still online |
| Reserved | Set aside for a configured client identifier | Not necessarily an active lease |
| Declined / conflict | IP suspected of being in conflict | Requires investigation before re-allocation |
| Expired / reclaimed | Lease expired and eligible for reclamation | Reclamation timing depends on product |

For example, with **100 addresses** in a pool and **78 active leases**, active lease utilization of pool capacity is **78%**. This is not necessarily the proportion of usable addresses remaining: some IPs may be reserved, conflicted, or not yet reclaimed. Reporting must distinguish **active utilization** from **free allocatable addresses**.

### 8.3. Metrics Worth Tracking

1. Actual allocatable pool capacity and hourly/daily peak usage.
2. Counts of active, offered, expired, declined/conflict, and reserved leases.
3. Frequency of DHCPDISCOVER/DHCPREQUEST, DHCPACK/DHCPNAK ratio, and out-of-IP errors.
4. Renewal/rebinding failures, scope latency, and count of clients nearing expiry.
5. Status of relays, servers, HA/failover, replication, and indicators of duplicate assignment.
6. Synchronization across DHCP, IPAM, NAC, switches/Wi-Fi controllers, and DNS.

### 8.4. Leases and Dynamic DNS

Some environments integrate DHCP with **Dynamic DNS (DDNS)** to update hostnames/IPs and **A/PTR** records as appropriate. If an address is reused before the stale record is updated, DNS or application logs may associate a hostname with an IP whose owner has changed.

DNS record creation and deletion depend on **policies, update permissions, TTL, caching, and DHCP/DNS software**. Do not assume every DNS record changes instantaneously whenever a lease is re-allocated.

## 9. DHCPv6 and SLAAC: Do Not Apply DHCPv4 Rules Verbatim

**DHCPv6** handles address/configuration assignment in stateful models and uses **SOLICIT, ADVERTISE, REQUEST, REPLY** messages in its typical flow (with protocol-permitted variants). However, IPv6 also provides **Stateless Address Autoconfiguration (SLAAC)**, in which devices generate addresses themselves based on **Router Advertisements (RA)** rather than necessarily obtaining an address lease from DHCPv6.

| Attribute | DHCPv4 | DHCPv6 / IPv6 |
| --- | --- | --- |
| UDP client/server | **68 / 67** | **546 / 547** |
| Address allocation | DHCPDISCOVER → OFFER → REQUEST → ACK | DHCPv6 SOLICIT → ADVERTISE → REQUEST → REPLY when stateful |
| Identification | chaddr/MAC and client-dependent Client Identifier | **DUID, IAID**, Identity Association |
| Allocated resource | IPv4 address lease | Can be **IA_NA/IAADDR** or delegated prefix **IA_PD** |
| Renewal | RENEWING, REBINDING with DHCPv4 T1/T2 | RENEW/REBIND per IA T1/T2; semantics per **RFC 8415** |
| Default gateway | Router Option 3 | **Router Advertisement** provides default router in typical models |
| Self-configured address | No SLAAC mechanism | **SLAAC** can operate without a DHCPv6 address lease |
| Lifetime | IPv4 lease duration | IAADDR or prefix preferred/valid lifetimes must be respected |

### 9.1. Stateful DHCPv6

When assigning IPv6 via stateful DHCPv6, clients use identities such as **DUID** and **IAID**, **Identity Association** structures, and corresponding lifetimes. The **T1/T2** times for renewing an IA must be distinguished from the **preferred lifetime / valid lifetime** of the assigned address.

**Do not take DHCPv4's 50% and 87.5% ratios and impose them as rigid rules on every DHCPv6 lease.** Handling of lifetimes, T1/T2, and messages follows RFC 8415 and actual configuration.

### 9.2. SLAAC and Stateless DHCPv6

SLAAC configures IPv6 addresses from RA information and the client's address-generation mechanism. Devices can obtain DNS/other settings via an appropriate mechanism **without a DHCPv6 address-assignment lease**. The M/O flags in RAs relate to signaling DHCPv6 usage, but per-client behavior and network architecture must be verified.

With IPv6, do not expect DHCPv6 to supply the default router like DHCPv4 Option 3; that is a key role of **Router Advertisement**.

### 9.3. DHCPv6 Prefix Delegation

A router/client can be delegated an **IPv6 prefix** via **IA_PD** for use on downstream networks. A delegated prefix has a lifecycle and a broader impact than assigning one IP to a laptop: when the prefix changes, downstream subnets/devices and associated routes/firewalls may require updates.

### 9.4. Dual-Stack and Security

Configuring DHCP snooping for IPv4 alone **does not automatically protect** DHCPv6 and RA flows. One must check DHCPv6 Guard/RA Guard, IPv6 DNS sources, IPv6 firewall policies, and infrastructure monitoring capabilities. A rogue RA can affect the IPv6 default route even when DHCPv4 operates normally.

## 10. Security Risks Related to DHCP Leases

### 10.1. Rogue DHCP Server

A **rogue DHCP server** is a machine issuing unauthorized DHCP configurations within a network scope. It can supply an incorrect default gateway or DNS, causing devices to lose service access or routing part of their traffic through an untrusted path. A misconfigured legitimate DHCP server can produce similar consequences without malicious intent.

**Mitigations:** maintain a list of trusted DHCP servers/relays; control uplinks and switch access ports; enable DHCP snooping where supported by the platform; monitor unexpected OFFER/ACK packets and Server Identifiers. Do not test DHCP from just one machine: a rogue server may only appear in a single VLAN or location.

### 10.2. DHCP Starvation and Pool Exhaustion

**DHCP starvation** refers to intentionally exhausting address allocation capacity by generating more allocation requests or spoofed client identifiers than expected. Pool exhaustion can also occur **completely legitimately** due to too many devices, overly long lease durations, undersized scopes, or mass VM provisioning.

**Mitigations:** monitor free allocatable addresses, rapid spikes in new leases, unusual client ID counts, rate-limit DHCP traffic on access ports if supported by devices, and enforce port-access controls. Do not classify every DHCP spike as an attack without checking event schedules, guest Wi-Fi activity, or system deployments.

### 10.3. IP Conflict and Client Identifiers

Address duplication can result from a machine using a **static IP inside the dynamic pool**, multiple uncoordinated servers, broken failover state, or flawed allocation. Clients can detect conflicts via IPv4 Address Conflict Detection mechanisms and report **DHCPDECLINE** when appropriate.

**Mitigations:** manage exclusions/reservations through IPAM, investigate addresses in conflict/declined state, and cross-check switch MAC tables and lease history. Avoid mass-deleting leases in production to "free IPs" before assessing impact.

### 10.4. DHCP Snooping, DAI, IP Source Guard, and NAC

| Mechanism | How It Helps | Limitations or Caveats |
| --- | --- | --- |
| **DHCP snooping** | Distinguishes trusted/untrusted ports and blocks DHCP server replies from unauthorized sources; can build bindings | Misconfiguring trusted uplinks/relays can block legitimate DHCP |
| **Dynamic ARP Inspection (DAI)** | Validates ARP against bindings or trusted source info | Statically configured devices may require separate handling |
| **IP Source Guard** | Restricts IP/MAC usage on access ports per bindings/policy | Depends on switch capabilities and lease lifecycle |
| **802.1X / NAC** | Authenticates and/or assigns roles/zones to devices/users | Requires designing port authorization order, VLANs, and client DHCP acquisition |
| **RA Guard/DHCPv6 Guard** | Restricts unapproved IPv6 RA/DHCPv6 sources | Must test network and IPv6 device compatibility |

These features do not equate to a complete defense suite for every protocol. For example, **DHCP snooping only assists DHCP control on enforcing infrastructure**; it does not replace WAF, IDS/IPS, host firewalls, or application authentication.

### 10.5. Lease History in Security Investigations

For an IDS/IPS event at time **T**, analyzing a source IP requires querying lease history **at that exact time T**, along with subnet, VLAN, client identifier/MAC, and network location if available. An IP can be re-allocated after lease expiry; a client can also change MAC addresses when switching networks.

To improve attribution confidence, correlate:

- DHCP server/relay logs with timestamps and server identity.
- Switch MAC/port tables, Wi-Fi controller, or NAC/802.1X records.
- VPN/identity logs and asset inventory.
- DNS history, host telemetry, firewall logs, and VLAN-change records.

**Do not use a current IP assignment to automatically attribute a past event to a user.** Time synchronization, log access protection, and data retention policies are essential parts of the investigation process.

## 11. Observing DHCP Leases on Operating Systems and Infrastructure

The steps below prioritize **read-only** inspection. They are intended for your own machine or lab/production environments you are authorized to administer, without requiring traffic generation that exhausts pools or standing up fake DHCP servers for testing.

### 11.1. Windows Client

~~~powershell
# View DHCP Enabled, IPv4, mask, gateway, DNS, DHCP server
# and Lease Obtained / Lease Expires (when available).
ipconfig /all

# IP and interface details from PowerShell.
Get-NetIPConfiguration
Get-NetIPInterface
~~~

If the network adapter uses a static IP, is disabled, or has no DHCPv4 lease, you will not see the full set of fields shown for a DHCP-configured adapter. When troubleshooting, verify the **correct interface**: Wi-Fi, Ethernet, VPN, and virtual adapters may have different configurations.

Commands such as **ipconfig /release** and **ipconfig /renew** alter IP state and can drop remote sessions. Do not use them as the first diagnostic step on production machines lacking a recovery path.

### 11.2. Linux Client

~~~bash
# View current IPv4 addresses and routes.
ip -4 addr show
ip -4 route

# For systems using NetworkManager:
nmcli -f GENERAL,IP4,DHCP4 device show

# For systems using systemd-resolved:
resolvectl status
~~~

Not every Linux system uses NetworkManager, systemd-resolved, or a common lease-file path. Some hosts use systemd-networkd, cloud-init, another DHCP client, or container network namespaces; identify the **actual network management mechanism** before interpreting output.

### 11.3. Capturing DHCPv4 on an Authorized Lab Interface

~~~bash
# Only on a lab interface where traffic collection is authorized.
# Replace <lab-iface> with the actual interface.
sudo tcpdump -i <lab-iface> -nn -vv 'udp port 67 or udp port 68'
~~~

In captured traffic, inspect **message type, Server Identifier, Client Identifier, requested IP, lease time, T1/T2, giaddr, and network options**. Not seeing packets on one interface capture **does not prove there is no DHCP on another subnet**; one must verify the observation point, broadcast/relay path, and mirror/SPAN configuration if needed.

### 11.4. DHCP Server/IPAM

On the management interface of an authorized server, inspect:

1. Scopes, pools, exclusions, and reservations.
2. Active, offered/pending, expired, and declined/conflict leases.
3. Allocation failure events due to pool exhaustion.
4. Server identity, relay/giaddr, and Option 82 if applicable.
5. Lease duration and T1/T2 parameters if configurable in the product.
6. HA/failover replication and communication errors.
7. Dynamic DNS updates and IPAM reconciliation.

Do not assume all products share the same states or administrative commands. Logs only reflect observations from **one specific system** and must be cross-checked against clients and the network path.

## 12. Symptom-Based Troubleshooting

~~~mermaid
flowchart TD
    A[Client lacks expected IP] --> B{Link / VLAN / NAC correct?}
    B -->|No| C[Check interface, switch, Wi-Fi, 802.1X]
    B -->|Yes| D{Discover / Request reaches relay or server?}
    D -->|No| E[Check client DHCP, snooping, relay, UDP]
    D -->|Yes| F{Server offers / ACKs right subnet?}
    F -->|No| G[Check scope, pool, HA, relay / server logs]
    F -->|Yes| H{Client can use the address?}
    H -->|No| I[Check NAK, conflict, client ID, and expiry]
    H -->|Yes| J[Check gateway, DNS, route, firewall, services]
~~~

### 12.1. Failing to Obtain an IPv4 Address

A machine may lack a usable IPv4 address or fall back to **169.254.0.0/16** (IPv4 link-local) when it fails to receive an expected IPv4 configuration. That **does not independently prove** the DHCP server is down.

**Check:** interface link status, correct VLAN and NAC state, DHCP client enabled, Discover reaching relay/server, Offer returning to client, available pool addresses, and whether DHCP snooping is erroneously blocking replies.

### 12.2. Assigned an IP from the Wrong Subnet

**Possibilities:** wrong VLAN assignment, rogue DHCP server, incorrect relay giaddr/Option 82, or a server policy selecting the wrong scope. Compare the switch VLAN against the received gateway, Server Identifier, DHCPACK, scope, and DNS/router options.

Do not apply a "temporary fix" by widening the subnet mask or opening all ACLs before determining which network the client actually belongs to.

### 12.3. Losing Connectivity After Several Hours

**Possibilities:** DHCP server/relay unreachable at T1/T2, firewall blocking renewal, machine roamed across networks while retaining old settings, overly short lease, or failover error. Inspect **Lease Obtained/Expires**, server identity, DHCPREQUEST/ACK messages, and transmission paths at the relevant timestamps.

If failures affect an entire VLAN simultaneously, prioritize checking the relay/scope/network path; if only one machine is affected, check client ID, OS, and driver.

### 12.4. Pool Statistics Show Available IPs Yet Clients Report Exhaustion

**Possibilities:** dynamic pool is smaller than assumed, addresses are reserved/excluded, declined/conflicted, or reclamation has not run; HA synchronization is skewed. Verify the count of **free allocatable addresses**, not just the active lease count.

### 12.5. DHCPACK Succeeds Yet DNS Fails

**Possibilities:** incorrect DNS resolver in Option 6, failed DNS server, firewall blocking UDP/TCP 53, wrong DNS zone, or unsynchronized DDNS records. This is a configuration/connectivity failure **distinct from lease expiry**.

### 12.6. Two Devices Share the Same IP

**Possibilities:** static IP overlapping the pool, duplicate allocation across HA/scopes, or client/system conflict detection failing to catch it in time. Cross-check DHCP server history, ARP/neighbor tables, switch MAC tables, reservations, and IPAM before changing addresses or deleting leases.

## 13. High-Availability Design and Change Management

### 13.1. Failover and Redundancy

Networks with multiple VLANs and critical clients require an appropriate DHCP redundancy strategy: **vendor-supported** server HA/failover, relays with paths to operational servers, replication health monitoring, and a recovery plan.

**Do not allow two independent DHCP servers to arbitrarily serve overlapping addresses from the same pool** without synchronization or explicit address partitioning. Inconsistent configuration can cause duplicate assignments, especially during split-brain.

### 13.2. Changing Lease Time, Router, or DNS

1. Inventory clients, scopes, owners, current options, and application dependencies.
2. Confirm subnets, relays, firewalls, DNS, IPAM, and HA align with the new design.
3. Test in a lab/pilot VLAN with both newly connecting clients and clients holding existing leases.
4. Roll out on schedule with a configuration rollback plan and pre/post-change logging.
5. Monitor renewals and confirm clients adopt new options as leases renew/reconfigure.

Do not assume changing Option 3/6 on the server will immediately update routes or DNS on **every** online client. Reconfiguration timing depends on the lease and OS behavior.

### 13.3. Managing Historical Data

DHCP lease logs can contain MAC addresses, hostnames, client identifiers, and timestamps of when devices appeared on the network. Grant read/write access only to appropriate roles, enforce log retention limits, synchronize timestamps, and restrict unnecessary exposure of device lists.

## 14. Practice Scenario

**Context:** employee network **192.0.2.0/24** uses dynamic pool **192.0.2.100–192.0.2.199** (100 IPs). A centralized DHCP server sits on another subnet via relay, gateway **192.0.2.1**, lease duration **8 hours**. Laptop A receives DHCPACK at **08:00** for **192.0.2.110**. The path between the relay and server is disrupted from **11:30 to 15:30**.

Assume T1/T2 use standard DHCPv4 default ratios:

| Time | Behavior / Expectation |
| --- | --- |
| 08:00 | A holds a valid lease; expected expiry 16:00 |
| 11:30 | Relay–server path interrupted; A's lease has not expired |
| 12:00 | T1: begins renewal attempts; server unreachable |
| 15:00 | T2: begins rebind attempts; server still unreachable |
| 15:30 | Network path recovers; A has an opportunity to receive DHCPACK before expiry |
| 16:00 | If no renewal confirmation is received, the old lease expires and A must stop using that IP |

**Self-check questions:**

1. Why does A not necessarily lose its IP immediately at 11:30?
2. Calculate T1, T2, and expiry for a lease starting at 08:00 with an 8-hour duration.
3. What problem might Laptop B—newly arriving on the VLAN at 13:00—face compared to Laptop A?
4. If A receives a renewal DHCPACK at 15:40, must it stop using the IP at 16:00?
5. Why must the firewall between the relay and server permit appropriate DHCP traffic even though employee applications use HTTPS?
6. If A receives a valid address but DNS fails, is that automatically a lease expiry error?
7. Several machines in the VLAN receive an unfamiliar gateway: what causes should be investigated?
8. Why might a total of 100 visitors over the course of a day not necessarily exhaust a 100-address pool?
9. Why is Laptop A's IP today insufficient to identify who used that IP in last week's logs?
10. When deploying dual-stack, what control layers must be added beyond DHCPv4 snooping?

**Hints:** (1) A's lease is still valid. (2) T1=12:00, T2=15:00, expiry=16:00. (3) B may fail to obtain a new IP while the server is unreachable. (4) No, if the renewal ACK grants a new valid duration. (5) DHCP/relay is a separate infrastructure UDP flow. (6) No; check DNS Option 6, resolver, and routing. (7) Rogue DHCP, wrong VLAN/relay/scope. (8) Depends on concurrent device count, expiry timing, and reuse. (9) IPs can be re-allocated. (10) DHCPv6, RA/SLAAC, DHCPv6 Guard/RA Guard, and IPv6 firewalling.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Receiving DHCPOFFER means IP assignment is complete." | Typically REQUEST/ACK and address verification are required. |
| "An IP is permanently bound to one MAC." | Addresses and client identifiers can change; IPs are re-allocated over time. |
| "T1 is when the lease expires." | T1 is the renewal milestone; expiry is a separate milestone. |
| "Failing to renew at T1 makes the client lose its IP immediately." | While the lease remains valid, the client can keep using it and attempt rebinding. |
| "A reservation is a static IP configured on the client." | Reservations are administered on the server and still use DHCP. |
| "DHCPACK proves a device is securely authenticated." | DHCP does not replace NAC/802.1X, firewalls, or application authentication. |
| "DHCPv6 provides the default gateway like IPv4 Option 3." | IPv6 uses Router Advertisements to provide the default router. |
| "SLAAC always involves a DHCPv6 address lease." | SLAAC can operate without stateful DHCPv6. |
| "Shorter leases are always better." | Overly short leases cause excessive renewals and increase risk during server outages. |
| "Active leases equal the number of online devices." | Clients that left the network may still hold unexpired leases. |
| "Having DHCP snooping means no DNS protection is needed." | Rogue DNS/RA, DNS servers, and application permissions are separate layers. |
| "Capturing once and seeing no DHCP means the server is dead." | It may be due to a wrong observation point or clients still holding valid leases. |

## 16. Summary

A **DHCP lease** is a mechanism for distributing and managing time-bounded rights to use an IP address. For DHCPv4, one must understand **DORA**, the **BOUND → RENEWING (T1) → REBINDING (T2) → expiry** lifecycle, along with scopes, pools, reservations, relays, and address allocation history in IPAM.

For network security, it is essential to prevent **rogue DHCP**, monitor **DHCP starvation/pool exhaustion**, control **IP conflicts**, and protect trusted boundaries using DHCP snooping/NAC alongside firewall policies. For IPv6/dual-stack networks, **DHCPv6, Router Advertisements, and SLAAC** must be understood separately. Lease logs are a useful correlation source for IDS/IPS and investigations, but are meaningful only when tied to the **exact timestamp** and cross-referenced with other identity sources.

Within **SECURITY_NETWORK_SECURITY**, accurate lease management provides reliable foundational data for segmentation, firewalls, VPNs, DNS protection, and traffic monitoring, reducing operational errors and improving traceability during incidents.

### References

- **RFC 2131 — Dynamic Host Configuration Protocol:** lease lifecycle, DHCPv4, and renewal/rebinding.
- **RFC 2132 — DHCP Options and BOOTP Vendor Extensions:** DHCPv4 options such as router, DNS, lease time, and Server Identifier.
- **RFC 3046 — DHCP Relay Agent Information Option:** DHCPv4 Option 82.
- **RFC 5227 — IPv4 Address Conflict Detection:** IPv4 address conflict detection rules.
- **RFC 5737 — IPv4 Address Blocks Reserved for Documentation:** documentation addresses used in examples.
- **RFC 8415 — Dynamic Host Configuration Protocol for IPv6 (DHCPv6):** IA_NA, IA_PD, lifetimes, message types, and renew/rebind procedures.
- **RFC 4862 — IPv6 Stateless Address Autoconfiguration:** SLAAC and address states/lifetimes.
- **RFC 4861 — Neighbor Discovery for IPv6:** Router Advertisements and IPv6 router information.
