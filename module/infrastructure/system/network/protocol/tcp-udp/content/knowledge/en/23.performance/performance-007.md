# TSO, GSO, GRO, LRO, and Discrepancies When Observing on a Host

When capturing TCP packets directly on the sending or receiving host, Wireshark sometimes shows segments larger than the MTU, packets with invalid checksums, or packet counts that differ from what an independent capture device sees. This does not necessarily mean the network is transmitting malformed packets. Network cards and the kernel can use **offload** mechanisms to coalesce or split data at different points along the processing pipeline.

Common names include **TSO (TCP Segmentation Offload)**, **GSO (Generic Segmentation Offload)**, **GRO (Generic Receive Offload)**, and **LRO (Large Receive Offload)**. TSO/GSO defer splitting a large data block into segments on transmit; GRO/LRO coalesce received packets to reduce processing overhead. Checksum offload moves checksum calculation or verification to the NIC.

These mechanisms change how the kernel/NIC processes packets and how packets appear at a capture point. They do not alter the TCP byte stream delivered to the application, and packets actually on the wire still obey the link MTU and protocol rules.

After this lesson, you will be able to:

- Describe the TX/RX path from socket through kernel, driver, and NIC.
- Distinguish TSO from GSO, GRO from LRO, and checksum offload.
- Explain why endpoint packet captures can display packets larger than MTU or incomplete checksums.
- Distinguish kernel-created segments, wire segments emitted by the NIC, and aggregates delivered up to TCP by the kernel.
- Inspect `ethtool`, `ss`, Wireshark, and Windows tools to verify offload status.
- Design controlled tests comparing endpoint captures with TAP/SPAN.
- Diagnose checksum warnings, abnormal packet sizes, and packet count mismatches without misattributing them to network faults.
- Know when to keep offloads enabled for performance and when to disable them temporarily in a lab to isolate an issue.

## 1. Why Do NICs and Kernels Need Offload?

Each packet requires processing work: building headers, computing checksums, segmenting data, handling interrupts or queues, classifying, and passing data up the stack. At high network speeds, processing each packet individually can consume substantial CPU and trigger frequent context switches or interrupts.

Offloads shift part of this work to the NIC or batch multiple packets so the kernel processes them more efficiently. For example, instead of having the CPU build dozens of small TCP segments, the kernel can hand one large buffer plus metadata to the NIC; the NIC splits it into MSS-sized segments and computes checksums before transmitting.

Common benefits:

- Fewer individual packets for the kernel to process.
- Fewer descriptors or driver calls needed for a large data transfer.
- Lower CPU utilization and higher throughput.
- More efficient receive processing by coalescing multiple packets before upper-layer handling.

In return, a packet capture taken on an endpoint may sit before or after an offload step. The capture tool may see an unsegmented large buffer or a coalesced aggregate instead of each individual Ethernet frame as it appeared on the wire.

## 2. Transmit and Receive Data Paths

Simplified TCP transmit path:

```text
Application
   |
   | write()/send()
   v
TCP stack in kernel
   |
   | creates metadata and buffer; may use GSO/TSO
   v
Network driver / TX descriptor ring
   |
   | NIC receives large buffer or segmented buffers
   v
NIC
   |
   | TSO splits TCP data into segments; checksum offload computes checksums
   v
Actual Ethernet frames on the wire
```

Simplified receive path:

```text
Ethernet frames on the wire
   |
   v
NIC
   |
   | checksum validation; possibly LRO
   v
RX descriptor / driver
   |
   | GRO may merge compatible packets
   v
IP and TCP stack in kernel
   |
   v
Socket receive buffer
   |
   v
Application reads byte stream
```

These diagrams are conceptual models. Exact ordering and capture points depend on OS, driver, NIC, virtual switch, hypervisor, containers, and capture tools. Some offloads run in the NIC, while others run in the kernel or virtual networking stack.

## 3. TSO — TCP Segmentation Offload

**TSO** allows the kernel to hand a large block of TCP data to the NIC rather than building every individual TCP segment itself. The NIC splits the data into TCP segments matching the configured MSS, updates sequence numbers and related fields, and creates frames for transmission.

For example, an application writes 64 KB to a TCP socket. With an MSS around 1460 bytes, the data must go onto the wire as many segments. With TSO active, the kernel can pass one large buffer plus metadata to the NIC; the NIC performs segmentation before putting frames onto the wire.

```text
Before TSO on host:
  one large TCP buffer: [---------------- 64 KB ----------------]
                              |
                              v
NIC performs segmentation:
  [MSS][MSS][MSS][MSS] ... [final segment]
     |    |    |    |            |
     +----+----+----+------------+
                  |
                  v
             Frames on the wire
```

TSO applies primarily to TCP. Do not call TSO the mechanism for splitting all types of UDP datagrams; some systems have UDP segmentation offload or dedicated UDP GSO features, which are separate mechanisms and platform-dependent.

### TSO Does Not Make Wire Packets Exceed MTU

A large buffer seen by a host capture is not a 64 KB Ethernet frame transmitted intact over a 1500-MTU Ethernet link. The NIC splits the buffer into MSS/MTU-compliant segments before transmitting. Thus, a capture on the sending host can show a TCP packet larger than MTU while a TAP/SPAN capture shows multiple smaller frames.

## 4. GSO — Generic Segmentation Offload

**GSO** is a generic kernel mechanism allowing network layers to operate on one large buffer (often called a super-packet or large skb) and defer segmentation until a later point in the transmit path.

If the device supports matching TSO, the kernel/driver can pass the large buffer down to the NIC for hardware segmentation. If no corresponding hardware offload is available or the packet takes a path requiring software segmentation, the kernel performs segmentation before handing packets to the device.

Key distinctions:

- **GSO** is the generic software/kernel mechanism to defer segmentation.
- **TSO** is the NIC's hardware capability to perform TCP segmentation.
- A GSO buffer may be split in the kernel or mapped to hardware offload depending on device and path.

GSO does not mean the kernel ignores MSS or MTU. Before packets are transmitted out of a physical interface, data must be split according to link and protocol limits.

## 5. GRO — Generic Receive Offload

**GRO** merges consecutive compatible received packets into an aggregate to reduce upper-layer processing count. For TCP, compatible segments can be coalesced into a larger buffer before being passed up to subsequent layers in the kernel.

For example, the NIC receives multiple consecutive TCP segments:

```text
On the wire:
  Frame 1: SEQ 1000, 1460-byte payload
  Frame 2: SEQ 2460, 1460-byte payload
  Frame 3: SEQ 3920, 1460-byte payload

After GRO in host:
  Aggregate: 4380-byte contiguous byte stream
```

GRO reduces packet processing overhead, yet causes some capture points inside the host to see aggregates larger than a physical frame. TCP still receives the same ordered sequence of bytes; GRO does not turn a TCP stream into an application message.

GRO must verify compatibility conditions before merging. Not all adjacent packets are combined; flow, sequence numbers, headers, checksums, and metadata must satisfy the implementation's rules.

## 6. LRO — Large Receive Offload

**LRO** also aims to merge received packets into larger chunks to lower processing load. A common difference is that LRO runs in the NIC or driver/hardware receive path, whereas GRO is a generic kernel mechanism with more flexible handling in the software stack.

LRO can aggregate aggressively, yet often has stricter limits on traffic types and packet conditions. Because an LRO aggregate might not preserve every attribute of each original packet, LRO may be unsuitable on systems that forward or need exact per-packet processing. Some drivers/OSes prefer GRO and disable LRO in routing/bridging roles or virtualized environments; exact behavior depends on the platform.

Do not treat GRO and LRO as two names for the same switch:

- GRO: aggregation in the kernel's generic receive path.
- LRO: aggregation in the NIC/driver or specialized receive path.
- Both can cause endpoint captures to display aggregate packets larger than wire frames.

## 7. Comparing TSO, GSO, GRO, and LRO

| Mechanism | Direction | Typical Execution Point | Action | Possible Sign in Endpoint Capture |
|---|---|---|---|---|
| TSO | TX | NIC | NIC splits a large TCP buffer into TCP segments | Outgoing packet shows payload > MSS/MTU before NIC segments it |
| GSO | TX | Kernel/software, optionally paired with TSO | Defers segmentation until later in the stack | Large outgoing buffer captured prior to segmentation point |
| GRO | RX | Kernel/software receive path | Merges compatible packets into an aggregate | Incoming packet larger than wire frames after GRO point |
| LRO | RX | NIC/driver or specialized receive path | Merges multiple received packets | Large aggregate appears at capture point after LRO |

A quick mnemonic: **TSO/GSO split on transmit; GRO/LRO merge on receive.** TSO/GRO are the names frequently encountered in TCP pipelines; GSO/GRO are generic Linux kernel mechanisms, while TSO/LRO are typically tied to NIC/driver capabilities.

## 8. Checksum Offload

Checksum offload moves IP/TCP/UDP checksum calculation or verification to the NIC.

### TX Checksum Offload

When sending, the kernel can leave the checksum field incomplete and mark metadata telling the driver/NIC where to compute it. The NIC computes the final checksum right before emitting the frame.

If a capture is taken on the sending host before the NIC computes the checksum, Wireshark may flag the TCP/UDP checksum as incorrect or unverified. Packets on the wire still carry valid checksums completed by the NIC after the capture point.

### RX Checksum Offload

When receiving, the NIC can verify a received packet's checksum and report status via descriptor/metadata to the driver/kernel. The checksum bytes in the packet usually remain intact; the NIC passes the verification outcome so the OS skips recomputing it on the CPU. Capture tools may display checksum status based on metadata or how the driver delivers the packet.

Checksum offload does not bypass TCP/UDP checksum rules. It simply moves calculation/checking to hardware. For UDP/IPv4, a checksum field of 0 has a special meaning that checksums are disabled; do not confuse that with checksum offload. UDP/IPv6 normally still requires a valid checksum.

## 9. Why Does Wireshark Show Packets Larger Than MTU?

Suppose an interface has an MTU of 1500. IPv4 TCP MSS can typically be 1460 bytes with a 20-byte IP header and 20-byte TCP header without options. A capture on the sending host may show `tcp.len` greater than 1460 or `frame.len` greater than 1500.

This can happen when the capture hook intercepts the buffer before TSO/GSO. The host has handed a large buffer downward, and the NIC has not yet split it into physical segments at the moment of capture.

On the receiving host, GRO/LRO can merge multiple frames after the NIC receives them. A capture taken after the merge point can show an aggregate larger than MTU.

```text
Capture on sending host (before TSO):
  one large packet/buffer
            |
            v
       NIC segmentation
            |
Capture on TAP/SPAN:
  multiple frames <= MTU
            |
            v
       NIC receive
            |
         GRO/LRO
            |
Capture on receiving host (after aggregation):
  one large aggregate
```

Therefore, large packets in an endpoint capture do not by themselves prove Ethernet frames on the wire exceeded MTU. You must know where the capture was taken relative to driver/NIC and whether offloads are enabled.

## 10. Why Are Checksums Invalid Only in Sender Captures?

A common sequence:

1. The application sends TCP data.
2. The kernel constructs the packet and delegates TCP checksum calculation to the NIC.
3. A capture on the sending host runs before the NIC fills in the final checksum.
4. Wireshark reads the packet buffer and recomputes the checksum from observed bytes.
5. The tool reports checksum incorrect.
6. The NIC computes the correct checksum and transmits the frame.
7. An independent capture on the wire sees a valid checksum.

This pattern points toward TX checksum offload. Do not disable offload just because of checksum warnings in a sender-side capture. Compare against a receiver or TAP/SPAN capture before concluding.

If both an independent capture and the receiver see invalid checksums, investigate further: real packet corruption, buggy driver/NIC, middlebox modifying headers without updating checksums, truncated capture bytes, or buggy packet generation software.

## 11. MSS, MTU, and Segmentation

MTU is the maximum IP packet size an interface can transmit on a link without IP-layer fragmentation. MSS is the maximum TCP payload in one TCP segment, typically negotiated in SYN and derived from MTU minus IP/TCP header sizes.

With a 1500-byte Ethernet MTU and basic headers:

| Case | Calculation | Example MSS |
|---|---|---:|
| IPv4, 20-byte IP header, 20-byte TCP | 1500 - 20 - 20 | 1460 bytes |
| IPv6, 40-byte IP header, 20-byte TCP | 1500 - 40 - 20 | 1440 bytes |

TCP options such as timestamps make the actual TCP header longer; how the stack applies MSS and options/padding must be interpreted per TCP implementation. Tunnels/VPNs/encapsulations can make Path MTU smaller than the physical interface MTU.

TSO/GSO do not let wire packets exceed MSS/MTU. They only defer where segmentation happens. GRO/LRO merge packets after receipt; the internal aggregate can exceed MTU because it is not a frame transmitted on the wire.

## 12. UDP and Segmentation Offload Mechanisms

TSO stands for TCP Segmentation Offload and does not directly apply to UDP. Some systems have UDP segmentation offload or UDP GSO support to cut the cost of sending many datagrams. Still, UDP semantics remain distinct datagrams once they leave the send path; do not confuse a large internal UDP buffer with one gigantic UDP datagram sent over the wire.

If an application sends a single UDP datagram larger than MTU, IP may fragment it or drop it depending on IP version, path, and configuration. UDP segmentation offload, where supported, lets the kernel/NIC emit multiple UDP datagrams from one large buffer using metadata; this differs from TSO and must be verified per NIC/driver.

GRO can also support non-TCP traffic depending on kernel and GSO/GRO type, but do not assume all UDP flows are coalesced. When analyzing UDP, verify exact driver offload capabilities and the capture point.

## 13. Inspecting Offloads on Linux

`ethtool` is usually the first tool for inspecting Ethernet interface offload features.

```bash
ip link show
sudo ethtool -k eth0
```

Replace `eth0` with the real interface name. Output may list:

- `tcp-segmentation-offload` (TSO).
- `generic-segmentation-offload` (GSO).
- `generic-receive-offload` (GRO).
- `large-receive-offload` (LRO), if supported by driver.
- `tx-checksumming` and `rx-checksumming`.
- Related features such as scatter-gather or UDP segmentation.

States can be `on`, `off`, or `fixed`; `fixed` usually means the driver/NIC does not allow changing it via that command. Some features depend on others.

### Temporarily Disabling in a Lab

To isolate segmentation/aggregation effects in a controlled test, you can disable driver-supported features:

```bash
sudo ethtool -K eth0 tso off gso off gro off lro off
```

Not every interface supports every option; the command may report errors for nonexistent or non-changeable features. Record the initial state before testing and restore the exact state afterward.

Checksum offload can be tested separately:

```bash
sudo ethtool -K eth0 tx off rx off
```

This can affect performance, and some drivers do not allow toggling each direction independently. Use only in a lab or approved maintenance window. Do not alter offloads on production interfaces merely to make captures look "cleaner."

### Restoring

If all features were enabled prior to the test, re-enable supported ones:

```bash
sudo ethtool -K eth0 tso on gso on gro on lro on
sudo ethtool -K eth0 tx on rx on
```

Do not run restore commands blindly if the initial state differed. Use the saved `ethtool -k` output to restore the exact prior configuration.

## 14. Inspecting on Windows

Windows NIC drivers may expose similar features under different names, such as:

- **Large Send Offload (LSO):** analogous to TSO on the TCP transmit path.
- **Receive Segment Coalescing (RSC):** merges received segments in the receive path.
- **Checksum Offload:** NIC calculates/verifies checksums.
- Other features such as RSS, VMQ, or offloads can affect processing distribution without being segmentation/coalescing.

PowerShell provides NetAdapter cmdlets if supported by the driver and Windows version:

```powershell
Get-NetAdapter
Get-NetAdapterLso
Get-NetAdapterRsc
Get-NetAdapterChecksumOffload
Get-NetAdapterAdvancedProperty -Name "Ethernet"
```

Replace `Ethernet` with the actual adapter name. Not every driver exposes every property or returns the exact same fields. You can also check Device Manager → Network Adapter → Properties → Advanced to view driver-exposed feature names.

To change settings, use the admin UI or corresponding cmdlets after saving the initial state and confirming permissions. Disabling LSO/RSC/checksum offload can reduce throughput or raise CPU; perform only in controlled tests and restore settings afterward.

## 15. Observing with Wireshark

When analyzing captures, interpret packets alongside offload context and capture point.

Useful fields:

| Field / Filter | Meaning |
|---|---|
| `frame.len` | Frame length recorded by the capture; not always physical wire frame size if captured on an endpoint before/after offload |
| `ip.len` | Total IPv4 packet length per header |
| `ipv6.plen` | IPv6 packet payload length |
| `tcp.len` | Decoded TCP payload bytes in packet/aggregate |
| `tcp.checksum.status` | TCP checksum check status based on captured data and dissection |
| `udp.checksum.status` | UDP checksum check status if applicable |
| `tcp.analysis.retransmission` | Segments Wireshark identifies as retransmissions |
| `tcp.analysis.out_of_order` | Packets identified as out-of-order |
| `tcp.stream == 0` | Limit view to one specific TCP stream |

### Workflow for Checking Unusually Large Packets

1. Identify whether the capture was taken on the sending host, receiving host, virtual switch, or TAP/SPAN.
2. Check interface MTU and Path MTU if known.
3. Inspect `tcp.len`, `ip.len`, and `frame.len`; separate TCP payload from total IP/frame length.
4. On the sending host, check TSO/GSO and TX checksum offload.
5. On the receiving host, check GRO/LRO and RX checksum offload.
6. If you need wire-level confirmation, take an independent capture at a TAP/SPAN or port mirror.
7. Compare the same flow, time interval, and direction.

### Workflow for Checking Checksum Warnings

1. Determine whether warnings occur on outgoing or incoming packets.
2. If outgoing at the sender, check TX checksum offload first.
3. Compare with a capture at the receiver or TAP/SPAN.
4. If checksums are valid at an independent point, endpoint warnings likely stem from capturing before the NIC completes the checksum.
5. If checksums are invalid across multiple independent points, investigate actual packet corruption, middleboxes, drivers, or packet generators.

Do not conclude retransmissions solely because a sending-host capture displays large packets. Use sequence numbers, ACKs, timing, and captures at appropriate points to verify genuine packet loss.

## 16. The Capture Point Determines What You See

A packet capture is a snapshot of data at one point in the pipeline. Common points:

- **Application/socket tracing:** sees buffers sent/received by the app; does not necessarily show IP/TCP headers or frames.
- **Kernel TX capture:** may see buffers before NIC segmentation or after certain GSO steps, depending on the hook.
- **NIC/driver RX capture:** may see packets after certain hardware processing steps.
- **Post-GRO/LRO capture:** may see aggregates rather than individual physical packets.
- **TAP or SPAN:** typically sees frames transmitted/arriving at that network point; still consider TAP/SPAN placement, VLAN tags, packet truncation, and switch mirror configuration.

Not every TAP/SPAN is flawless: SPAN ports can drop under oversubscription, capture NICs can drop packets, VLAN tags may be handled specially, and timestamps can differ. During incident analysis, record capture location, direction, capture rate, and offload state.

## 17. Distinguishing Offload from MTU Errors or Fragmentation

A large packet in an endpoint capture may be a TSO/GSO/GRO/LRO aggregate. Truly oversized wire packets or IP fragmentation are different issues.

| Observation | Is Offload Likely? | How to Check |
|---|---|---|
| Sending host capture shows TCP payload > MSS | Yes, TSO/GSO is often the cause | Compare with TAP/SPAN or receiver capture; check TSO/GSO |
| Receiving host capture shows aggregate > MTU | Yes, GRO/LRO may be merging | Check GRO/LRO and capture before/after aggregation |
| IPv4 shows multiple fragments with same identification | Not TSO; likely real IP fragmentation | Check IPv4 flags/fragment offset and capture along the path |
| Packets dropped due to PMTU black hole | Cannot be concluded from large endpoint packets | Check ICMP Fragmentation Needed/Packet Too Big, PMTU, and retransmissions |
| Large UDP datagram fragmented | Likely real IP fragmentation; UDP GSO is separate if supported | Check IP fragments, UDP length, and UDP segmentation features |

In IPv4, fragmentation can occur if DF is unset and a packet exceeds MTU; in IPv6, routers do not fragment on behalf of the source. TCP generally relies on MSS and Path MTU Discovery to avoid IP fragmentation. Segmentation offload occurs in the send path to build compliant segments; it is not the same as IP fragmentation.

## 18. Practical Scenario: Wireshark Reports TCP Checksum Incorrect

An engineer captures packets on a sending machine and sees many TCP packets with incorrect checksums. The file transfer still succeeds, the receiver reports no errors, and a switch mirror capture shows valid checksums.

Sound analysis:

1. The capture on the sending machine likely runs before TX checksum offload.
2. Wireshark sees checksum bytes not yet filled by the NIC and flags them incorrect.
3. The NIC completes the checksum before emitting the frame.
4. TAP/SPAN sees valid checksums, confirming wire packets are valid.

Conclusion: this is very likely a capture-point discrepancy from checksum offload, not a network checksum fault. If only the sender capture is available, treat the conclusion as a hypothesis until verified.

## 19. Practical Scenario: Sender and Receiver Packet Counts Differ

A sender capture shows 10,000 packets while a receiver capture shows only 2,000 large packets. This does not prove 8,000 packets were lost. The receiver may use GRO/LRO and capture after aggregation, representing multiple wire segments as fewer aggregates.

To determine real loss:

- Compare TCP sequence numbers and byte ranges rather than just counting packet rows.
- Check ACKs, retransmissions, and sequence gaps.
- Check capture drop counters at each point.
- Capture at a TAP/SPAN if wire-level packet counts are needed.
- Temporarily disable aggregation in a lab to check whether packet counts align correspondingly.

Differing packet counts between capture points can stem from offloads, capture drops, filters, or timing skew. Use byte sequences and timing to verify real packet loss.

## 20. Preserving Performance While Diagnosing

Disabling offloads can help isolate a driver bug or make endpoint captures easier to read, but it should not become the default production configuration.

When disabling TSO/GSO/GRO/LRO/checksum offload:

- CPU usage may rise because the kernel handles more packets.
- Throughput may drop.
- Interrupt/packet processing rates may climb.
- Latency may shift due to changes in batching and scheduling.
- Before/after benchmarks no longer reflect the same operational configuration.

Best practice is to save the baseline state, toggle one feature group at a time, re-run the identical workload, record metrics, and restore settings. If an issue occurs only when a specific offload is enabled, gather driver version, NIC firmware, OS version, and packet captures to investigate compatibility before deciding to disable it long-term.

## 21. Diagnostic Checklist

When a packet capture shows oversized packets, invalid checksums, or unexpected packet counts, check in order:

1. **Identify capture point:** sender, receiver, virtual switch, TAP, or SPAN?
2. **Identify direction:** TX or RX? Checksum warnings carry different meanings by direction.
3. **Check MTU/MSS:** distinguish TCP payload, IP length, and Ethernet frame length.
4. **Check offloads:** TSO/GSO on TX; GRO/LRO on RX; TX/RX checksum offload.
5. **Compare byte sequences:** use TCP sequence/ACKs and reassembly instead of raw packet counts.
6. **Check fragmentation:** inspect IPv4 fragment offset/flags or IPv6 fragmentation headers.
7. **Check capture loss:** inspect tcpdump/Wireshark/NIC drop counters and possible SPAN oversubscription.
8. **Run an independent measurement:** capture at a TAP/SPAN or the opposite endpoint.
9. **Change one variable:** temporarily disable one offload in a lab and repeat the exact workload.
10. **Restore and document:** re-enable per initial state; record OS, driver, NIC, MTU, feature flags, and results.

## 22. Hands-On Exercises

1. **Inspect Linux status:** run `ip link show` and `ethtool -k <interface>`. Record TSO, GSO, GRO, LRO, and checksum offload states.
2. **Capture during TCP send:** run a file transfer or `iperf3` in a lab, capture on the sending host, and record `tcp.len`, `ip.len`, and `frame.len`.
3. **Compare capture points:** if two hosts are available, capture the same flow on sender and receiver. If a TAP/SPAN is available, compare with wire frames.
4. **Test disabling segmentation/aggregation:** in a lab, save initial state then disable supported TSO/GSO/GRO/LRO. Re-run the exact workload and compare packet counts, CPU, and throughput.
5. **Restore offloads:** re-enable the exact initial features. Verify status with `ethtool -k`.
6. **Verify checksum offload:** compare outgoing checksum warnings on the sender with checksums at the receiver/TAP. Check whether warnings vanish past the NIC.
7. **Distinguish fragmentation:** create a low-MTU test in a lab and observe IP fragmentation/PMTU; distinguish true fragments from internal offload super-packets.
8. **Windows adapters:** run `Get-NetAdapterLso`, `Get-NetAdapterRsc`, and `Get-NetAdapterChecksumOffload` if supported; record driver names and states.

Only alter offloads on lab interfaces or within approved maintenance windows. Never bulk-disable features on production NICs. Restore the exact recorded state after testing.

## 23. Common Misconceptions

- **"TSO and GSO are the same thing."** Not quite. TSO uses NIC segmentation hardware; GSO is the generic kernel mechanism to defer segmentation.
- **"GRO and LRO are the same thing."** Not quite. GRO aggregates in the kernel; LRO typically runs in the NIC/driver or specialized receive path.
- **"Packets larger than MTU in a capture prove wire frames exceed MTU."** False. You may be capturing before TSO/GSO or after GRO/LRO.
- **"Checksum incorrect at sender definitely means corrupt packets."** False. TX checksum offload may not have run yet at the capture point.
- **"Offloads change the TCP byte stream."** False. TCP still delivers bytes in order; offloads change internal packet handling.
- **"TSO applies directly to UDP."** False. TSO is TCP Segmentation Offload; UDP has separate segmentation mechanisms on some platforms.
- **"GRO/LRO drop packets."** Not necessarily. They merge compatible packets; packet count in captures may drop even though no stream bytes are lost.
- **"Different sender/receiver packet counts prove network loss."** False. Capture point, aggregation, and capture drops can all create differences.
- **"Disabling offloads always improves performance or diagnostics."** False. Disabling offloads can raise CPU and reduce throughput; use only as a controlled test.
- **"TAP/SPAN is always a flawless source of truth."** False. SPAN can drop when overloaded; capture placement and VLAN configuration still matter.

## 24. Mastery Check

Before moving to the next performance topic, test yourself on these questions:

- [ ] Why do NICs/kernels use packet offloads?
- [ ] Where does TSO split data, and which traffic type is it for?
- [ ] How does GSO differ from TSO?
- [ ] Where do GRO and LRO merge packets?
- [ ] Why can a sender capture show TCP payloads larger than MSS?
- [ ] Why can a receiver capture show aggregates larger than MTU?
- [ ] How does TX checksum offload produce false checksum warnings?
- [ ] Why do offloads not change the TCP byte stream received by an application?
- [ ] How do you distinguish an internal super-packet from genuine IP fragmentation?
- [ ] Which features does `ethtool -k` inspect?
- [ ] On Windows, which mechanisms correspond to LSO and RSC?
- [ ] Why compare endpoint captures against TAP/SPAN?
- [ ] Why save initial state and restore it after testing?

You have mastered this topic when you can explain how host packet captures differ from the wire, accurately distinguish TSO/GSO/GRO/LRO, verify checksum offload, and run repeatable tests without mistaking offloads for packet loss or MTU bugs.

## Key Terms

| Term | Meaning |
|---|---|
| Offload | Shifting part of packet processing work from CPU/kernel to the NIC or a specialized layer |
| TSO | TCP Segmentation Offload; NIC splits a large TCP buffer into transmission-ready segments |
| GSO | Generic Segmentation Offload; kernel defers segmentation until a later point |
| GRO | Generic Receive Offload; kernel merges compatible received packets before upper-layer processing |
| LRO | Large Receive Offload; NIC/driver or specialized receive path merges received packets |
| Checksum offload | NIC computes checksums on transmit or verifies checksums on receive |
| MSS | Maximum Segment Size; maximum TCP payload in one segment per negotiation/configuration |
| MTU | Maximum Transmission Unit; maximum IP packet size on a link/interface |
| Super-packet | Internal buffer/aggregate larger than a physical packet, handled before or after segmentation/aggregation |
| TX | Transmit direction out from host/interface |
| RX | Receive direction into host/interface |
| RSC | Receive Segment Coalescing on Windows; receive segment aggregation mechanism |
| LSO | Large Send Offload on Windows; TCP transmit segmentation mechanism |
| TAP | Device duplicating link traffic for independent capture |
| SPAN | Port mirroring on a switch to copy traffic to a monitoring port |
