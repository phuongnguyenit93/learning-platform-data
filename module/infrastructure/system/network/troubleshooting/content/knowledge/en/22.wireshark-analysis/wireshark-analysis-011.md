# Reconstructing an Incident Timeline from Multiple Packet Captures

An HTTPS application reports nearly three seconds to receive a response. A capture on the client shows the TCP request sent on time, while a server capture timestamps receipt **earlier than the client sent it**. Another engineer merges the two pcap files, sorts by Time, and concludes "the packet traveled backward in time." In reality, two hosts' clocks can differ by hundreds of milliseconds or more. The same packet can also carry a different IP/port after NAT, or even become a **brand-new TCP connection** behind a reverse proxy.

This lesson belongs to the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to rebuild **the event chain of a single network transaction across multiple observation points**, measure per-hop delay, separate packets that never crossed a point from packets dropped by a capture tool, and merge findings with DNS, TCP, TLS, and HTTP/gRPC logs. Throughout, the discipline holds: **rely on evidence with clear provenance, precision, and boundaries before modifying configuration by guesswork**.

> **Conventions:** `192.0.2.10` is the client; `198.51.100.20` is the server; `203.0.113.5` is an illustrative NAT gateway. They belong to IPv4 documentation blocks, not live Internet endpoints to probe. All timestamps, durations, tuples, frame numbers, and logs in this lesson are **hypothetical**. Capture packets only on authorized networks/services. PCAPs can contain personal IPs, DNS hostnames, tokens, cookies, payload data, or internal details that must be protected.

## 1. Learning Outcomes and Core Questions

After this lesson, learners will be able to:

1. Draw a **map of capture points**: client, gateway ingress/egress, load balancer, proxy, and server.
2. Read and document **capture source metadata**: host, interface, direction, filters, timing, timestamp resolution, clock sync, snaplen, and dropped packets.
3. Correlate **the same TCP/UDP/IP packet** across multiple vantage points using tuples, TCP sequence/acknowledgment numbers, packet length, flags, and supporting markers—even when NAT alters IP/port.
4. Distinguish **clock offset**, **clock drift**, real propagation/transit delay, capture-point delay, and application processing time.
5. Use Wireshark, `tshark`, `editcap`, and `mergecap` on **traceable copies** without altering original evidence.
6. Identify the **first hop** where packets drop, stall, reset, or lack data; verify via bidirectional captures and device logs.
7. Present a timeline with explicit **uncertainty**, separating hard observations from unproven hypotheses.

Three guiding questions anchor everything: **Which packet? Crossing which point? How accurate is that point's clock?** If any of those three answers is missing, never subtract raw timestamps to accuse a network device.

## 2. One Transaction, Many Vantage Points, Multiple Connection Layers

Consider a hypothetical path:

~~~mermaid
flowchart LR
    C["A — Client\ncapture on NIC"] --> G1["B1 — NAT LAN ingress"]
    G1 --> G2["B2 — NAT WAN egress"]
    G2 --> S["C — Server\ncapture on NIC"]
    S -. "TCP response on return path" .-> G2
    G2 -. "Reverse NAT" .-> G1
    G1 -. "To client" .-> C
~~~

Along the path, the same packet may look like:

~~~text
Pre-NAT — capture A or B1:
  TCP 192.0.2.10:53142  -> 198.51.100.20:443

Post-NAT — capture B2 or C:
  TCP 203.0.113.5:41234 -> 198.51.100.20:443

Return before reverse NAT:
  TCP 198.51.100.20:443 -> 203.0.113.5:41234

Return after reverse NAT:
  TCP 198.51.100.20:443 -> 192.0.2.10:53142
~~~

**Source IP and source port need not match across captures.** Moreover, with a **reverse proxy or TLS termination**, the two sides of the proxy can be **two independent TCP connections** with distinct TCP sequence spaces, source ports, and TLS sessions. Never assume a client segment has a byte-for-byte twin at the server.

| Vantage Point | Evidence It Can Provide | What It Cannot Prove Alone |
| --- | --- | --- |
| **A — Client NIC** | Client sent SYN/DATA, observed ACK, FIN/RST, ICMP errors to client | Packet left the entire LAN or reached the server |
| **B1 — Gateway ingress** | Packet reached gateway ingress; inner 5-tuple | Packet definitely passed ACL/NAT and exited |
| **B2 — Gateway egress** | Packet cleared gateway processing, translated tuple; bytes reached egress tap | Packet definitely reached the server or app processed it |
| **C — Server NIC** | Packet reached server NIC/capture path; whether server sent reply | HTTP handler or DB transaction succeeded |
| **Proxy/LB termination** | Separate downstream/upstream connections, upstream connects, reset reasons | That two different `tcp.stream` indices share one request without correlation |

One **application transaction** can span multiple flows: DNS lookup/reply, TCP/TLS, retries, HTTP/2 multiplexing, proxy upstream calls, and fresh load-balanced connections. This lesson starts from **a clearly identified single flow/attempt**, then links related flows via logs and traces to complete the timeline.

### Keep Observations Separate from Conclusions

Example:

> **Observation:** TCP segment `Seq=5001 Len=1200` appears at B1 yet is absent at B2 within the captured window.

> **Hypothesis:** The gateway dropped or failed to forward the segment.

Do not declare "gateway drop" until you check **capture filters, capture tool drops, offload/hardware fast paths, alternate egress interfaces, routing/ECMP, and NAT translation**. When firewall drop counters/logs match the tuple and timestamp, the hypothesis gains strong support.

## 3. Design Capture Points Before Hitting Record

To reconstruct a timeline, every capture point must answer a concrete question; throwing more unannotated pcaps at the problem often **makes conclusions less reliable**.

| Required Item | Example Entry | Why It Matters |
| --- | --- | --- |
| **Device / capture point** | Client Windows NIC; firewall LAN ingress; firewall WAN egress; server Linux | Defines what the packet already crossed vs. has not crossed yet |
| **Interface / zone** | `eth0`, `wan0`, VLAN 120, VRF blue, container namespace | Routing may direct packets out another interface |
| **Path & IP family** | IPv4/TCP, IPv6 tunnel, NAT64, TCP proxy termination | 5-tuples change; inner/outer IPs differ |
| **Time & sync** | Date/time, timezone, NTP/PTP source/status, observed clock offset | Never subtract timestamps before checking clocks |
| **Capture filter** | `host 192.0.2.10 and tcp` | BPF may have already discarded crucial diagnostic packets |
| **Snaplen** | `-s 160` or `-s 0` per policy | Truncated packets may miss flags/options/payloads needed for matching |
| **Dropped packet counters** | `tcpdump` summary, SPAN drop counters, NIC drops | "Not seen" does not prove "never traversed" |
| **Version & format** | Wireshark/tshark, pcapng/pcap, hardware timestamps if available | Available fields, precision, and interface blocks vary |
| **Data policy** | Who is authorized, retention period, masking/redaction | PCAPs can contain sensitive production data |

### Align the Time Window and Target Flow

Suppose failures occur between 10:00:00 and 10:00:08. Every capture should start **before T0** (to catch DNS/TCP handshakes) and run far enough **after T0** to capture ACKs, retransmissions, resets, or replies. If capture B begins after the flow is already established, missing SYN at B **does not** mean the gateway never saw SYN.

A bounded capture example on an authorized Linux host:

~~~bash
# Capture TCP and ICMP narrowly; substitute actual eth0/IPs.
# --timeout is not a universal tcpdump flag; use -c or
# an approved OS timeout wrapper.
sudo tcpdump -ni eth0 -s 160 -c 300 \
  'host 192.0.2.10 and (tcp or icmp)'

# On WAN post-SNAT, filter on translated public source and real destination:
sudo tcpdump -ni wan0 -s 160 -c 300 \
  'host 203.0.113.5 and host 198.51.100.20 and tcp'
~~~

These are **study command examples**, not instructions to run blindly on production. `-c 300` caps packet count and will miss phases of a connection if the host handles busy concurrent flows. When authorized payloads are required for matching, pick an appropriate policy-compliant snaplen while keeping TLS keys, cookies, bearer tokens, and customer payloads out of shared artifacts.

**Never reuse a single pre-NAT BPF filter across both LAN and WAN.** Address translation changes IPs and ports. And never capture only `tcp port 443` when you need to prove **DNS lookups**, **PMTU ICMP errors**, or UDP/QUIC prior to HTTPS.

## 4. Which Clock Generates PCAP Timestamps?

Wireshark's `frame.time` records **when the capture pipeline stamped that frame at that vantage point**, not when the server handler ran or when the user noticed an error. It may originate from the kernel, NIC driver, NIC hardware clock, capture appliance, or SPAN aggregator—mechanism and precision depend on the platform.

### Three Factors to Separate

| Factor | Example | Consequence |
| --- | --- | --- |
| **Clock offset** | Gateway clock is 100 ms ahead of client | Packet at gateway reads "later" by 125 ms even when true transit delay is only 25 ms |
| **Clock drift / rate error** | Gateway gains several extra ms over 30 minutes | Applying one offset from capture start skews comparisons near capture end |
| **Timestamp uncertainty / jitter** | Software timestamps, OS scheduler, SPAN batching, clock granularity | Microsecond differences between packets may not reflect true wire timing |

**Timezone** is mainly a display format on absolute timestamps. A pcap stores epoch time yet Wireshark renders it in the analyst's local zone; never subtract a local string like `10:00:00+07:00` directly from `03:00:00Z` as different instants. Normalize everything to UTC/epoch when aligning logs and document every system's timezone.

### Under NTP or PTP

- **NTP** synchronizes clocks generally, yet never guarantees 0 offset or microsecond precision across two hosts, especially under varying network jitter.
- **PTP/hardware timestamps** dramatically tighten accuracy when deployed and synced end-to-end; never assume every PTP-capable NIC is synchronized.
- Verify `clock synchronized` status **at the time of the incident**, not a post-incident "currently synced" check.
- If offset/drift cannot be measured, rely strictly on **relative durations within a single capture** and report wide uncertainty bounds when comparing hosts.

## 5. Reading Timestamps Correctly in Wireshark

Wireshark displays timestamps under **View → Time Display Format** (menu names vary slightly by version):

| Format | Example | Use Case |
| --- | --- | --- |
| **Absolute date/time** | `2026-12-08 10:00:00.125+07:00` | Aligning with gateway/server logs with known timezone |
| **Epoch seconds** | Unix seconds with fractional part | Easy cross-system normalization (check precision) |
| **Seconds since beginning/reference** | `0.125000` | Tracking progression inside **one capture** |
| **Delta from previous captured** | `0.000100` | Gap from the preceding frame in the raw file |
| **Delta from previous displayed** | `0.025000` | Gap between two **currently filtered** packets |

Common display fields:

~~~text
frame.number
frame.time
frame.time_epoch
frame.time_relative
frame.time_delta
frame.time_delta_displayed
frame.len
frame.cap_len
~~~

**`frame.time_delta` is not the gap from the prior packet in the same TCP stream** when a pcap holds multiple flows. Once filtered to a single flow, `frame.time_delta_displayed` accurately shows gaps between **displayed** packets. Still, across two captures from separate clocks, you must **correct clock offset/drift before comparing absolute timestamps**, even with perfect display filters.

### Easy-to-Misread Delta Example

~~~text
Frame  Time relative    Flow
100    1.000000        TCP stream 4, SYN
101    1.005000        Unrelated DNS transaction
102    1.010000        TCP stream 8, ACK
103    1.030000        TCP stream 4, SYN-ACK
~~~

SYN→SYN-ACK turnaround for stream 4 at the same capture point is **30 ms**. Yet `frame.time_delta` on frame 103 relative to frame 102 is only **20 ms**. After filtering `tcp.stream == 4`, `frame.time_delta_displayed` between 100 and 103 becomes **30 ms**. Remember `tcp.stream` is strictly a **per-pcap local index**—never use stream index 4 to pair a server pcap with a client pcap.

## 6. Matching the Exact Same Packet Across Two Captures

To assert "this is the same packet at A and B," build a **multi-field fingerprint** accounting for fields that legitimately transform along the path.

| Component | Normal TCP Packet Across Router/NAT | Common Mistake |
| --- | --- | --- |
| IP source/destination | Can change under NAT; inner/outer IPs differ in tunnels | Never require pre- and post-NAT source IPs to match |
| TCP source/destination ports | SNAT changes source port; DNAT changes destination port | Use NAT translation logs and packet direction |
| **TCP sequence & ACK** | Usually preserved across L3/L4 NAT without TCP proxies | TCP proxies, SYN proxies, or seq randomization rewrite them |
| **TCP flags** | SYN, ACK, FIN, RST, PSH help classify phase | Many packets share identical flags; insufficient alone |
| **TCP payload length** | Useful alongside Seq/Ack; can shift under segmentation/coalescing | TSO/GSO/GRO, middlebox normalization, MSS clamping |
| **TCP timestamp option TSval/TSecr** | Strong helper when preserved end-to-end | Absent on some packets; middleboxes may alter/strip |
| **IPv4 Identification** | Helpful for IP fragments and certain packets | 16-bit ID wraps quickly; NAT/tunnels alter; DF=1 rules vary |
| **TTL/Hop Limit** | Normally decrements at each router | Never reject a match because TTL decreased |
| **MAC source/destination** | Rewritten on every Ethernet hop | Link-local only |
| **IP/TCP checksum** | IP checksum changes with TTL/IP; TCP checksum changes with NAT | Host NIC offload leaves placeholder outbound checksums |
| **Payload fingerprint (when authorized)** | Helps when ciphertext/bytes remain identical across two hops | TLS termination/proxies alter payloads; minimize sensitive byte inspection |

**Best practice:** combine several independent attributes—**TCP Seq/Ack + Len + Flags + post-mapping IP:port + direction + timeline sequence**—instead of relying on a single field. When SYN is absent, match a run of consecutive packets by sequence progression to avoid accidental collisions.

### Example: Matching One TCP Packet Across SNAT

~~~text
Capture A, client side:
  time=10:00:00.050
  192.0.2.10:53142 -> 198.51.100.20:443
  TCP [PSH,ACK] Seq=1001 Ack=7001 Len=512

Capture B, WAN side:
  time=10:00:00.170  (clock B may be offset)
  203.0.113.5:41234 -> 198.51.100.20:443
  TCP [PSH,ACK] Seq=1001 Ack=7001 Len=512

Gateway NAT table/log:
  192.0.2.10:53142 <-> 203.0.113.5:41234
  destination=198.51.100.20:443
~~~

If B runs **100 ms ahead of A** and true transit latency is **20 ms**, both timestamps fit neatly. Still, identical Seq/Ack/Len do not guarantee certainty if tuples repeat across sessions; verify **matching TCP session, direction, and session creation time**.

### TCP Relative Sequence Numbers and Stream Indices

Wireshark commonly displays **relative Seq/Ack** where the initial SYN starts at `Seq=0`. If A captured SYN while B started mid-session, relative values will **have different origins**. To compare reliably:

1. Check raw TCP sequence numbers, e.g., `tcp.seq_raw` if supported by your dissector version.
2. Or locate the ISN/relative offset of the **exact same connection** and convert.
3. If the NAT appliance is an actual **TCP proxy**, never subtract ISNs as if it were forwarded L4 NAT.
4. `tcp.stream==4` in A and `tcp.stream==4` in B **do not guarantee the same session**.

Across NAT rewrites, match the **NAT/conntrack mapping entry** first, then verify TCP sequence, direction, and timing rather than filtering raw client `ip.addr` on both files.

## 7. Matching Other Protocols: DNS/UDP, ICMP, IPv6, QUIC, and HTTP

### 7.1. DNS Over UDP

UDP lacks TCP SYN, Seq/Ack, and native retransmissions. To match a client DNS query to a downstream resolver query, compare:

- Source/dest IPs and UDP ports per hop (subject to NAT).
- **DNS Transaction ID**, QNAME, QTYPE, opcode, and query/response flag.
- DNS message size and EDNS metadata where relevant.
- Timestamp and ordering of queries/retries for the same name, since DNS IDs **get reused**.

~~~text
A: 192.0.2.10:55001 -> 198.51.100.53:53
   DNS ID=0x1a2b QNAME=api.example.test QTYPE=AAAA

B: 203.0.113.5:42201 -> 198.51.100.53:53
   DNS ID=0x1a2b QNAME=api.example.test QTYPE=AAAA
~~~

With **DoH/DoT** or a DNS forwarder, upstream queries can change source port, DNS ID, or transport protocol—or serve from cache **emitting zero upstream packets**. Passive PCAPs alone cannot always tie queries across caches; consult resolver/proxy logs and request IDs.

### 7.2. ICMP Echo and ICMP Errors

For ICMP Echo, compare **type, identifier, sequence number, authorized payload length/pattern**, and IPs. NAT can rewrite the ICMP identifier or quoted packets inside ICMP errors. For Destination Unreachable or Fragmentation Needed, inspect the **quoted original IP/transport header**, never mistaking the ICMP outer source IP (typically a router) for the application server.

### 7.3. IPv4 Fragments and Encapsulation

An IPv4 datagram can split into fragments carrying **MF**, **Fragment Offset**, **Identification**, and slightly staggered timestamps. Non-initial fragments **lack TCP/UDP headers**, causing port-based BPF filters like `udp port 443` to drop trailing fragments at capture time. Match fragments by source/dest IPs, IP Protocol, Identification, offset, MF, and NAT/tunnel context.

Across VPN/tunnels, WAN captures see **outer IPv4/IPv6** while internal captures see the **inner flow**. Encrypted outer packets hide original inner TCP headers; correlate via tunnel counters, SPI/peer metadata, or authorized post-decapsulation captures rather than expecting identical headers on both pcaps.

### 7.4. QUIC/HTTP/3

QUIC runs over UDP with **Connection IDs**, packet numbers, and encrypted stream states. NAT rebinding can shift the 5-tuple while the QUIC session stays alive via connection migration—so **a changed source port does not prove a reconnect**. Because headers/payloads are encrypted, verify packet loss/ACKs via endpoint QUIC telemetry or authorized decryption, not UDP Length alone.

### 7.5. TLS and L7 Proxies

Over HTTPS, encrypted TLS records in passive pcaps normally **hide HTTP status, gRPC trailers, and request IDs**. When a proxy terminates TLS, upstream traffic is **re-encrypted** or switches protocols, breaking byte-sequence continuity. Correlate via **HTTP trace IDs, server/proxy request logs, connection IDs, and upstream request timestamps**. **Never collect private keys or enable production session key logging** merely to make two pcaps match.

## 8. Correcting Clock Offset: Measure Offset Instead of Guessing

Define:

- `t_A`: timestamp capture A assigns to a packet.
- `t_B`: timestamp capture B assigns to **that exact same packet**.
- `δ`: clock offset `clock_B − clock_A`.
- `d_AB`: actual transit delay from A to B, always non-negative under proper observation ordering.

For **a packet traveling from A to B**:

\[
t_{B,\mathrm{in}}-t_{A,\mathrm{out}}=\delta+d_{AB}
\]

Subtracting raw timestamps across two machines yields **offset plus transit delay combined**, so **never call that difference one-way network latency**. If B logs the packet 125 ms later than A, that does not mean the packet spent 125 ms on the wire.

If **another packet returns from B to A** within the same window without significant clock drift:

\[
t_{A,\mathrm{in}}-t_{B,\mathrm{out}}=-\delta+d_{BA}
\]

Summing both yields **round-trip path delay**:

\[
d_{AB}+d_{BA}=(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
                 +(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})
\]

**Two equations cannot uniquely solve three unknowns (`δ`, `d_AB`, `d_BA`) without an extra assumption.** When forward and return paths/queues are roughly symmetric, we can **estimate**:

\[
\hat\delta \approx \frac{(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
                      -(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})}{2}
\]

\[
\hat d\approx\frac{(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
                 +(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})}{2}
\]

This is an **estimate under near-symmetry**, not absolute proof of one-way delay. Forward and reverse paths can have different routes, loads, queueing, and timestamping pipelines; error can be large even though the algebra is exact.

### Numerical Example: Gateway Clock 100 ms Ahead of Client

Suppose captures A (client) and B (gateway) record:

| Event | Capture Point | Timestamp on Local Clock |
| --- | --- | --- |
| Client sends TCP SYN | A, outbound | **10:00:00.000** |
| Same SYN arrives at gateway | B, inbound | **10:00:00.125** |
| Gateway sends TCP SYN-ACK back (e.g., separate transaction or gateway endpoint) | B, outbound | **10:00:00.150** |
| Same SYN-ACK arrives at client | A, inbound | **10:00:00.075** |

To avoid topology confusion, this numerical exercise assumes **B directly emits the return packet** or observes a corresponding return packet from B's side. The key rule is **matching the exact same packet at both ends of each direction**, not pairing a client SYN with a random ACK from another flow.

Compute:

~~~text
A -> B timestamp difference:
  00.125 - 00.000 = +125 ms

B -> A timestamp difference:
  00.075 - 00.150 = -75 ms

Estimated offset B - A assuming near symmetry:
  delta = (125 - (-75)) / 2 = +100 ms

Estimated one-way transit:
  (125 + (-75)) / 2 = 25 ms
~~~

Shifting clock B **back by 100 ms** gives:

~~~text
Client A:   SYN out      00.000
Gateway B:  SYN in       00.025  (raw 00.125 - 0.100)
Gateway B:  SYN-ACK out  00.050  (raw 00.150 - 0.100)
Client A:   SYN-ACK in   00.075
~~~

Both transit legs show roughly **25 ms under the symmetry assumption**. Notice gateway B spent **25 ms** between SYN in and SYN-ACK out in this example—not wire propagation delay. Use **timestamps of the exact same packet at two points** to measure link/path transit; time between **two different packets at the same point** includes processing, application waiting, and queues.

### Bounds Rule When Symmetry Cannot Be Trusted

Since `d_AB ≥ 0`, the A→B packet implies `δ ≤ t_Bin − t_Aout`. Since `d_BA ≥ 0`, the B→A packet implies `δ ≥ −(t_Ain − t_Bout)`. Therefore:

\[
-(t_{A,\mathrm{in}}-t_{B,\mathrm{out}})
\leq \delta \leq
(t_{B,\mathrm{in}}-t_{A,\mathrm{out}})
\]

In our example, the strict bound on offset is **75–125 ms**, while symmetry puts the estimate at **100 ms**. That range excludes timestamp/capture pipeline jitter; when drift or queuing varies widely, gather multiple samples and report wider uncertainty bounds.

**Warning:** If captures sit across routers/proxies rather than directly adjacent endpoints, `d_AB` covers multiple hops and queues. The formula still captures **total observed transit between A and B** once packet identity is proven, yet cannot isolate individual intermediate hops.

## 9. Clock Drift: Why One Time Shift Breaks on Long Captures

Model clock B relative to clock A approximately as:

\[
\mathrm{clock}_B(t)\approx \alpha\,\mathrm{clock}_A(t)+\beta
\]

Here `β` captures initial offset at the reference epoch and `α` captures relative clock rate. `α=1` means zero drift; `α≠1` makes clock skew **change over time**. A 5-minute capture can often tolerate a constant shift for coarse correlation, whereas multi-hour captures should be re-checked at start, middle, and end.

### Example: Spotting Drift

Suppose matched packet pairs yield:

~~~text
Start of capture:   estimated B-A offset +100 ms
After 10 minutes:   estimated B-A offset +106 ms
After 20 minutes:   estimated B-A offset +112 ms
~~~

Given reliable data and steady path conditions, B may be **running ~6 ms per 10 minutes faster than A**, or an NTP step occurred. Never declare pure clock drift if anchor pairs experienced **queue spikes, route flips, or an NTP clock step**. Verify across **multiple bidirectional packet pairs**, time-sync logs, and outlier-resistant summaries.

If you only need to check "did the packet hit the gateway before or after a 3-second server stall," a few milliseconds of residual skew is negligible. If you need to prove "one-way latency rose by 200 microseconds," **NTP software timestamps plus a manual shift are insufficient**. Match stated precision, sync method, and error bars to the strength of your claim.

### Drift Correction Must Never Fabricate New Original Data

Leave **original pcaps untouched** and record the equations, anchors, and assumptions. When building an aligned trace, create a **working copy** clearly labeled as a **derived timeline**, never raw truth. A constant shift fixes **offset**, not **drift**. Rescaling timestamps across multiple anchors requires proper tooling and error tracking—never present modified timestamps as "original captures."

## 10. Practical Tooling: Wireshark, `tshark`, `editcap`, and `mergecap`

Follow the workflow: **read originals → select flow → match packets → estimate offset/drift → create adjusted copy → validate → build event table**. Never blindly merge unsynchronized pcaps and trust Wireshark's default ordering.

### 10.1. Wireshark: Isolating Flows and Finding Anchors

In each capture **separately**:

1. Log filename, capture point, window, drop info, and timezone.
2. Open **Statistics → Conversations** to confirm IPs and ports; select a packet and use **Follow → TCP Stream** where appropriate (menu names vary by version).
3. Record the local `tcp.stream` inside **each file**; client stream index rarely matches server stream index.
4. Set **View → Time Display Format** to absolute/epoch when comparing sources, and relative/delta for intra-file checks.
5. Add **custom columns** such as `frame.time_epoch`, `frame.number`, `ip.src`, `tcp.seq_raw`, `tcp.ack_raw`, `tcp.len`, and `tcp.flags` as supported.
6. Pick strong **packet anchors** present in both files: SYN, SYN-ACK, or distinct DATA segments by Seq/Ack/Len.
7. Optionally use **Edit → Time Shift** (if supported by your version); log exact shift and units, applying strictly to a **managed copy**.

**Reference display filters** (each line is an independent filter):

~~~text
tcp && ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
tcp.stream == 7
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.zero_window
icmp.type == 3 && icmp.code == 4
frame.time_epoch
~~~

`frame.time_epoch` alone is a **field name** for columns/exports, not a flow filter. Use `ipv6.addr` and ICMPv6 filters for IPv6. On NAT-separated captures, filter B using post-NAT addresses rather than copying A's filter verbatim.

### 10.2. `tshark`: Exporting Auditable Tables

On an analysis workstation **authorized to inspect the pcaps** (paths illustrative):

~~~bash
# Inspect TCP packets of a single stream in the CLIENT capture:
tshark -r client.pcapng \
  -Y "tcp.stream == 7" \
  -T fields -E header=y -E separator=, -E quote=d \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq_raw -e tcp.ack_raw -e tcp.len -e tcp.flags

# Post-NAT on the WAN capture, stream index likely differs:
tshark -r gateway-wan.pcapng \
  -Y "tcp && ip.addr == 198.51.100.20" \
  -T fields -E header=y -E separator=, -E quote=d \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq_raw -e tcp.ack_raw -e tcp.len -e tcp.flags
~~~

Exact options and field names depend on `tshark` version; verify field availability in your build. For IPv6, add `-e ipv6.src` and `-e ipv6.dst`. **Never join rows solely on `tcp.seq_raw`**: 32-bit TCP sequence numbers wrap, retransmissions repeat Seq/Len, and ports get reused across sessions.

`-Y` is a **display filter over the saved pcap**—it cannot recover packets excluded earlier by a capture filter. CSV exports produced with `-T fields` still carry sensitive IPs and metadata.

### 10.3. `editcap`: Time-Shifting a Copy

Suppose analysis estimates the **gateway clock leads the client by 100 ms**, approximately constant across a short window:

~~~bash
# Write a new file shifting all gateway timestamps BACK by 0.100 s.
# Never overwrite gateway-original.pcapng.
editcap -t -0.100 gateway-original.pcapng gateway-aligned.pcapng
~~~

`-t` adjusts timestamps in supported `editcap` versions; check `editcap -h` first. Negative offset is used because B is **ahead of** reference A. Shifting by `-0.100` does not mean the gateway sped up wire transit by 100 ms—it merely aligns **time coordinates** across points.

If offset carried ±20 ms uncertainty, shifting does not turn it into ±1 µs precision. If drift shifts across an hour, a single constant offset works only locally. **Never overwrite the original pcap or omit documenting the exact shift applied.**

### 10.4. `mergecap`: Merge Only After Clock Alignment

~~~bash
# Merge files sharing a calibrated time reference into a working copy:
mergecap -w merged-aligned.pcapng \
  client-original.pcapng gateway-aligned.pcapng
~~~

`mergecap` orders frames chronologically by timestamp; it **never measures or removes clock skew**. Nor does it deduplicate identical packets captured at two taps. After merging, you will see **two Wireshark rows for one physical packet passing two taps**—not two packets emitted by the sender. Never count rows in a merged pcap as unique network transmissions.

Critically, `tcp.stream` and dissector flow IDs get **renumbered** after merging. Preserve a cross-reference table mapping **original file + frame number**, pcapng interface/section metadata, and packet anchors/tuples. When formats drop tap metadata, **never treat the merged file as your sole source of truth**.

### 10.5. Post-Adjustment Sanity Checks

For several selected packet anchors, verify:

- **Same-packet causality:** upstream timestamp precedes downstream timestamp within documented uncertainty.
- **Intra-file intervals unchanged:** gaps between packets inside any single capture stay invariant under a constant shift.
- **Reasonable hop delays:** A→B and B→A delays look physically plausible with no unexplainable negative transit exceeding error bars.
- **Tuple/Seq consistency:** TCP Seq/Ack/Len and NAT mappings align even after merged sorting.
- **Audit trail:** document **originals, working copies, shift values, anchors, and assumptions** in the report.

## 11. Three-Point Walkthrough: Building the Timeline After Clock Alignment

Assume three captures along **client → NAT gateway → server**:

- **A — Client** serves as reference clock.
- **B — NAT gateway** runs **+100 ms fast** relative to A per multi-packet checks.
- **C — Server** runs **−60 ms slow** relative to A per matching checks.

True **A-aligned timestamps** appear below (intentionally simulated numbers, not a live measurement):

| Event and Same Packet/Phase | Capture Point | Raw Local Time | Time Aligned to A |
| --- | --- | --- | --- |
| Client sends SYN | A outbound | **10:00:00.000** | **00.000 s** |
| SYN reaches gateway LAN | B ingress | **10:00:00.110** | **00.010 s** |
| SYN leaves gateway WAN, post-SNAT | B egress | **10:00:00.112** | **00.012 s** |
| SYN reaches server | C ingress | **09:59:59.972** | **00.032 s** |
| Server sends SYN-ACK | C egress | **09:59:59.977** | **00.037 s** |
| SYN-ACK reaches gateway WAN | B ingress | **10:00:00.157** | **00.057 s** |
| SYN-ACK leaves gateway LAN | B egress | **10:00:00.160** | **00.060 s** |
| Client receives SYN-ACK | A ingress | **10:00:00.070** | **00.070 s** |
| Client sends request-side TCP data | A outbound | **10:00:00.080** | **00.080 s** |
| Same data reaches gateway LAN | B ingress | **10:00:00.190** | **00.090 s** |
| Same data leaves gateway WAN | B egress | **10:00:00.193** | **00.093 s** |
| Same data reaches server | C ingress | **10:00:00.055** | **00.115 s** |
| Server sends first response-side TCP data | C egress | **10:00:01.555** | **01.615 s** |
| Response data reaches gateway WAN | B ingress | **10:00:01.735** | **01.635 s** |
| Response data leaves gateway LAN | B egress | **10:00:01.737** | **01.637 s** |
| Client receives response data | A ingress | **10:00:01.647** | **01.647 s** |

**Recomputing from raw clocks**:

~~~text
Capture B (+100 ms fast):
  corrected_B = raw_B - 0.100 s

Capture C (-60 ms slow):
  corrected_C = raw_C + 0.060 s

Capture A:
  corrected_A = raw_A
~~~

Timestamp **09:59:59.972** at C translates to **32 ms after A's 10:00:00.000** on the aligned timeline—not the server receiving a packet 28 ms before the client sent it.

### 11.1. Measuring Per-Hop Delay on a Single Packet

Taking **TCP SYN** across captures observing that exact SYN:

~~~text
Client A out -> gateway B LAN in:
  00.010 - 00.000 = 10 ms

Gateway B LAN in -> B WAN out:
  00.012 - 00.010 = 2 ms

Gateway B WAN out -> server C in:
  00.032 - 00.012 = 20 ms

Total A out -> C in:
  00.032 - 00.000 = 32 ms
~~~

And for the returning **SYN-ACK**:

~~~text
Server C out -> gateway B WAN in: 00.057 - 00.037 = 20 ms
Gateway B WAN in -> B LAN out:    00.060 - 00.057 =  3 ms
Gateway B LAN out -> client A in: 00.070 - 00.060 = 10 ms
~~~

The 2 ms / 3 ms span at the gateway measures **elapsed time between two observation taps** (covering queues, forwarding, and capture/timestamp pipelines), not "exactly 2 ms of NAT CPU work" without dedicated instrumentation. Similarly, 10/20 ms values are **one-way estimates** dependent on accurate offset calibration; always report offset uncertainty, path, and tap placement.

### 11.2. Isolating the Real Bottleneck Leg

Client sends TCP data at `00.080`, reaching the server at `00.115` → **35 ms** across aligned captures. The server **begins transmitting response TCP data** at `01.615` → **1.500 seconds** elapsed between request arrival and first response bytes leaving the server. Return transit takes `01.647 − 01.615 = 32 ms`.

This supports a clear finding: **most transaction wait time occurred between request TCP data reaching the server and response TCP data leaving the server**, not in WAN propagation of those packets. Yet **1.500 seconds is not automatically "HTTP handler time"**: it can span TLS handshake steps, incomplete multi-segment requests, accept queues, application logic, downstream DB calls, or reverse-proxy hops. Check **TCP ACK progression, TLS/HTTP stages, and handler logs** before blaming backend application code.

### 11.3. Never Automatically Equate TCP Data With HTTP Requests

With TLS and HTTP/2, `TCP data at 00.080` may not hold a **complete HTTP request**, and `response TCP data at 01.615` may not hold HTTP `200`. Separating TTFB and app time requires authorized **client instrumentation, server/proxy request logs**, or authorized decryption. Passive TCP pcaps prove **bytes transferred and observed timing**, not business semantics.

## 12. When a Packet Fails to Appear at the Next Point

Diagnostic rule: **"Seen at A, missing at B" is an observation to investigate, not proof of a packet drop.** At least five possibilities exist:

1. Packet was genuinely dropped by an **ACL/firewall/NAT/queue** between A and B.
2. Packet took an **alternate path** via ECMP, policy routing, failover, or tunnel bypassing B.
3. Capture filter at B **failed to match** due to NAT, IP family, VLAN, tunnel headers, fragmentation, or port shift.
4. B **missed recording the packet** due to buffer overflow, SPAN oversubscription, snaplen, offload/fast-path bypass, or late capture start.
5. The packets being compared are **not actually the same packet**: different TCP connection, relative sequence shift, proxy termination, IP fragment, or retry.

### Diagnostic Matrix Across Points A/B/C

| Verified Observation | Priority Suspect | Must Confirm Before Concluding |
| --- | --- | --- |
| A sends SYN; B ingress misses it | Client→gateway L2/routing/host firewall | Right interface/time/filter, ARP/ND, routes, capture drop counters |
| B LAN sees SYN; B WAN misses it | Gateway forwarding/filter/NAT/egress | NAT mapping, firewall drop reason, alternate egress interface/offload |
| B WAN sees SYN; C server misses it | WAN link, LB, outbound ACL | Capture on right server node, routing/BGP, transit counters |
| C gets SYN & sends SYN-ACK; A misses it | **Return path** or return-side ACL/NAT | Trace C→B→A, tuple translation, firewall session state |
| C receives request early, sends data very late | TLS/app/proxy/dependency or server queue | Server handler timestamps, app logs, full request receipt |
| C sends reply early; A receives late | Return transit, queue/drop, retransmission, buffer | Match exact packet across C→B→A and verify clock alignment |
| Client A retransmits TCP DATA; server C already saw original DATA | Return ACK loss/capture gap or return path drop | Locate ACK from C and trace it through B back to A |
| Proxy shows downstream flow yet zero upstream flow | Proxy routing/policy/queue/buffering (not necessarily NAT) | Proxy access logs, upstream connects, request IDs |

### Analyzing Retransmissions Across Two Captures

~~~text
Client A:
  0.000  TCP DATA Seq=1001 Len=1000
  1.000  TCP DATA Seq=1001 Len=1000  [Retransmission]

Server C:
  0.030  Receives DATA Seq=1001 Len=1000
  0.031  Sends ACK=2001

Gateway B / client side:
  No ACK=2001 observed on return path, or matching drop log exists
~~~

Assuming aligned clocks and verified flow identity, the data **reached the server**; the client's retransmission does not prove **forward DATA was lost**. Suspect return-path ACK loss/drop or capture loss of ACKs at A. If A actually received the ACK yet still retransmitted, inspect TCP stack state, reordering, corruption, timestamps, and capture integrity. **Never count every retransmission label in a merged capture as wire packet loss**, because the same packet appears across multiple vantage points.

### Packet Duplication After Merging

One SYN recorded at A, B1, B2, and C represents **one logical packet observed four times** (if matched properly), not four SYNs. When measuring loss or retransmission rates:

- Establish **packets emitted at one source point** as your baseline set.
- Compare against downstream/destination points rather than counting total rows in a merged file.
- Separate **true sender retransmissions** (fresh packet at source carrying same TCP seq) from **multi-vantage capture copies** (same packet at two taps).
- Flag unmatched or ambiguous packets explicitly rather than forcing artificial pairings.

## 13. Pitfalls That Distort Multi-PCAP Timelines

### 13.1. Capture Packet Loss or Unidirectional Capturing

`tcpdump` typically reports **packets captured / received by filter / dropped by kernel** on exit. Exact meanings depend on OS/capture driver; **0 drops in the tool never rules out upstream loss before the hook** (NIC ring, SPAN, TAP drops).

- Missing SYN near the server can simply be a **late-start capture**.
- Oversubscribed SPAN mirrors often drop one direction and create **false TCP Expert flags**.
- Capture filter `tcp port 443` misses ICMP errors, DNS/UDP, and portless non-initial fragments.
- Small snaplen strips TLS records or TCP options needed for correlation; frames record **`cap_len < len`**.
- VM/container captures on veth/tap vs. host namespaces can see different views than physical NICs.

Before claiming "wire packet loss," verify **whether both directions were captured at the same point**, capture drop counters, and potential BPF exclusions.

### 13.2. NIC Offloads Creating "Wire-Impossible" Large Host Records

**TSO/GSO/GRO/LRO/checksum offload** can cause host captures to show:

- Logical outbound TCP segments larger than link MTU prior to NIC segmentation.
- Multiple inbound wire segments coalesced into one buffer before the capture hook.
- TCP checksums marked **incorrect/unverified** because hardware fills them later.

Comparing a client host capture against a gateway SPAN often maps **one large client record to several smaller gateway packets**. Never claim a gateway fragmented IPv4 merely because `tcp.len`/`frame.len` differ—check **IP DF/MF/Fragment Offset** and real TCP segmentation. Disabling production offloads carries performance risk and requires formal change approval.

### 13.3. Relative TCP Sequences and Reused Tuples

Two captures can display mismatched relative `Seq=1` values when:

- One capture missed SYN, causing Wireshark to anchor relative numbering differently.
- Sequential TCP connections reuse the same IP:port tuple over time.
- A SYN proxy, L7 proxy, or load balancer terminates TCP and generates a **new ISN**.
- A middlebox normalizes or rewrites TCP sequences/ACKs.

Use **raw Seq/Ack (when available)** and isolate each connection by SYN/ISN, endpoints, and timing. Never match `Seq=1 Len=1000` blindly across two files without verifying those conditions.

### 13.4. Low-Precision Timestamps and Clock "Jumps"

Microsecond formatting in pcap timestamps does not guarantee microsecond accuracy; **decimal places do not prove true precision**. NTP clock steps, VM pause/resume, manual adjustments, or mismatched timezones produce non-monotonic timelines. Check time-sync logs and **clock jumps** before fitting linear drift.

If a merged capture shows:

~~~text
Client SYN out        10:00:00.100
Server SYN in         10:00:00.080
Client SYN-ACK in     10:00:00.150
~~~

never conclude the server received SYN before it left the client. Check **whether the first two frames truly belong to the same flow**, **time reference/timezone alignment**, and **clock offset or capture artifacts**. Never delete confusing packets just to clean up the view.

### 13.5. Not Every `mergecap` Row Is a Distinct Transmission

In a merged file, repeated packets arise from **multiple taps**, SPAN duplicates, or genuine retransmissions:

| Phenomenon | How to Identify | Rule |
| --- | --- | --- |
| **Multi-tap observation copy** | Identical post-mapping tuple, Seq/Ack/Len/Flags across taps A/B/C | One sender emission recorded multiple times |
| **True TCP retransmission** | Same sender emits matching seq range again at **same origin** with later timestamp | Same byte range transmitted a second time |
| **Network-duplicated packet** | Packet arrives multiple times at one receiver despite single sender emission | Check L2 loops/ECMP; do not label sender retransmit |
| **False match via wrapped/reused IDs** | Identical ID/Seq/port across distinct connections or timestamps | Verify full session context and sequence history |

### 13.6. Synchronized Clocks Still Face Asymmetric Routing

Even under tight PTP/NTP, A→C and C→A packets can cross **different paths**, firewalls, queues, and MTUs. Never estimate clock offset by assuming **equal forward and return delay** once path asymmetry is suspected; obtain **offset from trusted time-sync telemetry** or report **bounds** and explicit uncertainty.

### 13.7. TLS, HTTP/2, and gRPC Multiplexing Inside One Connection

Seeing data move on a TCP connection does not say which request ran:

- In **HTTP/2**, many requests/RPCs share one TCP connection; isolate via HTTP/2 stream ID and trace ID **where authorized decryption exists**.
- In **gRPC**, HTTP `200` headers can pair with error `grpc-status` in trailers; undecrypted pcaps cannot infer status from TCP ACKs.
- In **WebSocket**, idle long-lived connections carry zero app messages for periods; FIN/RST is transport-level and hides WS Close reasons when encrypted.
- In **HTTP/3**, QUIC/UDP provides no TCP SYN/FIN milestones.

Thus a **TCP** timeline is just one layer of the **transaction** timeline. Claiming "the server handler took 1.5 seconds" requires **handler logs** or tracing, not just a quiet TCP window.

## 14. Seven Multi-Capture Cases and Lessons Learned

### Case A — "Packet Reached the Server Before the Client Sent It"

**Context:** Client capture A logs SYN out at `10:00:00.000`; server capture C logs the same SYN in at `09:59:59.972`. An engineer assumes corrupted/forged pcaps.

**Evidence needed:** matching raw TCP SYN sequence/options, NAT translations, NTP/PTP telemetry, and bidirectional anchor pairs. In our normalized example, C's clock trails A by **60 ms**, placing aligned receipt at **10:00:00.032**.

**Conclusion:** raw order reflects **clock offset**, not backward time travel. Report aligned timestamps with assumptions and uncertainty bounds.

### Case B — Firewall Ingress Sees SYN, Egress Does Not

**Context:** Both client and firewall LAN ingress record SYN, yet firewall WAN egress shows nothing within 3 seconds.

**Diagnosis:** verify pre/post-NAT addresses, routing/egress interface, HA failover, capture filters, and offloads. If firewall drop logs record a **matching tuple, rule, and timestamp**, evidence for a **firewall drop** is strong. If packets exited a different WAN interface, missing traffic on the chosen WAN capture is **not** a drop.

**Lesson:** "absent from pcap" must always be paired with alternative egress paths and capture scope checks.

### Case C — Client Retransmits Even Though Server Received DATA

**Context:** Client captures retransmissions of `Seq=1001 Len=1000`. Server capture shows original DATA arrived and `ACK=2001` was transmitted, yet the gateway never forwarded the ACK back.

**Diagnosis:** suspect **return-path ACK loss/drop**, not forward DATA loss. Trace the ACK along server egress → gateway ingress/egress → client ingress, checking stateful firewall/NAT mappings and routing. Explicitly note that **TCP ACK does not guarantee the server app read the payload**.

### Case D — Proxy Opens a New Connection, Breaking Sequence Matching

**Context:** Client→edge TLS uses `Seq=4001 Len=600`, while proxy→backend opens a new source port and sequence space, re-segmenting after proxy processing/re-encryption.

**Diagnosis:** missing `Seq=4001` at the backend does not mean "proxy dropped the packet." These are **two distinct TCP conversations**. Correlate via proxy connection/request IDs, HTTP/2 stream IDs if available, upstream connect/TTFB logs, and aligned clocks—splitting latency into client→proxy, proxy queuing, and proxy→backend.

### Case E — Server Waited 2 Seconds to Respond While WAN Transit Was 25 ms

**Context:** Post-clock-alignment, request TCP DATA reached the server at `10:00:00.100`, server sent first response DATA at `10:00:02.100`, arriving at client at `10:00:02.125`.

**Interpretation:** the **2-second gap between server ingress and egress** points scrutiny toward server/proxy/TLS/app processing; return transit took **25 ms**. This holds only after proving **same transaction and packet**, full request arrival, and solid clock alignment—and still requires logs before labeling all 2 seconds "handler time."

### Case F — Flood of "Duplicates" After `mergecap`

**Context:** Merging three captures places one SYN across three frames 10–30 ms apart. A naive script counts three SYNs and alerts "SYN flood" or "200% retransmission rate."

**Interpretation:** this is likely **one SYN observed at three vantage points**. Retain capture/interface origin fields, deduplicate by tuple/fingerprint, compute retransmissions from a single sender vantage, and compare taps strictly for propagation timing. Never treat merged totals as single-NIC traffic stats.

### Case G — Client Timed Out DNS/UDP Yet Resolver Replied

**Context:** Client sent DNS/UDP ID `0x1a2b` from source port 55001; gateway WAN NAT translated source port to 42201, and the resolver replied 30 ms later—yet the client never received it.

**Diagnosis:** correlate **DNS ID/QNAME/QTYPE** with NAT mappings, tracking the reply across resolver egress, gateway WAN ingress, and LAN egress. If WAN sees the reply while LAN does not and conntrack logs mapping expiry or ACL drop, the fault lies in reverse NAT/policy. If LAN forwarded it while client missed it, inspect client L2/host firewall/capture drops.

**Lesson:** client timeouts **do not mean the resolver stayed silent**, and UDP lacks TCP retransmission markers for diagnosis.

## 15. Decision Tree for Reconstructing Incident Timelines

~~~mermaid
flowchart TD
    A["≥2 captures for same incident"] --> B["Log source, interface, timestamps, filter, drops"]
    B --> C["Map flow/transaction and NAT/proxy/tunnel topology"]
    C --> D{"Strong packet anchors across points?"}
    D -- "No" --> E["Use logs/trace IDs, run scoped captures\nDo not match by stream index"]
    D -- "Yes" --> F["Measure/estimate clock offset & drift\nDocument uncertainty"]
    F --> G["Create aligned copy, never alter original pcaps"]
    G --> H["Match packets across directions and hops"]
    H --> I{"Missing at next hop?"}
    I -- "Yes" --> J["Check NAT/route/ACL, capture drops,\nfilter, offload, alternate paths"]
    I -- "No" --> K["Measure per-hop transit & phase wait times"]
    J --> L["Correlate firewall counters and logs"]
    K --> M["Correlate TCP/TLS/HTTP/app traces"]
    E --> N["Report insufficient evidence clearly"]
    L --> O["State only proven findings,\npropose next test or approved fix"]
    M --> O
~~~

### Ten-Step Operational Procedure

1. **Define the incident:** absolute timestamp with timezone, hostname, IP/port, transport, request/trace ID, and user symptom.
2. **Map topology:** capture points along forward and return paths; note NAT, proxy, HA, VRF, tunnels, and DNS/CDN path shifts.
3. **Audit pcap quality:** bidirectional completeness, capture started before SYN, BPF filters, snaplen, offloads, capture drop counters, and clock health.
4. **Pick shared packet anchors:** post-mapping endpoints, Seq/Ack/Len/Flags, IP fragment/ICMP quotes, or DNS transactions—avoiding reusable IDs alone.
5. **Align timestamps:** use verified sync sources or multi-packet bidirectional estimates; log offset, drift, and uncertainty.
6. **Preserve originals:** generate aligned/merged working copies with transformation logs; never treat merged `tcp.stream` indices as stable IDs.
7. **Build an event table:** record event, capture point, raw time, aligned time, flow, packet fingerprint, and evidence source per row.
8. **Locate first divergence:** unforwarded packet, missing return ACK, stalled server DATA, unbuilt TLS/HTTP response, or proxy buffering.
9. **Test competing hypotheses:** alternate route, clock error, capture drop, multi-tap duplicate, or downstream app wait—claim "root cause" only after ruling out major alternatives.
10. **Verify after approved action:** re-test the same flow/path, measure the failing hop again, and confirm TCP/TLS/HTTP or business recovery rather than relying on `ping`.

## 16. Self-Assessment Exercises With Answers

| Data | Question | Evidence-Based Answer |
| --- | --- | --- |
| Same TCP SYN at client & gateway, raw gateway timestamp 125 ms later | Is WAN delay definitely 125 ms? | **No**; difference combines clock offset and path delay |
| Bidirectional pairs A→B and B→A give +125 ms and −75 ms diffs | Offset B−A under near-symmetry? | **+100 ms**, estimated one-way delay **25 ms** |
| Only one packet A→B with +125 ms raw diff | Can offset and one-way delay be solved uniquely? | **No**; one equation cannot solve two unknowns |
| Gateway B runs +100 ms ahead of A | Which sign for `editcap -t` to align B to A? | Shift timestamps **−0.100 s** on a copy (assuming steady offset) |
| Offset is +100 ms at start, +112 ms after 20 minutes | Does one fixed shift fit the whole file? | **Not necessarily**; check clock drift and queue/path shifts |
| Same SYN appears 4 times after merging four taps | Did client send 4 SYNs? | **No**; likely one SYN observed at 4 vantage points |
| `tcp.stream == 7` in client and server pcaps | Guaranteed same connection? | **No**; Wireshark assigns indices locally per file |
| NAT rewrites client port 53142 to 41234 | Is it a brand-new TCP connection? | **Not necessarily**; SNAT commonly translates source port |
| Reverse proxy upstream uses different TCP Seq than client | Did the proxy lose packets? | **No**; two independent TCP connections paired via logs |
| Relative `Seq=1` in two captures | Do both packets share the same raw Seq? | Uncertain; check **ISN/raw Seq and capture start** |
| TCP RST carries server source IP | Did the server process definitely emit it? | **Unproven**; firewall/proxy can spoof/inject RST |
| A sends DATA, C receives DATA, A retransmits without ACK | Was forward DATA A→C definitely lost? | **No**; check return ACK loss or capture gap at A |
| PCAP B lacks a packet seen in A | Proves firewall B dropped it? | **No**; verify BPF, NAT, alternate routes, offloads, and capture drops |
| Merged capture flags Retransmission lines | Can we count them directly as wire loss rate? | Not directly; multi-tap copies inflate counts |
| Epoch timestamps valid, yet two hosts use different timezones | Safe to subtract local wall-clock strings? | **No**; convert to common epoch/UTC and check clock accuracy |
| Server ingress sees DATA at T=0.100, egress sends reply at T=1.600 | Did the app handler take 1.500 s? | **No**; observed gap includes TLS, queues, app, and dependencies |
| Identical DNS ID and QNAME 5 minutes apart | Same DNS request? | **Not guaranteed**; transaction IDs get reused |
| Trailing IPv4 fragment lacks UDP header | Will `udp port 443` BPF always capture it? | **No**; non-initial fragments can be dropped |
| TLS 1.3 pcap hides HTTP status | Server never replied? | **No**; application payload is encrypted |
| QUIC changes 5-tuple after NAT rebinding | Did app definitely open a new connection? | **No**; check QUIC Connection ID and migration telemetry |
| Sender NIC capture shows oversized TCP "packet" | Did a router fragment IPv4? | **No**; likely TX TSO/GSO before wire segmentation |

### Exercise A — Computing Offset and Delay From Bidirectional Pairs

**Prompt:** Captures A and B match packets accurately. Packet A→B gives `t_B,in − t_A,out = +84 ms`. Packet B→A gives `t_A,in − t_B,out = −36 ms`. Within a short window with stable clocks and nearly equal forward/reverse transit, estimate clock offset and delay.

**Solution:**

~~~text
Offset B-A ≈ (84 - (-36)) / 2 = +60 ms
One-way delay ≈ (84 + (-36)) / 2 = 24 ms
Round-trip delay A->B + B->A ≈ 48 ms
~~~

Assuming only **non-negative one-way delays**, strict bounds put offset within **36–84 ms**; 60 ms is the symmetric estimate. If forward/return paths or queues differ, never present 24 ms as exact one-way delay.

### Exercise B — Separating Gateway Time from Path Transit

**Prompt:** Post-alignment, one SYN appears at A out at 0 ms, B LAN ingress at 8 ms, B WAN egress at 13 ms, and C server ingress at 35 ms. Find the two transit segments and observed gateway span.

**Solution:**

- A→B LAN = **8 ms**.
- B LAN ingress→B WAN egress = **5 ms**.
- B WAN→C ingress = **22 ms**.
- Total A→C = **35 ms**.

These measure differences between capture hooks—never assume all 5 ms is strictly "NAT CPU work," as queues, timestamp paths, SPAN, and alignment jitter also contribute.

### Exercise C — Falsifying a Packet Loss Hypothesis

**Prompt:** Server C received TCP DATA `Seq=1001 Len=1000` and emitted `ACK=2001`. Client A logs retransmissions for that byte range. Firewall B WAN shows the ACK, and LAN egress also forwarded the same ACK. Client A **shows no ACK** inside a short pcap with rising capture drop counters. Can you conclude firewall B dropped the ACK?

**Solution:** **No.** B LAN egress evidence proves the ACK crossed B; the firewall-drop hypothesis is falsified. Check segment B→A, A's incomplete capture, source socket/seq validity, and NIC counters. Never conclude missing network traffic from a pcap that **suffered capture drops**.

### Exercise D — NAT, Proxies, and Request Logs

**Prompt:** At the client, TLS flow `192.0.2.10:53142 → 198.51.100.20:443` has `TCP Seq=5001 Len=800`. Behind a reverse proxy at the backend, traffic shows `203.0.113.5:45555 → 10.20.30.40:8080` with `Seq=12345 Len=600`. Which fields link both phases?

**Solution:** **Proxy request ID/trace ID**, downstream/upstream connection metadata, aligned timestamps, HTTP method/path (when authorized in logs), upstream target, trusted proxy-injected headers, and application logs. Never expect matching TCP Seq/Len/IP/ports across a terminating proxy.

### Exercise E — Fragmentation Missing From One Capture

**Prompt:** Client emits a large UDP message as an IPv4 datagram with `DF=0`. Gateway capture using BPF `udp port 443` sees only fragment 1, while server capture using `ip proto 17` sees both fragments. Did the gateway drop fragment 2?

**Solution:** **No.** Port-based UDP BPF filters at the gateway drop **non-initial fragments** because they lack a UDP header. Check MF/Fragment Offset/Identification, match captures at the IP layer with proper filters, and audit drop counters before concluding.

### Exercise F — Choosing Milestones for Slow HTTP Diagnosis

**Prompt:** Client sends TLS application data at `0.000 s`, server sends TCP ACK at `0.040 s`. Server first sends TLS application data back at `2.000 s`, received by client at `2.030 s`. An engineer claims "the handler took 1.960 s." Is that proven?

**Solution:** **Not yet.** The TCP ACK only confirms byte delivery—the payload could still be part of TLS handshake or an incomplete request. Correlate protocol phases, full request arrival, handler start/end logs, and downstream latencies. You can accurately report **1.960 seconds between observed TCP ACK and first server DATA** on the verified timeline, rather than labeling it application handler time immediately.

## 17. Multi-Capture Timeline Reconstruction Report Template

~~~text
Incident ID, analyst, timestamp, and timezone:
Symptom, request/transaction/trace ID (redact secrets):
Endpoint/hostname, protocol, IPv4/IPv6, forward & return paths:
Capture points A/B/C/... and interface/VRF/VLAN/namespace:
Original pcap filenames, secure storage paths, and integrity hashes:
Capture start/end, BPF filters, snaplen, drops/capture gaps:
OS, Wireshark/tshark version, timestamp source (software/hardware):
Clock sync status at incident time, timezone, resolution, skew/drift:
Pre-/post-NAT 5-tuples per leg; proxy termination / HTTP2 streams:
Matching anchors: per-file frame numbers, flags, Seq/Ack/Len, direction:
Estimated clock offset vs. reference per host, method, and uncertainty:
Time shifts applied to copies (value/sign), drift adjustment if any:
Aligned event milestones: A out, B in/out, C in/out, return path:
Per-hop delays and server/proxy wait times:
Missing/duplicate/retransmitted packets, drop counters/reasons with proof:
DNS/TLS/HTTP/gRPC/app logs used to join the transaction:
Proven facts (with packet/log references):
Unproven or falsified hypotheses:
Measurement limits and conclusion confidence:
Follow-up check or approved remediation, rollback plan:
Post-fix verification and residual risks:
~~~

### Companion Event Table

| Event ID | Point | Packet / Request Fingerprint | Raw Time | Corrected Time | Evidence & Certainty |
| --- | --- | --- | --- | --- | --- |
| E1 | A outbound | TCP SYN, original tuple, Seq=X | `00.000` | `00.000` | Pcap A, packet verified |
| E2 | B ingress | Same SYN post-NAT mapping | `00.110` | `00.010` | Pcap B + NAT log, offset B−A=100 ms |
| E3 | B egress | Same SYN post-SNAT | `00.112` | `00.012` | Pcap B; 2 ms observed inside gateway |
| E4 | C ingress | Same SYN reaching server | `−00.028` | `00.032` | Pcap C; offset C−A=−60 ms |
| E5 | C egress | First response data post-request | `01.555` | `01.615` | Pcap C; HTTP status not yet decoded |
| E6 | A ingress | Response-side DATA | `01.647` | `01.647` | Pcap A; matched byte/Seq in direction |

Values match the **simulated example** in Section 11. In real incidents, always add **resolution, uncertainty, and error bars** across distinct clocks; never format corrected times to six decimal places and claim microsecond accuracy when sync lacks it.

## 18. Key Takeaways

**Two pcaps do not automatically form an accurate timeline just because they were merged.** First establish **capture point, interface, clock health, routing path, and exact packet correlation**. NAT translates IP/port; proxies open new flows; TLS/HTTP2/QUIC obscure requests/streams; and NIC offloads or capture drops make packets look "lost" or "duplicated."

**Raw timestamps from two machines never equal wire network latency.** Separate clock offset, drift, and jitter from transit delay using bidirectional packet pairs or verified time-sync sources, preserve untouched originals, and shift timestamps strictly on working copies. When proof falls short, report **estimated bounds** or mark unknowns rather than fabricating precision.

The disciplined end-to-end flow is: **identify the transaction → pick multi-point captures → match packets/flows at the right layer → calibrate clocks with verification → trace A out/B in/B out/C in and return → isolate the first missing or stalled hop → cross-check logs and counter-evidence → re-verify after fixes**. Change DNS, IP, routing, TCP, TLS, firewalls, MTU, or timeouts only when the timeline isolates the **actual failure mechanism**, never by guesswork.
