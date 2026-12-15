# Physical and Data Link Layers in the OSI Model

In the OSI model, the **Physical Layer (Layer 1)** carries signals across the transmission medium, while the **Data Link Layer (Layer 2)** organizes bits into frames and exchanges data between devices on the same link or local network segment. These two layers form the foundation for IP, TCP/UDP, and applications to operate. From a network security perspective, this is also where risks arise such as unauthorized device connection, wiretapping, MAC address spoofing, ARP manipulation, VLAN boundary bypass due to misconfiguration, and network disruption via switching loops.

This lesson belongs to the **OSI and Protocols** chapter of the **SECURITY_NETWORK_SECURITY** course, connecting L1/L2 principles to network segmentation, access control, traffic observation, threat modeling, and building secure network infrastructure.

## 1. Position and Responsibilities of the Two Layers

Imagine Host A sending a message to Host B through an Ethernet switch:

~~~text
Host A                        Switch                           Host B
Application                                                    Application
TCP/UDP                                                        TCP/UDP
IP                                                             IP
L2: framing ---[frame]-----> L2: read MAC --[frame]---------> L2: receive frame
L1: transmit signal =======> L1: receive/transmit signal ===> L1: decode signal
        copper cable / fiber optic / radio waves on each link
~~~

On each link, hardware converts **bits into signals** and recovers bits at the receiving end. The data link part determines **where a frame starts and ends**, which device on the local network should receive the frame, and whether data was corrupted during transmission.

| Criterion | Layer 1 — Physical | Layer 2 — Data Link |
|---|---|---|
| Unit of processing | Bits, electrical/optical/radio signals | Frame |
| Core question | How are bits transmitted? | Which port/device on the link should receive the frame? |
| Functions | Transmission medium, signal encoding, link speed, bit synchronization, connectors | Framing, MAC addressing, medium access, error detection, switching |
| Typical devices | Cables, transceivers, repeaters, hubs; PHY part of NIC | Switches/bridges, Wi-Fi access points; MAC part of NIC |
| Failure indicators | Link down, attenuation, high signal error rate, speed/duplex mismatch | Wrong VLAN, MAC not learned, loop, dropped frames, invalid ARP |
| Defense examples | Locked network cabinets, physical port control, cable/fiber protection, EMI shielding | 802.1X, port security, VLAN/ACL, DHCP snooping, Dynamic ARP Inspection, MACsec |

**Important boundary:** an L2 switch primarily forwards frames within the same L2 domain; a router or L3 switch forwards **IP packets** between IP networks. A single device may operate across multiple layers simultaneously; a device's name does not strictly dictate the function of every port.

## 2. Physical Layer

### 2.1. From Bits to Signals

A binary sequence like **10110010** does not travel across cable or air by itself. The PHY (physical-layer transceiver) of a network interface encodes or modulates data into variations of voltage, light, or radio waves. The receiver processes the signal, recovers the bit clock, and reconstructs the bit stream. Actual transmission may use multiple wire pairs, multiple optical lanes, multiple carriers, and complex signal processing techniques; one should not equate "1 bit = 1 electrical pulse."

Key factors:

- **Transmission medium:** twisted-pair copper cable, optical fiber, wireless radio space.
- **Bandwidth and link rate:** the nominal speed of the link, such as 1 Gb/s or 10 Gb/s, which differs from application throughput due to overhead, errors, and resource contention.
- **Attenuation and noise:** distance, poor connectors, bent optical fiber, electromagnetic interference (EMI), or radio interference can degrade signal quality.
- **Synchronization and link mode:** both ends must support compatible modes; some copper Ethernet links use auto-negotiation to exchange speed/duplex capabilities.
- **Bit Error Rate (BER):** indicates the bit corruption rate; increased BER can cause frames to be dropped at Layer 2.

### 2.2. Common Transmission Media

| Medium | Characteristics | Operational/Security Considerations |
|---|---|---|
| Twisted-pair copper Ethernet | Common in LANs; 8P8C connector often called RJ45; twisted pairs reduce interference | Damaged cable, miswiring, interference, jacks in public areas, risk of unauthorized device plug-in |
| Multimode fiber | Suitable for short/medium links inside buildings or data centers; distance depends on speed/optical standard | Connector dust, optical loss, selecting the proper module/SFP and fiber type |
| Single-mode fiber | Supports longer distances with appropriate optical transceivers | Controlling fiber routing, measuring optical power, protecting splice/patch points |
| Wi-Fi radio | Devices share the radio spectrum; affected by distance, obstacles, noise, and channels | Coverage extending beyond physical premises, eavesdropping outside the building, jamming/interference, rogue APs |

**Standard distance examples:** 1000BASE-T typically runs up to 100 m over compliant copper cabling; 10GBASE-T can reach 100 m over properly installed Cat 6A. These values depend on the PHY standard and the quality of the entire cabling channel, and do not apply mechanically to all speeds or cable types.

**PoE (Power over Ethernet)** can deliver electrical power alongside network data over the same cable under relevant IEEE 802.3 standards. PoE powers cameras, IP phones, and APs; design requires checking power sourcing capability, total switch power budget, cable bundle temperature, and electrical safety. Having PoE power **does not mean** the data link is working properly.

### 2.3. Speed, Duplex, and Link Errors

- **Half-duplex:** only one side transmits at a time on a shared medium; historical hub-based Ethernet used CSMA/CD and collisions.
- **Full-duplex:** both sides can transmit and receive simultaneously on a point-to-point link; modern Ethernet switches mostly use this mode and do not operate with CSMA/CD collisions.
- **Auto-negotiation:** when both ends support it, configure compatible settings to avoid duplex or speed mismatches. Arbitrarily disabling auto-negotiation can cause hard-to-diagnose errors.
- **Counters:** CRC/FCS errors, symbol errors, link flaps, and drops indicate abnormal signals or links; inspect both ends of a link, not just a single metric.

The Physical Layer does not understand users or IP addresses. Therefore, securing network closets, patch panels, cable runs, equipment rooms, and unused jacks is part of network security, even though it does not appear in firewall configurations.

## 3. Data Link Layer

### 3.1. Framing, Addressing, and Error Detection

Layer 2 receives data from the Network Layer (e.g., an IPv4/IPv6 packet) and adds control information to build a **frame**. In Ethernet networks, each frame typically carries:

- **Destination and Source MAC addresses:** link-layer addresses of interfaces on a network segment; typically 48 bits long. A MAC address can be vendor-assigned, randomized by the OS, or spoofed; **it is not reliable proof of identity**.
- **EtherType:** indicates the encapsulated protocol, such as 0x0800 for IPv4, 0x86DD for IPv6, and 0x0806 for ARP in Ethernet II.
- **Payload:** upper-layer data, plus padding if needed to reach the minimum frame size.
- **Frame Check Sequence (FCS):** typically uses CRC-32 to **detect** transmission errors. CRC does not encrypt, authenticate the source, or prevent intentional modification.

Diagram of a basic Ethernet II frame (numbers in parentheses are lengths in bytes):

~~~text
On the wire:
[Preamble (7)][SFD (1)] [Dst MAC (6)][Src MAC (6)][EtherType (2)]
                              [Payload / padding (46..1500)][FCS (4)]
                         <---------- Ethernet frame ---------->
~~~

- **Preamble/SFD** assist synchronization and mark the start of a frame; they are not counted in the commonly quoted Ethernet frame length.
- An untagged Ethernet II frame is normally **64–1518 bytes** (measured from Destination MAC to FCS), with a maximum Ethernet payload of 1500 bytes under the common MTU. Frames below the minimum size require padding; protocols and links supporting jumbo frames have separate limits.
- A **4-byte IEEE 802.1Q tag** is inserted between the Source MAC and the Type/Length field, increasing the typical maximum frame size from 1518 to **1522 bytes**. Devices may omit FCS/tags in packet captures due to NIC behavior or offloading.
- In **IEEE 802.3 with a Length/LLC field**, the meaning of the 2-byte field and protocol identification differ from Ethernet II using EtherType; one should not treat every 802.3 frame as having the exact same format.

**Frame reading example:** if Wireshark shows Destination MAC = aa:bb:cc:dd:ee:ff, Source MAC = 02:11:22:33:44:55, and Type = 0x0800, then the Ethernet frame is carrying an IPv4 packet to the destination MAC shown above. From this frame alone, one cannot conclude which user sent it, what IP path it will take, or whether the content is encrypted.

### 3.2. Switch MAC Learning and Frame Forwarding

An Ethernet switch builds a **MAC address table / forwarding database (FDB)** per VLAN and port. A simplified process:

1. A frame arrives on port 1 with source MAC A in VLAN 10; the switch learns **(VLAN 10, MAC A) → port 1**.
2. If destination MAC B is already in VLAN 10's table, the switch forwards the frame to the corresponding port (unless the destination is on the ingress port itself or blocked by another control rule).
3. If the destination MAC's location is unknown, the switch can **flood unknown unicast** to appropriate ports in VLAN 10, excluding the ingress port.
4. Broadcast (e.g., ff:ff:ff:ff:ff:ff) is typically forwarded to ports in the same VLAN; multicast has specific handling and can be constrained with IGMP/MLD snooping if configured.
5. MAC table entries age out; when a MAC moves ports or entries expire, the switch re-learns them.

~~~text
                 VLAN 10
Laptop A ---p1---+
                 |    L2 Switch ----p2---- Laptop B
Printer  ---p3---+             |
                               +--p4---- Device C (VLAN 20)

Broadcast frame from A: reaches ports in VLAN 10, does not automatically enter VLAN 20.
To communicate VLAN 10 <-> VLAN 20: L3 routing and an allow policy are required.
~~~

An L2 switch generally separates **collision domains** per full-duplex Ethernet port, while **broadcast domains** are bounded by VLANs. When redundant L2 paths exist, loops can cause broadcasts to multiply continuously. STP/RSTP prevents loops by selecting active forwarding paths and blocking redundant links.

### 3.3. MAC Is Not IP

MAC addresses forward frames within L2 scope; IP addresses route packets across L3 networks. In IPv4, **ARP** resolves the MAC corresponding to an IPv4 address on the local network: a host broadcasts an ARP request, the matching target replies, and the result is stored in the ARP/neighbor cache.

**ARP is not an authenticated mechanism.** An attacker in the same L2 domain can send forged ARP messages to deceive workstations or the gateway. In IPv6, neighbor discovery uses **Neighbor Discovery (ND)** based on ICMPv6; its mechanisms and controls differ from ARP, though both affect link-layer address resolution.

Note: ARP is often discussed at the L2/L3 boundary because it maps IPv4 ↔ MAC and is encapsulated directly in an Ethernet frame. Do not oversimplify by calling ARP an IP routing protocol or claiming ARP handles IPv6 addresses.

### 3.4. Ethernet and Wi-Fi: Similar Goal, Different Frames

IEEE 802.3 Ethernet and IEEE 802.11 Wi-Fi both provide link-layer data transport, but medium access and frame formats differ:

| Property | Switched Ethernet | Wi-Fi |
|---|---|---|
| Medium | Typically point-to-point wired links, full-duplex | Shared radio spectrum, affected by contention and interference |
| Channel access | Full-duplex switched Ethernet does not need CSMA/CD | CSMA/CA family and transmission coordination per 802.11 |
| Data frames | Src/Dst MAC, EtherType or Length/LLC, FCS | Control/address fields depend on frame type and direction; includes management and control frames |
| Link security | 802.1X, MACsec where supported by devices/environment | WPA2/WPA3, 802.1X/EAP in Enterprise mode, Protected Management Frames (PMF) per capability/policy |

An access point can bridge traffic between Wi-Fi and Ethernet. Because frame structures differ, do not assume an 802.11 capture has the exact same field offsets and number of MAC addresses as Ethernet.

## 4. Key L2 Protocols and Mechanisms

| Standard/Protocol | Role | Security Significance |
|---|---|---|
| IEEE 802.3 / Ethernet | Wired LAN transmission and framing | Requires physical port protection, segmentation, and error monitoring |
| IEEE 802.11 / Wi-Fi | Wireless LAN connectivity | Proper WPA2/WPA3 configuration, AP management, management frame protection |
| IEEE 802.1Q / VLAN | Tags VLAN traffic on trunk links; splits broadcast domains | Restrict allowed VLANs on trunks, manage native VLAN, control inter-VLAN routing |
| STP/RSTP (IEEE 802.1D/802.1Q family) | Maintains loop-free L2 topology | BPDU Guard/Root Guard on appropriate port roles, monitor topology changes |
| IEEE 802.1X / EAPOL | Port-based network access control, carries EAP messages | Authenticates devices/users before granting network access; depends on AAA deployment |
| IEEE 802.1AE / MACsec | Encryption and integrity protection on supported Ethernet links | Prevents eavesdropping/frame tampering on protected links; does not replace end-to-end protection |
| IEEE 802.1AB / LLDP | Exchanges neighbor info on a link | Useful for inventory, but can leak topology info if enabled on untrusted ports |
| IEEE 802.1AX / LACP | Aggregates multiple physical links into a logical bundle | Use proper group/port config, monitor cabling and topology errors |

### 4.1. Access and Trunk VLANs

- **Access port:** typically assigns an end device to a single VLAN per switch configuration. Host Ethernet frames are usually untagged on the access link.
- **Trunk port:** carries multiple VLANs between switches, routers, firewalls, hypervisors, or APs; 802.1Q tags distinguish traffic.
- **802.1Q tag:** consists of TPID (commonly 0x8100) and TCI with **3-bit PCP**, **1-bit DEI**, and **12-bit VID**. VID 0 and 4095 have reserved meanings; VID 1–4094 are typically used as VLAN IDs depending on device capabilities.
- **Native/untagged VLAN:** how untagged frames on a trunk are handled depends on configuration and vendor. Avoid putting sensitive resources on the native VLAN; align configuration on both ends and permit only required VLANs.

**VLANs are an L2 segmentation mechanism and do not automatically create allow/deny policies between VLANs.** If a router or L3 switch routes between VLANs without corresponding ACLs/firewalls, networks can still reach each other.

### 4.2. 802.1X vs. Port Security

**802.1X** has three typical components: *supplicant* (client device), *authenticator* (switch/AP), and *authentication server* (usually RADIUS). The client exchanges EAP over EAPOL on the link, the authenticator forwards credentials to the server, and then enforces access permissions per policy. It can combine dynamic VLANs, certificates, and policies for IoT devices depending on infrastructure capabilities.

**Port security** typically limits the number or set of MAC addresses learned on a port. Because MAC addresses can be spoofed, port security cannot replace strong authentication with 802.1X. For devices lacking a supplicant, some networks use MAC Authentication Bypass (MAB), though it provides lower assurance.

### 4.3. Hop-by-Hop Protection with MACsec

MACsec (802.1AE) can provide **confidentiality, integrity, and replay protection** for frames across a compatibly configured Ethernet link. Keys can be negotiated via related key management mechanisms such as MKA. Once a frame leaves the MACsec-protected link, that protection does not automatically persist.

Therefore, MACsec is useful on switch-to-switch or device-to-switch links exposed to tapping risks, but TLS/VPN and upper-layer controls are still required if data must be protected **end-to-end across endpoints**.

## 5. Example: Traffic Within a VLAN vs. Through a Router

Suppose we have:

~~~text
                     Switch
Host A (VLAN 10) --- access 10
  192.168.10.11/24       |
                         +---- trunk VLAN 10,20 ---- Router/L3 gateway
Host B (VLAN 10) --- access 10                       VLAN 10: 192.168.10.1
  192.168.10.12/24                                   VLAN 20: 192.168.20.1
                         |
Host C (VLAN 20) --- access 20
  192.168.20.21/24
~~~

**Case 1 — A communicates with B (same VLAN and same subnet):**

1. A determines 192.168.10.12 is in the same subnet; if B's MAC is unknown, A broadcasts an ARP request within VLAN 10.
2. B sends an ARP reply with its MAC; A stores the IP–MAC mapping in its neighbor cache.
3. A encapsulates the IP packet into an Ethernet frame with **Destination MAC = MAC B**. The switch forwards the frame using VLAN 10 and its MAC table.
4. L1 handles signal transmission on each segment. The Destination IP field remains 192.168.10.12; no router is needed.

**Case 2 — A communicates with C (different subnet/VLAN):**

1. A recognizes 192.168.20.21 is outside its subnet and selects default gateway 192.168.10.1.
2. A resolves the **MAC of the VLAN 10 gateway**, then sends an Ethernet frame to that MAC; **Destination IP remains 192.168.20.21**.
3. The router/L3 device receives the frame, strips the previous hop's L2 framing, checks its routing table/policies, and builds a **new L2 frame** in VLAN 20 toward C's MAC (resolving it if needed).
4. Source/destination MAC addresses change per hop; in normal IPv4 routing, TTL decreases. Source/destination IPs are preserved per routing principles unless NAT or another translation function modifies them.
5. If an ACL/firewall policy blocks traffic from VLAN 10 to VLAN 20, the connection stops at the L3 enforcement point even though both L2 ports function normally.

**Security takeaway:** placing servers, management devices, IoT, and guests into appropriate VLANs is only the first step. You must define rules for inter-group traffic, control which devices can connect to ports, and monitor anomalous behavior within each L2 domain.

## 6. Attack Surface and Defensive Controls

### 6.1. Physical Layer Risks

| Threat | Impact | Appropriate Defenses |
|---|---|---|
| Plugging a device into an uncontrolled jack/switch port | Potential access to internal network or eavesdropping on broadcasts in the assigned VLAN | Disable unused ports, 802.1X, role-based network access, device monitoring |
| Tampering/tapping cables, patch panels, network cabinets | Service outage or data exposure on unencrypted links | Access control, cameras, tamper seals, change management, cable pathway protection |
| Electromagnetic interference, optical loss, substandard connections | Increased bit errors, FCS errors, link flaps | Cable/fiber certification testing, transceiver checks, power/grounding management, counter monitoring |
| Radio interference / jamming | Degraded throughput or Wi-Fi disconnection | RF surveys, coverage/channel/power design, and regulatory interference monitoring |

Encryption protects **data contents**, but does not stop cables from being cut or wireless signals from being jammed. Design requires both physical security and appropriate link redundancy.

### 6.2. Data Link Layer Risks

| Scenario | Mechanism of Harm | Mitigating Controls |
|---|---|---|
| **MAC spoofing** | Device claims another MAC address to bypass weak checks | Certificate/policy-based 802.1X, endpoint inventory, port security as a supplementary layer |
| **CAM/MAC table flooding** | Flood of source MACs fills the MAC table, potentially causing flooding on some switches | MAC limits and rate limiting, monitoring, isolating anomalous ports; exact behavior varies by device |
| **ARP spoofing/poisoning** | Sends forged IP–MAC mappings to redirect or disrupt IPv4 traffic in the L2 domain | DHCP snooping providing bindings, Dynamic ARP Inspection (DAI), segmentation, end-to-end encryption, ARP monitoring |
| **DHCP spoofing** | Rogue DHCP server hands out unwanted gateway/DNS or network settings | DHCP snooping with trusted/untrusted port classification, port configuration, DHCP server monitoring |
| **Misconfiguration-based VLAN hopping** | Port negotiates trunk unexpectedly or combines tag/native VLANs improperly | Hardcode port modes, disable unnecessary trunk negotiation, restrict allowed VLANs, align native VLANs |
| **STP/BPDU manipulation** | Unauthorized device alters root bridge/topology, causing redirection or outage | BPDU Guard on edge ports, Root Guard where appropriate, topology monitoring, cabling control |
| **L2 loop / broadcast storm** | Frames loop or replicate continuously across improperly designed redundant links | RSTP/MSTP, storm control, change control, device loop-prevention features |
| **Rogue AP / evil twin / deauthentication** | Unauthorized AP lures clients; unprotected management frames can be spoofed | AP inventory governance, WPA2-Enterprise/WPA3-Enterprise per requirements, EAP certificate validation, PMF, wireless monitoring |
| **Spoofed IPv6 RA/ND** | Invalid router or neighbor advertisements corrupt routing/configuration info | Appropriate RA Guard/ND inspection, port-role filtering, IPv6 monitoring; verify device compatibility |

**Control limitations:** DHCP snooping and DAI only work when trusted ports are accurately defined and static-IP hosts have proper bindings. BPDU Guard belongs on edge ports, not indiscriminately on all uplinks. Some IPv6 inspection features have hardware and frame-type limitations; always verify against actual configurations.

### 6.3. Layered Defense Design

Example for a small office network:

1. **Physical layer:** lock wiring closets, maintain cable/port maps, disable unused wall jacks, restrict physical access to switches and APs.
2. **L2 access control:** deploy 802.1X/EAP-TLS on supported devices; quarantine unauthenticated devices and restrict IoT/exception devices.
3. **Segmentation:** separate employee, guest, server, management, and IoT VLANs; explicitly permit only needed VLANs on uplinks rather than allowing all by default.
4. **Control-plane protection:** enable DHCP snooping/DAI, BPDU Guard, storm control, and monitor MAC moves/topology changes where supported.
5. **Inter-VLAN control:** apply least-privilege ACLs/firewalls allowing only necessary services and connection directions.
6. **Data protection and monitoring:** prefer TLS, consider MACsec for critical links, and collect switch/AP logs, port counters, authentication events, and traffic anomalies.

Key point: **filtering at an L3/L4 firewall does not solve issues arising inside the same VLAN**. Conversely, VLANs, MAC filtering, or port security alone cannot replace application security and identity authentication.

## 7. Observing and Diagnosing Both Layers

### 7.1. Diagnostic Indicators

| Symptom | Where to Check First | Possible Causes |
|---|---|---|
| Interface reports link down | L1 | Broken/wrong cable, incompatible transceiver, dead port, unpowered device |
| Link up but many CRC/FCS errors | L1 and L2 | Interference, attenuation, faulty cable/fiber, duplex mismatch |
| Host gets IP but cannot reach same-VLAN host | L2 and IP config | Wrong access VLAN, blocked port, ARP/neighbor anomaly, port isolation |
| Sudden broadcast spike, unstable network | L2 | Loop, storm, host generating anomalous traffic, topology change |
| Same-VLAN works, cross-VLAN fails | L3/policy | Missing route, wrong gateway, ACL/firewall, DHCP assigning wrong subnet |
| Wi-Fi unstable despite steady switch uplink | Wireless L1 and 802.11 L2 | RF interference, poor coverage, channel contention, roaming or auth errors |

Do not blame the firewall before verifying link state, VLANs, neighbor tables, and routes. Likewise, a link being **up** only confirms basic physical connectivity; it does not prove traffic is permitted to reach the destination service.

### 7.2. Safe Observation Commands on Linux

The following examples are read-only checks. Replace **enp1s0** with the actual interface name, and run only on networks you are authorized to administer.

~~~bash
# View interface names, states, and hardware addresses
ip -br link

# View frame/byte counts, errors, and drops on an interface
ip -s link show dev enp1s0

# View speed, duplex, and link status of an Ethernet NIC (if supported)
ethtool enp1s0

# View neighbor resolution table (IPv4 ARP, IPv6 ND)
ip neigh show

# If the machine acts as a Linux bridge: inspect bridge VLANs
bridge vlan show

# Capture up to 20 ARP, VLAN, or EAPOL frames on an authorized interface
sudo tcpdump -i enp1s0 -e -nn -c 20 'arp or vlan or ether proto 0x888e'
~~~

The **tcpdump -e** flag prints L2 header info such as MAC addresses when provided by the interface/capture. Packet capture may require administrator/root privileges and only sees traffic reaching that interface. A normal switch **does not** send traffic from other ports to a workstation; analyzing another link's traffic requires authorized port mirroring/SPAN or a network tap. Some NICs and drivers strip VLAN tags or FCS from captures.

### 7.3. Observation Commands on Windows (PowerShell)

~~~powershell
# Interface status, link speed, MAC address
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, MacAddress

# Traffic/error statistics (driver dependent)
Get-NetAdapterStatistics -Name "Ethernet"

# View learned IP-to-MAC mappings
Get-NetNeighbor -AddressFamily IPv4
~~~

In Wireshark, you can use these **display filters** on legitimately captured frames:

| Filter | Meaning |
|---|---|
| **arp** | IPv4 ARP messages |
| **vlan** | Frames with VLAN tags visible to the dissector |
| **eth.type == 0x0800** | Ethernet frames carrying IPv4 |
| **eth.type == 0x86dd** | Ethernet frames carrying IPv6 |
| **eapol** | 802.1X/EAPOL frames in the capture |
| **stp** | STP/BPDU messages recognized by Wireshark |
| **lldp** | Neighbor info via LLDP |

To capture 802.11 management frames directly over the air, the Wi-Fi adapter/driver and capture mode must support it; captures on Ethernet behind an AP may only show frames already bridged to Ethernet.

### 7.4. Practical Scenario: Identifying a VLAN Error

A laptop receives IP **192.168.10.20/24**, gateway **192.168.10.1**, but cannot reach printer **192.168.10.50** on the same subnet.

1. Check link status, speed, and error counters. If the link is down or physical errors are climbing, fix cabling/ports first.
2. Verify IP/subnet settings on both laptop and printer. If they belong to different subnets, the "same VLAN/same network" assumption may be false.
3. Confirm both switch ports belong to the expected VLAN and that the VLAN is allowed across necessary uplinks.
4. Inspect the neighbor/ARP cache after a valid connection attempt. If the printer's MAC is unresolved, check whether ARP requests leave the port, whether L2 isolation is active, and whether the target responds.
5. If ARP succeeds but the application protocol still fails, investigate host policies, printer services, and upper layers; do not blame everything on L2.
6. If continuous MAC moves, STP topology changes, or abnormal broadcast spikes occur simultaneously, investigate loops, switch configuration, and newly connected devices.

In an incident report, record the **timestamp**, switch port, VLAN, speed/duplex, before/after counters, relevant MAC/neighbor tables, and recent config changes. These facts distinguish physical faults, switching issues, and upper-layer failures.

## 8. Common Misconceptions

- **"Knowing the MAC identifies the user."** False: MAC addresses can be overridden or spoofed; identity requires authentication linked to device management systems.
- **"Switches only operate at Layer 2."** Not always true: managed switches often include L3 routing, ACLs, VXLAN, or additional security features.
- **"CRC protects data from attackers."** False: FCS/CRC detects accidental transmission errors; it does not prove valid origin or confidentiality.
- **"Different VLANs definitely cannot reach each other."** False: inter-VLAN routing combined with firewall/ACL policies determines cross-VLAN connectivity.
- **"Devices in the same subnet always see each other."** Not guaranteed: VLAN mismatches, port isolation, host firewalls, or ARP failures can block visibility.
- **"MACsec is equivalent to TLS."** No: MACsec protects a specific Ethernet link, whereas TLS is designed to protect application communication sessions between endpoints.
- **"Full-duplex networks have Ethernet collisions like hubs."** False in modern full-duplex switched Ethernet operation; packet loss can still happen due to signal errors, congestion, or misconfiguration.

## 9. Key Takeaways for Secure Network Design

Good design connects three questions: **do bits transmit reliably** (L1), **do frames stay within authorized domains and devices** (L2), and **does inter-domain traffic follow policy** (L3 and above).

Technically, start with cabling/fiber/RF quality and physical port protection; next, authenticate devices, restrict VLANs, harden L2 control protocols, and monitor MAC/neighbor tables; finally, apply controlled routing, proper encryption, and continuous monitoring. This approach reduces both routine operational faults and attacks originating inside the LAN.
