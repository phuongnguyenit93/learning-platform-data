# Packetization Layer PMTU Discovery and Paths That Block ICMP

A small packet may reach the destination host while a larger packet gets lost on the very same path. This situation often arises when a path includes multiple link types, a VPN or tunnel that reduces the maximum packet size, or when network devices block the ICMP notifications needed for Path MTU Discovery (PMTUD).

PMTU is the largest IP packet size that can cross the entire path without fragmentation. If the sender does not know this limit, it may emit oversized packets. When ICMP messages are blocked, oversized packets are silently dropped and the application sees only slow connections, hangs, or incomplete transfers. Packetization Layer Path MTU Discovery (PLPMTUD) addresses this by using transport- or application-layer feedback to test packet sizes, reducing dependence on ICMP.

After this lesson, you will be able to:

- Distinguish a single link's MTU, a path's PMTU, and the PLPMTU usable by the packetization layer.
- Describe classic ICMP-based PMTUD for IPv4 and IPv6.
- Recognize the PMTU black hole phenomenon when ICMP notifications are filtered.
- Explain how PLPMTUD probes packet sizes using probes and positive acknowledgment feedback.
- Distinguish PLPMTUD from DPLPMTUD for datagram protocols.
- Use `ping`, `tracepath`, `tcpdump`, Wireshark, and OS tools to isolate MTU errors.
- Choose appropriate mitigations, including permitting required ICMP, adjusting MTU or MSS, and deploying packetization-layer PMTU probing.

## 1. MTU, PMTU, and PLPMTU

**MTU (Maximum Transmission Unit)** is the maximum network-layer packet size that an interface or link can transfer in a single transmission without requiring network-layer fragmentation. MTU is usually configured in bytes. Standard Ethernet has an IP MTU of 1500 bytes, though some access technologies, tunnels, or VPNs have smaller limits.

**PMTU (Path MTU)** is the smallest MTU among the links on a path from source to destination. A path may traverse Ethernet, routers, WAN links, and VPN tunnels. Even if the endpoint interfaces support 1500-byte packets, a middle segment supporting only smaller packets dictates the PMTU.

**PLPMTU (Packetization Layer Path MTU)** is the maximum packet size that a protocol's packetization layer can safely use after probing the path. The packetization layer can be TCP or a datagram protocol such as QUIC or an application protocol over UDP. PLPMTUD is the method of finding this size using feedback signals at that layer.

```text
Sender           Access Network      Router / VPN       Dest Network     Receiver
MTU 1500  --->     MTU 1500    --->    MTU 1380   --->    MTU 1500   --->
                                          ^
                                     smallest link

Path PMTU does not exceed 1380 bytes.
```

The number 1380 in the diagram is just an example. Actual PMTU depends on the current path and can change when routing, tunnels, or network policies change. The two directions of a session may also have different PMTUs because the return path may differ from the forward path.

### 1.1. IP Size Is Not Application Data Size

MTU applies to the IP packet, which includes the IP header and its carried payload. That payload may in turn hold a TCP/UDP header and application data. Therefore, an application cannot assume it can send a message equal to the full MTU.

With a 1500-byte MTU and optionless headers:

| Case | IP Header | Transport Header | Maximum Data by Basic Calculation |
|---|---:|---:|---:|
| IPv4 + TCP | 20 bytes | 20 bytes | 1460 bytes |
| IPv6 + TCP | 40 bytes | 20 bytes | 1440 bytes |
| IPv4 + UDP | 20 bytes | 8 bytes | 1472 bytes |
| IPv6 + UDP | 40 bytes | 8 bytes | 1452 bytes |

These are illustrative calculations using base headers. TCP options, IPv6 extension headers, encapsulation, and extra headers reduce the actual data that can fit into a packet. With TCP, the maximum data size in a segment is commonly called MSS (Maximum Segment Size); MSS is not MTU.

## 2. Why Is Path MTU Discovery Needed?

A sender typically knows only the MTU of its local interface. It does not necessarily know whether intermediate links along the path have lower MTUs. If it emits a packet larger than the next link's MTU, the router must handle the packet according to the IP version's rules and relevant flags.

### 2.1. Classic PMTUD with IPv4

With IPv4, classic PMTUD typically sends packets with the DF (Don't Fragment) flag enabled. DF instructs routers not to fragment that IPv4 packet. If the packet exceeds the next link's MTU, the router drops the packet and sends ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed and Don't Fragment was Set) back to the source. The message may include the next-hop MTU.

The source receives the notification, lowers the packet size, and retries. This repeats until packets can cross the path. Avoiding mid-path fragmentation avoids reassembly overhead and losing the entire datagram if a single fragment is lost.

### 2.2. PMTUD with IPv6

IPv6 routers do not fragment packets on behalf of the source. If an IPv6 packet is too large for the next link, the router drops the packet and sends ICMPv6 Packet Too Big (Type 2, Code 0) to the source, along with the link's MTU. The source adjusts the packet size; if IPv6 fragmentation is needed, the source node performs it using a Fragment extension header.

ICMPv6 Packet Too Big is a critical component of IPv6 operation. Blocking all ICMPv6 can break PMTUD and many other network functions even when small packets still pass.

### 2.3. ICMP Is Control Messaging, Not Application Data

ICMP and ICMPv6 carry messages about packet forwarding status, destination errors, and diagnostic functions. They are not transport protocols replacing TCP or UDP. In PMTUD, routers notify the source so the source knows a packet exceeded the MTU limit at a hop.

Firewalls may filter ICMP for security policy reasons, but mistakenly blocking the messages needed for PMTUD prevents the source from receiving the signal to reduce size. A sound policy permits relevant ICMP/ICMPv6 messages to reach the appropriate source, with stateful inspection and reasonable rate limits, rather than blocking everything blindly by protocol name.

## 3. PMTU Black Hole: Small Packets Pass, Large Packets Vanish

A **PMTU black hole** occurs when packets larger than the PMTU are dropped on the path, while the ICMP notifications reporting oversized packets fail to reach the source. The sender keeps using an unsuitable size or waiting for replies; it does not know to shrink the packets.

A common example:

1. A client establishes a TCP connection because the handshake only needs relatively small packets.
2. The application sends a small request and receives a response.
3. The server sends a larger volume of data, creating IP packets that exceed the MTU of a tunnel along the path.
4. A router drops the oversized packets and emits ICMP notices requesting a size reduction.
5. A firewall or intermediate device blocks those ICMP messages.
6. The client never receives the required data; TCP may retransmit multiple times and then time out.

Symptoms may include:

- A TCP connection is established, yet large data transfers stall.
- A web page loads its initial parts but fails to load full content, or a TLS session hangs during a data exchange stage.
- Pings with small payloads succeed while pings with large payloads fail.
- TCP retransmissions spike in one direction while small requests or connections still work.
- The failure occurs only when traversing a VPN, PPPoE, tunnel, or specific network route.

These symptoms suggest an MTU issue, though they do not prove it by themselves. Packet loss from congestion, firewalls filtering application traffic, routing bugs, overloaded servers, or timeouts can cause similar symptoms. Combine size tests, captures, and application feedback.

## 4. PLPMTUD: Probing PMTU at the Packetization Layer

PLPMTUD (Packetization Layer Path MTU Discovery) is designed to discover usable packet sizes using feedback observable by the packetization layer, such as transport ACKs or application-protocol responses. This approach does not depend entirely on whether ICMP makes it back to the source. ICMP Packet Too Big / Fragmentation Needed messages can still be used as helpful hints when received.

Instead of merely sending oversized packets and waiting for ICMP errors, the packetization layer actively sends **probes** of selected sizes. If a probe is confirmed to have reached the destination, that size is considered usable. Afterward, the packetization layer can test larger sizes to find a better limit.

### 4.1. Conceptual Probing Process

A simplified process can be described as follows:

```mermaid
flowchart TD
    A[Choose safe base PLPMTU] --> B[Send normal data]
    B --> C[Select larger probe size]
    C --> D[Send identifiable probe]
    D --> E{Positive feedback confirming probe?}
    E -->|Yes| F[Confirm new size]
    F --> G{Still want to probe larger?}
    G -->|Yes| C
    G -->|No| H[Use confirmed PLPMTU]
    E -->|No| I[Wait / retry per policy]
    I --> J{Evidence size is too large?}
    J -->|Yes| K[Lower size and use confirmed level]
    J -->|Unclear| B
    K --> B
```

Key steps:

1. **Select a base size:** start from a safe size supported by the protocol and environment.
2. **Send normal data:** maintain data transfer at the confirmed level so the connection does not depend on the probe being tested.
3. **Create a larger probe:** the packetization layer sends a packet or group of packets of a higher candidate size. The probe must be identifiable so feedback can be tied to the tested size.
4. **Confirm via positive feedback:** an ACK or equivalent response shows the probe traversed the path and reached a layer able to acknowledge it.
5. **Increase or search for the limit:** once a level is confirmed, larger sizes within valid bounds can be tested.
6. **Handle unconfirmed probes:** wait on a timer, retry within limits, and check other signals. If evidence indicates the packet was too large, fall back to the most recently confirmed size.

Not receiving an ACK for a probe does not automatically prove the MTU is too small. The packet may have been lost to congestion, an unresponsive peer, a hung application, or a lost ACK on the return path. Thus, PLPMTUD must avoid shrinking sizes prematurely from a single missing reply. Real algorithms use timers, repeated probes, retry limits, and black-hole detection to distinguish size failures from ordinary packet loss.

### 4.2. PLPMTUD and DPLPMTUD

PLPMTUD is the general packetization-layer method. DPLPMTUD (Datagram Packetization Layer PMTU Discovery) applies this approach to datagram protocols, where each packet is sent independently and the transport does not necessarily have built-in ACKs.

With TCP, ACKs and byte sequence numbers provide transport feedback to confirm data delivery. TCP can use that information alongside specially designed probes to probe segment sizes.

With plain UDP, UDP has no ACKs. If an application wants to probe datagram sizes with DPLPMTUD, the application protocol or upper transport must supply feedback capable of confirming probes. For example, a protocol can send a probe carrying an identifier and require the peer to reply. If no reply arrives, the application must be cautious because datagrams can be lost for many reasons.

QUIC runs over UDP yet implements ACKs at the QUIC layer and can perform PMTU probing via its own protocol mechanisms. This illustrates that observing UDP at the IP layer does not mean the protocol above lacks acknowledgments or reliability mechanisms.

## 5. TCP MSS, UDP, and Packet Size

### 5.1. MSS Is Not PMTU

During the TCP handshake, each endpoint can advertise an MSS indicating the maximum amount of TCP data it is willing to receive in a single segment. MSS typically excludes the IP header and TCP header. The TCP stack must account for PMTU, actual headers, and other limits when constructing segments.

With a 1500-byte IPv4 MTU and base headers, MSS is commonly 1460 bytes. If the path has a lower PMTU, TCP needs to reduce segment data size so the total IP packet does not exceed the limit. The MSS advertised in SYN reflects the peer's receive capability; it does not automatically discover the entire path's PMTU.

### 5.2. MSS Clamping Is a Helper Measure for TCP

Some routers or firewalls can adjust the MSS in SYN packets so both TCP endpoints select smaller segments. This technique is commonly called **MSS clamping**. It is helpful when a tunnel has fixed overhead and an edge device knows how many bytes to reserve for encapsulation.

MSS clamping only affects TCP. It does not fix UDP datagram sizes, does not replace PLPMTUD for datagram protocols, and can mask root causes if an arbitrary value is forced. The MSS value must be based on actual MTU and path overhead.

### 5.3. UDP Must Manage Datagram Sizes

UDP preserves datagram boundaries and does not automatically split a large application message into multiple safe datagrams. If an application sends an oversized datagram, IP can fragment it in IPv4 when permitted; IPv6 requires the source to perform fragmentation if a Fragment header is used. Losing one fragment can prevent the entire datagram from being reassembled.

UDP applications should choose datagram sizes aligned with the confirmed PLPMTU. If large content must be sent, split the data at the application layer or use a transport with proper segmentation, acknowledgments, and congestion control. Do not assume every network supports datagrams close to the 1500-byte Ethernet MTU.

## 6. Diagnosing PMTU and Blocked ICMP

When suspecting a PMTU black hole, compare behavior with small vs. large packets, identify the path, and then observe whether ICMP notifications appear and reach the source.

### 6.1. Verify Interfaces and Routes

On Linux:

```bash
# View MTU and interface status
ip link show

# View the selected route to a destination address
ip route get 203.0.113.20

# Probe path and observe PMTU info if available
tracepath -n 203.0.113.20
```

Replace the example address with the actual destination address. `ip link` reports local MTU; it does not directly tell you the end-to-end PMTU. `tracepath` can help observe hop-by-hop limits, though results depend on ICMP replies and network policies.

On Windows:

```powershell
# View MTUs of IPv4 interfaces
netsh interface ipv4 show subinterfaces

# View IP interface addresses and MTUs
Get-NetIPInterface |
    Format-Table InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# View routes to destinations
Get-NetRoute -AddressFamily IPv4
```

### 6.2. Test Packet Sizes with Ping

Ping provides a preliminary check of what packet sizes can pass. For IPv4 on Linux, you can disallow fragmentation with `-M do`:

```bash
# 1472 bytes ICMP payload + 8 bytes ICMP + 20 bytes IPv4 = 1500 bytes
ping -M do -s 1472 203.0.113.20

# Retry with smaller payload
ping -M do -s 1352 203.0.113.20
```

On Windows, `-f` sets the Don't Fragment flag for IPv4 and `-l` selects the ICMP data size:

```powershell
# Total basic IPv4 packet is 1500 bytes
ping -f -l 1472 203.0.113.20

# Test with smaller size
ping -f -l 1352 203.0.113.20
```

For IPv6, you can test an appropriately sized ICMPv6 payload:

```bash
# 1452 bytes payload + 8 bytes ICMPv6 + 40 bytes IPv6 = 1500 bytes
ping -6 -s 1452 2001:db8::20
```

These numbers assume base IP headers and a 1500-byte target MTU. If the target MTU differs, adjust the payload using: MTU minus IP header minus ICMP/ICMPv6 header. `ping` syntax and PMTU handling may vary by OS or implementation.

If a large size fails, reduce incrementally or use binary search to narrow down the threshold, then retest. However, ping is not an absolute PMTU measurement: the destination may block ICMP Echo, routers may rate-limit ICMP, forward and return paths may differ, or ICMP errors may be filtered. Cross-check ping results against application traffic and captures.

### 6.3. Capture ICMP and TCP Retransmissions

On Linux, use tcpdump to observe ICMP, ICMPv6, and related TCP traffic:

```bash
# Observe ICMP and ICMPv6 messages
sudo tcpdump -ni any 'icmp or icmp6'

# Observe TCP connection to application server
sudo tcpdump -ni any 'host 203.0.113.20 and tcp'

# Save capture to open in Wireshark
sudo tcpdump -ni any 'host 203.0.113.20' -w pmtu-check.pcap
```

In Wireshark, useful display filters include:

```text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
```

The first filter finds IPv4 Fragmentation Needed messages; the second finds ICMPv6 Packet Too Big. The TCP filters help observe signs of retransmissions and duplicate ACKs. If a capture at the source shows no ICMP, the notification may not have been emitted, may have been blocked before the capture point, or may have arrived on another interface. Capturing at a router or the remote side can help pinpoint where it is lost.

### 6.4. Interpreting Results

| Observation | Possible Meaning | Next Step |
|---|---|---|
| Both small and large packets succeed | Path likely supports the tested size | Verify the application's actual protocol, address, and path |
| Small packets succeed, large packets receive Fragmentation Needed / Packet Too Big | A hop has an MTU lower than the tested size | Verify the source receives ICMP and adjusts packet size |
| Small packets succeed, large packets are silent | Possible PMTU black hole, though could also be Echo filtering or packet loss | Capture ICMP at both ends and test with application traffic |
| TCP retransmissions spike when sending large responses | Large packets may be dropped or lost along the path | Check PMTU, ICMP, and bidirectional captures |
| Fails only when VPN or tunnel is enabled | Encapsulation may reduce usable MTU | Measure tunnel MTU and inspect overhead |

## 7. Example: A VPN Causing a PMTU Black Hole

An internal application runs normally when the client machine connects directly to the corporate network. When the user turns on the VPN, login still succeeds, but large file downloads consistently stall mid-transfer.

Investigation may reveal:

1. The TCP socket establishes and small requests receive replies.
2. The physical interface has a 1500-byte MTU, whereas the VPN tunnel has a lower MTU because it adds encapsulation headers.
3. Some IP packets are built at sizes suitable for the physical interface yet exceed the usable MTU of the tunnel.
4. The tunnel device or router drops those packets and emits ICMP notifications indicating the size is too large.
5. A firewall blocks those ICMP messages before they reach the source host.
6. The sender fails to reduce packet size appropriately, resulting in retransmissions and timeouts.

You can validate this hypothesis by comparing results with VPN on vs. off, checking the tunnel interface MTU, testing controlled ping sizes, and capturing ICMP at suitable points. If temporarily lowering the tunnel MTU makes the application work, that supports the hypothesis, though you should still determine the correct configuration and scope of impact.

## 8. Mitigations

Choose the fix based on where packets are being dropped and which protocol is in use:

1. **Permit necessary ICMP notifications:** configure firewalls/routers so ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big can reach their respective sources. For IPv6, do not block all ICMPv6 because core functions rely on it.
2. **Set an appropriate tunnel MTU:** account for encapsulation overhead and check both forward and return paths. Lower MTUs can reduce efficiency by increasing packet counts, so pick values after measuring.
3. **Use MSS clamping where appropriate:** can shrink TCP segment sizes across a tunnel, though it does not fix UDP datagrams and does not replace general PMTU discovery.
4. **Deploy PLPMTUD or DPLPMTUD:** packetization-layer protocols actively probe sizes using confirmable feedback, helping operations when ICMP is unreliable.
5. **Keep UDP messages within safe limits:** applications should select sizes based on PLPMTU, chunk data if necessary, and implement missing-piece detection or expiration mechanisms.

Do not remediate by blocking more ICMP, broadly disabling PMTU mechanisms, or setting arbitrary MTUs on every interface. Such changes can make some routes work while degrading performance or breaking others.

## 9. Common Misconceptions

- **"The NIC's MTU is the PMTU."** Local MTU describes only a single link; PMTU is constrained by the smallest link along the entire route.
- **"Blocking ICMP only affects ping."** Blocking necessary error messages can break PMTUD and cause TCP or UDP to lose large packets.
- **"A small ping succeeding means the path is completely healthy."** A small ping only confirms a small ICMP packet received a reply; it does not test every size or every protocol.
- **"No ACK for a probe definitely means the MTU is too big."** Probes or ACKs can be lost due to congestion, peer errors, or return-path drops; PLPMTUD must verify before lowering size.
- **"MSS equals MTU."** MSS counts TCP data only, whereas MTU applies to the IP packet and includes headers.
- **"MSS clamping fixes every PMTU black hole."** This technique affects TCP only; UDP applications need their own mechanisms.
- **"IPv6 routers will fragment oversized packets."** IPv6 routers do not fragment packets; the source must adjust size or fragment itself per IPv6 rules.

## 10. Key Takeaways

PMTU is the IP packet size limit across an entire transmission path. Classic PMTUD uses ICMP notifications to tell the source when a packet exceeds a hop's MTU. If those notifications are blocked, small packets can still work while large packets are silently dropped, creating a PMTU black hole.

PLPMTUD probes sizes using probes and positive feedback at the packetization layer, reducing dependence on ICMP. For datagrams, DPLPMTUD requires the upper protocol to provide suitable confirmation signals. When diagnosing, check interface and tunnel MTUs, test controlled sizes, capture ICMP/ICMPv6, inspect retransmissions, and verify with real application traffic.
