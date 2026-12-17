# Checksum Offload and False Checksum Warnings in Packet Captures

When using Wireshark or `tcpdump` to analyze TCP/UDP, you may see warnings such as "TCP checksum incorrect" or "UDP checksum bad" on packets just sent by the local machine. That warning does not always mean packets were corrupted on the wire. Many network cards support **checksum offload**: the operating system delegates checksum computation or verification to the NIC. If a capture tool grabs packets before the NIC finishes the checksum, the capture may hold a placeholder value and get flagged as invalid by the analyzer.

To reach the right conclusion, you need to understand what the checksum covers, how TX/RX offloads work, and where the packet was captured. A genuinely bad checksum can still happen due to buggy application packet construction, driver/NIC defects, middleboxes rewriting packets without updating checksums, or corruption on the wire. Therefore, compare captures at both ends and inspect offload settings before blaming the network.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, **Performance** chapter. It helps distinguish false warnings caused by capture placement from real checksum errors using Wireshark, `tcpdump`, and `ethtool` for evidence-based diagnosis.

## Objectives

After this lesson, you will be able to:

- Explain which data IPv4, TCP, and UDP checksums protect.
- Distinguish TX checksum offload from RX checksum offload.
- Explain why captures on a sending host may show incomplete checksums.
- Distinguish checksum offload from TSO, GSO, GRO, and LRO.
- Tell the difference between bad checksum, unverified checksum, and truncated captures.
- Compare captures at the sender, receiver, and TAP/SPAN points to isolate faults.
- Check offload status using operating system tools.
- Run controlled tests without confusing disabling analyzer validation with fixing packets.

## 1. What Is a Checksum For?

A checksum is a value calculated over a region of data so the receiver can detect certain bit errors. TCP and UDP use checksums to check both header and payload; their checksums also include certain fields from the IP header called the **pseudo-header**.

Checksums help detect transmission errors, but they are not a cryptographic authentication mechanism. A packet with a valid checksum can still come from a spoofed source or carry attacker-crafted content.

### IPv4 Header Checksum

IPv4 includes a Header Checksum field computed solely over the IPv4 header. Routers decrement TTL when forwarding packets and must update the IPv4 header checksum accordingly.

The IPv4 header checksum does not cover the TCP/UDP payload. Thus, a valid IPv4 header checksum does not prove the inner TCP/UDP segment is valid.

### IPv6 Has No Header Checksum

IPv6 omits a header checksum from its base header. Upper-layer protocols like TCP and UDP still carry checksums under their own rules. This avoids forcing IPv6 routers to recompute a header checksum at every hop when Hop Limit changes.

### TCP Checksum

The TCP checksum covers:

- The TCP header.
- The TCP payload.
- A pseudo-header derived from the IP layer, containing source address, destination address, protocol number, and TCP segment length as defined by the IP version.

The pseudo-header helps detect certain misrouted segments delivered to the wrong address or protocol. TCP checksums are always used; there is no option to disable TCP checksums like UDP checksum 0 in IPv4.

### UDP Checksum

The UDP checksum covers the UDP header, UDP payload, and pseudo-header.

- For **IPv4**, the UDP checksum can be omitted. A checksum field of 0 indicates the sender did not provide a UDP checksum.
- For **IPv6**, the UDP checksum is normally mandatory. Narrow standardized exceptions exist for specific tunnel types; do not treat a 0 checksum as valid for general UDP/IPv6 traffic.

When analyzing packets, always check the IP version before concluding a 0 UDP checksum is an error.

## 2. How Is a Checksum Calculated?

TCP, UDP, and IPv4 header checksums use one's-complement addition over 16-bit words, followed by taking the one's complement of the sum. If the data length is an odd number of bytes, the final byte is padded with a zero byte for calculation.

Conceptually, the process is:

1. Prepare the data region to cover.
2. Zero out the checksum field when computing a new checksum.
3. For TCP/UDP, prepend the corresponding pseudo-header.
4. Split data into 16-bit words in network byte order.
5. Add using one's-complement arithmetic, wrapping carries back around.
6. Take the one's complement of the sum and write it into the checksum field.

The receiver runs the corresponding verification. Specific details depend on the protocol and IP version.

An important point when NAT rewrites IP addresses or ports: the TCP/UDP pseudo-header changes too. The NAT device must update the TCP/UDP checksum accordingly, in addition to the IPv4 header checksum if the IPv4 header changed.

## 3. What Is Checksum Offload?

**Checksum offload** lets the NIC perform part of checksum work instead of the CPU. The OS prepares the packet and metadata, and the NIC computes or verifies checksums during send/receive.

### TX Checksum Offload

When TX checksum offload is enabled, the kernel can hand packets to the NIC with the checksum field not yet filled with its final value. The kernel provides metadata indicating the offset where the NIC should compute the checksum and how to handle the pseudo-header.

The NIC computes the checksum after receiving the packet from the driver and before transmitting it onto the wire. Therefore, a packet capture taken before that step may observe an incomplete checksum field.

This is a common reason Wireshark on a sending host flags outbound packets as checksum bad even though packets on the wire carry valid checksums.

### RX Checksum Offload

With RX checksum offload, the NIC can verify incoming packet checksums and write the result status into descriptors or metadata for the driver/kernel. The checksum bytes in the packet usually remain intact; the NIC reports the check outcome so the OS can process packets more efficiently.

RX offload is not the most common cause of false checksum warnings on outbound packets. However, capture placement, drivers, virtual NICs, and how the OS exposes checksum state can affect what an analyzer sees. Never guess solely from offload feature names; check actual captures at each point.

## 4. Why Can a Capture on the Sending Host Report Bad Checksums?

Host captures are typically tapped inside the kernel/driver packet processing path. For outbound packets, capture can occur before the NIC computes the checksum.

~~~text
Application
   |
   v
TCP/IP stack in kernel
   |
   +---- Packet capture hook
   |       |
   |       +---- Capture sees incomplete checksum
   |
   v
Driver / NIC
   |
   +---- NIC computes TCP/UDP checksum (TX offload)
   |
   v
Valid packet transmitted onto the network
~~~

For example, an application sends a TCP segment. The kernel builds the packet and marks the checksum to be computed by the NIC. Wireshark capturing on the host before the NIC processes it reads the temporary checksum field and displays a warning.

Once the NIC finishes computing it, the packet on the wire has a valid checksum. If you also capture on the receiving host or via an external TAP/SPAN and checksums there are valid, the sender-side warning is most likely a TX offload artifact.

### Why Does Packet Capture See Packets Before the NIC Finishes?

A packet capture observes data at a point in the processing pipeline, not necessarily a verbatim copy of frames leaving the physical port. Depending on OS, driver, NIC, virtual switch, and capture mechanism, the observation hook can sit before or after certain offload steps.

Thus, there is no universal rule that every host capture shows incomplete checksums. Identify the capture point and verify against an independent point.

## 5. Distinguishing Checksum Offload from TSO, GSO, GRO, and LRO

Offload features are often enabled together, but they perform distinct jobs.

| Feature | Direction | Function |
|---|---|---|
| TX checksum offload | Send | NIC computes checksums for packets/segments |
| RX checksum offload | Receive | NIC verifies checksums and reports status |
| TSO (TCP Segmentation Offload) | Send | NIC splits a large TCP buffer into compliant segments |
| GSO (Generic Segmentation Offload) | Send | Kernel keeps a large packet and segments at an appropriate layer, optionally assisted by NIC |
| GRO (Generic Receive Offload) | Receive | Kernel merges compatible received packets into a larger buffer |
| LRO (Large Receive Offload) | Receive | NIC/driver coalesces multiple TCP packets into a larger unit |

### TSO and GSO

With TSO, the host can pass a large TCP buffer to the NIC. The NIC splits it into multiple TCP segments, updating sequence numbers, lengths, and checksums for each segment.

A capture before the NIC may see a packet larger than normal MTU. That can be a pre-segmentation super-packet, not a giant Ethernet frame actually put on the wire.

GSO is the more general kernel segmentation mechanism. Segmentation can happen in the kernel or be pushed down to the NIC depending on hardware capabilities.

### GRO and LRO

GRO/LRO merge compatible received packets to reduce per-packet handling. Captures at certain points inside the host may see data units larger than the physical frames that traversed the network.

This can make packet boundaries in a capture differ from wire boundaries. It does not mean the application received a corrupted byte stream.

### Why Separate These Concepts?

- Checksum offload deals with calculating/verifying checksums.
- TSO/GSO deal with splitting packets on transmit.
- GRO/LRO deal with merging packets on receive.

If a capture shows abnormally large packets, check TSO/GSO/GRO/LRO. If an analyzer flags invalid checksums on outbound packets, check TX checksum offload and capture placement. Multiple offload features can appear alongside one issue, but they should not be lumped together as a single feature.

## 6. Bad, Unverified, and Incomplete Are Not the Same

Analyzers can report several distinct checksum statuses. Exact labels depend on tool version and protocol dissector.

| Status | Typical Meaning | Action |
|---|---|---|
| Good/Valid | Recomputed checksum matches | Packet passed verification at the capture point |
| Bad/Incorrect | Checksum in packet mismatches captured bytes | Check offloads, capture point, and actual wire packet |
| Unverified/Not checked | Analyzer did not verify or lacked info | Do not conclude packet is valid or invalid |
| Incomplete/Truncated | Capture lacks enough bytes to cover full checksum scope | Re-capture with full snaplen |

Tools may record checksum offload metadata differently. Not all tools display identical statuses, so check how your analyzer is configured to validate checksums.

### Truncated Captures

If `tcpdump` uses too small a snaplen, the capture may miss part of the packet. The analyzer cannot check the checksum across the full payload. This differs from a full packet carrying an invalid checksum.

When investigating, capture with full snaplen—such as `-s 0` in `tcpdump`—and verify packets are not truncated.

## 7. When Is a Bad Checksum a Real Fault?

Never ignore all checksum warnings. A warning is significant if an independent capture at the receiver or along the wire also shows bad checksums.

Possible causes include:

- Application or raw-socket code constructing TCP/UDP/IP headers incorrectly.
- Pseudo-header using wrong addresses, protocol number, or length.
- UDP/TCP length mismatching actual data.
- Checksum calculation code mishandling byte order or odd trailing byte.
- Buggy NIC, firmware, or driver.
- NAT/ALG rewriting addresses or ports while miscalculating checksums.
- An intermediate device altering packets unexpectedly.
- Wire corruption or memory overwrite prior to transmission.

### Signs Pointing to a TX Offload Artifact

- Warnings appear primarily on outbound packets at the sending host.
- Receiver or TAP/SPAN captures show valid checksums.
- Warnings disappear when disabling TX checksum offload in a controlled test.
- Packets are accepted normally by the TCP peer with no corresponding transmission error symptoms.

### Signs Requiring Investigation of a Real Fault

- Off-host or receiver captures also confirm invalid checksums.
- Packets are dropped, UDP datagrams fail to reach the application, or TCP retransmissions spike unusually.
- Errors happen only on a specific NIC/driver or path.
- Failures began after changing NAT, firewall, tunnel, firmware, or packet-building code.
- Invalid checksums repeat consistently for the same packet type and conditions.

A receiver-side capture must also be interpreted in light of hook placement and the receiving NIC's offload state. For the most independent evidence, use a network TAP or properly configured switch SPAN and compare against both endpoints.

## 8. Step-by-Step Diagnostic Workflow

### Step 1: Identify Packet and Direction

Record:

- TCP or UDP.
- IPv4 or IPv6.
- Source and destination addresses/ports.
- Outbound or inbound relative to the capture host.
- Checksum field value and analyzer status.
- Whether the packet has its complete payload in the capture file.

Do not conclude solely from "bad checksum" in the packet list. Expand packet details to see which checksum field is flagged.

### Step 2: Check Checksum Validation Settings

In Wireshark, inspect TCP/UDP/IP protocol Preferences and checksum validation options if provided by your version. If validation is disabled, status may show as unverified; if enabled, the analyzer recomputes checksums from captured bytes.

Disabling validation changes only what the analyzer checks and displays. It does not fix packets, change NIC offloads, or prove checksums are valid.

### Step 3: Capture the Same Flow on Both Sides

Capture at both sender and receiver over the same time window. If possible, add an independent capture via a TAP or switch SPAN.

Compare:

1. Outbound packet at sender.
2. Packet appearing on the wire.
3. Inbound packet at receiver.
4. Checksum status at each point.

If the sender capture reports bad while TAP/receiver captures report good, TX offload is a strong hypothesis. If packets remain bad in off-host captures, investigate real checksum bugs or middlebox issues.

### Step 4: Inspect Offload Status on Linux

Use `ethtool` to view interface features:

~~~bash
sudo ethtool -k eth0
~~~

Look for entries such as:

- `tx-checksumming`
- `rx-checksumming`
- `tx-checksum-ip-generic`
- `tx-checksum-ipv4`
- `tx-checksum-ipv6`
- `tcp-segmentation-offload`
- `generic-segmentation-offload`
- `generic-receive-offload`
- `large-receive-offload`

Exact names and support depend on driver/NIC. Some entries may be `fixed` or unchangeable.

You can also inspect NIC statistics:

~~~bash
sudo ethtool -S eth0
~~~

Counter names are device-specific. Look for error, drop, checksum, or queue counters if provided by the driver.

### Step 5: Run a Controlled TX Offload Test

In a lab or approved maintenance window, temporarily disable TX checksum offload to compare captures:

~~~bash
sudo ethtool -K eth0 tx off
~~~

After testing, restore the exact initial state. If initially enabled:

~~~bash
sudo ethtool -K eth0 tx on
~~~

Save `ethtool -k eth0` output before making changes. Never assume all features are enabled by default or can be re-enabled with the same command. Some drivers use distinct feature names or dependencies between offloads.

If warnings disappear with TX offload disabled and an independent capture already proved wire packets were valid, that supports the false-warning hypothesis. Disabling offloads is not a default production fix because it can increase CPU usage and reduce throughput.

### Step 6: Inspect Captures with tcpdump

Capture complete TCP/UDP packets:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w transport-checksum.pcap 'tcp or udp'
~~~

Read the file without asking `tcpdump` to validate checksums:

~~~bash
tcpdump -K -nn -r transport-checksum.pcap
~~~

The `-K` option tells `tcpdump` to skip checksum verification when reading/displaying. It alters only `tcpdump`'s check, not captured packets or actual checksums. Use it to avoid misreading pre-NIC captures, while still verifying with an independent capture.

### Step 7: Check Windows and Virtual NICs

On Windows, list relevant adapter properties:

~~~powershell
Get-NetAdapterAdvancedProperty -Name "Ethernet" |
  Where-Object { $_.DisplayName -match "Checksum|Offload" }
~~~

Property names and values vary by NIC vendor, driver, and Windows version. Check adapter documentation or the Advanced tab in network adapter properties before changing anything. Do not assume one generic PowerShell command disables every checksum offload on every adapter.

In virtual machines, offloads can occur at the guest virtual NIC, virtual switch, hypervisor, or physical host NIC. Captures inside a guest can differ from host or switch captures. Always record which layer was captured.

### Step 8: If Checksums Are Still Invalid on the Wire

Check in order:

1. Verify checksum fields using an independent analyzer on a full packet capture.
2. Check pseudo-header, IP addresses, protocol, and length if an application builds raw packets.
3. Check whether NAT/ALG rewrites IPs/ports and updates checksums properly.
4. Compare packets before and after firewalls, load balancers, or tunnels.
5. Inspect drivers, firmware, NIC counters, and interface errors.
6. Check raw-socket code, memory corruption, and buffer lengths.
7. Reproduce with a minimal application or a different NIC/driver in a lab.

Never disable checksum validation on the receiver to hide real errors. The TCP/UDP stack must reject invalid packets per protocol rules.

## 9. Scenario Walkthroughs

### Scenario A: Wireshark on Sender Reports TCP Checksum Bad

A client capture shows every outbound TCP segment with a bad checksum. The server receives data normally.

How to check:

- Capture the same flow at the server or a TAP.
- Verify packets at the independent point have valid checksums.
- Check TX checksum offload on the client NIC.
- If independent points confirm good checksums, document the sender warning as a pre-NIC capture artifact.

### Scenario B: Both Sender and Receiver Report Checksum Bad

Captures at both endpoints show checksum mismatches. The server sees retransmissions or the application never receives packets.

How to check:

- Verify capture files are not truncated.
- Use a TAP/SPAN to confirm exact bytes on the wire.
- Check packet-building code, NAT/ALG, and middleboxes.
- Inspect NIC/driver counters and test an alternate path.

This requires investigating a real fault; do not ignore the warning.

### Scenario C: Only UDP/IPv4 Checksum Equals 0

If the packet is UDP/IPv4 and the checksum field is 0, that may be a valid sender choice because UDP checksums are optional in IPv4. For standard UDP/IPv6, a 0 checksum is disallowed except under narrow standardized exceptions.

Check the IP version and tunnel type before drawing conclusions.

### Scenario D: Capture Shows Unusually Large TCP Packets

A host capture displays a TCP packet whose payload exceeds interface MTU. The host capture may be seeing a super-packet before TSO/GSO segmentation. An off-host capture may show multiple smaller segments.

This is packet segmentation offload, not necessarily a checksum error. Check TSO/GSO and capture placement.

## 10. Common Interpretation Mistakes

- **"Wireshark says checksum bad, so the packet is definitely corrupted on the wire."** False. Outbound captures can occur before the NIC completes TX checksum offload.
- **"Disabling checksum validation in Wireshark fixes checksums."** False. It only stops checking or displaying warnings.
- **"Checksum offload and TSO are the same feature."** False. One computes/verifies checksums; the other segments TCP data.
- **"RX checksum offload always modifies the checksum field."** False. Typically the NIC reports check status via metadata; packet bytes are not necessarily modified.
- **"IPv6 has an IPv6 header checksum."** False. The IPv6 base header has no checksum field.
- **"A UDP checksum of 0 is always an error."** False. UDP/IPv4 can use 0 to mean no checksum; UDP/IPv6 normally requires a checksum.
- **"A valid checksum means the packet is authentic/safe."** False. Checksums are neither authentication nor encryption.
- **"`tcpdump -K` makes packets valid."** False. That flag only skips checksum verification inside `tcpdump`.
- **"Packets larger than MTU in a capture definitely traversed the wire."** False. TSO/GSO can expose pre-segmentation super-packets in host captures.
- **"Any checksum warning can be ignored without checking."** False. Verify against independent captures and offload state before concluding.

## 11. Self-Check

**Q1:** Why can outbound packets be flagged as TCP checksum bad by Wireshark on the sender even though the server receives data normally?

**Answer:** The capture may intercept packets before the NIC. The kernel marks checksums for TX offload computation, and the NIC fills in the final value only before transmitting onto the network.

**Q2:** Captures at a TAP/SPAN and the receiver both show valid checksums, while the sender capture reports bad. Which hypothesis fits best?

**Answer:** A false warning caused by capturing prior to TX checksum offload is the strongest hypothesis. Still record driver details and capture location to confirm.

**Q3:** How does TX checksum offload differ from RX checksum offload?

**Answer:** TX offload lets the NIC compute checksums before transmitting; RX offload lets the NIC verify checksums upon receipt and report status to the driver/kernel.

**Q4:** Are TSO/GSO forms of checksum offload?

**Answer:** No. TSO/GSO split large TCP buffers into segments; checksum offload computes or verifies checksums. Both can operate together.

**Q5:** Is a UDP/IPv4 checksum of 0 always an error?

**Answer:** No. IPv4 permits omitting the UDP checksum by setting the field to 0. UDP/IPv6 normally requires a checksum, aside from narrow standardized exceptions.

**Q6:** Why shouldn't disabling TX checksum offload be a default solution?

**Answer:** It can increase CPU load and reduce performance. First verify whether warnings are just artifacts; if wire packets are genuinely wrong, find and fix the root cause.

## Key Takeaways

TCP/UDP checksums protect headers and payloads along with the pseudo-header; IPv4 also has its own header checksum, whereas IPv6 has no base-header checksum. TX checksum offload lets the NIC compute checksums after the capture point in some pipelines, causing Wireshark on the sender to report false errors. RX offload typically reports check status to the kernel. TSO/GSO and GRO/LRO affect segmentation/coalescing, not checksum offload. Identify the capture point, check snaplen and checksum validation settings, compare sender against receiver or TAP/SPAN, and then determine whether it is an artifact or a real fault. Only toggle offloads in controlled environments, saving initial config and restoring afterward; never suppress warnings to mask broken wire packets.
