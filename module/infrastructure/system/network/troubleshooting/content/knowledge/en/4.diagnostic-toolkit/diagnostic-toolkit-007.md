# Using tcpdump, Wireshark, and tshark for Targeted Packet Analysis

## Learning Objectives

After completing this lesson in the **Diagnostic Toolkit** chapter of the **NETWORK_TROUBLESHOOTING** module, you will be able to:

- Explain the distinct roles of **tcpdump**, **Wireshark**, and **tshark** in capturing, reading, and analyzing network traffic.
- Define **measurement objectives, capture points, timing, and filters** driven by specific symptoms rather than capturing indiscriminately.
- Distinguish **capture filters** from **display filters**, and write valid filters for DNS, TCP, TLS, HTTP, and target IPs/ports.
- Identify signatures of TCP handshakes, retransmissions, RSTs, DNS queries, and TLS handshakes while stating the inferential limits of packet captures.
- Combine packet captures with `dig`/`nslookup`, `curl`, routing checks, firewall logs, and application logs to isolate faults on evidence and verify fixes afterward.

This lesson emphasizes **choosing tools based on the diagnostic question**. A PCAP containing millions of packets is far less useful than a short, targeted capture with clearly defined source, destination, and time window.

## 1. What Evidence Does Packet Analysis Provide?

A packet capture records frames/packets observed at **a specific interface or observation point**. Depending on protocol and capture location, you can inspect source/destination addresses, ports, packet ordering, TCP flags, sequence/acknowledgment numbers, timestamps, partial DNS/TLS details, and sometimes unencrypted application payloads.

For instance, a user reports: "API `https://api.example.com` intermittently times out." Independent hypotheses include:

1. DNS returns an unexpected address or queries receive no answer.
2. The client sends TCP SYN but receives no SYN-ACK; the issue may lie in routing, ACL/firewall, NAT, the server, or the return path.
3. TCP handshake completes, yet the TLS handshake fails.
4. TCP and TLS complete, yet slow upstream processing prevents timely HTTP responses.
5. Packet loss/retransmissions or MTU issues destabilize data transfer.

A packet capture tests these hypotheses, with a critical caveat:

> **Not seeing a packet at one observation point does not mean it exists nowhere else.** The packet may traverse another path, miss mirroring, be dropped by a filter, be dropped during capture itself, or fall outside the capture window.

### Evidence Selection Table by Objective

| Question | Where to Observe? | Evidence to Look For | What Cannot Yet Be Concluded |
|---|---|---|---|
| Did the client send a DNS query? | Client host / resolver | DNS query, transaction ID, response, RCODE, latency | Healthy DNS guarantees HTTPS works |
| Can TCP 443 be established? | Client, optionally server too | SYN → SYN-ACK → ACK, or repeated SYN/RST | Repeated SYN on client proves a specific firewall blocked it |
| Which side sent TCP RST? | Near both ends or gateway | IP/port/sequence and RST timestamp | Source IP in capture always proves which physical box forged RST |
| Did HTTPS fail at TLS or HTTP? | Client and TLS termination point | ClientHello, ServerHello, TLS alert; HTTP status from tools/logs | Reading full HTTP bodies from encrypted TLS |
| Why is the connection slow? | Client/server, suspected network segment | Observed RTT, TCP retransmissions, duplicate ACKs, window, phase gaps | Every retransmission stems from link packet loss |
| Which segment drops packets? | At least two vantage points bracketing the segment | Packet seen before segment yet absent after it, same flow/time | A single capture pinpoints the exact dropping hop |

## 2. Three Tools: Picking the Right Role

| Tool | Strengths | When to Use | Key Limitations |
|---|---|---|---|
| **tcpdump** | Lightweight terminal capture, filters during capture, writes PCAP | Linux servers, VMs, container hosts, SSH sessions, quick reproductions | Less intuitive for multi-layer conversation inspection than GUIs |
| **Wireshark** | GUI, deep protocol dissectors, Follow Stream, graphs, Statistics, Expert Info | Deep offline inspection of captures, comparing flows, spotting anomalies | Needs GUI; large files consume heavy RAM; expert labels are hints, not root cause |
| **tshark** | CLI powered by Wireshark dissectors, deep filtering and field extraction | Headless machines, batch processing, extracting timestamps/flows/DNS, automation | Complex flag syntax; wrong fields or filters strip context |

These three tools **complement one another**. A common workflow captures with `tcpdump`, triages quickly with `tshark`, and inspects suspicious flows in `Wireshark`.

Examples below use Linux and standard libpcap/Wireshark syntax. On Windows, Wireshark and tshark typically require Npcap; interface names and privileges vary by OS. Capture traffic only on systems you are authorized to inspect, within approved access and data scope.

## 3. Preparation Before Capturing

### 3.1. Document Five Essential Factors

1. **Specific symptom:** DNS timeout, HTTPS 502, TCP reset, slow transfer, or packet loss?
2. **Source and destination:** client IP, server IP, hostname, TCP/UDP port; explicitly note IPv4/IPv6.
3. **Vantage point:** client machine, server, proxy, firewall, Kubernetes node, SPAN/TAP?
4. **Time window:** start before reproducing the error, keep duration reasonable, record timestamps/timezone.
5. **Control result:** healthy machine/path, simultaneous control test, application or firewall logs.

When a hostname resolves to multiple IPs via load balancing/CDN, record **the actual IP the client connected to during the failure**, rather than running one DNS lookup and assuming every request hits the same IP. With proxies or VPNs, the real network path can differ from the client's local view.

### 3.2. Choosing the Right Interface and Vantage Point

On Linux:

```bash
ip -br address
ip route get 203.0.113.10
sudo tcpdump -D
```

`203.0.113.10` is a documentation-reserved address; substitute an authorized test target. `ip route get` indicates the interface/route the kernel expects to choose; it does not prove traffic completes the path. `tcpdump -D` lists capture-capable interfaces. In container or network-namespace setups, interfaces visible on the host may differ from those seen by the app.

`-i any` on Linux helps when unsure of the interface, though it lacks full link-layer details like Ethernet headers on a physical NIC and can show duplicate hops or obscure per-leg context. Once the right interface is known, capture directly on it.

**Capture location determines what can be seen:**

```text
Client (capture A)
   |
   |  LAN / Wi-Fi
   v
Router / Firewall / VPN / NAT
   |
   v
Proxy / Load balancer (capture B if authorized)
   |
   v
Backend service (capture C)
```

If A sees outbound SYN yet B does not, first verify A and B genuinely sit on **the same flow's path** and filters account for NAT. If B sees SYN yet C does not, focus on the B-to-C leg. Capturing on a normal switch port does not automatically see all VLAN traffic; observing other paths generally requires properly configured TAP/SPAN ports.

### 3.3. Capture Only Enough and Protect Data

Packet captures can contain internal IPs, hostnames, cookies, identifiers, unencrypted payloads, or application secrets. Capture briefly, use narrow filters, store files in access-controlled locations, and avoid sharing raw PCAPs broadly. Before sending artifacts to other teams, consider exporting only needed fields and redacting sensitive data.

To avoid missing session setup, **start capturing before triggering the request**. Synchronize clocks via NTP across hosts when correlating captures at both ends; a few seconds of skew can reverse apparent cause and effect.

## 4. Distinguishing Capture Filters from Display Filters

This is the most common syntax mistake when learning packet tools.

- **Capture filter** (BPF/libpcap syntax): selects packets **during capture**; excluded packets are generally discarded and cannot be recovered from that file.
- **Display filter** (Wireshark syntax): filters packets **already captured** for viewing/analysis; underlying packets remain intact in the capture file.

| Goal | Capture Filter — tcpdump, tshark `-f` | Display Filter — Wireshark, tshark `-Y` |
|---|---|---|
| Traffic involving an IPv4/IPv6 host | `host 203.0.113.10` | `ip.addr == 203.0.113.10` (IPv4) |
| TCP port 443 | `tcp port 443` | `tcp.port == 443` |
| Traditional DNS on UDP/TCP port 53 | `port 53` | `dns` |
| Specific source and destination IPs | `src host 192.0.2.10 and dst host 203.0.113.10` | `ip.src == 192.0.2.10 && ip.dst == 203.0.113.10` |
| TCP SYN initiating connection | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1 && tcp.flags.ack == 0` |
| TCP reset | `tcp[tcpflags] & tcp-rst != 0` | `tcp.flags.reset == 1` |
| Packets flagged by Wireshark as retransmission | No direct BPF equivalent | `tcp.analysis.retransmission` |
| One TCP conversation assigned ID 3 by Wireshark | No `tcp.stream` attribute in BPF | `tcp.stream == 3` |

Note: `tcp[tcpflags] & tcp-syn != 0` matches **both initial SYN and SYN-ACK**. To isolate initial SYNs in display filters, also require ACK == 0. `ip.addr` matches **IPv4**; use `ipv6.addr` for IPv6. DNS over HTTPS (DoH), DNS over TLS (DoT), or cached lookups do not necessarily appear on UDP/53. Never filter `port 53` alone and claim "the host made no DNS lookup".

**Filter sizing rule:** if the cause is uncertain, capture broadly enough to retain context (e.g., both DNS and TCP/TLS for the target), without capturing so widely that files blow up.

## 5. tcpdump: Targeted Capture on Source/Destination Hosts

### 5.1. Quick Terminal Inspection

```bash
# Observe traffic with a specific IP, skipping reverse name/port lookups.
sudo tcpdump -i eth0 -nn 'host 203.0.113.10'

# TCP 443 only, cap at 100 packets; exits automatically once reached.
sudo tcpdump -i eth0 -nn -c 100 'host 203.0.113.10 and tcp port 443'

# Observe standard port 53 DNS to a hypothetical resolver.
sudo tcpdump -i eth0 -nn 'host 192.0.2.53 and port 53'
```

Flag meanings:

- `-i eth0`: interface to listen on; substitute the real interface.
- `-nn`: skips resolving IPs to hostnames and ports to service names, keeping output easy to compare.
- `-c 100`: stops after 100 matching packets; if your target request sits outside those 100 packets, evidence is incomplete.
- Single-quoted expression: BPF capture filter.

### 5.2. Writing PCAPs for Offline Analysis

```bash
# Start before reproducing the error; Ctrl+C to stop.
sudo tcpdump -i eth0 -nn -s 0 \
  -w api-443.pcap 'host 203.0.113.10 and tcp port 443'

# Read back with full date/time timestamps.
tcpdump -nn -tttt -r api-443.pcap

# If the capture is broader, apply an extra read-time filter.
tcpdump -nn -r api-443.pcap 'tcp port 443'
```

`-w` writes packets to disk rather than printing summaries live. `-s 0` captures full packet lengths provided by the NIC/OS; files grow noticeably larger. Because `api-443.pcap` can hold sensitive data, store it in a controlled directory.

**Do not infer from one `tcpdump` line that a request succeeded:** if you see SYN, look for SYN-ACK and ACK; if you only see client payload, look for server replies, HTTP status codes from appropriate tools, or application logs.

### 5.3. Triggering a Reproducible Test

In terminal A (capture):

```bash
sudo tcpdump -i eth0 -nn -s 0 \
  -w issue-443.pcap 'host 203.0.113.10 and tcp port 443'
```

In terminal B (reproduce symptom while preserving TLS/SNI hostname):

```bash
# IP and hostname are illustrative; replace with real values.
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
```

Once `curl` exits, stop the capture and log timestamps and outputs from both terminals. `--resolve` pins the IP only for that connection while preserving HTTP Host and TLS SNI—ideal for testing a known IP without altering HTTPS semantics.

If DNS needs verification, run a **dedicated capture including DNS**; filtering solely `tcp port 443` misses traditional DNS queries.

## 6. Wireshark: Analyzing Flows and Event Sequences

### 6.1. Opening and Orienting

1. Open `issue-443.pcap` on an authorized analysis workstation.
2. Inspect **frame time**, Source, Destination, Protocol, Length, and Info; verify the capture matches expected source/destination IPs.
3. Narrow the view with the **Display Filter** bar, e.g., `ip.addr == 203.0.113.10 && tcp.port == 443`.
4. Select a packet and expand Ethernet/IP/TCP/TLS/DNS in **Packet Details** to inspect fields and related packet links.
5. Open **Statistics → Conversations** or **Endpoints** to see active flows/IPs/ports and byte counts. Use **Follow → TCP Stream** to trace a single session.
6. Check **Statistics → I/O Graphs** for changes over time; **Analyze → Expert Information** highlights retransmissions, duplicate ACKs, or protocol anomalies.

Exact menu names vary slightly across Wireshark versions. Warnings in Expert Information **do not prove root cause on their own**: they reflect heuristics on observed packet sequences and can be triggered by capture drops or packet reordering.

### 6.2. Practical Display Filters

```text
dns
dns.qry.name == "api.example.com"
dns.flags.response == 1
dns.flags.rcode == 3

ip.addr == 203.0.113.10 && tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.stream == 3

tls
tls.handshake.type == 1
tls.handshake.extensions_server_name == "api.example.com"
http.response.code >= 500
```

Important notes:

- `dns.flags.rcode == 3`: the displayed DNS record shows NXDOMAIN; not enough to claim the domain fails across all resolvers permanently.
- `tcp.stream == 3`: a sequential ID **assigned by Wireshark inside this file**; opening another file changes the numbering.
- `tls.handshake.type == 1`: ClientHello, handy for spotting new TLS sessions; not the whole handshake.
- `http.response.code >= 500`: applies only to decoded HTTP—typically plaintext HTTP or decrypted traffic with proper keys. **You cannot directly filter HTTP status codes of encrypted HTTPS using a standard PCAP alone.**

In HTTPS, ClientHello and normally SNI are visible, though **Encrypted ClientHello (ECH)** can hide the server name; TLS 1.3 also encrypts much of the handshake and all application data. Never claim "the server sent no HTTP reply" merely because HTTP payloads are unreadable.

### 6.3. Follow Stream, Graphs, and Sequence Numbers

A TCP stream groups packets of one connection; `Follow TCP Stream` shows client/server directions and plaintext payloads when unencrypted. Keep Wireshark's **relative sequence numbers** enabled by default to trace SYN/ACK progression easily. For latency issues, correlate **TCP Stream Graphs** (where appropriate) and inter-packet timings with server logs.

Do not confuse `Delta time` between two consecutive visible packets with true request RTT. Accurate RTT requires matching paired request/response frames or TCP statistics; app processing, queuing, and tap placement skew naive intervals.

## 7. tshark: Terminal Analysis and Structured Evidence Extraction

### 7.1. Capturing Traffic with Capture Filters

```bash
# List available capture interfaces.
tshark -D

# Capture for 30 seconds in default PCAPNG format.
sudo tshark -i eth0 \
  -f 'host 203.0.113.10 and tcp port 443' \
  -a duration:30 \
  -w issue-443.pcapng
```

`-f` is the **capture filter**, `-a duration:30` auto-stops after 30 seconds, and `-w` writes the file. Do not try filtering deep TLS fields or `tcp.analysis.*` during capture; capture relevant traffic first, then filter with `-Y` offline.

### 7.2. Offline Reading and Filtering

```bash
# Print packet summaries for matching packets.
tshark -r issue-443.pcapng -Y 'tcp.port == 443'

# Export epoch timestamps, source, destination, ports, and TCP flags.
tshark -r issue-443.pcapng \
  -Y 'tcp.flags.syn == 1 || tcp.flags.reset == 1' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags

# List packets inferred as retransmissions.
tshark -r issue-443.pcapng \
  -Y 'tcp.analysis.retransmission' \
  -T fields -e frame.time_relative -e ip.src -e ip.dst -e tcp.stream

# Summarize TCP conversations.
tshark -r issue-443.pcapng -q -z conv,tcp
```

`-Y` applies a **display filter** to existing captures. `-T fields` with `-e` extracts columns to align with incident logs. `ip.src`/`ip.dst` are IPv4 fields; for IPv6, substitute or add `ipv6.src` and `ipv6.dst`. Blank output cells normally mean that field does not exist in that packet, not corrupted data.

### 7.3. Extracting DNS Evidence

Assuming port 53 DNS traffic was captured:

```bash
tshark -r dns-check.pcapng \
  -Y 'dns' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e ip.dst \
  -e dns.id -e dns.qry.name \
  -e dns.flags.response -e dns.flags.rcode \
  -e dns.a
```

Match transaction ID, addresses/ports, and timestamps to pair queries with responses; `dns.id` alone is not globally unique across all network traffic. Queries can use UDP, TCP, or encrypted DNS depending on client config. If no queries appear in the capture, check caching, active resolver, DoH/DoT, interface, timing, and filters before saying "DNS isn't running".

## 8. Four Packet-Capture Diagnostic Scenarios

### Scenario A — DNS Resolution Times Out

**Context:** `curl` fails name resolution on host A; host B in the same organization succeeds.

**Goal:** determine whether host A sends DNS queries to the expected resolver, gets replies, and what those replies contain.

```bash
# Example resolver 192.0.2.53, capturing both UDP and TCP on port 53.
sudo tcpdump -i eth0 -nn -s 0 -w dns-check.pcap \
  'host 192.0.2.53 and port 53'
```

From a second terminal, run a controlled query with `dig @192.0.2.53 api.example.com A` if `dig` is installed and that resolver is authorized. Then inspect the file in Wireshark (`dns`) or tshark.

- **Query + response, RCODE=0:** resolver answered; verify the returned answer matches expectations and whether the client actually used it.
- **Query + NXDOMAIN:** name does not exist per that resolver at test time; compare DNS zones, search domains, and alternate resolvers.
- **Query, no response at client:** investigate the resolver or intermediate network hops, and rule out capture packet drops.
- **No query seen:** may be cached, using DoH/DoT, routed out another interface, or the test did not trigger a lookup.

**Never conclude** "the DNS server is down" from a single client-side capture alone.

### Scenario B — TCP 443 Timeout vs. Connection Refused

**Context:** DNS lookup succeeds, yet `curl` times out connecting to an IP:443.

```bash
sudo tcpdump -i eth0 -nn -s 0 -w tcp443.pcap \
  'host 203.0.113.10 and tcp port 443'
```

In Wireshark, filter `tcp.port == 443` and inspect chronological sequence across both directions of the same flow.

```text
Normal connection:
Client                    Server
  | -------- SYN -------> |
  | <----- SYN,ACK ------ |
  | -------- ACK -------> |
  |        data ...       |

No SYN reply seen at client:
Client                    ?
  | -------- SYN -------> |
  | -------- SYN -------> |   (retransmitted after timeout)
  | -------- SYN -------> |
  |   no SYN-ACK seen     |

Active refusal or reset:
Client                    Peer / middlebox
  | -------- SYN -------> |
  | <------- RST -------- |
```

**Accurate interpretation:**

- Repeated SYN **at client** with no SYN-ACK: confirms the handshake did not finish at the observation point. Unknown whether packets dropped outbound, on the return path, or the server ignored them.
- RST seen: verify direction, address, port, and timestamp; could originate from the server, host stack, or a middlebox.
- SYN/SYN-ACK/ACK seen: TCP handshake succeeded; if the app still fails, move to TLS or later stages.
- One successful TCP handshake **does not guarantee** subsequent connections succeed, especially across multiple backend IPs.

If you can capture on both ends, correlate **the same 5-tuple** (source IP, source port, dest IP, dest port, protocol)—accounting for NAT—within the same time window. A firewall log showing a matching deny rule is far stronger evidence than guessing from a timeout.

### Scenario C — TCP Works Yet TLS Fails

**Context:** TCP 443 handshake finishes; `curl -v` reports certificate verification failure or TLS handshake failure.

**Goal:** check whether TLS starts, whether a TLS alert or disconnect occurs, and correlate with client/server messages.

In Wireshark:

```text
tcp.port == 443 && tls
tls.handshake.type == 1
tls.alert_message
```

In tshark:

```bash
tshark -r tls-issue.pcapng \
  -Y 'tls.handshake.type == 1 || tls.alert_message' \
  -T fields -e frame.time_relative -e ip.src -e ip.dst \
  -e tls.handshake.extensions_server_name -e tls.alert_message.desc
```

Cross-check `curl -v` or TLS termination logs: hostname, chain/CA, certificate validity dates, SNI config, supported protocols, and client/server clocks. TLS alerts in captures may be unreadable due to encryption or missing decoders. PCAP alone is **insufficient** to diagnose certificate validation failures; the client normally reports the exact validation error. Never disable certificate verification as a workaround.

### Scenario D — Slowness, Retransmissions, and Suspected MTU Issues

**Context:** HTTP requests are intermittently slow, especially on large responses or over VPN.

**Goal:** determine if packet retransmissions, abnormal ACKs, zero windows, or packet-size limits occur; separate slow network from slow backend processing.

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.window_size_value == 0
icmp
icmpv6
```

- Check whether retransmissions cluster on one flow, timestamp, and payload size.
- Compare byte progression speed against `curl` timings (`time_connect`, `time_appconnect`, `time_starttransfer`, `time_total`) and backend logs.
- For suspected MTU/PMTUD faults, inspect packet sizes, TCP SYN MSS advertisements, ICMP **Fragmentation Needed** (IPv4), or ICMPv6 **Packet Too Big**; absence of ICMP in a capture does not prove those messages never existed.
- Repeat tests across different networks/VPNs using the same IP and payload type; note variance.

Wireshark flags retransmissions based solely on packets **it sees**. TCP retransmissions can stem from congestion, path changes, or packet loss; capture drops, out-of-order delivery, or host NIC offloading can also produce misleading flags. Two-ended captures and kernel capture drop counters yield far firmer conclusions.

## 9. When Packets Can "Mislead" the Analyst

### 9.1. Wrong Capture Location or Overly Narrow Filter

A reverse proxy can terminate client TLS and open a separate TCP session to the backend. Capturing at the backend reveals the proxy's IP, different ports, and a different stream; never expect the same `tcp.stream` or 5-tuple on both sides of a proxy. NAT also rewrites IPs/ports. Document address translations and intermediate hops when correlating evidence.

Filtering solely `tcp port 443` misses DNS, ARP/Neighbor Discovery, MTU ICMP errors, and UDP 443 used by QUIC/HTTP/3. When the failing layer is unclear, include enough protocols to test hypotheses while still scoping by host, subnet, interface, and duration.

### 9.2. Checksum Errors, TSO/GSO/GRO, and Capture Drops

Host-based captures often show **incomplete checksums** because NIC checksum offloading happens after the capture hook; "bad checksum" on outbound host captures does not mean packets are corrupted on the wire. TSO/GSO/GRO can also make host-captured segment sizes appear larger than physical wire frames.

Under heavy load, packets may be **dropped by kernel** or tool buffers; check `tcpdump`'s end-of-session drop counters. Missing frames create false TCP analysis warnings. Only alter offload settings on live systems with approval and a change plan; comparing against a TAP/SPAN or peer capture is safer.

### 9.3. Encrypted Traffic and Clocks

With HTTPS/TLS, QUIC, VPNs, and encrypted DNS, application contents are hidden. Seeing TCP/TLS/UDP **does not mean** you can read HTTP codes, request payloads, or responses. Pair captures with request IDs, client response headers, and application logs.

When aligning client and server captures, sync clocks with NTP, use UTC or explicit timezones, and mark test start/end times. A few seconds of clock drift can make a response appear to arrive before its request.

## 10. Short Workflow from Symptom to Conclusion

1. **Define the symptom:** source, target, hostname, port, time window, reproduction steps, expected vs. actual result.
2. **Select vantage point and filters:** capture filter by IP/port/interface for a targeted test; retain necessary context if protocol is uncertain.
3. **Capture before reproducing:** save `pcap` or `pcapng`, timestamps, executed commands, and VPN/proxy/IPv4/IPv6 state.
4. **Read layer by layer:** DNS → IP/route → TCP/UDP → TLS → HTTP/app; separate what is proven from what cannot be inferred.
5. **Cross-check independently:** `curl -v`, `dig`, routing tables, firewall/NAT logs, reverse proxy and backend logs; compare two capture points if needed.
6. **Report evidence-backed hypotheses:** cite frame/time/flow, capture point, confidence level, and next test. Modify configs only once evidence confirms the cause; retest after fixing.

### Sample Handover Note with Capture File

```text
Incident     : HTTPS to api.example.com:443 times out ~6/10 attempts
Time window  : 2026-12-08 09:30–09:35 UTC+07:00 (hypothetical example)
Client       : 192.0.2.10, interface eth0, VPN off
Target       : 203.0.113.10:443, hostname api.example.com
Capture      : client-tcp443.pcap (stored in controlled internal repo)
Filter       : host 203.0.113.10 and tcp port 443
Finding      : Client sent SYN at 09:31:12, 09:31:13, 09:31:15;
               no SYN-ACK observed in client-side capture.
Control      : Another source completed TCP handshakes during the same window.
Interim note : TCP handshake does not complete from this source at test time.
Unknowns     : Whether traffic drops outbound, on return path, or server ignores it.
Next step    : Correlate firewall logs and destination-side capture at matching timestamps.
```

**Note:** All IPs, timestamps, and domains above are illustrative. In real reports, never expose cookies, tokens, passwords, or sensitive captures on public channels.

## 11. Self-Practice Exercises

**Exercise 1 — Verifying DNS:** Capture packets for a `dig` query to a lab resolver you manage. Using Wireshark or tshark, record timestamp, queried name, response code, and returned IP. If no packets appear, list at least three possible explanations before touching DNS config.

**Exercise 2 — Comparing Two TCP Paths:** In an authorized lab, attempt TCP connections to a listening port and an unlistened port. Capture both sessions. Identify SYN, SYN-ACK, ACK, or RST, and state a bounded conclusion: unlistened ports usually return RST, though firewall drop policies can behave differently.

**Exercise 3 — Reading an HTTPS Trace:** Send an HTTPS request to a lab server. In Wireshark, locate the TCP handshake, TLS ClientHello, and visible handshake metadata. Explain why you cannot read the HTTP status code directly from encrypted HTTPS traffic, and identify where to obtain it (`curl`, reverse proxy, or application logs).

**Exercise 4 — Checking Completeness:** On the same flow, compare a capture filtered by `tcp port 443` with one capturing both DNS + TCP/TLS for the test. List at least two diagnostic questions the first capture cannot answer.

### Quick Review Questions

1. In `tshark`, how do `-f` and `-Y` differ? Why is using `tcp.analysis.retransmission` as a capture filter invalid?
2. You see repeated SYN on the client and no SYN-ACK. Do you know exactly which firewall blocked the packet?
3. If Wireshark flags dozens of retransmissions, what must you check before declaring network packet loss?
4. Why might a server capture show no browser HTTP requests even though the browser connects successfully via HTTPS to a load balancer?

**Suggested answers:** (1) `-f` filters at capture time using BPF, `-Y` filters already-captured packets using Wireshark dissectors; (2) no, evidence from other points/logs is needed; (3) capture drops, timestamps, paths, offloading, out-of-order packets, congestion, and controls; (4) TLS may terminate at the load balancer, backend connections differ, or the backend sees proxied HTTP on another tuple.

---

**Key takeaway:** Packet capture answers **"which packets did this observation point see, when, and in which flow?"** Tcpdump captures efficiently, Wireshark enables visual deep-dives, and tshark automates structured filtering and extraction. Their greatest value is moving investigations from guesswork to hypothesis testing across DNS, IP/routing, TCP/UDP, TLS, and HTTP, verified across independent sources.
