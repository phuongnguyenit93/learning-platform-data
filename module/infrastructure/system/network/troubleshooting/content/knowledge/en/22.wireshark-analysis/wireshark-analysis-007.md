# Reading Conversation Statistics, Time Graphs, and Data Rates

An operations team receives a report of "slow network at 10:20". In Wireshark, a TCP conversation has over 8 MB of data, the I/O graph has a large spike, and several packets are labeled `TCP Retransmission`. Can you conclude that the link is congested or dropping packets? **Not yet.** Conversation statistics report **the packets that the capture point observed**; time graphs show **how they are distributed across measurement intervals**; and bandwidth/throughput/goodput are quantities with **different denominators, directions, and protocol layers**. A data spike may be normal load, a bulk transfer, a burst caused by application batching, or a capture/offload artifact. A retransmission label may be affected by packets lost **right at the capture engine**, not necessarily lost on the network.

This lesson belongs to the **Wireshark Analysis** chapter of the `NETWORK_TROUBLESHOOTING` module. In our diagnostic workflow across DNS, IP, routing, TCP, TLS, and HTTP, we need to move from "looking at pcap screenshots" to **reading statistics with context**: who is talking to whom, which direction traffic is flowing, when it starts and how long it lasts, when load changes, whether a transport or application error actually exists, and what evidence is still missing. The methodology must rely on measurements and logs rather than changing network configuration by guesswork.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Use **Statistics → Protocol Hierarchy**, **Endpoints**, and **Conversations** tables to locate relevant flows and distinguish endpoints, conversations, TCP streams, and requests/responses.
- Read **Packets**, **Bytes**, both directions **A → B/B → A**, **Start**, **Duration**, and rate columns if your Wireshark version displays them; identify limits caused by capture filters, display filters, snaplen, and capture drops.
- Build and interpret **Statistics → I/O Graphs** at 100 ms, 1 s, and 10 s windows; distinguish packet rate, byte rate, bit rate, and peak vs. average.
- Use **TCP Stream Graphs** such as Time-Sequence, Throughput, and RTT to correlate data, ACK, SACK, retransmissions, receive window, and application behavior.
- Calculate throughput from bytes and duration, distinguishing **link capacity, captured throughput, TCP goodput, and application useful throughput**, without summing multiple layers by mistake or counting retransmitted bytes as useful data.
- Correlate the Wireshark timeline with DNS/TCP/TLS/HTTP logs using IP:port, `tcp.stream`, request/trace ID, UTC/offset, and capture direction.
- Recognize traps involving **TSO/GSO/GRO, checksum offload, NAT/proxy, IPv4/IPv6, ECMP, and capture loss** before concluding there is a bottleneck.
- Write an incident report containing numbers, units, timestamps, measurement methodology, and confidence levels.

## 2. Four Question Layers When Opening a Capture

Before looking at graphs, verify:

| Question Layer | What Needs Answering | Appropriate Tool/View |
| --- | --- | --- |
| **Scope** | Where was the PCAP taken, during what window, were packets dropped, what filters were used? | Capture metadata, interfaces, file properties, capture options |
| **Who is talking?** | Which IP/port, TCP or UDP, which endpoints account for the traffic? | Protocol Hierarchy, Endpoints, Conversations |
| **When?** | Which flow started first, at what second was the peak rate, are there silent intervals? | Time display, I/O Graphs, Time-Sequence graph |
| **Why is the app slow?** | DNS, SYN/SYN-ACK, TLS, TTFB, TCP retransmissions, ACK/window, or backend? | Packet details, TCP Stream Graphs, Follow Stream, app/proxy logs |

**Read in order**: metadata → protocol overview → specific conversation/stream → time-series graphs → packets and logs by timestamp. Jumping straight to a red packet can create confirmation bias that the red line is the "root cause"; coloring and Expert Info are only **analytical signals that require verification**.

### 2.1. Short Workflow

~~~mermaid
flowchart TD
    A["Receive PCAP + incident description"] --> B["Check capture point, clock, duration, filters, and drops"]
    B --> C["Protocol Hierarchy / Endpoints"]
    C --> D["Conversations → select exact 4-tuple and direction"]
    D --> E["Apply display filter / tcp.stream"]
    E --> F["I/O Graphs across multiple intervals"]
    F --> G["TCP Stream Graphs + TCP seq/ACK + packet timing"]
    G --> H["Correlate request ID, NAT/proxy, TLS/HTTP logs"]
    H --> I["Conclude observations, hypotheses, limitations, next test"]
~~~

## 3. Understand the Data Source Before Trusting Any Number

### 3.1. Capture Filter vs. Display Filter

| Filter Type | Where Applied? | Impact on Statistics |
| --- | --- | --- |
| **Capture filter** (BPF, e.g., `tcp port 443`) | When recording packets from an interface | Non-matching packets **are not in the file** and cannot be recovered with a display filter |
| **Display filter** (Wireshark, e.g., `tcp.port == 443`) | When viewing an already captured file | Packets remain in the file; some statistics/graph windows may compute over **displayed packets** or use their own filter |
| **Graph filter** in I/O Graphs | On each individual graph/timeseries line | Only packets matching that line's filter are counted according to the graph's definition |
| **Selection/Apply as Filter** from Conversations | Usually generates a filter expression for the endpoint/port pair | Must check whether the generated expression has the right IP family, direction, and port |

For example, if a PCAP originally captured only TCP/443: Protocol Hierarchy may **not show DNS queries**, not because the client did not use DNS, but because the capture filter excluded UDP/TCP/53 or DoH took place elsewhere.

**Version note:** in Wireshark, depending on version and statistics dialog, an option like **Limit to display filter** may or may not be present; I/O Graphs typically have a **per-graph display filter**. When taking screenshots of results, explicitly note **whether the current table/graph is limited to the display filter**. Do not assume the packet list filter automatically applies to every dialog.

### 3.2. A File Can Be Missing Packets

An incomplete capture can happen because:

- It started **midway** through a TCP connection or stopped before FIN/RST/response.
- The NIC/driver/kernel capture ring overflowed; `tcpdump` or Wireshark reports **dropped by kernel**.
- A small `snaplen` caused packets to store only part of the headers/payload.
- A switch SPAN/TAP was oversubscribed, mirrored only one direction, or lost packets due to sensor or link saturation.
- Capturing on the wrong interface/network namespace/VRF or bypassing the NAT/proxy path.
- TSO/GSO/GRO caused **one record in the host PCAP not to correspond 1:1 to a wire frame**.

Therefore, **Packets** and **Bytes** counts in Conversations are generally **amounts recorded/interpreted from the file**, not an absolute guarantee of every byte transmitted on the wire. If a capture is unidirectional, bidirectional counters will be skewed; if the capture stops early, `Duration` and average rate are distorted.

### 3.3. Timestamps and Resolution

You must distinguish:

- **Capture timestamp:** the moment a packet was timestamped at the sensor/host; it may be kernel/software or hardware and has error margins.
- **Wall clock UTC/local time:** date/time display format and timezone offset.
- **Relative time:** seconds elapsed since the first packet in the file or Wireshark's reference packet.
- **Delta time:** difference between two packets as computed by Wireshark; when viewing only displayed packets, the delta between two displayed packets can differ from the delta between two consecutive packets **in the file**.
- **Log event time** and **log ingestion time:** two different timestamps across application/proxy/collector pipelines.

Within a single PCAP, taking two timestamps to compute duration does not depend on the displayed timezone as long as they share the same clock axis. When correlating **two PCAPs from two hosts**, you must know the clock offset and uncertainty; a 2 ms difference between two traces **does not prove** a packet took 2 ms in transit if the two clocks differ by ±50 ms.

## 4. Statistics → Protocol Hierarchy: Before Picking a Conversation

Protocol Hierarchy shows the upper- and lower-layer protocols recognized by the dissectors along with related statistics. Numbers may represent **packets/bytes attributed per protocol or level in the tree**—never blindly sum parent and child rows as independent protocols.

An illustrative example:

~~~text
Frame
  Ethernet
    Internet Protocol Version 4
      TCP
        TLS
    Internet Protocol Version 6
      TCP
        TLS
      UDP
        QUIC
    ARP
~~~

**Correct reading:** If TCP and TLS appear on the same packet, summing `TCP bytes + TLS bytes` as total wire traffic **double-counts the same data across layers**. Likewise, the same TCP flow may be decoded as TLS, HTTP/2, or `Data` depending on port, ALPN, keys, and Wireshark version; "not seeing HTTP" does not prove there is no HTTP on an encrypted link.

### 4.1. Questions It Can Answer

1. Is this capture primarily TCP or UDP? Are both IPv4 and IPv6 present?
2. Are DNS, ARP, ICMPv6 ND, ICMP PTB, or ICMP Destination Unreachable present in the file?
3. Are VLAN, tunneling, QUIC, TLS, or HTTP/2 decoded?
4. Is the protocol breakdown in a **filtered capture** representative of overall network traffic?

**Limitation:** Protocol Hierarchy does not immediately tell you which flow suffered loss/timeout. Use it to establish scope, then drill down to Endpoints/Conversations and packets/time.

## 5. Endpoints vs. Conversations

### 5.1. Endpoints: Participating End Hosts

In **Statistics → Endpoints**, Wireshark groups traffic by endpoint at the corresponding layer: Ethernet MAC, IPv4 address, IPv6 address, or TCP/UDP endpoint IP:port, depending on the tab and Wireshark version.

Columns may list address, packets, bytes, and sometimes TX/RX totals per endpoint. **A load balancer IP appearing heavily does not mean a single application user caused the load.** One endpoint can represent thousands of clients behind NAT, or a proxy holding thousands of upstream connections.

### 5.2. Conversations: Relationship Between Two Endpoints

In **Statistics → Conversations**, each row typically represents traffic between **A and B** on a protocol tab, showing A→B and B→A directions, packet/byte counts, start/duration, and sometimes rate. On the TCP/UDP tab, endpoints include IP and port.

A hypothetical example:

~~~text
TCP conversation:
  Address A = 10.20.1.25:54010
  Address B = 10.60.2.30:443
  A → B: 1,200 packets, 2,400,000 frame bytes
  B → A: 4,310 packets, 5,400,000 frame bytes
  Total: 5,510 packets, 7,800,000 frame bytes
  Relative start: 12.000 s
  Duration observed: 40.000 s
~~~

**A is not necessarily the client**, especially when the capture started mid-session, crosses NAT, or Wireshark orders addresses by table logic. Verify **who initiated SYN**, the request, DNS name, TLS SNI, and actual IP/port before labeling directions "upload/download". Column names and A/B ordering can vary by version.

### 5.3. Beware of "Conversation = Application Session"

- One **TCP connection** can carry multiple HTTP/1.1 requests (keep-alive), multiplexed HTTP/2 streams, or a long-lived WebSocket.
- One **HTTP request** can be retried across multiple TCP connections or multiple upstreams/backends.
- UDP has no TCP handshake; a UDP conversation is simply an endpoint/protocol grouping in the packet set, not proof that an application session remains alive.
- If an IP:port pair is **reused over time**, grouping may also require `tcp.stream` or timestamps/SYN to avoid merging two distinct connections.
- A **reverse proxy** creates at least two separate conversations: client↔proxy and proxy↔backend. Do not sum bytes across both hops and call it user-received data: packets may be copies/forwarded layers of the same payload.

## 6. Reading Each Conversations Column in Context

| Column / Value Group | Practical Meaning | Analysis Trap |
| --- | --- | --- |
| `Address A / Address B` | Endpoint pair of the conversation | NAT, LB, IPv6 temporary addresses; A is not guaranteed to be the initiator |
| `Port A / Port B` or IP:port | TCP/UDP endpoint per tab | Do not use source port alone to conclude which side sent the request |
| `Packets A→B / B→A` | Captured/dissected packet count attributed to each direction | Capture drops, capture filters, GRO/TSO make counts differ from wire frames |
| `Bytes A→B / B→A` | Byte count per the file/version's statistic definition | Not automatically TCP app payload or wire bit count |
| `Start` | Timestamp of the conversation's first packet in the capture | If captured mid-session, not the true SYN/creation time |
| `Duration` | Time between earliest and latest observed packet in the conversation | Not equal to TLS handshake time, HTTP request duration, or true TCP connection lifetime |
| `Bits/s / Bytes/s` if present | Rate computed from bytes/time within the statistics scope | Denominator, filtering, and units must be verified; bursts are averaged out |

**On byte counts:** many conversation statistics tables use the capture's frame/packet sizes rather than **TCP payload only**. This may include Ethernet headers, encapsulation, retransmissions, ACK-only packets, and TLS overhead. Check the column details and calculation method in your software version; when TCP payload throughput is needed, compute over `tcp.len`/sequence using an appropriate methodology.

### 6.1. Building Your Own Investigation Table

| Field to Record | Illustrative Example |
| --- | --- |
| Flow identifier | `tcp.stream == 7`, `10.20.1.25:54010 ↔ 10.60.2.30:443` |
| Source point | `client-eth0 TX`, pre-NAT and pre-NIC offload |
| Capture window | `2026-12-08T03:20:00Z–03:21:00Z` |
| Observed flow window | `03:20:12Z–03:20:52Z`; 40 s |
| Direction | A→B client upload, B→A server response **confirmed via SYN/request** |
| Bytes per table | 2,400,000 B and 5,400,000 B |
| Average rate | A→B 0.48 Mb/s; B→A 1.08 Mb/s, **over 40 s** |
| Preliminary conclusion | B→A accounts for more captured bytes, **insufficient to prove congestion** |

## 7. Select the Right Conversation Before Filtering Packets

A standard Wireshark workflow:

1. Open the correct PCAP/PCAPNG, inspect metadata and which packet directions are present.
2. Go to **Statistics → Conversations**, choose **TCP** or **UDP** according to the problem.
3. Sort by **Bytes** to find heavy data transfers; sort by **Packets** if suspecting a packet-rate storm; sort by **Duration/Start** when building a timeline.
4. Pick the right IP:port pair matching app/logs, use **Apply as Filter → Selected** or equivalent in your version.
5. Verify the **generated display filter**; add `tcp.stream == N` after selecting a packet belonging to the TCP connection under study.
6. Inspect SYN/SYN-ACK, TLS handshake, HTTP (if decodable), and closing packets to confirm it is the exact session.
7. Only then open **I/O Graphs** or **TCP Stream Graphs** for the identified flow.

Example display filters:

~~~text
# Select an entire TCP stream by the index Wireshark assigns in the file:
tcp.stream == 7

# IPv4 endpoint pair, regardless of direction:
ip.addr == 10.20.1.25 && ip.addr == 10.60.2.30 && tcp.port == 443

# Client → server direction (verify actual ports):
ip.src == 10.20.1.25 && ip.dst == 10.60.2.30 &&
tcp.srcport == 54010 && tcp.dstport == 443

# Select a UDP stream if the dissector/classifier provides the field:
udp.stream == 4
~~~

**Lines starting with `#` above are comments**, not a multi-line filter to paste verbatim into the Display Filter bar. In the GUI, use **one valid expression** at a time. `tcp.stream` is a per-**file and TCP-dissector** index, not a global TCP connection ID across two different PCAPs. Do not assume `tcp.stream == 7` in a client capture matches stream 7 in a server capture.

### 7.1. IPv6, NAT, and Proxies

For IPv6, use `ipv6.addr`, `ipv6.src`, and `ipv6.dst` (version-dependent fields) and check prefix/scope. When capturing before and after NAT, tuples can change:

~~~text
Client LAN:
  10.20.1.25:54010      → 198.51.100.20:443

Gateway WAN after SNAT:
  203.0.113.10:61001   → 198.51.100.20:443

Server:
  203.0.113.10:61001   → 198.51.100.20:443
~~~

The two IPs `198.51.100.20` and `203.0.113.10` belong to **TEST-NET documentation ranges**, not live Internet targets for testing. To correlate the two conversations across LAN/WAN you need **NAT mappings**, packet timing, TCP sequence numbers, and logs. If an LB/proxy terminates TCP, the upstream is a **different stream with different sequence/ACK spaces**; correlate by request/trace ID, proxy logs, and time windows rather than arbitrarily matching sequence numbers across two separate TCP connections.

## 8. Measuring Throughput with the Right Formula, Units, and Denominator

**Throughput** in general context is the amount of data observed per unit time. **Bandwidth/link capacity** is the nominal/designed capacity of the link and cannot be inferred from a low average throughput. **TCP goodput** roughly means the amount of **useful TCP data, without double-counting retransmissions**, received over a time interval; **application goodput** also excludes TLS/framing/HTTP overhead and counts only useful application payload.

### 8.1. Basic Formulas

For byte count `B` over window `Δt` in seconds:

\[
\mathrm{Bytes/s}=\frac{B}{\Delta t},
\qquad
\mathrm{bits/s}=\frac{8B}{\Delta t}.
\]

For **decimal Mb/s**:

\[
\mathrm{Mb/s}=\frac{8B}{\Delta t \times 10^6}.
\]

Example with 5,400,000 bytes over 40 seconds:

\[
\frac{5\,400\,000\times8}{40\times10^6}=1.08\ \mathrm{Mb/s}.
\]

**1 MB** may denote 1,000,000 bytes in some graphs, whereas **1 MiB = 1,048,576 bytes**. When reporting throughput, **explicitly specify** whether you use MB or MiB, bit/s or byte/s, and the exact window duration in seconds.

### 8.2. Conversation Rate Is an Average Over the Observed Window

Using the example from Section 5:

- A→B: `2,400,000 × 8 / 40 = 480,000 bit/s = 0.48 Mb/s`.
- B→A: `5,400,000 × 8 / 40 = 1,080,000 bit/s = 1.08 Mb/s`.
- Both directions combined: `7,800,000 × 8 / 40 = 1,560,000 bit/s = 1.56 Mb/s`.

These calculations only illustrate **rates from table byte counts**; they are not automatically TCP goodput. If the capture file lasts 60 seconds while the flow was only active for 40 seconds, dividing `5,400,000` bytes by **60 s** yields **0.72 Mb/s** over the whole file/window, compared to **1.08 Mb/s** for the conversation over 40 s. **Both numbers can be true**, yet they answer **two different questions**.

### 8.3. Why Total Bytes Cannot Prove Fast or Slow

Two flows each transfer 5.4 MB:

- Flow X transfers steadily over 40 s → **1.08 Mb/s** average.
- Flow Y transfers 5.4 MB in 2 s, then sends nothing for 38 s → **21.6 Mb/s during the active transfer phase**, yet also **1.08 Mb/s over a 40 s window**.

You cannot deduce **peak throughput** from total bytes and total Duration without examining **time distribution**. That brings us to **I/O Graphs**.

## 9. Statistics → I/O Graphs: Turning Statistics into a Time Series

I/O Graphs divide time into **bins/intervals** and compute metrics over packets matching a filter. Different Wireshark versions have different UI layouts and option names, but the core principles hold:

- X-axis: time (typically relative seconds, with selectable display modes).
- Y-axis: **Packets/Tick**, **Bytes/Tick**, **Bits/Tick**, or advanced statistics/field calculations if supported by your version.
- **Interval/Tick:** width of each measurement bin, e.g., 100 ms, 1 s, 10 s.
- **Per-graph filter:** only matching packets contribute to that line.
- Style: line, impulse, bar, dots, etc., affect visualization only, not the underlying calculation.

### 9.1. Peak Data Rate Depends on the Interval

Consider server→client data over 40 seconds. **The bins below are aligned to the start of the flow (t=0 at the flow's first packet)** for calculation practice. I/O Graphs may use the start of the **entire capture** and slice bins along that axis; if the flow starts at second 12 of the file, default 10-second capture bins need not align with the flow's 0–10, 10–20... intervals. Always convert timestamps and check bin alignment before comparing peaks:

| Second Window | Captured Bytes B→A | Observed Packets | Average Rate in Window |
| --- | ---: | ---: | ---: |
| `[0,10)` | 100,000 B | 80 | **0.08 Mb/s** |
| `[10,20)` | 100,000 B | 80 | **0.08 Mb/s** |
| `[20,30)` | 4,000,000 B | 3,200 | **3.20 Mb/s** |
| `[30,40)` | 1,200,000 B | 950 | **0.96 Mb/s** |
| **Total** | **5,400,000 B** | **4,310** | **1.08 Mb/s over 40 s** |

~~~mermaid
xychart-beta
    x-axis ["0-10s", "10-20s", "20-30s", "30-40s"]
    y-axis "Average Mb/s per 10s bin" 0 --> 3.5
    bar [0.08, 0.08, 3.2, 0.96]
~~~

These are **simulated figures, not a real capture**. With a **10 s** tick, the observed peak is **3.20 Mb/s**. Switching to a **1 s** tick might reveal a single second containing 780,000 B → **6.24 Mb/s**. Switching to **100 ms** could yield an even higher instantaneous peak. **Never compare a "10 s peak" directly with a "100 ms peak"** as if they were the same metric.

### 9.2. Packets/Tick Is Not Automatically Packet Rate

Suppose 250 packets occur in a 0.5 s tick:

\[
\mathrm{packets/s} = \frac{250}{0.5}=500\ \mathrm{pps}.
\]

Thus a graph showing **250 packets/tick** with a 0.5 s interval **does not mean 250 pps**. The same holds for Bytes/Tick: 100,000 bytes in a 0.5 s bin equals `100,000 × 8 / 0.5 = 1.6 Mb/s`, not 0.8 Mb/s.

Depending on the version, the Y-axis may already be normalized to **rate per second** or be **per tick**. Read the axis label, tooltip, and Y-axis configuration before converting units; if the Y-axis already shows bit/s, **do not divide by the interval a second time**.

### 9.3. Interval Size Distorts What You See

| Interval | Benefit | Risk |
| --- | --- | --- |
| 100 ms | Reveals short bursts, microbursts, coarse ACK/data pacing | Many empty/noisy points, sensitive to timestamp jitter and capture loss |
| 1 s | Easy to read per-second spikes and correlate with app logs | Can hide very short bursts |
| 10 s | Shows load trends across several minutes | Smooths out peaks lasting a few hundred ms |
| 60 s | Matches minute- or hour-level monitoring tools | Unsuitable for explaining latency of a 200 ms request |

**No single default interval fits every incident.** Match the characteristic timescale: multi-second TCP timeouts call for 100 ms–1 s; multi-minute batch jobs fit 1–10 s; long trends can use 60 s while zooming into shorter intervals whenever a spike appears.

## 10. Building Multiple Graphs to Separate Direction and Phenomena

An illustrative I/O Graphs setup:

| Series | Conceptual Filter | Suggested Y-axis | Question Answered |
| --- | --- | --- | --- |
| **Whole capture** | No filter or `frame` | Packets/Tick | Is there an overall traffic spike? |
| **Single TCP stream** | `tcp.stream == 7` | Bytes/Tick | How much does this flow take and when? |
| **Client→Server** | `tcp.stream == 7 && ip.src == 10.20.1.25` | Bytes/Tick | When does upload/TCP request traffic surge? |
| **Server→Client** | `tcp.stream == 7 && ip.src == 10.60.2.30` | Bytes/Tick | Is download/response traffic stalling intermittently? |
| **TCP retransmissions** | `tcp.stream == 7 && tcp.analysis.retransmission` | Packets/Tick | In which window do heuristic retransmissions rise? |
| **ICMP errors** | `icmp || icmpv6` | Packets/Tick | Do PTB/unreachable packets correlate? |

**These graph definitions are illustrative only.** Field availability and names in Wireshark depend on version and dissectors; `icmpv6` is a common protocol display filter name for ICMPv6, though some tools/syntaxes write it differently. For IPv6 you must use `ipv6.src` instead of `ip.src`. The TCP stream after a proxy is distinct from the stream before the proxy.

### 10.1. A "Red Line" Does Not Equal an Anomaly

A disciplined graphing workflow:

1. Enable/name each series clearly and **record the exact filter**.
2. Compare spike times against event logs in UTC; remember I/O Graphs often default to relative time.
3. Compare against **baselines for the same flow/time-of-day/workload** and healthy sites; a 5 Mb/s spike may be tiny relative to link capacity.
4. Inspect packets inside the peak: TLS application data, SYN flood, ACK-only, retransmissions, UDP probes, or a backup job?
5. Check whether **capture packet loss** occurred during the peak; a sudden dip to zero mid-spike may come from capture ring drops.
6. Conclude a bottleneck only when backed by **performance evidence**: queue/drop counters, RTT/retransmissions, throughput plateauing below demand, plus server/client and application resource telemetry.

### 10.2. Link Speed vs. Throughput

A 1 Gb/s interface might only be transmitting 3 Mb/s; **there is no basis to call it saturated** from the pcap alone. Conversely, 3 Mb/s of traffic can overload a **2 Mb/s shaped VPN tunnel** or an underpowered processing appliance. To claim congestion, you must know the **actual capacity of the suspect segment**, competing flows, bursts, queue/packet drops, gateway resources, and transmission direction. A pcap filtering a single flow **does not show all traffic sharing the link**.

## 11. TCP Stream Graphs: Time-Series Views of a Specific Connection

With a packet from a TCP connection selected, Wireshark generally offers **Statistics → TCP Stream Graphs** or an equivalent menu/context path (names and locations vary by version), including graphs such as:

- **Time-Sequence Graph (Stevens)**: TCP sequence numbers over time, typically emphasizing data in one direction.
- **Time-Sequence Graph (tcptrace)**: shows progression of sequence/data, ACK/window depending on version capabilities.
- **Throughput Graph**: plots throughput over time for the TCP stream; check the exact formula/units used by your Wireshark version.
- **Round Trip Time (RTT) Graph**: RTT samples Wireshark infers from captured data/SYN packets and corresponding ACKs.
- Other graphs such as **Window Scaling** or specific views may appear depending on version, though not always.

**Do not confuse TCP Stream Throughput Graph with I/O Graphs:** they can use **different Y-axis definitions, formulas, packet sets, and sliding windows**. Never treat a curve labeled "throughput" as application goodput without verifying the data and calculation method.

### 11.1. TCP Time-Sequence Graph

A conceptual sketch:

~~~text
TCP byte sequence (Y)
 ^
 |                         _________
 |                    ____/
 |               ____/
 |          ____/
 |_________/
 +--------------------------------------> Time (X)
~~~

- **Steadily rising curve:** sender continues advancing sequence numbers over time; the slope reflects sequence progression rate in byte/s under the graph's representation.
- **Nearly flat plateau:** no new sequences observed during that period; could be sender having nothing to send, congestion window, receiver window, waiting on the application, idle time, loss, or missing capture packets.
- **Overlapping/duplicate sequence segments:** may indicate retransmissions, reordering, or segmentation artifacts; inspect TCP ACK/SACK and individual packets.
- **Sudden vertical jumps:** sender/application bursts, capture misses, or plotting behavior; does not by itself prove a wire-level burst.

**TCP sequence is not total bytes succeeded at the application.** Sequence advances when data is **sent**, without guaranteeing the receiving application processed it. To estimate **acknowledged** data, inspect cumulative ACK and SACK/sequence numbers along with missing-capture caveats.

### 11.2. RTT Graph

TCP RTT in Wireshark is typically estimated from **observed data/SYN packets and their corresponding ACKs**, according to dissector heuristics. Analysis fields such as `tcp.analysis.ack_rtt` can inspect individual samples.

Do not misinterpret it as:

- "Application latency = TCP RTT": HTTP TTFB also includes server processing, proxy/backend queues, and multiple phases.
- "Every packet has an exact RTT": delayed ACK, cumulative ACK, retransmissions, and unidirectional captures restrict valid samples.
- "RTT between two hosts must match across two PCAPs": capture locations and clocks differ.

An RTT Graph jumping from 20 ms to 150 ms **may** align with congestion/queueing or a route change, but must be cross-checked against timestamps, retransmissions, ACK/window behavior, queue counters, and other connections. An isolated RTT spike does not prove a firewall is dropping packets.

### 11.3. Throughput Graph

A TCP Stream Throughput Graph helps spot **data transfer phases** and stalls. Before interpreting it, verify:

1. Which direction is plotted: client→server or server→client? Is the right stream selected?
2. Is the Y-axis **byte/s, bit/s, sliding-window data, or another metric** in that version?
3. Is it computed from **data sent**, **bytes ACKed**, or another dissector statistic?
4. One TCP stream can hold multiple requests; stream throughput is not automatically single-request throughput.
5. In host PCAPs with TSO/GRO, packet counts and timestamps may be coalesced.

## 12. Reading TCP Data, ACK, and Receive Window on the Same Timeline

To understand **why** throughput drops, combine multiple signals:

| Observation | Possibly Consistent With | What Else to Check |
| --- | --- | --- |
| Data sequence advances then stops, no retransmissions | Sender has no more data, app waiting, congestion/flow control | App logs, TCP send queue, window, server processing |
| Data retransmissions rise; ACK/SACK show gaps | Loss/reordering or capture artifact | Both-end captures, TCP seq ranges, NIC/qdisc drops |
| Advertised receive window drops to 0 | Receiver not draining/reading socket fast enough | `tcp.analysis.zero_window`, receiver CPU/app, buffers |
| RTT/ACK delay rises alongside queue counters | Possible congestion/queueing | Link utilization, queue drops, ACK return path |
| Data in one direction only, mainly ACKs in reverse | Normal asymmetric transfer pattern | Distinguish HTTP upload vs. download, test right direction |
| TCP completes smoothly yet HTTP TTFB is high | Slow app/proxy/backend processing or network data phase | HTTP request ID, upstream timing, TLS/proxy logs |

### 12.1. TCP ACK Tracks Byte Receipt, Not Application Completion

In TCP, **cumulative ACK=N** generally means the receiver has received all bytes prior to N per TCP logic (within sequence space). It **does not prove** the application processed the payload or committed a database transaction. For instance, a server may ACK an entire request body before the application returns HTTP 503.

**SACK** reports non-contiguous received ranges when supported/negotiated. Read SACK to distinguish reordering from packet loss when complete data/ACK traffic is captured; in unidirectional or midstream captures, Wireshark may not infer accurately.

### 12.2. Receive Window and Throughput

A small or zero TCP receive window can throttle the sender **even when the link has spare bandwidth**. In Wireshark:

- The raw window value in the TCP header must account for the **window scaling option** negotiated in SYN/SYN-ACK.
- If the capture began mid-session, the dissector may not know the window scale; **do not assume** the displayed window size is the true scaled window.
- `TCP ZeroWindow` or `Window Full` alerts are observed signals, not automatic proof that a slow receiver app is the root cause.

**Do not blame every throughput plateau on network congestion.** Receiver TCP flow control, sender congestion control, application pacing, CPU/TLS encryption, proxy buffering, disk I/O, or bandwidth shaping can all produce plateaus.

## 13. Retransmission, Duplicate ACK, and Expert Info: Treat as Hypotheses

Wireshark provides analysis fields such as:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.ack_rtt
~~~

Field names, heuristics, and availability depend on version. Wireshark may flag a packet as a **retransmission** when a TCP sequence range reappears per its visible logic, however:

- The capture may have **missed the original packet or ACK**, causing mislabeling or incomplete context.
- **TCP reordering** differs from retransmission; both can trigger duplicate ACKs and SACKs.
- **TSO/GSO/GRO** alters host records prior to segmentation or after aggregation, complicating packet-count and timestamp comparisons.
- Captures on opposite sides of a **proxy** show distinct TCP streams and sequence spaces, not retransmissions passing through the proxy.
- An observed `RST`/`FIN` does not prove "a firewall blocked it"; determine who generated it and whether packets reach the destination.

### 13.1. Retransmission Rate Formula Must State Its Denominator

For example, in **one direction** of a TCP stream, Wireshark flags 20 retransmission packets out of 2,000 **observed data packets** in a window:

\[
\frac{20}{2000}\times100\%=1\%.
\]

This is the **fraction of packets labeled as retransmission under the stated sample and filter**. Do not casually call it a **1% path packet loss rate**, because one lost packet can trigger multiple retransmissions; a retransmission can also arise from a spurious timeout, reordering, capture artifacts, or varying segment sizes. If computed across all TCP packets including ACK-only frames, the ratio changes again.

### 13.2. Comparing Data Against ACKs for Real Progress

~~~text
Original TX:  seq 1000:2460
Next TX:      seq 2460:3920
Next TX:      seq 3920:5380
RX ACK:       ack 2460, then ack 5380

Another event:
Re-TX:        seq 2460:3920
SACK/cum ACK: must inspect before/after to see gaps/loss/reordering
~~~

If data was already ACKed and the sender still retransmits that sequence range due to path disruption or timeout, it may be a **spurious retransmission**; you need packet timing, the ACK path, and both-end captures. One slow sequence segment is not standalone proof of a routing fault.

## 14. How Offloads Affect Packet Statistics and Graphs

In modern host packet captures:

- **TX-side TSO/GSO:** one large host record may become **many TCP packets** on the wire; `frame.len`/`tcp.len` can exceed the actual MTU. Total byte counts usually do not diverge proportionally like packet counts, though per-packet header overhead differs.
- **RX-side GRO/LRO:** multiple wire packets may be **coalesced** into one logical record, lowering packets/tick and coarsening time granularity.
- **TX checksum offload:** host TX captures flag incorrect checksums because the NIC has not filled them yet; not wire corruption.
- **RX checksum offload:** corrupted packets may be handled/dropped before the capture hook or reported via metadata; inspect driver counters and capture placement.
- **Capturing `-i any`/veth/bridge/tunnel:** a single packet can appear multiple times, wrapped in encapsulation, or observed across multiple hooks; raw packets/s can be double-counted.

### 14.1. Example of Skewed Statistics from a Single Host Capture

~~~text
TX host capture (TSO on):
  1 TCP logical record, tcp.len = 4,380 bytes

TAP / peer before RX GRO:
  3 TCP wire segments, tcp.len = 1,460 bytes each

RX host capture (GRO on):
  1 TCP coalesced record, tcp.len = 4,380 bytes
~~~

If you compute **packets/s** across the three traces, the result can be **1, 3, and 1 packets** in an equivalent interval, even though logical payload is identical. If you compute **frame bytes**, per-segment wire header overhead differs from the host super-packet. **Do not combine statistic tables across different capture points without normalizing units and documenting offload state.**

### 14.2. A Low Peak Packet Rate Graph Does Not Rule Out Microbursts

When TX GSO splits packets after the capture point, a burst of **30 wire packets within a few hundred microseconds** can appear as **one logical record** in the host pcap; a 1 s I/O Graph hides the peak even further. To investigate wire-level microbursts, use NIC/switch queue telemetry or a TAP/hardware timestamps with adequate resolution, rather than inferring from a host Wireshark graph alone.

## 15. NAT, LB, and HTTP/2: Conversations Can Hide Application Structure

### 15.1. One TCP Conversation Can Carry Many Requests

HTTP/1.1 keep-alive sends multiple sequential requests; HTTP/2 multiplexes many concurrent streams over a single TCP connection. Under TLS encryption, Wireshark may only identify TLS application data without **exposing request URL/status/TTFB** unless authorized decryption is configured.

Therefore:

- **Conversation Duration 60 s** does not mean one HTTP request took 60 s.
- **1 MB TCP bytes** does not mean a 1 MB HTTP response body; it includes TLS records, HTTP framing/headers, ACKs/retransmissions, and other requests.
- **High bytes on B→A** may come from multiple HTTP/2 streams across many workflows, not just the failing request.
- **Follow TCP Stream** on encrypted TLS does not reveal plaintext HTTP payload; avoid asking to disable TLS merely for inspection.

### 15.2. Proxy/TLS Terminator: Two Separate Conversations

~~~mermaid
flowchart LR
    C["Client 10.20.1.25"] -->|"TCP 1 + TLS + HTTP"| P["Proxy/LB<br/>terminates TCP/TLS"]
    P -->|"TCP 2 / TLS or HTTP"| B["Backend 10.60.2.30"]
    C -. "Request ID / trace ID" .-> B
~~~

If client→proxy measures 10 Mb/s throughput while proxy→backend shows only 2 Mb/s, **do not conclude the proxy lost 8 Mb/s**. They can differ in payload, cache hits, compression, rate limiting, connection reuse, protocol, sampling windows, and request counts. Correlate request/trace IDs, upstream addresses, byte counters, and time windows before assigning a bottleneck.

### 15.3. Dual-Stack IPv4/IPv6

The same hostname can have both A and AAAA records and multiple VIPs. Ordinary browser/`curl` attempts may choose or fall back differently; diagnostics must record the remote IP and address family. In Wireshark, use `ip.addr` for IPv4, `ipv6.addr` for IPv6, verify the SNI/port, and avoid mixing results from two paths that have different RTT, MTU, or firewall policies.

## 16. Computing Throughput, Goodput, and Retransmitted Bytes on an Example

Suppose a 10 s window of one TCP direction contains:

| Trace Quantity | Hypothetical Value | Meaning |
| --- | ---: | --- |
| Captured frame bytes | **1,500,000 B** | Includes headers/ACKs/retransmissions depending on filter |
| Sum of `tcp.len` across data packets | **1,200,000 B** | Total TCP payload appearing in the trace, **may double-count** retransmissions |
| Unique in-sequence TCP data bytes, ACKed | **1,000,000 B** | Estimate of TCP goodput from acknowledged data bytes |
| TLS/HTTP/framing overhead inside ACKed data | **100,000 B** | Assumed measured/known in lab, cannot be read directly from TLS ciphertext |
| Application useful bytes | **900,000 B** | Useful business payload actually received/verified in lab |

Calculations **over 10 s**:

\[
\mathrm{Captured\ frame\ rate}
=\frac{1\,500\,000\times8}{10}=1.20\ \mathrm{Mb/s}.
\]

\[
\mathrm{TCP\ payload\ rate\ (counting\ retransmitted\ bytes)}
=\frac{1\,200\,000\times8}{10}=0.96\ \mathrm{Mb/s}.
\]

\[
\mathrm{TCP\ goodput}
=\frac{1\,000\,000\times8}{10}=0.80\ \mathrm{Mb/s}.
\]

\[
\mathrm{Application\ useful\ throughput}
=\frac{900\,000\times8}{10}=0.72\ \mathrm{Mb/s}.
\]

**These values are pedagogical and assume explicit measurement methods**, not a pipeline derived by "glancing at one Conversations column". In particular, Wireshark cannot verify how much **useful HTTP payload** was processed while TLS ciphertext remains undecrypted. Unique-byte/ACK-based TCP goodput also requires full bidirectional capture, handling of retransmissions, sequence wrap/SACK, and TCP edge cases.

### 16.1. What Could "Low Throughput" Mean?

If a link is advertised at 1 Gb/s while the application receives only 0.72 Mb/s:

- The application may **only send 900 KB over 10 s** due to rate limiting or database queries.
- The receiver TCP window may be small or server CPU/disk busy.
- There could be genuine packet loss/high RTT or a 1 Mb/s shaper on a tunnel.
- The flow may only be active for part of the 10 s window; dividing by the full 10 s lowers the rate.
- Unidirectional capture or packet loss in the trace skews the figures.

**Never diagnose the root cause solely from the ratio of application goodput to link speed.** Inspect demand, active transmission time, server/receiver health, retransmissions/RTT/queues, and path configuration.

## 17. Wireshark Lab Practice: From Overview to Conclusion

### 17.1. Lab Exercise on an Authorized PCAP

No need to generate production traffic. Use an existing lab PCAP/PCAPNG or a short capture from an authorized test endpoint. If capturing is necessary:

~~~bash
# Lab example: capture up to 300 packets, limit captured bytes,
# on the right interface/service IP you manage; replace eth0 and target
sudo tcpdump -i eth0 -nn -s 192 -c 300 \
  -w /tmp/wireshark-conversations-lab.pcap \
  'tcp and host 10.60.2.30 and port 443'

# Read-only inspection of the lab file, checking packet/time/length:
tcpdump -nn -tttt -r /tmp/wireshark-conversations-lab.pcap
~~~

`-s 192` keeps at most 192 bytes per packet, which can **truncate payloads** or long encapsulations. `-c 300` stops after 300 captured packets—it is **not** random sampling; byte counts over 300 packets do not represent the entire conversation if the connection continues. PCAP files contain sensitive IPs/ports/metadata; store and share according to organizational policy, never upload to public services.

### 17.2. Practice Steps

1. Open the PCAP in Wireshark, record start/end times and whether any **packets dropped** are reported.
2. Check Protocol Hierarchy: TCP/UDP, DNS, TLS, IPv4/IPv6, and unusual protocols.
3. Open Endpoints: find IPs with the most packets/bytes, cross-check against real host inventories.
4. Open Conversations (TCP): locate `10.20.1.25:54010 ↔ 10.60.2.30:443` or the instructor-assigned flow, record A/B, counts, bytes, start, and duration.
5. Select the target conversation, Apply as Filter; inspect a packet and note `tcp.stream` to isolate one connection.
6. Create I/O Graphs for the stream and each direction using 1 s and 10 s ticks; if supported, choose Bytes/Tick or Bits/Tick, and document the rate calculation.
7. Correlate peaks with packet timestamps: SYN, data, ACK, retransmissions, window, and FIN/RST.
8. Open TCP Stream Graphs: Time-Sequence, Throughput, RTT if available; note stalls and candidate explanations.
9. Check offload/capture context and compare with app logs/trace IDs to confirm whether requests actually slowed down or failed.
10. Write an assessment following **observation → metrics → bounded interpretation → next measurement**.

## 18. TShark: Reproducing Statistics from the Same PCAP

When GUI comparisons are hard to repeat consistently, **TShark** (the CLI tool bundled in the Wireshark ecosystem when installed) can read PCAPs without generating network traffic. Exact syntax depends on version, so always check `tshark -v` and `tshark -h` on the lab host.

~~~bash
# Protocol Hierarchy overview
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z io,phs

# TCP conversation statistics across the file; output varies by version
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z conv,tcp

# IP endpoints (IPv4); IPv6 endpoints require your build's corresponding mode
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z endpoints,ip

# Overall I/O statistics in 1-second intervals
tshark -r /tmp/wireshark-conversations-lab.pcap -q -z io,stat,1

# List packets of TCP stream 7 in this file
tshark -r /tmp/wireshark-conversations-lab.pcap \
  -Y 'tcp.stream == 7' -T fields \
  -e frame.time_relative -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e frame.len -e tcp.len \
  -e tcp.seq -e tcp.ack -e tcp.analysis.ack_rtt
~~~

**Key semantics to preserve when automating:**

- `-r` reads an existing file; `-q -z conv,tcp` prints conversation stats; no new network capture occurs.
- `-Y` is a **display filter**, while `-z io,stat,1` requests 1 s interval statistics. **Do not assume** passing `-Y` automatically scopes every `-z` statistic as intended; supply the filter directly inside the statistics argument if supported by your build, or verify the output.
- `tcp.stream == 7` is only valid as the stream ID **within that file**.
- `frame.time_relative` normally anchors at the first captured packet; to correlate two files or UTC logs, use `frame.time_epoch` together with source clock/offset information.
- `frame.len` and `tcp.len` sit at different layers; never add both as the same kind of data.
- `tcp.analysis.ack_rtt` is populated only on packets/ACKs where the dissector can evaluate it; an empty field **does not mean RTT is 0**.
- `tshark -T fields` can output multiple values when TCP options or tunnels are present; handle multi-layer/multi-protocol packets and records truncated by snaplen.

### 18.1. Why CSV Exports Need Metadata

A CSV containing `time,frame.len,tcp.len` without **capture point, interface, filter, Wireshark version, and clock offset** can mislead others into computing wrong throughput. At minimum include: filename/source, UTC timestamps, timezone, network path, capture filter, display filter, interval, snaplen, offload status, reported lost packets, and checksum preference.

## 19. Calculation Practice from Simulated Data

Assume a **60 s** capture where one TCP stream is active for **40 s**, from relative time 12 s to 52 s:

~~~text
TCP stream 7:
  A = 10.20.1.25:54010 (confirmed client via SYN)
  B = 10.60.2.30:443 (server)
  A→B packets=1200, captured frame bytes=2,400,000
  B→A packets=4310, captured frame bytes=5,400,000
  Stream observed duration=40 s

10 s B→A bins, manually aligned to the stream's relative time
(t=0 at second 12 of the capture; default I/O Graph may align bins differently):
  0–10 s:  100,000 B,   80 packets
 10–20 s:  100,000 B,   80 packets
 20–30 s: 4,000,000 B, 3200 packets
 30–40 s: 1,200,000 B,  950 packets

TCP analysis:
  15 TCP data packets flagged by Wireshark as retransmission in B→A
  No receiver NIC queue/error counters from the server side
  PCAP captured at client RX with GRO enabled
~~~

### Self-Check Questions with Answers

**Question 1.** What are the total packets and captured frame bytes of the conversation?

*Answer:* `1200+4310=5510 packets`; `2,400,000+5,400,000=7,800,000 bytes`. These are **captured frame bytes**, not the HTTP body.

**Question 2.** What is the average captured frame byte throughput of B→A over 40 s?

*Answer:* `5,400,000 × 8 / 40 = 1,080,000 bit/s = 1.08 Mb/s`.

**Question 3.** What do you get if you divide the B→A byte count by 60 s? Why does it differ from Question 2?

*Answer:* `5,400,000 × 8 / 60 = 720,000 bit/s = 0.72 Mb/s`. 60 s is the **capture window**, whereas 40 s is the **observed stream window**.

**Question 4.** What is the highest rate across the 10 s bins and where does it occur?

*Answer:* In `20–30 s`, there are 4,000,000 B: `4,000,000×8/10=3.2 Mb/s`. There is no data to claim this is the 1 s or 100 ms peak.

**Question 5.** What is 3,200 packets in 10 s in pps?

*Answer:* `3200/10=320 pps`. If the graph Y-axis displays packets/tick, **3,200 packets per 10 s tick** is not 3,200 pps.

**Question 6.** Can we conclude a 1 Gb/s link is saturated because the flow peaks at 3.2 Mb/s?

*Answer:* No. That level is far below a 1 Gb/s link rate, though there could be other traffic or a 2 Mb/s tunnel bottleneck. You need the **actual segment capacity**, multiple flows, queue/drop stats, and a baseline.

**Question 7.** Seeing 15 packets labeled `tcp.analysis.retransmission` is enough to conclude the path dropped 15 packets?

*Answer:* Not yet. You need the data-packet denominator, ACK/SACK, seq ranges, capture point, GRO status, dropped-by-capture stats, and peer/sender capture to separate loss, reordering, and retransmission heuristics.

**Question 8.** Why does GRO on client RX affect reading the throughput graph?

*Answer:* It can coalesce multiple wire packets into one record, reducing packet counts and altering timestamp/tick granularity. Total bytes may be close, yet **header overhead, aggregation, and rate interpretation** still require verification.

**Question 9.** A→B has 2.4 MB and B→A has 5.4 MB. Can you state the client uploaded only 2.4 MB of business data?

*Answer:* No. A→B captured frame bytes may include TCP ACKs, request headers, TLS, retransmissions, and multiple requests; application payload must be measured separately via app logs or authorized decryption/sequence analysis.

**Question 10.** If a capture starts mid-connection, what do Start and Duration in Conversations mean?

*Answer:* Start is the **first packet observed** in the file for that conversation, and Duration is the span between the first and last observed packets. They are not the TCP SYN time or true connection age.

**Question 11.** A pre-NAT pcap shows `10.20.1.25:54010`, and post-NAT shows `203.0.113.10:61001`. Can you locate the same stream with `tcp.stream == 7` in both files?

*Answer:* Not by default. You need the NAT mapping, time window, TCP seq/ACK, and each file's own stream index.

**Question 12.** Can you sum `tcp.len` across all data packets and call it TCP goodput?

*Answer:* No. Retransmissions can double-count bytes; captures can miss packets or have GRO. Goodput requires **unique ACKed/received bytes** computed with a verified method.

**Question 13.** Why might the RTT graph climb while HTTP 200 stays fast for another client?

*Answer:* The two clients/routes/flows may differ, RTT samples come from an isolated capture, or there was a brief queue spike or non-overlapping application request timing. Always correlate source/destination, app request ID, and time.

**Question 14.** If Wireshark does not display HTTP inside a TLS stream, can we conclude no HTTP request occurred?

*Answer:* No. TLS encrypts the content, HTTP/2 may be multiplexed, or Wireshark lacks keys/ALPN decoding. Use application/proxy logs or authorized decryption procedures rather than disabling TLS to inspect traffic.

## 20. Five Incident Analysis Scenarios with Wireshark

### Scenario A — "The Top Conversation Used the Most Bytes, So It Caused Congestion"

**Symptom:** The API server was slow for 3 minutes; Conversations shows an 800 MB TCP backup flow, the largest in the file.

**Additional observations needed:** 1 s and 10 s I/O Graphs of the **entire interface**, top talkers in the same time window, backup rate vs. actual capacity/shaping, TCP RTT/queue drops, and API request latency. 800 MB spread over 30 minutes has a very different rate than 800 MB in 30 seconds.

**Appropriate interim conclusion:** The backup is the **object with the largest captured bytes**. It is **not yet proven** to cause congestion unless backed by time correlation and queue/drop/competing-throughput evidence.

### Scenario B — "Flat" TCP Graph Yet Zero Packet Loss

**Symptom:** Time-Sequence Graph shows a 10 s horizontal plateau, and an operator assumes the network dropped every packet.

**Evidence:** Client had no pending data in app logs; the server took 10 s processing a database query before emitting the response; zero TCP retransmissions or SACK gaps occurred during the wait.

**Conclusion:** The flat segment may be **application think time**, not packet loss. Compare HTTP TTFB and backend query duration; do not alter routing or firewalls without evidence.

### Scenario C — Retransmissions Rising Alongside I/O Graph Peaks

**Symptom:** Every 5 s transfer burst sees retransmission heuristics jump; TCP RTT rises and the client slows down.

**Evidence needed:** retransmitted data sequence ranges, receiver ACK/SACK, dual-end captures, switch/NIC queue drops, and competing flows. Check dropped-by-kernel capture stats before calling it real loss.

**Interim conclusion:** Consistent with network congestion/loss or sender/receiver behavior, **but reordering and capture artifacts remain competing hypotheses**. Only when packets are observed disappearing at a specific boundary with matching counters can you pinpoint the fault location.

### Scenario D — Low Throughput Over VPN with Oddly Large Packets

**Symptom:** Host PCAP shows `tcp.len=32768` despite a 1500 MTU, and large application uploads time out.

**Evidence needed:** TSO/GSO state, capture after segmentation, inner/outer tunnel MTU, ICMPv4 Frag Needed/ICMPv6 PTB, SYN/SYN-ACK MSS, and actual TCP data retransmissions.

**Conclusion:** Large super-packets at the TX host **do not prove** jumbo frames on the wire. If a router emits PTB that never reaches the source and real data packets drop silently, investigate a **PMTUD black hole** rather than merely tweaking Wireshark preferences.

### Scenario E — IPv4 Fast, IPv6 Slow, Yet Combined I/O Graph Looks "Healthy"

**Symptom:** Dual-stack browsers rarely fail on the API, while IPv6-only services time out; the combined graph shows no spike.

**Evidence:** IPv4 and IPv6 connections go to different IPs/nodes; `curl -4` PASSES, `curl -6` FAILS; IPv6 SYN/ACK or PTB is blocked in one firewall zone.

**Conclusion:** A combined IPv4/IPv6 graph **hides the failing branch**; split Conversations/tabs/filters per address family, inspect routes/neighbors/ICMPv6/PTB, and then fix the right policy.

## 21. Report Template for Conversation and Graph Analysis

### 21.1. Pre-Root-Cause Checklist

1. **Input evidence:** source file, checksum/size if needed, capture point, interface, TX/RX, snaplen, capture filter, and dropped packets.
2. **Time window:** start/end UTC, relative time origin, time source/offset when comparing two hosts.
3. **Flow scope:** hostname/actual IP, address family, source IP:port, dest IP:port, protocol, NAT/proxy, and `tcp.stream` in the specific file.
4. **Conversation statistics:** confirmed A/B direction, packets/bytes per direction, Start/Duration, whether columns show frame bytes or payload.
5. **I/O Graph:** per-line filters, interval, Y-axis units, average/peak, and event timestamps.
6. **TCP analysis:** seq/ACK/SACK, RTT, receive window, retransmissions, actual TCP payload, offload effects.
7. **Application layer:** DNS/route/TCP/TLS/HTTP/QUIC, request/trace ID, upstream processing, and error codes.
8. **Cross-checks:** same flow/path/time from peer/TAP, healthy baseline, NIC/switch counters, and capture loss.
9. **Conclusion:** observed facts, bounded inferences, competing hypotheses, and next tests.

### 21.2. Reusable Incident Record Template

~~~text
Incident ID, owner, UTC time:
App symptom and client/site/service scope:
PCAP/PCAPNG file, capture point, interface, TX/RX, timezone:
Capture filter, display filter, snaplen, dropped packets:
Wireshark/TShark version, NIC offload, network namespace:
Application/hostname, DNS A/AAAA, actual IP, TCP/UDP port:
NAT/proxy mapping and stream IDs per file:
Conversation A/B, who initiated SYN/request:
Packets/Bytes A→B and B→A, Start, Duration:
Window used for rate calculation and byte/bit/tick definition:
Average throughput per direction, peak at 100ms/1s/10s intervals:
Baseline on same route/time/workload and actual link capacity:
TCP stream graph time-seq, throughput, RTT: anomaly timestamps:
ACK/SACK/retransmission/zero-window and uncertainty:
TCP data payload, unique bytes ACKed, useful application data (if measurable):
TLS/HTTP status/TTFB/upstream errors/request ID:
ICMP PTB/MTU, NIC/qdisc/switch counters during time window:
Which flow raised load, which packet dropped first and where:
Limitations: capture loss/offload/asymmetric path/ciphertext:
Supported hypothesis and competing possibilities:
Further checks, owner, approved changes:
Post-fix verification and rollback plan if needed:
~~~

### 21.3. Example of a Calibrated Conclusion

> **Observation:** In a 60 s capture, TCP stream `7` was observed active for 40 s, with 2.4 MB captured frame bytes client→server and 5.4 MB server→client. Average B→A rate over the stream window is **1.08 Mb/s**, while the third 10 s bin reached **3.20 Mb/s**. Capture totals for the flow do not reveal the 100 ms peak.
>
> **Additional signals:** Wireshark flagged 15 retransmission packets in the B→A direction; the capture was recorded on client RX with GRO enabled, and lacks reliable packet-drop reports or an independent server trace. Actual link/tunnel capacity and server receive/send queues are unknown.
>
> **Interim conclusion:** B→A response traffic concentrated heavily in the 20–30 s interval, which **is not yet sufficient to prove congestion or real packet loss**. Compare TCP sequence/ACK/SACK, NIC/switch queue counters, peer capture, and HTTP request/upstream timing before changing routing, firewall, or MTU.
>
> **Next tests:** Isolate individual requests by request/trace ID, collect traces at the gateway/server for the same time window, and check time-of-day/load baselines; if data loss is proven at a specific hop, investigate that hop while also inspecting the application if TCP is delivering bytes normally.

## 22. Common Analysis Mistakes

| Hasty Conclusion | Why It Is Wrong | How to Verify |
| --- | --- | --- |
| "Top conversation caused congestion" | Large byte count does not imply high rate or bottleneck | Time-based I/O Graph, rate vs. capacity, queue/drop counters |
| "Duration 40 s = one HTTP request took 40 s" | TCP keep-alive/HTTP2 carries many requests | Request/trace ID, app/proxy logs, authorized decryption |
| "A is always the client" | A/B order depends on table/software and capture start | SYN, TLS SNI, request, logs |
| "One 10 s graph shows the network's highest peak" | Large intervals smooth out microbursts | Compare 100 ms/1 s and sufficiently high-resolution telemetry |
| "Bytes/Tick = Bytes/s" | True only for a 1 s tick or normalized axis | Read Y-axis label and divide by interval properly |
| "Captured bytes equal HTTP body size" | Includes headers, ACKs, retransmissions, TLS, multiple requests | Unique TCP bytes and app logs |
| "Sum TCP bytes and TLS bytes in Protocol Hierarchy" | Same packet is attributed across multiple layers | Never sum overlapping parent/child layer counts |
| "High RTT = slow database" | TCP RTT differs from application processing | TCP graphs and HTTP TTFB/upstream logs |
| "Retransmission label = definite packet loss" | Heuristics depend on capture loss/reordering/offload | Seq/ACK/SACK, peer capture, NIC counters |
| "No DNS in PCAP means app didn't use DNS" | Capture filter/cache/DoH/different resolver | Check filters, source resolver, logs |
| "32 KiB host TCP packet = jumbo frame on wire" | TSO/GSO/GRO coalescing | Peer/TAP capture, ethtool features |
| "One tcp.stream id works across every file" | Index is assigned per-file by the dissector | Match 4-tuple/NAT mapping/timestamps/seq |
| "Healthy total graph means IPv6 is healthy" | Dual-stack/regions may be aggregated | Split IPv4/IPv6, per server IP/zone |
| "Packet missing in capture = never sent" | Wrong interface/filter, SPAN/capture drops | Dual-point captures and source telemetry |
| "2 Mb/s throughput on a 1 Gb/s link is a link fault" | App may simply lack demand; other bottleneck | Workload, flow control, queues, proxy/server |
| "Low graph means raise MTU / open firewall" | No evidence of blocked packets/PMTU | PCAP, ICMP PTB, firewall counters, and runbook |

## 23. Key Takeaways

**Conversations answer "who talked to whom, in which direction, and how much data was captured"; I/O Graphs answer "when did data arrive and how did the rate vary"; TCP Stream Graphs help inspect "how sequence, ACK, RTT, window, and transfer phases evolved".** None of these alone proves a packet was dropped by a firewall, a link was saturated, or an HTTP request stalled in the backend.

Practical workflow: **confirm source/destination and capture point → read Protocol Hierarchy/Endpoints → pick the exact Conversations IP:port pair → filter the right stream and direction → configure I/O Graph with explicit interval/units → correlate TCP Time-Sequence/Throughput/RTT with ACK/SACK/retransmissions → check offload/capture loss/NAT/proxy → merge DNS/TCP/TLS/HTTP logs and baselines → conclude from evidence, state uncertainties, and only change configurations once root cause is isolated**.