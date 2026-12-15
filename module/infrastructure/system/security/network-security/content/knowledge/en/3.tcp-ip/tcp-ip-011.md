# MTU and Fragmentation in TCP/IP

## 1. Why Is Packet Size a Network Security Issue?

In a TCP/IP network, data can traverse Ethernet, Wi-Fi, PPPoE, VPNs, tunnels, and multiple routing devices before reaching its destination. Each hop has a limit on the IP packet size it can carry in a single transmission. That limit is called the **MTU (Maximum Transmission Unit)**. If an IP packet exceeds the next hop's limit, the system must split the packet according to protocol rules, reduce packet size at the source, or report an error.

Understanding MTU and **IP fragmentation** explains seemingly baffling issues: small-packet pings succeed yet HTTPS hangs; a VPN connects yet file downloads fail; DNS replies work intermittently; or firewalls/IDS/IPS fail to see full transport-layer details in individual IP fragments. This is foundational knowledge for configuring secure connections, locating bottlenecks, and analyzing traffic.

**Learning objectives for this lesson:**

- Distinguish interface MTU, Path MTU (PMTU), IP packet size, and TCP MSS.
- Read IPv4 `Identification`, `DF`, `MF`, and `Fragment Offset` fields and accurately compute fragment positions and sizes.
- Explain how IPv4 and IPv6 handle packets exceeding MTU, including over tunnels/VPNs.
- Analyze the role of ICMP/ICMPv6 in Path MTU Discovery and symptoms of a *PMTU black hole*.
- Recognize fragmentation risks to firewalls, NAT, and IDS/IPS and apply an appropriate inspection workflow.

## 2. How Do MTU, Path MTU, and MSS Differ?

### 2.1. MTU Is a Single-Link Limit

The **MTU** of an interface is the largest **IP packet** size (in bytes) that the interface can transmit on that link without IP-layer fragmentation. On standard Ethernet, the MTU is **1,500 bytes**; this number includes the IP header and IP payload, but **excludes** the Ethernet header, FCS, and physical-layer frame preamble. Some systems use *jumbo frames* (commonly configured near a 9,000-byte MTU), though this only works if all devices on the relevant network segment support it.

For example, an IPv4 packet with a 20-byte header and a 1,480-byte payload totals 1,500 bytes, fitting an Ethernet MTU of 1,500. If the payload grows by 1 byte, the packet exceeds that link's MTU.

**Path MTU (PMTU)** is the smallest MTU along the entire path a packet must traverse, measured in IP packet size at the layer considered. If a path has hop limits of 1,500 → 1,492 → 1,400 → 1,500 bytes, the effective PMTU at that time is **1,400 bytes**. PMTU can change when routing, tunnel configs, or network policies change; a 1,500-byte MTU on the source NIC does not guarantee a 1,500-byte PMTU to every destination.

### 2.2. TCP MSS Is Not MTU

**MSS (Maximum Segment Size)** limits the **TCP data** portion within a segment. TCP MSS does not include the IP header or TCP header. Without IP/TCP options or extension headers:

| Case | IP MTU | IP Header | TCP Header | Max MSS for MTU |
|---|---:|---:|---:|---:|
| TCP/IPv4 over Ethernet | 1,500 | 20 | 20 | 1,460 |
| TCP/IPv6 over Ethernet | 1,500 | 40 | 20 | 1,440 |
| TCP/IPv4 over path with 1,400 PMTU | 1,400 | 20 | 20 | 1,360 |

Rough calculation rule:

```text
MSS_TCP <= PMTU - IP header length - TCP header length
```

Actual MSS also depends on MSS values exchanged by both endpoints during the TCP handshake, options, extension headers, path changes, and OS PMTU handling. **MSS clamping** on a router/VPN can adjust the MSS advertised in TCP SYN to prevent creating overly large segments. However, it **only handles TCP**; UDP, QUIC, ICMP, and other protocols still require their own packet-size management.

> **Unit distinction:** MTU applies to an IP packet on one hop; PMTU applies to an IP packet across the entire path; MSS applies to data inside one TCP segment. MTU is not synonymous with speed, bandwidth, or application message size.

## 3. How Does IPv4 Fragment Packets?

### 3.1. Conditions for Fragmentation

An IPv4 datagram has a `Total Length` field (IP header plus payload). If the datagram exceeds the outgoing interface's MTU:

1. If flag **DF (Don't Fragment) = 0**, the sender or an intermediate router **may fragment** the IPv4 datagram into smaller packets to continue. A router can even split an already-existing fragment if it encounters a lower MTU.
2. If **DF = 1**, routers **must not fragment**. When the packet exceeds the next-hop MTU, the router drops the packet and normally returns **ICMP Destination Unreachable, Type 3, Code 4** (*Fragmentation Needed*) to the source, potentially including the offending hop's MTU. The source must reduce packet size accordingly.
3. IPv4 fragments are routed as independent IP packets and may arrive out of order. **The destination host performs reassembly** back into the original datagram. Intermediate routers normally do not reassemble before forwarding.

```mermaid
flowchart TD
    A["Router receives IP packet"] --> B{"Packet size <= outgoing MTU?"}
    B -- Yes --> C["Forward packet"]
    B -- No --> D{"IPv4 and DF = 0?"}
    D -- Yes --> E["Fragment IPv4, send each fragment"]
    D -- No --> F["Drop packet, report MTU to source"]
    F --> G["Source reduces packet size and retries"]
```

The error-reporting branch represents ICMP *Fragmentation Needed* for IPv4 with DF=1 or ICMPv6 *Packet Too Big* for IPv6. In practice, ICMP messages may be filtered, rate-limited, or lost.

### 3.2. IPv4 Header Fields to Read

| Field | Role in Fragmentation |
|---|---|
| `Identification` (16 bits) | Fragments of the same datagram carry the same ID so the destination reassembles matching fragments; matching also relies on source/destination addresses and protocol. |
| `DF` | Set to 1 to prohibit IPv4 fragmentation along the path. |
| `MF` (*More Fragments*) | Equals 1 if more fragments follow; the last fragment has `MF = 0`. |
| `Fragment Offset` (13 bits) | Starting position of this fragment's data within the original IP payload, expressed in **8-byte units**, not bytes. |
| `Total Length` | Length of **each individual fragment**, including that fragment's IP header. |
| `Protocol` | Identifies the encapsulated payload protocol (TCP, UDP, ICMP...); not every fragment contains the TCP/UDP header. |

When a datagram is unfragmented, normally `Fragment Offset = 0` and `MF = 0`. For a fragmented datagram, the first fragment has offset 0, middle fragments have `MF = 1`, and the final fragment has `MF = 0`. All fragments **except the last** must carry a payload length divisible by 8 so the next fragment's offset can be represented accurately.

### 3.3. Hand Calculation Example: 4,000-Byte Payload Over 1,500 MTU

Suppose an IPv4 datagram has a **4,000-byte IP payload**, a **20-byte** IPv4 header, `DF = 0`, and no IP options. The original total IP length is:

```text
Original Total Length = 20 + 4,000 = 4,020 bytes
MTU                   = 1,500 bytes
Max payload/fragment  = floor((1,500 - 20) / 8) * 8
                      = 1,480 bytes
```

We create two fragments carrying 1,480 bytes each and a final fragment carrying the remainder `4,000 - 2 × 1,480 = 1,040` bytes:

| Fragment | IP Payload (bytes) | IP Total Length (bytes) | Fragment Offset (8-byte units) | MF |
|---|---:|---:|---:|---:|
| 1 | 1,480 | 1,500 | 0 | 1 |
| 2 | 1,480 | 1,500 | 185 | 1 |
| 3 | 1,040 | 1,060 | 370 | 0 |

Verify data positions:

```text
Fragment 1: bytes    0..1479   -> offset   0/8 =   0
Fragment 2: bytes 1480..2959   -> offset 1480/8 = 185
Fragment 3: bytes 2960..3999   -> offset 2960/8 = 370
```

All three fragments share the same `Identification` and original datagram identifiers; each carries its own IPv4 header. Total IP bytes transmitted equal `1,500 + 1,500 + 1,060 = 4,060`, an **increase of 40 bytes** over the original 4,020-byte datagram due to two extra 20-byte IPv4 headers. This excludes link-layer framing overhead; lost fragments, retransmissions, or IP options can also change the math.

**General formula** for IPv4 headers without options:

```text
max_non_last_fragment_payload = floor((MTU - IP_header_size) / 8) * 8
fragment_offset              = payload bytes preceding current fragment / 8
fragment_total_length        = IP_header_size + fragment_payload_length
```

If IP options exist, IP header length may exceed 20 bytes and options are copied into fragments per IPv4 rules; use the actual header length in calculations.

### 3.4. Losing One Fragment Affects the Entire Datagram

The destination can reassemble only if all required fragments arrive. If one fragment is lost or times out in the reassembly buffer, the entire original datagram cannot be handed up to TCP/UDP intact. IP itself has no mechanism to request retransmission of individual fragments; with TCP, lost data eventually triggers TCP-layer retransmission, whereas UDP relies on the application if recovery is needed. Fragmentation thus increases packet counts, processing load, and the probability of losing an entire datagram when one fragment drops.

## 4. How Does IPv6 Differ from IPv4?

IPv6 deliberately shifts responsibility for packet sizing onto the **sending source**:

| Aspect | IPv4 | IPv6 |
|---|---|---|
| Intermediate router fragmentation | Possible, if `DF = 0` | **Never** fragments |
| When packet exceeds outgoing MTU | Router may fragment or return ICMP *Fragmentation Needed* | Router drops packet and sends **ICMPv6 Packet Too Big (Type 2)** |
| Fragmentation mechanism | `Identification`, `Flags`, `Fragment Offset` in IPv4 header | Source uses **Fragment extension header** when fragmentation is needed |
| Reassembly | At destination | At destination |
| Minimum IPv6 link MTU | Same IPv6 rule does not apply | IPv6 links must support at least **1,280-byte** IP MTU (lower-layer adaptation may be used) |

If an IPv6 source needs to send data larger than PMTU, it normally shrinks the packets it generates. When IPv6 fragmentation is unavoidable, **only the source** creates fragments using the Fragment extension header; forwarding routers never split packets. The Fragment header adds 8 bytes and holds offset, flag `M` (*More fragments*), and a 32-bit Fragment Identification. In network design, avoid fragmentation in both IPv4 and IPv6 whenever possible.

> **Must remember:** Blocking all ICMPv6 to "increase security" can break IPv6 PMTUD. ICMPv6 Packet Too Big is essential so sources know when to generate smaller packets.

## 5. Path MTU Discovery and PMTU Black Hole Failures

### 5.1. How Does PMTUD Work?

**Path MTU Discovery (PMTUD)** helps a source discover the IP packet size limit across the entire path:

1. The source sends packets sized to its current MTU estimate. In classic IPv4 PMTUD, the source normally sets `DF = 1` so routers do not fragment on its behalf.
2. If a packet is too large for a hop, the router drops it and replies with **ICMPv4 Type 3/Code 4**, or **ICMPv6 Type 2** for IPv6.
3. The source uses that feedback to lower its PMTU estimate and build smaller packets for subsequent sends. Paths can change, so PMTU values must be managed/aged over time.

PMTUD depends on devices receiving the relevant feedback. If a firewall or ACL blocks those necessary messages, the source can keep sending oversized packets without knowing why they are dropped.

### 5.2. PMTU Black Holes and Non-ICMP PMTUD

A **PMTU black hole** occurs when large packets drop at a hop while error notifications fail to reach the source (or the source fails to process them). Typical symptoms:

- Small packets, TCP handshakes, or simple queries succeed, while large data transfers stall or become extremely slow.
- Connections over VPN/tunnel fail while direct connections work.
- Large DNS replies over UDP or UDP/QUIC sessions struggle, depending on how the app handles packet sizes and retransmissions.

**Packetization Layer PMTUD / DPLPMTUD** probes packet sizes and observes delivery success to determine the limit, reducing reliance on ICMP messages. RFC 8899 specifies DPLPMTUD for datagram protocols; implementations must safely bound loss, retries, and probe sizes. Do not assume all OSes and applications support the same mechanism.

### 5.3. VPNs, Tunnels, and Encapsulation Shrink Effective MTU

When carrying IP inside IPsec, WireGuard, GRE, or another overlay, the extra encapsulation adds headers and sometimes authentication/encryption fields. If the outer path has a 1,500-byte PMTU and total additional IP encapsulation overhead in a hypothetical config is 60 bytes, the limit for the **inner IP packet** cannot exceed **1,440 bytes**:

```text
Outer path PMTU                 = 1,500 bytes
Tunnel overhead (hypothetical)  =    60 bytes
Max inner IP packet MTU         = 1,440 bytes
Inner TCP/IPv4 MSS (hypothetical,
  IPv4 20 + TCP 20 headers)     = 1,400 bytes
```

Actual overhead depends on protocol, outer IP version, protection algorithms, NAT traversal, options, and config; never blindly apply "subtract 60 bytes" to every VPN. Tunnel devices or endpoints must coordinate MTU config, PMTUD, and where appropriate MSS clamping. Adjusting MSS alone does not fix UDP or other protocols.

## 6. How Fragmentation Affects Firewalls, NAT, and IDS/IPS

An IPv4 datagram carries its TCP/UDP header at the **start of the IP payload**. When fragmented, only the first fragment holds that header; subsequent fragments usually lack TCP/UDP source ports, destination ports, or TCP flags. This creates challenges for port-filtering or content-inspecting devices if they evaluate each fragment independently.

| Scenario | Impact | Defensive Handling |
|---|---|---|
| Non-initial IP fragment lacks TCP/UDP header | ACLs/stateless firewalls cannot make full port-based decisions from that fragment alone | Use stateful inspection, consistent fragment handling rules, and reassembly/normalization at inspection points |
| Overlapping fragments, abnormal offsets | Different reassemblers may interpret payloads differently; evasion risk | Normalize traffic, drop malformed fragments; IPv6 must drop the entire datagram on overlapping fragments |
| Many tiny fragments or incomplete fragment streams | Consumes memory and reassembly timers, risking resource exhaustion | Bound fragment/buffer counts, timeouts, and rates per device capacity; monitor anomalies |
| NAT or firewall fails to associate fragments | Lost session state or dropped fragments, breaking connections | Verify fragment/connection tracking, bidirectional paths, and device policy |
| IPS sees only part of a datagram | Misses threat signatures or reaches inconsistent verdicts | Reassemble/normalize prior to protocol-level analysis and align policy with destination hosts |

Never block **all** fragmented packets by default. Some legitimate links or applications still need fragmentation; overly broad rules can break connectivity. Distinguish **legitimate fragmentation** from anomalous patterns, enforce sensible resource limits, and assess impact before changing policy. IPv6 implementations compliant with RFC 8200 must discard the entire datagram if overlapping fragments are detected.

From a threat modeling perspective, inspection points include tunnel gateways, NAT appliances, perimeter firewalls, IDS/IPS, load balancers, and target hosts. The same flow may be handled differently at each point; reading logs from only one device is insufficient to pinpoint where packets were dropped.

## 7. Diagnosing MTU and Fragmentation Issues

### 7.1. Hypothesis-Driven Inspection Workflow

1. **Isolate the path:** record source, destination, affected protocol (TCP, UDP, IPv4 or IPv6), involved routers/VPNs/tunnels, and failure timing. Compare direct paths versus VPN paths if available.
2. **Check source MTU:** inspect interface MTU and tunnel interface MTU. Do not assume the source interface value equals the full-path PMTU.
3. **Run controlled size tests:** on traffic you are authorized to test, send small ICMP echo probes and increase sizes gradually, setting DF when testing IPv4. Interpret results knowing firewalls may block or rate-limit ICMP.
4. **Capture on both sides if authorized:** look for MTU-reporting ICMP/ICMPv6 messages, IPv4 `MF/Fragment Offset`, retransmissions, and large packets lost between points.
5. **Audit policies and encapsulation:** verify whether ACLs pass required PMTUD ICMP, measure tunnel overhead, inspect MTU/MSS settings, and verify consistent fragment handling on security devices.
6. **Verify after adjustment:** retest both small connections and large transfers; test both TCP and relevant UDP/QUIC apps rather than relying on a single ping.

### 7.2. Example Commands on Linux and Windows

```bash
# Linux: inspect interface MTU (adjust eth0 for your environment)
ip link show dev eth0

# Linux: probe PMTU along the path if tracepath is installed
tracepath -n 1.1.1.1

# Linux: IPv4 ICMP Echo payload 1472 B + ICMP header 8 B
# + IPv4 header 20 B = 1500 B, requesting Do Not Fragment
ping -4 -M do -s 1472 -c 3 1.1.1.1

# Try 1473 B to see where the limit changes
ping -4 -M do -s 1473 -c 3 1.1.1.1

# Linux: capture IPv4 fragments (MF=1 or non-zero offset)
sudo tcpdump -ni eth0 'ip[6:2] & 0x3fff != 0'

# Linux: ICMPv4 "Fragmentation Needed"
sudo tcpdump -ni eth0 'icmp[0] = 3 and icmp[1] = 4'
```

```powershell
# Windows: -f sets DF for IPv4, -l sets ICMP Echo data size
ping -4 -f -l 1472 1.1.1.1
ping -4 -f -l 1473 1.1.1.1
```

**Test explanation:** payload `1472` in IPv4 ping is **ICMP Echo data**, not full IP payload: `1472 + 8 (ICMP) + 20 (IPv4) = 1500`. If PMTU is 1,492 bytes, the corresponding test size is `1492 - 20 - 8 = 1464` bytes (assuming a 20-byte IPv4 header). Sending may fail immediately on the source host if it exceeds local MTU; lack of remote reply can also stem from ping blocking or rate limiting, so **a timeout alone does not prove an MTU fault**.

In Wireshark, you can filter:

```text
ip.flags.mf == 1 || ip.frag_offset > 0   # IPv4 fragmentation
icmp.type == 3 && icmp.code == 4         # ICMPv4 Fragmentation Needed
icmpv6.type == 2                         # ICMPv6 Packet Too Big
ipv6.fraghdr                             # Has IPv6 Fragment Header
```

On some OSes, **TSO/GSO/GRO/LRO** offloading causes captures directly on the sender/receiver to show packets or segments larger than actual wire sizes. If capture data appears to contradict MTU, compare at an intermediate device or wire tap; adjust offloading settings only under controlled test conditions.

### 7.3. Real-World Troubleshooting Example

**Context:** users access an HTTPS service over VPN. TCP connects and simple pages load, yet downloading large files frequently stalls. Ethernet NICs at both ends report a 1,500 MTU.

**Analysis:** inspection reveals the tunnel adds outer IP encapsulation, lowering inner-flow PMTU below 1,500. Large packets with DF require ICMP *Fragmentation Needed*, but an ACL drops those notifications. The source keeps sending oversized packets, producing PMTU black hole symptoms.

**Root-cause fix:** determine true tunnel overhead, permit required PMTUD notifications under secure policy, set an appropriate tunnel interface MTU, and optionally configure MSS clamping for TCP. Retest large downloads and UDP flows; monitor for abnormal fragments or ICMP Packet Too Big/Fragmentation Needed. Arbitrarily lowering MTU can mask symptoms without fixing the broken ACL rule.

## 8. Common Confusions

| Claim | Accurate Explanation |
|---|---|
| "1,500 Ethernet MTU means TCP sends 1,500 data bytes per segment." | 1,500 includes the IP header; with basic IPv4/TCP headers, MSS is 1,460. |
| "Every router fragments large packets." | IPv4 fragments only when permitted; IPv6 routers never fragment. |
| "Fragment Offset is in bytes." | Offset is encoded in **8-byte units** in IPv4 and the IPv6 Fragment Header. |
| "Always enabling DF makes delivery safer." | DF forces the source to handle PMTU; if ICMP feedback is blocked, traffic still breaks. |
| "Blocking all ICMP has no impact on applications." | ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big are vital for PMTUD. |
| "Adjusting TCP MSS fixes MTU errors for every app." | UDP, QUIC, and other protocols do not use TCP MSS. |
| "One failed ping proves an MTU error." | ICMP may be blocked or rate-limited; combine probing with packet captures. |
| "A host capture showing a 9 KB packet means Ethernet transmitted a 9 KB IP packet." | Offloading can make host captures differ from actual packets on the wire. |

## 9. Application and Self-Check

**Scenario 1:** IPv4 header 20 bytes, IP payload 3,000 bytes, outgoing MTU 1,400 bytes, `DF=0`. How many payload bytes at most can a non-final fragment carry? Answer: `floor((1400 - 20) / 8) × 8 = 1376` bytes. The first two fragments carry 1,376 bytes each, and the last carries 248 bytes; offsets are 0, 172, and 344 (in 8-byte units), and `MF` flags are 1, 1, 0.

**Scenario 2:** an IPv6 router receives a 1,500-byte packet, yet the outgoing link MTU is only 1,280 bytes. The router will not split the packet into fragments; it drops the packet and sends ICMPv6 Packet Too Big to the source so the source reduces packet size.

**Scenario 3:** a firewall reads the TCP port from the first IPv4 fragment but cannot read the port on the second fragment. This behavior matches fragmentation structure: the TCP header sits at the start of the original datagram. Inspection systems must correlate/reassemble fragments per policy rather than evaluating each fragment as an independent connection.

**Operational takeaway:** prefer sizing packets to fit PMTU and handling ICMP/ICMPv6 per standards; account for VPN/tunnel overhead; when investigating faults, always examine packet size, path, and how security appliances process fragments. Fragmentation is an IP compatibility mechanism, yet proper packet sizing keeps paths stable, improves visibility, and reduces reassembly load.

### Standard References

- [RFC 791 — Internet Protocol (IPv4)](https://www.rfc-editor.org/rfc/rfc791): IPv4 fragmentation fields and rules.
- [RFC 1191 — Path MTU Discovery](https://www.rfc-editor.org/rfc/rfc1191): classic PMTUD for IPv4.
- [RFC 8200 — Internet Protocol, Version 6 (IPv6) Specification](https://www.rfc-editor.org/rfc/rfc8200): Fragment Header and IPv6 packet size handling.
- [RFC 8201 — Path MTU Discovery for IP version 6](https://www.rfc-editor.org/rfc/rfc8201): PMTUD for IPv6.
- [RFC 8899 — Datagram Packetization Layer Path MTU Discovery](https://www.rfc-editor.org/rfc/rfc8899): DPLPMTUD technique for datagram protocols.
