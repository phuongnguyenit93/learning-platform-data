# DHCP, IPv6 Autoconfiguration, and Network Address Setup

A device wishing to exchange data over an IP network needs an address matching the network it connects to, knowledge of how to send packets to other networks, and information needed to reach services such as DNS. These parameters can be configured manually or assigned automatically. In IPv4 networks, DHCP is the prevailing mechanism for assigning addresses and network parameters. In IPv6, devices can self-generate addresses via SLAAC, obtain additional settings via DHCPv6, or combine both.

This lesson explains how a workstation receives network configuration, how routers advertise IPv6 prefixes, how devices check for duplicate addresses, and how to diagnose failures in autoconfiguration. The examples use documentation address ranges such as `192.0.2.0/24` and `2001:db8::/32`; do not use these addresses for configuring live Internet networks.

## 1. Information a Device Needs to Join an IP Network

A network interface may require the following parameters:

- **IP address and prefix:** defines the interface's address and the network segment it belongs to. For IPv4, the prefix is commonly written in CIDR notation like `/24` or as a subnet mask like `255.255.255.0`. For IPv6, the prefix is commonly written like `/64`.
- **Default gateway:** the next-hop router to which the device sends packets when the destination does not lie on directly connected networks.
- **DNS resolver:** a server that resolves domain names to IP addresses and may provide other record types.
- **Validity lifetime:** in dynamic configuration, an address or prefix may include a lease or lifetime so the device knows when to renew or stop using it.
- **Other operational parameters:** such as domain search lists, MTU, or time servers, depending on protocol and network policy.

For example, a workstation in an IPv4 network may be configured as follows:

| Parameter | Example value | Meaning |
|---|---|---|
| IPv4 address | 192.0.2.25 | Host's address |
| Prefix | /24 | Local network is 192.0.2.0/24 |
| Default gateway | 192.0.2.1 | Router to reach other networks |
| DNS resolver | 192.0.2.53 | Name resolution server |

If a machine has only an IP address without a default route, it can communicate with some devices on the same network but does not know where to send packets bound for external networks. Without DNS, accessing hosts by IP address can still work while domain-name access fails.

### 1.1. Manual configuration and automatic configuration

**Static (manual) configuration** sets parameters directly on the device or via configuration management systems. This suits routers, servers, infrastructure equipment, and places requiring stable addresses. Administrators must prevent address collisions and keep gateways, DNS, and prefixes synchronized across devices.

**Dynamic (automatic) configuration** lets devices obtain information from servers or routers. DHCPv4 and DHCPv6 assign parameters per policy; SLAAC allows devices to self-generate IPv6 addresses from prefixes advertised by routers.

Automatic configuration reduces manual effort and supports centralized management. However, it depends on servers, relays, router advertisements, VLANs, security policies, and lease lifetimes. A device may retain old settings for a while after a server or link fails, making lease and route state inspection critical.

## 2. DHCPv4: Dynamic Addressing for IPv4

### 2.1. Role of DHCP

Dynamic Host Configuration Protocol version 4 (DHCPv4) allows clients to receive an IPv4 address and configuration parameters from a DHCP server. The server typically manages an address pool per subnet and can supply options such as subnet mask, router, DNS resolver, domain name, and lease duration.

DHCPv4 uses UDP:

| Component | UDP port |
|---|---:|
| DHCP server | 67 |
| DHCP client | 68 |

When a client lacks an IPv4 address, it typically broadcasts on the local network because it does not yet know the DHCP server's address. Routers do not automatically forward these broadcasts to other subnets. For clients in another subnet to use a centralized DHCP server, the network typically needs a DHCP relay agent.

### 2.2. The DORA cycle

The basic lease-allocation flow is commonly described by four DORA messages:

1. **Discover:** the client broadcasts DHCPDISCOVER to locate servers.
2. **Offer:** one or more servers send DHCPOFFER, proposing an address and parameters.
3. **Request:** the client sends DHCPREQUEST to select one offer and notify the chosen server.
4. **Acknowledge:** the selected server sends DHCPACK to confirm the lease and configuration.

Typical exchange diagram within a single subnet:

    DHCP client                         DHCP server
         |                                   |
         |------ DHCPDISCOVER (broadcast) -->|
         |                                   |
         |<--------- DHCPOFFER --------------|
         |                                   |
         |------ DHCPREQUEST (broadcast) --->|
         |                                   |
         |<---------- DHCPACK ---------------|
         |                                   |
         |       Use leased address          |

Messages may be sent via broadcast or unicast depending on client state, packet flags, and network capabilities. DORA describes the common flow when a client requests a new lease; rebooting with an existing lease or renewing a lease can skip certain steps.

DHCPREQUEST during server selection is normally broadcast so all servers that sent offers learn which offer the client accepted. Unselected servers can reclaim their temporarily reserved offers.

### 2.3. Leases and address renewal

DHCPv4 addresses are granted as leases—permission to use an address for a bounded period. A client must renew before the lease expires if it wishes to keep using the address.

DHCPv4 typically uses two timer milestones:

- **T1 (renewal time):** the client starts requesting renewal from the server that granted the lease, usually via unicast. If still reachable, the server can return DHCPACK to extend the lease.
- **T2 (rebinding time):** if renewal has not succeeded by T1, the client enters rebinding and may broadcast DHCPREQUEST to reach any suitable server able to extend the lease.

If no server responds and the lease expires, the client must stop using that address and restart configuration. In many implementations, T1 defaults to around 50% of the lease and T2 to around 87.5% when the server does not specify different values. These are common defaults, not rigid timings across all setups.

Conceptual state cycle:

    BOUND
      |
      | reaches T1
      v
    RENEWING ---- DHCPACK ----> BOUND (new lease)
      |
      | reaches T2 if unrenewed
      v
    REBINDING ---- DHCPACK ---> BOUND (new lease)
      |
      | lease expires
      v
    reconfigure address

A client may send DHCPRELEASE when proactively releasing an address, such as before disconnecting. Not every shutdown sends a release; leases can remain active until expiration.

### 2.4. Pools, reservations, and DHCP options

Administrators usually configure a scope or pool per subnet. Example:

- Subnet: 192.0.2.0/24.
- Gateway: 192.0.2.1.
- DNS: 192.0.2.53.
- Dynamic pool: 192.0.2.100 to 192.0.2.199.
- Infrastructure and server addresses are excluded from the dynamic pool.

A **reservation** binds a specific address to a client identifier, typically based on a MAC address or client ID. Reservations still use DHCP to deliver settings, but the address stays consistent by policy. This differs from configuring a static address directly on the device.

Key options:

| Option | Content |
|---|---|
| 1 | Subnet mask |
| 3 | Router / default gateway |
| 6 | DNS server |
| 15 | Domain name |
| 51 | IP address lease time |
| 53 | DHCP message type |
| 54 | DHCP server identifier |
| 58, 59 | T1 and T2 |

Not every server sends every option. Clients must handle configuration according to the options actually received and OS policy.

### 2.5. DHCP relay across subnets

A DHCP relay forwards DHCP requests from a client's subnet to a server on another subnet. The relay receives broadcasts on the client-facing interface, relays the message to the server, and supplies source-subnet info, typically via the `giaddr` field or corresponding relay metadata.

The server uses this info to select the right scope. Replies are forwarded back to the client's subnet by the relay. Thus, if a VLAN fails to obtain addresses, inspect both the relay and the path to the server, not just the DHCP server itself.

A relay is not a router blindly forwarding arbitrary broadcasts. It executes a specific DHCP forwarding role and must be configured with the right interface, server address, and security policy.

### 2.6. Duplicate addresses and allocation failures

If a client detects that an assigned address is already in use by another device, it can send DHCPDECLINE to inform the server of the conflict. The server can temporarily exclude the address from the pool for investigation. Conflict detection and handling depend on client, server, and network environment.

Common causes of DHCPv4 failures:

- DHCPDISCOVER never reaches the server due to wrong VLAN, cabling, Wi-Fi, or blocked broadcasts.
- Wrong DHCP relay address, missing helper configuration, or relay placed on the wrong interface.
- Address pool exhausted or scope subnet mask mismatch.
- Unauthorized (rogue) DHCP server handing out addresses on the same network.
- DHCP snooping or ACLs blocking legitimate DHCP packets.
- Client retaining stale leases, changed client identifiers, or broken interface config.

A self-assigned address in `169.254.0.0/16` is usually IPv4 link-local (APIPA). It allows limited communication on the same link when DHCP configuration fails, but does not provide a gateway to reach other IP networks.

## 3. IPv6: Addresses, Prefixes, and Autoconfiguration Mechanisms

### 3.1. Address types to recognize

IPv6 uses 128-bit addresses and includes several address types serving distinct scopes:

- **Global unicast:** globally routable addresses depending on allocated prefix and network policy.
- **Link-local:** typically in `fe80::/10`, used on a single link for Neighbor Discovery, Router Advertisements, and control protocols. Routers do not forward link-local packets onto other links.
- **Unique local address (ULA):** in `fc00::/7`, typically used internally and not routed on the public Internet by standard design.
- **Multicast:** sent to a group of interfaces; IPv6 uses multicast instead of broadcast.
- **Loopback:** `::1`, representing the device itself.

An IPv6 interface commonly holds multiple addresses simultaneously, such as one link-local plus one or more global unicast or ULA addresses. Addresses can be in tentative, preferred, deprecated, or invalid states depending on checks and lifetimes.

The IPv6 prefix identifies the network portion. On LANs using SLAAC, `/64` prefixes are standard because the remaining 64 bits commonly serve as the interface identifier. Do not assume every type of IPv6 network must use `/64`; the appropriate prefix depends on purpose, subnet design, and protocol requirements.

### 3.2. Neighbor Discovery and Router Advertisement

IPv6 uses ICMPv6 Neighbor Discovery Protocol (NDP) to locate routers, discover devices on the same link, and verify neighbor reachability. Key messages include:

- **Router Solicitation (RS):** host queries routers on the link to receive configuration info promptly.
- **Router Advertisement (RA):** router advertises its presence, router lifetime, prefixes, configuration flags, and network parameters.
- **Neighbor Solicitation (NS):** used for link-layer address resolution or duplicate address checks.
- **Neighbor Advertisement (NA):** responds with neighbor info or announces an address is already in use.

When an interface comes up, the host typically creates a link-local address first, runs Duplicate Address Detection (DAD), and may send RS to request an RA. Routers also send periodic RAs to the all-nodes multicast group. An RA may carry multiple Prefix Information Options and other parameters.

The IPv6 default router is learned via Router Advertisement. DHCPv6 normally does not supply a default gateway; therefore, a host with a DHCPv6-assigned IPv6 address still needs RAs to learn its default router.

### 3.3. Flags in Router Advertisements

Several flags and fields in an RA determine how hosts configure themselves:

| Flag / field | Meaning |
|---|---|
| M (Managed address configuration) | Indicates hosts should use stateful DHCPv6 to obtain addresses |
| O (Other configuration) | Indicates hosts can use DHCPv6 to obtain additional configuration info |
| A (Autonomous) in Prefix Information Option | Allows hosts to use that prefix to self-generate addresses via SLAAC |
| L (On-link) in Prefix Information Option | Indicates addresses in the prefix are considered on the same link |
| Router Lifetime | Duration for which the router may be treated as a default router |

M and O are flags in the RA itself; A and L reside inside each Prefix Information Option. Read their locations carefully because one RA can advertise multiple prefixes with differing flags.

Common configurations:

- **SLAAC:** prefix has A=1; host self-generates addresses. DNS can be supplied via RDNSS in the RA or another mechanism.
- **SLAAC with stateless DHCPv6:** host creates addresses via SLAAC, while O=1 signals DHCPv6 can be queried for DNS or other settings.
- **Stateful DHCPv6:** M=1 signals hosts to use DHCPv6 for addresses; SLAAC may still be permitted for a prefix if the RA sets A=1.

The M/O flags serve as hints to clients, while exact behavior depends on OS and network policy. Do not assume setting M=1 automatically disables all SLAAC mechanisms on an interface.

## 4. SLAAC: Stateless IPv6 Address Autoconfiguration

### 4.1. Basic workflow

Stateless Address Autoconfiguration (SLAAC) enables a host to self-generate an IPv6 address from a prefix advertised by a router. The host does not need a DHCPv6 server tracking per-host address leases.

Typical sequence:

1. The interface generates a link-local address in `fe80::/10`.
2. The host runs DAD on the link-local address to check for duplicates.
3. The host sends a Router Solicitation to the all-routers multicast group or waits for a periodic RA.
4. The router sends an RA containing prefixes, prefix lifetimes, router lifetime, and flags.
5. If a prefix permits SLAAC (A=1), the host forms an address by combining the prefix with an interface identifier using an OS-supported method.
6. The host runs DAD on the new address before normal use.
7. The host installs a default route if the RA advertises a router with nonzero Router Lifetime, and applies DNS or other info if provided.

Interface identifiers can be generated in multiple ways. EUI-64 was once common for deriving identifiers from MAC addresses, but modern operating systems frequently use privacy-preserving stable addresses or temporary addresses to limit device tracking. Thus, you cannot always infer a MAC address from the host portion of an IPv6 address.

### 4.2. Preferred lifetime and valid lifetime

A Prefix Information Option in an RA can carry two lifetimes:

- **Preferred lifetime:** period during which the address is preferred for initiating new connections.
- **Valid lifetime:** period during which the address remains valid for use.

When preferred lifetime expires while valid lifetime remains, the address becomes deprecated. Existing connections may continue using it, while applications should prefer another preferred address for new connections per address-selection rules.

When valid lifetime expires, the address is invalid and must no longer be used. Lifetimes allow networks to rotate prefixes or transition addresses smoothly without abruptly breaking all active connections.

### 4.3. Duplicate Address Detection (DAD)

DAD verifies whether a proposed IPv6 address is already used by another node on the same link. The host sends a Neighbor Solicitation with the unspecified source address (`::`) to the corresponding solicited-node multicast address. If a reply indicates the address is in use, the host detects a conflict and must not use that address normally.

DAD can be applied to link-local and other unicast addresses before transitioning to preferred state. It can be disabled or tuned in certain specialized environments, though doing so requires weighing duplicate-address risks.

DAD is not an identity authentication mechanism. It only checks for signs of another node using the address on the link at check time; Neighbor Discovery spoofing or later conflicts require other protections.

### 4.4. Advantages and limitations of SLAAC

Advantages of SLAAC:

- No DHCPv6 server needed to maintain per-host leases.
- Hosts can self-configure rapidly upon receiving an RA.
- Routers advertise prefixes and default routes centrally.
- Supports multiple addresses per interface and lifetime-driven prefix renumbering.

Limitations to keep in mind:

- Administrators have less centralized tracking of individual SLAAC addresses than with stateful DHCPv6.
- Device tracking and stable addressing must rely on NDP logs, endpoint management systems, or other mechanisms.
- SLAAC depends on RAs and NDP on the link; if required ICMPv6 packets are blocked, configuration can fail.
- DNS is not always included in RAs; RDNSS, DHCPv6, or another DNS distribution mechanism is needed.
- Temporary privacy addresses can rotate, impacting logs and address-based access rules.

## 5. DHCPv6: Assigning IPv6 Addresses and Parameters

### 5.1. Role and protocol ports

DHCPv6 can assign IPv6 addresses statefully, or supply only supplementary settings when hosts already have SLAAC addresses (stateless). DHCPv6 also supports delegating prefixes to routers or network devices via Prefix Delegation.

DHCPv6 uses UDP:

| Component | UDP port |
|---|---:|
| DHCPv6 client | 546 |
| DHCPv6 server and relay | 547 |

Clients and servers typically communicate over link-local multicast using group `ff02::1:2` (all DHCP relay agents and servers). Relays forward messages between client and server links, analogous to DHCPv4 relays but using DHCPv6-specific formats and mechanisms.

### 5.2. Stateful DHCPv6

In stateful mode, the server manages IPv6 address leases for clients. Basic flow:

1. Client sends **Solicit** to find servers.
2. Server responds with **Advertise** proposing configuration.
3. Client sends **Request** to pick a server and request addresses.
4. Server sends **Reply** assigning addresses and lease metadata.

Some environments support Rapid Commit, shortening the exchange so a client sends Solicit requesting rapid commit and the server answers directly with Reply if supported. Both client and server must agree to support it.

DHCPv6 uses identifiers such as DUID (DHCP Unique Identifier) to identify clients or servers and IAID (Identity Association Identifier) to distinguish address groups/associations on a client. `IA_NA` typically represents a group of non-temporary unicast addresses assigned to an interface.

### 5.3. Stateless DHCPv6

In stateless mode, hosts generate addresses via SLAAC and send a DHCPv6 Information-request to ask servers for extra settings such as DNS resolvers or domain search lists. The server returns a Reply with the requested options.

For example, a network may configure:

- Prefix Information Option with A=1 so hosts create SLAAC addresses.
- Flags M=0 and O=1 in the RA instructing hosts to fetch other parameters via DHCPv6.
- A DHCPv6 server returning DNS resolvers and domain search lists.

This combines self-generated addressing with centralized management of select configuration parameters. DNS can also be advertised directly inside RAs via the Recursive DNS Server (RDNSS) option, depending on router and host support.

### 5.4. Prefix Delegation

DHCPv6 Prefix Delegation (DHCPv6-PD) allows a router or edge device to receive a prefix from an ISP or management server. The receiving device can split it into smaller subnets and advertise them on internal links.

For example, a home router receives a `/56` prefix. It can allocate `/64` prefixes to its main LAN, guest network, and IoT network. The router advertises each `/64` via RAs so hosts self-configure via SLAAC, or uses DHCPv6 per policy.

Prefix Delegation is not the same as assigning a single host address. It delegates an address block so the receiving device can manage addressing for downstream networks. The router must track preferred/valid lifetimes of the delegated prefix and update its RAs when the prefix changes or expires.

### 5.5. DHCPv6 does not replace Router Advertisements

DHCPv6 can provide addresses and many options, yet it normally does not supply an IPv6 default gateway. Hosts learn their default router from Router Advertisements. Consequently, successful DHCPv6 allocation does not guarantee off-link connectivity if RAs do not arrive or router lifetime is 0.

When diagnosing IPv6, always inspect all of the following:

- Interface addresses and their states.
- Prefixes and lifetimes from RAs.
- Default route installed from RAs.
- DNS obtained from RDNSS or DHCPv6.
- Neighbor Discovery reachability to the gateway.

## 6. Combining SLAAC, DHCPv6, and Static Configuration

### 6.1. Deployment models

IPv6 allows multiple configuration mechanisms to coexist. An interface can simultaneously hold a link-local address, a stable SLAAC address, a temporary address, and a DHCPv6-assigned address.

| Model | Address assignment | Other parameters | Use case |
|---|---|---|---|
| SLAAC | Host generates from RA prefix with A=1 | RA/RDNSS or other mechanism | Simple LANs with minimal need for per-host lease tracking |
| SLAAC + stateless DHCPv6 | SLAAC | DHCPv6 supplies DNS/domain or other options | Self-generated addresses with centralized DNS management |
| Stateful DHCPv6 | DHCPv6 server assigns addresses | DHCPv6 and RA | Environments needing lease management, identifiers, or allocation policy |
| Static IPv6 | Administrator sets address/prefix | RA or manual route/DNS config | Routers, servers, infrastructure, or hosts needing fixed addresses |

SLAAC and DHCPv6 are not mutually exclusive. Hosts can hold multiple addresses and select an appropriate source address per IPv6 address-selection rules. Applications and administrators should not assume an interface has only one address.

### 6.2. Static address setup

When configuring static addresses, verify clearly:

1. Which subnet prefix it belongs to and whether it is allocated to this link.
2. Whether another device already uses the address.
3. Whether the gateway is on the same link and reachable.
4. Whether routes and DNS align with network design.
5. Whether the address conflicts with DHCP pools or SLAAC ranges.

Example IPv4 setup:

    sudo ip address add 192.0.2.25/24 dev eth0
    sudo ip route replace default via 192.0.2.1 dev eth0

Example IPv6 setup:

    sudo ip -6 address add 2001:db8:10::25/64 dev eth0
    sudo ip -6 route replace default via fe80::1 dev eth0

`2001:db8::/32` is reserved for documentation. Gateway `fe80::1` is an illustrative link-local address and must exist on the same link as `eth0`. When setting an IPv6 default route via a link-local address, the system needs the outgoing interface because link-local addresses are meaningful only within a link's scope.

`iproute2` commands on Linux alter live runtime state and may not persist across reboots. In production systems, configure via NetworkManager, systemd-networkd, netplan, or whichever network manager the OS uses. Avoid having multiple configuration managers overwrite the same interface simultaneously.

### 6.3. Inspecting configuration on Linux and Windows

Useful Linux inspection commands:

    ip -4 address show dev eth0
    ip -6 address show dev eth0
    ip route
    ip -6 route
    resolvectl status

These commands show IPv4/IPv6 addresses, routes, and DNS resolver status on systems using systemd-resolved. The interface name may not be `eth0`; verify with `ip link`.

With NetworkManager, inspect device configuration using:

    nmcli device show eth0

On Windows:

    ipconfig /all
    ipconfig /renew
    ipconfig /release

`ipconfig /all` shows addresses, subnet masks, gateways, DNS, and DHCP info. `/renew` requests renewing or acquiring DHCPv4 configuration; `/release` releases IPv4 leases on eligible interfaces. Specific IPv6 commands and DHCPv6 renewal behavior depend on Windows version and interface state.

## 7. Address Configuration Troubleshooting Workflow

### 7.1. DHCPv4 fails to obtain an address

Start from the client:

1. Check whether the interface has link and is connected to the right SSID/VLAN.
2. Check if the address lies in `169.254.0.0/16`; if so, the machine may have self-assigned link-local after failing to get a lease.
3. Use packet capture to check whether DHCPDISCOVER is sent and DHCPOFFER returns.
4. If client and server are on different subnets, inspect DHCP relay, `giaddr`, and UDP reachability.
5. Check whether the scope has free addresses and the right subnet mask, gateway, and DNS options.
6. Check whether DHCP snooping, ACLs, firewalls, or Wi-Fi policies are blocking DHCP packets.

Packet-capture symptoms:

| Symptom | Where to investigate |
|---|---|
| DHCPDISCOVER present, no DHCPOFFER | Server, relay, VLAN, pool, or filtering policy |
| DHCPOFFER present, no DHCPREQUEST | Client failed to receive offer, unsuitable offer, or client error |
| DHCPREQUEST gets DHCPNAK | Server rejects requested address or lease state is invalid |
| DHCPACK received, client does not use address | Check address conflict, client identifier, interface config, and routes |
| Address right, cannot reach other networks | Check router option, routes, VLAN, and gateway |
| IP works, domain names fail | Check DNS option, resolver, and search domain |

### 7.2. IPv6 fails to autoconfigure

Check in order:

- Does the interface have a link-local `fe80::/10` address?
- Does the host receive Router Advertisements?
- Does the RA contain the right prefix and A=1 if SLAAC is expected?
- Does the prefix have valid lifetimes and a length compatible with SLAAC?
- Did DAD detect a duplicate address?
- Was a default route installed from the RA?
- If using DHCPv6, check M/O flags and DHCPv6 Solicit/Advertise/Request/Reply or Information-request/Reply.
- Verify DNS via RDNSS or DHCPv6.
- Check whether ICMPv6/NDP is blocked by a firewall or network device.

Do not block all ICMPv6 just to suppress ping. NDP, Router Advertisements, Packet Too Big, and other ICMPv6 messages are essential for IPv6 operation. Firewalls should filter by message type and appropriate scope.

### 7.3. Address is right, yet traffic does not flow

When the host has the correct address and prefix, inspect routing:

- Does the destination belong to an on-link prefix?
- Does a default route exist pointing to a valid gateway?
- Does the gateway respond to Neighbor Discovery or ARP?
- Does a more specific route or policy routing alter the path?
- Is a firewall blocking traffic?
- For IPv6, is Path MTU Discovery working and is ICMPv6 Packet Too Big allowed?

Correct address configuration alone does not guarantee end-to-end connectivity. Separate addressing, neighbor resolution, routing, packet filtering, and DNS.

## 8. Security and Reliability of Autoconfiguration

### 8.1. Rogue DHCP servers and DHCP starvation

An unauthorized DHCP server can hand out a spoofed gateway or DNS server, causing clients to send traffic through an attacker's machine or resolve domains to malicious addresses. This is a rogue DHCP server.

DHCP starvation exhausts a pool by sending many requests with spoofed client identifiers. Once the pool is depleted, legitimate clients cannot obtain leases.

Common defenses include:

- DHCP snooping on switches to designate trusted ports connected to legitimate DHCP servers or relays.
- Rate-limiting DHCP traffic on untrusted ports.
- Monitoring pool utilization, unusual leases, and client-identifier counts.
- Enforcing network access control and appropriate VLAN segmentation.
- Reviewing allocation logs and alerting when pools approach exhaustion.

DHCP snooping requires accurate trust boundaries. Marking the wrong port can block valid DHCP replies or permit spoofed replies into the network.

### 8.2. Rogue Router Advertisements

In IPv6, an unauthorized device can send spoofed RAs advertising a rogue default router or wrong prefix. Hosts may install routes through the rogue router or generate addresses in unintended prefixes.

Possible countermeasures:

- RA Guard on switches to permit RAs only on trusted router ports.
- Endpoint access control and network segmentation.
- Monitoring RA sources, prefixes, router lifetimes, and default-route changes.
- Applying Neighbor Discovery protection features suited to device capability and topology.

RA Guard must be deployed to match switch capabilities and topology. Devices with multi-pathing, tunnels, or extension headers may require compatible rules.

### 8.3. Protecting NDP and ICMPv6

NDP is foundational for IPv6 neighbor and router discovery. Overly broad filtering can break SLAAC, DAD, neighbor resolution, and Path MTU Discovery. Apply ICMPv6-aware firewall policies permitting necessary messages in their proper scope and monitor anomalies instead of disabling the protocol wholesale.

Autoconfiguration also requires protecting DNS and gateway integrity. High-assurance networks can combine port security, access authentication, RA/DHCP monitoring, and centralized configuration management.

## 9. Design and Operations Checklist

When designing address allocation networks, check:

1. Does every VLAN/subnet have a corresponding DHCPv4 scope or IPv6 mechanism?
2. Does the pool have enough capacity for peak client counts and lease durations?
3. Are static addresses and reservations excluded from dynamic pools or managed to prevent conflicts?
4. Is DHCP relay configured properly for all subnets?
5. Are default gateways and DNS configured accurately per network?
6. Do IPv6 RAs advertise the intended prefixes, A/L flags, router lifetime, and M/O flags?
7. Can hosts obtain DNS via RDNSS or DHCPv6 as designed?
8. Are DAD, NDP, and necessary ICMPv6 messages permitted?
9. Do DHCP snooping and RA Guard enforce proper trust boundaries?
10. Are pools, leases, prefix lifetimes, rogue servers/routers, and configuration errors monitored?
11. Is there a plan to renumber prefixes or swap DHCP servers without unexpected outages?
12. Does documentation identify which configuration mechanism is authoritative for each parameter?

Good design specifies clearly who assigns addresses, who advertises default routes, who supplies DNS, and how devices handle conflicts or expirations. This is especially important in dual-stack networks where IPv4 and IPv6 may rely on separate configuration mechanisms.

## 10. Self-Check Questions

1. Why does DHCPv4 need a DHCP relay when clients and servers sit on different subnets?
2. In what order do the four DORA steps occur, and what role does each message play?
3. How do T1 and T2 differ in the DHCPv4 lease lifecycle?
4. How does a DHCP reservation differ from configuring a static address on the client?
5. Why does IPv6 use RAs to advertise the default router?
6. What does the A flag in a Prefix Information Option mean? How do the M and O flags in an RA differ?
7. From what information does SLAAC construct an address, and what does DAD check?
8. How does preferred lifetime differ from valid lifetime?
9. When should you use stateful DHCPv6, stateless DHCPv6, or Prefix Delegation?
10. Why can a host receive a DHCPv6 address successfully yet still lack a default route?
11. Why should you not block all ICMPv6 traffic on an IPv6 network?
12. Which risks do DHCP snooping and RA Guard help mitigate?

Understanding these mechanisms enables learners to explain how devices receive addresses, gateways, and DNS in IPv4/IPv6 networks, choose suitable configuration models, and trace step by step why an interface fails to join a network or route to a destination.
