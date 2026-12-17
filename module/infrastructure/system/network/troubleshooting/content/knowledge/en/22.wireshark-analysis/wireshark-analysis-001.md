# Reading Addresses, Ports, Flags, and Timestamps of a Specific Flow

A user reports that an HTTPS application sometimes takes more than 3 seconds to open a page. The capture file contains thousands of packets from many connections. If you simply search for `tcp.analysis.retransmission` and conclude "the network is dropping packets," or look at port `443` and attribute every packet to the failing API, your conclusion will easily be wrong. **The first step is to select one exact flow, identify which side is sending/receiving, and reconstruct the sequence of events over time.**

This lesson belongs to the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to read IP/MAC addresses, TCP/UDP ports, TCP flags, sequence/acknowledgment numbers, and timestamps; and to use appropriate filters to turn a large pcap into **evidence for a specific connection**. This methodology supports diagnosing from DNS, IP, routing, TCP, and TLS up to HTTP **without changing configuration before isolating the root cause**.

> **Conventions:** `192.0.2.10` (client), `198.51.100.20` (server), `203.0.113.5` (gateway) are IPv4 addresses in the documentation-reserved ranges; `2001:db8::/32` is an example IPv6 range. Timestamps, ports, TCP sequences, and logs in this lesson are all **synthetic data**, not real system measurements. Only capture traffic within authorized scope; a pcap may contain personal addresses, hostnames, tokens, cookies, and business data.

## 1. What Should You Be Able to Do After This Lesson?

After this lesson, the learner can:

1. Identify **the flow to investigate** from hostname, IP, transport, port pair, time, and observation host, rather than filtering all of port 443 and guessing.
2. Distinguish **capture filters** from **display filters**, and understand the limitations of each when data involves NAT, tunnels, or packet loss.
3. Read **source/destination IP, MAC, source/destination port**, identify the TCP initiator, and determine each packet's direction within the observation context.
4. Interpret **SYN, ACK, FIN, RST, PSH**, sequence/ack numbers, and TCP retransmissions without confusing a flag with a root cause.
5. Build a **timeline** from frame timestamps: SYN → SYN-ACK → ACK → TLS/application → FIN/RST, while recognizing clock skew when comparing clocks across multiple machines.
6. Recognize pcap limitations regarding HTTPS/TLS, HTTP/2 multiplexing, UDP/QUIC, and packets affected by NIC offload.
7. Produce an incident report that clearly separates **observations, inferences, hypotheses, and next discriminating checks**.

### A Consistent Layer-by-Layer Reading Approach

~~~mermaid
flowchart LR
    A["Select the right incident\ntime + endpoint"] --> B["Select the right flow\nIP/port/protocol"]
    B --> C["Read bidirectional packets\nflags, seq/ack"]
    C --> D["Order the timeline\nframe timestamps"]
    D --> E["Cross-check retransmits,\nTLS/HTTP, and logs"]
    E --> F["Isolate the failing hop\nand confidence level"]
~~~

A good output is **not** "there are 14 TCP packets," but rather, for example: "Client `192.0.2.10:53142` sent SYN to `198.51.100.20:443` at 10:00:00.000; server returned SYN-ACK after 32 ms; TCP handshake completed; server-side data started 2.8 seconds late. There is no evidence of SYN loss yet." Only then should you inspect TLS, HTTP/server processing, or proxy behavior with supplementary measurements.

## 2. Three Wireshark UI Panes and Packet Selection Principles

Wireshark typically displays three regions:

| Pane | Function | Information to Read |
| --- | --- | --- |
| **Packet List** | Each row is a captured or dissected packet/frame | No., Time, Source, Destination, Protocol, Length, Info; custom columns can be added |
| **Packet Details** | Protocol layer dissection tree | Ethernet, IPv4/IPv6, TCP/UDP, flags, sequence, checksum, TLS, and dissector information |
| **Packet Bytes** | Actual bytes saved from the frame | Used to inspect headers/offsets, but **capture length may be truncated** by snaplen |

Step-by-step inspection order for a packet:

1. Select a packet in **Packet List** by time/address/port, **do not rely solely on the Info column**.
2. Expand **Internet Protocol Version 4/6** to read source/destination IP, TTL/Hop Limit, Total Length, and flags if needed.
3. Expand **Transmission Control Protocol** or **User Datagram Protocol** to read ports and transport fields.
4. For TCP, inspect **Flags, Sequence Number, Acknowledgment Number, Window, TCP options**.
5. Record the **frame timestamp** and compare it with preceding/following packets in the same flow.
6. Check whether the data is affected by **capture point, filter, dropped packets, truncated snaplen, or offload**.

**The Protocol column is the dissector's identification result**, not independent proof that the application is communicating properly. For example, TCP/443 could be TLS, a proxy tunnel, or a non-standard service. The Source/Destination columns in Wireshark also usually display the selected layer, and may be converted from IP to names by **name resolution**; enable numeric address display when cross-referencing.

### Do Not Confuse Resolved Names with Actual Packet Addresses

Wireshark may replace `198.51.100.20` with a hostname if name resolution is enabled; service port `443` may display as `https` in a column. When writing a report, record **IP literals and numeric ports**, and include the hostname if evidenced by DNS/SNI/logs. **A resolved hint name is not a TLS-verified identity** and does not prove which backend sits behind a load balancer.

## 3. Defining "A Specific Flow": 5-Tuple and Bidirectionality

A TCP/UDP flow is typically initially identified by a **5-tuple**:

\[
(\text{Source IP},\ \text{Source port},\ \text{Destination IP},\ \text{Destination port},\ \text{IP protocol})
\]

Suppose a browser opens a TCP connection:

~~~text
Client 192.0.2.10:53142  ---- TCP --->  Server 198.51.100.20:443
Server 198.51.100.20:443 ---- TCP --->  Client 192.0.2.10:53142
~~~

The two directions above usually belong to **the same TCP conversation**, even though the source/destination order is reversed. If you filter only by `ip.src` + `tcp.srcport`, you will **miss the return direction**. A single hostname can also generate multiple conversations (multiple HTTP/1.1 connections, HTTP/2 pooling, IPv4/IPv6 Happy Eyeballs racing, retries).

| Field | Client → Server Packet | Server → Client Packet |
| --- | --- | --- |
| IP source | `192.0.2.10` | `198.51.100.20` |
| TCP source port | `53142` | `443` |
| IP destination | `198.51.100.20` | `192.0.2.10` |
| TCP destination port | `443` | `53142` |
| Protocol | `TCP (IP protocol 6)` | `TCP (IP protocol 6)` |

**Source port 53142** is typically an ephemeral port chosen by the client, but not every session has a high client port and server port 443. Proxies, NAT, port forwarding, custom service ports, and special client/server roles can invert that assumption. **Whichever side sends the initial SYN**, endpoint logs, and service architecture are better evidence than guessing roles from port numbers.

### One Flow Does Not Equal One Request

- **HTTP/1.1 keep-alive:** multiple HTTP requests can pass sequentially over one TCP connection.
- **HTTP/2:** multiple streams/requests can **multiplex concurrently** over the same TCP connection.
- **Native gRPC over HTTP/2:** one RPC is usually one HTTP/2 stream, but multiple RPCs share a single TCP connection.
- **WebSocket:** after the handshake, a single connection can carry many long-lived messages.
- **QUIC/HTTP/3:** uses UDP, has connection IDs, and can change its 5-tuple upon NAT rebinding or migration.

Therefore, `tcp.stream == 7` in Wireshark is a TCP conversation **within that specific capture file**, **not** an application ID, request ID, or HTTP/2 stream number. Do not use `tcp.stream` to directly correlate two pcap files taken on two different devices: this index is generated **locally per capture** by the dissector.

## 4. How Capture Filters Differ from Display Filters

A **capture filter** is applied **while capturing packets**, typically using BPF/libpcap syntax. Non-matching packets may **not be saved**; you cannot recover them from that same pcap. A **display filter** is applied **when viewing** in Wireshark; it hides packets from the list without deleting them from the file.

| Purpose | Capture Filter (BPF/tcpdump) | Display Filter (Wireshark) |
| --- | --- | --- |
| Select TCP/443 | `tcp port 443` | `tcp.port == 443` |
| Select source or destination address | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| Select IPv6 | `ip6` | `ipv6` |
| Select UDP/53 | `udp port 53` | `udp.port == 53` |
| Select two IPv4 hosts | `host 192.0.2.10 and host 198.51.100.20` | `ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20` |
| Select TCP stream number 7 | **No** direct equivalent to `tcp.stream` in pure capture filters | `tcp.stream == 7` |
| Filter TCP RST | `tcp[tcpflags] & tcp-rst != 0` (BPF, depends on link/IP encapsulation) | `tcp.flags.reset == 1` |

**Common trap:** entering `tcp.port == 443` into the capture filter box or `tcp port 443` into the display filter box and thinking the tool is broken. Use the syntax belonging to the input box you are typing in.

### Capturing Just Enough Scope While Preserving Needed Evidence

When authorized to capture traffic on Linux:

~~~bash
# Interface eth0 and IPs are examples only; do not run on unauthorized networks.
# Capture up to 200 bidirectional TCP packets between two IPs.
sudo tcpdump -ni eth0 -s 0 -c 200 \
  'tcp and host 192.0.2.10 and host 198.51.100.20'

# Capture only a specific port pair if the flow is already known:
sudo tcpdump -ni eth0 -s 0 -c 200 \
  'tcp and host 192.0.2.10 and host 198.51.100.20 and port 443'
~~~

`-s 0` requests capturing the full packet within system capability, risking the collection of sensitive payloads. Only use it when authorized and truly necessary; you can use a shorter snaplen when only headers are needed, but you must explicitly note that **packets are truncated**. `-c 200` limits the number of packets accepted into the run, **not** guaranteeing capture coverage from SYN to FIN if multiple flows are active.

Do not enable a network-wide capture and leave it running indefinitely. On a busy device, capturing can generate load, record sensitive data, and **drop packets in the capture pipeline itself**. When storing pcaps, enforce size/time limits, access controls, and retention lifecycles per policy, and never send raw pcaps outside the organization without authorization.

## 5. Finding a TCP Conversation in Wireshark

Assume you know client `192.0.2.10`, server `198.51.100.20`, and TCP/443.

**Step 1 — Narrow by endpoints:**

~~~text
tcp && ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
~~~

This filter selects TCP packets whose two IPv4 endpoints are those two IPs (regardless of port). It can still contain **multiple TCP conversations** between the two hosts.

**Step 2 — Narrow by port pair if known:**

~~~text
tcp && (
  (ip.src == 192.0.2.10 && tcp.srcport == 53142 &&
   ip.dst == 198.51.100.20 && tcp.dstport == 443)
  ||
  (ip.src == 198.51.100.20 && tcp.srcport == 443 &&
   ip.dst == 192.0.2.10 && tcp.dstport == 53142)
)
~~~

This is a **bidirectional** filter for a specific TCP 4-tuple; if the same IP/port is later reused by TCP, there may be **more than one connection over time**. Once Wireshark distinguishes conversations, the next step uses the TCP stream index and timeline.

**Step 3 — Use Conversations or Follow TCP Stream:**

- In **Statistics → Conversations → TCP**, review endpoints, packet/byte counts, and corresponding time spans. Menu items may vary by version.
- Select a packet belonging to the desired connection and use **Follow → TCP Stream** to set a filter such as `tcp.stream == 7` for the dissector-assigned stream.
- Inspect the **filtered packet list**, not just the Follow Stream window: that window typically presents reassembled payload in order and can cause you to miss handshake packets, ACK-only packets, or retransmissions.
- In **Analyze / TCP Stream Graphs** (menu name depends on version), you can use **Time-Sequence (Stevens)**, RTT graph, or throughput graph to aid analysis, but graph data must be cross-checked against packet flags and capture vantage.

**Step 4 — Record capture provenance and completeness:** capture point (client/server/firewall/SPAN), interface, start time, capture filter, packet drops, snaplen, and TLS decryption status (if any). A TCP stream where the capture began **mid-session** will lack a SYN even though the actual connection completed its handshake earlier.

### What Changes for an IPv6 Flow?

Wireshark uses `ipv6.src`, `ipv6.dst`, and `ipv6.addr` when filtering IPv6. For example:

~~~text
tcp && ipv6.addr == 2001:db8:1::10 && ipv6.addr == 2001:db8:1::20
~~~

IPv6 link-local addresses `fe80::/10` require an **interface/scope** when checked at the OS level; in a pcap, the relevant capture interface applies. If tunnels/NAT64 exist, a packet may carry different **inner/outer IPs**, so choose the field for the exact layer under analysis rather than trusting only the displayed Source column.

## 6. Addresses and Ports: Determine Packet Direction Before Reading Flags

A packet can have multiple address layers:

~~~text
Ethernet:
  Source MAC      02:11:22:33:44:55
  Destination MAC 02:aa:bb:cc:dd:ee

IPv4:
  Source IP       192.0.2.10
  Destination IP  198.51.100.20
  Protocol        TCP (6)

TCP:
  Source port     53142
  Destination port 443
~~~

The MAC addresses in the example merely illustrate a frame on the captured link. **The destination MAC of an Ethernet frame is usually the local next hop**, not necessarily the Internet server's MAC. Past a router, MAC addresses change per link; IPs may stay unchanged if there is no NAT, but **TTL decrements** and the IPv4 header checksum is updated. Therefore, do not use differing MAC addresses across two captures to conclude that packets do not belong to the same flow.

### When Traversing SNAT or DNAT

If a client goes through NAT, the same logical packet may appear as follows:

~~~text
Before SNAT (gateway LAN ingress):
  192.0.2.10:53142 -> 198.51.100.20:443  TCP

After SNAT (gateway WAN egress):
  203.0.113.5:41234 -> 198.51.100.20:443 TCP

Reply before reverse NAT:
  198.51.100.20:443 -> 203.0.113.5:41234 TCP

Reply after reverse NAT:
  198.51.100.20:443 -> 192.0.2.10:53142 TCP
~~~

Two pcaps on opposite sides of NAT will not literally share the same tuple. To correlate the same connection accurately, you need **NAT/session translation logs, timestamps, TCP sequence/ACK, packet lengths, direction**, and routing context. If a reverse proxy **terminates TCP and opens a new upstream connection**, TCP sequence numbers and streams are **no longer preserved** as in simple NAT; correlate using request/trace IDs or proxy logs.

| Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Client IP → Server IP, ephemeral source port, destination 443 | This is a TCP packet heading toward port 443 at the capture point | TLS authentication succeeded or HTTP status 200 |
| First SYN observed from source port 53142 | That side **initiated** the TCP connection in a complete capture | That side is always the "end user" if a proxy is present |
| Port 443 shows many `tcp.stream` entries | There are multiple TCP connections to/through that port | Each stream always corresponds to one HTTP request |
| On WAN after NAT, source port changes | Translation occurred or it is a different connection/path | Server changed TCP port on its own after the handshake |
| IP packet is encapsulated in VPN | Source column may show outer or inner depending on dissector layer | Outer IP and inner IP are the same endpoint pair |

**Record the observation vantage before calling an IP the client/server.** For example, at a reverse proxy, the `source IP` on the upstream connection is the proxy itself, while the real user may only appear in access logs or headers forwarded by trusted systems. `X-Forwarded-For` is not present by default in TCP headers and can be spoofed if the gateway does not control it; do not treat it as standalone evidence from an encrypted pcap.

## 7. Reading TCP Flags at the Right Layer and Direction

The TCP header contains **control flags** that help identify session setup, maintenance, and teardown. In Wireshark, expand **Transmission Control Protocol → Flags**; the Info column commonly shows `[SYN]`, `[SYN, ACK]`, `[ACK]`, `[PSH, ACK]`, `[FIN, ACK]`, or `[RST, ACK]`.

| Flag | Primary Meaning | Analysis Hint |
| --- | --- | --- |
| **SYN** | Synchronize sequence numbers, initiate connection | Identifies who opened TCP, SYN retransmissions, whether server returned SYN-ACK |
| **ACK** | Acknowledgment number is valid | Shows up to which byte the peer acknowledged in TCP, **does not prove the application processed those bytes** |
| **FIN** | Sender has no more data to send in its direction | One-way close (half-close); TCP can still receive in the other direction |
| **RST** | Reset TCP connection | May come from endpoint, proxy, firewall/middlebox; must determine origin and context |
| **PSH** | Requests prioritizing delivery of buffered data to the application per TCP semantics | **Does not** delimit a separate HTTP request or message |
| **URG** | Urgent pointer is significant | Rare in modern applications; do not use as an "urgent network packet" indicator |
| **ECE/CWR** | Explicit Congestion Notification (ECN) signaling | Useful when investigating congestion/ECN; not synonymous with packet loss |

Other bits and header formats may appear depending on TCP options and Wireshark version. Observing **any single flag must be paired with sequence/ACK, payload length, stream state, and packet direction**.

### Display Filters for TCP Flags

~~~text
# Each line below is an independent display filter; do not paste comment lines into the UI.
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.flags.fin == 1
tcp.flags.push == 1
tcp.flags.ack == 1
~~~

For example, `tcp.flags.syn == 1 && tcp.flags.ack == 0` finds typical initial SYNs; `tcp.flags.syn == 1 && tcp.flags.ack == 1` finds SYN-ACKs. **Do not** use `tcp.flags.ack == 1` as a criterion for packets carrying data: most segments in an established TCP connection also carry ACK, including ACK-only packets.

### Three Typical Traps

1. **FIN is not necessarily an error.** A server closing an idle connection, a client calling `close()`, or an HTTP keep-alive expiration all lead to a normal FIN. To know "who requested the close," compare the flow's first FIN packet against endpoint logs and policies.
2. **RST does not by itself prove a firewall reset.** The server may reset because the socket no longer exists, the client may abort, a proxy may send RST on timeout, or a middlebox may inject RST. Multi-hop captures and logs are required for attribution.
3. **PSH does not equal HTTP 200 or a single TLS record.** TCP is a byte stream; one application message may span multiple TCP segments, and one segment may contain data from multiple application writes.

With HTTPS, even if full TCP data is captured, the HTTP content **is encrypted by TLS**. You cannot use a `[PSH, ACK] Len=512` packet to assert that it is an HTTP response body, a database record, or a gRPC message unless corresponding application data/signals are decrypted under proper authorization.

## 8. TCP Sequence Numbers, ACK, and Payload Length

TCP uses the **sequence number** to number bytes in each transmission direction and the **acknowledgment number** to report the next expected byte. Wireshark usually enables **relative sequence numbers** by default so numbers start around 0/1 for readability. This is a display mode; raw 32-bit values on the wire differ.

Example of a new TCP connection, assuming relative sequence numbers:

~~~text
Client -> Server: SYN        Seq=0, Len=0
Server -> Client: SYN, ACK   Seq=0, Ack=1, Len=0
Client -> Server: ACK        Seq=1, Ack=1, Len=0
Client -> Server: PSH, ACK   Seq=1, Ack=1, Len=148
Server -> Client: ACK        Seq=1, Ack=149, Len=0
Server -> Client: PSH, ACK   Seq=1, Ack=149, Len=512
Client -> Server: ACK        Seq=149, Ack=513, Len=0
~~~

Things to calculate:

- **SYN consumes one unit of sequence space** even though `TCP payload Len=0`; after SYN Seq=0, the first data byte typically starts at relative Seq=1.
- Client sends `Len=148` starting at `Seq=1`, so server replies `Ack=149`, meaning it is expecting byte 149 under relative numbering.
- Server sends `Len=512` starting at `Seq=1`, client replies `Ack=513`. Both directions have **independent sequence spaces**.
- **FIN also consumes one unit of sequence space**. ACK-only packets do not consume sequence space bytes the way DATA/SYN/FIN do.

If a DATA packet carries `Seq=149 Len=500`, the next expected byte is `649`. If the client later resends the exact same `Seq=149 Len=500`, Wireshark may label it a retransmission depending on context. However, **you must verify earlier packets, ACKs, timestamps, and capture completeness** rather than concluding packet loss solely from an automatic label.

### TCP Sequence Is Not Request Order

In HTTP/2, a single TCP DATA segment can hold frames belonging to multiple HTTP/2 streams, or just part of a frame. **Sequence numbers index bytes of the TCP connection**, not HTTP requests/RPCs. With TLS, record boundaries do not necessarily align with segment boundaries either.

### What Does an ACK Prove?

A valid ACK from the server proves that the TCP receiver **accepted bytes into the TCP stack** according to sequence/ACK context, but **does not** prove the server application read, processed, or committed the data. If the receiver advertises window size 0, TCP may have ACKed all data currently sitting in the receive buffer while the application **is not consuming it fast enough**. To distinguish this, inspect `tcp.analysis.zero_window`, receive buffers, app/DB logs, and handler response times.

## 9. Reading Timestamps: Absolute, Relative, and Delta

Wireshark offers several time display formats. In **View → Time Display Format** (menu names/groups may vary by version), analysts commonly choose:

| Format | Example | Best Used When |
| --- | --- | --- |
| **Date and Time / absolute timestamp** | `2026-12-08 10:00:00.032+07:00` | Correlating with application, gateway, server logs, and incident time |
| **Seconds Since Beginning of Capture** | `0.032000` | Building a timeline measured from the first frame in the file |
| **Seconds Since Previous Captured Packet** | `0.000400` | Finding gaps between consecutive packets **across the entire capture** |
| **Seconds Since Previous Displayed Packet** | `0.032000` | Finding gaps between packets **after applying a display filter** |
| **Seconds Since Reference Packet** | Depends on packet marked as reference | Measuring a specific handshake/request when capture started much earlier |

Useful display fields:

~~~text
frame.number
frame.time
frame.time_epoch
frame.time_relative
frame.time_delta
frame.time_delta_displayed
tcp.stream
tcp.len
~~~

You can add these as **custom columns** via Packet Details or column preferences depending on the Wireshark version. `frame.time_epoch` is often convenient for correlating data as epoch seconds, provided you know the **clock resolution and source of the capture system**. `frame.time_relative` is measured from the capture/reference origin; if a custom time reference is set, document the reference point.

### Why Do the Two Delta Types Differ?

Suppose a file contains:

~~~text
Frame #    Time        Flow                       Info
100        1.000000    TCP stream 7               Client SYN
101        1.001000    UDP DNS (other stream)     Query
102        1.010000    TCP stream 9               ACK
103        1.032000    TCP stream 7               Server SYN,ACK
~~~

When filtering `tcp.stream == 7`, the interval between frame 100 and 103 is **32 ms**. However, `frame.time_delta` for frame 103 is calculated from the **previous packet in the capture**, which is frame 102 (22 ms), whereas `frame.time_delta_displayed` is measured from the **previous displayed packet**, frame 100 (32 ms). When measuring a flow's handshake latency, do not accidentally take the whole-capture delta that includes unrelated streams.

Similarly, two packets consecutive by frame number are not necessarily consecutive within **one application request**. You must verify stream, direction, payload boundaries, and which frames actually belong to the application operation.

### Capture Clocks Are Not Absolute Reference Clocks

Frame timestamps may be stamped by the kernel/driver/hardware or by the capture appliance. They are affected by:

- Clock accuracy and resolution; NTP/PTP/clock drift; timezone and timestamp export settings.
- SPAN/mirror ports or probe devices may **queue or drop**, introducing skew in when packets arrive at the capture point.
- Multi-interface captures may have differing timestamp sources; some systems batch packet processing, making timestamps cluster or drift slightly.
- TLS, HTTP/2, buffering, and the application may process data after packets have already reached the TCP stack.

**Subtracting timestamps of two packets on the same capture machine** is generally more reliable than subtracting timestamps between a server and client whose clocks are unsynchronized. When comparing multiple pcaps, use flow-identifying bytes, TCP seq/ACK, ICMP quoted packets, request IDs, or a common packet as an anchor to estimate clock offset before concluding one-way latency.

## 10. Complete Example: Building a Timeline for One TCP Stream

Assume Wireshark has correctly filtered `tcp.stream == 7`, the capture point is near the **client**, and the pcap did not drop relevant packets. Relative TCP sequence numbers are enabled.

| No. | Time from SYN (s) | Direction | TCP Flags | Seq | Ack | TCP Len | Interpretation |
| ---: | ---: | --- | --- | ---: | ---: | ---: | --- |
| 120 | **0.0000** | Client → Server | `SYN` | 0 | — | 0 | Client opens TCP |
| 121 | **0.0320** | Server → Client | `SYN, ACK` | 0 | 1 | 0 | Server responds to open connection |
| 122 | **0.0325** | Client → Server | `ACK` | 1 | 1 | 0 | TCP three-way handshake completes at client |
| 123 | **0.0350** | Client → Server | `PSH, ACK` | 1 | 1 | 148 | Client sends 148 bytes of TCP data |
| 124 | **0.0680** | Server → Client | `ACK` | 1 | 149 | 0 | Server TCP ACKs 148 bytes |
| 125 | **2.8680** | Server → Client | `PSH, ACK` | 1 | 149 | 512 | First 512 bytes of data observed from server side |
| 126 | **2.9000** | Client → Server | `ACK` | 149 | 513 | 0 | Client ACKs data from server |
| 127 | **2.9100** | Server → Client | `FIN, ACK` | 513 | 149 | 0 | Server closes send direction |
| 128 | **2.9105** | Client → Server | `ACK` | 149 | 514 | 0 | Client ACKs server's FIN |
| 129 | **2.9120** | Client → Server | `FIN, ACK` | 149 | 514 | 0 | Client closes send direction |
| 130 | **2.9440** | Server → Client | `ACK` | 514 | 150 | 0 | Server ACKs client's FIN |

<text color="secondary" size="xs">This table is a simulated example for practicing timing and sequence arithmetic. Actual PSH flags, TCP data lengths, and closing order depend on the application/OS; do not treat these values as mandatory patterns for HTTP/TLS.</text>

### 10.1. Calculating Handshake and Response Times

- **SYN → SYN-ACK:** `0.0320 − 0.0000 = 32.0 ms`. This is the time observed at the client between SYN and SYN-ACK, **approximately** one TCP round trip to the server side plus processing time; it is not one-way latency.
- **SYN → final handshake ACK:** `0.0325 − 0.0000 = 32.5 ms`. This is the point where the TCP handshake completes at the client-side observation point.
- **Client data start → first server data:** `2.8680 − 0.0350 = 2.8330 s`. This is the **TCP-observed interval** from client data to server data, **not proof that the server handler spent exactly 2.833 seconds**.
- **Server ACK of client data → server sends data:** `2.8680 − 0.0680 = 2.8000 s`. Because server TCP already ACKed the data, this interval suggests checking the TLS/application layer, proxy, queue, or downstream dependencies, though you must first verify what that data actually is.
- **Server FIN → client ACK:** `2.9105 − 2.9100 = 0.5 ms` at the hypothetical capture point. FIN terminates the send direction and is not an error on its own.

If the payload is part of a **TLS handshake** or the application sends data before the security handshake finishes, do not label `frame 123` as an "HTTP request" merely because it carries 148 bytes of TCP data. You need TLS record types, ALPN, application logs, or authorized decrypted content.

### 10.2. Why Slow Responses Are Not Necessarily Caused by TCP

In the table above, TCP SYN/SYN-ACK arrived quickly and the server ACKed the client data. That is evidence that **TCP transport for part of the data worked**. However, the 2.8 seconds could come from the server application, TLS/mTLS handshake, upstream proxy, backend queue, or packets delayed along a hop invisible to the client-side capture. Next measurements:

1. Compare **request arrival/handler start/handler end** logs on the server/proxy.
2. Capture at the server to determine **when client data actually arrived** and when the server emitted its first data.
3. If multiple TCP connections traverse a proxy, correlate via **request ID** and **per-hop** IP/ports, not by matching `tcp.stream == 7` across pcaps.
4. Check whether the capture missed a segment or Wireshark misdecoded it; if TLS is encrypted, only state byte counts and timing rather than guessing HTTP status.

### 10.3. Useful Graphs

When filtering a single TCP stream, you can use **Statistics → I/O Graphs** to spot traffic bursts/gaps or **TCP Stream Graphs → Time-Sequence (Stevens)** to track sequence progression over time. RTT graphs and throughput graphs help spot transport variations, but **cannot replace HTTP/server logs** when evaluating business processing time. For flows with only a handful of packets, a timestamp table is often clearer than a graph.

## 11. Reading TCP Anomaly Indicators Without Jumping to Conclusions

Wireshark provides analysis fields such as:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.zero_window
tcp.analysis.window_full
tcp.analysis.ack_rtt
~~~

These are **dissector classifications or calculations based on observed packets**, not definitive forensic root-cause reports. Results depend on capture completeness, packet ordering, offload, Wireshark settings, and what actually happened on the path.

### 11.1. Retransmission

Suppose the server sends TCP segment `Seq=513 Len=1000`; no ACK advances to `1513`; after an interval, the server resends the corresponding segment. Wireshark may mark `[TCP Retransmission]`. Hypotheses:

- The original segment **was lost in transit** (congestion/drop/firewall/routing).
- The client's ACK **was lost on the return path**, making the server think the data was unreceived.
- The original packet or ACK **crossed the network but was not captured** at the vantage point; the pcap dropped frames or captured incompletely.
- The path experienced **reordering**, DSACK/SACK/duplicate ACKs, or TCP fast-retransmit heuristics triggered Wireshark's classification.

**Do not report "the network is dropping 5% of packets" just because 5% of Wireshark rows are labeled retransmission.** You need a sufficient sample size, per-direction statistics, ACK progression, NIC counters, and dual-sided captures. A retransmitted packet can still be accepted by the receiver without causing an application failure.

### 11.2. Duplicate ACK

Repeated TCP ACKs holding the same acknowledgment number may occur because the receiver is still waiting for a data gap, or due to out-of-order delivery, ACK policies, and window/SACK behavior. Read **SACK blocks**, sequences of newly received DATA, and timestamps together. **Three duplicate ACKs** relate to fast retransmit in classic TCP algorithms, but are not a fixed threshold for all modern TCP stacks.

### 11.3. Out-of-Order

Packet sequences arriving out of expected order at the capture point can stem from **true packet reordering**, ECMP, parallel processing/offload, or **capture artifacts**. To conclude a packet was lost or required retransmission, inspect ACK/SACK and receiver observations. TCP out-of-order delivery does not necessarily mean the application failed.

### 11.4. Zero Window and Window Full

- **Zero Window:** the receiver advertises a receive window of 0, typically suggesting the TCP buffer has not been drained by the application or stack/flow-control limits were hit. Inspect `Recv-Q`, app read rate, server logs, and any **Zero Window Probes** that appear.
- **Window Full:** Wireshark may report that the sender has filled the receive window advertised by the receiver at that moment; distinguish **receive flow control** from **congestion control**.
- **TCP congestion window (cwnd)** is not transmitted directly in each TCP header; `Window Size` in a TCP packet is **not** the `cwnd` value. Sender-side telemetry/kernel metrics are needed to analyze actual `cwnd`.

If the server responds slowly while the client advertises Zero Window, the server's pause in sending DATA may result from **receiver-side backpressure**, not a router blocking an IP. Likewise, ACKing all TCP data **does not** prove the handler finished the request.

### 11.5. Closing and Reset Flags

An `RST` appearing after `FIN` may result from socket lifecycle cleanup or a peer sending data to an already-closed connection; an `RST` prior to SYN-ACK may indicate no listener exists or an intermediate device rejected the connection. Verify **who sent first**, the original tuple, TCP sequence validity, firewall/proxy logs, and RST policy. An RST packet carrying the server's source IP was not necessarily emitted by the actual server, as a middlebox can forge resets matching the flow's source IP.

## 12. UDP Has No SYN/ACK/FIN: Reading a Flow Differently

For UDP datagrams, Wireshark still displays source/destination IP, UDP source/destination ports, Length, and Checksum, but **UDP has no TCP flags or ACK sequence**. A UDP flow may be DNS, QUIC, VoIP, or a custom application protocol.

DNS/UDP example:

~~~text
Time 0.000000: 192.0.2.10:55221 -> 198.51.100.53:53 UDP, DNS Query ID=0x1234
Time 0.026000: 198.51.100.53:53 -> 192.0.2.10:55221 UDP, DNS Response ID=0x1234
~~~

Here, the `26 ms` interval is the **query–response delta at the capture point**, which includes network transit and resolver processing time. Do not interpret it as "pure network RTT." To properly identify a DNS transaction, inspect **DNS ID, QNAME, QTYPE, response code, client source port**, and note that DNS can retry, fall back to TCP, go through a proxy, or hit a cache.

~~~text
udp
udp.port == 53
dns
dns.id == 0x1234
~~~

These are each standalone display filters. `udp.stream` can help select a UDP conversation in Wireshark if your version supports it, but a single UDP conversation may hold **multiple DNS queries** or exchanges; `dns.id` can also be reused. Do not treat `udp.stream` as a single DNS request ID.

### QUIC, NAT Rebinding, and Unstable Ports

QUIC/HTTP3 runs over UDP and uses **connection IDs** along with QUIC packet numbers/ACKs where observable. During a long session, NAT may remap the external port or a mobile device may switch networks, creating a **new 5-tuple** while the logical QUIC connection continues via migration/rebinding if supported by endpoints.

| Observation | Appropriate Interpretation |
| --- | --- |
| UDP/443, no TCP SYN | Could be QUIC or another UDP service; must inspect dissector/protocol |
| External UDP port changes | Possible NAT remapping/QUIC migration; does not automatically mean app reconnect |
| No UDP response seen | Cannot yet distinguish server not sending, firewall drop, NAT state timeout, or incomplete capture |
| ICMP Port Unreachable present | Check ICMP type/code, quoted packet, and source router; do not assume UDP app bug by default |
| QUIC payload unreadable | Most of QUIC is encrypted; use endpoint telemetry or authorized decryption if needed |

Check for IPv4 fragmentation if you suspect a large UDP message was fragmented: **non-initial fragments may lack the UDP header/ports**. A capture filter `udp port 443` can miss them. Read IPv4 ID, MF, Fragment Offset, and IP protocol to reassemble fragments rather than filtering solely by UDP port.

## 13. TLS and HTTP/2: Multiple Activities Inside One TCP Stream

When packets use TCP/443, Wireshark may identify TLS records, handshake messages, ALPN, or HTTP/2 if the stream has been validly decrypted. However, **TLS protects most application data**; a capture without authorized session keys usually only reveals **packet lengths, timing, visible TLS metadata, and TCP transport behavior**.

### What Can and Cannot Be Concluded from a TLS Pcap

| Observed | Usually Valid to Conclude | Should Not Be Inferred |
| --- | --- | --- |
| Complete TCP three-way handshake | TCP connection was established at the observation point | TLS or HTTP succeeded |
| TLS ClientHello (if visible) | Client initiated TLS and offered certain handshake parameters | Server received the application request |
| TLS alert before completion | A TLS error/active rejection occurred requiring investigation | Root cause is definitely CA/SAN without alert details and logs |
| TLS application data records | Encrypted TLS data was transmitted in one direction | It is definitely HTTP 200 or a specific business operation |
| TCP retransmission of a segment containing TLS | A TCP byte range was retransmitted as observed | TLS payload was rejected by the server application |

In TLS 1.3, the server certificate is sent inside the **encrypted handshake**; do not assume you can read the SAN from a passive pcap. The true SNI may also be hidden by **ECH** when supported. To verify hostname/TLS identity, combine **client TLS logs, endpoint inspection, or tools like `openssl s_client`** within authorized scope.

### HTTP/2 Multiplexing

One HTTP/2 TCP connection can carry multiple concurrent `http2.streamid` values, each representing an HTTP request or gRPC call semantically. Thus:

~~~text
tcp.stream == 7
http2.streamid == 1
http2.streamid == 3
http2.streamid == 5
~~~

These three example HTTP/2 stream IDs can all travel over **TCP stream 7**. You cannot use the interval from TCP SYN to FIN to represent the latency of a single RPC if the connection serves many other RPCs. When authorized decrypted HTTP/2 data is available, use stream ID, `:path`, `:authority`, `RST_STREAM`, `GOAWAY`, `grpc-status` trailers, and request IDs; if TLS remains encrypted, client/proxy/server logs are needed for correlation.

**HTTP/2 `RST_STREAM` differs from TCP `RST`.** Resetting one HTTP/2 stream does not necessarily close the TCP connection serving other streams. With HTTP/3 over QUIC, there is yet another stream/connection layer; do not apply TCP or HTTP/2 filters to UDP/443.

## 14. Comparing Two Capture Points to Separate Network from Application

A client-side capture might show the client sending DATA at T=0 and receiving a response only at T=2.8s. To determine whether the delay is network or server-side, you need another capture at the server or proxy:

~~~mermaid
sequenceDiagram
    participant C as Client capture
    participant P as Gateway/proxy
    participant S as Server capture
    C->>P: TCP data (identifiable seq/len)
    P->>S: Data over appropriate path
    Note over S: Record arrival time; compare app log/handler
    S-->>P: TCP data response
    P-->>C: Response over return path
    Note over C,S: Timestamps across machines require clock skew adjustment
~~~

| Dual-Point Observation | Priority Hypothesis | Additional Evidence Needed |
| --- | --- | --- |
| Client sends packet, server doesn't see it | Loss/drop/route/NAT/ACL or wrong capture point | Gateway ingress/egress, firewall counters, capture drops |
| Server sees request early, responds late | Server/proxy/backend queue, slow app/dependency | Handler start/end, DB logs, TLS/gRPC tracing |
| Server sends response early, client receives late | Return path, queue/packet loss, proxy buffering | Hop-by-hop captures, ACKs, queues, NAT state |
| Server sent TCP ACK but no data yet | Receiver TCP ACKed bytes, upper layer may not have processed yet | App logs, TLS progress, zero window, upstream |
| Two pcaps show huge time delta for same packet | Possible clock offset between capture hosts | NTP/PTP sync or estimate offset via common packets |

**Never calculate one-way latency by subtracting timestamps from two unsynchronized hosts.** For instance, if the client clock is 500 ms ahead of the server clock, "the server received before the client sent" is an illusion. You can roughly estimate offset using common packets and TCP sequence anchors, but precise latency conclusions require a reliable clock source and clear timestamp placement.

### Matching When NAT or Proxy Changes the Tuple

In NAT, IP/port change, but TCP sequences can usually be linked if the gateway only translates addresses/ports without proxying TCP; session translation logs aid identification. In an L7 reverse proxy, the upstream connection has new sequence numbers and ports; you need trace IDs, gateway request-start/upstream-connect/read logs, and application IDs. With TLS offload, the encrypted client-side TCP stream and plaintext backend HTTP are **two different protocol sessions**; comparing timestamps and byte lengths alone may not suffice.

## 15. Eight Solved Diagnostic Scenarios

### Case A — Same Server: Selecting the Wrong TCP Stream

**Hypothetical context:** A user says a request to `api.example.test` starting at 10:05:00 was slow. The pcap has 12 connections from client `192.0.2.10` to server `198.51.100.20:443` within one minute. An engineer filters `tcp.port == 443` and picks the stream with the highest retransmissions.

**Why it is insufficient:** Port 443 and the server IP do not identify a single **request**. That stream might be a different browser connection or background task. Investigation must match **request timestamp, client source port, `tcp.stream`, DNS/SNI if visible, HTTP/2 stream/request ID, or application logs**, and only then inspect retransmissions belonging to the failing attempt.

**Correct conclusion:** Retransmissions are not yet proven to explain the slow request. **Picking the wrong flow can lead to fixing the wrong component.**

### Case B — SYN Retransmissions Without SYN-ACK

**Context:** Inside `tcp.stream == 4`, the client sends SYN at 0s, 1s, and 3s; no SYN-ACK or RST is seen. The rest of the network still works.

**Possibilities:** SYN never left the client, SYN was dropped by a firewall/path in transit, server is not listening on that port, SYN-ACK was lost on the return path, or the capture point cannot observe the reply.

**Next measurement points:** Capture at the client NIC, gateway ingress/egress, and server ingress; match exact source port and SYN sequence, firewall session/drop logs, and return routing. If the server never received SYN, there is no basis to investigate TLS/HTTP bodies yet.

**Note:** "No SYN-ACK observed" is an observation at the **capture point**, not proof that the server definitely never sent SYN-ACK.

### Case C — RST Arrives After Client Sends Request

**Context:** TCP handshake completes; client sends 256 bytes, and the server-side IP returns `RST, ACK` within 2 ms. The application reports `connection reset by peer`.

**Interpretation:** Observations show the connection was reset after data was sent. This is insufficient to distinguish an application server abort, a reverse proxy rejecting the protocol, a firewall injecting a reset, or a stale TCP session no longer existing at the endpoint. Inspect **sequence validity, TTL/hop count of the reset, captures on both ends, app/server logs, and timeout policies**.

**Invalid conclusion:** "Source IP matches server ⇒ the server app definitely sent the RST." Middleboxes can craft an RST whose source IP matches the tuple.

### Case D — 30 ms Handshake, First Response After 2.8 Seconds

**Context:** TCP SYN/SYN-ACK are 30 ms apart; client sends TLS data and server TCP ACKs within 35 ms; server-side DATA arrives after 2.8 seconds, with no obvious TCP retransmissions.

**Interpretation:** TCP established cleanly and server TCP acknowledged the bytes. It is unknown whether the handler took 2.8 seconds or the server/proxy was waiting on TLS/client authentication, an upstream, or a DB. Check TLS/HTTP logs or capture at the upstream endpoint. **Do not use a 30 ms RTT to assert that a 2.8-second server response is a network issue**—Wait, check the logic: don't use 30 ms RTT to conclude anything blindly either way without logs; specifically, as stated: **do not use a 30 ms RTT to claim the 2.8-second server response is caused by the network**.

### Case E — Two Captures Have Different IPs/Ports Due to NAT

**Context:** LAN capture records `192.0.2.10:53142 → 198.51.100.20:443`; WAN capture records `203.0.113.5:41234 → 198.51.100.20:443`, with matching timestamps and TCP data/sequence numbers.

**Interpretation:** Signs point to SNAT; the two packets likely belong to the same logical connection. You must cross-check **NAT translation logs, timestamps, and seq/ack**, rather than matching solely because of the same server and similar time. If WAN shows no reply, check the return path and reverse NAT. If upstream is a TCP-terminating reverse proxy, the correlation strategy differs because sequence numbers reset.

### Case F — TLS Timeout on Large Packets While SYN Works Normally

**Context:** TCP SYN/SYN-ACK/ACK complete cleanly. Certain large packets with DF=1 retransmit continuously when entering a VPN; small pings succeed. At the tunnel gateway, corresponding ICMP `Fragmentation Needed` or IPv6 `Packet Too Big` messages appear.

**Interpretation:** Investigate **Path MTU, tunnel overhead, ICMP return path, and wire packet sizes**. Do not assume from a healthy TCP handshake that all large packets can traverse the path. However, the `TCP Retransmission` label alone **does not prove** MTU; it could also result from loss/congestion, receiver issues, or capture artifacts.

### Case G — gRPC Reports DEADLINE_EXCEEDED Over HTTP/2

**Context:** A single TCP stream carries 8 concurrent HTTP/2 streams. Client logs show RPC `GetOrder` hit its deadline, while TCP shows no RST and continues carrying DATA for other RPCs.

**Interpretation:** The TCP connection **did not necessarily die** just because one RPC timed out. Inspect the RPC's `http2.streamid` (when validly decrypted), `grpc-status`, `RST_STREAM`, and client/proxy/server logs. `tcp.stream` only groups the connection; the HTTP/2 stream is the unit that maps to an RPC. If TLS data is encrypted, a raw pcap cannot determine the status of an individual RPC.

### Case H — UDP Source Port Changes While QUIC Continues

**Context:** The client uses HTTP/3. The initial pcap shows UDP `192.0.2.10:54400 → 198.51.100.20:443`; after VPN/NAT rebinding, the external tuple changes. The application still receives responses.

**Interpretation:** A change in the UDP 5-tuple **does not necessarily mean a new application connection**; QUIC supports connection IDs and path migration depending on implementation. You need endpoint QUIC logs/connection IDs and captures on the appropriate side of NAT. Do not look for TCP SYN/FIN to interpret a UDP flow.

## 16. Decision Workflow in a Wireshark Case

~~~mermaid
flowchart TD
    A["Record symptom, time, endpoint, and protocol"] --> B["Verify capture point, filter, drops/snaplen"]
    B --> C["Filter both hosts, then pick the right conversation/stream"]
    C --> D["Read IP/port and direction across hops"]
    D --> E{"Are full TCP SYN/SYN-ACK/ACK in capture?"}
    E -- "No" --> F["Did capture start mid-session?\nWas SYN or reply lost in transit?\nCheck firewall/routing"]
    E -- "Yes" --> G["Build timeline of data, ACK, FIN/RST"]
    G --> H{"Any TCP retransmit, zero-window, reset, or gap?"}
    H -- "Yes" --> I["Compare seq/ACK, direction, two vantage points,\ncapture artifacts"]
    H -- "No" --> J["Check TLS/HTTP/app timings\ndo not assume network is spotless"]
    F --> K["Scoped follow-up test/capture"]
    I --> K
    J --> K
    K --> L["Document evidence, confidence, fault point\nand post-fix verification"]
~~~

Steps to apply:

1. **Lock down the symptom and timestamp:** request/transaction ID if available, hostname, client IP, remote endpoint, protocol, and incident time.
2. **Audit the data source:** captured at client, server, switch SPAN, proxy, or firewall? Did capture start from SYN, and are there lost packets/truncated bytes/offload effects?
3. **Filter both IPs**, then pick the exact source/destination ports, TCP stream, or UDP conversation. With NAT/proxies, document the **tuple at each hop**.
4. **Read flags with direction:** who sent SYN, did SYN-ACK return, how did ACK advance, and which direction sent the first FIN/RST?
5. **Build the timeline:** frame number, absolute time, relative time, interval from SYN to SYN-ACK, and time from last request data to first response data (noting TLS limits).
6. **Verify TCP analysis:** retransmissions, duplicate ACKs, out-of-order, zero-window, stream/connection resets; always cross-check against ACKs and capture completeness.
7. **Inspect upper layers where possible:** DNS transactions, TLS handshakes, HTTP/2 streams, gRPC trailers, application logs; never guess payloads while TLS remains encrypted.
8. **Find the first diverging hop:** compare ingress/egress captures, NAT mappings, route/firewall logs, and server request timestamps. Only compare timestamps across machines when clock skew is known.
9. **Propose a targeted measurement or fix:** test one variable at a time with authorization/approval; never disable firewalls or TLS verification just because Wireshark shows an error.
10. **Report verification results:** which TCP/TLS/HTTP/gRPC conditions are now met, how latency and error rates changed, and any remaining caveats.

### Quick Classification by Packet Sequence

| Observed Sequence | Priority Check | Avoid Concluding |
| --- | --- | --- |
| SYN, SYN, SYN; no SYN-ACK | Route/ACL/SYN-ACK return path/listener | "TLS is broken" |
| SYN, SYN-ACK, ACK; then RST | App/proxy/LB/reset reason and seq validity | "Server is definitely out of resources" |
| Fast handshake, data ACKed, slow response | TLS, proxy, queue, handler, downstream | "30 ms RTT ⇒ server is definitely slow" |
| Heavy DATA retransmits, ACK stagnant | Packet/ACK loss, congestion, PMTU, capture gaps | "Wireshark says retransmission ⇒ firewall drop" |
| ACK advances, receiver advertises zero-window | Receiver flow control/app read rate | "WAN bandwidth is always insufficient" |
| TCP healthy, single HTTP/2 stream fails | HTTP/2 stream/gRPC/app | "TCP connection died" |
| UDP request with no reply | App/resolver, NAT state, ACL, route | "UDP packet was dropped by firewall" |

## 17. Self-Assessment Exercises and Answers

| Question/Observation | Evidence-Based Answer |
| --- | --- |
| Does `tcp.port == 443` in a display filter select a single request? | **No**. It may include multiple connections, HTTP/2 streams, and applications. |
| Want to filter a TCP conversation numbered 7 by Wireshark? | Use `tcp.stream == 7` in the **currently open capture**, after verifying it is the right connection. |
| Can `tcp.stream == 7` be used directly as a BPF capture filter? | **No**. BPF typically filters by host/port/protocol and has no dissector stream index. |
| Client `192.0.2.10:53142` sends to `198.51.100.20:443`; what is the source port in the return direction? | **443**, destination port **53142**, assuming no proxy/translation alters the view. |
| Does a TCP packet with `ACK=1, Len=0` prove the app processed the request? | **No**; a TCP ACK confirms TCP bytes per sequence state. |
| SYN `Seq=0`, SYN-ACK `Ack=1`, TCP payload still Len=0: why did ACK increment? | **SYN consumes one sequence number**. |
| Client DATA `Seq=1 Len=148`; what is the expected server ACK? | **Ack=149** if the receiver has contiguously received all 148 bytes. |
| Server DATA `Seq=1 Len=512`; what is the client ACK? | **Ack=513** under relative sequence numbers. |
| What ACK value confirms FIN `Seq=513`? | **514**, because FIN also consumes one sequence number. |
| Is `[PSH, ACK] Len=512` a complete HTTP response? | **No**; a TCP segment is not guaranteed to align with an application message or TLS record. |
| SYN at 0 ms, SYN-ACK at 32 ms near client: can 32 ms be called network one-way latency? | **No**; that is the observed SYN→SYN-ACK turnaround time. |
| After applying a display filter, does `frame.time_delta` still show the gap to the previous packet in the same flow? | **Not necessarily**; check `frame.time_delta_displayed` or subtract explicit timestamps. |
| Does `tcp.analysis.retransmission` prove a packet was lost on the WAN? | **No**; consider ACK loss, reordering, capture gaps, and heuristics. |
| What does `tcp.analysis.zero_window` typically suggest? | Receiver flow control/buffering; inspect app reads and receiver metrics. |
| Do two packets with the same IP ID but different source/dest IPs belong to the same IPv4 datagram? | **No**; check tuple, protocol, timestamps, and fragment context. |
| If a TCP RST has the server's source IP, did the real server definitely send it? | **No**; a proxy/middlebox can craft a reset matching the tuple. |
| If the external source port changes behind NAT, can two pcaps be correlated solely by 5-tuple? | **No**; NAT translation logs and correlation markers are needed. |
| UDP/443 has no SYN—is the capture corrupt? | **No**; UDP has no TCP flags and may be QUIC/HTTP3. |
| Does HTTP/2 stream ID=5 equal TCP stream=5? | **No**; they are two completely separate numbering schemes. |
| A TLS 1.3 capture shows no HTTP status—can we conclude the server sent no HTTP? | **No**; application data is encrypted and requires authorized telemetry. |

### Exercise A — Timeline Calculation

**Prompt:** TCP SYN is at `frame.time_relative = 1.000s`; SYN-ACK at `1.045s`; ACK at `1.046s`; first request-side TCP DATA at `1.060s`; first response-side TCP DATA at `2.400s`. Calculate the connection milestones and observed data gap.

**Answer:** SYN→SYN-ACK = `45 ms`; SYN→ACK = `46 ms`; client data→first server data = `2.400 − 1.060 = 1.340s`. This is the **interval observed at the capture**, not proof that the handler took exactly 1.340 seconds. TLS/application logs and server-side captures are needed to break it down.

### Exercise B — Reading Closing Flags

**Prompt:** Client sends `FIN, ACK Seq=901`; server replies `ACK=902` but afterward still sends 200 bytes of return data before sending its own FIN. Is there a TCP contradiction?

**Answer:** Not necessarily. FIN closes the client's **send direction**; the server can still send data in the server→client direction. TCP supports half-close; check server sequence/ACK independently and inspect application logs.

### Exercise C — Verifying Retransmission

**Prompt:** Client pcap logs `[TCP Retransmission]` at Seq=1501 Len=1200. Server pcap shows the original segment arrived and ACK was sent, but the client pcap shows no ACK. Can we conclude the original packet was lost client→server?

**Answer:** **No**; the server capture already received the original segment. Check server→client ACKs through the gateway, possible capture loss of the ACK, clock skew, and which route the ACK took. This could be **return-path ACK loss**, not forward DATA loss.

### Exercise D — Filtering the Real Stream

**Prompt:** Two connections to the same IPv4 server port 443 use source ports 53142 and 53143. Browser logs show the slow request started at 10:05:00.100. Pcap has stream 4 (port 53142, opened 10:03) and stream 5 (port 53143, opened 10:05). Can opening time alone confirm stream 5 is the failing request?

**Answer:** **Not certain**. Stream 4 might have been reused (keep-alive), and stream 5 could be a different request. You need browser/SDK connection logs, HTTP/2 stream ID, request ID, remote address, and the packet/activity timelines of both streams.

### Exercise E — NAT and Clocks

**Prompt:** Client-side LAN pcap has packet `192.0.2.10:53142 → 198.51.100.20:443` at 10:00:00.100; WAN pcap records `203.0.113.5:41234 → 198.51.100.20:443` at 10:00:00.050. Did the WAN packet "travel backward in time" by 50 ms?

**Answer:** Cannot conclude that. The two capture machines may have a **clock skew of 50 ms or more**; use NAT mappings and seq/ack to correlate the flow, adjust for clock offset, and only then calculate one-way delay. An earlier WAN timestamp does not prove mislogging or tampering.

## 18. Single-Flow Wireshark Incident Report Template

~~~text
Incident/symptom and time (with timezone):
Capture host/point, interface, TCP/UDP, OS, and Wireshark version:
Capture duration, capture filter, snaplen, drop counters, offload:
Hostname/request ID if available (omit secret credentials):
Client IP:port and server IP:port at capture point:
TCP/UDP, IPv4/IPv6; any NAT/proxy/tunnel involved:
Wireshark tcp.stream/udp.stream within this specific pcap:
From packet number ... to ..., absolute timestamps:
SYN and SYN-ACK timestamps, handshake duration:
First frame with TCP data, seq/ack/len, send direction:
Final key data/ACK/FIN/RST frame, timestamp:
Evidence for any TCP retransmission/duplicate ACK/zero-window:
Other capture points: did packets traverse each hop:
Are TLS/HTTP2/gRPC validly decrypted/observed:
Server/proxy logs, request ID, clock offset:
Confirmed observed events:
Open hypotheses (with confidence level):
Next test, safety/approval conditions:
Remediation performed (if any), rollback, and post-fix verification:
~~~

## 19. Key Takeaways

To read Wireshark properly, start with **a single flow of clear provenance**, not a port filter or a warning label. Extract **source/destination IPs, bidirectional ports, protocol, and timestamps**, locate the matching TCP conversation, and read **SYN/SYN-ACK/ACK, DATA, seq/ack, FIN/RST** in exact order. `tcp.stream` is only a local label inside one pcap, not synonymous with an HTTP request; `PSH` and `ACK` do not confirm application-level success.

**Timestamps are observation times at the capture point.** Distinguish absolute, relative, whole-capture delta, and displayed-packet delta; never directly compare timestamps across unsynchronized hosts. Labels such as `TCP Retransmission`, `Out-of-Order`, or `Zero Window` are **data points for forming hypotheses**, not substitutes for sequence/ACK verification, dual-sided captures, and application logs.

A high-quality conclusion clearly traces **addresses/ports/direction → flags/seq/ACK → timeline → first drop or delay point → counter-evidence → next measurement**. With NAT, proxies, TLS, HTTP/2, or QUIC, you must understand how data is translated, encapsulated, or encrypted before assigning blame. **Isolate with packets and logs before changing routes, firewalls, timeouts, or service configurations by guesswork.**
