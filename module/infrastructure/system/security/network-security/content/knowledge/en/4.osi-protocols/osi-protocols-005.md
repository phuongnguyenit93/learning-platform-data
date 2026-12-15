# Ethernet Frame: Structure, Transmission, and Security at the Data Link Layer

## 1. What Is an Ethernet Frame?

An **Ethernet frame** is the unit of data exchanged over an Ethernet link at **Layer 2 – Data Link** of the OSI model. A frame carries a destination MAC address, a source MAC address, identification of the encapsulated payload, the data field, and an error-detection code. Ethernet switches rely on Layer 2 fields—especially destination MAC and VLAN—to decide how to forward frames.

In the **SECURITY_NETWORK_SECURITY** course, understanding frame structure is foundational for traffic analysis, VLAN segmentation, switch configuration, detecting MAC/ARP spoofing, port access control, and recognizing the protection boundaries of mechanisms like FCS, 802.1X, and MACsec. Ethernet does not inherently authenticate sender identity or encrypt payload contents.

Placement in the OSI model:

| Layer | Examples | Role When Sending an IPv4 Packet |
| --- | --- | --- |
| Layers 7–5: Application, Presentation, Session | HTTP, TLS, DNS | Generates and processes application data |
| Layer 4: Transport | TCP, UDP | Encapsulates data into connections or datagrams |
| Layer 3: Network | IPv4, IPv6 | Routes packets based on IP addresses |
| **Layer 2: Data Link** | **Ethernet II, IEEE 802.3, 802.1Q** | Wraps IP packets into frames, forwards by MAC and VLAN |
| Layer 1: Physical | Copper, fiber, electrical/optical signals | Represents and transmits bits |

**Scope distinction:** An IP packet can traverse multiple routers, but an Ethernet frame only has meaning on its local Layer 2 link/segment. When a router forwards a packet onto a new Ethernet hop, it builds a new frame with MAC addresses appropriate for that hop; source/destination IP addresses generally remain unchanged in normal routing (excluding translations such as NAT).

## 2. Ethernet II Layout on the Wire

This is the common frame format when carrying IPv4, IPv6, or ARP:

~~~text
On the wire:
  Preamble 7B | SFD 1B | Dst MAC 6B | Src MAC 6B
               | EtherType 2B | Data + Padding 46–1500B | FCS 4B | IFG
                \___________ Ethernet MAC frame ___________/

With one 802.1Q tag:
  Dst MAC 6B | Src MAC 6B | TPID 2B | TCI 2B
               | EtherType 2B | Data + Padding | FCS 4B
                              \__ VLAN tag 4B __/
~~~

In the diagram, **B** stands for byte (octet). Preamble and Start Frame Delimiter (SFD) are transmitted ahead of the frame; **Interframe Gap (IFG)** is an idle transmission interval equal to 12 bytes at line rate. They are **not counted** in the 64–1518 byte Ethernet MAC frame length.

| Field | Size | Function and Meaning |
| --- | ---: | --- |
| Preamble | 7 bytes | Synchronization pattern so the receiver locks onto the signal, commonly shown as seven 0x55 bytes |
| SFD | 1 byte | Marks the start of the frame, commonly 0xD5 |
| Destination MAC | 6 bytes | Receiving MAC address; can be unicast, multicast, or broadcast |
| Source MAC | 6 bytes | MAC address of the transmitting interface on the link |
| EtherType/Length | 2 bytes | Identifies upper-layer protocol in Ethernet II or data length in IEEE 802.3 |
| Payload and Padding | Variable | Encapsulated data; padding bytes may be added to meet minimum frame size |
| FCS | 4 bytes | CRC-32 value to detect accidental bit errors during transmission |
| IFG | 96 bit-times | Spacing between frames, not a frame field |

### 2.1. MAC Addresses and Frame Types

Standard Ethernet MAC addresses are **48 bits**, written as six byte pairs, such as **02:11:22:33:44:55**.

- **Unicast:** Sent to a single MAC address, such as 00:11:22:33:44:55. The switch looks up the egress port using its MAC table and VLAN.
- **Broadcast:** Destination MAC **ff:ff:ff:ff:ff:ff**. Forwarded to eligible ports in the same broadcast domain/VLAN, excluding the ingress port and subject to switch policies.
- **Multicast:** Destination MAC identifies a group of devices, e.g., **01:00:5e:xx:xx:xx** commonly used for IPv4 multicast and **33:33:xx:xx:xx:xx** for IPv6; distribution may depend on IGMP/MLD snooping or control-address handling rules.

The least significant bit of the first byte in a MAC indicates an **individual (0)** or **group (1)** address; a valid source MAC in a normal Ethernet frame must be an individual address. The next bit distinguishes **universally administered (0)** from **locally administered (1)** addresses. Source MACs can be altered in software; therefore, a MAC address is **not** proof of identity.

### 2.2. EtherType vs. Length

The two bytes following the source MAC are interpreted by frame format:

| Two-Byte Field Value | Interpretation |
| --- | --- |
| **0–1500** (0x0000–0x05DC) | IEEE 802.3 **Length** field; trailing bytes typically carry **LLC** (IEEE 802.2), optionally with SNAP |
| **1501–1535** (0x05DD–0x05FF) | Value range not used to distinguish Length/EtherType in standard Ethernet |
| **1536 and above** (0x0600+) | Ethernet II **EtherType** field, identifying the encapsulated protocol |

Common EtherType values:

| EtherType | Protocol / Meaning |
| --- | --- |
| 0x0800 | IPv4 |
| 0x0806 | ARP |
| 0x86DD | IPv6 |
| 0x8100 | IEEE 802.1Q C-tag VLAN tag; the actual EtherType follows the tag |
| 0x88A8 | IEEE 802.1ad S-tag VLAN tag, commonly used in QinQ |
| 0x888E | EAPOL, used in IEEE 802.1X access control |
| 0x88CC | LLDP, Layer 2 neighbor discovery |

When this field represents **Length**, the receiver must parse the following LLC/SNAP bytes; **do not** treat them as the start of an IPv4 header just because bytes look similar. In Ethernet II, EtherType lets the device hand the payload directly to the matching protocol handler.

### 2.3. Minimum Size, Maximum Size, and MTU

For standard **untagged** Ethernet:

- Minimum frame: **64 bytes** = 6 (Dst MAC) + 6 (Src MAC) + 2 (EtherType/Length) + **46** (payload and padding) + 4 (FCS).
- Maximum frame: **1518 bytes** = 6 + 6 + 2 + **1500** + 4.
- **Standard Ethernet MTU is 1500 bytes**, meaning the maximum upper-layer packet carried in the payload field, **excluding** the Ethernet header, FCS, preamble, and IFG.

With **one IEEE 802.1Q VLAN tag** (4 bytes), a frame can reach **1522 bytes** while still carrying a 1500-byte payload. The minimum MAC frame length remains **64 bytes**; payload/padding can shrink to 42 bytes because the four-byte VLAN tag counts toward total frame length. Devices that do not support tagged frame sizing may classify them as oversized frames.

An Ethernet II frame carrying a 28-byte ARP payload needs **18 bytes of padding** to reach at least 46 bytes in the data field. These padding bytes are not ARP data and are not read by applications as ARP content. **Jumbo frames** are device/network extensions without one universal size; consistent support is generally required across connected endpoints.

**Note when reading Wireshark/tcpdump:** Many NICs do not pass FCS up to the OS. A captured packet may read 60 bytes when the frame on the wire was 64 bytes, or omit VLAN tags due to NIC VLAN offloading. Do not conclude a frame is malformed solely because those two parts are absent in a capture.

## 3. Where Does the 802.1Q VLAN Tag Sit?

When a frame carries a VLAN tag, the switch inserts **4 bytes between Source MAC and the original EtherType/Length**:

~~~text
Untagged:
  [Dst MAC 6] [Src MAC 6] [EtherType 2] [Payload] [FCS 4]

802.1Q tagged:
  [Dst MAC 6] [Src MAC 6] [TPID 2 = 0x8100] [TCI 2]
  [EtherType 2] [Payload] [FCS 4]
~~~

TCI (Tag Control Information) is 16 bits:

| Component | Bits | Meaning |
| --- | ---: | --- |
| PCP | 3 | Priority Code Point, for QoS priority classification (0–7) |
| DEI | 1 | Drop Eligible Indicator, signals eligibility to drop during congestion |
| VID | 12 | VLAN ID; normally usable VLANs range from **1–4094** |

VID **0** indicates a priority-tagged frame without specifying a VLAN, and **4095** is reserved. On trunks, frames can carry one or multiple tags under **QinQ**; S-tags typically use TPID **0x88A8**. Tag count changes header size and parsing, so you cannot assume the IP EtherType always sits at bytes 12–13 in every frame.

Example **header** of an Ethernet II frame tagged with VLAN 100:

~~~text
00 11 22 33 44 55  02 aa bb cc dd ee  81 00  00 64  08 00
|--- Dst MAC ---|  |--- Src MAC ---|  TPID    TCI   EtherType
                                              VLAN 100   IPv4
~~~

TCI = **0x0064** means PCP=0, DEI=0, and VID=100. This hex line is only an **18-byte illustrative header**, not a complete frame ready for wire transmission.

**Access ports** typically send/receive untagged frames with end hosts and assign them to the configured VLAN. **Trunk ports** typically carry multiple VLANs using tags for separation, and may have an untagged native VLAN depending on configuration. Exact rules must be checked per device and config; do not assume every frame on a trunk is tagged.

## 4. Byte-by-Byte Analysis of an ARP Frame

Suppose Host A has MAC **02:11:22:33:44:55** and IP **192.0.2.10/24**, and wants the MAC of **192.0.2.1** on the same LAN. It broadcasts an ARP Request in an Ethernet II frame.

~~~text
Ethernet II header (14 bytes):
  ff ff ff ff ff ff                  Destination MAC: broadcast
  02 11 22 33 44 55                  Source MAC: Host A
  08 06                              EtherType: ARP

ARP Request payload (28 bytes):
  00 01                              Hardware type: Ethernet (1)
  08 00                              Protocol type: IPv4 (0x0800)
  06                                 Hardware address length: 6
  04                                 Protocol address length: 4
  00 01                              Operation: request (1)
  02 11 22 33 44 55                  Sender hardware address
  c0 00 02 0a                        Sender IP: 192.0.2.10
  00 00 00 00 00 00                  Target hardware address: unknown
  c0 00 02 01                        Target IP: 192.0.2.1

Padding (18 bytes):                  Added to reach 46-byte minimum payload
FCS (4 bytes):                       CRC-32 of the transmitted frame
~~~

Math check: **14 + 28 + 18 + 4 = 64 bytes**. The 7-byte Preamble, 1-byte SFD, and IFG are excluded from this sum. The real FCS value depends on the exact transmitted bytes including padding, so the example does not fabricate a fixed CRC.

The host holding IP **192.0.2.1** can respond with a **unicast** ARP Reply to Host A's MAC. Once Host A knows the next-hop MAC, it encapsulates the IP packet into an Ethernet frame addressed to that MAC.

**Crossing a router:** If A wants to reach **198.51.100.20** on another network, **Destination IP remains 198.51.100.20**, while **Destination MAC in the initial frame is the default gateway's MAC**, not the MAC of 198.51.100.20. The router strips the incoming Layer 2 header and constructs a new frame for the outgoing hop.

## 5. How Does a Switch Process Frames?

A switch learns MAC addresses **per VLAN** and uses a forwarding database (FDB) to deliver frames to appropriate ports:

1. **Receive and validate:** The port receives the frame, determines the VLAN from tags/ingress config, applies policies, and checks Layer 2 validity.
2. **Learn source MAC:** The switch updates **(VLAN, source MAC) → ingress port** if permitted by policy.
3. **Look up destination MAC:** If the unicast MAC is known and the target port is eligible, the switch forwards the frame to that port.
4. **Flood when necessary:** Broadcasts or unknown unicasts are generally replicated to eligible ports in the **same VLAN**, excluding the ingress port; multicast may be handled selectively via IGMP/MLD snooping and control-address rules.
5. **Transmit frame:** The switch applies egress tag/untag rules and recalculates FCS if the frame was modified. Routers or Layer 3 devices crossing network boundaries re-encapsulate MAC addresses for the next hop.

For example, Host A in VLAN 100 sends an ARP broadcast. The switch does not automatically forward that frame into VLAN 200 without higher-layer routing/policies. **VLANs separate broadcast domains**, though secure isolation also depends on trunks, inter-VLAN routing configs, ACLs, and access policies.

**Why are Layer 2 loops dangerous?** Ethernet frames have no TTL field like IP. A switching loop can endlessly replicate broadcasts, cause constant MAC table churn, and trigger a broadcast storm. Spanning tree protocols like RSTP/MSTP alongside proper topology design, BPDU Guard, and storm control mitigate this risk.

## 6. FCS Detects Errors; It Does Not Authenticate Devices

**Frame Check Sequence (FCS)** is a 4-byte CRC-32 used to detect most accidental transmission errors. The receiver computes and verifies the CRC; corrupted frames are usually dropped in hardware and never appear in normal captures. CRC has no secret key: an attacker altering a frame can simply compute a valid new FCS.

Distinguishing mechanisms:

| Mechanism | Scope | What Not to Infer |
| --- | --- | --- |
| Ethernet FCS/CRC-32 | Detects bit errors across a frame on one link | Does not prevent eavesdropping, intentional tampering, or MAC spoofing |
| IPv4 header checksum | Checks IPv4 header (IPv6 omits this field) | Does not authenticate sender or protect application payload |
| TCP/UDP checksum | Detects errors in transport header/data per protocol rules | Provides no cryptographic authentication |
| 802.1X/EAPOL | Controls port-based network access authentication | 802.1X itself does not mean every frame is encrypted |
| MACsec (IEEE 802.1AE) | Protects link integrity, source authenticity, and optionally encrypts frames on configured links | Does not inherently provide end-to-end protection across routers/paths |
| TLS/IPsec | Protects communication at their respective layers | Does not replace secure configuration of switches, VLANs, and access ports |

## 7. Frame-Related Attacks and Defenses

| Risk | How It Happens on Ethernet/LAN | Practical Controls |
| --- | --- | --- |
| **MAC spoofing** | Device sends frames with a forged source MAC to bypass MAC-based rules | 802.1X/NAC, device authentication, port security as a supplement; logging and MAC change auditing |
| **MAC table flooding** | Flood of forged source MACs fills the FDB, potentially increasing unknown-unicast flooding | Port security, per-port MAC limits, FDB monitoring, anomaly alerting |
| **ARP spoofing/poisoning** | Forged ARP payloads inside Ethernet frames corrupt IP–MAC mappings | DHCP Snooping paired with Dynamic ARP Inspection (DAI), segmentation, upper-layer encryption |
| **VLAN hopping/misconfiguration** | Unintended trunk negotiation, native VLAN mismatch, or double-tagging exploited under specific conditions | Explicit access/trunk config, disable unnecessary trunk negotiation, restrict allowed VLANs, manage native VLANs |
| **Broadcast storm/loop** | Broadcasts or unknown unicasts loop and amplify within an L2 domain | RSTP/MSTP, BPDU Guard on edge ports, storm control, bandwidth monitoring |
| **Link eavesdropping/tampering** | Frames intercepted or altered on an unprotected segment | MACsec where supported, 802.1X access control, TLS/IPsec for sensitive data |

Operational notes:

- **Port security** limits learned MAC counts on a port, but cannot prove legitimate ownership of a MAC address; never treat it as equivalent to cryptographic authentication.
- **DAI** needs a trusted IP–MAC binding source (typically DHCP Snooping; static-IP hosts need static entries). Do not enable it blindly without matching your IP allocation scheme.
- **ARP** belongs to IPv4 LANs; for IPv6, address **NDP**, Router Advertisements, and matching controls like RA Guard instead of copying ARP patterns.
- **VLANs** limit frame broadcast scope, but do not encrypt traffic. Two VLANs can still communicate across a router/firewall if policy permits.
- Reserved control MAC addresses may receive special switch handling; do not assume every multicast is flooded like broadcast.

## 8. Hands-on Ethernet Frame Observation

### 8.1. Reading Frames in Wireshark

On a host or lab authorized for traffic capture:

1. Capture on the active network interface and generate traffic by accessing a service or pinging the gateway.
2. Select an ARP or IPv4 packet, expand **Ethernet II**, and examine **Destination**, **Source**, and **Type**.
3. If a VLAN tag is visible, expand **802.1Q Virtual LAN** to check **Priority**, **DEI**, and **ID**.
4. Compare the Length column with frame contents, remembering NIC FCS/VLAN stripping.

Useful display filters:

~~~text
eth.type == 0x0806                   # ARP
eth.type == 0x0800                   # IPv4 (including after VLAN tags if dissector supports it)
eth.dst == ff:ff:ff:ff:ff:ff         # Ethernet broadcast
vlan.id == 100                      # Frames showing VLAN 100
eapol                               # IEEE 802.1X/EAPOL exchanges
~~~

Observation tip: Wireshark often decodes upper layers from the frame. Ethernet Type specifies the protocol immediately following the Ethernet header (or tag), whereas identifying HTTP/TLS/TCP requires parsing inner headers.

### 8.2. Observing with tcpdump on Linux

~~~bash
# Replace eth0 with your lab machine's actual interface.
sudo tcpdump -i eth0 -e -n -vv 'arp or ip or ip6'

# Show VLAN-tagged frames when driver/NIC preserves tags in capture.
sudo tcpdump -i eth0 -e -n -vv 'vlan'

# Check NIC VLAN offload settings (read-only configuration check).
ethtool -k eth0
~~~

Depending on privileges, hardware, drivers, and capture point, you may **not see** frames from other hosts on a switch, or FCS/tags may differ from the wire. Properly configure SPAN/mirror ports or network TAPs if the lab requires observing non-local traffic.

### 8.3. Parsing Ethernet/VLAN Headers with Python

The snippet below only **parses existing header bytes**; it does not transmit frames, verify CRC/FCS, or assume FCS is present in the capture:

~~~python
def parse_ethernet_header(data: bytes) -> dict:
    if len(data) < 14:
        raise ValueError("Ethernet header requires at least 14 bytes")

    mac = lambda part: ":".join(f"{b:02x}" for b in part)
    dest, src = mac(data[:6]), mac(data[6:12])
    value = int.from_bytes(data[12:14], "big")
    offset, vlans = 14, []

    while value in (0x8100, 0x88A8):
        if len(data) < offset + 4:
            raise ValueError("Truncated VLAN tag")
        tci = int.from_bytes(data[offset:offset + 2], "big")
        vlans.append({
            "pcp": (tci >> 13) & 0x7,
            "dei": (tci >> 12) & 0x1,
            "vid": tci & 0x0FFF,
        })
        value = int.from_bytes(data[offset + 2:offset + 4], "big")
        offset += 4

    kind = ("802.3 length" if value <= 1500 else
            "EtherType" if value >= 1536 else "reserved")
    return {
        "destination": dest,
        "source": src,
        "vlans": vlans,
        "field_kind": kind,
        "field_value": f"0x{value:04x}",
        "payload_offset": offset,
    }


# This is an illustrative 18-byte header, not a complete frame.
header = bytes.fromhex(
    "00 11 22 33 44 55 02 aa bb cc dd ee 81 00 00 64 08 00"
)
print(parse_ethernet_header(header))
~~~

Expected findings: Destination MAC **00:11:22:33:44:55**, Source MAC **02:aa:bb:cc:dd:ee**, VLAN **100**, next protocol **0x0800 (IPv4)**, upper-layer data starting at **offset 18**. Without a VLAN tag, the offset is normally **14**.

## 9. Analysis and Diagnostic Scenarios

**Scenario A – Same-VLAN ping fails.** First verify both hosts have matching subnets/IPs, proper access VLAN, and up ports. Check whether ARP Requests go out, ARP Replies return, source/destination MACs, and the switch MAC table. If ARP Requests go out without a Reply, causes may include a powered-off target, VLAN/trunk mismatch, ACLs, or ARP issues; the Ethernet header alone is insufficient to conclude.

**Scenario B – Inter-VLAN ping fails.** Frames bound for a different network must have the **gateway's MAC as Destination MAC** on the first hop. Check default gateway, ARP for the gateway, inter-VLAN routing interfaces, and ACLs/firewalls. Do not look for the remote server's MAC in frames on the initial LAN segment.

**Scenario C – Switch reports repeated MAC flapping.** A MAC alternating between two ports can indicate a loop, misconfigured redundant link, roaming device, or MAC spoofing. Correlate (VLAN, MAC, port), STP state, topology, and change timestamps before concluding an attack.

**Scenario D – Capture misses VLAN tags or FCS.** Check capture placement, access/trunk mode, NIC VLAN offloading, and FCS stripping. Missing tags/FCS in a pcap does not prove the sender omitted them on the wire.

## 10. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Every Ethernet frame is 1518 bytes long." | 1518 bytes is the **typical maximum for an untagged frame**; minimum is 64 bytes with many sizes in between. |
| "MTU 1500 is the size of the whole frame." | MTU 1500 typically limits the **upper-layer payload**; adding Ethernet header and FCS makes it larger. |
| "A valid FCS means the content is trustworthy." | FCS only detects transmission errors; it neither verifies identity nor stops intentional modification. |
| "IPv4's EtherType is always at offset 12." | True only for **untagged** Ethernet II; VLAN tags shift the offset. |
| "Switches always send every frame to exactly one port." | Broadcasts, unknown unicasts, and some multicasts can be flooded across the VLAN. |
| "Sending to an off-subnet IP requires knowing the remote server's MAC." | On the first Ethernet hop, the host sends to the **next-hop/default gateway's MAC**. |
| "VLANs alone stop eavesdropping." | VLANs isolate L2 domains; security also requires access control, switch hardening, and appropriate encryption. |

## 11. Self-Check

1. **Why does a 28-byte ARP Request require padding?** Because untagged Ethernet II payloads must be at least 46 bytes; a 28-byte ARP message needs 18 bytes of padding.
2. **What payload does an Ethernet II frame with EtherType 0x86DD carry?** IPv6.
3. **Which VLAN does an 802.1Q-tagged frame with TCI = 0x0064 belong to?** VLAN 100, with PCP=0 and DEI=0.
4. **Why can a 60-byte captured packet still represent a valid Ethernet frame?** The NIC may strip the 4-byte FCS before handing the frame to the capture tool.
5. **Does FCS prevent an attacker from spoofing a source MAC?** No; an attacker can craft a new frame with a spoofed source MAC and a valid CRC.
6. **If the destination IP is on another network, whose MAC appears as Destination MAC in the first frame?** The next-hop's MAC (typically the default gateway) on the current Ethernet segment.

When troubleshooting incidents or auditing network security, read frames in order: **Destination/Source MAC → VLAN tag (if present) → EtherType or Length → payload → FCS if provided**, while verifying the **port, VLAN, capture point, and network hop** under observation. Those details determine where a frame goes and which security controls actually apply.
