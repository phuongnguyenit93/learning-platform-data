# Evaluating the Impact of Checksum Offload, TSO, GSO, and GRO on Packet Captures

When capturing with `tcpdump` on a Linux server, you see hundreds of outbound TCP packets reporting `cksum incorrect` and several packets exceeding 60 KiB despite an interface MTU of 1500. Is a switch forwarding misconfigured jumbo frames, is the NIC broken, or are TCP packets being corrupted in transit? **Not yet clear.** Host-based packet captures often observe data **before or after kernel/NIC optimization steps**. Outbound, checksums may not yet be computed by the NIC; TCP Segmentation Offload (TSO) or Generic Segmentation Offload (GSO) can leave a record of one **large logical packet** before it splits into multiple wire segments. Inbound, Generic Receive Offload (GRO) can coalesce multiple packets before the capture hook sees them.

This lesson belongs to the **Packet Capture** chapter of the `NETWORK_TROUBLESHOOTING` module. Its goal is to separate **wire reality** from **capture-point packet representation**, then correlate DNS, IP, routing, TCP, TLS, HTTP, UDP/QUIC, NIC counters, and logs to diagnose root causes. Never disable offload or change MTU just to make Wireshark look clean without evidence and change approval.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain **checksum offload**, **TSO**, **GSO**, and **GRO**, identifying whether each acts on **transmit (TX)** or **receive (RX)**.
- Distinguish **TCP segmentation**, **IP fragmentation**, **Ethernet jumbo frames**, and **GSO/GRO super-packets** in traces.
- Read TCP/UDP checksums, IP lengths, TCP payloads, SYN MSS, and TCP sequence numbers without mistaking false offload warnings for wire corruption.
- Pick capture points across host, veth, bridge, tunnel, physical NIC, switch SPAN/TAP, or peer, and explain why traces differ.
- Use **read-only** `ethtool -k`, `ethtool -S`, `ip`, `ss`, `tcpdump`, and Wireshark analysis features to gather evidence without modifying production settings.
- Compare two capture points sharing flow/4-tuple and timestamps while accounting for NAT, proxies, TLS, IPv4/IPv6, and UDP/QUIC.
- Report findings with explicit certainty levels, knowing when to genuinely investigate NIC checksum errors, packet loss, PMTU, TCP retransmissions, or the application itself.

## 2. A Packet Capture Is Not Necessarily a Frame-by-Frame Wire Snapshot

Analysts often assume packets in `tcpdump` map **one-to-one** to frames on the cable. This holds **only at certain capture points and implementations**. On a Linux host, software may observe packets **before the NIC populates checksums or segments payloads**, or after inbound coalescing.

~~~mermaid
flowchart LR
    A["Application<br/>send()/write()"] --> B["TCP/UDP stack<br/>buffer, MSS/PMTU"]
    B --> C["TX packet object<br/>skb/GSO metadata"]
    C --> D["Host capture point<br/>may precede TX offload"]
    D --> E["qdisc/driver/NIC<br/>TSO, TX checksum"]
    E --> F["Wire frames/packets"]
    F --> G["NIC/driver RX<br/>RX checksum"]
    G --> H["GRO/coalescing<br/>per kernel/hook"]
    H --> I["RX capture point<br/>implementation-dependent"]
    I --> J["Receiving TCP/UDP stack<br/>application"]
~~~

This diagram illustrates **possible stages**. Exact ordering across packet taps, hooks, drivers, offloads, bridges, veths, XDP, netfilter, tunnels, and GRO **varies by kernel, NIC, capture tool, and interface location**. Never apply a rigid rule like "TX `tcpdump` is always pre-TSO, RX is always post-GRO" to every system. Verify the **exact capture point** and compare evidence from an independent point.

### 2.1. Types of Capture Points

| Capture Point | What May Be Visible? | Limitations to Document |
| --- | --- | --- |
| **Host TX** on logical/physical interface | Outbound packet possibly carrying **partial checksum** and **GSO/TSO super-packet** | Cannot prove real wire checksum or packet length yet |
| **Host RX** | Freshly received packet or post-stack coalesced packet at hook | Subject to GRO, RX checksum metadata, driver drops |
| **veth / container / pod** | Packet per network namespace and one side of virtualized veth | Need not match post-NAT, tunnel, or physical NIC packets |
| **Bridge / overlay / tunnel** | Inner or outer IP packets, possibly showing both records for one flow | Encapsulation, offload, and duplicate captures distort lengths |
| **Physical NIC / driver hook** | Packet closer to physical interface | Can still precede work offloaded to NIC hardware |
| **Switch SPAN/mirror** | Copy of traffic crossing mirrored ports | Mirror port may oversubscribe/drop; not absolute wire proof |
| **Independent TAP/hardware sensor** | Closer to raw wire, unaffected by endpoint host TX offload | Still bound by device limits, timestamps, buffers, link speed |
| **Peer / server capture** | Record when flow reaches the remote endpoint | Peer may use RX offload, NAT/proxies, and a skewed clock |

**Mandatory question before reading any trace:** "At **which point** was this packet recorded, before or after **which transformations**, and am I looking at a **kernel object**, an **on-wire IP packet**, or an **actual Ethernet frame**?"

### 2.2. One Flow, Two Representations

~~~text
Host TX capture (e.g., with GSO/TSO):
  1 logical record: ~43,800 bytes TCP payload
  TCP checksum may display "incorrect" because incomplete

Independent wire / peer capture pre-RX-GRO:
  30 TCP segments, each carrying up to ~1,460 bytes data
  TCP sequence increments per segment
  Checksum per segment finalized and valid if uncorrupted

Host RX with GRO:
  May show fewer coalesced records than the original 30 wire packets
~~~

This is an **illustrative model**, not a promise that 43,800 bytes always yields exactly 30 frames: TCP options change per-packet payload length, and PMTU, segmentation size, congestion control, and NIC features vary. **Counting records on a host** does not equal **counting wire frames**.

## 3. Checksums: Header Values and Offload State

### 3.1. What Does Each Checksum Protect?

For IPv4/TCP/UDP:

- **IPv4 header checksum:** covers **the IPv4 header**, not TCP payload. IPv6 **has no equivalent IP header checksum**.
- **TCP checksum:** covers TCP header and data plus the **IP pseudo-header** containing relevant addresses, length, and protocol.
- **UDP checksum:** covers UDP header and data plus IP pseudo-header per IP version and protocol rules.
- **Ethernet FCS/CRC:** Layer 2 trailer on the wire frame, **not the TCP checksum**; most host capture points omit FCS from PCAPs.

| Type | IPv4 | IPv6 | Common Misconception |
| --- | --- | --- | --- |
| IP header checksum | Present | **None** | "Bad IPv6 header checksum" is not an IPv4-style check |
| TCP checksum | Present, using IPv4 pseudo-header | Present, using IPv6 pseudo-header | Incomplete value at TX host does not prove wire error |
| UDP checksum | Normally present; **0** can signal checksum disabled in IPv4 UDP | Normally **mandatory**; zero-checksum allowed only in special tunnel/protocol standards | Never assume zero UDP checksum is normal for general IPv6 flows |
| L2 FCS/CRC | Depends on Ethernet/link | Depends on Ethernet/link | IP/TCP host captures cannot verify wire FCS by themselves |

Valid checksums do not prove application payloads are valid or processed by the peer. A valid TCP checksum does not guarantee HTTP 200; TLS performs its own integrity checks, and TLS cert/handshake failures should not be blamed on checksum offload without evidence.

### 3.2. How TX Checksum Offload Works

With TX checksum offload enabled, the kernel may defer final TCP/UDP checksum computation to the NIC **after** the capture hook reads the header. In host memory, the checksum field may hold:

- An intermediate/`CHECKSUM_PARTIAL` value meant for hardware completion.
- Zero or a value differing from the final wire checksum depending on protocol/driver.
- A field that analyzers assuming finalized wire packets flag as **`bad` / `incorrect`**.

~~~mermaid
sequenceDiagram
    participant APP as TCP application / kernel
    participant CAP as Host TX capture
    participant NIC as NIC TX checksum offload
    participant PEER as Remote receiver
    APP->>CAP: Header + payload; checksum may be partial
    Note over CAP: Recomputes over visible bytes → may flag incorrect
    CAP->>NIC: Logical packet + offload metadata
    NIC->>PEER: Wire packet with finalized checksum
    Note over PEER: Peer verifies wire checksum per protocol
~~~

**Significance:** checksum warnings on a **TX host** are a **prompt to check offload first**, not proof of broken hardware. Conversely, if an **independent post-TX-offload capture** repeatedly shows genuinely bad checksums **while the peer/NIC logs input errors**, investigate a real fault instead of waving everything away as offload.

### 3.3. RX Checksum Offload Differs from TX Checksum Offload

On receive, the NIC can validate checksums and pass status metadata to the kernel to save CPU. Bad packets may be filtered/dropped before reaching certain capture hooks, or captures may observe packets marked by kernel/driver metadata. Therefore:

- **RX offload does not mean the NIC rewrites TCP checksums on the wire.**
- A capture **without** bad packets does not prove bad wire packets never arrived—they may drop before the capture hook.
- A capture **showing** bad packets on the host does not by itself distinguish wire corruption from metadata representation; verify vantage point and corroborate.
- NIC `rx_errors` and driver `rx_crc_errors` or `rx_csum_errors` (if exposed) help, though counter names and increments depend on driver, protocol, and hardware.

## 4. Classic Case: `tcpdump` Reports `checksum incorrect` on the Sender

**Hypothetical** example:

~~~text
10:00:00.100001 IP 10.20.1.15.52346 > 10.60.2.30.443:
  Flags [P.], seq 1001:2461, ack 5001, length 1460,
  cksum 0x1a2b (incorrect -> 0x7f8e)
~~~

Output like this appears when capturing on the **sending host itself** with TX checksum offload enabled. Printing `incorrect -> ...` shows the tool **recomputed** the checksum against captured bytes and saw a mismatch; it **cannot see what hardware will write next**.

### Verification Workflow

1. Confirm the capture came from **host TX**, noting interface, namespace, and direction.
2. Run **read-only** `ethtool -k <interface>` to check `tx-checksumming` and related flags.
3. Record packet identity: IPv4/IPv6, TCP/UDP, source/destination IP:port, TCP seq/ack, or payload ID.
4. Compare with a **peer or TAP/SPAN capture** located downstream of TX checksum completion, if authorized.
5. Inspect **retransmissions, ACKs, peer `tcpdump`, error counters**, and application outcome. If the peer receives packets cleanly, ACKs advance, and no remote checksum errors appear, "false warning due to TX offload" is strongly supported.
6. If the peer genuinely misses packets or logs checksum errors, check independent captures at valid hooks alongside NIC/driver bugs, corruption, tunneling/fragmentation, or mismatched flows/clocks.

**Without permission to capture on the peer**, a sound conclusion reads: "Checksums in the TX host capture *are likely incomplete due to offload*; insufficient evidence that wire packets are corrupted." That is far more accurate than declaring zero fault with certainty.

### Do Not Treat `tcpdump` Flags as a "Fix"

In some `tcpdump` builds, `-K` tells the tool **not to verify TCP/IP/UDP checksums** during output formatting. That is strictly a **display/analysis preference**: it alters zero packet bytes, proves nothing about wire checksums, and fixes no NIC. If you suppress warnings that way, state it explicitly in reports rather than claiming "checksums fixed."

## 5. TSO — TCP Segmentation Offload (Outbound)

**TSO** allows the TCP stack/driver to hand one large data object to the NIC so hardware splits it into TCP segments matching configured size/MTU/MSS and populates per-packet headers and checksums. The goal is **reducing host CPU segmentation overhead**.

~~~mermaid
flowchart TB
    S["Host TX: one TCP GSO/TSO skb<br/>43,800 B data (example)"] --> N["NIC TSO segmentation<br/>per mss/PMTU/header"]
    N --> P1["Packet 1<br/>TCP seq 1000..."]
    N --> P2["Packet 2<br/>TCP seq advances"]
    N --> P3["Packet 3 ... N<br/>TCP seq advances continuously"]
    P1 --> W["Wire/TAP/peer"]
    P2 --> W
    P3 --> W
~~~

### 5.1. Typical Effects Visible in PCAPs

- TX-host `tcpdump` can display TCP data `length 16384`, `32768`, or over `60000` even when interface MTU is 1500.
- Packet counts in TX-host captures can be **much lower** than wire packet/frame counts.
- One logical record's TCP seq spans a **large byte range**, whereas remote captures show many smaller segments with advancing sequence numbers.
- Checksums appear incomplete because the NIC computes per-segment checksums **after TSO splitting**.
- TSO **never implies** end-to-end PMTU is 64 KiB or that the link runs jumbo frames.

**Remember:** TCP sends a **byte stream**; it does not preserve application `write()` boundaries 1:1 as packets. Writing 50 KiB may be split or coalesced by buffering, congestion control, Nagle, MSS, TSO/GSO, and scheduler timing—never claim "a 50 KiB TLS packet" crossed the wire in one IP datagram.

### 5.2. MSS and Packet Length Example

For IPv4 without IP options, TCP without options, and MTU 1500, standard theoretical TCP MSS is:

\[
\mathrm{MSS} = 1500-20_{\mathrm{IPv4}}-20_{\mathrm{TCP}}=1460\ \mathrm{bytes}.
\]

Mathematically, 43,800 bytes of TCP payload divides into `43800/1460=30` chunks of 1460 bytes. **In practice**, TCP options on data packets, PMTU, GSO size, FIN/PSH, NIC limits, and protocol state alter segmentation. Never substitute arithmetic for a wire capture.

On IPv6 without extension headers, the 40-byte base IPv6 header and 20-byte minimum TCP header yield `1500−40−20=1440` max TCP data at PMTU 1500. **Read actual MSS in SYN** and data packet headers per direction; never apply IPv4 MSS to IPv6.

### 5.3. TSO Is Not IP Fragmentation

| Phenomenon | Unit Split | Performed By | Signature to Look For |
| --- | --- | --- | --- |
| **TCP segmentation** | Byte stream into **TCP segments** | TCP stack / NIC | Segments with distinct TCP sequence ranges |
| **TSO** | TX TCP super-packet into TCP segments at NIC | NIC/driver with offload | TX host shows few large records; wire shows many small segments |
| **IPv4 fragmentation** | **One IP datagram** into multiple IP fragments | Sender or IPv4 router when permitted | IP ID, fragment offset/MF; non-initial fragments may lack TCP header |
| **IPv6 fragmentation** | One IPv6 packet into fragments at **source** (when invoked) | IPv6 source, **not routers** | IPv6 Fragment extension header |
| **Ethernet jumbo frame** | Actual frame carrying IP payload > standard 1500 Ethernet MTU if configured | Link-layer devices | Wire/TAP/switch MTU and validated frame counters |

TSO emits **multiple distinct TCP packets/segments** on the wire, not fragments of one IP datagram. A TX trace with `ip.len` exceeding MTU **proves neither** IP fragmentation nor Ethernet jumbo frames.

## 6. GSO — Generic Segmentation Offload (Outbound)

**GSO** is the kernel's generalized deferred-segmentation mechanism, postponing splitting a large packet object until the latest suitable point. If hardware supports the matching offload, work passes to the NIC; otherwise, the kernel performs **software segmentation** before transmission. TSO can be viewed as hardware TCP segmentation integrated into the GSO pipeline.

### 6.1. How GSO Differs from TSO

- **TSO** specifically denotes **NIC hardware splitting TCP segments**.
- **GSO** is a **generic kernel-layer mechanism** covering broader cases than plain TCP and capable of falling back to software segmentation.
- On some systems, GSO also covers **UDP segmentation/encapsulation** when kernel, driver, socket, and NIC support it; do not assume every UDP/QUIC app uses GSO.
- From a PCAP alone, **one large TX-host record cannot distinguish** hardware TSO from software GSO—you need feature flags, capture hook details, and driver/software context.

### 6.2. Same-Flow Example

~~~text
Input from TCP stack:
  Logical TCP data = 29,200 bytes
  Segmentation size (example) = 1,460 bytes

Case 1 — NIC supports TSO:
  Kernel/driver hands super-packet + metadata to NIC
  NIC emits multiple TCP segments on wire

Case 2 — Device lacks offload support for this packet:
  Kernel GSO splits into matching segments before NIC transmit
  NIC emits already-split packets

Wire result can look similar.
Captures upstream of segmentation can look similar.
~~~

**Diagnostic takeaway:** to learn whether huge packets actually hit the wire or existed only internally, observe **downstream of segmentation** or check supporting telemetry. A pre-GSO/TSO host trace **does not directly measure wire frame counts or sizes**.

## 7. GRO — Generic Receive Offload (Inbound)

**GRO** is a receive-stack mechanism that **coalesces compatible inbound packets** before upper layers spend CPU processing them, commonly optimizing TCP data handling. Depending on kernel/protocol version, similar coalescing exists for UDP and tunnels. **GRO does not rewrite wire history**; the wire itself still carried multiple smaller packets.

~~~mermaid
flowchart LR
    P1["Wire packet 1<br/>seq 1000..2459"] --> RX["NIC/driver RX"]
    P2["Wire packet 2<br/>seq 2460..3919"] --> RX
    P3["Wire packet 3<br/>seq 3920..5379"] --> RX
    RX --> GRO["GRO: may merge<br/>contiguous payloads"]
    GRO --> CAP["Host RX capture at some hooks<br/>1 coalesced record"]
    GRO --> APP["TCP stack / application"]
~~~

### 7.1. What Inferences Does GRO Distort?

| Observed in RX Host Capture | Cautious Interpretation |
| --- | --- |
| TCP data length > MTU | Multiple wire packets likely **coalesced**, not proof of jumbo frames |
| Fewer packets than TX or TAP | Could be GRO, capture loss, NAT/proxy, or capture-point difference |
| Fewer inter-segment timestamps | Coalescing erases **per-packet original wire timing** |
| Fewer individual ACK/data records | Reflects aggregation, ACK pacing, or capture hook—do not infer wire ACK rate directly |
| Peer packets show huge seq spans | Likely RX GRO coalescing, not the sender emitting one giant frame |

GRO **never** "auto-ACKs lost data" or guarantees a retransmission-free connection. A receiver can experience missing/reordered TCP data, emit duplicate ACKs/SACKs, and still coalesce compatible packets. Whether packets merge depends on headers, sequences, checksum status, and stack rules; never assume GRO merges packets arbitrarily.

### 7.2. GRO vs. LRO

**LRO (Large Receive Offload)** also coalesces inbound packets, typically at the NIC/driver level, and can cause forwarding/bridge compatibility issues so many router configs avoid it. **Never label every large RX packet as GRO** without checking feature states and capture hook; and never toggle LRO/GRO on production gateways just to make pcaps "cleaner."

## 8. Summary Comparison of the Four Mechanisms

| Mechanism | Primary Direction | Function | Observable Sign in Host Capture | What It **Does Not Prove** |
| --- | --- | --- | --- | --- |
| **TX checksum offload** | Transmit | NIC/driver finalizes TCP/UDP checksum | `incorrect`/partial checksum upstream of NIC | Corrupt wire checksum |
| **RX checksum offload** | Receive | Hardware verifies checksum, passes metadata | Bad packets may drop pre-capture; status depends on hook | Every wire packet has valid checksum |
| **TSO** | Transmit TCP | NIC splits large logical packet into segments | Huge TCP payload/length on TX host | Wire MTU is jumbo |
| **GSO** | Transmit | Kernel defers/coordinates segmentation (software or hardware) | Large logical packet pre-segmentation on TX host | Hardware TSO definitely ran |
| **GRO** | Receive | Coalesces compatible RX packets to cut overhead | Fewer RX host records, large logical payloads | Sender actually transmitted one huge IP packet |

**Never equate a feature being "enabled" with "applied to every packet."** The OS may fall back to software, protocols/drivers may skip offload on specific packets, and virtualization/tunnels alter paths. `ethtool -k` shows **interface capability/configuration**, which must be corroborated with traces and counters.

## 9. Investigating with `ethtool`: Read Config and Counters Without Changing Anything

On Linux, inspect features of the **actual observed interface**:

~~~bash
# Check MTU, interfaces, and IPs to confirm the right path
ip -br link
ip -br address
ip route get 10.60.2.30

# Read interface feature state (if ethtool is installed)
ethtool -k eth0

# Read NIC/driver stats; counter names vary by driver
ethtool -S eth0

# General link counters; compare deltas across intervals
ip -s link show dev eth0

# TCP socket state/RTT/retrans/MSS if kernel supports
ss -tinp
~~~

`eth0` and `10.60.2.30` are illustrative; use real interfaces and IPs in the exact namespace/VRF. If traffic traverses `veth0`, `br0`, `tun0`, or another tunnel, **`eth0` features do not necessarily dictate packets at a virtual interface hook**.

### 9.1. Common Lines in `ethtool -k`

Hypothetical output may include:

~~~text
rx-checksumming: on
tx-checksumming: on
        tx-checksum-ipv4: on
        tx-checksum-ipv6: on
tcp-segmentation-offload: on
        tx-tcp-segmentation: on
        tx-tcp6-segmentation: on
generic-segmentation-offload: on
generic-receive-offload: on
large-receive-offload: off [fixed]
~~~

**This output is illustrative**; feature names, indentation, and `[fixed]` flags vary by driver, kernel, and `ethtool` version.

- `on`: feature reported enabled—**does not** guarantee every packet uses it.
- `off`: feature disabled; another layer may handle equivalent work.
- `[fixed]`: driver/kernel disallows toggling that flag via this interface—not an error.
- On **bridges/veths/containers**, flags reflect virtualized offloads rather than physical NIC capabilities.

### 9.2. Which Counters Help Distinguish Real Faults?

| Observation | Supporting Evidence | Hasty Conclusion to Avoid |
| --- | --- | --- |
| TX host pcap flags thousands of `TCP checksum incorrect` | `tx-checksumming: on`; peer ACKs data; zero remote checksum errors | Broken NIC |
| Peer or TAP shows repeated bad checksums | NIC RX checksum errors, switch/PHY errors, rising drops/retrans in same window | Blaming offload without checking wire path |
| Host capture shows super-packet > MTU | GSO/TSO on; off-NIC capture shows small segments | Jumbo frames on wire |
| Low RX packet count on host | GRO on; TAP sees many packets; throughput normal | Packet loss |
| `rx_crc_errors`/`rx_errors` rising | Check cable/optic/link, driver, PHY/NIC, matching counters | Blaming TCP checksum; FCS and TCP checksum live at different layers |
| TCP retransmissions rising | `ss -ti`, TCP ACK/SACK, dual-end captures, NIC drops | Automatically blaming MTU or checksum |

**Counters may be cumulative since boot**, per-port, or per-queue, and reset on restarts/driver reloads. Compute **delta counters** over the exact time window and check exact driver definitions. Never take a single snapshot `rx_errors=500` to claim 500 HTTP requests just failed.

### 9.3. Why Avoid `ethtool -K` During Observation?

`ethtool -K` **modifies offload settings**. Disabling `tso`, `gso`, `gro`, `tx`, or `rx` can:

- Spike CPU and alter throughput, latency, jitter, or packet rates.
- Make symptoms vanish from host captures by **changing where/how processing happens**, without fixing the network.
- Affect every flow on the interface, including unrelated production services.
- Introduce **before/after differences** that invalidate root-cause comparison.

In production, **never disable offload just to "clean up checksums"** without formal approval, performance baselines, and rollback. If a controlled test is strictly necessary, run it in a lab or approved canary, logging old/new state, scope, duration, and impact.

## 10. `tcpdump`: Choosing Filters and Recording Metadata Properly

### 10.1. Bounded TCP/443 Capture at the Right Source

~~~bash
# On an authorized Linux client, 150 packets, header-only, full timestamps
sudo tcpdump -i eth0 -nn -tttt -vvv -S -s 160 -c 150 \
  'tcp and host 10.60.2.30 and port 443'

# SYN/SYN-ACK only to inspect advertised MSS in TCP options
sudo tcpdump -i eth0 -nn -tttt -vvv -c 80 \
  'tcp and host 10.60.2.30 and port 443 and (tcp[tcpflags] & tcp-syn != 0)'

# TCP data from exact client to exact server (illustrative filter)
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'src host 10.20.1.15 and dst host 10.60.2.30 and tcp port 443'
~~~

IPs shown are **illustrative** internal examples, not targets to scan. Confirm **right interface, direction, post-NAT source IP, proxy, and client port**. `-S` prints absolute TCP sequence numbers instead of relative ones, helpful across dual captures once both flows are verified matching. `-s 160` limits bytes per packet to minimize payload exposure; with complex options/encapsulation, it may truncate headers.

### 10.2. Capturing IPv4 and IPv6 by Explicit Address Family

~~~bash
# IPv4 TCP packets to example IP
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'ip and tcp and host 10.60.2.30 and port 443'

# IPv6 TCP to documentation address (substitute real IPv6)
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'ip6 and tcp and host 2001:db8:100::20 and port 443'

# Capture ICMPv4/v6 to inspect PMTUD or unreachable errors
sudo tcpdump -i eth0 -nn -tttt -vvv -c 80 'icmp or icmp6'
~~~

`2001:db8::/32` is an IPv6 **documentation prefix**, not a live Internet target. ICMP PTB can originate from an **intermediate router**, so filtering solely by server IP misses critical feedback; inspect the quoted packet to link flows.

### 10.3. Saving a Short Lab PCAP for Comparison

Example strictly for **authorized lab environments** (not a repo task):

~~~bash
# In a private writable lab directory, capped at 100 packets
sudo tcpdump -i eth0 -nn -s 192 -c 100 \
  -w /tmp/tx-capture-lab.pcap \
  'tcp and host 10.60.2.30 and port 443'

# Read generated PCAP without generating traffic
tcpdump -nn -tttt -vvv -S -r /tmp/tx-capture-lab.pcap
~~~

`-w` saves raw captured bytes **without "fixing" packet checksums**. Record **interface, location, offload state, kernel/driver, timestamps, time source, snaplen, capture filter, and libpcap received/dropped counts**. Never share raw PCAPs containing sensitive addresses, payloads, or metadata externally without approval.

### 10.4. Snaplen, Checksum, and Packet Length

Keep these numbers distinct:

| Field | Meaning | Pitfall |
| --- | --- | --- |
| `captured length` / `frame.cap_len` | Bytes **actually saved in pcap** | May be truncated by snaplen |
| `frame length` / `frame.len` | Frame/packet length **reported by capture point** | With host offload, may be a logical object length, not a wire frame |
| `ip.len` (IPv4) / IPv6 payload length | Length encoded in dissected IP header | In super-packets, may not represent a single wire packet |
| `tcp.len` | Dissected TCP payload bytes for that record | May be payload of a **GSO/GRO coalesced object** |
| TCP `MSS` in SYN | Max TCP data **SYN sender is willing to receive** | Not the wire length of a single data packet |

**If snaplen is too short**, Wireshark may skip checksum verification or report missing bytes. That does not mean the packet was truncated on the wire. Genuine checksum investigations require capturing enough bytes to recompute checksums **plus** choosing the right capture point, within data-protection bounds.

## 11. Analyzing with Wireshark Without Creating False Conclusions

In Wireshark, verify:

1. **Capture source/interface** and timing. TX host PCAPs may contain pre-offload data.
2. **Packet details:** IPv4 total length, IPv6 payload length, TCP segment data length, SYN MSS, TCP sequence/ACK, checksum/status.
3. **Expert Info:** checksum, out-of-order, retransmission, and zero-window warnings—check **analysis assumptions** before interpreting.
4. **Conversations / Follow Stream:** match 4-tuples carefully, accounting for NAT/proxies per point.
5. **Display filters** only focus views; they never alter saved bytes.

Useful display filters (syntax may vary slightly by Wireshark version):

~~~text
tcp && tcp.port == 443
ip.addr == 10.60.2.30 && tcp.port == 443
ipv6.addr == 2001:db8:100::20 && tcp.port == 443
tcp.flags.syn == 1
tcp.len > 1460
tcp.analysis.retransmission
tcp.checksum.status
udp.checksum.status
~~~

`tcp.checksum.status` and `udp.checksum.status` reflect the **dissector's checksum evaluation state**, affected by preferences, snaplen, and offload. They **do not independently confirm wire checksum errors**. `tcp.analysis.retransmission` heuristics depend on observed packets, so **capture drops, offload super-packets, and ambiguous timestamps/sequences can distort results**.

### 11.1. Should You Disable Checksum Validation in Wireshark?

Some versions let you toggle TCP/UDP checksum validation preferences. Disabling validation **silences false warnings** on host captures and changes some stream-analysis behavior. However:

- It is a **display/interpretation change**, altering neither packets nor the network.
- If investigating genuine checksum corruption, do not blindly hide validation status; preserve the **raw PCAP** and document your preference state.
- To establish wire checksum behavior, compare captures **downstream of TX offload** alongside RX errors, ACKs, and retransmissions.

### 11.2. TCP Sequence Numbers Link GSO Records to Wire Packets

Suppose a TX super-packet record shows `seq 1000:5380` (4,380 bytes TCP data). A peer capture post-segmentation may show:

~~~text
TX host logical record:
  TCP seq=1000..5379, tcp.len=4380

Peer/wire records (assuming 1,460-byte data segments):
  TCP seq=1000..2459, tcp.len=1460
  TCP seq=2460..3919, tcp.len=1460
  TCP seq=3920..5379, tcp.len=1460

Receiver ACK afterward:
  ack=5380 (received bytes up to 5379, assuming no gap)
~~~

Total payload `1460 × 3 = 4380` matches the logical object's sequence span. This is **consistent with segmentation**, not three fragments of one IP datagram. In practice, SACK/retransmissions, TCP timestamps/options, and NAT/LB complicate matching; never correlate two traces solely by timestamp.

## 12. Transmit vs. Receive: Matrix to Identify Which Offload Caused a Symptom

| Observation | TX Checksum Offload | TSO/GSO | GRO RX | Other Hypotheses |
| --- | --- | --- | --- | --- |
| TX host reports bad TCP checksum, peer still ACKs data | **Highly consistent** | May coexist | Not primary cause on TX | True corruption needs remote corroboration |
| TX host shows `tcp.len` > MTU, peer sees small segments | Partial checksum may coexist | **Highly consistent** | Not needed to explain TX | Path/tunnel MTU, other offload |
| Peer/wire shows many packets, RX host shows one large data record | Not primary | Not RX explanation on receiver | **Highly consistent** | LRO/driver/capture loss |
| Pre-server TAP sees bad checksums, server drops/retrans rise | Unlikely if TAP is truly post-TX-offload | Not an automatic explanation | Must not ignore real fault | NIC/driver/corruption/physical errors |
| One direction loses data behind VPN, ICMP PTB dropped | Insufficient | Can make traces harder to read | Can mask packet counts | **PMTU black hole/ACL** worth checking |
| RX host sees no packets while peer claims sent | Unclear | Unclear | Not default explanation | Routing, filter, NIC drops, capture hook, buffer loss |

**No single "offload fingerprint" fits every NIC.** Corroborate with NIC feature state, independent captures, capture point, TCP sequence progression, and application outcomes for confidence.

## 13. Do Not Confuse Splitting a Super-Packet with TCP Retransmissions

One large TX-host record corresponding to ten small remote records **does not mean the sender retransmitted ten times**. That is **normal segmentation**. To identify genuine retransmissions:

1. Match the exact TCP 4-tuple, accounting for NAT/LB/proxy changes.
2. Check for **repeated TCP sequence ranges** in the same direction rather than counting packets.
3. Cross-check ACK/SACK, send timestamps, and socket/stack telemetry if available.
4. Separate **one original byte range split into multiple segments** from **previously sent bytes sent again**.
5. Inspect capture drop counters: missing packets in a pcap cause Wireshark to mislabel out-of-order/retransmissions.

~~~text
Normal segmentation:
  seq 1000:2460
  seq 2460:3920
  seq 3920:5380
  (non-overlapping byte ranges)

Retransmission (example):
  seq 1000:2460 sent
  ...
  seq 1000:2460 sent again
  (repeated byte range; check ACK/SACK/timestamp context)
~~~

**Offload note:** on a TX host, one logical record spans many sequence bytes; on the peer, each wire segment carries its own range. Wireshark TCP analysis may flag "previous segment not captured," "out of order," or "ACKed unseen segment" when **traces are incomplete or GRO/GSO is active**. Never treat analysis labels as standalone proof of wire packet loss.

## 14. TCP MSS, MTU, and Effects on TLS/HTTP

MSS is advertised in **SYN**:

- Client SYN `MSS=1460` over IPv4/MTU 1500 indicates the **client is willing to receive** up to 1,460 bytes TCP data per segment.
- Server SYN-ACK `MSS=1460` indicates **server's receive limit**.
- Senders must also obey **outbound PMTU**, TCP/IP options, and implementation bounds.
- Gateways may **clamp MSS** in SYN/SYN-ACK; compare MSS before and after the gateway to verify policy enforcement.

**TSO/GSO never override the peer's negotiated MSS.** They change **where and when segmentation occurs** inside the sender; emitted wire packets must still obey protocol and PMTU constraints.

### A Real-World Misdiagnosis

Symptom: TCP SYN/SYN-ACK succeed, yet TLS handshake or large HTTP response times out. Host capture shows `tcp.len=32768`, so an engineer assumes "32 KiB packets exceed MTU 1500 and get dropped by routers" and lowers the server MTU.

What to do instead:

1. Verify whether `tcp.len=32768` is a **TX/GSO host super-packet** by comparing a wire/peer capture.
2. Check whether **real post-segmentation packets** exceed **inner/outer PMTU**.
3. Look for **IPv4 Fragmentation Needed (Type 3 Code 4)** or **ICMPv6 Packet Too Big (Type 2 Code 0)** if MTU is suspected.
4. Check if sender receives PTB, reduces packet size, or shows real TCP retransmissions and receiver ACK/SACKs.
5. Check TLS verification errors and HTTP status/upstream logs to distinguish cert/backend faults from data-path loss.

**On-wire IP packets exceeding MTU** and **host offload super-packets exceeding MTU** are completely different phenomena. Lowering network-wide MTU based solely on a host capture can degrade performance without fixing the application bug.

## 15. UDP, QUIC, and Checksum/Offload

Offload is not limited to TCP:

- NICs support **UDP checksum offload** on TX/RX.
- Some kernels/NICs support **UDP segmentation offload (UDP GSO/USO)** and **UDP GRO** under specific conditions.
- QUIC runs over UDP and **has no TCP MSS**. QUIC implementations manage datagram sizes, packetization, ACKs, and PMTU probing themselves.
- Large UDP datagrams may trigger IPv4 fragmentation or IPv6 source fragmentation—do not confuse that with **UDP GSO**, where the kernel hands off a batch and emits multiple smaller UDP datagrams on the wire.

### 15.1. Checksums in IPv4 and IPv6 UDP

| Case | How to Interpret |
| --- | --- |
| UDP IPv4 checksum `0x0000` | In traditional UDP/IPv4, zero can indicate checksum omitted; check packet/protocol and policy |
| UDP IPv6 checksum `0x0000` | Normally **invalid**, except standardized zero-checksum exemptions for specific tunnels/configs |
| Host TX UDP checksum incorrect | May be partial checksum awaiting NIC, just like TX TCP; do not blame wire corruption automatically |
| Host RX UDP packet > MTU | May be UDP GRO/coalescing or tunnel/capture framing—**not** automatically jumbo frames |
| QUIC connection stalls after idle | Could be NAT/conntrack timeout, QUIC idle, packet loss, or PMTU; checksum offload is rarely the default cause |

**Important:** when analyzing UDP/QUIC flows, **never look up MSS in some other protocol's TCP SYN** to infer UDP limits. Measure UDP datagram length, IPv4/IPv6 packet size, PMTU, and QUIC/application logs. Pre-UDP-GSO captures represent **internal batches of multiple datagrams**; use wire captures or supported metadata to conclude.

### 15.2. When to Suspect Genuine UDP Checksum Errors

Evidence-based approach:

1. Record real flow `src IP:port → dst IP:port`, IP family, and datagram/application ID.
2. Compare host TX capture against a capture **downstream of TX offload**, preferably peer or TAP.
3. Verify wire-packet checksums against UDP/IP pseudo-headers (ensuring full snaplen and no truncated fragments).
4. Inspect UDP receive error counters and NIC driver counters over the exact window; check whether the app received datagrams.
5. Rule out NAT/UDP state expiry, firewalls, ICMP PTB/PMTU, UDP socket buffer overflows, packet loss, and app timeouts.

If only the host TX pcap flags bad checksums while the peer receives valid replies, do not jump to "UDP corruption."

## 16. What Containers, veths, Virtual Switches, and Tunnels Do to Traces

In Kubernetes/VMs, a single flow can be captured across **multiple layers**:

~~~mermaid
flowchart LR
    P["Pod/app<br/>internal veth"] --> H["Host bridge/vSwitch<br/>veth peer"]
    H --> T["Tunnel/VXLAN<br/>inner + outer packet"]
    T --> N["Physical NIC<br/>TSO/GSO/checksum"]
    N --> W["Wire / switch / remote"]
    W --> R["Remote NIC<br/>RX checksum/GRO"]
    R --> Q["Remote host/pod"]
~~~

**Four common traps:**

1. **Two captures on the same host (veth and physical NIC) are not identical records of an unchanged packet:** packets undergo NAT/SNAT/DNAT, encapsulation, TTL/hop-limit updates, checksum changes, or segmentation.
2. **Inner and outer lengths differ:** VPN/VXLAN/Geneve/IPsec add overhead; tunnel interfaces see long inner TCP payloads while underlays see outer UDP packets. Never treat every outer UDP packet as QUIC.
3. **GSO/GRO on veth and bridge:** virtual interfaces exchange **large GSO skbs** without enforcing a physical Ethernet MTU right at that boundary.
4. **Capturing with `-i any`:** on Linux, cooked capture alters link-layer headers and can observe the same packet at multiple interfaces/hooks. Never count raw capture lines as wire packet counts.

A load balancer or reverse proxy can **terminate TCP/TLS** and open a **second TCP connection** to the backend. Seeing totally different seq/ACK, MSS, and packet counts across a proxy normally indicates **two independent TCP flows**, not TSO/GRO rewriting one end-to-end stream's sequence numbers.

### NAT and Checksums

When NAT rewrites IPs/ports, IP/TCP/UDP checksums must be updated or recomputed per the pseudo-header. Captures **before and after NAT** at different hooks can see intermediate checksum values. Therefore:

- Match **original/reply tuples** and private→public mappings when comparing ends.
- Never compare raw checksums across NAT as if headers stayed identical.
- If post-NAT wire checksums are genuinely invalid in an independent capture, investigate NAT/driver/encapsulation rather than looking only at pre-NAT TX host captures.

## 17. Ordered Diagnosis: Bad Checksum, Giant Packet, or Real Packet Loss?

~~~mermaid
flowchart TD
    A["PCAP flags bad checksum / huge packet / retransmission"] --> B["Verify interface, capture point, direction, timing, flow"]
    B --> C{"Primary symptom?"}
    C -->|"Bad checksum on TX host"| D["Check TX checksum offload, peer/wire capture"]
    C -->|"tcp.len > MTU on TX"| E["Check TSO/GSO, wire segmentation, MSS/PMTU"]
    C -->|"Huge packet on RX host"| F["Check GRO/LRO, peer TX, and TAP"]
    C -->|"Lost packets or retrans"| G["Match TCP seq/ACK/SACK, dual captures, counters"]
    D --> H{"Peer/wire gets valid checksums?"}
    H -->|"Yes"| I["Likely TX partial-checksum warning"]
    H -->|"No / unclear"| J["Investigate NIC/driver/corruption, filter/snaplen"]
    E --> K{"Wire packets fit MTU?"}
    K -->|"Yes"| L["GSO/TSO logical view; not wire jumbo"]
    K -->|"No / unclear"| M["Investigate MTU/tunnel/fragmentation/offload path"]
    F --> N["Compare RX counts and sequences with peer capture"]
    G --> O["Check real packet loss, ICMP PTB, routing, NIC errors, app"]
    I --> P["Document evidence and certainty level"]
    J --> P
    L --> P
    M --> P
    N --> P
    O --> P
~~~

### 17.1. Quick Pre-Conclusion Checklist

1. **Real flow:** source/dest IP:port, protocol, IP family, NAT/proxy, route/VRF/namespace, request ID.
2. **Capture point:** TX vs. RX, host/veth/bridge/tunnel/NIC/TAP, pre/post NAT and segmentation.
3. **Offload state:** `ethtool -k` on the **exact interface**, kernel/driver/NIC/VM versions.
4. **Lengths:** frame length/captured length, `ip.len`/IPv6 length, `tcp.len`, SYN MSS, and PMTU.
5. **Checksums:** TCP/UDP/IP header? TX partial? Peer/wire verified? Was `-K` or Wireshark validation altered?
6. **Sequences:** was the same byte range genuinely retransmitted, or were those segments of one logical object?
7. **Counters:** NIC errors, drops, qdisc, TCP retransmits, and capture drops **as time-bounded deltas**.
8. **Application:** real DNS/TCP/TLS/HTTP/QUIC errors; TCP ACK and HTTP 200 do not validate every layer.
9. **Conclusion:** state observed facts, unmeasured gaps, and next verification test; leave production offload/MTU unchanged.

## 18. Observation Lab Without Changing Production Config

### 18.1. Lab Setup

Run on **two VMs/test hosts you manage** with an authorized TCP/HTTPS test service. No unauthorized ports or offload toggling required:

| Component | Lab Example | What to Record |
| --- | --- | --- |
| Client TX | `10.20.1.15`, NIC `eth0` | Kernel/driver, `ethtool -k`, MTU, source port |
| Server RX | `10.60.2.30`, NIC `eth0` | RX/GRO offload, request/ACK outcome |
| Independent wire point (optional) | TAP/SPAN or authorized device capture | Location/SPAN drop risk, timing, snaplen |
| Test app | Authorized HTTPS health/body endpoint | Small payload, non-flooding, TLS verify enabled |
| Clocks | UTC, NTP/chrony/status both ends | Clock offset/uncertainty when comparing timestamps |

### 18.2. Collect Read-Only Baseline

~~~bash
# On respective client/server
date -u '+%Y-%m-%dT%H:%M:%S%z'
ip -br link
ethtool -k eth0
ethtool -S eth0
ip -s link show dev eth0

# If TCP service has active connections, inspect host MSS/PMTU/retrans
ss -tinp
~~~

Save verbatim pre-test output, then **repeat post-test** to compute counter deltas. Never treat `tx-checksumming=on` or `generic-receive-offload=on` as a fault; they are context for trace reading.

### 18.3. Capture on Client and Server

~~~bash
# Client: brief TX interface capture for exact server IP
sudo tcpdump -i eth0 -nn -tttt -vvv -S -s 160 -c 200 \
  'tcp and host 10.60.2.30 and port 443'

# Server: separate terminal/host, capture same flow on receive side
sudo tcpdump -i eth0 -nn -tttt -vvv -S -s 160 -c 200 \
  'tcp and host 10.20.1.15 and port 443'
~~~

Send one or a few authorized lab requests. If the TLS endpoint at `10.60.2.30` holds a certificate for `api.internal.example.test`, call it by hostname with proper SNI and CA trust:

~~~bash
# Lab only with valid endpoint/cert; do not use --insecure
curl --connect-timeout 5 --max-time 15 -v \
  --resolve api.internal.example.test:443:10.60.2.30 \
  https://api.internal.example.test/health
~~~

**Tiny health responses may never trigger a multi-segment super-packet**, so seeing no TSO/GSO activity does not mean those features are off. With an authorized larger-body lab endpoint, a moderate response reveals segmentation; **never run high-volume traffic generators against production**.

### 18.4. Recording Results Without Guesswork

| Observation | TX Host | Wire / Peer | Appropriate Conclusion |
| --- | --- | --- | --- |
| `TCP checksum incorrect` | Present | Peer gets valid checksums/ACKs | **Consistent with TX checksum offload**; not proof of corruption |
| 29,200 B TCP data record | Present | Multiple small segments with contiguous seq | **Consistent with TSO/GSO**; not proof of jumbo frames |
| Large RX host record, wire shows many packets | — | RX coalesced packets | **Consistent with GRO/LRO**; check feature state |
| Receiver checksum errors climb, packets rejected | Present/absent | Independent wire capture also shows errors | Suspect **genuine checksum corruption**; investigate NIC/driver/path |
| TCP retransmits after blocked ICMP PTB | TX host shows repeated seq | Router/PTB counters match | Prioritize **PMTU/ACL**, do not blame offload by default |

## 19. Simulated Trace-Reading Exercise

Assume an IPv4 TCP flow with 1,460-byte base MSS, byte-indexed TCP sequences, and no NAT/proxy modifying the flow. Data is **synthetic for analysis training**, not a capture from a live system.

~~~text
Client NIC eth0: MTU 1500
ethtool -k: tx-checksumming on, tso on, gso on
Server NIC: rx-checksumming on, gro on

CLIENT HOST TX CAPTURE
  T=10.000  TCP seq 1000:5380, tcp.len=4380, checksum incorrect

TAP/WIRE CAPTURE
  T=10.001  TCP seq 1000:2460, tcp.len=1460, checksum valid
  T=10.002  TCP seq 2460:3920, tcp.len=1460, checksum valid
  T=10.003  TCP seq 3920:5380, tcp.len=1460, checksum valid

SERVER HOST RX CAPTURE
  T=10.004  TCP seq 1000:5380, tcp.len=4380 (coalesced)
  T=10.005  TCP ACK 5380

Application: data received, HTTP response success
NIC counters: no increase in checksum/CRC errors during window
~~~

### Questions and Guided Answers

**Q1.** TX capture shows `tcp.len=4380` on Ethernet MTU 1500. Does that prove jumbo frames crossed the wire?

*Answer:* No. The TAP shows **three 1,460-byte segments** on the wire, consistent with TSO/GSO. Host TX saw the logical pre-segmentation representation.

**Q2.** Why did TX host flag `checksum incorrect` while TAP showed `checksum valid`?

*Answer:* Likely TX checksum offload populated the checksum downstream of the host capture hook. The TAP captured post-completion, reinforced by clean peer receipt and ACK.

**Q3.** The receiver saw a single 4,380-byte record. Why didn't the server necessarily receive a single 4,380-byte IP packet on the wire?

*Answer:* GRO/LRO can coalesce compatible packets before the RX capture hook; TAP confirms three smaller wire packets.

**Q4.** How much real payload is confirmed across those sequence ranges?

*Answer:* `5380−1000=4380` bytes; `1460×3=4380` bytes. Ranges are non-overlapping, indicating contiguous segmentation rather than retransmission.

**Q5.** If Wireshark counts one TX record and three TAP records, can you report the network "tripled packets"?

*Answer:* No. TSO/GSO splits one super-packet into multiple wire segments; specify unit and capture point.

**Q6.** If in another run the TAP showed genuine bad checksums on many packets, server `rx_csum_errors` climbed, and TCP failed to ACK, should you ignore it because TX offload is on?

*Answer:* No. Evidence at an independent point **downstream of TX offload** plus receiver errors suggests a real fault; inspect NIC/driver/physical path, snaplen, quoted fields, and recent changes.

**Q7.** If the peer trace contains packets 1 and 3 while missing packet 2, can you prove packet 2 dropped on the network?

*Answer:* Not yet. Packet 2 could drop due to capture buffers, filters, or SPAN oversubscription; check capture drops, ACK/SACK, and sender/receiver stats.

**Q8.** Key difference between TSO and GRO in this example?

*Answer:* TSO handles **outbound segmentation**; GRO handles **inbound aggregation**. Both cause host record counts to diverge from wire packet counts, in opposite directions.

**Q9.** Will disabling checksum validation in Wireshark stop packets from getting corrupted on the network?

*Answer:* No. That changes only display/analysis preferences, not NICs, kernels, or wire bytes.

**Q10.** Should a TLS certificate verification failure after TCP establishment be blamed by default on TSO/GRO?

*Answer:* No. Inspect SAN/SNI/chain/CA/clocks/application. Offload shapes packet representations, while TLS identity verification fails for its own reasons once the client receives the cert.

**Q11.** A UDP/QUIC datagram on TX host appears larger than MTU: where do you read MSS from TCP SYN?

*Answer:* **QUIC has no TCP MSS.** Check UDP datagram size, UDP GSO metadata if applicable, IPv4/IPv6 PMTU, checksums, wire/peer captures, QUIC logs, and NAT/timeouts.

**Q12.** Is a `bad` checksum on TX host capture plus rising `rx_crc_errors` on **another peer** enough to link them to the same fault?

*Answer:* Not yet. CRC belongs to Ethernet FCS/link and may occur on another interface, flow, or time; verify clocks, interfaces, delta counters, 4-tuples, and wire/peer captures. TCP checksum and L2 CRC are distinct error classes.

## 20. Six Practical Diagnostic Scenarios

### A. "Every TLS Packet Has a Bad Checksum" on the Sending Client

**Symptom:** TX capture from an HTTPS client app displays thousands of `TCP checksum incorrect`. Web/API responds normally with no extra retransmissions.

**Evidence:** `ethtool -k` confirms TX checksum offload on, server pcap shows valid checksums/ACKs, NIC errors stay flat.

**Interim conclusion:** strongly consistent with **incomplete checksums at TX capture**, no evidence of wire corruption. Do not turn off production TX offload just to silence Wireshark warnings.

### B. Host Shows 64 KiB Packets While Switch MTU Is 1500

**Symptom:** Analyst sees huge `tcp.len` on host and suspects wrong network MTU.

**Evidence:** TSO/GSO on; post-NIC TAP shows small MTU-sized packets; no oversize frame/error counters.

**Conclusion:** host capture sees **pre-segmentation super-packets**. If the app still fails, investigate where real packets drop (ACLs, PMTU, loss) instead of shrinking MTU on every interface.

### C. RX Capture Coalesces Data, Making Timing Look Strange

**Symptom:** Server capture shows one `32 KiB` TCP data packet every few milliseconds while client sent dozens consecutively; throughput is fine.

**Evidence:** GRO or LRO enabled on RX with contiguous sequence ranges; TAP or pre-GRO capture shows multiple packets.

**Interim conclusion:** **receive aggregation** obscures fine-grained timing in host captures. Never quote RX host packet counts as wire packets/sec or infer microsecond jitter without checking capture hook behavior.

### D. Receiver Logs Checksum Errors and Genuine Packet Loss

**Symptom:** Server logs rising RX checksum errors, app timeouts, and retransmissions; independent capture confirms invalid checksums on several packets.

**Evidence to collect:** delta driver counters, link CRC/FCS errors, full-snaplen TAP/wire captures, peer captures, NIC firmware/driver changes, impact per port/source.

**Conclusion:** never dismiss this automatically as a TX capture false positive. Investigate a **real fault** in NIC/driver/physical path/encapsulation while verifying captures and counters match the exact flow.

### E. Large Packets Vanish Behind VPN: Offload or PMTU?

**Symptom:** TCP handshake over VPN works, while large uploads stall. Host TX shows 32 KiB GSO super-packets.

**Accurate analysis:** post-segmentation captures at tunnel ingress and router show 1,500-byte IPv4 DF packets hitting an outer/inner path MTU of 1,450; router emits ICMP Fragmentation Needed, yet a firewall blocks it, causing repeated retransmissions.

**Interim conclusion:** strong evidence for a **PMTUD black hole**, not 32 KiB super-packets hitting the wire whole. TSO/GSO merely obscured host trace reading; fix PMTUD/tunnel MTU and check TCP MSS properly.

### F. Two Traces Before and After Proxy Show Different Sequences and Checksums

**Symptom:** Client→LB shows SYN MSS 1460 and TX `checksum incorrect`; LB→backend shows SYN MSS 1380, different seq, and different remote packet counts.

**Hypothesis:** Proxy/LB **terminates TCP/TLS and opens a new connection**, possibly alongside NAT/MSS clamping and different offload settings on the two hosts.

**Test:** read proxy connection logs/upstream tuples, capture SYNs on both legs, and inspect TLS termination config—never try to line up sequence bytes across **two independent TCP connections** to measure loss.

## 21. Workflow and Report Template

~~~mermaid
flowchart TD
    A["App fails or trace shows weird checksum/length"] --> B["Confirm src/dst/proto, DNS/IP, route, TLS/HTTP symptoms"]
    B --> C["Record TX/RX capture point, host/veth/tunnel/NIC/TAP"]
    C --> D["Read MTU/MSS, offload features, and counters at point"]
    D --> E["Compare checksum/len/seq/ACK across 2 captures and timestamps"]
    E --> F{"Mismatch explained by offload pipeline?"}
    F -->|"Yes"| G["Note false artifact; do not alter config solely for PCAP"]
    F -->|"Unclear"| H["Capture wire/peer; isolate packet loss/PMTU/driver"]
    G --> I["Correlate app outcomes and monitoring"]
    H --> I
    I --> J["Report verified facts, open hypotheses, next steps"]
~~~

### 21.1. Pre-Change Checklist

1. **Real fault description:** TCP/UDP timeouts, TLS verify errors, HTTP statuses, rates, UTC timestamps, and host/site scope.
2. **Real flow:** pre/post-NAT source/dest IP:port, IPv4/IPv6, protocol, route/VRF/netns, proxy/LB/tunnel.
3. **Point of capture:** TX/RX, interface name, physical/virtual, pre/post segmentation and NAT, snaplen, capture drops.
4. **Offload state:** TX/RX checksum, TSO, GSO, GRO, LRO on exact interface; driver/kernel/firmware/VM details.
5. **Checksums:** TCP/UDP/IP headers, source pseudo-header, validation preferences, TX partial vs. peer-corroborated wire errors.
6. **Sizes:** IP total length, TCP payload, SYN MSS, PMTU, tunnel overhead—especially when host packet > MTU.
7. **Data sequencing:** TCP seq/ACK/SACK, true retransmissions vs. segments of one object, app byte counts.
8. **Counters:** NIC RX/TX/CRC/checksum, qdisc drops, retransmissions, and capture drops over time—no undated totals.
9. **Rule out alternatives:** DNS, firewall/NAT state, PMTUD, congestion, TLS/HTTP/backend/QUIC.
10. **Controlled remediation:** change offload/MTU/drivers/policies only when required, with approval, A/B testing, rollback, and end-to-end verification.

### 21.2. Evidence Collection Template

~~~text
Incident ID, UTC time, timezone/offset of each source:
Application / protocol: TCP/TLS/HTTP/UDP/QUIC:
Client and server hostnames, IPv4/IPv6, src/dst IP:port:
Route, VRF, namespace, proxy/LB, NAT mapping, VPN/tunnel:
Real symptoms and baseline: errors, loss, latency, throughput:
Capture points A/B/C (TX/RX, host/bridge/NIC/TAP, interface):
PCAP format, snaplen, filter, drops at each capture point:
Kernel, NIC model/driver/firmware, VM/veth/overlay:
ethtool -k TX/RX checksum, TSO/GSO/GRO/LRO per interface:
Interface/tunnel MTU, PMTU, TCP MSS in SYN each direction:
Suspect packets: frame.len, frame.cap_len, ip.len, tcp.len:
TCP seq/ACK/SACK and application bytes received:
Raw header checksum / validation status in TX and wire/peer captures:
Correlation: TX super-packet → wire segments → RX GRO:
Before/after NIC/qdisc/capture drop/CRC/checksum counters:
ICMP Frag Needed / ICMPv6 PTB if any, return path, quoted flow:
TLS/HTTP/app logs, request ID, packet loss, connection timeout:
Evidenced hypotheses and open hypotheses:
Last point seeing packet, first missing point, observation limits:
Approved change, performance/rollback, post-change verification:
Conclusion with certainty level and sign-off owner:
~~~

### 21.3. Sample Conclusion Defensible Against Dual-Trace Comparison

> **Observation:** On client TX, a record showed `tcp.len=4380` and `checksum incorrect` on an MTU 1500 NIC. `ethtool -k` confirmed TSO/GSO and TX checksum offload enabled. An independent post-NIC capture recorded three `tcp.len=1460` TCP segments with contiguous sequence ranges and valid checksums; the server confirmed full receipt and ACKed the next byte.
>
> **Conclusion:** Evidence strongly matches **GSO/TSO making TX host records larger than wire segments**, while **TX checksums were still incomplete at the capture hook**. This sample yields no evidence of MTU-violating jumbo frames or corrupted checksums on the wire.
>
> **Limitations:** Proof covers only the measured flow and time window; it does not automatically clear other flows, interfaces, or time intervals.
>
> **Next steps:** Leave offload unchanged absent performance/technical justification; continue diagnosing any remaining app failure via sequences/ACKs, NIC counters, PMTU/ICMP, and TLS/HTTP logs at the proper point. Apply controlled changes only after isolating root cause.

## 22. Key Takeaways

**Host packet captures snapshot one stage in a processing pipeline—never automatically frame-by-frame wire copies.** TX checksum offload makes host PCAP checksums look bad even when the NIC sends valid wire checksums. **TSO/GSO** let TX records carry payloads larger than MTU pre-segmentation; **GRO** lets RX hosts observe one large record instead of multiple wire packets. These effects **are not IP fragmentation, do not prove jumbo frames, and cannot establish packet loss**.

Remember the diagnostic sequence: **identify real flow and capture point → inspect offload features/MTU/MSS → separate TCP sequence ranges, checksums, and lengths at TX/RX → compare wire/peer captures and counters → isolate genuine faults in NIC, PMTU, firewall/NAT, TCP/TLS/HTTP/QUIC → conclude with explicit bounds → change configs only with evidence and approval**. Following this order prevents "fixing" benign offload artifacts while missing real network faults.
