# DHCP and Address Allocation in TCP/IP Networks

DHCP (*Dynamic Host Configuration Protocol*) automatically supplies network parameters to devices when they join a TCP/IP network. Rather than manually entering IP addresses, subnet masks, default gateways, and DNS servers on every host, administrators define policies on a DHCP server. Clients receive configuration, use it for a lease period, and renew when needed.

In network security, DHCP both enables centralized address management and represents a critical surface to protect: a rogue DHCP server can hand out malicious gateway or DNS settings, while an attacker can exhaust the entire address pool. This lesson covers **DHCPv4**, **DHCPv6**, cross-VLAN allocation, traffic monitoring, and defensive controls.

## 1. What Problem Does DHCP Solve?

An IPv4 host typically needs these parameters to communicate effectively:

| Parameter | Example | Role |
| --- | --- | --- |
| IPv4 address | 192.168.40.105 | Identifies the interface on the IPv4 network |
| Subnet mask / prefix | 255.255.255.0 or /24 | Determines which addresses belong to the same subnet |
| Default gateway | 192.168.40.1 | Forwards packets to other networks |
| DNS resolver | 192.168.40.10 | Resolves domain names to IP addresses |
| Lease duration (*lease*) | 8 hours | Duration the client may use the assigned address |
| Additional options | Search domains, NTP, static routes | Supports internal services and policies |

**DHCP does not by itself grant Internet connectivity.** A client still needs the right VLAN, path to the gateway, routing, DNS, firewall policies, and sometimes NAT. Having a valid DHCP address does not mean all services are reachable.

Four common addressing approaches:

- **Static addressing configured on the device:** suited for gateways, infrastructure, or devices needing fixed identities; administrators manually prevent collisions.
- **Dynamic allocation via DHCP:** addresses drawn from a *pool* for a lease period; suited for laptops, phones, and workstations.
- **Address reservation (*DHCP reservation*):** clients still obtain configuration via DHCP, while the server prefers assigning a fixed IP based on an appropriate identifier, such as client identifier or MAC.
- **Long-lived automatic allocation:** some DHCP implementations maintain persistent address mappings for clients; policy depends on the server and differs from ordinary dynamic leases.

Client identification is not limited to MAC addresses. DHCPv4 can use **Option 61 (Client Identifier)**, and randomized Wi-Fi MAC features can make MAC-based reservations or device-count estimates inaccurate.

## 2. DHCPv4 Components and Operational Scope

A DHCPv4 system includes:

1. **DHCP client:** device requesting configuration parameters.
2. **DHCP server:** manages scopes, pools, reservations, leases, and DHCP options.
3. **DHCP relay agent:** forwards requests from one subnet to a server in another subnet.
4. **Network infrastructure:** switches, routers, firewalls, and VLANs govern whether DHCP packets reach the right place.

DHCPv4 uses **UDP 68 on the client** and **UDP 67 on the server**. A newly connected host may not yet know its own IP or the DHCP server's IP, so initial steps normally use broadcast **255.255.255.255** on the local network. Routers do not forward these broadcasts across subnets automatically; therefore, a DHCP relay is needed when the server resides in another VLAN or network.

### The Four DORA Messages

```mermaid
sequenceDiagram
    autonumber
    participant C as DHCP client
    participant S as DHCP server
    C->>S: DHCPDISCOVER: Find server (usually broadcast)
    S-->>C: DHCPOFFER: Propose IP, lease, and options
    C->>S: DHCPREQUEST: Request selected offer
    S-->>C: DHCPACK: Confirm lease and config
    Note over C,S: Shown on same network; across VLANs, a DHCP relay forwards
```

| Step | Core Content | What to Observe |
| --- | --- | --- |
| **DISCOVER** | Client locates DHCP servers; may include previous IP and requested option list | During initialization, typically from 0.0.0.0:68 to 255.255.255.255:67 |
| **OFFER** | Server proposes an available IP, lease time, and configuration | Multiple OFFERs may arrive from different servers |
| **REQUEST** | Client selects one offer, naming the chosen server; other servers learn theirs wasn't picked | During initial selection, REQUEST is typically broadcast |
| **ACK** | Server confirms lease; client may probe for conflicts before using the IP | Reply from UDP 67 to UDP 68, broadcast or unicast per client state and capability |

**OFFER is not final confirmation.** The client must receive ACK before considering the lease finalized. Several other messages also matter:

- **DHCPNAK:** server rejects a request to use an address, e.g., an old address invalid on the current network.
- **DHCPDECLINE:** client reports the offered IP appears already in use by another device.
- **DHCPRELEASE:** client notifies the server it no longer needs the lease; in practice not all disconnecting devices send RELEASE.
- **DHCPINFORM:** client already holds an IPv4 address by other means and requests only extra configuration options.

Discover, Offer, Request, and Ack are **DHCP message types**; they are not TCP commands. All DHCPv4 allocation runs over UDP.

### Notable Packet Fields

| Field / Option | Meaning in Traffic Analysis |
| --- | --- |
| Transaction ID (**xid**) | Matches messages belonging to the same transaction |
| **chaddr** and Client Identifier (Option 61) | Client identification info; how the server uses it depends on policy |
| **yiaddr** | IPv4 address offered or assigned by the server |
| **giaddr** | Relay agent IP; commonly used to select the allocation subnet |
| Option 53 | DHCP message type, e.g., DISCOVER, OFFER, REQUEST, ACK |
| Option 50 | Requested IPv4 address from client |
| Option 54 | Server Identifier specifying the DHCP server |
| Option 51 | Lease Time |
| Option 1 / 3 / 6 | Subnet mask / router / DNS servers respectively |
| Option 55 | Parameter Request List from client |
| Option 82 | Relay Agent Information; can indicate switch port or access point where supported |

Option 82 does not appear automatically on every network. When enabled, configure relays, switches, and DHCP servers consistently because trust, insertion, and validation rules vary across vendors.

## 3. Leases: Acquiring, Renewing, and Expiring Addresses

Leases allow addresses to be reclaimed when devices leave the network. For example, with an **8-hour** lease, many systems default to two timers:

- **T1 ≈ 50% of lease (4 hours):** client enters **RENEWING**, usually sending a unicast DHCPREQUEST to the server that issued the lease.
- **T2 ≈ 87.5% of lease (7 hours):** if renewal still fails, client enters **REBINDING**, sending broadcast requests so another suitable server can reply.
- **Lease expiration (8 hours):** if not renewed or re-leased, the client must stop using the expired address.

```text
0 hours              4 hours           7 hours           8 hours
|---------------------|-----------------|-----------------|
BOUND                 T1                T2                Expire
Valid IP active       RENEWING          REBINDING         No valid lease
                      Unicast REQUEST   Broadcast REQUEST
```

**T1/T2 can be configured differently** and do not always follow default ratios. When renewal receives ACK, lease duration updates per the reply. When moving to a new VLAN or subnet, the old IP may no longer be valid and the client must acquire appropriate configuration.

Short leases reclaim addresses quickly—helpful on high-churn guest networks—but increase renewal traffic and DHCP server load. Long leases reduce renewals yet hold addresses longer when clients vanish without sending RELEASE. Choose based on device churn, address availability, and service resilience.

## 4. Designing Scopes and Allocation Ranges

A **scope** defines a network range and allocation policy; a **pool** is the set of dynamically assignable addresses within it. Example for VLAN 40:

| Item | Design |
| --- | --- |
| Network | 192.168.40.0/24 |
| Network address | 192.168.40.0 |
| Broadcast address | 192.168.40.255 |
| Gateway | 192.168.40.1 |
| Internal DNS | 192.168.40.10 and 192.168.40.11 |
| DHCP Pool | 192.168.40.100–192.168.40.199 (**100 addresses**) |
| Reserved outside pool | 192.168.40.1–192.168.40.99 and 192.168.40.200–192.168.40.254 |
| Suggested initial lease | 8 hours, tuned to actual host count |

Addresses **.0** and **.255** serve special roles in this **/24** network and must not be placed in the workstation pool. Gateways, DNS servers, and statically configured devices must also stay outside the dynamic pool or be managed consistently via reservations.

A policy design can be written as follows. This is a **vendor-neutral description**, not a config file ready to load directly into a DHCP server:

```yaml
scope: 192.168.40.0/24
vlan: 40
gateway: 192.168.40.1
dns_servers:
  - 192.168.40.10
  - 192.168.40.11
dynamic_pool:
  first: 192.168.40.100
  last: 192.168.40.199
lease_seconds: 28800
reservations:
  - device: printer-01
    address: 192.168.40.20
    identity: "verified-client-id-or-mac"
```

When sizing capacity, account for **concurrent devices**, multi-interface devices, active leases still held, and growth headroom. For instance, a 100-address pool with 95 concurrent devices leaves very little margin. Besides expanding the pool, consider a larger prefix or splitting networks by need.

**Never run two DHCP servers serving from overlapping pools** without lease coordination. For redundancy, use product-supported HA/failover or cleanly split pools while checking consistency across gateways, DNS, and reservations.

## 5. DHCP Relay When the Server Resides on Another Network

Suppose an enterprise runs a central DHCP server at **192.168.10.10**, while clients sit on VLAN 20, subnet **192.168.20.0/24**. Client broadcasts do not cross routers to the server automatically. On VLAN 20's routed interface (SVI or router port), configure a **DHCP relay** pointing to the central server.

```text
VLAN 20 / 192.168.20.0/24                         Server VLAN / 192.168.10.0/24
[Unaddressed client] --broadcast--> [Gateway + DHCP relay] --unicast--> [DHCP server]
                                   192.168.20.1                  192.168.10.10
                        relay sets giaddr = 192.168.20.1
```

Basic flow:

1. Relay receives DISCOVER from the client on VLAN 20.
2. Relay forwards the message to the DHCP server and records the source network info, typically setting **giaddr = 192.168.20.1**.
3. Server selects scope **192.168.20.0/24**, generates OFFER, and returns it via the relay.
4. Relay forwards OFFER to the client on VLAN 20; REQUEST and ACK follow correspondingly.

One DHCP server can serve multiple VLANs provided each VLAN has a matching scope and routes/ACLs permit the required relay traffic. Example:

| VLAN | Purpose | Subnet | Suggested Pool |
| --- | --- | --- | --- |
| 10 | Internal workstations | 192.168.10.0/24 | 192.168.10.100–192.168.10.199 |
| 20 | Guest Wi-Fi | 192.168.20.0/24 | 192.168.20.50–192.168.20.249 |
| 30 | IoT/camera devices | 192.168.30.0/24 | 192.168.30.100–192.168.30.149 |

**Separating VLANs does not prevent devices from communicating.** DHCP assigns IP info; firewalls/ACLs must still restrict traffic between guest, workstation, IoT, and management networks.

When a VLAN receives IPs from another VLAN, inspect relay/giaddr settings, scope mappings, switch port VLANs, and DHCP server policies before changing address ranges.

## 6. DHCPv6 and Its Relationship to SLAAC

IPv6 has two primary mechanisms for clients to form global addresses: **SLAAC** (*Stateless Address Autoconfiguration*) and **DHCPv6**, which can be combined. Unlike DHCPv4, IPv6 normally learns its **default router from Neighbor Discovery Router Advertisements (RAs)**, not from DHCPv6.

| Model | Address Source | DNS Parameter Source | Default Router |
| --- | --- | --- | --- |
| SLAAC | Client generates from prefix advertised in RA with A flag | RA/RDNSS if OS supports, or other config | RA |
| SLAAC + stateless DHCPv6 | SLAAC | Can fetch additional DNS/domain info from DHCPv6 | RA |
| Stateful DHCPv6 | DHCPv6 assigns addresses (IA_NA); may coexist with SLAAC per RA/client | DHCPv6 or RA per deployment | RA |

Two common RA flags:

- **M (Managed):** signals DHCPv6 can be used to manage addresses.
- **O (Other configuration):** signals additional configuration info is available from DHCPv6.

The **A** flag in the RA Prefix Information Option indicates whether the prefix may be used with SLAAC. **M/O do not override client policy**: the OS and implementation decide whether to invoke DHCPv6. Do not assume M/O alone proves a host obtained addresses or DNS as intended.

DHCPv6 uses **UDP 546 (client)** and **UDP 547 (server/relay)**. Clients typically contact DHCPv6 servers/relays using link-scoped multicast **ff02::1:2**. The normal sequence is **SOLICIT → ADVERTISE → REQUEST → REPLY**; an optional *Rapid Commit* shortens the exchange.

DHCPv6 uses **DUID** and **IAID** to identify clients/associations, which are not identical to MAC addresses as newcomers often assume. Beyond IA_NA for host addresses, **DHCPv6 Prefix Delegation (IA_PD)** delegates one or more prefixes to downstream routers, e.g., a branch router deploying internal LANs. DHCPv6 has its own relay messages: **RELAY-FORW** and **RELAY-REPL**.

**Dual-stack reminder:** working DHCPv4 does not prove IPv6 works properly. Separately inspect RAs, SLAAC/DHCPv6 policies, IPv6 DNS, IPv6 routes, and RA/DHCPv6 protections.

## 7. Security Risks and Defenses

Standard DHCPv4 lacks widely deployed end-to-end authentication between all clients and servers. Thus a device on the same L2 segment can emit or answer DHCP packets without authorization. Defenses focus primarily on switch infrastructure, segmentation, access control, and monitoring.

| Threat | How It Happens | Impact | Mitigation |
| --- | --- | --- | --- |
| **Rogue DHCP server** | Unauthorized device answers DISCOVER with attacker-controlled gateway/DNS | Traffic redirection, service outage, enables interception | **DHCP snooping**, trust only ports to valid servers/relays, detect unexpected OFFERs |
| **DHCP starvation** | Attacker floods requests with spoofed identifiers to exhaust pool | Legitimate hosts get no addresses | Rate-limit DHCP on access ports, port security/NAC, alert on pool exhaustion |
| **Address conflicts** | Static IPs overlap pool or stale lease tables | Dropped connections, abnormal ARP, DHCPDECLINE | IPAM management, exclusion ranges, log/ARP and reservation checks |
| **IP/ARP spoofing after lease** | Host uses unauthorized IP or ARP mapping | Same-VLAN traffic tampering | Combine DHCP snooping bindings with **Dynamic ARP Inspection** and **IP Source Guard** where supported |
| **Malicious DNS/router options** | Rogue server pushes bad DNS/gateway | Wrong name resolution, traffic routed through attacker | Block unauthorized DHCP servers, validate DHCP options, monitor active gateway/DNS |
| **Rogue RA/DHCPv6** | Unauthorized device advertises IPv6 router or answers DHCPv6 | Hosts may route via untrusted router/config | **RA Guard**, **DHCPv6 Guard**, and IPv6 monitoring per device support |

**DHCP snooping** typically classifies switch ports as *trusted* or *untrusted*. Ports leading to legitimate DHCP servers/relays may send server replies; client access ports may not emit OFFER/ACK. Switches can maintain a binding table mapping IP, MAC, VLAN, and port. Misconfiguring trusted ports or mishandling relay traffic can halt allocation, so test against your real network topology.

Dynamic ARP Inspection and IP Source Guard depend on DHCP snooping binding data; static-IP hosts may require explicit bindings or rules. For IPv6, RA and DHCPv6 protections must be evaluated separately; IPv4 DHCP snooping does not eliminate IPv6 risks.

Logging should answer: **who received which address, when, from which VLAN/port, and from which server?** Synchronize system clocks, apply sensible retention policies, and restrict log access since logs may contain device identifiers.

## 8. Diagnosing DHCP Failures by Symptom

Before changing settings, determine **which VLAN the client is on, which scope it should receive, and whether a DHCP relay is involved**. Then inspect hop by hop: client → switch/VLAN → relay → server → return path.

| Symptom | Priority Hypothesis | Practical Check |
| --- | --- | --- |
| Windows host gets **169.254.x.x/16** | Failed to obtain valid IPv4 DHCP config; OS fell back to IPv4 link-local (APIPA) | DHCP client, VLAN, relay, ACL, server, and pool |
| No **DHCPOFFER** after DISCOVER | DISCOVER not reaching server, server lacks scope/IPs, or reply blocked | Capture at client/relay/server; server logs; lease table |
| OFFER seen, no ACK | REQUEST not reaching server, policy rejected, or reply blocked | Transaction ID, Server Identifier, DHCPNAK, firewall |
| ACK seen yet OS reports duplicate IP | Static IP conflict, corrupted lease table, or client conflict detection | DHCPDECLINE, ARP, IPAM/reservation logs |
| Has IP yet cannot reach external networks | Gateway, subnet, route, firewall, NAT, or link issue | Routing table, test gateway/target reachability, network policy |
| IP ping works yet names fail to resolve | Bad DNS option or blocked/broken DNS resolver | Received DNS servers, DNS queries, ACL to DNS |
| Only one VLAN fails | Wrong scope, relay, VLAN trunk/tag, or inter-VLAN ACL | Compare SVI/relay/giaddr and captures against a working VLAN |
| IPv4 fine, IPv6 broken | Wrong RA, DHCPv6, prefix, or IPv6 route | RA flags/prefix, DHCPv6 SOLICIT/REPLY, and IPv6 routes |

**169.254.0.0/16** is the IPv4 link-local range used for on-link communication when no suitable address is obtained; it is not an Internet-routable address. IPv6 also has link-local **fe80::/10**, though having a `fe80::` address is normal and does not mean DHCPv6 failed.

### Client Inspection Commands

On Linux (adjust interface name as appropriate):

```bash
ip -4 address show dev eth0
ip -4 route
nmcli device show eth0
resolvectl status
# Capture DHCPv4 when testing on a network you are authorized to manage:
sudo tcpdump -ni eth0 -vvv 'udp port 67 or udp port 68'
# DHCPv6 uses a separate port pair:
sudo tcpdump -ni eth0 -vvv 'udp port 546 or udp port 547'
```

**nmcli** is available on NetworkManager systems; **resolvectl** is on systemd-resolved systems. If those tools are absent, use commands matching your machine's network/DNS manager. Packet capture tools require appropriate privileges and must be used only within authorized scope.

On Windows:

```powershell
ipconfig /all
route print -4
Get-NetIPConfiguration
```

In test environments, **ipconfig /renew** can proactively request a DHCPv4 lease refresh. That action can disrupt open connections; do not run it carelessly on production servers or remote admin sessions.

In Wireshark, filter DHCPv4 packets via BOOTP/DHCP (typically display filter **bootp** depending on version) and DHCPv6 packets via **dhcpv6**. Compare **xid**, Client Identifier, Server Identifier, offered address, **giaddr**, DHCP options, and packet timestamps.

An effective capture-reading workflow:

1. Are DISCOVER/SOLICIT packets sent? If not, inspect interface state, client service, and link layer.
2. Are OFFER/ADVERTISE replies arriving from the expected server? If not, locate packet loss, relay config, scope, and anti-rogue-DHCP policies.
3. Does the client send REQUEST? If so, which server and address does it choose?
4. Is there an ACK/REPLY or NAK? Verify lease duration, gateway, DNS, prefix, and rejection reason.
5. If multiple servers respond, verify each source IP and path: this could be valid redundancy or an unauthorized DHCP server.

## 9. Operational Example: Deploying a Secure Guest Wi-Fi Network

An office opens VLAN 20 for guest Wi-Fi with subnet **192.168.20.0/24**, gateway **192.168.20.1**, and pool **192.168.20.50–192.168.20.249**. The central DHCP server sits in VLAN 10.

**Design and rollout:**

1. Create a dedicated VLAN, subnet, SVI/default gateway, and scope for guests; define which DNS servers guests may use.
2. Configure DHCP relay on VLAN 20's gateway pointing to the central server, along with routes/ACLs needed for relay traffic.
3. Block guests from management or IoT networks; enforce firewall policies and NAT if Internet egress requires NAT.
4. Enable DHCP snooping on supporting switches; mark ports leading to the server/relay as trusted and restrict access ports.
5. Connect a test client, inspect lease, gateway, DNS, and verify access matches policy.
6. Capture DORA at the client or relay to verify scope, server, and allocation timing; verify logs and lease tables.
7. Monitor pool utilization, allocation errors, anomalous requests, and any unapproved DHCP servers.

**Acceptance criteria:** VLAN 20 clients get an IP in .50–.249, /24 mask, .1 gateway, policy-compliant DNS, Internet access per ACLs, and no access to prohibited internal systems. If a client gets a VLAN 10 IP, investigate relay/scope/VLAN; if it receives an unexpected DNS server, inspect OFFER origins and scope config.

For IPv6, perform additional checks for valid RAs, prefixes, SLAAC/DHCPv6 behavior, default router, and RA Guard. Checking DHCPv4 alone is not enough to declare a guest network safe across both protocols.

## 10. Principles to Remember

- **DHCP assigns configuration, not routing or access control.** Segmentation, gateways, ACLs, firewalls, and DNS must be designed together.
- **Initial DHCPv4 typically uses UDP 68→67 broadcast.** DHCP relays serve clients across subnets without placing a DHCP server in every VLAN.
- **DORA finishes with DHCPACK.** Clients then manage lease lifecycles through RENEWING, REBINDING, and expiration.
- **Scopes must match subnets, pools must not overlap static IPs**, and multi-server setups need collision-prevention mechanisms.
- **DHCPv6 and SLAAC are not equivalent to DHCPv4.** IPv6 default routers come from RAs; DHCPv6 can deliver addresses, other parameters, and prefixes for routers.
- **DHCP security starts at Layer 2 trust boundaries.** Packet monitoring, blocking rogue server replies, binding tables, and logging are essential operational skills.

Once you know how to read DISCOVER/OFFER/REQUEST/ACK packets, distinguish broadcast scope from relay forwarding, and correlate leases with VLAN/gateway/DNS settings, you can rapidly isolate addressing failures and spot attacks right at the network access layer.
