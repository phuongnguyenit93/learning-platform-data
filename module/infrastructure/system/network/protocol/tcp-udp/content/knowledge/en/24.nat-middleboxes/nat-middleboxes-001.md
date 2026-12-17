# NAT and Flow Address and Port Translation

NAT (Network Address Translation) is a middlebox mechanism that modifies one or more IP address fields in a packet as it is forwarded between networks. With NAPT (Network Address and Port Translation), the device also modifies the TCP or UDP port so that multiple devices can share a single public IPv4 address. As a result, hosts on a private network can communicate with the Internet even though their internal addresses are not publicly routable.

When a packet traverses NAT, the device typically creates or looks up a mapping entry between the internal and external sides. Return packets are reverse-translated based on that entry so they return to the right host and original socket. NAT therefore affects addresses, ports, checksums, and flow state; it can also impact TCP connections, UDP datagrams, the ability to accept incoming connections from outside, and troubleshooting.

This lesson explains how NAT transforms addresses and ports, how devices maintain mappings for TCP/UDP, SNAT/DNAT types, port forwarding, hairpin NAT, and the symptoms to check when traffic cannot pass through a middlebox.

## Objectives

After this lesson, you will be able to:

- Explain NAT, NAPT/PAT, and why multiple hosts can share a single public IPv4 address.
- Trace source/destination IP and port changes across a NAT device.
- Distinguish SNAT, DNAT, static NAT, dynamic NAT, and port forwarding.
- Describe connection tracking and mapping timeouts for TCP and UDP.
- Explain why NAT must update checksums and handle IP fragmentation cases.
- Distinguish address translation functions from firewall/filtering policies.
- Identify hairpin NAT, double NAT, and CGNAT.
- Use packet captures and the conntrack table to diagnose mappings, port exhaustion, and dropped flows.

## 1. Why is NAT needed?

IPv4 has a finite address space. Internal networks typically use private addresses that are not directly routable on the Internet. The three common private address ranges defined by RFC 1918 are:

| IPv4 Range | Scope |
|---|---|
| 10.0.0.0/8 | 10.0.0.0 to 10.255.255.255 |
| 172.16.0.0/12 | 172.16.0.0 to 172.31.255.255 |
| 192.168.0.0/16 | 192.168.0.0 to 192.168.255.255 |

An edge router can allow multiple hosts to share a single public address. When each host opens an outbound TCP or UDP flow, the router translates the source address and usually the source port to create a distinct mapping.

Example:

- A laptop with address **192.168.1.10** opens a TCP connection from source port **51514**.
- The router has public address **203.0.113.7**.
- The destination server is **198.51.100.20:443**.
- NAT can rewrite the source tuple from **192.168.1.10:51514** to **203.0.113.7:40001**.

The addresses 203.0.113.0/24 and 198.51.100.0/24 in the example belong to ranges reserved for documentation, not Internet addresses for real deployment.

NAT does not turn a private address into a routable public address. It translates packet information at the network boundary and keeps state so that return packets are forwarded back to the right internal endpoint.

## 2. NAT, NAPT, and PAT

The terms are often used almost interchangeably, though there are differences:

- **NAT:** general term for translating source or destination IP addresses.
- **Basic NAT:** translates IP addresses; in the simple model, a mapping can be one internal address corresponding to one external address.
- **NAPT:** translates network addresses and transport ports. One public address can serve multiple internal endpoints via different mapped ports.
- **PAT (Port Address Translation):** a common name in networking products to describe port translation, usually NAPT.

In home networks, when people say "NAT router", they usually mean NAPT: multiple private hosts share a single public IPv4 address and are distinguished by external ports.

A mapping is usually tied to the protocol and part or all of the flow's information. A common representation for identifying a flow is the 5-tuple:

1. Source IP.
2. Source port.
3. Destination IP.
4. Destination port.
5. Transport protocol, such as TCP or UDP.

NATs may use different mapping and filtering policies; not every device uses the same key or the same behavior for all protocols.

## 3. How does a flow change across NAPT?

Consider a laptop on a private network opening an HTTPS connection to an external server.

~~~text
Private network                    NAT router                       Internet
192.168.1.10                       203.0.113.7                       198.51.100.20
    |                                  |                                  |
    | TCP SYN                          |                                  |
    | 192.168.1.10:51514               |                                  |
    | -> 198.51.100.20:443             |                                  |
    |--------------------------------->|                                  |
    |                                  | create mapping                   |
    |                                  |                                  |
    |                                  | TCP SYN                          |
    |                                  | 203.0.113.7:40001                |
    |                                  | -> 198.51.100.20:443             |
    |                                  |--------------------------------->|
    |                                  |                                  |
    |                                  | TCP SYN-ACK                      |
    |                                  | 198.51.100.20:443                |
    |                                  | -> 203.0.113.7:40001             |
    |                                  |<---------------------------------|
    |                                  | look up mapping & reverse-translate
    | TCP SYN-ACK                      |                                  |
    | 198.51.100.20:443                |                                  |
    | -> 192.168.1.10:51514            |                                  |
    |<---------------------------------|                                  |
~~~

Illustrative mapping table:

| Observation Point | Source | Destination |
|---|---|---|
| LAN side before NAT | 192.168.1.10:51514 | 198.51.100.20:443 |
| WAN side after NAT | 203.0.113.7:40001 | 198.51.100.20:443 |
| Return packet on WAN side | 198.51.100.20:443 | 203.0.113.7:40001 |
| Return packet on LAN side after reverse translation | 198.51.100.20:443 | 192.168.1.10:51514 |

The router remembers the relationship between the inside endpoint and the endpoint represented on the outside. When it receives a return packet destined for 203.0.113.7:40001, it looks up the mapping and changes the destination back to 192.168.1.10:51514.

Another connection from a different host can use the same public IP but be assigned a different external port, for example 203.0.113.7:40002. Port mapping allows the router to distinguish flows.

## 4. SNAT and DNAT

NAT is often described by which side's address is modified.

**SNAT (Source NAT)** modifies the source address of a packet. This is the type typically used when hosts on a private network access the Internet. NAPT combines SNAT with changing the source port.

Example:

~~~text
Before SNAT:
192.168.1.10:51514 -> 198.51.100.20:443

After SNAT:
203.0.113.7:40001 -> 198.51.100.20:443
~~~

**DNAT (Destination NAT)** modifies the destination address. A common case is port forwarding: the router receives connections to a public address and forwards them to an internal server.

Example:

~~~text
Before DNAT:
198.51.100.50:53000 -> 203.0.113.7:8443

After DNAT:
198.51.100.50:53000 -> 192.168.1.50:443
~~~

Here the router forwards connections from public port 8443 to internal server 192.168.1.50 port 443. The server may need an appropriate default gateway so that return packets go back through the same NAT device; if the return path goes through a different router, the connection may fail due to asymmetric routing.

| Type | Modified Fields | Use Case |
|---|---|---|
| SNAT | Source IP, possibly source port | Private host going out to external network |
| DNAT | Destination IP, possibly destination port | Port forwarding or directing traffic to internal services |
| Static NAT | Fixed address mapping | One inside host bound to a fixed outside address |
| Dynamic NAT | Mapping allocated from an external address pool | Translating an inside address to an available outside address |
| NAPT/PAT | Address and port | Multiple private endpoints sharing one public IP |

SNAT and DNAT can both appear along a single path. For example, a packet forwarded between two networks can have its destination translated at the edge router and then its source translated at another device.

## 5. Connection tracking and the NAT table

To translate return packets, NAT needs to remember the mappings it has created. Many routers/firewalls use **connection tracking (conntrack)** to track flow state and associate packets with the corresponding entry.

An entry can contain:

- Protocol: TCP, UDP, or a supported traffic type.
- Original tuple seen on one side.
- Tuple after translation.
- Flow state or tracking information.
- Last activity timestamp and timeout.
- Byte/packet counters and platform-specific metadata.

Conceptual example:

~~~text
Original direction:
192.168.1.10:51514 -> 198.51.100.20:443

Translated direction:
203.0.113.7:40001 -> 198.51.100.20:443

Reply direction:
198.51.100.20:443 -> 203.0.113.7:40001

Reverse translation:
198.51.100.20:443 -> 192.168.1.10:51514
~~~

NAT does not necessarily create a mapping for every packet. The first packet can create the entry; subsequent packets look up the entry to apply the same translation. Return packets are matched by the reverse tuple or related information and then translated back to the internal endpoint.

Conntrack can also serve a stateful firewall. However, **translation** must be distinguished from **filtering**: a NAT entry does not by itself mean all inbound packets are allowed. The firewall can use conntrack state to decide whether to allow or drop a packet according to policy.

## 6. How does NAT track TCP and UDP differently?

TCP has clearer connection state at the transport layer. NAT/firewalls can observe SYN, ACK, FIN, and RST to estimate the flow lifecycle. A mapping may be kept in different states during and after connection closure. A device may use separate timeouts for established, active, closing, or incomplete handshake connections.

UDP has no handshake or connection state at the protocol layer. However, NAT still commonly creates a stateful mapping based on the first datagram and refreshes a timer when matching traffic appears. If there are no packets for a period of time, the UDP entry may expire and be deleted.

| Characteristic | TCP through NAT | UDP through NAT |
|---|---|---|
| Mapping creation | Usually upon seeing the first packet of the flow, typically an outbound SYN | Usually upon seeing the first matching datagram |
| Transport tracking | Can use SYN/ACK/FIN/RST states | No handshake; relies primarily on tuple and activity time |
| Timeout | Usually varies by TCP state | Usually based on idle time, can be short |
| Inbound packet without mapping | Usually blocked by firewall/NAT policy or cannot be translated | Usually blocked or has no endpoint to translate to |
| Impact when mapping expires | Connection may be severed even though endpoints still think the socket is open | Subsequent datagrams may miss the old mapping or create a new mapping |

There is no single standard timeout value that applies to all NATs. Lifetimes depend on the device, configuration, flow state, and provider policy. A UDP application that needs to keep a mapping alive across NAT can send keepalives, but it must choose an appropriate interval and avoid generating unnecessary traffic. Keepalives do not guarantee that every middlebox along the path keeps the mapping.

## 7. Mapping, filtering, and ability to accept incoming connections

Two behaviors that are often conflated are mapping and filtering:

- **Mapping behavior:** how NAT decides which external endpoint represents an internal endpoint when sending outbound.
- **Filtering behavior:** how NAT/firewall decides which packets from external endpoints are permitted back in to the internal endpoint through that mapping.

Some devices allow return packets from multiple source addresses to the same mapping; others restrict return sources to the endpoint the internal host communicated with. The specific behavior affects peer-to-peer communication and NAT traversal.

You should not infer that having a mapping means any host on the Internet can send to the internal host. Firewall policies, filtering behavior, port mapping, and conntrack state can all affect this.

For a service that needs to accept new connections from the Internet, common options are:

- Port forwarding/DNAT on a router controlled by the administrator.
- Static mapping or a direct public address.
- A reverse proxy or load balancer in a routable network.
- A NAT traversal mechanism suited to the application, which may require a relay.

Opening a port should be accompanied by firewall rules limiting allowed sources, protocols, and services. NAT is not an application authentication layer.

## 8. Port forwarding and hairpin NAT

**Port forwarding** creates a static or semi-static DNAT rule. For example, all TCP connections to 203.0.113.7:8443 are forwarded to 192.168.1.50:443.

For port forwarding to work, both the outbound and return paths must be checked:

1. The router receives packets on the configured public IP and port.
2. DNAT changes the destination to the internal IP/port.
3. The firewall allows the packet to be forwarded.
4. The internal server has a service listening on the right address and port.
5. The server sends replies via a gateway that can perform reverse mapping translation.
6. No ACL or other middlebox blocks the path.

**Hairpin NAT (NAT loopback)** occurs when a client on the LAN accesses the router's own public IP to reach a server that is also on the LAN. The router must translate the packet back inward, and in some designs also perform SNAT to ensure the server sends replies back through the router. Without hairpin support, an internal client may be able to reach the server by its private IP but fail to reach it by the public hostname/IP.

Example:

~~~text
LAN client: 192.168.1.10
Public service: 203.0.113.7:8443
Internal server: 192.168.1.50:443

Client -> public endpoint -> NAT loopback -> internal server
~~~

An alternative is split-horizon DNS: the service hostname resolves to the private IP when queried from the LAN and to the public IP when queried from outside. This avoids hairpin NAT if DNS and the network architecture support it.

## 9. Double NAT and CGNAT

**Double NAT** occurs when packets pass through two NAT devices in series, such as a home router behind an ISP modem/router. Each device has its own mapping. Port forwarding may need to be configured on both layers; if configured only on the inner home router, connections from the Internet may still stop at the upstream NAT device.

**Carrier-Grade NAT (CGNAT)** is NAT operated by a service provider so multiple subscribers share public IPv4 addresses. A home router may receive a WAN address in a private range or the 100.64.0.0/10 range, reserved for shared address space. In this case, the user does not control the carrier-layer NAT, so port forwarding on the home router will not necessarily allow inbound connections from the Internet.

Possible signs include:

- The WAN address on the router differs from the public address observed by external services.
- The WAN address falls within RFC 1918 or 100.64.0.0/10.
- Local port forwarding is configured properly, yet inbound connections still do not reach the router.
- Multiple subscribers share a public IPv4 address and mappings are managed by the carrier.

Possible solutions include requesting a public IP from the ISP, using IPv6 if both ends support it, deploying a VPN/tunnel to a public endpoint, or using a relay/reverse proxy. The choice depends on the service, provider, and security policy.

## 10. How does NAT fix checksums and handle packets?

When NAT changes an IP address or TCP/UDP port, the associated checksums must be updated so the packet remains valid.

- The IPv4 header checksum covers the IPv4 header. If the source or destination IP changes, the IPv4 header checksum must be adjusted.
- The TCP checksum covers the TCP header, TCP payload, and an IP pseudo-header containing the source/destination IP addresses. Changing an IP address or port requires updating the TCP checksum.
- The UDP checksum also uses the IP pseudo-header and covers the UDP header and payload. NAT must adjust the UDP checksum when changing information included in the checksum calculation.

For UDP/IPv4, a checksum of 0 means the sender is not using a UDP checksum; this case has special rules. For IPv6, the UDP checksum is normally mandatory, except in certain special cases defined by standards. NAT cannot arbitrarily omit the IPv6 UDP checksum.

If NAT changes the port, it must also update the transport checksum. The device may recompute the entire checksum or use incremental checksum adjustment.

### IP fragmentation

An IP packet can be fragmented into multiple fragments. Usually only the first fragment contains the TCP/UDP header and ports; subsequent fragments contain only the remaining IP payload. This is challenging for NAT/NAPT because it needs ports to identify the mapping.

The NAT device must correlate fragments of the same datagram, process the first fragment to learn the transport tuple, and apply a consistent address translation to the related fragments. If a fragment is lost, arrives out of order, or is dropped by a firewall, the complete datagram may fail to reach the transport layer.

During troubleshooting, do not assume every fragment carries TCP/UDP ports. Check the IP identification, fragment offset, and MF/DF flags in IPv4, or the Fragment extension header in IPv6.

## 11. NAT and protocols that embed addresses in payloads

Some legacy or application protocols embed IP addresses or ports inside the payload. A NAT that only modifies IP/transport headers may be unaware of address fields embedded inside.

For example, a protocol may send a control message containing an IP address and port that the peer should connect to. If NAT modifies the header while the payload still carries a private address, the external peer may try to connect to an unroutable address.

An **Application Layer Gateway (ALG)** can parse the application protocol and rewrite the payload to match the post-NAT address/port. However, an ALG must understand the protocol accurately, and it can fail when the payload is encrypted or when the protocol evolves. Some modern applications use their own NAT traversal mechanisms instead of relying on an ALG.

Do not assume every NAT needs an ALG or that an ALG always helps. A misconfigured ALG can break sessions; when investigating, check whether the device has a helper enabled for the protocol in question.

## 12. NAT traversal for UDP applications

Peer-to-peer applications using UDP may need two endpoints behind NAT to communicate directly. Because mapping and filtering depend on the device, knowing only the peer's private address is not enough.

Common mechanisms:

- **STUN:** helps an endpoint discover the public IP/port observed by a STUN server and gather candidate information.
- **ICE:** tests candidate pairs and checks paths to find a viable peer-to-peer route.
- **TURN:** provides a relay when two endpoints cannot establish a direct path.
- **UDP hole punching:** both endpoints send datagrams outbound around the same time to create mappings; success depends on the NAT type, filtering, and network path.

No technique guarantees traversal through every NAT/firewall. Symmetric or endpoint-dependent mapping, CGNAT, strict firewalls, and mobile networks can cause direct paths to fail. TURN or a relay is a more reliable fallback when a direct path is unavailable.

NAT traversal does not replace security. Applications still need peer authentication, data encryption, and anti-spoofing/replay protection as required.

## 13. NAT and IPv6

IPv6 has a large address space, allowing many devices to use routable global unicast addresses without needing to share a single public IPv4 address via NAPT. Even so, stateful firewalls are still commonly used to control inbound/outbound connections.

Some networks deploy NAT64 to let IPv6-only clients access IPv4 services. NAT64 translates between IPv6 and IPv4, often paired with DNS64 to synthesize IPv6 addresses for names that only have IPv4 records. This is a translation mechanism between two IP versions, distinct from IPv4 NAPT used to share a public IPv4 address.

You should not conclude that IPv6 does not need a firewall just because it does not need NAT44. Direct routability does not mean every inbound connection should be permitted.

## 14. Diagnosing NAT with conntrack, tcpdump, and Wireshark

When a connection fails to traverse NAT, observe both sides of the device if possible. A LAN-side capture shows the pre-translation tuple; a WAN-side capture shows the post-translation tuple.

### Inspecting the conntrack table on Linux

On Linux, there is the `conntrack` tool from the `conntrack-tools` package:

~~~bash
sudo conntrack -L
~~~

You can filter by protocol or address if your tool version supports the corresponding options:

~~~bash
sudo conntrack -L -p tcp
sudo conntrack -L -p udp
~~~

This command reads conntrack state; administrative privileges are usually required. Output can display the original tuple, reply tuple, and entry state. Do not share raw output if it contains sensitive addresses or network details.

To view firewall/NAT rules on a system using nftables:

~~~bash
sudo nft list ruleset
~~~

This command reads the current configuration. Actual syntax and backends depend on the operating system and the device's network management tools.

### Capturing packets on both sides of NAT

LAN-side example:

~~~bash
sudo tcpdump -ni eth1 -nn 'host 192.168.1.10 and tcp port 443'
~~~

WAN-side example:

~~~bash
sudo tcpdump -ni eth0 -nn 'host 198.51.100.20 and tcp port 443'
~~~

In Wireshark, check:

| Field / Indicator | What to Compare |
|---|---|
| Source IP/port | Did it change from the private address to the public tuple? |
| Destination IP/port | Was it DNATed to the internal server? |
| TCP SYN/SYN-ACK/FIN/RST | How are TCP mappings created and closed? |
| UDP datagrams | Does the UDP mapping exist and remain active? |
| TCP/UDP checksum | Are there checksum warnings; should checksum offload at the capture point be considered? |
| ICMP errors | Are there unreachable or fragmentation-needed messages? |
| IP fragments | Are fragments complete and consistently translated? |

Investigation workflow:

1. Identify the socket's address/port and protocol on the LAN side.
2. Capture packets before NAT to record the original tuple.
3. Capture packets after NAT to confirm source/destination were translated as expected.
4. Check conntrack to see whether the mapping exists, its timeout is still valid, and the reply tuple matches.
5. Check firewall policies and rule counters to distinguish mis-translated packets from filtered packets.
6. Verify whether the return path goes through the right NAT.
7. For UDP, check the mapping timeout and keepalive interval.
8. For port forwarding, verify the internal listener, default gateway, and firewall on the server.
9. If double NAT or CGNAT is present, identify each NAT layer along the path.

If you see SYN packets on the LAN but no corresponding tuple on the WAN, the issue may lie in routing, NAT rules, firewall rules, or interfaces. If packets go out on the WAN but replies do not return, check the Internet path, filtering, mapping timeouts, and NAT on the opposite side. If replies arrive on the WAN but do not appear on the LAN, check conntrack, reverse translation, and the forwarding firewall.

## 15. Common errors

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Inside hosts reach the Internet, but the Internet cannot reach inside hosts | Missing DNAT/port forwarding or firewall block | Check inbound mappings and forward rules |
| TCP connection resets after an idle period | Mapping or state deleted; middlebox timeout | Check TCP state timeouts and firewall logs |
| First UDP request succeeds, subsequent responses do not arrive | UDP mapping expired or filtering blocks peer | Check conntrack and keepalives |
| Port forwarding is right, yet unreachable from LAN via public IP | Hairpin NAT not supported | Use hairpin rules or split-horizon DNS |
| Port forwarding on home router does not work from Internet | Double NAT or CGNAT | Compare WAN IP with externally observed public IP |
| Some new flows fail under high load | NAT port pool or conntrack table exhausted | Monitor entry count and port allocation |
| Only one direction of the flow works | Asymmetric routing or mismatched reverse NAT | Capture both directions and check routes |

A single public IP has a finite number of source ports. If multiple endpoints open too many simultaneous flows to the same destination, NAT may run out of available ports or hit the conntrack limit. The device may refuse new mappings or evict old entries according to policy. Monitor port utilization, conntrack counts, and NAT logs when failures appear only under load.

## 16. Common misconceptions

- **NAT and firewall are the same function.** False; NAT changes addresses/ports, while a firewall decides whether to permit or block traffic. One device can do both.
- **Having NAT automatically makes internal hosts secure.** False; NAT does not replace authentication, network segmentation, or firewall policies.
- **All inbound connections are blocked by NAT.** Not necessarily; DNAT, static mappings, or existing mappings can allow packets in, depending on filtering.
- **UDP has no connections, so NAT does not need to keep state.** False; NAPT typically creates timed mappings for UDP datagrams.
- **An existing mapping means any external source is allowed to send in.** False; filtering behavior and firewall policies determine which sources are accepted.
- **Port forwarding only requires configuring the router.** Not enough; the server must listen on the right port, firewalls must allow it, and the return path must go back through the right NAT.
- **IPv6 needs no inbound control because it needs no NAPT.** False; stateful firewalls are still required.
- **Bad checksums in a capture on the sending host are always a NAT bug.** False; checksum offload can cause captures taken before the NIC finishes the checksum to show warnings.

## Conclusion

NAT translates IP addresses, and NAPT also translates TCP/UDP ports so multiple endpoints can share an external address. Devices store mappings and look up return packets to reverse-translate them back to the right internal socket. SNAT typically handles outbound traffic; DNAT and port forwarding direct traffic to internal services. TCP and UDP mappings have different lifecycles, timeouts, and filtering behaviors; NAT must also update checksums and handle fragmentation. When troubleshooting, compare pre- and post-NAT tuples and inspect conntrack, firewalls, return paths, and each middlebox layer instead of checking only the socket at one end.
