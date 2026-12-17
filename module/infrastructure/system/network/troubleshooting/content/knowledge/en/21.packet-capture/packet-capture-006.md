# Simultaneous Dual-End Packet Capture with Correlatable Timestamps

Users report an HTTPS API occasionally hangs while sending data. The client engineer sees TCP retransmissions; the server engineer believes the server received the request and replied promptly. They compare two PCAP files: the client recorded SYN at **10:00:00.112**, while the server recorded the same SYN at **10:00:00.137**. Can they conclude network latency is 25 ms? **Not yet**: the two host clocks may be skewed, timestamps are stamped at different layers, and the two compared packets might not even be the same transmission.

This lesson belongs to the **Packet Capture** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to design **simultaneous dual-end captures**, record correlatable timestamps, match flows accurately across NAT/proxies, distinguish genuine packet loss from capture misses, and combine packet evidence with DNS, IP, routing, TCP, TLS, HTTP/gRPC, and logs to isolate root causes instead of changing configurations by guesswork.

Addresses in **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, hostname **api.example.test**, timestamps, and figures in this lesson are **illustrative examples**. Only run tools on authorized devices and flows; PCAPs can contain sensitive data.

## 1. Which Questions Do Two Observation Points Answer?

A capture at the source proves a packet **was observed at the source**; it does not by itself prove the packet traversed gateways or reached the destination. A capture at the destination proves a packet **was recorded at the destination**; it does not prove the response returned to the source. Dual captures can test:

- Did SYN leave the client and appear at the server?
- Did the server receive SYN and emit SYN-ACK, RST, or relevant ICMP?
- Did TCP data arrive, which byte ranges were ACKed, and did ACKs return?
- Did a large transfer stall due to packet loss, PMTU, TCP flow control, or slow application handling?
- How did DNS queries/responses, UDP datagrams, or TLS handshakes cross the two boundaries?
- Does the fault lie on the path or in the measurement tool, filter, timestamps, and offload?

~~~mermaid
flowchart LR
  A["C1: Client<br/>capture + socket log"] --> F["Firewall / NAT / WAN"]
  F --> B["C2: Server<br/>capture + app log"]
  A -. "Flow, clock, PCAP" .-> T["Correlation table"]
  B -. "Flow, clock, PCAP" .-> T
~~~

**Two points do not always pinpoint which hop dropped a packet.** If C1 has SYN and C2 does not, the fault could lie on any segment in between; additional capture points or device rules/counters/logs are needed to isolate it. A packet missing from a file can be **network loss or a capture miss**.

## 2. Identifying Both Ends of the Right Connection

A TCP connection is typically identified by:

\[
(\text{protocol},\ \text{source IP},\ \text{source port},\ \text{destination IP},\ \text{destination port})
\]

Non-proxied example:

~~~text
Client A: 10.20.1.10:51432
Server B: 203.0.113.80:443
Protocol: TCP IPv4
FQDN: api.example.test
Test: one approved GET /health
~~~

| Intermediate Component | What Client Capture May See | What Server Capture May See | Needed to Correlate |
| --- | --- | --- | --- |
| Pure L3 router | `10.20.1.10:51432 → B:443` | Same TCP IP:port | SYN/SEQ/ACK and timestamps |
| SNAT | `10.20.1.10:51432 → B:443` | `198.51.100.10:42001 → B:443` | NAT translation/session log |
| DNAT | `A:51432 → VIP:443` | `A:51432 → Real-server:443` | DNAT mapping and rule |
| TLS reverse proxy | `A:51432 → edge:443` | `Edge:39120 → backend:8443` | **Two TCP sessions**, proxy logs/request ID |
| VPN / overlay | Inner TCP tuple | Inner/outer or another NAT tuple | Tunnel mapping, interface, encapsulation |
| HTTP CONNECT proxy | A connects to proxy | Origin sees proxy IP | CONNECT logs and tunnel endpoints |

**Never apply client-session TCP sequence numbers to a reverse proxy's upstream session.** TCP/TLS termination creates a separate connection with its own ports, initial sequence numbers, retries, and timing. Verify topology before choosing filters and questions.

## 3. Recording Context So Both Measurements Share Conditions

Before capturing, agree on:

| Field | Example |
| --- | --- |
| Incident | INC-LAB-006 |
| Flow | Client A → api.example.test:443, TCP |
| Real addresses | DNS A/AAAA and exact IP picked during the test |
| Route | Source NIC, VLAN/VRF/VPN, gateway, NAT/proxy |
| Action | One approved test request tagged with request ID |
| Time window | 03:00:00–03:01:00 UTC |
| Capture C1 | Client `eth0`, pre-NAT |
| Capture C2 | Server `ens192`, post-NAT if applicable |
| Clocks | UTC, NTP/PTP source/offset/uncertainty per host |
| Limits | Filter, snaplen, duration, size, access controls |

**Starting captures in the exact same second is not mandatory.** What matters is that **both capture windows overlap** and contain the same event. One capture covering 10:00:00–10:01:00 and another covering 10:00:20–10:01:20 can still correlate a 10:00:45 request if metadata is sound.

Record **real source/destination IPs**: DNS/CDNs return multiple addresses, so a `ping` to IP A and `curl` to IP B do not test the same path. In dual-stack setups, verify whether the app actually used IPv4 or IPv6. With L7 proxies, record the actual TCP endpoints on each leg, not just the user-facing URL.

## 4. "Timestamp" Carries Multiple Distinct Meanings

| Concept | Meaning | Pitfall |
| --- | --- | --- |
| UTC reference | Common timeline desired for network-wide comparison | Not guaranteed unless host clocks are accurate |
| Wall-clock timestamp | Time value stamped onto a packet by the host | Can run fast/slow or jump during re-sync |
| Timezone | Offset converting UTC to display time | Not a physical clock offset |
| Timestamp resolution | Smallest unit representable in PCAP | Nanosecond resolution does **not** mean 1 ns accuracy |
| Clock offset | Difference between host clock and true UTC near capture time | Can drift within the measurement window |
| Clock uncertainty | Error bound on the offset | Determines if one-way delay can be measured accurately |
| Timestamping point | NIC, driver, kernel, or software | Each has different queuing/batching delays |
| Clock step/slew | Sudden jump or gradual speed adjustment during sync | Offset is no longer constant |

**NTP** can suffice for millisecond-to-multi-second analysis once offset/uncertainty are verified. For microsecond-scale measurements, consider **PTP or hardware timestamps synced to a shared time domain** and evaluate true error bounds; never treat "synchronized" status flags as a precision guarantee.

### Clock Offset Convention Used in This Lesson

Definition:

\[
o_i = t_{\text{clock of host }i} - t_{\text{true UTC}}
\]

If **\(o_i\) is positive**, the clock runs fast relative to UTC; if **\(o_i\) is negative**, it runs slow relative to UTC. Thus:

\[
t_{\text{UTC},i} \approx t_{\text{PCAP},i} - o_i
\]

Suppose the **exact same SYN** is observed:

| Point | Timestamp Recorded in PCAP | Offset vs. UTC | Estimated UTC |
| --- | --- | --- | --- |
| C1 client | 10:00:00.112 | +12 ms | 10:00:00.100 |
| C2 server | 10:00:00.137 | −8 ms | 10:00:00.145 |

The adjusted observed transit delay is **45 ms**, not 25 ms. If each host's offset carries **±3 ms** uncertainty, clock error alone adds a conservative **±6 ms** uncertainty to the difference between timestamps—before counting timestamping delay or mismatched packets.

\[
d_{\text{A→B}} \approx
  (t_{\text{B,PCAP}} - o_{\text{B}}) -
  (t_{\text{A,PCAP}} - o_{\text{A}})
\]

**Never assume two identical TCP SEQ numbers are automatically the same transmission**, since TCP retransmissions reuse sequence/byte ranges. Match flags, TCP options, IPs/ports, payload length, timing, NAT mappings, and retransmission context.

## 5. Uncertainty Bounds Latency Conclusions

A pcapng file storing 9 decimal digits while each host has ±5 ms clock offset **cannot reliably measure a 50 µs one-way delay**. If real one-way latency is 0.2 ms while combined clock uncertainty is much larger, subtracting raw timestamps can even yield negative latency.

Options when clocks lack sufficient accuracy:

- **Single-sensor RTT:** SYN→SYN-ACK or request→response on one clock needs no cross-host sync, though it combines both directions plus processing time.
- **Relative timing within one PCAP:** compare intervals between packets stamped by the same clock.
- **TCP sequence and ACK:** determine which byte ranges arrived without requiring exact one-way timestamps.
- **NTP/PTP telemetry:** record before/after offset/uncertainty and adjust with stated error bounds.
- **Shared-clock hardware capture:** when microsecond claims are truly necessary.

**RTT/2 does not automatically equal one-way delay.** Forward and return paths can have different routes, queues, tunnels, and policies. If client SYN→SYN-ACK measures **40 ms**, report it only as **handshake duration observed at client**; do not split it into 20 ms each way without proving path symmetry.

## 6. Linux: Record Clock Status Before and After Capturing

Read-only commands on authorized hosts:

~~~bash
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
date -Is
timedatectl status
~~~

If the host runs `chrony`:

~~~bash
chronyc tracking
chronyc sources -v
~~~

If running `systemd-timesyncd` and supported by the installed version:

~~~bash
timedatectl timesync-status
~~~

Record **NTP/PTP source, sync state, offset/error estimates, root delay/dispersion if available**, measurement timestamp, and tool. Interpret those metrics per implementation rather than treating every field as a strict absolute error bound.

**Never run `date -s`, `chronyc makestep`, `ntpdate`, or change timezones mid-capture.** Adjusting clocks introduces timeline jumps, breaks log correlation, and impacts services. If a clock step occurred during the window, document the event, split the analysis interval, and do not apply one fixed offset across the whole file.

## 7. Windows: Time and Capture Tools

PowerShell:

~~~powershell
Get-Date -Format o
(Get-Date).ToUniversalTime().ToString("o")
Get-TimeZone
w32tm /query /status
w32tm /query /source
w32tm /query /configuration
~~~

These are read-only checks; **do not run `w32tm /resync`** during an analysis window. When authorized, use Wireshark/Npcap or OS-appropriate built-in packet capture tools. Record OS build, capture driver, interface, timezone, timestamp source, and exact command/filter. Windows PowerShell may alias `curl`: call **`curl.exe`** when invoking the real curl binary.

Opening the same PCAP in two different timezones can shift displayed times by **7 hours** even when absolute timestamps match. Standardize on **UTC or `frame.time_epoch`**; timezone changes presentation only, not physical clock offset.

## 8. Linux: Simultaneous `tcpdump` Capture Commands

On client, once `eth0` and target are confirmed:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -B 4096 -c 500 \
  -w /secure/incident/inc-006-client.pcap \
  'tcp and host 203.0.113.80 and port 443'
~~~

On server, when **no NAT** applies:

~~~bash
sudo tcpdump -i ens192 -nn -s 0 -B 4096 -c 500 \
  -w /secure/incident/inc-006-server.pcap \
  'tcp and host 10.20.1.10 and port 443'
~~~

The path **`/secure/incident/`** is a placeholder: provision it beforehand per organizational policy and never write to public directories. **`-c 500`** stops after 500 captured packets, so busy flows can end early; size time windows/rotation and packet caps for live traffic rates. **`-s 0`** retains full packets, risking sensitive data exposure; use only when authorized and payload is required.

If the server sees a **post-SNAT IP**:

~~~bash
sudo tcpdump -i ens192 -nn -s 128 -c 500 \
  -w /secure/incident/inc-006-server-snat.pcap \
  'tcp and host 198.51.100.10 and port 443'
~~~

A **128-byte** snaplen cuts payload exposure but may truncate headers needed for some checks, especially with extension headers; document that limit. Use **unique filenames per run** to avoid overwrites. To catch PMTU ICMP from a router with a different IP than the server:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -c 600 \
  -w /secure/incident/inc-006-client-icmp.pcap \
  'icmp or icmp6 or (tcp and host 203.0.113.80 and port 443)'
~~~

**Do not filter ICMP solely by server source IP:** ICMP Fragmentation Needed / Packet Too Big can originate from an intermediate router. For IPv6, filter on the real IPv6 destination. For HTTP/3 QUIC, capture **UDP 443**, not just TCP.

## 9. BPF Capture Filters Differ from Wireshark Display Filters

| Question | Capture Filter (`tcpdump`/libpcap) | Display Filter (Wireshark) |
| --- | --- | --- |
| TCP 443 to one host | `tcp and host 203.0.113.80 and port 443` | `tcp.port == 443 && ip.addr == 203.0.113.80` |
| SYN without ACK | `tcp` | `tcp.flags.syn == 1 && tcp.flags.ack == 0` |
| TCP RST | `tcp` | `tcp.flags.reset == 1` |
| DNS UDP/TCP/53 | `port 53 and (tcp or udp)` | `dns` |
| ICMPv4 frag-needed | `icmp` | `icmp.type == 3 && icmp.code == 4` |
| ICMPv6 Packet Too Big | `icmp6` | `icmpv6.type == 2` |
| QUIC UDP 443 | `udp port 443` | `udp.port == 443` |

**`tcp.stream == 3` is not a BPF capture filter.** It is a file-local stream number assigned by Wireshark; identical stream numbers across two PCAPs **do not guarantee the same connection**.

### Seven Common Filter Mistakes

1. Server filters by **pre-NAT** client IP and misses the post-SNAT flow.
2. Using **`dst port 443`** drops server replies sourced from **`src port 443`**.
3. Capturing only IPv4 while DNS/app picks IPv6.
4. Capturing only TCP when the app uses UDP/QUIC or router ICMP errors are needed.
5. Filtering external origin IP while the app connects to an **HTTP proxy**.
6. Capturing host `eth0` while traffic crosses a VPN interface, container namespace, or different egress NIC.
7. Capturing on an L7 proxy and trying to match one TCP session straight across as if it were a pure router.

Before the main test, verify with one authorized request that your filter sees **both directions** of the target flow, then record verbatim filters in the report.

## 10. Inspecting Timestamps and TCP Fields with `tshark`

Read-only analysis of existing files, emitting no traffic:

~~~bash
tshark -r /secure/incident/inc-006-client.pcap \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags -e tcp.seq_raw -e tcp.ack_raw
~~~

Raw TCP sequence/ack field support can vary by Wireshark/`tshark` version; verify field availability in your tool docs if needed. For IPv6, add `ipv6.src`/`ipv6.dst`. **`frame.time_epoch`** expresses Unix epoch time, avoiding timezone confusion, though it **does not correct physical clock offset**.

Extracting SYN, FIN, and RST from a file:

~~~bash
tshark -r /secure/incident/inc-006-client.pcap \
  -Y 'tcp.flags.syn == 1 or tcp.flags.reset == 1 or tcp.flags.fin == 1' \
  -T fields -e frame.time_epoch -e tcp.flags \
  -e tcp.seq_raw -e tcp.ack_raw
~~~

**`-Y`** is an offline display filter; live capture filtering uses different syntax. In Wireshark you can view UTC/epoch times and per-packet deltas, yet **relative times in two files have different zero points**, so never subtract two relative times directly.

## 11. Matching the Same TCP Packet Across Two Points

Along a simple L3/NAT path, prioritize matching:

- IP/port after resolving NAT translations, protocol, and interface/direction.
- TCP SYN and **initial sequence number**, flags/options (MSS, Window Scale, SACK, TCP Timestamp).
- Raw **SEQ/ACK**, TCP payload length, and stream byte ranges.
- Offset-adjusted timestamps with uncertainty, avoiding false matches with retransmissions.
- IP ID/TTL/Hop Limit and checksums **as secondary clues only**, since hops modify them.

Non-NAT example:

~~~text
C1: SYN seq=100000, 10.20.1.10:51432 → 203.0.113.80:443
C2: SYN seq=100000, 10.20.1.10:51432 → 203.0.113.80:443
C2: SYN-ACK seq=800000, ack=100001
C1: SYN-ACK seq=800000, ack=100001
~~~

**Relative TCP sequence numbers** in Wireshark can shift if one file missed SYN; use raw sequence numbers or verify each direction's base. **TCP Timestamp option `TSval`/`TSecr` is not a Unix/UTC timestamp**; it is a TCP-stack tick counter and cannot substitute for NTP/PTP offsets.

| Field | Can Change in Transit? | How to Use |
| --- | --- | --- |
| IP/port | NAT can translate | Require mapping |
| Ethernet MAC | Changes across every router | Never use as end-to-end identifier |
| TTL / Hop Limit | Decrements per router | Helps identify hops |
| TCP SEQ/ACK | Usually preserved across L3/L4 NAT | Strong for matching byte ranges unless proxy/ALG alters |
| MSS option | Can be clamped | Compare pre/post tunnel |
| IP checksum | Changes with IP/TTL or NIC offload | Not a fault by itself |
| `frame.number`/`tcp.stream` | Local to each file | Never use as cross-file join key |

## 12. Matching UDP, DNS, ICMP, and QUIC

UDP has no TCP sequence/ACK. Use **5-tuple, payload size, transaction/request IDs where present, timing, and endpoint logs**.

Traditional DNS example:

~~~text
Client: 10.20.1.10:53000 → Resolver 192.0.2.53:53
DNS ID=0x12ab, QNAME=api.example.test, QTYPE=A
Resolver → Client: same ID, NOERROR, answer present
~~~

**16-bit DNS IDs can collide**; also match source port, resolver, QNAME/QTYPE, and time window. For DNS-over-HTTPS/DoT, PCAPs cannot read the DNS message; use authorized endpoint logs.

For ICMP Echo, identifier/sequence and payload help match probes; **control-plane ICMP may be rate-limited**, so never equate ping loss with TCP loss. For ICMP errors, routers quote the original IP packet: read the quoted header to match the flow.

For **QUIC/HTTP/3**, UDP source/destination can change during connection migration; visible QUIC connection IDs help correlate, while packet numbers and payloads are largely encrypted—use endpoint telemetry for deep analysis. Never use a TCP capture as evidence that QUIC sent no requests.

## 13. When Are Dual-End Captures Insufficient for One-Way Latency?

An essential limit:

~~~text
Clock C1 uncertainty: ±5 ms
Clock C2 uncertainty: ±5 ms
Adjusted timestamp delta: +3 ms
Clock uncertainty bound alone: up to ±10 ms
~~~

**You cannot claim a 3 ms true network delay** under uncertainty that large. Still, you can use **TCP SEQ/ACK** to prove whether data reached the server, **single-host RTT** to track trends, and application logs to isolate processing time.

If a clock stepped mid-capture, split the trace into separate intervals or switch timestamp sources. To measure microsecond one-way delay, use verified hardware timestamps/PTP—never "massage" timestamps in original PCAPs.

## 14. Security and Measurement Quality Before Loss Analysis

- **Captures can expose sensitive data:** unencrypted HTTP payloads, DNS names, private IPs, cookies, tokens, TLS metadata, user addresses. Enforce least privilege, tight filters, and short windows.
- **Keep original PCAPs intact:** add hashes per internal procedure, recording capturer, tool, date/time, filter, and storage path. Share only sanitized copies.
- **Too small a snaplen** cuts TCP options, ICMP quotes, or gRPC/HTTP headers. **Snaplen 0** captures full packets and may exceed security bounds.
- **Capture buffer/kernel drops** reflect capture-pipeline drops, not necessarily network packet loss.
- **SPAN/TAP and NIC offload** can omit one direction or distort observed segment sizes.
- **NTP resync/clock steps** warp timelines; document them instead of hiding them.
- **Never run stress tests/floods**, reset NICs, flush conntrack, or change MTU/firewall/time services just to "make captures clearer."

**Note:** on `tcpdump` exit, "packets received by filter" and "packets dropped by kernel" have libpcap/platform-dependent semantics. **`dropped-by-kernel=0` does not prove every wire packet was captured**; hardware, SPAN, sensors, and filters can still miss packets.

## 15. Distinguishing Network Loss from Capture Loss via Sequence/ACK

A TCP segment is retransmitted when the sender lacks timely ACK confirmation. Example:

~~~text
C1 client: DATA seq=1001 len=1448, UTC 03:00:01.000
C1 client: DATA seq=1001 len=1448, UTC 03:00:02.000 (retransmit)
C2 server: sees only the retransmission, UTC 03:00:02.042
C2 server: ACK=2449, UTC 03:00:02.044
C1 client: receives ACK=2449, UTC 03:00:02.083
~~~

If both captures span the full window with accurate filters, synchronized clocks, and negligible capture misses, this pattern **supports that the first data transmission never reached C2**. However, **loss of the initial ACK** also triggers retransmission. Check whether C2 received the first copy and sent an earlier ACK before classifying which direction failed.

| Signal | Reasonable Inference | Additional Check |
| --- | --- | --- |
| C1 sends data, C2 sees none | Suspect data never reached C2 | Capture drops/filter/path, intermediate capture point |
| C2 receives data and sends ACK, C1 misses ACK | Suspect return-path ACK fault | Capture near firewall/return path |
| C2 has all data, C1 keeps retransmitting | ACK loss or ACK delayed reaching sender | Compare ACK byte numbers, SACK, and retrans timing |
| C2 receives out-of-order data | Reordering or earlier packet lost | Check SACK, C1 sequence, and offload |
| C1 sees RST, C2 sent no RST | Middlebox/proxy may have forged reset | Policy logs and captures on both sides of middlebox |
| C1/C2 PCAPs have different packet counts | Insufficient alone to compute loss rate | TSO/GRO, filters, capture loss, NAT/proxy |

**Wireshark's "TCP Retransmission" label is an analyzer heuristic**, not a TCP header flag. Compare **raw SEQ, data length, cumulative ACK, and SACK**. Duplicate ACKs can also come from reordering rather than one-for-one packet loss.

### TCP Receive Window Is a Separate Case

If the receiver advertises **Window = 0**, the sender pauses data and sends zero-window probes; a stalled stream need not involve packet loss. Dual PCAPs confirm whether the server ACKed prior data and whether the receiver reopened its window. Correlate app logs, socket buffers, and CPU/disk if needed.

## 16. TCP Handshake and Reset: Separating Both Directions

| C1 Client | C2 Server | Evidence-Based Interpretation |
| --- | --- | --- |
| SYN sent repeatedly | No SYN seen | Suspect loss between C1/C2; rule out capture misses first |
| SYN sent | Server receives SYN, sends no SYN-ACK | Check server stack, listener, local firewall |
| SYN sent then times out | Server sends matching SYN-ACK | Suspect return path, NAT, routing, stateful firewall |
| Receives RST with server source IP | Server saw no SYN and sent no RST | Middlebox likely generated RST |
| Receives RST | Server received SYN and sent RST | Closed port / missing listener is a strong candidate |
| TCP established | HTTP still fails | Inspect TLS/HTTP, proxy/backend, and request logs |

When a firewall applies SNAT or DNAT, match **pre-/post-NAT tuples** so you do not falsely claim C2 "never saw SYN." A middlebox can forge RST with the server's source IP; proving who sent it requires **direct server capture plus firewall logs/actions**, not just inspecting one RST's TTL.

**Note on SYN retransmissions:** a retransmitted SYN keeps the same initial sequence number while IP ID, TCP timestamp value, and send time change. Match originals to retransmissions using full context—never subtract timestamps from two different SYN attempts and call it one-way latency.

## 17. NAT and Double NAT: Correlating Across Address Translations

Example:

~~~text
Pod: 10.244.2.7:53001 → 203.0.113.80:443
Node SNAT: 10.20.2.10:51020 → 203.0.113.80:443
Gateway SNAT: 198.51.100.10:42020 → 203.0.113.80:443
Server: sees remote peer 198.51.100.10:42020
~~~

To link pod and server PCAPs, you need **both mappings** valid at that exact timestamp. One NAT hop may preserve ports while another rewrites them; identical port numbers across two captures do not prove the same flow. If an LB or proxy terminates TCP, sequence spaces change too, requiring L7 session logs.

On a Linux gateway, inspect conntrack with authorized tooling and tight filters when helpful:

~~~bash
sudo conntrack -L -p tcp \
  --orig-src 10.20.2.10 --orig-dst 203.0.113.80
~~~

This command can be heavy on busy gateways and expose sensitive flows; verify version syntax support first. **Never dump the entire conntrack table** when targeted NAT session logs suffice. For managed appliances/cloud NAT, use provider mapping/flow logs.

## 18. HTTP/TLS/gRPC Proxies: Link Requests, Not Packets Across Layers

A reverse proxy creates two sessions:

~~~text
Client 10.20.1.10:51432 → Edge 192.0.2.10:443       (session #1)
Edge 192.0.2.10:39120 → Backend 203.0.113.80:8443  (session #2)
~~~

**No single TCP SYN passes straight through the proxy from client to backend.** The proxy accepts requests and opens/reuses independent upstream connections. To link C1 and C2:

1. Collect frontend access logs carrying **request ID/`traceparent`**.
2. Collect upstream connect/handshake, queue, retry, timeout, and backend ID logs.
3. Record HTTP version, `Host`/`:authority`, pre-/post-rewrite path, scheme, and method.
4. For gRPC, check service/method and **`grpc-status` in trailers**, not just HTTP status 200.
5. Align timestamps after confirming whether logs emit at request start, end, or buffer flush.

TLS hides many HTTP fields in passive PCAPs. **Never enable TLS decryption or harvest secrets** without authorization; endpoint or proxy logs/telemetry normally suffice to link requests. An HTTPS 502 generated by the proxy before calling the backend is not evidence of "lost TCP packets" toward the backend.

## 19. ICMP, UDP, and QUIC in Dual-End Comparisons

**ICMP errors** usually originate from intermediate routers, so their source IP is not the server's. For example, IPv4 **Type 3 Code 4** signals fragmentation needed; IPv6 **Type 2** signals Packet Too Big. Capture both TCP/UDP and relevant ICMP, reading the **quoted original IP header** to link flows. Blocking required ICMP causes Path MTU black holes even while small SYN/ACKs succeed.

**UDP DNS** requires matching source/dest, ports, DNS ID, and question; queries may retry with the same ID on a different port. **QUIC** runs over UDP and uses connection IDs across migration when observable, though packet numbers and payloads are largely encrypted—use endpoint telemetry for deep analysis. Never treat a TCP capture as proof QUIC failed to send.

| Flow Type | Useful Join Keys | What to Avoid |
| --- | --- | --- |
| TCP | Tuple + raw SEQ/ACK + flags + options | Matching identical `tcp.stream` across files |
| UDP/53 DNS | Tuple + DNS ID + QNAME/QTYPE + time | Relying on 16-bit DNS ID alone |
| ICMP Echo | ID/sequence + target + payload/time | Equating ping loss with app packet loss |
| ICMP errors | Type/code + quoted original packet | Filtering all ICMP by server IP |
| QUIC | UDP tuple + connection ID / endpoint logs | Applying TCP MSS/SEQ to QUIC |
| L7 proxy | Request ID/trace ID + upstream logs | Treating two TCP sessions as one |

## 20. Adding Midpoint Captures When Two Ends Narrow It Only to "Somewhere in Between"

~~~mermaid
flowchart LR
  C1["C1 Client"] --> S["Switch / gateway"]
  S --> C2["C2 Firewall inside"]
  C2 --> F["Firewall / NAT"]
  F --> C3["C3 Firewall outside"]
  C3 --> W["WAN / tunnel"]
  W --> C4["C4 Server"]
~~~

| Seen At | Absent At | Cautious Conclusion |
| --- | --- | --- |
| C1 | C2 | Investigate client L2/gateway, SPAN/filter at C2 |
| C2 | C3 | Investigate firewall ACL/NAT/routing, offload/capture at C3 |
| C3 | C4 | Investigate WAN/tunnel/server NIC; return route not yet implicated for forward packet |
| C4 server sends SYN-ACK | C1 misses it | Investigate return path, state/NAT/HA, and captures |
| C4 received/ACKed full request | App still replies slowly | Prioritize backend/TLS/HTTP/proxy processing and response path |

If C2 sees SYN and C3 does not, **do not immediately conclude a firewall DROP**. C3 could be on the wrong interface, capturing one direction only, or affected by hardware offload. Check rule hit/drop counters, session logs, and mappings at the matching timestamp. With corroborating evidence, you can report the direct mechanism as DROP on F; establishing why the rule exists still requires change history.

## 21. Scenario A — SYN Seen at Source, Missing at Destination

**Context:** Client A to server B:443 times out. C1 shows SYN and retransmissions; C4 shows no SYN for that flow.

~~~text
C1: SYN seq=100000 at UTC 03:00:00.100
C1: SYN retransmit at UTC 03:00:01.130
C4: no SYN seen for verified tuple
C1/C4: capture drop counters recorded, no C2/C3 yet
~~~

**Observation:** SYN present at source, absent at destination capture. **Insufficient to specifically declare a firewall DROP.** Check filters, IPs/NAT, NIC/SPAN drops, and alternate routes; gather captures and logs around firewall/WAN. If C2 sees SYN and firewall F logs a DROP matching tuple/time while C3 misses it, attributing the mechanism to F becomes well-supported.

## 22. Scenario B — Server Sends SYN-ACK, Yet Client Times Out

**Context:** C1 has SYN; C4 receives SYN and transmits SYN-ACK; C1 shows only SYN retransmissions.

**Next measurement:** match initial sequence and ACK, verify C4 outbound capture, trace C3→C2→C1 on the return path, NAT state/HA failover, and firewall action logs. **Do not claim the server failed to respond** when PCAP proves SYN-ACK was sent. Nor treat C4 alone as wire proof if offload or capture hook placement applies.

## 23. Scenario C — Negative Latency from Clock Skew

**Context:** C1 records SYN at 10:00:00.120; C4 records the same SYN at 10:00:00.100. Direct subtraction yields −20 ms "transit."

~~~text
C1 clock offset +30 ms: C1 UTC ≈ 10:00:00.090
C4 clock offset -10 ms: C4 UTC ≈ 10:00:00.110
Adjusted transit estimate ≈ 20 ms
~~~

**Explanation:** clock offsets invert cross-host ordering. Gather time-service status and uncertainty near the run; never alter raw PCAP timestamps or claim 20.000 ms precision when NTP has multi-millisecond uncertainty.

## 24. Scenario D — Client Retransmits Because ACK Got Lost

**Context:** C1 sends DATA `seq=1001 len=1000`; C4 receives initial data and sends `ACK=2001`; C1 misses the first ACK and retransmits; C4 receives the duplicate.

**Assessment:** original data reached the server; suspects are **server→client return ACK loss** or a client capture miss on ACKs. Check return-path captures, NAT/conntrack, and response filtering. Looking solely at C1 retransmissions can mislead engineers into blaming forward-path data loss.

## 25. Scenario E — Server Filter Misses Post-SNAT Source

**Context:** C1 sees `10.20.1.10:51432→203.0.113.80:443`. C4 filters on `10.20.1.10` and sees nothing. Yet the gateway SNATs to `198.51.100.10:42001`, which the server actually sees.

**Measurement error:** C4 filter mismatches the translated path. Record NAT session mappings, adjust the filter in an **authorized** re-test, and match SYN sequence/options and timestamps. Never blame "NAT dropped SYN" solely from a mismatched filter.

## 26. Scenario F — Proxy Separates Sequence Spaces

**Context:** C1 sees client TCP/TLS to edge; C4 sees edge→backend with a different local port and sequence numbers. Backend logs HTTP 200, yet client gets HTTP 502.

**Investigation:** the reverse proxy may terminate TLS, retry another backend, or error reading upstream. Gather frontend/backend logs by request ID, upstream connect/timing, per-hop HTTP statuses, and matching TCP captures. **Never try to match raw SEQ across two separate TCP sessions.**

## 27. Scenario G — Capture Loss Mistaken for 20% Network Loss

**Context:** C1 shows 1,000 TCP segments; C4 file records only 800. Yet server `tcpdump` reports rising capture drops and server ACKs confirm the full byte stream arrived.

**Conclusion:** you cannot cite `800/1,000` as 20% network packet loss. Fix the sensor first: tighten filter/snaplen, raise buffers appropriately, or use authorized TAP/counters. Incomplete PCAPs never prove packets missed the server.

## 28. Scenario H — Download Stalls Due to PMTU Black Hole

**Context:** Both C1 and C4 see TCP handshake and small requests. Server sends large data segments that never reach the client. A return router logs oversize DF drops and emits ICMPv4 Type 3 Code 4, which a firewall blocks.

**Evidenced mechanism:** large packets exceed Path MTU and the sender never receives size-reduction feedback. Dual-end captures only show missing data; **router counters and ICMP captures** prove PMTUD failure. Do not tweak TLS certs, HTTP timeouts, or DNS when the fault is packet size/path.

## 29. Scenario I — Healthy NTP, Yet Measurement Demands Microseconds

**Context:** You need to detect a 50-microsecond one-way delay increase. Both hosts report NTP synchronized with ±2 ms offset uncertainty.

**Conclusion:** you cannot prove a 50 µs difference from those two software-clock timestamps. Use a verified shared time domain (PTP/hardware timestamps) or measure single-host RTT/relative timing with stated limits. **PCAPNG nanosecond resolution does not improve clock accuracy.**

## 30. Common Misconceptions to Avoid

| Hasty Claim | How to Verify |
| --- | --- |
| "Same timezone means PCAPs compare directly." | Offset, uncertainty, and timestamp source govern comparability |
| "NTP enabled means offset=0." | Record actual offset and sync quality before/after |
| "9-digit timestamps mean nanosecond accuracy." | Separate display resolution from clock accuracy |
| "One-way delay equals RTT/2." | Symmetry assumption only; state limits explicitly |
| "Packet absent in file = network dropped it." | Verify filter, capture drops, offload, and path |
| "`dropped-by-kernel=0` guarantees complete capture." | Sensors/NICs/SPAN/overlays can still drop packets |
| "Matching `tcp.stream` across two PCAPs means same flow." | Stream indices are local to each file |
| "`TSval` is TCP's UTC wall clock." | `TSval`/`TSecr` are TCP-stack ticks |
| "Retransmissions prove original data was lost." | ACKs may be lost; check raw SEQ/ACK at server |
| "RST with server source came from server." | Proxies/firewalls can forge RST; capture on server |
| "64 KB packet on host traveled whole on wire." | TSO/GSO/GRO and NIC segmentation |
| "TLS encryption makes PCAP useless." | TCP, IP, ICMP, timing, and seq/ACK remain visible |
| "HTTP 200 means gRPC succeeded." | Check `grpc-status`/trailers or endpoint logs |
| "File missed packets, just capture wider." | Overly broad filters cause capture drops and data exposure |
| "Edit original PCAP timestamps to align them." | Keep originals untouched; document corrections in derived tables/copies |

## 31. Evidence-Ordered Diagnostic Workflow

~~~mermaid
flowchart TD
  A["Define DNS/TCP/TLS/HTTP symptom"] --> B["Identify real flow, NAT/proxy, and two capture points"]
  B --> C["Record UTC clocks, offset/uncertainty, and routes"]
  C --> D["Capture both ends over overlapping window with approved filters"]
  D --> E["Collect counters, capture quality, logs, and request ID"]
  E --> F{"Matching flow/packets found?"}
  F -->|No| G["Check NAT, proxy, filter, path, capture misses"]
  F -->|Yes| H["Match SYN, SEQ/ACK, offset-adjusted time with bounds"]
  G --> H
  H --> I{"Failing segment isolated?"}
  I -->|No| J["Add C2/C3, ACL/NAT counters, and endpoint logs"]
  I -->|Yes| K["Separate network, clock, capture, and app faults"]
  J --> K
  K --> L["Report by evidence level, apply approved fix, re-measure"]
~~~

Checklist:

1. **Confirm symptom:** URL/flow, source, target IP, protocol, DNS/TCP/TLS/HTTP stage, and timestamp.
2. **Choose points:** single L3 session or two sessions terminated by a proxy; map return path.
3. **Record time:** UTC/timezone, clock source, offset/uncertainty, drift/steps before and after.
4. **Configure capture:** exact interface, bidirectional BPF, snaplen, buffer, file path, window, permissions.
5. **Collect evidence:** PCAPs, packet/drop counters, tool versions, NAT mappings, and request logs.
6. **Match flows:** tuples, SYN/SEQ/ACK/TCP options, or appropriate UDP transaction IDs.
7. **Compare timing:** use offset-adjusted UTC **only when uncertainty is small enough**; otherwise use relative timing/RTT.
8. **Locate segment:** if packets vanish, add midpoint captures, counters, and logs while ruling out capture misses.
9. **Correlate application:** TLS handshake, HTTP status/Location, gRPC status, backend logs.
10. **Conclude/remediate:** separate direct mechanism from root cause, require approval/rollback, verify from failing vantage point.

## 32. Dual-End Correlation Sheet Template

~~~text
Incident ID / coordinator / UTC window:
User action, verbatim error, frequency, request ID:
Client FQDN, A/AAAA, source/destination IP:port:
Bidirectional route, VLAN/VPN, NAT/proxy/overlay, capture points:
C1 host/interface/OS/driver and capture location:
C2 host/interface/OS/driver and capture location:
C1 time source, UTC, timezone, clock offset/uncertainty:
C2 time source, UTC, timezone, clock offset/uncertainty:
Clock status/offset before/after, step/slew events:
Capture filter, snaplen, buffer, duration, and packet counts:
Capture drops/NIC offload/SPAN limits per point:
NAT mapping or proxy upstream connection/request ID:
TCP initial SEQ, raw SEQ/ACK, flags, payload len:
UDP transaction ID/QUIC ID where applicable:
ICMP errors, TLS handshake, HTTP/gRPC logs:
Matched packets across both files, time adjustment, and bounds:
Missing/retransmitted packets by direction, capture confidence:
Counters/policy/conntrack/route at suspected hop:
Hypotheses, exclusion tests, certainty level:
Direct mechanism / root cause if sufficiently evidenced:
Original PCAP storage, permissions, checksums, and retention:
Approved change, rollback, before/after verification:
~~~

### Two Sample Conclusions

**Insufficient:**

> "C1 shows SYN and retransmissions to B:443; C2 saw no SYN, yet SNAT tuple, filter, and capture drops were not verified. Insufficient grounds to conclude firewall DROP. Need NAT translation logs and synchronized captures flanking the gateway."

**Direct Mechanism Isolated:**

> "During 03:00 UTC window, C1 emitted SYN seq 100000; inside firewall capture C2 recorded the same SYN; outside firewall capture C3 saw none after matching NAT mapping and verifying capture health. Firewall F logged policy 207 DROP matching 5-tuple/timestamp with matching counter increment; C4 saw no SYN. Direct mechanism is DROP at F under rule 207; root cause of why the rule existed requires change history."

## 33. Self-Practice Exercises with Guided Solutions

### Exercise 1 — Correct Sign for Offset Adjustment

C1 timestamp `10:00:00.112`, clock `+12 ms`; C2 `10:00:00.137`, clock `−8 ms`. Adjusted observed transit delay?

**Guide:** C1 UTC=`10:00:00.100`, C2 UTC=`10:00:00.145` → **45 ms**. With ±3 ms uncertainty per clock, conservative clock uncertainty on the difference is ±6 ms, excluding capture-pipeline timing.

### Exercise 2 — Resolution vs. Accuracy

A PCAP records 9 fractional digits while NTP uncertainty is ±5 ms. Can you claim 1 ns one-way latency accuracy?

**Guide:** no. File timestamp resolution never improves physical clock accuracy.

### Exercise 3 — SNATed Port

C1 sees source `10.20.1.10:51432`, C2 sees `198.51.100.10:42001`. What proves it is the same flow?

**Guide:** time-matched NAT mapping, pre-/post-NAT 5-tuples, and TCP SYN/SEQ/options. Filter the server by post-NAT tuple.

### Exercise 4 — Reverse Proxy

Client and backend have completely different sequence numbers across a TLS reverse proxy. Were TCP packets corrupted?

**Guide:** no; those are two independent TCP connections. Use proxy request IDs/upstream logs and per-leg captures.

### Exercise 5 — Data Loss or ACK Loss?

C1 retransmits data; C2 received the original data and sent ACK, yet C1 never received ACK. Which direction warrants investigation?

**Guide:** return ACK path or client-side capture miss—do not jump to forward-path data loss.

### Exercise 6 — Non-Matching Capture Start Times

C1 captured 10:00–10:01, C2 captured 10:00:20–10:01:20, and the error happened at 10:00:45. Must you re-capture just because start times differed?

**Guide:** no, provided both files captured the flow in the overlapping window and clocks/metadata are solid.

### Exercise 7 — `tcp.stream`

Two Wireshark windows both show `tcp.stream=3`. Are they guaranteed to be the same connection?

**Guide:** no. Stream IDs are local to each file; match tuples, TCP sequences, and NAT/proxy context.

### Exercise 8 — Capture Drops

C2 has 20% fewer frames than C1 while kernel capture drops spiked and server ACKs confirm full byte delivery. Can you report 20% network loss?

**Guide:** no. Capture misses are the leading explanation; inspect filters, sensors, and counters.

### Exercise 9 — RST Bearing Server Source IP

Client gets RST sourced from B, server logs no RST, and firewall logs `reject tcp-reset`. Who sent the RST?

**Guide:** evidence points to the firewall/middlebox; packet source IP alone is inconclusive.

### Exercise 10 — PMTU ICMP

Capturing only TCP for host B while suspecting a PMTU black hole. Which traffic is missing?

**Guide:** ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big from routers whose source IPs differ from B.

### Exercise 11 — Is `TSval` UTC?

TCP `TSval=123456`, `frame.time_epoch=1796700000`. Can `TSval` tell you UTC time of the packet?

**Guide:** no. `TSval` is a TCP-stack tick counter, not Unix epoch.

### Exercise 12 — Host PCAP Records Oversized Packet

Sender PCAP shows a 32 KB TCP segment on an Ethernet MTU 1500 link. Can you conclude a 32 KB wire frame was sent?

**Guide:** not yet. TSO/GSO/GRO make host capture packetization differ from wire frames.

### Exercise 13 — QUIC Over UDP

An HTTP/3 app uses QUIC/UDP, yet you captured only TCP port 443 and got an empty file. Did you prove the app sent nothing?

**Guide:** no. Capture UDP appropriately, check endpoint logs, and inspect connection IDs where visible.

### Exercise 14 — Clock Step

Mid-capture, an NTP step shifted timestamps. Should you apply one fixed offset across all 60 seconds?

**Guide:** no. Split the interval or model time-varying offsets with stated uncertainty; otherwise rely on RTT/SEQ/ACK.

### Exercise 15 — When Is a Firewall DROP Concluded?

C1/C2 show SYN; C3/C4 show none; firewall F logs a matching rule DROP with matching NAT mappings and counters; capture quality is verified. What level of conclusion is justified?

**Guide:** direct mechanism at F is well-evidenced; root cause of why that rule applied still requires intended policy and change history.

## Key Takeaways

**Simultaneous dual-end capture enables reliable time comparison only when you know the exact matching flow/packet, clock offsets, and uncertainties on both ends.** Always record UTC, NTP/PTP status, timezones, timestamp sources, interfaces, filters, snaplen, capture drops, and NAT/proxy mappings. For TCP, compare **SYN, raw SEQ/ACK, flags, byte ranges, and retransmissions**; never mistake capture loss for network loss, ACK loss for data loss, or PCAP timestamp resolution for clock accuracy. When a proxy terminates TCP, link the two sessions via request IDs and logs instead of forcing sequence numbers to match. Preserve originals safely, add capture points and counters where gaps remain, and conclude root cause before applying approved fixes with rollback.
