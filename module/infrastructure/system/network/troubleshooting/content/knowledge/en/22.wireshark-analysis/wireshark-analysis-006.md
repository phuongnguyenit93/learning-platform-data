# Distinguishing Receiver-Side Zero Window from Path Congestion or Packet Loss

A large HTTPS file-transfer application hangs for tens of seconds. Server-side Wireshark shows **TCP ZeroWindow** and **ZeroWindowProbe**, yet router monitoring graphs also show rising TCP retransmissions. One engineer proposes upgrading WAN bandwidth; another wants to enlarge client receive buffers. Both are choosing fixes before knowing what roles **receiver-side window limits**, **sender-side congestion control**, and **actual in-path packet drops** played in this incident.

This lesson belongs to the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module. The objective is reading TCP receive window, TCP window scaling, Zero Window, Window Update, Zero Window Probe, sequence/ACK progression, and retransmission signals, then cross-checking packet captures against socket metrics, logs, and dual-ended vantage points to distinguish **receiver-side flow control**, **sender-side congestion control**, and **network packet loss**. The workflow aligns with DNS, IP, routing, TCP, TLS, and HTTP/gRPC, prioritizing measurement over configuration guesswork.

All addresses in this lesson—such as **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**—hostname **api.example.test**, timestamps, and outputs are illustrative examples. Only capture packets, view logs, and test connections on authorized systems.

## 1. Three Distinct Limits That Can Stall TCP Progress

| Mechanism | Who or What Limits? | Primary Signals to Look For | Never Conclude from One Signal Alone |
| --- | --- | --- | --- |
| **Receive-window flow control** | Receiver advertises remaining buffer capacity via TCP window | Window advertisement drops to 0, Zero Window Probe, Window Update | That the root cause is definitely a slow-reading app |
| **Congestion control** | Sender adjusts unACKed in-flight data based on network signals | Lower throughput, RTT/RTO/SACK/ACK behavior, sender cwnd metrics if available | That seeing retransmissions proves the WAN link is congested |
| **Packet loss / reordering** | Packets dropped or reordered in transit or blocked by policy | Missing TCP byte ranges at receiver, SACK holes, retransmissions, interface drops | That every packet missing from a PCAP was lost on the network |

**rwnd** (*receive window*) is a signal advertised by the **receiver** to cap data not yet drained by the application/TCP stack or properly acknowledged. **cwnd** (*congestion window*) is an **internal sender-side limit** managed by congestion-control algorithms. Conceptually, unacknowledged in-flight data is bounded by both:

\[
\text{In-flight TCP data} \lesssim \min(\text{rwnd},\text{cwnd})
\]

This is a conceptual model, not an exact formula for all TCP stacks: pacing, SACK, receiver autotuning, offload, and sender state also matter. **TCP packets do not carry a header field advertising `cwnd` to the peer**; passive Wireshark captures cannot read exact `cwnd` from headers alone. Sender-side TCP stack telemetry is required to verify `cwnd`.

## 2. Who Is the "Receiver" in a Bidirectional Session?

TCP allows **independent bidirectional** data transfer on a single connection. For each direction, the sender is the host transmitting data and the receiver is the host accepting that data.

~~~mermaid
sequenceDiagram
    participant C as Client C
    participant S as Server S
    C->>S: TCP data - upload payload
    S-->>C: ACK + Window=0 (S accepts no more data from C)
    Note over C,S: C must obey S's receive limit
    S->>C: TCP data - response payload if any
    Note over C,S: S's Window=0 does NOT forbid S from sending S→C data
~~~

When **server S sends ACK Window=0 to client C**, **S is the receiver of the C→S direction** signaling zero remaining receive window. Never say "the server cannot send a response because the server advertised zero window": that zero window restricts **client→server data**, not directly the reverse direction.

Conversely, when **client C advertises Window=0 to server S**, **the client is the receiver** closing the window for **S→C data**. An HTTP download can stall because the client app, proxy, or client receive buffer is not draining data fast enough while the server stands ready to send.

| Workload | Host Sending Bulk Data | Whose Window=0 Directly Blocks Bulk Data? |
| --- | --- | --- |
| HTTP download | Server → Client | Client |
| HTTP upload | Client → Server | Server |
| gRPC client streaming | Client → Server | Server |
| gRPC server streaming | Server → Client | Client |
| Proxy upload to backend | Proxy → Backend on upstream session | Backend, on the upstream TCP session |
| Full-duplex TCP | Both directions | Identify the Window=0 sender per direction |

**A user saying "download is slow" does not identify where the fault sits.** The HTTP request might still be uploading, a proxy might be buffering, the backend might not have emitted the response yet, or the client window might have closed. Always verify direction via 5-tuple and byte ranges.

## 3. What Does the Window Field in the TCP Header Mean?

The TCP header contains a **16-bit Window Size Value**. It represents the receive window advertised by the **sender of the current packet** for data arriving from the opposite direction.

For example, server to client:

~~~text
203.0.113.80:443 → 192.0.2.10:51520
TCP ACK=10001, Window Size Value=0
~~~

If `203.0.113.80` is a server **receiving an upload from the client**, window 0 means the server **advertises no remaining receive space** for C→S data when that packet was built. It does not tell you:

- All system RAM is exhausted.
- Every socket on the server has a 0 receive buffer.
- The server cannot transmit S→C TCP data.
- The connection is dead or a packet was lost.
- You must immediately increase buffer limits.

**Zero window is a normal, valid flow-control mechanism.** TCP can pause or slow down with zero packet loss. Underlying triggers for zero window include slow app reads, growing receive queues, CPU scheduling, disk I/O, throttling, proxy backpressure, or stack tuning.

## 4. Window Scaling: You Need SYN and SYN-ACK to Read True Values

The raw 16-bit Window Size Value caps at **65,535**. The TCP Window Scale option (RFC 7323) scales this up by a factor of \(2^s\). Both ends negotiate scaling in **SYN and SYN-ACK**, and **each direction has its own shift count**:

\[
\text{Calculated Receive Window} \approx \text{Window Size Value}\times 2^{s}
\]

where **s is the shift value announced in the SYN of the very host advertising that window**, provided scaling was validly negotiated. Example:

~~~text
Client SYN:       WS=7
Server SYN-ACK:   WS=8

Server ACK: Window Size Value=256
SERVER-advertised calculated window ≈ 256 × 2^8 = 65536 bytes

Client ACK: Window Size Value=512
CLIENT-advertised calculated window ≈ 512 × 2^7 = 65536 bytes
~~~

**Crucial details:**

- Never apply the client's WS to packets sent by the server.
- In **SYN and SYN-ACK** packets themselves, the Window field **is not scaled** per RFC rules; scaling applies to subsequent segments after the handshake.
- If a trace starts mid-session without SYN/SYN-ACK, Wireshark **cannot reliably determine window scale**. Re-capture the handshake or obtain stack configuration rather than assuming 1, 8, or 256.
- A raw Window Size Value=0 remains **0** regardless of multiplier. However, interpreting transitions from 65,535 down to 1,024 or 0 requires knowing the scale factor.
- Wireshark displays **Window Size Value**, **Calculated Window Size**, and **Window Scale** depending on version and preferences.

### Key Fields to Inspect in Wireshark

| Property | Example Display Field | What It Checks |
| --- | --- | --- |
| Raw window | `tcp.window_size_value` | Wire Window field before scaling |
| Calculated window | `tcp.window_size` | Scaled value when dissector knows scale factor |
| Scaling factor | `tcp.window_size_scalefactor` | Verify whether Wireshark knows the scale |
| TCP sequence | `tcp.seq` and `tcp.seq_raw` (if supported) | Correlate byte ranges |
| TCP ACK | `tcp.ack` and `tcp.ack_raw` (if supported) | Check contiguous receipt |
| Payload length | `tcp.len` | TCP segment data bytes |
| Source/destination port | `tcp.srcport`, `tcp.dstport` | Identify who emitted the window |

Field names and display vary by Wireshark version; inspect **Display Filter Expression** and TCP details in your install rather than guessing unknown field names.

## 5. Zero Window, Window Update, and Zero Window Probe

Typical events during receiver backpressure:

~~~mermaid
sequenceDiagram
    participant C as Sender C
    participant S as Receiver S
    C->>S: DATA seq=1001 len=1000
    S-->>C: ACK=2001, Window=0
    Note over C: Pauses new data beyond window
    C->>S: Zero Window Probe (checks window)
    S-->>C: Zero Window Probe ACK, Window=0
    Note over S: Application drains buffer
    S-->>C: Window Update, Window>0
    C->>S: Resumes DATA within advertised window
~~~

**Zero Window**: receiver advertises Window=0. **Zero Window Probe**: the paused sender periodically probes whether the window reopened instead of waiting forever if a Window Update gets lost. **Zero Window Probe ACK**: receiver replies to the probe while persisting. **Window Update**: receiver advertises an increased window once buffer space frees.

Notes:

- Probes are normally tiny; do not assume **every probe is strictly 1 byte** across all TCP stacks or capture vantages.
- Probe intervals typically back off via a persist timer; **not identical** to RTO for data loss.
- Multiple ACKs with Window=0 can arrive without meaning separate out-of-memory events.
- A Window Update packet can be dropped, triggering additional probes even though the receiver already reopened its window.
- Windows also grow/shrink from receiver auto-tuning and workload, not purely 1:1 with application `read()` calls.

## 6. Using Wireshark Display Filters Properly

Commonly useful display filters:

~~~text
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.zero_window_probe_ack
tcp.analysis.window_update
tcp.analysis.window_full
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.lost_segment
~~~

Combine with the identified TCP stream:

~~~text
tcp.stream == 7 && tcp.analysis.zero_window
tcp.stream == 7 && tcp.analysis.zero_window_probe
tcp.stream == 7 && tcp.analysis.window_update
tcp.stream == 7 && tcp.analysis.retransmission
~~~

**`tcp.stream` is assigned locally by Wireshark within the open capture**, not a wire TCP field. Another stream or a capture at the peer can also bear stream=7 for a completely different connection. Identify flows by 5-tuple/NAT mapping and SYN/SEQ/ACK.

**Display filters differ from capture filters**: `tcp.analysis.zero_window` is invalid in `tcpdump` BPF capture syntax. Since it relies on **post-capture stream context**, capture by IP/port/protocol first and filter in Wireshark afterward.

`tcp.analysis.*` flags are **inferred by Wireshark from observed state and packets**, not literal TCP header bits. Mid-session captures, missing SYNs, or dropped packets can skew or omit flags. Always verify using **raw Window Size Value, TCP options, raw SEQ/ACK, and packet direction**.

## 7. "TCP Window Full" Differs from "TCP ZeroWindow"

**Window Full** is an inference that the sender's unACKed bytes in flight reached the known receive window limit. It **does not necessarily** mean the receiver advertised Window=0. A sender can pause briefly simply because it filled the open window, followed shortly by normal receiver ACKs and Window Updates.

| Observation | Interpretation | Cross-Check |
| --- | --- | --- |
| Receiver emits Window=0 | Receiver explicitly advertises zero space for incoming data | Raw window and packet direction |
| Receiver emits small Window >0 | Receiver space is tight; possible backpressure | Window scale, ACK/data progression |
| Wireshark flags Window Full | Analyzer calculates in-flight data hit known window | Full SYN capture, scaling, retransmits, offload |
| Sender pauses with no zero window | Could be cwnd/pacing/app throttling or small window | Sender TCP telemetry and logs |
| Window=0 followed by Window Update >0 | Receiver reopened window | Subsequent data, app reads, socket queue |

**Core takeaway:** Window Full compares **sender bytes in flight** against a known window; Zero Window is an **explicit Window Size Value=0 advertisement from the receiver** in a packet. Never use the two interchangeably.

## 8. Congestion Window: Why Can't It Be Read Directly from a PCAP?

When experiencing congestion or loss, a sender shrinks its congestion window, adjusts pacing, and throttles transmission per its TCP congestion-control algorithm. However, **the sender does not advertise `cwnd` to its peer inside the TCP header**.

Consequently:

- Wireshark shows **throughput, inter-packet spacing, RTT, duplicate ACKs, SACK, and retransmissions**.
- Those patterns **suggest** congestion/loss without revealing exact `cwnd`; app-limited or receiver-limited flows can also produce sparse pacing.
- To measure per-socket `cwnd`/`rto`/`rtt`/`retrans`, collect **sender-side telemetry** like Linux `ss`/`TCP_INFO` or equivalent OS metrics.
- Network drop, queue, interface error counters, and firewall policies help confirm whether and where packets dropped.
- Receiver Window=0 **and** network loss can coexist; analyze them by exact time slice and direction.

### Example: Two Traces with Equally Low Throughput

~~~text
Case A: Receiver S repeatedly advertises Window=0
Sender C stops bulk data, sending only Zero Window Probes
When S sends Window Update >0, C resumes and ACKs advance.

Case B: Receiver S steadily advertises Window=65535
Sender C exhibits SACK gaps/retransmissions, RTT climbs
Sender cwnd telemetry drops, router drop counters rise.
~~~

Both cases look slow to the user, yet **direct causal evidence and remediation point in completely different directions**.

## 9. Retransmission Does Not Prove Path Data Loss

A TCP byte range can be retransmitted whenever the sender lacks timely ACK confirmation. That **does not prove original data was lost**, because:

1. Original data **reached** the receiver, while its return ACK was lost.
2. Packets arrived **out of order**, keeping SACK/cumulative ACK behind the expected range.
3. Sender or receiver captures **dropped frames**, misleading Wireshark's analyzer.
4. TSO/GSO/GRO and capture hook placement altered observed segmentation vs. wire packets.
5. Middleboxes, asymmetric routing, or proxies changed visibility.
6. Retransmissions might have happened before receiver Window=0 or after Window Update; examine the timeline rather than lumping the whole session together.

**Never conclude "zero window caused retransmissions" just because both labels sit nearby.** Check flow, direction, sequence numbers, exact zero-window timestamps, and why ACKs stalled for each retransmission.

## 10. Four Flow Milestones to Separate Mechanisms

| Milestone | Question | Evidence |
| --- | --- | --- |
| Before slowdown | What window was advertised; did ACKs advance smoothly? | SYN/scale, Window Value, TCP data/ACK |
| Slowdown onset | Did the window shrink/close first, or did RTT/SACK gaps spike first? | Time-Sequence, ZeroWindow flag, retrans |
| During the stall | Is the sender emitting probes or data retransmits? Does the receiver ACK? | SEQ/ACK, Window=0, ZeroWindowProbe, SACK |
| Upon recovery | Did Window Update precede data resumption, or did ACKs/retransmits recover after loss? | Window Update, cwnd/RTT if available, data throughput |

If the flow hits **zero window** before throughput collapses and emits only probes during the pause, that strongly supports **direct receiver-side backpressure** during that interval. If the window stays open while the receiver reports missing byte ranges and SACK/retransmissions occur, investigate **loss, congestion, policy, and return path**. If both appear, document **both mechanisms and their temporal order** rather than forcing a single label.

## 11. Locating the Right TCP Stream in Wireshark

Recommended procedure:

1. Open an authorized PCAP; review **Statistics → Conversations** to identify endpoint pairs and volume.
2. Verify client IP, server IP, ports, NAT mappings, proxies, and the failure window. Never assume port 443 belongs strictly to the target TLS endpoint.
3. Pick a packet of the TCP connection and use **Follow → TCP Stream** to find its file-local stream index; TLS may keep app payloads unreadable.
4. Return to the packet list and filter by **`tcp.stream`** and relevant `tcp.analysis` flags.
5. Check SYN/SYN-ACK for **bidirectional Window Scale**. If the handshake is missing, note the limitation.
6. Select a **ZeroWindow** packet and inspect its TCP header: **source/destination, Window Size Value, calculated window, ACK, sequence**.
7. Inspect packets **before and after**, looking for Window Update, Zero Window Probe, TCP retransmissions, and whether ACKs advance.
8. Use TCP Stream Graphs/Time-Sequence and statistics where supported, verifying units, relative sequences, and capture limits.
9. Correlate the same flow at the peer capture point, server/app logs, and socket metrics before concluding.

**Never rely purely on counting red/black rows or glancing once at Expert Info.** Coloring and warnings depend on analysis profiles, not root-cause proof.

## 12. An Analyzable Zero Window Timeline

Suppose client C uploads 20 MB to server S. Both sides negotiated scaling, and the trace includes the handshake:

~~~text
Time (s)   Source → Dest      TCP data/ACK       Advertised Win   Wireshark
0.000      C → S              SYN               64240            SYN
0.012      S → C              SYN-ACK           65535            SYN-ACK
0.020      C → S              ACK               65000            ACK
1.000      C → S              DATA len=1448     —                Data
1.008      S → C              ACK=...           8192             Small window
1.020      S → C              ACK=...           0                ZeroWindow
1.620      C → S              probe              —                ZeroWindowProbe
1.624      S → C              ACK=...           0                Probe ACK
3.500      S → C              ACK=...           32768            WindowUpdate
3.505      C → S              DATA len=1448     —                Data resumes
~~~

**Window values shown above are interpreted example values**, not necessarily raw Window Size Values. Dashes on DATA packets simply mark unused table cells; on the wire **every TCP packet carries a Window field**, reflecting **C's capacity to receive S→C data**, not S's upload receive window.

From this timeline we can conclude: between **1.020 and 3.500 s**, S advertised zero receive space for C→S data, C persisted/probed, and data resumed after the update. **We have not yet proven the root cause** of S's slowdown: it could be an app not calling `read()`, CPU starvation, slow disk, receive buffer policy, or proxy/backend backpressure.

## 13. Diagnosing the Reverse Direction: Download Stalled at Client

When a user downloads a file from server S to client C:

~~~text
Server S → Client C: bulk TCP DATA
Client C → Server S: ACK, Window=0
Server S → Client C: Zero Window Probe
Client C → Server S: Probe ACK, Window=0
... after client reads some buffer ...
Client C → Server S: Window Update >0
Server S → Client C: DATA resumes
~~~

**The host whose receive queue/app reads must be checked is client C**, not S—even if the user reports "the server stopped sending." Behind a reverse proxy, "client" may actually be the proxy, CDN node, or intermediary **receiving TCP data from upstream**. Always identify **who advertises Window=0 on each TCP leg**.

Common client-side backpressure sources: blocking file writes, disk I/O, CPU scheduling, threads stuck off-socket, overloaded proxies, OS receive buffer management, or resource-throttled containers. **Window=0 does not separate these causes by itself**; inspect socket-level and application evidence.

## 14. Using TCP Graphs While Respecting Their Limits

In Wireshark, graphs under **Statistics → TCP Stream Graphs** (names/options vary by version) assist analysis:

- **Time-Sequence:** sent byte ranges, ACK progression, retransmissions, and stall intervals.
- **Throughput:** data rate per interval; distinguish real link limits from application-limited behavior.
- **RTT:** estimated from segment ACKs when enough samples exist; affected by delayed ACKs, timestamp sources, and sampling.
- **Window/receive window trend:** where supported by Wireshark, tracks advertised window over time.

**Never treat a throughput drop to 0 as proof of congestion.** Legitimate zero window also halts sender transmission. **Never treat rising RTT as root cause** without checking delayed ACKs, capture drops, and tool artifacts. Pair graphs with raw TCP Window, SEQ/ACK, zero-window probes, and OS telemetry from sender/receiver.

## 15. Inspecting a Linux Receiver: Socket Queues and Application

To confirm the receiver genuinely isn't draining data fast enough, inspect **the exact host advertising Window=0**, in the right network namespace and during the incident window.

On Linux, read-only inspection commands:

~~~bash
date -Is
ss -s
ss -tinm state established '( sport = :443 )'
cat /proc/net/sockstat
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
~~~

Filtering port 443 assumes an **HTTPS server receiving uploads**; if the client is the receiver, filter on the client's local/remote socket ports instead. **`ss -tinm`** can surface `rtt`, `rto`, `cwnd`, `retrans`, receive/send buffers, and `skmem` depending on flags/kernel; not every kernel outputs identical fields or labels. **`Recv-Q`** on an established TCP socket generally indicates bytes queued waiting for the application to read, though exact semantics depend on OS/context; never convert `Recv-Q` directly into wire receive window via a rigid formula.

Fields to correlate:

| Vantage | Metric or Log | Question |
| --- | --- | --- |
| Receiver host | Socket Recv-Q, memory/skmem, receive buffer state | Is the application draining data quickly enough? |
| Receiver process | Thread state, event loop latency, blocking reads, CPU and memory pressure | Did the app pause reading temporarily? |
| Receiver storage | Disk I/O, fsync, upload buffering | Is socket reading backpressured by slow writes? |
| Sender host | TCP cwnd, rtt, rto, retrans, bytes-in-flight if available | Is the sender rwnd-limited or congestion-limited? |
| Network | Interface drops/errors, queues, firewall/session logs | Any packet loss/ACL hits along any hop? |

**Do not run `sysctl` to enlarge `tcp_rmem`/`tcp_wmem` the moment you see zero window.** Those settings do not diagnose root cause; application buffering, cgroup memory limits, process scheduling, and backend dependencies may be the true bottleneck. Enlarging buffers cannot fix slow socket reads—larger buffers sometimes merely delay when backpressure hits.

### Inside Containers and Kubernetes

If the server runs in a pod, verify whether TCP termination/receive buffering sits in the **pod process**, a sidecar proxy, or host NAT. Host `Recv-Q` for an unrelated socket does not reflect the real stream; a pod and an Envoy sidecar form two separate TCP sessions. Target the exact namespace, pod, PID/port, and request ID within authorized access; never restart/delete pods just to clear zero-window events.

## 16. Linux Sender: Inspecting `cwnd`, RTT, and Retransmissions

On the host **transmitting the slow data**:

~~~bash
date -Is
ss -tinm state established '( dport = :443 )'
nstat -az
ip -s link show
~~~

That filter assumes a client uploading to TCP/443; for downloads, the sender is the server and normally needs local source port 443. **`nstat -az`** reports host-wide aggregate counters; never attribute a global retransmission counter directly to one stream. Capture snapshots before and during the error window, correlating per flow using app/`TCP_INFO` telemetry if available.

Specifically:

- **`cwnd`** from `ss`/`TCP_INFO` reflects **sender-side** state at measurement time and often uses segment units depending on output. Never equate it with values parsed from TCP headers by Wireshark.
- **`rtt` and `rto`** highlight delay/timer shifts; high RTO does not always prove network congestion.
- **`retrans`** should separate retransmissions occurring when `rwnd` is open from zero-window persist behavior and other phases.
- If wire `rwnd` stays positive, sender `cwnd` drops, ACK/SACK gaps appear, and router drop counters climb, **congestion/loss** is the stronger candidate.
- If `rwnd` drops to 0, the sender pauses data and sends only probes, and ACKs cannot advance until the receiver grants window, prioritize **flow control** in that interval.

**Never plug `min(cwnd,rwnd)` into a naive formula to predict exact throughput from a single snapshot.** TCP also depends on RTT, pacing, app writes, window updates, congestion-control algorithms, link shaping, and proxies.

## 17. Windows: Checking Sockets, Adapters, and TCP Settings

In Windows PowerShell:

~~~powershell
Get-Date -Format o
Get-NetTCPConnection -State Established |
  Where-Object { $_.LocalPort -eq 443 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess,State
Get-NetAdapterStatistics
Get-NetTCPSetting
netsh interface tcp show global
netstat -s -p tcp
~~~

These commands are **observational**; some require elevated privileges and can return verbose or OS-version-dependent output. **`Get-NetTCPConnection` does not expose per-socket receive queues or `cwnd` like specialized kernel telemetry**; rely on application telemetry, authorized ETW/Windows networking diagnostics, or relevant performance counters.

**Receive Window Auto-Tuning** manages Windows receive buffers; seeing its enabled state does not explain why a specific socket advertised zero window. Check process load, event loops, disk, memory, NIC drivers, and verify the exact flow. Never disable auto-tuning system-wide as a random trial.

If a Windows client calls an API through a corporate proxy, analyze ZeroWindow on the TCP connection to the proxy; backend packets belong to a separate session. Always record **OwningProcess**, remote IP/port, proxy, and timestamp.

## 18. Captures and `tshark`: Data to Preserve for Wireshark Verification

A scoped TCP capture on a Linux client:

~~~bash
sudo tcpdump -i eth0 -nn -s 128 -c 600 \
  -w /secure/incident/zero-window-client.pcap \
  'tcp and host 203.0.113.80 and port 443'
~~~

If authorized on the server, capture the matching flow on its active interface:

~~~bash
sudo tcpdump -i ens192 -nn -s 128 -c 600 \
  -w /secure/incident/zero-window-server.pcap \
  'tcp and host 192.0.2.10 and port 443'
~~~

Addresses and file paths are illustrative. With NAT, **the server filter must match the post-SNAT IP**. If a reverse proxy terminates TCP, capture both legs or use request logs to link them. **`-s 128`** can truncate headers/options when extension headers or tunnels are present; choose snaplen per analytical need and access policy. Full-payload captures can hold secrets; capture payloads only when needed and authorized.

### Extracting Analyzed Events from PCAPs

~~~bash
tshark -r /secure/incident/zero-window-server.pcap \
  -Y 'tcp.analysis.zero_window or tcp.analysis.zero_window_probe or tcp.analysis.window_update' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.seq_raw -e tcp.ack_raw \
  -e tcp.window_size_value -e tcp.window_size
~~~

This command **only reads the PCAP**. Field names and labels vary by Wireshark/tshark version, especially when SYN/handshake is absent for scaling. To filter retransmissions:

~~~bash
tshark -r /secure/incident/zero-window-server.pcap \
  -Y 'tcp.analysis.retransmission or tcp.analysis.fast_retransmission or tcp.analysis.duplicate_ack' \
  -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.seq_raw -e tcp.ack_raw -e tcp.len
~~~

In reports, document **display filter, timezone/epoch convention, Wireshark version, capture loss counters, window scaling evidence, and stream identifier**. Never present `tshark` summary fields alone as proof if most pre-incident traffic was uncaptured.

## 19. Correlating Dual-Ended Captures by TCP Sequence

~~~text
Client C (192.0.2.10:51520)
    |
    | C1: sends TCP DATA seq=5001 len=1448
    |
  Firewall / WAN / NAT
    |
    | C2: did server receive seq=5001 len=1448?
    |
Server S (203.0.113.80:443)
    |
    | C2: ACK + Window=0 or ACK + Window>0?
    |
    | C1: did client receive matching ACK/Window Update?
~~~

Fields to match: original 5-tuple, translated tuple if NATed, TCP SYN ISN, raw SEQ/ACK, TCP options, segment lengths, and timestamps with stated uncertainty. If C1 shows data that C2 never sees, rule out **capture drops, bad filters, TSO/GRO, and asymmetric routing**, then measure at the firewall/WAN. If C2 receives data and emits ACK/Window=0 and C1 receives that exact ACK, the receiver closed its window in that session—**the data packet was not lost**.

### Clock Caution

Two PCAPs are not automatically UTC-synchronized. When simply verifying whether data arrived, **raw SEQ/ACK and window values** are far more reliable than one-way timestamp differences. To measure transit time from C1 to C2, include NTP/PTP offset/uncertainty with timestamp sources, or report explicit error bounds. **Never subtract raw timestamps and claim a router adds 2 ms delay when clocks are skewed by ±10 ms.**

## 20. Zero Window Can Be a Secondary Consequence of Packet Loss

A real network fault can occur **before** the receiver emits Window=0. For instance, a dropped data segment leaves the receiver holding only later out-of-order byte ranges. Non-contiguous bytes occupy the receive buffer; because the application cannot read past the missing gap, receive queue pressure builds and the receiver advertises a shrinking or 0 window.

~~~text
T0: C sends seq 1001 len 1000 → dropped before S
T1: C sends seq 2001 len 1000 → S buffers out-of-order, sends SACK
T2: More out-of-order data arrives, filling receive buffer
T3: S advertises small Window then Window=0
T4: C retransmits lost data, S fills gap and can reopen window
~~~

**Implication:** Seeing Zero Window in Wireshark **does not automatically mean a slow app is the root cause**. If **loss/SACK gaps** preceded ZeroWindow, packet loss likely triggered receive-buffer pressure. If zero loss preceded it, slow app consumption remains the prime suspect.

To separate them, capture a full timeline **from before the window dropped**, not merely during the stall:

- Were there missing byte ranges/SACK gaps before zero window?
- Had the server ACKed all prior bytes cleanly before closing the window?
- Do receive-queue/app logs show a stalled reader or a buffer clogged with out-of-order segments?
- In what order did sender retransmissions and Window Updates occur?
- Did intermediate hops report rising drops/queues in the same window?

**Multiple mechanisms can overlap.** Strong reports distinguish "the immediate mechanism that paused the sender for 3 seconds" from "the underlying root cause that filled the buffer or kept bytes from arriving."

## 21. Factors That Skew or Blind Wireshark Analysis

| Noise Source | Misleading Symptom | Verification Check |
| --- | --- | --- |
| Mid-session capture, missing SYN/WS | Calculated Window unknown | Capture full handshake; mark unknown scale |
| Sender TSO/GSO | Giant packets/segments in host PCAP | Wire capture, NIC offload counters, SEQ |
| Receiver GRO/LRO | Coalesced packets; mismatched packet counts | Compare byte ranges instead of frame counts |
| Capture drops | False Lost Segment/Out-of-Order flags | tcpdump drops, buffer/SPAN, filters |
| Missing NAT mapping | Server appears missing target tuple | Inspect translation logs and post-NAT IP/port |
| L7 proxy termination | Mismatched sequence numbers | Link two TCP sessions via request ID |
| Checksum offload | "Bad checksum" on host capture | Check offload, capture closer to wire |
| Time skew between C1/C2 | Negative latency or inverted order | UTC offset/uncertainty, raw sequence |
| Filtering payload-only TCP ACKs | Misses critical window updates | Never capture/filter strictly `tcp.len > 0` |
| One-way capture filter | Sees DATA only, misses ACK/Window=0 | Capture both source and destination port |
| IPv6/HTTP3 | TCP filter empty while app works | Check AAAA, UDP/QUIC/proxy |

**Especially important:** a capture keeping only **`tcp.len > 0`** drops **ACK-only Window=0** and **Window Update** frames, rendering flow control completely invisible. When capturing or filtering for zero window, retain ACK/control packets, not only data payloads.

## 22. Scenario A — Upload Stalls Because Server Fails to Drain Socket

**Hypothetical context:** Client C sends a large POST to server S; TCP establishes fast, yet the upload pauses for 4 seconds.

~~~text
S → C: ACK, calculated receive window drops 65536 → 8192 → 0
C → S: pauses new data, sends ZeroWindowProbe
S → C: Probe ACK, Window=0
S process: Recv-Q grows, socket-reading thread blocked on disk I/O
S → C: WindowUpdate >0 once disk write clears
C → S: data resumes
~~~

**Immediate mechanism:** S's receive window closed for C→S, pausing the sender per TCP flow control. **Root cause to verify:** disk I/O, thread scheduling, and app buffering/backpressure via time-aligned process logs/metrics. Never blame router congestion solely from throughput hitting 0 without loss/queue evidence.

**Design-level fix:** Fix app read/write paths and concurrency, monitor `Recv-Q`, and consider buffer tuning only after profiling, approval, and rollback planning.

## 23. Scenario B — Download Stalls Because Client Stops Consuming

**Hypothetical context:** Server S serves a large file. Client C downloads using an app with a slow file writer.

~~~text
C → S: ACK + Window=0
S → C: ZeroWindowProbe
C → S: Probe ACK Window=0
C app: disk writer blocked, receive queue fills
C → S: WindowUpdate >0
S → C: data resumes
~~~

**Immediate mechanism:** Client C is the **receiver advertising zero window** for the S→C download, not server S "out of send buffer." If `curl` from another client downloads smoothly, that contrast points toward client/app/disk differences. Still inspect the actual TCP session rather than generalizing from one overloaded client to all users.

## 24. Scenario C — Network Loss While Receive Window Stays Open

**Hypothetical context:** Server S steadily advertises calculated Window=65535; sender C experiences SACK gaps and retransmissions; WAN link shows rising queue drops; sender `TCP_INFO` shows `cwnd` shrinking.

**Evidence:**

~~~text
S receive window: continuously > 0 throughout error window
S: missing data seq=...; SACK reports later blocks received
C: fast retransmit/RTO and cwnd decreases
WAN: interface drop counters rise in exact window affecting traffic to S
~~~

**Primary suspect:** Network loss/congestion, not Zero Window at S. Even so, aggregate queue-drop counters must be matched by interface/destination/time and dual-ended captures before blaming a specific hop. Positive Window>0 also does not mean unlimited sending: **`cwnd` still constrains flight size**.

## 25. Scenario D — Lost ACK Forces Client Retransmission Despite Server Receipt

**Context:** C sends DATA seq=1001 len=1000; S receives it and sends ACK=2001, which never reaches C; on timeout C resends seq=1001.

**Interpretation:** Wireshark at C flags a retransmission; S's PCAP confirms original data arrived. The **S→C ACK path** or C's capture is suspect, not forward C→S data loss. If S also advertises Window=0 at another point, separate the timelines; **ACK loss and zero window** can coexist without being the same mechanism.

## 26. Scenario E — Segment Loss Precedes Zero Window

**Context:** WAN drops data seq=1001; S receives seq=2001 and 3001, sends SACKs, and its receive buffer fills with out-of-order segments; Window subsequently drops to 0.

**How to conclude:** While Window=0 holds, S throttles new data; **however, you must not call "slow-reading app at S" the root cause** if packet loss/SACK gaps preceded it and drop counters corroborate loss. Investigate both the C→S path and receive buffer, identifying the initial trigger in the chain.

## 27. Scenario F — Window Full Is Not Zero Window

**Context:** Wireshark tags Window Full on a C→S packet. S continues ACKing, advertising Window=16384 and then Window Update=65536; zero Window=0 packets appear.

**Conclusion:** The sender temporarily filled the currently advertised window, yet **there is no evidence the receiver closed `rwnd` to 0**. If throughput is merely RTT-bound, check window size, ACK pacing, receiver autotuning, app-limited writes, or congestion. Never adjust MTU or buffer sizes solely because of a Window Full label.

## 28. Scenario G — Proxy Creates Backpressure Across Two TCP Sessions

**Context:** Client uploads through an ingress proxy. Client↔proxy shows Window=0 because the proxy accepts data without forwarding upstream; proxy↔backend shows retransmissions due to WAN or a slow backend.

**Diagnosis:** Capture **both separate TCP sessions** and inspect logs for upstream requests, backend IDs, queues, and buffers. Proxy→client Window=0 may be a **downstream symptom** of upstream congestion/failure. Enlarging client receive buffers cannot fix proxy backpressure; conversely, you lack evidence to blame the backend without inspecting the upstream flow.

## 29. Scenario H — QUIC/HTTP3 Misdiagnosed Using TCP Filters

**Context:** App reports an HTTP/3 download stalled; Wireshark filter `tcp.analysis.zero_window` returns zero packets.

**Conclusion:** QUIC runs on **UDP**, having no TCP receive window, Zero Window Probes, or `tcp.analysis` flags. Inspect UDP/QUIC, connection IDs, QUIC flow control, loss/PMTUD, and endpoint logs. Do not apply TCP window scaling rules to QUIC.

## 30. Decision Workflow Before Changing Configuration

~~~mermaid
flowchart TD
  A["TCP slow / stalled"] --> B["Identify exact TCP session and data direction"]
  B --> C["Read SYN scaling, raw Window Value, SEQ/ACK timeline"]
  C --> D{"Did receiver advertise Window=0?"}
  D -->|Yes| E["Inspect ZeroWindowProbe and WindowUpdate"]
  D -->|No| F["Inspect cwnd/SACK/retrans/RTT, Window Full"]
  E --> G{"Did SACK gaps/loss appear before or after Window=0?"}
  G -->|Before| H["Prioritize receiver app/Recv-Q/backpressure"]
  G -->|After| I["Investigate network loss then receiver buffering"]
  F --> J["Check congestion/loss, app-limited, proxy"]
  H --> K["Correlate dual-ended captures and socket metrics"]
  I --> K
  J --> K
  K --> L["Conclude mechanism with bounds and evidence"]
  L --> M["Targeted fix, approval, rollback, acceptance test"]
~~~

**Action checklist:**

1. **Pinpoint user failure:** upload/download, request ID, timestamp, DNS A/AAAA, IP/port, TCP vs. QUIC.
2. **Map TCP termination:** client/server, NAT, L7 proxy, TLS termination, and actual sessions.
3. **Capture complete handshake:** SYN/SYN-ACK and Window Scale **in each direction**; mark unknown if missing.
4. **Identify Window=0 advertiser:** source IP/port, throttled data direction, and Window Size Value.
5. **Trace timeline:** Window drop, ZeroWindowProbe/ACK, WindowUpdate, and resumption of TCP data.
6. **Verify seq/ACK/SACK:** did missing byte ranges or ACK loss precede ZeroWindow?
7. **Check receiver host:** `Recv-Q`, memory, app read rate, CPU/disk/worker pools.
8. **Check sender host:** `cwnd`, RTT, RTO, retransmissions, and app pacing if telemetry exists.
9. **Compare dual-ended captures:** 5-tuple/NAT mappings, capture drops, NIC offload, clocks, and return path.
10. **Review network evidence:** firewall ACL/session logs, interface drops, congestion/QoS, MTU/PTB.
11. **Separate layers:** TLS errors, HTTP 413/503/429, HTTP/2 flow control, or gRPC status differ from TCP `rwnd`.
12. **Remediate with approval:** fix the proven root cause, save snapshots, define rollback, and re-measure under equivalent conditions.

## 31. Distinguishing TCP Window from HTTP/2 and gRPC Flow Control

An HTTP/2 connection maintains **HTTP/2-layer flow control** per connection and per stream. gRPC over HTTP/2 can hit backpressure **even while the TCP receiver window remains positive**. Conversely, TCP Window=0 stalls all multiplexed streams in that direction on that TCP connection, even if HTTP/2 stream windows still have credit.

| Signal | Control Layer | Verification Method |
| --- | --- | --- |
| TCP Window Size Value=0 | TCP receive-window flow control | Raw TCP PCAP, socket `Recv-Q` |
| Sender TCP `cwnd` drops | TCP congestion control | Sender telemetry and path evidence |
| HTTP/2 `WINDOW_UPDATE` | HTTP/2 connection/stream flow control | HTTP/2 logs/frames when authorized |
| gRPC status `DEADLINE_EXCEEDED` | RPC deadline expired | gRPC logs, traces, TCP/TLS timeline |
| HTTP 413 / body size limit | Reverse proxy/app HTTP policy | HTTP status and server logs |

**Do not confuse HTTP/2 `WINDOW_UPDATE` with Wireshark's TCP Window Update.** They operate at different layers, have different scopes, and do not correspond one-to-one. In TLS 1.3, HTTP/2 frames are encrypted on the wire; authorized endpoint/proxy telemetry is needed to inspect stream-level flow control.

## 32. Evidence-Based Remediation Options

| Strong Evidence | Candidate Remediation | Risk of Guessing |
| --- | --- | --- |
| Prolonged Receive Window=0; receiver app not draining | Improve reader/worker throughput, reduce blocking I/O, app backpressure | Enlarging TCP buffers merely masks symptoms |
| Receive buffer policy suboptimal after profiling | Controlled buffer/autotuning adjustment | Wastes RAM; affects many sockets and latency |
| Sender `cwnd` drops alongside path queue drops and SACK gaps | Address congestion, shaping/QoS, capacity, or routing | Enlarging receive buffers won't fix path drops |
| Return-path ACK loss | Fix routing/firewall/MTU/drops on that specific hop | Blaming the wrong data transmission direction |
| ZeroWindow following out-of-order/loss | Fix loss first, then monitor receive buffers | Tuning the app hides a WAN fault |
| Proxy accepts data without pushing upstream | Check proxy upstream pool, queues, backend capacity | Tuning the client won't affect the proxy |
| HTTP/2 stream window stalled while TCP `rwnd` positive | Fix HTTP/2/gRPC flow-control and stream consumers | Changing TCP `sysctl` won't affect HTTP/2 layer |

Never run **`sysctl -w`**, disable TCP autotuning, swap congestion-control algorithms, flush connection state, restart proxies, or modify firewalls merely to "make zero window go away." Such actions destroy evidence, drop live sessions, or destabilize other workloads. For emergency mitigation, record snapshots, change ID, owner, rollback plan, and expected impact.

### Post-Fix Acceptance Criteria

- Previously failing live requests **succeed** under matching load and source conditions.
- Window=0 duration/frequency drops as expected **when flow control was the target issue**—not merely hidden by changing capture filters.
- TCP throughput, RTT, SACK/retransmissions, and receive queues progress cleanly.
- For network loss, interface/queue drops decrease on the targeted path; never judge from out-of-scope global counters.
- HTTP/TLS/gRPC statuses, response latency, error rate, and user SLOs improve.
- Verified across upload/download, client/proxy/backend, and affected topology branches.

## 33. Zero Window and Congestion Analysis Report Template

~~~text
Incident ID / ISO 8601 timestamp, timezone:
Application, operation, upload/download, error rate:
DNS A/AAAA, actual IP:port, TCP/UDP/QUIC, route:
NAT/proxy/tunnel, TCP session count, and capture points:
Wireshark version, capture interface, filter, snaplen:
PCAP start/stop, capture drops, TSO/GRO, clock sync:
TCP stream ID per file and actual 5-tuples:
SYN/SYN-ACK: Window Scale of C and S:
Peer advertising Window=0, raw Window Size Value:
Calculated window, ACK/SEQ, TCP payload length:
Timestamps of Window drop, ZeroWindowProbe, Probe ACK:
Timestamps of WindowUpdate, data/ACK resumption:
Were SACK gaps/retransmissions before or after ZeroWindow?:
Sender cwnd/RTT/RTO/retrans telemetry if available:
Receiver Recv-Q/buffers, app read/CPU/disk metrics:
Dual-ended and return-path captures, NAT mappings:
Firewall/route/MTU/interface queue-drop counters:
TLS/HTTP/HTTP2/gRPC timeline and request ID:
Control group, data direction, and time window:
Hypotheses, falsifying evidence, and confidence level:
Immediate mechanism and verified root cause (if established):
Approved mitigation, rollback, post-fix verification:
Owner, completion criteria, and preventive monitoring:
~~~

**Example insufficient conclusion:**

> "Wireshark logged TCP ZeroWindow during an HTTP upload session along with retransmissions on the same stream. Have not yet established exact event order or which application receives the TCP data. Need to verify Window Scale, Window=0 packet source, preceding SACK/ACKs, and receiver `Recv-Q`."

**Example verified immediate mechanism:**

> "In TCP session C→S at 10:15, S sent ACK Window=0 as its receive queue filled. C paused new data and sent ZeroWindowProbes; S emitted WindowUpdate after the process drained buffers, and C resumed transmission. During the pause, dual-ended captures showed zero missing data bytes and no matching WAN drop counters. Immediate mechanism is receiver-side TCP flow control at S; root cause of blocked app reading requires checking thread/disk logs."

## 34. Self-Practice Exercises and Answer Hints

### Exercise 1 — Which Side Ran Out of Window?

In an upload flow C→S, packet S→C carries ACK Window=0. Which host is the receiver throttling the upload?

**Hint:** Server S. The Window field in a packet sent by S advertises S's capacity to receive data from C, not S's capacity to send data.

### Exercise 2 — Bidirectional Window Scale

Client SYN WS=7, server SYN-ACK WS=8; post-handshake, server sends Window Size Value=256. Approximately what window is the server advertising?

**Hint:** `256 × 2^8 =` **65,536 bytes**. Do not apply the client's WS=7 to windows advertised by the server.

### Exercise 3 — Missing SYN in PCAP

Capture starts mid-session; Wireshark shows Window Size Value=1024 with unknown scale factor. Can you conclude calculated window=1024?

**Hint:** Not yet. You need SYN/SYN-ACK or scale evidence; only Window Size Value=0 remains unambiguously 0.

### Exercise 4 — Does Window Full Mean Zero Window?

Wireshark tags Window Full on a data packet while the receiver advertises Window=16384 and updates to 65535. Was Zero Window definitely hit?

**Hint:** No. Window Full infers in-flight data hit the known advertised window; only a packet from the receiver carrying raw Window=0 confirms Zero Window.

### Exercise 5 — Are Probes Lost Packets?

Sender emits several Zero Window Probes while receiver Window=0. Should each probe be counted as a congestion-driven TCP retransmission?

**Hint:** No. Probes belong to the persist mechanism checking window reopening; separate them from loss/RTO data retransmissions.

### Exercise 6 — Stalled Download

Server S sends a file; client C sends ACK Window=0. Which host should you check first for high receive queue / slow app reads?

**Hint:** Client C, the receiver of S→C. Also check whether C is actually an intermediate proxy/gateway.

### Exercise 7 — Where Does Congestion Window Come From?

Wireshark shows rising RTT and many retransmissions while receiver Window remains >0. Can you read exact `cwnd` from the TCP header?

**Hint:** No. Use sender telemetry like `ss`/`TCP_INFO`, combined with path drops, SACK, and RTT to evaluate congestion/loss.

### Exercise 8 — Loss Preceding Zero Window

SACK gaps appear before the receiver Window drops to 0, as the server buffer fills with out-of-order segments. Can you declare slow app reads the root cause?

**Hint:** No. Packet loss can cause buffer pressure and secondary zero window; investigate packet loss first alongside app read behavior.

### Exercise 9 — Retransmission from Lost ACK

Sender retransmits seq=1001, yet receiver PCAP received original data and sent ACK=2001. What path needs isolating?

**Hint:** Return-path ACK or capture drop; do not assume forward data was lost.

### Exercise 10 — Payload-Only Capture Filter

You apply `tcp.len > 0` and see no Window Updates. Can you conclude the receiver never updated its window?

**Hint:** No. Window Update and ZeroWindow typically travel on payloadless ACKs; the filter hid the critical packets.

### Exercise 11 — Linux `Recv-Q`

Server advertises Window=0, `Recv-Q` grows, and app threads block on disk writes. Separate immediate mechanism from root-cause hypothesis.

**Hint:** Immediate mechanism is TCP receiver flow control; candidate root cause is slow socket draining due to disk/worker blocking, requiring logs/metrics to confirm.

### Exercise 12 — Proxy Uses Separate TCP Sessions

Client↔proxy shows Window=0 while proxy↔backend shows TCP retransmissions. Why can't you compare raw SEQ directly across both PCAPs?

**Hint:** The proxy terminates TCP and opens an independent upstream session. Link them via request ID/proxy logs and analyze each session separately.

### Exercise 13 — HTTP/2 `WINDOW_UPDATE`

App logs show HTTP/2 `WINDOW_UPDATE` yet Wireshark shows no TCP Window Update. Is there a contradiction?

**Hint:** No. HTTP/2 stream/connection flow control is separate from TCP receive-window flow control; the two need not align in timing or value.

### Exercise 14 — QUIC

The app actually uses HTTP/3 over QUIC. `tcp.analysis.zero_window` returns empty. Can you conclude there is no flow control/backpressure?

**Hint:** No. QUIC uses UDP and implements its own flow control; inspect UDP/QUIC logs instead of TCP Zero Window flags.

### Exercise 15 — "Zero Window Causes Packet Loss"

An operator sees Window=0 and rising router drop counters during peak hour and writes "zero window made the network drop packets." Rewrite accurately.

**Hint:** Document them as separate observations lacking proven causality. Build a timeline with traffic direction, flow-matched interface counters, dual-ended PCAPs, and socket/app logs to determine whether loss preceded or followed backpressure.

### Exercise 16 — Proper Acceptance Testing

After enlarging server receive buffers, Wireshark stops showing Zero Window, yet HTTP POST still times out and RTT/retransmissions rise. Is the incident resolved?

**Hint:** No. Verify real user actions, status/latency/SLO, sender `cwnd`, ACK progression, WAN counters, and logs. Hiding a Zero Window label does not prove the root cause was fixed.

## Takeaways

**TCP Zero Window is a signal advertised by the receiver to cap incoming data; it is neither the sender's congestion window nor proof of packet loss.** Identify **who sent Window=0**, verify Window Scale from SYN/SYN-ACK, track Window Updates and Zero Window Probes, and inspect timelines of **raw SEQ/ACK, SACK, and retransmissions**. If data loss preceded Zero Window, zero window may be a **secondary consequence** of out-of-order buffer pressure; if receiver Window stays open while sender `cwnd` shrinks and network drops rise, prioritize congestion/loss. Correlate Wireshark with socket `Recv-Q`, app/backend logs, sender `cwnd`/RTT, and dual-sided captures while accounting for NAT/proxies, offload, and capture drops. Only tune buffers, TCP policies, or network gear after confirming the mechanism, obtaining approval, planning rollback, and validating against real user workflows.
