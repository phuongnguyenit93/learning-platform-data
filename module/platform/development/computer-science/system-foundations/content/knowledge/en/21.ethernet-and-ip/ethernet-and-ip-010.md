# NAT, PAT, and Their Impact on End-to-End Connectivity

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners study how computers represent data, execute programs, manage memory, and exchange data over networks. At the network layer, IP addresses identify interfaces and route packets across networks. However, public IPv4 address space is limited, while home, enterprise, and service-provider networks have vast numbers of devices needing Internet access. NAT and PAT are used to translate addresses—and sometimes port numbers—when packets cross a network boundary.

These mechanisms conserve public IPv4 addresses and allow multiple devices to share a single connection. At the same time, they alter how external machines initiate connections to internal hosts, introduce intermediate state, and affect applications that rely on direct end-to-end connectivity.

## 1. What Is NAT?

**NAT (Network Address Translation)** is a mechanism that rewrites one or more IP address fields in a packet header as the packet passes through a network device. The device performing NAT is usually a router or firewall at the network edge. It can translate the source address, destination address, or both, depending on policy.

NAT is commonly used to:

- Allow multiple devices in a private network to use one or a small pool of public IPv4 addresses.
- Connect networks using private address space or overlapping address ranges.
- Expose an internal service externally via an edge device's address and port.
- Support translation between certain IPv4 and IPv6 address spaces in transition architectures.

NAT is not an encryption mechanism. Nor does it authenticate users or guarantee that traversing traffic is safe. Permitting or blocking packets still requires firewall filtering policies and host/application-level protections.

### 1.1. Private and public addresses

IPv4 has private address ranges reserved for internal networks under RFC 1918:

| Private address range | Address count | Example use |
| --- | ---: | --- |
| `10.0.0.0/8` | About 16.7 million | Large enterprise networks |
| `172.16.0.0/12` | About 1.05 million | Institutional or internal networks |
| `192.168.0.0/16` | 65,536 | Home and small office networks |

These addresses are not routed directly on the public Internet. A host on a private network might have address `192.168.1.10`, while the edge router has a public IPv4 address assigned by an ISP. When the host sends a packet to the Internet, the router can replace the private source address with its public address.

The public IP addresses used in the examples below belong to documentation ranges reserved for illustration. They do not represent real Internet servers.

## 2. Types of Address Translation

NAT is an umbrella term covering multiple translation modes. Two basic directions are translating the source address and translating the destination address.

### 2.1. SNAT: changing the source address

**SNAT (Source NAT)** rewrites the packet's source IP address. A common case is an internal machine sending an outbound request to the Internet; the router replaces the private source address with its own public address.

For example, an internal machine sends a packet:

~~~text
Source:      192.168.1.10
Destination: 198.51.100.20
~~~

When the packet passes through a router with public address `203.0.113.5`, the router rewrites the source address:

~~~text
Before NAT:
192.168.1.10  ->  198.51.100.20

After SNAT:
203.0.113.5   ->  198.51.100.20
~~~

The destination server replies to the router's public address. The router must know which internal flow the reply belongs to so it can forward it back to `192.168.1.10`. This mapping information is typically stored in a NAT state table or connection-tracking table.

SNAT is commonly used for outbound traffic leaving a private network. Some SNAT configurations rewrite the source to a single fixed public address; others pick an address from a pool of public addresses.

### 2.2. DNAT: changing the destination address

**DNAT (Destination NAT)** rewrites the packet's destination IP address. A typical case is forwarding requests sent to a router's public address toward an internal server.

For example, an external client sends a request to:

~~~text
Original destination: 203.0.113.5:443
~~~

The router applies a DNAT rule to forward it to an internal server:

~~~text
Destination after DNAT: 192.168.1.20:443
~~~

The internal server processes the request and sends a reply. The router tracks flow state so replies return to the client with address fields matching the original connection.

DNAT frequently appears in **port forwarding** configurations: an administrator specifies an external address/port to be mapped to an internal server's address/port. Forwarding packets does not mean all traffic to that port is safe; a firewall still needs to restrict permitted sources, protocols, and services.

### 2.3. Static NAT and dynamic NAT

Static NAT creates a fixed one-to-one mapping between an internal address and an external address. For instance, an internal server always maps to one specific public address. This is convenient when a stable external identifier is needed, though it typically consumes more public addresses.

Dynamic NAT selects a public address from an available pool when a device initiates communication. The mapping can persist for a timeout or for the lifetime of connection state. When released, the public address can be assigned to another flow.

Address-only dynamic NAT may leave port numbers unchanged. PAT extends this idea by allowing many devices to share a single public address via distinct port numbers.

## 3. PAT: Many Devices Sharing One Public Address

**PAT (Port Address Translation)** translates both IP addresses and port numbers. It is often called NAT overload because multiple private IPs can share one public IP. The edge device distinguishes flows using transport protocol and port numbers while recording the mappings needed to route return packets.

For example, two internal machines access the same HTTPS server simultaneously:

~~~text
Host A: 192.168.1.10:51500
Host B: 192.168.1.11:51500

Public router: 203.0.113.5
Server:        198.51.100.20:443
~~~

Both hosts happen to use the same source port `51500` because their private IP addresses differ. The router can create two distinct mappings:

| Protocol | Internal address/port | External address/port | Destination server |
| --- | --- | --- | --- |
| TCP | `192.168.1.10:51500` | `203.0.113.5:62001` | `198.51.100.20:443` |
| TCP | `192.168.1.11:51500` | `203.0.113.5:62002` | `198.51.100.20:443` |

When the server replies to `203.0.113.5:62001`, the router looks up its mapping table and forwards the packet to `192.168.1.10:51500`. Replies to port `62002` are forwarded to Host B. Thus, both flows stay separated despite sharing one public IPv4 address.

A NAT/PAT state entry typically stores information similar to:

- Transport protocol, such as TCP or UDP.
- Internal address and port before translation.
- External address and port after translation.
- Remote peer address and port, depending on how the device scopes mappings and filtering.
- State or expiration timeout of the mapping entry.

External port numbers can be allocated automatically from an available range. If the mapping table exhausts resources or available ports run out, the device cannot establish new flows. Consequently, NAT/PAT also imposes limits on concurrent connection counts.

### 3.1. How does PAT process packets?

For an outbound TCP connection, the general process is:

1. The internal host picks an ephemeral source port and sends a SYN packet to the server.
2. The router receives the packet, matches the NAT/PAT rule, and selects a public address/port.
3. The router records the mapping in its state table and transmits the translated packet outward.
4. The server replies to the public address/port present in the packet.
5. The router looks up the state table, rewrites destination fields back to the internal address/port, and delivers the packet to the originating host.
6. When the flow closes or state times out, the mapping entry is freed per device policy.

TCP has flags and connection states that help devices track flow progress. UDP lacks TCP's connection setup, yet NAT can still create temporary state from observed packets and expire it after an idle timeout. Consequently, a paused UDP stream may lose its mapping if the device times out.

ICMP does not use TCP/UDP ports. When handling certain ICMP messages, NAT devices may rely on identifier fields or quoted packet headers to associate messages with the original flow. Not all IP packet types are handled identically to TCP and UDP.

### 3.2. What must NAT adjust inside a packet?

When changing IP addresses or ports, the NAT device must update affected checksums. IPv4 has an IP header checksum; TCP checksums and UDP checksums (when used) cover a pseudo-header containing source and destination IP addresses along with the transport header. In UDP over IPv4, the checksum can be omitted per protocol rules. If a checksum is in use and addresses or ports change without updating the checksum properly, the receiver will drop the packet.

Fragmented packets, ICMP error messages carrying headers of offending packets, and certain protocols embedding addresses/ports inside payloads also complicate translation. Devices may require extra state tracking or protocol-specific helpers.

## 4. Outbound Connections vs. Inbound Connections

NAT/PAT usually works smoothly for connections initiated by internal hosts because the edge device sees the first packet and creates the mapping. For connections initiated by external hosts, the edge device may have no idea which internal machine should receive the packet.

### 4.1. Outbound connections

A host on a private network sends a request to an Internet server. The router creates a source mapping and forwards the packet outward. When replies return to the mapped address/port, the router checks state and delivers them to the internal host.

~~~text
Internal host            NAT/PAT Router             Internet server
192.168.1.10              203.0.113.5                198.51.100.20
     |                         |                            |
     |  192.168.1.10:51500     |                            |
     |  ---------------------> |                            |
     |                         |  203.0.113.5:62001         |
     |                         | -------------------------> |
     |                         |                            |
     |                         |  reply to :62001           |
     |                         | <------------------------- |
     |  translated to :51500   |                            |
     | <---------------------  |                            |
~~~

The return path is determined by the created state entry. If that entry is deleted or expires before communication finishes, subsequent packets may fail to reach the right host.

### 4.2. Inbound connections

Suppose an external Internet client actively sends a SYN to `203.0.113.5:443`. If the router has no matching mapping or port-forwarding rule, it does not know which internal machine should receive the request. The packet is normally dropped by NAT/firewall policy.

To publish an internal server, an administrator can configure DNAT or port forwarding:

~~~text
203.0.113.5:443  --DNAT-->  192.168.1.20:443
~~~

This rule routes matching connections to the chosen server. The server must have a service listening, internal firewalls must allow the traffic, and return packets must pass back through the device holding the corresponding NAT state.

Port forwarding usually suits services with stable internal addresses. If the server receives a new address via DHCP, the rule could point to the old address. DHCP reservations or appropriate static addressing can keep the forwarding target stable.

### 4.3. NAT does not automatically create inbound Internet reachability

Having a public address on a router does not mean every device behind it is directly reachable from the Internet. Under PAT, each flow normally requires a specific mapping. Without an existing state entry or DNAT rule, the router cannot infer which internal device is meant to receive an unsolicited connection.

This is a key distinction between the two connection directions. Outbound connections normally establish the state needed for replies; new inbound connections require pre-existing mappings, service-publishing rules, or alternate path-setup mechanisms.

## 5. NAT and the End-to-End Principle

The end-to-end principle in network design favors placing application-semantic functions at the endpoints whenever possible. The intermediate network mainly forwards data; the two endpoints handle functions like authentication, application-level reliability, and encryption.

NAT reduces the transparency of this model because the address an application sees internally can differ from the address observed from the Internet. A host cannot always advertise its private address as a globally routable address. New inbound connections also depend on the state and policy of NAT devices.

NAT does not make all end-to-end communication impossible. Outbound-initiated flows can still exchange traffic bidirectionally via stateful mappings. The sharpest impact appears when applications need external peers to initiate connections, multiple devices need to publish services, or endpoints must communicate directly without an intermediate server.

### 5.1. Impact on applications

Application categories sensitive to NAT include:

- **Self-hosted servers:** web, SSH, gaming, or file servers needing external access usually require port forwarding and firewall configuration.
- **Voice and video conferencing:** two devices may need direct audio/video exchange; private addresses inside payloads or dynamic ports can break connectivity without helper mechanisms.
- **Peer-to-peer (P2P) file sharing:** two hosts behind NATs may be unable to accept new connections from each other unless suitable mappings are established.
- **UDP-based applications:** UDP mappings can time out during idle periods, forcing applications to send keepalive packets or rebuild paths.
- **Protocols embedding addresses in payloads:** applications may send IP addresses or ports inside data payloads. A NAT that rewrites only IP/TCP/UDP headers may fail to update addresses embedded in the payload.

Some legacy or specialized protocols need an Application-Level Gateway (ALG), proxy, or relay to handle application-layer address/port info. An ALG can help certain protocols traverse NAT, but it also adds complexity and can cause failures when a device misinterprets protocol variants or encrypted payloads.

### 5.2. NAT traversal: STUN, TURN, and ICE

Real-time and P2P applications often need **NAT traversal** techniques to establish paths between endpoints.

- **STUN** lets a device discover the public address and port observed by a STUN server for its requests. This reveals information about the mapping NAT created; it does not guarantee every external peer can reach that mapping.
- **UDP hole punching** is a technique where endpoints coordinate sending outbound UDP packets to create mapping/filtering state in both NAT devices. Under compatible conditions, subsequent packets can travel directly between the two endpoints.
- **ICE** gathers and tests multiple candidate paths, such as local addresses, STUN-reflexive addresses, and relay paths. Both endpoints test address pairs to pick a working path.
- **TURN** provides a relay server when a direct path cannot be formed. Both endpoints exchange data through the relay, increasing bandwidth and latency while preserving connectivity in restrictive networks.

~~~text
                 +------------------+
                 | Signaling service|
                 +------------------+
                    /            \
                   /              \
             +---------+      +---------+
             | NAT A   |      | NAT B   |
             +---------+      +---------+
                  \              /
                   \  direct    /
                    \ candidate/
                     +--------+
                     | Peer A |
                     | Peer B |
                     +--------+

If direct path fails:
Peer A  <---->  TURN relay  <---->  Peer B
~~~

STUN, ICE, and TURN are commonly combined in WebRTC applications. STUN discovers mapped addresses; ICE orchestrates path probing; TURN acts as a relay fallback. Receiving a public address from a STUN server does not guarantee that address can accept connections from everywhere.

### 5.3. Why does hole punching not always succeed?

NAT behavior varies by how devices allocate mappings and filter incoming packets. Some NATs allow incoming packets from arbitrary external addresses once a mapping exists; others bind strictly to the remote destination address or port the internal host originally contacted. Symmetric NAT can allocate different external mappings per destination, making the address/port observed by STUN unusable for a different peer.

Other factors can also prevent direct connections:

- Firewalls blocking UDP or required ports.
- ISP networks introducing an extra NAT layer.
- An endpoint sitting behind multiple NAT routers.
- NAT dropping UDP mappings due to idle timeout.
- Enterprise policies permitting only specific traffic.

Therefore, applications need a relay or intermediate server fallback when direct connections fail. Test across diverse real-world network types rather than assuming one traversal technique works everywhere.

## 6. Double NAT and Carrier-Grade NAT

### 6.1. Double NAT

Double NAT happens when packets pass through two NAT devices before reaching the Internet. For example, a home router performs its own NAT while its WAN port receives a private address from an ISP modem/router:

~~~text
LAN Device
192.168.1.10
     |
     v
Home Router
WAN: 192.168.0.2
LAN: 192.168.1.1
     |
     v
ISP Modem/Router
WAN: public address
LAN: 192.168.0.1
     |
     v
Internet
~~~

Outbound connections usually still work because each device creates its own mapping. However, to reach an internal server from the Internet, an administrator may have to configure port forwarding on both devices. Configuring only the home router leaves incoming packets stopped at the upstream modem/router.

One way to eliminate an extra NAT layer is switching the upstream modem/router to bridge mode if supported by the hardware and ISP, or configuring the upstream device to forward to the downstream router. Changing operating mode must remain compatible with the ISP's Internet, voice, or TV services.

### 6.2. Carrier-Grade NAT

**Carrier-Grade NAT (CGNAT)** is NAT deployed inside an Internet service provider's network. Many subscribers share a pool of public IPv4 addresses. A home router may receive a WAN address from shared address space rather than a directly routable public IPv4 address.

A range designated for shared space between providers and subscribers is `100.64.0.0/10` per RFC 6598. Seeing an address from this range on a router's WAN interface is a strong indicator that CGNAT may be in use; confirm with the ISP since one indicator alone may not capture the entire configuration.

CGNAT renders port forwarding on a home router insufficient to expose a server to the Internet. Packets from the Internet first hit the ISP's NAT, where subscribers generally cannot create custom mapping rules. Some providers offer dedicated public IPv4 addresses, port-opening services, or alternate remote-access options depending on service tier.

## 7. NAT, Firewalls, and IPv6

### 7.1. NAT is not synonymous with a firewall

NAT translates address/port fields and maintains mapping state. A firewall enforces policies to permit, deny, or rate-limit traffic based on addresses, ports, protocols, connection state, and other criteria.

Home devices often combine NAT with a stateful firewall. Because the device only holds state for initiated outbound connections, many unsolicited inbound packets are blocked. However, that blocking stems from filtering policy and stateful inspection, not a guaranteed security property inherent to address translation alone.

Do not rely on NAT as the sole defense layer. Port-forwarded services still require security patches, strong authentication, access restrictions, and appropriate firewall rules.

### 7.2. IPv6 changes the addressing problem

IPv6 offers a vast address space, enabling devices to hold globally routable addresses without sharing a single public IPv4 address via PAT. This restores clearer end-to-end addressability across many architectures.

However, holding a global IPv6 address does not mean all packets are allowed inbound. An IPv6 firewall can still block unsolicited incoming connections, and administrators still need explicit access policies. Removing the need for PAT does not remove the need for perimeter security.

In IPv4/IPv6 transition environments, mechanisms such as NAT64 paired with DNS64 allow IPv6-only clients to access certain IPv4-only services. This addresses translation between two address families and requires dedicated design; do not confuse it with standard PAT inside IPv4 networks.

## 8. Common Operational Limitations and Errors with NAT

Several real-world failures stem from mistaken assumptions about mappings and state:

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Outbound Internet works, inbound access to internal server fails | Missing DNAT/port forwarding or blocked by firewall | Check public IP, forwarding rules, and firewalls at each layer |
| Port forwarding configured but still unreachable | CGNAT, double NAT, wrong internal IP, or service not listening | Check WAN address, intermediate routers, and listening ports |
| Calls or P2P connect intermittently | UDP mapping expired, strict NAT filtering, or port shifts | Check keepalives, ICE candidates, and relays |
| Legacy app breaks across NAT | Payload embeds IP/port or protocol needs ALG | Check application spec, ALG, proxy, or relay |
| Connections drop after idle period | NAT state entry timed out | Check TCP/UDP timeouts and keepalive mechanisms |
| New connections fail under heavy load | Port exhaustion or state table limits | Monitor NAT table usage, available ports, and device limits |

When investigating, determine the NAT device's location, pre- and post-translation addresses, protocol, source/destination ports, and when state entries are created or expire. Capturing traffic on both sides of the device shows whether packets are lost before NAT, inside NAT, or after NAT.

## 9. Procedure for Designing and Testing NAT/PAT Configuration

To support an application across NAT, follow this sequence:

1. **Determine connection direction:** does the app only initiate outbound connections, or must it accept unsolicited inbound connections?
2. **Map the path:** list routers, firewalls, modems, and provider NAT layers along the path.
3. **Identify protocols and ports:** distinguish TCP, UDP, ICMP, and dynamic ports actually used by the app.
4. **Choose translation mode:** SNAT/PAT for outbound traffic; DNAT or port forwarding to expose internal services.
5. **Define firewall policy:** allow only required protocols, ports, and sources; avoid overly broad access.
6. **Verify return path:** ensure replies pass back through the device holding mapping state without asymmetric routing breaking state.
7. **Check timeouts and capacity:** inspect idle timeouts, state-table limits, port pools, and concurrency behavior.
8. **Test from an external network:** test using a genuine external connection; reaching the public IP from inside the LAN depends on hairpin NAT.
9. **Prepare fallback paths:** if direct inbound connections are blocked by CGNAT or policy, consider dedicated public IPv4, IPv6, VPNs, reverse tunnels, or relays.

Important note: accessing a router's own public address from a host inside the same internal network is called hairpin NAT or NAT loopback. Not all routers support it. Therefore, failure to reach a service via the public IP from inside the LAN does not prove Internet port forwarding is broken. Always test from an independent external network.

## 10. Key Takeaways

NAT modifies IP addresses; SNAT rewrites source addresses, and DNAT rewrites destination addresses. PAT adds port translation so many devices can share a single public IPv4 address. NAT/PAT devices store mapping state to deliver reply packets back to the right internal endpoint.

Outbound connections usually establish mappings automatically when traffic starts, whereas new inbound connections require pre-existing mappings, DNAT rules, or traversal mechanisms. This affects self-hosted servers, real-time apps, and P2P traffic. STUN, ICE, and TURN help applications find direct paths or fall back to relays when needed; double NAT and CGNAT make exposing services harder.

NAT/PAT partially mitigates IPv4 address scarcity, yet adds state and reduces end-to-end transparency. It must be paired with firewalls, mapping lifecycle management, monitoring, and resilient application design. IPv6 reduces the need for address sharing via PAT, while still requiring perimeter filtering and protection.

### Self-Check Questions

1. Which packet address field distinguishes SNAT from DNAT?
2. Which details does PAT use to separate two flows sharing a single public IPv4 address?
3. Why can replies to an outbound connection be routed back by NAT to an internal machine, while a new inbound connection typically needs port forwarding?
4. What information must a NAT state table store to forward reply packets?
5. Is NAT synonymous with a firewall or data encryption? Explain.
6. Why can CGNAT make port forwarding on a home router insufficient?
7. What roles do STUN, ICE, and TURN play in establishing connections between two endpoints?
8. How does IPv6 reduce the need for PAT, and why are firewalls still necessary?
