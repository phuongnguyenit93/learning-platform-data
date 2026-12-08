# ARP with IPv4, Neighbor Discovery with IPv6, and Neighbor Resolution

When a computer wants to send data to an IP address on a local network, it needs to know the link-layer address of the receiving device to construct an Ethernet frame. IPv4 uses **Address Resolution Protocol (ARP)** to find the MAC address corresponding to an IPv4 address on the same link. IPv6 integrates this functionality into **Neighbor Discovery Protocol (NDP)**, a set of ICMPv6 messages that uses multicast to locate neighbors and discover routers.

The process of finding the link-layer address is called **neighbor resolution**. It connects the IP network layer with the Ethernet link layer: IP determines the destination address and next hop, while ARP or NDP finds the MAC address needed to transmit the frame on the current link.

A critical point: the sender only resolves the MAC of the **next hop on the directly connected link**. If the destination IP address lies outside the local network, the sender typically resolves the MAC of the default gateway, not the MAC of the remote destination host.

## 1. Why Is IP-to-MAC Resolution Necessary?

IP addresses and MAC addresses serve two different purposes:

- **IP address:** identifies an endpoint at the network layer and enables routing across multiple networks.
- **MAC address:** identifies a link-layer interface on an Ethernet segment so switches can forward frames.

Suppose Host A has IPv4 192.168.10.10/24 and wants to send an IP packet to Host B with IPv4 192.168.10.20/24. Both machines belong to the same subnet. A needs to know B's MAC to put it into the destination MAC field of the Ethernet frame.

If A wants to send to 192.168.20.30, that address lies outside subnet 192.168.10.0/24. A will send the IP packet to the default router. In that case, the Ethernet frame has:

- Destination MAC: MAC of the router interface on network 192.168.10.0/24.
- Source MAC: A's MAC.
- Payload: the IP packet whose destination IP remains 192.168.20.30.

The router receives the frame, processes the IP packet, and creates a new frame on the next link. Source and destination MAC addresses change link by link; source and destination IP addresses generally remain unchanged throughout routing unless mechanisms such as NAT are involved.

## 2. How Does ARP Work with IPv4?

**Address Resolution Protocol (ARP)** maps a device's IPv4 address on the local link to a link-layer address, usually an Ethernet MAC. ARP is encapsulated directly inside an Ethernet frame, not inside a standard IPv4 packet.

For Ethernet and IPv4, basic ARP fields include:

| Field | Meaning |
|---|---|
| Hardware type (HTYPE) | Link-layer network type; Ethernet has value 1 |
| Protocol type (PTYPE) | Network-layer address type; IPv4 has value 0x0800 |
| Hardware address length (HLEN) | Hardware address length; Ethernet MAC is 6 bytes |
| Protocol address length (PLEN) | Protocol address length; IPv4 is 4 bytes |
| Operation (OPER) | Message type; request is 1, reply is 2 |
| Sender hardware/protocol address | Sender's MAC and IPv4 |
| Target hardware/protocol address | Target's MAC and IPv4 |

### 2.1. ARP Request

When A does not yet know B's MAC, A sends an **ARP Request** asking which device is using the target IPv4 address. The Ethernet frame carrying the ARP Request normally has the broadcast destination MAC:

    FF:FF:FF:FF:FF:FF

The ARP Request payload specifies:

- Sender MAC: A's MAC.
- Sender IP: A's IPv4.
- Target IP: the IPv4 to resolve, i.e., B's IPv4.
- Target MAC: unknown, so typically set to all zero bytes.

The switch floods the broadcast frame out other ports in the same VLAN. Receiving devices inspect Target IP. The device with the matching IPv4 address responds; the other devices typically ignore the request.

### 2.2. ARP Reply

B sends an **ARP Reply** to announce the MAC corresponding to the IPv4 A is looking for. In a normal exchange, the ARP Reply is sent unicast to A's MAC.

A receives the reply and updates its ARP table / neighbor cache:

    192.168.10.20  ->  00:11:22:33:44:55

A can then construct a unicast Ethernet frame addressed to B's MAC. Subsequent packets do not need another ARP exchange while the cache entry remains valid.

### 2.3. General exchange flow

    Host A                        Switch                         Host B
      |                              |                              |
      |-- ARP Request (broadcast) -->|----------------------------->|
      |                              |                              |
      |                              |<----- ARP Reply (unicast) ---|
      |<--------- ARP Reply ---------|                              |
      |                                                             |
      |------ Ethernet frame to B's MAC --------------------------->|

The diagram illustrates only the basic exchange within a single VLAN. With routers, proxy ARP, or link-layer security features, the path and responder may differ.

## 3. ARP Cache and Entry Retention Time

If every IP packet required sending an ARP Request, the network would generate excessive unnecessary broadcasts. Therefore, operating systems store resolution results in an **ARP cache** or neighbor table.

A cache entry typically associates:

- IPv4 address.
- Learned MAC address.
- Network interface or link scope.
- State and associated timing information.

The cache can be updated upon receiving a valid ARP reply or when the OS observes fresh neighbor information according to its policy. Dynamic entries typically expire or are re-verified after a period of time. Static entries can be configured manually and persist per configuration.

Cache lifetimes and state transitions vary across operating systems. An aged entry is not necessarily deleted immediately upon expiration; the system may attempt to re-verify it before removing it.

### Example

Suppose A sends multiple packets to B:

1. Initially, A has no MAC entry for B and sends an ARP Request.
2. B replies; A caches B's MAC address.
3. Subsequent packets use the cache entry to build unicast frames.
4. When the cache entry grows stale, A may re-verify the address or perform a fresh ARP according to OS policy.

Caching reduces broadcast traffic and latency on subsequent transmissions. However, if an IP–MAC mapping changes before the cache updates, the sender may temporarily send frames to the old MAC.

## 4. ARP Resolves Only on the Local Link

ARP is not a routing protocol and does not locate the MAC of an arbitrary host on the Internet. It resolves link-layer addresses only on the network segment to which the sender is attached.

Example:

| Sender | Destination IP | Decision | MAC to resolve |
|---|---|---|---|
| 192.168.10.10/24 | 192.168.10.20 | Same subnet | MAC of 192.168.10.20 |
| 192.168.10.10/24 | 192.168.20.30 | Different subnet | MAC of default gateway |

Whether the destination is in the same or a different subnet depends on the IP address and subnet mask/prefix. If the destination is on another network, the routing table determines the next hop; ARP resolves only the MAC of that next hop on the outgoing interface.

The same applies to IPv6 NDP: the MAC address is resolved for the direct neighbor on the link, typically the destination host if on-link or the next-hop router if remote.

## 5. Common Special Forms of ARP

Beyond standard Request and Reply, certain scenarios use ARP in specialized ways.

### Gratuitous ARP and ARP Announcement

**Gratuitous ARP** is an ARP Request or Reply sent to announce or check a mapping for the sending device's own address, usually not in response to a just-received request.

Common purposes:

- Announcing that an IPv4 address is now associated with a new MAC, for example after a virtual machine or standby server takes over an address.
- Helping neighboring devices update their caches.
- Detecting IPv4 address conflicts in certain address configuration workflows.

In IPv4 Address Conflict Detection described in RFC 5227, a device can send an **ARP Probe** before using an address. A probe uses sender IP 0.0.0.0 to ask whether the target address is already in use. After confirming no conflict per the procedure, the device can send an ARP Announcement to advertise usage of the address.

The terms Gratuitous ARP, ARP Probe, and ARP Announcement are related but are not always strictly interchangeable. Check the exact format and purpose of the message.

### Proxy ARP

**Proxy ARP** allows a router to answer ARP on behalf of another IPv4 address. The router advertises its own MAC as if that MAC can be used to reach the target address. After receiving the frame, the router routes the IP packet to the appropriate destination.

Proxy ARP can allow hosts to communicate in certain network designs without typical gateway configuration. However, it blurs subnet boundaries and can make network troubleshooting harder. It should be used only with a clear understanding of its scope and impact.

## 6. IPv6 Neighbor Discovery Protocol (NDP)

IPv6 does not use ARP. Instead, **Neighbor Discovery Protocol (NDP)** uses ICMPv6 messages to perform link-layer address resolution and several other neighbor management functions.

NDP is defined primarily in RFC 4861 and uses ICMPv6. Key messages:

| ICMPv6 type | Name | Primary function |
|---:|---|---|
| 133 | Router Solicitation (RS) | Host queries on-link routers to receive configuration info |
| 134 | Router Advertisement (RA) | Router advertises its presence and network configuration info |
| 135 | Neighbor Solicitation (NS) | Finds neighbor's link-layer address or checks for duplicate addresses |
| 136 | Neighbor Advertisement (NA) | Replies to NS or advertises neighbor information |
| 137 | Redirect | Router suggests a better next hop for a specific destination |

NDP uses multicast addresses instead of universal Ethernet broadcast. IPv6 has no network-layer broadcast; multicast delivers queries to the specific group of devices that need to receive them.

Neighbor Discovery messages must be sent with an IPv6 Hop Limit of 255. Receiving devices verify this value and discard messages whose Hop Limit is not 255. This rule verifies that NDP messages were not forwarded from another link as if originated on the local link.

## 7. Neighbor Solicitation and Neighbor Advertisement

### 7.1. Neighbor Solicitation for address resolution

When Host A wants to send an IPv6 packet to B on the same link but does not yet know B's MAC, A sends a **Neighbor Solicitation (NS)** to the solicited-node multicast address corresponding to the target IPv6 address.

The solicited-node multicast address has the form:

    FF02::1:FFxx:xxxx

The last 24 bits are taken from the lower 24 bits of the target IPv6 address. The corresponding Ethernet multicast address typically has the form:

    33:33:FF:xx:xx:xx

Thus, switches forward the multicast frame to ports belonging to the corresponding group rather than broadcasting to every device in the VLAN. Multiple IPv6 addresses can map to the same solicited-node multicast group because only the low 24 bits are used, so devices receiving an NS still inspect the Target Address inside the message.

An NS typically contains:

- The target IPv6 address to resolve in the Target Address field.
- A Source Link-Layer Address option if the source has a valid IPv6 address and does not use the unspecified source address.
- ICMPv6 fields and checksum according to the NDP format.

### 7.2. Neighbor Advertisement response

The device owning the target IPv6 address sends a **Neighbor Advertisement (NA)** to announce its link-layer address. The NA may be sent unicast to the requester or multicast depending on flags and context.

The NA typically carries a Target Link-Layer Address option containing the responder's MAC. The querying host updates its neighbor cache and sends subsequent frames to the learned MAC.

### 7.3. IPv6 neighbor resolution flow

    Host A                         Switch                         Host B
      |                              |                              |
      |-- NS (solicited multicast) ->|----------------------------->|
      |                              |                              |
      |                              |<------ NA -------------------|
      |<------------- NA ------------|                              |
      |                                                             |
      |------- Ethernet frame to B's MAC -------------------------->|

NDP does not use broadcast ARP Requests. Using solicited-node multicast narrows the set of devices receiving the query, though some devices may share the same multicast group.

## 8. Duplicate Address Detection (DAD)

Before using a unicast IPv6 address, a host normally performs **Duplicate Address Detection (DAD)** to check whether that address is already in use by another device on the same link.

General process:

1. The host prepares the IPv6 address in a tentative state (under verification).
2. The host sends a Neighbor Solicitation with the IPv6 unspecified source address (`::`) and Target Address set to the address being tested.
3. If it receives a Neighbor Solicitation or Neighbor Advertisement indicating another device is using the address, the host detects a conflict.
4. If no conflict response is received within the specified wait period, the host can transition the address to active use.

In DAD, the NS is sent to the solicited-node multicast address of the address under test. Because the source address is `::`, the message does not contain a Source Link-Layer Address option per NDP rules.

DAD detects many cases of duplicate addresses on the same link, though it is not an absolute guarantee against all faults or malicious behavior. Packet loss, non-compliant devices, or abnormal network conditions can still affect outcomes.

IPv4 also has address conflict detection via ARP Probe/Announcement under RFC 5227. The exchange and format differ from IPv6 DAD, though the shared goal is to avoid using an address already claimed on the link.

## 9. Router Discovery and IPv6 Configuration Information

NDP does more than resolve IP addresses to MACs. It also helps hosts locate routers and obtain configuration information on the link.

### Router Solicitation (RS)

When a host connects to a network, it can send an RS to the all-routers multicast group:

    FF02::2

The RS asks routers on the link to send advertisements promptly instead of waiting for the next periodic RA interval.

### Router Advertisement (RA)

Routers send RAs to the all-nodes group:

    FF02::1

or unicast to a requesting host. An RA may contain:

- Prefixes and flags indicating whether hosts can self-configure addresses via SLAAC or need DHCPv6.
- Lifetimes and default router information.
- Link MTU.
- Various parameters for IPv6 configuration and operation.

NDP thus combines neighbor resolution with router discovery, prefix discovery, and link parameters. An RA is not itself a DHCPv6 packet; the two mechanisms can work together during address configuration.

### Redirect

A router can send a Redirect message to inform a host of a better next hop for a specific destination on the same link. The host can update its destination/next-hop information per NDP rules. Redirects must be handled carefully because spoofed messages can alter a host's sending path.

## 10. Neighbor Cache and Neighbor Unreachability Detection

IPv6 maintains a **neighbor cache** to store IPv6-to-link-layer address mappings, similar to the role of the ARP cache in IPv4. NDP also includes **Neighbor Unreachability Detection (NUD)** to check whether a learned neighbor remains reachable.

Common NUD states in the RFC 4861 model:

| State | General meaning |
|---|---|
| INCOMPLETE | Waiting for a response to address resolution |
| REACHABLE | Recently confirmed that the neighbor is reachable |
| STALE | Entry is old; no recent evidence of reachability |
| DELAY | Waiting a short period before sending a verification probe |
| PROBE | Sending probes to check reachability |

If address resolution or neighbor verification fails after the configured retries, the entry may transition to a failed state or be deleted depending on the OS. Linux also displays OS-specific states and flags such as FAILED, PERMANENT, NOARP, or other internal states; do not treat OS command output state names as identical to RFC state names.

NUD can use confirmations from upper-layer protocols, such as TCP, or send Neighbor Solicitations to verify. Thus, a STALE entry does not necessarily mean the neighbor is dead; it only indicates that confirmation is outdated.

## 11. Comparing ARP and NDP

| Criterion | ARP with IPv4 | NDP with IPv6 |
|---|---|---|
| Resolution goal | IPv4 to MAC address on link | IPv6 to link-layer address on link |
| Encapsulation | ARP directly in link-layer frame | ICMPv6 inside IPv6 packet |
| Common lookup mechanism | Broadcast ARP Request | Neighbor Solicitation to solicited-node multicast |
| Response | ARP Reply | Neighbor Advertisement |
| Cache | ARP cache / neighbor table | Neighbor cache |
| Reachability checking | Cache behavior and mechanisms vary by OS | NUD defined within NDP |
| Duplicate address detection | ARP Probe/Announcement per IPv4 ACD | Duplicate Address Detection |
| Router discovery | Not part of ARP | RS and RA |
| Next-hop redirection | Not part of ARP | Redirect |
| Basic security | No built-in cryptographic authentication in ARP | Basic NDP also lacks full built-in cryptographic auth |

NDP covers a broader functional scope than ARP. ARP focuses on IPv4-to-link-layer resolution; NDP also handles router discovery, prefix discovery, DAD, redirects, and neighbor reachability.

## 12. Security: ARP Spoofing and NDP Attacks

### ARP spoofing or ARP poisoning

Traditional ARP has no cryptographic authentication to prove a reply genuinely comes from the owner of an IPv4 address. An attacker on the same Layer 2 network can send forged ARP Replies claiming that the gateway's or another host's IPv4 maps to the attacker's MAC.

If the victim updates its cache with forged information, traffic can be routed through the attacker's device. This can lead to:

- **Man-in-the-middle:** the attacker sits between two parties and forwards or alters traffic.
- **DoS:** traffic is directed to a non-existent MAC or a device that does not forward it.
- **Eavesdropping or tampering:** if the application protocol lacks end-to-end encryption and authentication.

### IPv4 risk mitigation measures

- **Dynamic ARP Inspection (DAI):** the switch inspects ARP on untrusted ports against a binding database, usually built from DHCP snooping. Static-IP devices may require ARP ACLs or explicit bindings.
- **DHCP snooping:** builds IP, MAC, VLAN, and port bindings for DHCP leases; DAI can use this data.
- **Port security and VLAN segmentation:** restricts permitted connected devices and reduces blast radius.
- **End-to-end encryption and authentication:** TLS or equivalent secure protocols reduce the ability to read or tamper with content even if traffic is redirected.
- **Anomaly monitoring for ARP:** detects frequent mapping changes, unexpected ARP Replies, or MAC flapping.

Features like DAI depend on switch capabilities and network configuration. DHCP snooping does not automatically protect static addresses without matching bindings or ACLs.

### NDP attacks and spoofed RAs

Basic NDP also does not authenticate every message by itself. An attacker on the same link can send forged Neighbor Advertisements to poison neighbor caches, or spoof Router Advertisements to make hosts choose an unintended default router or prefix.

Mitigation measures may include:

- **RA Guard:** switches filter Router Advertisements on ports not authorized to act as routers, subject to policy and device packet-inspection capabilities.
- **IPv6 Neighbor Discovery Inspection or equivalent:** inspects NDP messages against binding tables and network policies if supported by the platform.
- **SEND (Secure Neighbor Discovery):** extends NDP with cryptographic authentication, though real-world deployment remains limited.
- **Network segmentation, port controls, and monitoring:** restricts who can send control messages and detects abnormal changes.
- **Application-layer protection:** uses TLS and end-to-end authentication to reduce impact when the link layer is manipulated.

RA Guard must be configured carefully to avoid missing spoofed messages or blocking legitimate routers. Some attacks exploit extension headers or packet fragmentation; handling capabilities depend on device version and implementation.

## 13. Inspecting ARP and Neighbor Cache

Operating system tools can display neighbor resolution state.

### Linux

    # View IPv4 and IPv6 neighbor table
    ip neigh show

    # View only IPv4 info on interface eth0
    ip neigh show dev eth0

    # View IPv6 neighbor cache
    ip -6 neigh show

    # Observe ARP messages while generating traffic
    sudo tcpdump -ni eth0 arp

    # Observe ICMPv6 messages, including NDP
    sudo tcpdump -ni eth0 icmp6

### Windows

    # View IPv4 ARP cache
    arp -a

    # View IPv6 neighbor table
    netsh interface ipv6 show neighbors

    # View address and interface configuration
    ipconfig /all

Interface names and command permissions may differ. Some packet capture commands require administrative privileges. Output reflects state at the moment of inspection; cache entries may change immediately afterward.

### Troubleshooting procedure when a host is unreachable

1. Check the sender's IP address, subnet mask/prefix, and network interface.
2. Determine whether the destination IP is on-link or in a different subnet.
3. If on-link, check whether the ARP or neighbor cache has a corresponding MAC.
4. If in another subnet, check the route and next-hop address; verify the gateway's MAC on the outgoing interface.
5. Capture packets to verify whether ARP Request/Reply or NS/NA are being sent and received.
6. Check VLANs, switch ports, firewalls, and ARP/NDP protection policies.
7. If resolution succeeds but communication still fails, inspect upper layers such as IP routing, firewalls, and application services.

Do not conclude ARP/NDP is broken simply because ping fails. ICMP may be filtered, routes may be wrong, or the target service may not respond even after MAC resolution succeeds.

## 14. Combined Example: Sending Data to a Local Host vs. a Remote Host

Suppose Host A has:

    IPv4: 192.168.10.10/24
    Gateway: 192.168.10.1
    MAC: AA:AA:AA:AA:AA:AA

Host B has:

    IPv4: 192.168.10.20/24
    MAC: BB:BB:BB:BB:BB:BB

Host C is on a different network:

    IPv4: 192.168.20.30/24

**When A sends to B:**

1. A determines 192.168.10.20 belongs to the same subnet.
2. Without a cached entry, A sends a broadcast ARP Request asking for the MAC of 192.168.10.20.
3. B sends an ARP Reply containing MAC BB:BB:BB:BB:BB:BB.
4. A sends the frame to B's MAC; the IP packet inside has destination 192.168.10.20.

**When A sends to C:**

1. A determines 192.168.20.30 is not in the local subnet.
2. The routing table selects default gateway 192.168.10.1 as next hop.
3. Without a cache entry for the gateway, A sends an ARP Request asking for the MAC of 192.168.10.1.
4. The router replies with the MAC of its local interface.
5. A sends the frame to the router's MAC; the IP packet inside still has destination 192.168.20.30.
6. The router routes the packet toward the next network and builds a new frame on the next link.

For IPv6, the two corresponding scenarios use the neighbor cache and NS/NA to find the MAC of the on-link host or next-hop router. If router information is not yet known, the host can use RS/RA to discover default routers.

## 15. Common Misconceptions

- **ARP does not find the MAC of a host on a remote network.** The sender resolves the MAC of the next hop on the directly connected link, usually the default gateway.
- **ARP is not inside an ordinary IPv4 packet.** ARP is encapsulated directly in a link-layer frame.
- **NDP is not simply another name for ARP.** NDP uses ICMPv6 and also performs router discovery, DAD, redirects, and NUD.
- **IPv6 does not use broadcast.** NDP uses multicast such as solicited-node multicast to find neighbors.
- **A STALE neighbor cache entry does not mean the device is dead.** It only indicates confirmation is outdated and may need re-verification.
- **Forged ARP Replies can corrupt caches.** Traditional ARP does not cryptographically authenticate message origins.
- **Forged RAs can affect IPv6 configuration.** Ports permitted to send Router Advertisements must be controlled.
- **Failed pings alone do not prove neighbor resolution failed.** Routes, caches, control packets, and filtering policies must be checked.

## 16. Self-Check

1. Why does a sender need a MAC address even when it already knows the destination IP address?
2. How do ARP Request and ARP Reply differ in role and destination Ethernet address?
3. Why does a machine sending to an IP in another subnet ARP for the default gateway?
4. How does the ARP cache reduce broadcast traffic?
5. What purposes do Gratuitous ARP, ARP Probe, and Proxy ARP serve?
6. How does Neighbor Solicitation use solicited-node multicast to find a MAC?
7. What does Duplicate Address Detection verify before a host uses an IPv6 address?
8. How do Router Solicitation and Router Advertisement help a host discover routers?
9. How does Neighbor Unreachability Detection distinguish between REACHABLE and STALE?
10. What consequences can ARP spoofing and forged RAs cause, and how do DAI and RA Guard reduce the risks?

By answering these questions, learners can accurately describe how IPv4 uses ARP and IPv6 uses NDP to find link-layer addresses, identify the right next hop, interpret neighbor cache states, and recognize security risks during neighbor resolution.
