# Distinguishing Link Capacity, Throughput, and Application Goodput

A server's network interface card displays **1 Gbit/s**, yet an `iperf3` test reaches only 720 Mbit/s; an HTTPS application downloads a 1 GiB file in about 16 seconds, equivalent to nearly 537 Mbit/s when calculated from the file content. These three numbers do not necessarily contradict each other. They can describe **three different layers of observation**: the transmission capability of a link, the rate of data passing a measurement point, and the delivery rate of genuinely useful content to the application.

A common mistake is seeing a NIC negotiated at 1 Gbit/s and concluding that a service must transfer at 125 MB/s, or seeing `iperf3` reach nearly 1 Gbit/s and asserting that an API cannot be slow because of the network. In reality, there are Ethernet/TCP/TLS/HTTP overheads, bandwidth sharing, RTT, TCP windows, packet loss/retransmissions, QoS policies, proxies, disk speed, compression, caching, and request/response design.

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module. Following the module's approach, we practice a diagnostic workflow starting from symptoms and blast radius down to DNS, IP, routing, TCP, TLS, and HTTP; using measurements, packet captures, and logs to verify hypotheses rather than changing network configurations by guesswork. The lesson focuses on clarifying **link capacity**, **throughput**, and **useful application data (goodput)**, while guiding how to compare metrics without mixing units, protocol layers, or time windows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define and distinguish link capacity/line rate, throughput, goodput, offered load, and utilization.
2. Correctly convert between bit/s, byte/s, Mbps, MB/s, MiB/s, and transfer time, explicitly noting decimal/binary bases.
3. Analyze Ethernet/IP/TCP/TLS/HTTP overhead, ACKs, retransmissions, and compression/caching mechanisms.
4. Recognize that **file size**, **bytes transferred over the network**, and **business-useful bytes** sometimes differ.
5. Select a measurement point (NIC, IP/TCP, socket, proxy, API, or client) and transfer direction appropriate to the question.
6. Read outputs from `ethtool`, `ip -s link`, `ss -ti`, `iperf3`, `curl -w`, logs, and packet captures without mixing counters.
7. Distinguish limits caused by link/duplex/Wi-Fi, policing/shaping, loss, RTT/cwnd, CPU, disk, proxy, and application.
8. Calculate and report accurate goodput based on **completely delivered, non-duplicated data** with integrity verification.
9. Design controlled experiments across upload/download directions, request sizes, source/destination, SLOs, and load hours.
10. Write conclusions with clear evidence boundaries, avoiding changes to MTU/QoS/TCP parameters based solely on one low number.

> **Example addresses and conditions:** IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are used for documentation; they are not test endpoints. Traffic-generating commands such as `iperf3` or large file uploads/downloads require authorization from both sides and limits on duration, rate, and volume. Do not run stress tests on production, and do not modify QoS, TCP buffers, firewalls, or MTU without evidence and change approval.

---

## 2. Three Concepts: Capacity, Throughput, and Goodput

### 2.1. Link Capacity (Line Rate)

**Link capacity** is the nominal transmission speed or maximum transmission capability at a specific layer/point of a link, usually measured in **bit/s**. For example, 1 Gbit/s Ethernet specifies a single transmission direction under a matching physical/link standard and negotiated conditions.

It is **not** synonymous with the file transfer speed an application receives. Headers, framing, inter-frame gaps, retransmissions, protocols, resource sharing, and other bottlenecks can reduce useful throughput.

A path has multiple hops:

```text
Client NIC 1 Gbit/s
     |
     v
Switch uplink 10 Gbit/s
     |
     v
WAN service provisioned 200 Mbit/s
     |
     v
VPN gateway 1 Gbit/s interface
     |
     v
Server NIC 10 Gbit/s
```

From these numbers, you cannot conclude that the client→server flow has 1 Gbit/s end-to-end capacity. The **200 Mbit/s WAN service** may be the bottleneck; VPN encryption CPU or policy can be even lower. When multiple flows contend, each flow receives only a fraction of the resources.

**You must state "capacity of what"**: Ethernet PHY rate, Wi-Fi PHY negotiated rate, WAN committed information rate (CIR), traffic shaper rate, switch port, cloud instance bandwidth allowance, or nominal product speed.

### 2.2. Throughput

**Throughput** is the **amount of data transmitted/received at an observation point over a time interval**, with a clear definition of which bytes are counted. It can be measured at L1/L2, IP, TCP, TLS, HTTP, or at the receiver.

General formula:

\[
R = \frac{B_{\text{measured}}\times 8}{T}
\]

Where \(B\) is the number of measured bytes per the definition, and \(T\) is the number of seconds. The result is in bit/s.

The following examples are all called "throughput" yet are not identical:

- NIC transmit bytes/second on an interface, including traffic from multiple applications.
- Router throughput for forwarded IP packets.
- TCP sender/receiver throughput of a test stream.
- TLS encrypted payload transmitted bytes/s.
- HTTP response body bytes/s at the client.

Without specifying the **measurement point, byte layer, direction, and time**, a number like "700 Mbps throughput" lacks context for diagnosis.

### 2.3. Useful Application Data (Goodput)

**Goodput** at the application layer is the **rate of useful data, excluding duplicate/retransmitted data, completely delivered to the receiver according to application criteria** within the measurement interval.

For example, a server sends a 100 MiB file, and the client receives the entire file with a matching SHA-256 in 8 seconds:

\[
G_{\text{file}} =
\frac{100\times2^{20}\times8}{8}
= 104{,}857{,}600\ \text{bit/s}
\approx 104.86\ \text{Mbit/s}
\]

That is the goodput of **confirmed file bytes**, excluding HTTP headers, TCP ACKs/retransmits, and TLS records.

For a business API, one can also choose **semantic goodput**, such as valid records, durably persisted objects, or completed requests/second. These units differ from bit/s; 500 requests/s should not be called "500 Mbps".

### 2.4. Defining the Measurement Point and Denominator Matters

Consider the same transaction:

```text
Link 1 Gb/s  --(Ethernet frames)--> Router
                   |
                   +-- IP datagrams incl. headers/retransmissions
                   |
                   +-- TCP unique bytes delivered
                   |
                   +-- TLS decrypted payload
                   |
                   +-- HTTP body delivered
                   |
                   +-- Valid business object committed by app
```

Normally, when measuring bytes along the same path, same direction, and same window, higher layers have fewer bytes than lower layers due to overhead and retransmissions. However, there are **exceptions due to content transformation**: compression can make the decompressed content at the client larger than the bytes sent over the network; caching can allow the app to read an object **without transferring the entire object over the WAN at that time**. Therefore, every comparison must state **units, representation, and boundaries**.

## 3. Quick Comparison Table

| Term | Question Answered | Common Units | Does Not Automatically Prove |
|---|---|---|---|
| Link capacity | How much can the link transmit? | Mb/s, Gb/s | The app can utilize all of it |
| Provisioned WAN/CIR | How much does the carrier/policy commit at a layer? | Mb/s | Every packet is always guaranteed |
| Offered load | How much traffic does the sender try to push? | bit/s, pps | The receiver received the same amount |
| Utilization | What percentage of defined capacity is in use? | % | What is used is useful data |
| L2/L3 throughput | How many bytes/packets pass an interface/hop? | bit/s, pps | The application received the complete body |
| TCP throughput | How much data does a flow send/receive per tool definition? | bit/s | TLS, HTTP, and file hashes are all OK |
| HTTP body rate | How much response/request body is processed by client/server? | byte/s, bit/s | The object was durably committed |
| Application goodput | How much unique, valid, useful data is received? | bit/s or bytes/s | User latency is good, business logic is OK in all cases |
| Request rate | How many transactions per unit of time? | req/s, TPS | Each request has the same size or high payload throughput |
| Latency | How long does one operation take? | ms, s | Whether path throughput is low or high |

**Good diagnosis does not pick the "biggest number" but chooses the "metric that matches the question".**

## 4. Units: b, B, Mb, MB, MiB

Confusing a single uppercase letter can skew a conclusion by **8×**.

| Symbol | Meaning | Conversion |
|---|---|---|
| b | bit | 8 bits = 1 byte |
| B | byte | 1 byte = 8 bits |
| kb/s | decimal kilobit/s | 1,000 bit/s |
| Mb/s or Mbit/s | decimal megabit/s | 1,000,000 bit/s |
| Gb/s | decimal gigabit/s | 1,000,000,000 bit/s |
| MB/s | decimal megabyte/s | 1,000,000 byte/s |
| MiB/s | binary mebibyte/s | 1,048,576 byte/s |
| GiB | gibibyte | 1,073,741,824 bytes |
| pps | packets/s | No fixed conversion to bit/s without packet size |

### 4.1. Example: Converting 1 Gbit/s Ethernet to byte/s

\[
1{,}000{,}000{,}000\ \text{bit/s}
\div 8
=125{,}000{,}000\ \text{B/s}
\]

That is **125 MB/s** in decimal, or:

\[
125{,}000{,}000 / 1{,}048{,}576
\approx119.21\ \text{MiB/s}
\]

This is a **nominal rate unit conversion**, before subtracting overhead and not the actual file transfer speed. If a tool displays "119 MiB/s", it is not necessarily lower than "125 MB/s": it can be the same speed in two units.

### 4.2. Example: Downloading 1 GiB in 16 Seconds

\[
1\ \text{GiB} = 2^{30}\ \text{bytes}
\]

\[
G = \frac{2^{30}\times 8}{16}
=536{,}870{,}912\ \text{bit/s}
\approx536.87\ \text{Mbit/s}
\]

Rate in MiB/s:

\[
\frac{1024\ \text{MiB}}{16\ \text{s}}
=64\ \text{MiB/s}
\]

The figures `64 MiB/s` and `536.87 Mbit/s` represent the same payload/file size rate, not two different outcomes.

### 4.3. Do Not Use MB and MiB Interchangeably in Calculations

A 100 MB (100,000,000 bytes) file differs from a 100 MiB (104,857,600 bytes) file by about 4.86%. When designing tests, record **actual bytes** using `stat`/manifest, not just a filename like `100MB.bin`.

## 5. Encapsulation Efficiency: Why a 1 Gbit/s Link Does Not Deliver 1 Gbit/s of HTTP Body

Consider an example with Ethernet without VLAN, IPv4 without options, TCP without options, 1500-byte IP MTU, and full-sized data packets:

```text
Ethernet preamble + SFD           8 bytes
Ethernet MAC header              14 bytes
IPv4 header                      20 bytes
TCP header                       20 bytes
TCP application data           1460 bytes
Ethernet FCS                       4 bytes
Inter-frame gap                  12 byte times
------------------------------------------------
Total on-wire time ~           1538 byte times
TCP application data           1460 bytes
```

The headers/framing/IFG are overhead requiring transmission time on the wire. Ideal efficiency before TLS/HTTP/ACK/retransmissions:

\[
\eta_{\text{TCP payload}}
=\frac{1460}{1538}
\approx94.93\%
\]

If L1 capacity is exactly 1 Gbit/s and the assumptions above hold, the **ideal one-way upper bound for TCP data** is around 949 Mbit/s. This is only a **modeling estimate**; reverse-path ACK traffic, TCP timestamp options, VLAN tags, IPsec/VPN encapsulation, frame size, scheduling, loss, and measurement tools can alter the result.

### 5.1. Why Does the Example Use 1538?

For standard Ethernet on a full-duplex link:

- 1500-byte IP packet (20 IPv4 + 20 TCP + 1460 payload).
- 14-byte MAC header and 4-byte FCS.
- 8-byte preamble/SFD and approximately 12 byte-times of inter-frame gap.

Total: 1500 + 14 + 4 + 8 + 12 = 1538 byte-times. The IFG does not appear as bytes inside a PCAP packet. NIC statistics may also **exclude part of the preamble/FCS/IFG**, depending on driver/counter. Therefore, do not take `ip -s link` and the 1460/1538 ratio and claim bit-exact L1 equivalence.

### 5.2. TCP Timestamps/Options Change Overhead

If the TCP header includes 12 bytes of options, the actual payload fitting inside a 1500 MTU can drop to around 1448 bytes (in the 20-byte IPv4 header example). When sending many small packets, the payload ratio is much lower.

With a basic 40-byte IPv6 header, MSS without options is typically 1440 instead of 1460 at a 1500 IP MTU; IPv6 extension headers, VLANs, tunnels, and TCP options change the ratio further.

### 5.3. Why Do ACKs Also Consume Resources?

The TCP receiver sends ACKs in the **reverse direction** (often with delayed ACK); these packets also carry Ethernet/IP/TCP overhead and are subject to queues/ACLs/RTT. On an independent full-duplex link, reverse ACKs do not necessarily subtract directly from payload bit/s in the forward direction. On shared-medium Wi-Fi or asymmetric uplinks/downlinks, ACKs and airtime contention can limit primary data throughput.

### 5.4. With Small Packets, pps Becomes a Bottleneck Different from bit/s

One million packets/s × 64 bytes is not equivalent to a large TCP data stream at 1500 MTU. CPU, IRQs, NIC queues, conntrack, firewall rules, PPS limits, and per-packet processing can hit a ceiling before bit/s capacity is exhausted.

A packet rate in pps must be **paired with packet size distribution** to convert to bit/s. When an application makes many small requests, handshakes/headers/latency can matter more than raw capacity.

## 6. Distinguishing L1/L2/IP/TCP/TLS/HTTP Bytes

An HTTPS request downloading a large object traverses these layers:

```text
HTTP object:        useful content / file bytes
      |
HTTP message:       status, headers, framing, optional content coding
      |
TLS records:        encrypted bytes + record headers/authentication overhead
      |
TCP:                seq/ack, segmentation, retransmissions, flow control
      |
IP:                 IP header, routing, fragmentation/PMTU
      |
Ethernet/Wi-Fi:     frame headers/trailers, medium contention, overhead
      |
Physical link:      symbol/line signaling & negotiated rate
```

**You cannot divide counters from two different layers** and call the ratio "data loss" if they count different payloads, intervals, or directions.

### 6.1. Sender and Receiver Throughput Also Differ

During an `iperf3` run, the tool may report:

- Sender sent data per its definition.
- Receiver received data within the measurement interval (which may differ in end timing).
- TCP retransmits are segments that had to be resent and must not be counted as new application data.
- Flush timing/interval alignment can cause sender/receiver to differ by a few percent even without errors.

Use the **receiver interval/counter** to answer "how much data reached the other end?" and specify who the receiver is. Do not treat a single sender rate line as proof that the remote application committed the data.

### 6.2. Counting Per Request vs. Per Session

An HTTP/2 connection can carry multiple concurrent streams. NIC/server socket bytes are shared across the connection; request logs record individual streams. To measure a specific API operation, you need the request ID, body bytes, and timings of **that exact operation**, rather than dividing total NIC throughput by one request.

### 6.3. Encryption Changes Sizes

TLS adds record framing/metadata and can change packet sizes. TLS 1.3 does not use legacy protocol compression; HTTP content coding compression (gzip/br) happens at the application layer. Large HTTPS packets in a PCAP remain encrypted and do not indicate how many business records are inside.

## 7. Link Utilization and Goodput Ratio

Let:

- \(C\): defined link capacity, e.g., 1,000 Mbit/s.
- \(R_{\text{wire}}\): data rate **per wire-rate definition** at the measurement point.
- \(G\): confirmed useful payload rate on the same flow and same interval.

When they share compatible denominators:

\[
U=\frac{R_{\text{wire}}}{C}\times100\%
\]

\[
\eta_{\text{useful}}=\frac{G}{R_{\text{wire}}}\times100\%
\]

Example:

```text
Capacity C                   = 1000 Mbit/s
Measured on-wire rate        = 650 Mbit/s
Validated useful payload     = 500 Mbit/s

Link utilization             = 650/1000 = 65%
Useful ratio of wire rate    = 500/650 ≈ 76.9%
Goodput as fraction capacity = 500/1000 = 50%
```

These three ratios answer **three different questions**. If an operator sees 65% utilization while the app is slow, they cannot claim the remaining 35% capacity is "guaranteed usable" for that flow: bottlenecks can still exist at another hop, queue, per-flow policer, server window, or application.

### 7.1. Why Can Utilization Exceed 100% When Miscalculated?

If the numerator sums TX+RX while the denominator is only one direction of full-duplex Ethernet, the division can exceed 100% without violating link rate. Similarly, using a 10-second burst as the numerator divided by a 1-minute capacity denominator, or mixing MB/s with Mb/s, yields meaningless percentages.

**How to normalize:** single TX or RX direction, bit/s units, matching interval, matching counter type, and capacity at the right layer.

## 8. Full-Duplex, Half-Duplex, and Wi-Fi PHY Rate

### 8.1. Full-Duplex Ethernet

With 1 Gbit/s full-duplex Ethernet, near-nominal capacity can be transmitted **in both directions simultaneously** under suitable conditions. Do not add "1 Gbit/s TX + 1 Gbit/s RX = 2 Gbit/s link" and compare it against a one-way upload; that is the **bidirectional sum**, not the single-direction link rate.

Link negotiation requires checking effective speed and duplex. If one end has a mismatch/half-duplex in legacy environments, collisions/errors and poor performance can occur; on modern Ethernet many speeds do not support half-duplex, so check specific device capabilities.

### 8.2. Wi-Fi PHY Rate Should Not Be Directly Compared to TCP Goodput

The figure "Wi-Fi link speed 866 Mbit/s" is usually the **PHY data rate** for given MCS, channel width, and spatial streams. It is not a guarantee of HTTP throughput.

Wi-Fi uses a shared transmission medium: airtime contention, CSMA/CA, management frames, MAC retransmissions, signal/interference, distance, channel utilization, roaming, and AP backhaul all affect performance. RX PHY rate can differ from TX PHY rate; throughput across multiple clients shares airtime.

Diagnostic question: a Wi-Fi client shows 866 Mbit/s PHY but gets 250 Mbit/s in the app — this is not automatically a fault. Compare against a baseline at the same location/channel, AP/backhaul capacity, RSSI/SNR, airtime utilization, and packet errors before concluding a bottleneck.

### 8.3. WAN Shaping and Carrier Rates

A router's WAN port displays 1 Gbit/s Ethernet, yet the WAN contract has a 100 Mbit/s CIR or an 80 Mbit/s shaper. When iPerf measures a steady 78 Mbit/s, it may be **operating per policy**.

Do not "tune MTU" trying to hit 1 Gbit/s when an 80 Mbit/s policer/shaper is the approved bottleneck. You need to know the capacity **of the constraining hop**, not just the NIC near the client.

## 9. Reading Measurement Sources and Their Pitfalls

| Source | Typically Shows | Must Not Infer |
|---|---|---|
| `ethtool eth0` | Negotiated speed/duplex/link state | End-to-end WAN capacity |
| `ip -s link` | Driver/OS RX/TX bytes, packets, errors/drops | HTTP goodput of a single request |
| `sar -n DEV 1 5` | Interface rates per interval, if sysstat is installed | Automatic per-app flow breakdown |
| `ss -ti` | TCP socket RTT, cwnd, retrans/cwnd info depending on kernel | Goodput or TLS success of one request |
| `nstat -az` | TCP/IP stack counters | Root cause from cumulative counters alone |
| `tc -s qdisc show` | Traffic control qdisc rates/backlog/drops | All policing at provider/cloud |
| `iperf3` | TCP/UDP throughput test between two endpoints | Identical HTTPS/proxy/app goodput |
| `curl -w` | HTTP transfer status, byte/time metrics | TCP on-wire bits or server persisted bytes |
| `tcpdump` | Packet size/seq/timing/ICMP at capture point | Zero capture drops or every packet reaching destination |
| App/gateway logs | Validated bytes/requests, status, request ID | Link saturation without network evidence |

**Units and definitions matter more than the tool.** RX/TX counters may exclude certain L1 framing and FCS, while host packet captures can show GSO/GRO packets larger than physical MTU. Do not call interface counter output an exact L1 wire rate unless the driver documents it as such.

## 10. Observing Link Speed and Counters on Linux (Read-Only)

Illustrative commands when authorized:

```bash
# Check host interfaces, speed/duplex, and counters
ip -br link
ethtool eth0
ip -s link show dev eth0

# Driver counters, requires privileges and field names may vary
sudo ethtool -S eth0

# If sysstat is installed, interface rates per second
sar -n DEV 1 5

# TCP/IP counters when supported by kernel
nstat -az
```

Record:

- Is the interface physical, bond, VLAN, veth, or tunnel?
- Do negotiated speed/duplex match design?
- Are you looking at RX or TX, and does it omit or include VPN encapsulation?
- Is the counter **cumulative since boot** or an interval rate?
- Does the interface carry multiple other applications?
- Do drops/errors/collisions or queue congestion rise at the exact time of errors?

### 10.1. Calculating Rate from Two Counter Snapshots

Suppose interface TX bytes increase from 12,000,000,000 to 12,075,000,000 over 3 seconds:

\[
\Delta B = 75{,}000{,}000\ \text{bytes}
\]

\[
R = \frac{75{,}000{,}000\times8}{3}
=200{,}000{,}000\ \text{bit/s}
=200\ \text{Mbit/s}
\]

This is the **TX rate per that counter on that interface**, not proof that all 200 Mbit/s belong to one application. You must know which overheads the counters include and whether the interval timestamps were measured accurately.

### 10.2. Average Throughput Hides Short Bursts

If traffic hits 800 Mbit/s for 1 second and is idle for 9 seconds, the 10-second average is only 80 Mbit/s. A 1-minute dashboard might show 13.3 Mbit/s if the rest of the minute is quiet. Seeing a low average **does not rule out that a queue filled during a 1-second burst**.

Always inspect aggregation window, percentile/peak, and drop/queue counters at the exact time. A 5-minute graph cannot explain a 200 ms latency spike.

## 11. TCP Throughput with iperf3: A Separate Test

`iperf3` is useful for measuring data transfer capability of one flow or both directions across a test path, **but it does not traverse the same proxy/TLS/HTTP/port/QoS** unless the infrastructure actually routes it that way.

### 11.1. Prerequisites Before Running

- An **approved test server** with a responsible owner.
- Path/port (usually 5201) allowed **only within the test scope**, without indiscriminately opening firewalls.
- Never run `-P 64`, long durations, or uncapped UDP on production.
- Record source/destination IP, route, VPN, NIC, proxy policy, timestamp/timezone.
- Ensure CPU on both test endpoints and disk/network path do not become self-inflicted bottlenecks.
- Record the `iperf3` version, as features/format/counters can vary.

### 11.2. Bidirectional Test Pair

Example **for approved lab/infrastructure only**:

```bash
# Test server (run by owner, only during test window)
iperf3 -s -p 5201

# Client -> server: TCP 1 stream, 15 seconds, JSON output
iperf3 -c test-server.internal.example -p 5201 -t 15 -P 1 -J

# Server -> client: reverse TCP 1 stream, 15 seconds
iperf3 -c test-server.internal.example -p 5201 -t 15 -P 1 -R -J
```

`-R` reverses the **primary data transfer direction**; it does not guarantee all TCP control or routing matches an HTTP GET session. When reading JSON, verify the result structure of that tool version. Read receiver bandwidth, retransmits, interval stats, and CPU utilization if available.

### 11.3. Single Stream vs. Multiple Streams

- One TCP flow can be limited by RTT/window/congestion-control.
- Multiple TCP flows (`-P N`) can achieve higher aggregate throughput by sharing queues, ECMP, and independent windows.
- Multiple flows **do not necessarily prove** an application using a single HTTP/2 connection can achieve that rate.
- An `iperf3` flow on port 5201 may hit a different policy than HTTPS/443 or take a different route if a proxy is present.
- Sender/receiver results can differ due to interval alignment and data still in flight at test end.

To find the bottleneck of a **specific application**, run an application test with the same connection count, protocol, data size, and security posture.

### 11.4. UDP iperf3 Is Not Like TCP or QUIC

If the goal is testing the UDP path, use a rate-limited test, for example:

```bash
# Only when owner approves 2 Mbit/s, 15 seconds
iperf3 -c test-server.internal.example -p 5201 \
  -u -b 2M -t 15
```

UDP tests can reveal packet loss/jitter, but do not prove QUIC/HTTP3 behavior because QUIC has its own handshake, retransmissions, congestion control, path MTU discovery, and application logic. Packet loss in a UDP test does not automatically point to MTU; QoS, policers, or CPU can also be involved.

## 12. Application Goodput with curl and File Verification

### 12.1. Downloading a Fixed Object

Suppose the owner provides a test endpoint serving an immutable file with a SHA-256 in a trusted manifest:

```bash
curl --http2 \
  --connect-timeout 5 --max-time 120 \
  -H 'Accept-Encoding: identity' \
  -o result-128MiB.bin \
  -w 'code=%{http_code} ver=%{http_version} remote=%{remote_ip} bytes=%{size_download} total=%{time_total} ttfb=%{time_starttransfer} avg_download_Bps=%{speed_download}\n' \
  https://download.test.example/diagnostics/blob/128MiB

# After HTTP success, verify byte count and digest
stat -c '%s bytes' result-128MiB.bin
sha256sum result-128MiB.bin
```

Compare the digest against an **independent expected value**; do not treat "computing a hash" by itself as integrity verification.

Caveats:

- `size_download` and `speed_download` follow curl's definition; they exclude some Ethernet/TLS/TCP overheads.
- `time_total` typically includes DNS, connect, TLS, first byte, and body transfer; dividing file bytes by `time_total` gives the **effective end-to-end rate** for that transaction, not necessarily steady-state bulk throughput.
- If HTTP compression/transformation/Range/caching occurs, wire bytes and saved file size can differ; inspect response headers and actual representation.
- If curl falls back to HTTP/1.1, check `http_version`; `--http2` does not guarantee h2 ALPN on all endpoints.
- HTTP 200 with a truncated body or hash mismatch **must not be counted as validated goodput**.

### 12.2. Goodput Under Two Timing Definitions

Suppose a 100 MiB file completes with a matching hash in 5 seconds total, where the first 2 seconds are spent on DNS/connect/TLS/TTFB and the remaining 3 seconds on body transfer:

\[
G_{\text{end-to-end}}=
\frac{100\times2^{20}\times8}{5}
\approx167.77\ \text{Mbit/s}
\]

\[
G_{\text{body-phase}}\approx
\frac{100\times2^{20}\times8}{3}
\approx279.62\ \text{Mbit/s}
\]

Both numbers are correct **if the timing definition is stated accurately**. End-to-end goodput fits user experience, while body-phase fits bulk transfer bottlenecks. Do not mix the 5-second figure with B/s from a different phase or ignore undocumented redirects/retries.

### 12.3. Uploading and Verifying Server Receipt

An authorized upload can use:

```bash
curl --http1.1 --data-binary @payload-16MiB.bin \
  -H 'Content-Type: application/octet-stream' \
  --connect-timeout 5 --max-time 120 \
  -o receipt.json \
  -w 'code=%{http_code} uploaded=%{size_upload} total=%{time_total} speed_upload_Bps=%{speed_upload}\n' \
  https://upload.test.example/diagnostics/upload
```

Only count an upload as **useful** if the server receipt confirms bytes received, SHA-256 matches, and—if required by the application—the object has been committed/durably stored. `size_upload` is only the bytes uploaded as reported by curl, not proof that the server processed the business operation successfully.

Do not send large payloads to unauthorized APIs; use synthetic data within quota and owner-provided test endpoints.

### 12.4. A Small File Having a Low Average Speed Is Normal

If a request returns 1 KiB in 40 ms, dividing 1 KiB by 40 ms yields only 0.2048 Mbit/s. You cannot claim a 1 Gbit/s link is broken from this. Setup/latency dominates small transactions; measure request latency, TTFB, and transactions/s instead.

## 13. Handling Compression, Cache, Range, and Retries When Calculating Goodput

### 13.1. Compression Makes Application Bytes Larger Than Network Bytes

For example, a logical 100 MiB object is gzip-compressed to 10 MiB and transferred over the network in 4 seconds:

- Logical uncompressed rate ≈ \(100\times2^{20}\times8/4 = 209.72\) Mbit/s.
- Transferred compressed representation rate ≈ \(10\times2^{20}\times8/4 =20.97\) Mbit/s.
- Actual on-wire rate will exceed compressed body bytes due to headers/framing.

**Do not** conclude goodput is "greater than link capacity" when comparing **decompressed bytes** against on-wire bytes. They are two different representations. Clearly label `logical goodput` and `transport representation throughput`.

### 13.2. Caching Can Serve Data Near the Client Without Flowing Over the WAN

A CDN/proxy cache can serve a 1 GiB object while the origin WAN transfers nearly 0 bytes during the test window. Client goodput can be high while origin network counters stay low. This is not missing packets; the data comes from cache.

When testing the network path to the **origin**, verify cache hit/miss, cache-control, edge, and object version per policy; do not "bypass cache" in production without authorization.

### 13.3. HTTP Range or Resume

A download returning HTTP `206 Partial Content` across 4 chunks can issue multiple requests; summing re-downloaded/overlapping bytes and calling it file goodput causes **double counting**. Verify the final file has the complete byte count, checksum, and start-to-finish elapsed time rather than blindly summing raw GET bodies.

### 13.4. Successful Retries Still Carry High Overhead

A 100 MiB useful file might require 20 MiB of retransmissions or 50 MiB of HTTP response retries. NIC speed may rise, yet the **useful data ratio drops**. When computing goodput, count only **unique bytes accurately delivered**; measure redundant bytes and retry counts separately to explain the gap.

## 14. RTT, TCP Window, and Bandwidth-Delay Product

A large link does not guarantee a single TCP flow will fill it. TCP can only keep an amount of unacknowledged data in flight matching its congestion window, receiver window, and control algorithms.

### 14.1. Bandwidth-Delay Product (BDP)

On average, to fully utilize capacity \(C\) across a round-trip time \(RTT\), the amount of data required in flight is:

\[
BDP_{\mathrm{bytes}} = \frac{C_{\mathrm{bit/s}}\times RTT_{\mathrm{s}}}{8}
\]

Example for 1 Gbit/s and 80 ms RTT:

\[
BDP=\frac{1{,}000{,}000{,}000\times0.08}{8}
=10{,}000{,}000\ \text{bytes}
=10\ \text{MB}
\]

If the sender can keep only 1 MB of data in flight and no other factors intervene:

\[
R \lesssim \frac{1{,}000{,}000\times8}{0.08}
=100\ \text{Mbit/s}
\]

This is an **approximate upper bound** based on inflight window and RTT, not a complete TCP model. TCP window scaling, autotuning, congestion control, SACK, ACK strategy, loss, and pacing govern real behavior.

### 14.2. Why Is One TCP Stream Low While Multiple Streams Are High?

If one stream is limited by cwnd/window or loss recovery, multiple streams can use independent windows to achieve a higher aggregate. However, this is not a free "fix"; multiple flows can worsen fairness and mask bottlenecks.

To make an application use **a single HTTP/2 session** effectively, inspect window/flow control, RTT, loss, application read/write, and policy, rather than just bumping `iperf3 -P 16` for nice numbers.

### 14.3. High RTT Affects Latency and Rate in Different Ways

- For small requests, DNS/TCP/TLS round trips, queues, and backend latency increase total duration.
- For bulk transfers, RTT combined with window/cwnd controls data in flight.
- Under loss, RTT and RTO/PTO impact recovery duration.
- For HTTP/2/gRPC streams, stream/connection-level flow control also plays a role.

**Ping RTT** is not necessarily the RTT of a TCP flow across all paths/policies. Check `ss -ti` or endpoint telemetry for **the exact socket**, then correlate with packets/logs.

## 15. TCP Retransmissions and Goodput

When a TCP segment is lost or presumed lost, the sender may retransmit it. Retransmitted bytes consume bandwidth and CPU without increasing the **new bytes** received by the application.

Hypothetical example of a transfer:

```text
Validated unique file data       = 100 MB
Retransmitted TCP data           = 20 MB
Headers/ACK/TLS/frame overhead   = 10 MB
Total wire-equivalent bytes      = 130 MB
Useful ratio (same window/path)  = 100/130 ≈ 76.9%
```

These numbers are **normalized to one measurement point and interval**, not arbitrary sums across different layer counters. In real traffic, retransmissions can stem from congestion, buffer drops, NIC errors, reordering causing spurious retransmissions, PMTU, policers, or slow application reads stalling the sender via other mechanisms.

### 15.1. Retransmits Do Not Automatically Mean Physical Link Failure

When retransmissions rise, ask:

- Is there loss at a link/switch queue or inside a tunnel?
- Do RTT/jitter vary with load over time?
- Do NIC RX/TX errors/drops occur at the same time?
- What do TCP SACK, RTO, duplicate ACKs, and fast retransmits show?
- Did the sender congestion window shrink?
- Is QoS/shaper/policer applied to the flow?
- Is server/client CPU or buffer/window a bottleneck?
- Is TCP retransmits an **aggregate counter** or a delta for the specific flow?

**Do not change MTU, TCP buffers, or disable firewalls** just because you see one line of retransmissions.

## 16. Distinguishing Bottlenecks by Observation Pattern

| Observation Pattern | Hypothesis to Check | Distinguishing Evidence |
|---|---|---|
| 1G interface, always measures ~95 Mbit/s | Link negotiated 100M or 100M WAN policy | `ethtool`, switch speed, provider CIR |
| NIC TX 950M, app goodput 300M | Multi-app traffic/overhead/retries; different scope | Per-flow counters, request bytes, loss |
| iperf3 1 flow 90M, multi-flow 600M | RTT/window/cwnd, per-flow policy | `ss -ti`, RTT, pacing/policer, P-count |
| Wi-Fi PHY 866M, app 220M | Airtime, AP backhaul, MAC retransmits | RSSI/SNR, channel utilization, wired test |
| TCP 5201 healthy, HTTPS via proxy slow | Proxy, HTTP limits/TLS/body, different path | Proxy logs, curl timings, upstream |
| Download fast, upload slow | WAN asymmetry, per-direction shaping, receiver storage | iperf3 `-R`, NIC counters, server logs |
| 1-min average low but P99 latency spikes | Microburst/queueing | High-res interface/queue stats, drops |
| 100 MiB file, only 10 MiB transferred | Compression, cache, partial content | Content-Encoding, cache status, Range |
| High TCP throughput, wrong file checksum | App/storage/transformation problem | End-to-end hash and server receipt |
| Server reports 200 but client file incomplete | Truncated response, retry/body bug | Content-Length, curl exit, hash, logs |
| Normal RTT, flow stalls on large packets | PMTU/ICMP, loss, proxy buffering | Two-sided packet capture, PTB, MSS |
| Small request 200ms while bandwidth test good | DNS/connect/TLS/backend/queue latency | Curl phase timing, traces, server timing |

This is a **hypothesis-testing matrix**, not a definitive conclusion table. One symptom can involve multiple simultaneous bottlenecks.

## 17. Overview of Proper Measurement Methodology

A "Mbps" number is only useful when accompanied by:

```text
Measure: TCP receiver throughput / HTTP validated file goodput / NIC TX
Source: client-17, namespace=apps, NIC=eth0, VPN=true
Destination: 203.0.113.50:443, hostname verified
Protocol: TCP/HTTPS HTTP2 or iperf3/TCP5201
Direction: client -> server or server -> client
Bytes definition: L2 counted / TCP app data / unique validated file bytes
Window: start/stop time, 1-second or 15-second aggregation
Concurrent load: background traffic, number of streams
Result: units in decimal Mbit/s and maybe MiB/s
Validation: receiver/sender, success/error, checksum, RTT/retransmits
Security: TLS verified, test authorized
```

**Missing any one of direction, layer, or time window can make a comparison fundamentally wrong.**

## 18. Measuring Both Directions and Distinguishing Download/Upload

In a TCP download, the server sends most application bytes, while the connection still carries client→server ACKs. In an upload, the client sends the main data and the server returns acknowledgments. **The direction of TCP initiation does not equal the primary payload direction.**

| Test | Typical Connection Initiator | Primary Data Direction | Metrics to Confirm |
|---|---|---|---|
| HTTP GET file | Client | Server→client | Complete file bytes/hash, HTTP status |
| HTTP PUT/POST file | Client | Client→server | Server receipt bytes/hash, status |
| Standard `iperf3` TCP | iperf3 client | Client→server | Receiver throughput |
| `iperf3 -R` | iperf3 client | Server→client | Return-direction receiver throughput |
| gRPC client-streaming | gRPC client | Client→server | Message count, bytes, grpc-status |
| gRPC server-streaming | gRPC client | Server→client | Message count, bytes, grpc-status |
| Bidirectional gRPC | gRPC client | Both directions independently | Both streams/flow control |
| HTTP/3 upload/download | HTTP client | Depends on request | QUIC stream completion and data |

A circuit may be provisioned **50 Mbit/s upstream, 200 Mbit/s downstream** by plan/traffic shaping. Measuring 190 Mbit/s download does not prove upload also reaches 190 Mbit/s. A stateful firewall may allow the outbound direction while dropping replies, and a buffering proxy may make the client finish uploading while the backend is still receiving.

### 18.1. A Valid Bidirectional Test Must Compare Under Equivalent Conditions

- Same client/namespace/VPN/source.
- Same destination or verified test backend/edge.
- Same time, load state, proxy policy, and route when feasible.
- Equivalent payloads in size and entropy.
- Same timeouts, stream counts, and TLS/HTTP protocol when comparing application goodput.
- Receiver-side evidence, not just sender rate.
- Run sequentially to minimize interference; only run simultaneous bidirectional tests when evaluating contention/full-duplex.

### 18.2. Full-Duplex Does Not Guarantee Independent Capacity Per App

A 1 Gbit/s full-duplex NIC can transmit and receive simultaneously, yet gateway/proxy CPU, VPN encryption, NIC queues, or app thread pools may share resources across both directions. When testing upload and download simultaneously, per-direction throughput can drop due to bottlenecks **outside the PHY**, not because Ethernet turned into half-duplex.

## 19. Completion Time, TTFB, and Request Rate vs. Bulk Throughput

### 19.1. A Request Has Multiple Phases

```text
User action
   |
   | DNS lookup
   v
TCP connection
   |
   | TLS handshake, ALPN
   v
HTTP request headers/body
   |
   | Server queue / database / application processing
   v
First response byte (TTFB)
   |
   | Response body transfer
   v
Last byte and application validation
```

Total time can be dominated by DNS/TCP/TLS or the backend; in that case, even a 10 Gbit/s link will not make a 1 KiB request finish instantaneously. For large objects, the body transfer phase may dominate.

### 19.2. Curl Timings Should Be Read by Phase

```bash
# A GET request with timeouts, TLS verification kept enabled
curl --connect-timeout 5 --max-time 30 \
  -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} size=%{size_download} speed_Bps=%{speed_download} code=%{http_code}\n' \
  https://api.internal.example/health
```

Curl's time variables usually measure **cumulative timestamps from the start of the transfer**, not all independent durations. For a simple direct HTTPS path, you can approximate:

- DNS phase ≈ `time_namelookup`.
- TCP connect phase after DNS ≈ `time_connect - time_namelookup`.
- TLS phase after connect ≈ `time_appconnect - time_connect`.
- Interval from TLS completion to first byte ≈ `time_starttransfer - time_appconnect`.
- Body/remaining transfer ≈ `time_total - time_starttransfer`.

**Limitations:** proxy CONNECT, DNS resolved by a proxy, connection reuse, redirects, TLS session resumption, HTTP/2 multiplexing, and non-TLS protocols can prevent these timestamps from reflecting those steps simply. Do not compute negative durations or treat proxy timestamps as origin timestamps without checking `curl -v` and architecture.

### 19.3. High Throughput Yet Poor Latency

For example, 1,000 requests/s where each response is only 512 bytes:

\[
1000 \times 512 \times 8 = 4{,}096{,}000\ \text{bit/s}
\]

The response payload equals about 4.096 Mbit/s, very small compared to a 1 Gbit/s link. Yet if a database queue grows long and P99 request latency hits 2 seconds, users still see a slow application. That can be a **queue/backend bottleneck** rather than insufficient link capacity.

### 19.4. Conversely, Good Request Latency Yet Slow Bulk Transfer

A 1 KiB health check returns in 30 ms while downloading a 2 GiB object achieves only 30 Mbit/s. Connectivity and app readiness may be fine, yet bulk throughput is constrained by WAN cap, PMTU/loss, or server disk/proxy. A health-check test cannot replace a large transfer test.

## 20. Packet Capture: Measuring Packet Throughput or Application Goodput?

A PCAP shows the packets recorded at an observation point, but:

- Packets may be missing due to BPF, snaplen, kernel/NIC capture drops, or ring overwrites.
- Packets at a host may be coalesced/split by GRO/GSO/TSO, differing from on-wire frames.
- TLS/QUIC payloads are encrypted; PCAP usually cannot reveal business bytes.
- Retransmissions appear multiple times in packet counts while the application receives new data only once.
- NAT/proxies can create two separate transport sessions, which must not be summed into one "flow goodput".
- ACK packets and tunnel encapsulation raise byte counts without increasing file bytes.
- Captures at client RX and server TX can differ if packets are lost in transit.

### 20.1. Choosing the Capture Objective

Suppose you want to know why TCP application goodput is only 150 Mbit/s when the WAN is provisioned at 500 Mbit/s:

1. Lock down the flow IP:port, protocol, and request ID.
2. Measure sender/receiver retransmissions, RTT, and seq/ack progress.
3. If needed, capture TCP headers on both sides of the suspected drop boundary.
4. Record caplen/origlen, offload settings, and clock offset.
5. Identify packet loss/congestion/PMTU or TCP zero window.
6. Correlate with app byte counts; do not infer business success from PCAP alone.

Bounded capture example in an authorized lab:

```bash
# Single endpoint, headers only; capped at 120 seconds and packet count
sudo timeout --signal=INT 120s \
  tcpdump -ni eth0 -s 160 -c 8000 \
  -w /secure/captures/perf-flow.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Protect PCAPs according to retention/access policies; this command neither calculates goodput nor decrypts HTTP/2 over TLS. If PMTU is suspected, capture relevant ICMP within appropriate scope rather than filtering solely on TCP/443.

### 20.2. Network Observations Easily Misinterpreted

- **Duplicate ACKs** are a signal, but check TCP segment ordering and packet loss; some dupACKs come from reordering.
- **TCP ZeroWindow** may only indicate the receiver/app is not reading fast enough, not insufficient WAN capacity.
- **RTO/retransmissions** can reduce goodput even while link utilization remains low.
- **ACK compression** and bursts can make a 1-second rate differ from a 1-minute rate.
- **TLS record length** does not equal file chunk size; HTTP/2 frames can span different records/segments.
- **ICMP echo RTT** does not measure the same QoS/path as TCP port 443 in every network.

## 21. Distinguishing Network Limits from CPU, Disk, and Application Limits

An HTTP result of 120 Mbit/s on a 1 Gbit/s link could stem from:

| Bottleneck | Evidence Pattern | Controlled Test |
|---|---|---|
| NIC speed negotiated at 100 Mbit/s | Both ethtool and switch report 100M | Verify cable/port/speed with owner |
| WAN 150 Mbit/s shaping | Rate plateau, queue/policer counters | Compare CIR/QoS, test same path |
| TCP window/RTT | Small cwnd/receive window, high RTT | `ss -ti`, iperf 1 vs several streams |
| Loss/congestion | Concurrent retransmits + drops | Two-sided capture, queue stats |
| VPN crypto CPU | Single gateway core saturated, tunnel pps cap | CPU/crypto counters, compare paths |
| TLS encryption CPU | High CPU in TLS process | Process CPU and request size, TLS metrics |
| Slow server disk read | Low server read throughput, network idle periods | Cache vs disk, disk I/O metrics |
| Slow client disk write | Shrinking TCP receive window, app write delay | Temp file vs streaming sink in lab |
| Proxy buffering | Client→proxy finishes while proxy→upstream lags | Proxy access/upstream timings and bytes |
| HTTP body size/rate limit | 413/429 or quota logs | Policy owner, test within limits |
| Backend DB/queue | High TTFB, fast body transfer | Server tracing/queue metrics |
| Compression CPU | High encode/decode CPU, low network bytes | Content-Encoding and CPU metrics |
| GC/scheduler stalls | App pauses correlate with latency | Authorized runtime metrics, profiles |

**Do not alter TCP settings to fix slow app disk writes**, nor endlessly grow proxy buffers when the real issue is upstream storage saturation.

### 21.1. What Does a Test "to /dev/null" Reveal?

`curl -o /dev/null` still receives the HTTP body without writing the file to storage, helping separate **client disk write** from download/network. However, it does not verify the content hash and might hit a different cache state.

Controlled comparison:

- Run A: download to file with SHA-256, measure end-to-end goodput.
- Run B: download to null sink with the exact same URL/edge/headers, measure transfer rate.
- If B is much faster, inspect disk I/O, filesystem encryption, antivirus/EDR, and CPU; **do not automatically blame disk** since cache/conditions may differ.

### 21.2. High CPU Does Not Automatically Prove a Crypto Bottleneck

If CPU hits 100%, identify the process/core, IRQ/softirq, kernel vs. userspace, container throttling, and traffic rate. One busy core in a multi-core system differs from 100% system-wide CPU; iperf or TLS processes can self-limit. Collect metrics over the proper interval rather than interpreting a single snapshot.

## 22. Metrics That Must Accompany Goodput

A figure of 500 Mbit/s goodput cannot describe user experience when errors occur.

| Category | Metrics | Why Needed |
|---|---|---|
| Capacity | Link speed, CIR, policy cap | Sets reasonable expectations |
| Load | TX/RX utilization, PPS, concurrent flows | Shows contention level |
| Data | Unique bytes, hash, object size | Confirms genuine goodput |
| Latency | DNS, connect, TLS, TTFB, total, P95/P99 | Captures request experience |
| Reliability | Error rate, timeouts, retries, truncated bodies | Detects disruptions |
| TCP | RTT, retransmits, cwnd, receive window | Separates loss from window |
| Queue | Queue depth, drops, policer hits | Separates congestion from policy |
| Endpoint | CPU, disk I/O, memory, GC | Rules out app/server bottleneck |
| Path | NAT source, proxy/edge, IPv4/IPv6, VPN | Ensures comparable tests |
| Security | TLS verified, mTLS/auth, WAF status | Prevents treating bypass paths as baseline |

### 22.1. P95/P99 Require Sufficient Samples and Clear Calculation

Running a single 100 MiB request cannot yield a P95 latency. With 20 runs, P99 is unstable and sensitive to percentile calculation method; simply report the latencies of those runs and the sample count. Use histograms/time series with enough duration and equivalent cohorts per SLO.

### 22.2. Slow Without Packet Loss Can Still Be Queueing

Bufferbloat: deep queues hold packets, inflating RTT/tail latency near congestion without necessarily dropping packets immediately. Throughput stays high, yet interactive applications lag. Check RTT **at idle and under load**, queue depth, latency distribution, and qdisc/shaper counters. Never conclude "no congestion" solely because retransmissions are low.

## 23. Ten-Step Diagnostic Workflow

### Step 1 — Define the Symptom with Application Metrics

Replace "the network is slow" with: "From worker `10.20.4.18`, uploading a 128 MiB object completed in 42 seconds, previously 12 seconds; TLS/HTTP 2xx and checksum valid; started after VPN egress change."

Record run count, timestamps, SLA/SLO, client, target, protocol, direction, and controls.

### Step 2 — Record Capacity Expectations for the Exact Path

Check NIC speed/duplex, Wi-Fi AP PHY/radio conditions, WAN CIR/EIR, VPN/proxy rate limits, cloud instance allowance, and routing path. **Never assume NIC speed equals end-to-end capacity**.

### Step 3 — Normalize Bytes, Bits, and Time Windows

Convert file bytes/time into decimal Mbit/s and MiB/s. Record size from manifest, useful bytes received, total time, and body-phase time if available. Do not mix MB with MiB or TX+RX with one direction.

### Step 4 — Verify Source/Route/Destination

Identify DNS answer, IPv4/IPv6, route, VPN, NAT egress, proxy, and backend/CDN edge. If the app goes through a proxy, direct `iperf3` may not traverse the same path.

### Step 5 — Measure Load and Counters at Relevant Points

Collect interface rate/pkt/drop/error deltas, qdisc queue/policer, RTT, and CPU/disk in the same test window. Note background flows that may generate cross traffic.

### Step 6 — Run Controlled TCP Network Transport Tests

With an authorized test server, run single-stream `iperf3` in each direction, adding streams only when a hypothesis requires it; record sender/receiver/RTT/retransmits. Cap load and do not treat port 5201 numbers as HTTPS SLOs.

### Step 7 — Measure Application Goodput with Realistic Loads

Use an appropriately sized test object, actual HTTPS/TLS/proxy path, auth, HTTP version, source, and request ID. Verify status code, complete body, byte count, and receiver SHA-256. If incomplete, log the error and partially transferred bytes rather than claiming "validated goodput" from partial data.

### Step 8 — Differentiate Hypotheses with Controlled Comparisons

Compare:

- Single flow vs. multiple flows.
- App to disk vs. null sink in lab.
- Upload vs. download.
- Client Wi-Fi vs. Ethernet (per policy).
- Through proxy vs. direct **only when direct is permitted**.
- HTTP/1.1 vs. HTTP/2 and HTTP/3 if used in production.
- Before/after peak hours, idle vs. loaded.
- Exact CDN edge/backend rather than a hostname that may rotate IPs.

Change **only one primary variable per run**, avoiding simultaneous changes.

### Step 9 — Analyze Packets/Logs at Boundaries

When suspecting retransmissions/PMTU/queueing, capture bounded packet headers on both sides of the suspected drop point and correlate NAT/proxy tuples. When suspecting the backend, use tracing/queue/storage metrics. Do not enable full TLS payload capture just to infer application rates.

### Step 10 — Conclude and Verify Post-Fix

Document the **proven** bottleneck, uneliminated hypotheses, owner, and controlled remediation. After an approved change, re-measure link/per-flow/app goodput, error rate, and latency/SLO without regressing other workloads.

## 24. Case A — 1 Gbit/s Link Yet ~940 Mbit/s TCP Goodput

### Symptom

A network engineer tests a 1 Gbit/s full-duplex Ethernet NIC; `iperf3` TCP receiver stays steady around 930–945 Mbit/s with no significant packet loss. Someone calls this "6–7% bandwidth loss".

### Analysis

Ethernet framing/preamble/IFG, IPv4/TCP headers, ACKs, TCP options, and application/socket overhead keep payload rate below the PHY rate. Under the 1460 TCP data / 1538 on-wire byte-times model, the ideal upper bound is already ~949 Mbit/s **before accounting for other real-world overheads**.

### Conclusion

There is insufficient evidence to call the link faulty merely because `iperf3` is under 1000 Mbit/s. Inspect receiver metrics, flow count, errors/retransmissions, CPU, and test path; compare expectations against the model rather than demanding "100% of 1 Gbit/s in TCP payload".

## 25. Case B — 1 Gbit/s Port Yet Only 100 Mbit/s WAN Provisioned

### Context

The WAN Ethernet gateway negotiates at 1 Gbit/s, yet the ISP/CIR is only 100 Mbit/s. Both internet upload and download hit a policy cap around 95 Mbit/s.

### Hypothetical Evidence

```text
ethtool wan0: Speed: 1000Mb/s, Duplex: Full
Provider CIR: 100Mb/s
Gateway shaper: 100Mb/s
iperf3 receiver: 94Mb/s
HTTPS large file: 87Mb/s of unique file data
```

### Conclusion

The 1G PHY link and 100M WAN policy are **two different capacity layers**. These numbers are reasonable if overhead/retries are normal. Do not tweak TCP MSS/MTU trying to reach 1G; increasing capacity requires the owner/provider to change the service tier and design.

## 26. Case C — Complete File Transfer Yet Bandwidth Consumed by Retransmissions

### Symptom

Over 30 seconds, the application successfully receives a 100 MiB object, yet packet capture at the gateway shows heavy retransmitted segments and the router TX rate is far higher than application goodput.

### Analysis

Accurate delivery may require resending lost data; bytes on the wire can exceed unique bytes. With 100 MB unique + 20 MB retransmissions + 10 MB headers/overhead, the useful ratio is ~76.9% over the **same measurement sample**.

### Test

Correlate TCP retransmission events with qdisc/NIC drops, RTT/loss, ECMP, policers, PMTU, and two-sided captures. Do not rely on TX bytes alone to assume the app received everything. After remediation, **both goodput and retransmit ratio improving** provides convincing evidence.

## 27. Case D — Single TCP Stream 90M, Four Streams 350M

### Symptom

`iperf3 -P 1` receiver ~90 Mbit/s, `-P 4` aggregate ~350 Mbit/s. 1 Gbit/s NIC, ~80 ms RTT.

### Hypothesis

A single flow may be constrained by cwnd/window, RTT, pacing, per-flow policer, or congestion control; multiple flows can leverage multiple windows and ECMP paths.

### Test

Inspect `ss -ti` for the same socket, rtt/cwnd/window, TCP retransmits, queues, and per-flow policies. Compare with the real app if it uses only one HTTP/2 connection. **Do not declare a fix by enabling 16 streams** if the app does not fit that model or causes unfairness.

## 28. Case E — Wi-Fi Shows 866M PHY Yet File Goodput Is 220M

### Context

A laptop connected over 802.11ac Wi-Fi displays an 866 Mbit/s PHY link rate. HTTPS object download with verified hash achieves ~220 Mbit/s; wired Ethernet on the same AP backhaul reaches ~850 Mbit/s.

### Analysis

Wi-Fi PHY rate does not equal TCP payload capacity. Airtime contention, RSSI/SNR, MAC retransmissions, co-channel interference, channel width, band, AP load, and Wi-Fi half-duplex shared medium all reduce throughput. Compare location, AP, backhaul, channel utilization, and client metrics.

### Conclusion

866 vs. 220 alone is insufficient proof of a faulty Wi-Fi card. Evaluate against a baseline under the same radio conditions, telemetry, and SLO needs; never treat PHY rate as a goodput guarantee.

## 29. Case F — GET 100 MiB via CDN Cache Very Fast, Origin WAN Nearly Idle

### Evidence

Client receives the exact 100 MiB file in 2 seconds from an edge cache; origin server WAN counters rise minimally due to cache hit.

### Analysis

Client app file goodput is about 419.43 Mbit/s. The origin did not transmit 100 MiB during that session. The two numbers do not conflict because they have **different data emission points**. Measuring the origin path requires confirming a cache miss via an authorized mechanism without busting production cache.

### Conclusion

High client goodput **does not prove** the origin network can deliver the same throughput. Tie every result to its edge, cache status, route, and source.

## 30. Case G — 100 MiB Logical File Yet Only 10 MiB Transferred Due to Compression

### Data

Application downloads 100 MiB of JSON after decompression; HTTP `Content-Encoding: gzip` yields a 10 MiB representation transferred over the network in 4 seconds.

### Analysis

Logical goodput ≈ 209.72 Mbit/s, compressed-body transfer ≈ 20.97 Mbit/s, and on-wire rate includes additional overhead. If a dashboard reports 21 Mbit/s while the app reports "209 Mbit/s", they reflect different representations, **not necessarily an error**.

### Verification

Record Content-Encoding, original logical bytes, compressed transfer bytes, endpoint digest, and compression/decompression CPU. Never divide decompressed size by wire size and call it "1000% link efficiency".

## 31. Case H — Small Request Has High Latency Despite Good Bandwidth Test

### Data

`iperf3` reaches 800 Mbit/s, yet a 1 KiB health API call has P95 latency of 700 ms. Curl phase timing shows TTFB around 650 ms, with fast connect/TLS.

### Analysis

The app is delayed primarily before the first byte: backend queue, DB, downstream service, proxy upstream stall, or policy. Good bulk throughput does not test transaction latency. Use request tracing, server queue/CPU/DB latency, and proxy logs.

### Conclusion

Do not upgrade WAN bandwidth if evidence shows the delay sits in **server processing/TTFB**, unless the backend queue actually involves a network dependency.

## 32. Case I — File Download Fast When Skipping Disk Write in Test

### Symptom

With the same client/endpoint, curl download to a file achieves only 80 MiB/s, while downloading to a null sink achieves 110 MiB/s. The file still matches SHA-256 when fully written.

### Hypothesis

Disk throughput/fsync/antivirus/EDR or the application write path may limit the rate. However, cache hits, TCP reuse, proxy buffering, or different start times can also create the difference.

### Test

Compare object version/size/headers, source/edge, load, destination filesystem metrics, CPU, and curl timings across multiple runs. If disk I/O hits its limit during the slowdown, there is basis to conclude storage-bound; do not blame packet loss if counters do not support it.

## 33. Case J — 200M Upload vs. 50M Download on Asymmetric Link

### Data

Provisioned WAN upstream/downstream is asymmetric or a network policy shapes only server→client at 50 Mbit/s. Normal `iperf3` hits 190M, while `iperf3 -R` achieves only 48M.

### Conclusion

The two tests measure **two different data directions**. Inspect per-direction shapers/policers and locations rather than claiming "one iperf3 run measured the network at 190M". If the contract specifies 50M download, that result may be working as designed.

## 34. Case K — VPN Encryption CPU Hits Limit Before Ethernet

### Data

Both ends have 10 Gbit/s NICs, yet VPN flow throughput plateaus around 600 Mbit/s as a crypto worker core saturates; a direct lab test on an unencrypted path achieves much higher.

### Analysis

PHY capacity is not the capacity of a tunnel processed by CPU/crypto hardware. Check per-core CPU, softirq, drops, offload/accelerator usage, tunnel/concurrent flow counts, and security policy. Never disable encryption just to gain throughput as an unapproved remediation.

### Conclusion

The bottleneck may be VPN processing capacity; the owner should evaluate verified capacity scaling/tuning rather than assuming 10G NICs guarantee 10G VPN goodput.

## 35. Case L — High TCP Throughput Yet HTTP 200 File Missing Bytes

### Evidence

`iperf3` reports 800 Mbit/s receiver rate; HTTP GET returns 200, yet the client receives 99 MiB instead of the 100 MiB object or fails SHA-256.

### Analysis

This is an **integrity FAIL**, regardless of high network test throughput. Check curl exit code, Content-Length/Range/chunked termination, proxy logs, app/storage, retransmissions, and source file version.

### Conclusion

Do not report "100 MiB successful goodput" if the client received an incomplete or corrupted body. You may report **partial bytes received**, kept separate from useful validated object bytes.

## 36. Case M — 5-Minute Average Dashboard Hides 1-Second Congestion

### Observation

Grafana shows 20% average WAN utilization, yet users report P99 API latency spikes during every batch run. 100 ms router telemetry shows the outbound queue filling for 1–2 seconds, with RTT spikes and some drops.

### Analysis

An 800 Mbit/s burst for 1 second followed by 9 seconds idle averages only 80 Mbit/s over a 10-second window; a 5-minute window looks even lower. A low average does not prove zero congestion.

### Conclusion

Inspect metric resolution, queue stats, rate limiting, and workload burst scheduling. If a shaper/queue drives high P99, work with the QoS/capacity owner instead of dismissing it from a 20% average.

## 37. Case N — HTTP/3 Slower Than HTTP/2 on Same URL

### Data

HTTP/2 over TCP/443 achieves 120 Mbit/s validated; strict HTTP/3 over UDP/443 achieves 20 Mbit/s for the same object, with high QUIC PTO/loss. A simple UDP test also shows policer drops.

### Analysis

UDP/QUIC traverses different protocols/policies, PMTU/conntrack, and congestion/paths than TCP; you cannot say "link capacity is only 20M" when the TCP path runs faster. Inspect qlog, UDP captures, gateway policies, packet sizes/PTB, and server H3 support.

### Conclusion

The diagnosis is a **per-protocol throughput difference**, not an automatic physical fault or "HTTP/3 is always slow". If policy restricts UDP/443, confirm approved fallback behavior.

## 38. Case O — Single-Request Goodput Low Due to Retries

### Observation

An HTTP GET client downloads a 100 MiB file and eventually gets a valid SHA-256 after 12 seconds, yet the app had to retry a 20 MiB Range three times. Average NIC throughput rises while end-to-end file goodput stays low.

### Analysis

**Unique file** goodput = 100 MiB / 12 s; wire bytes include repeated range requests, TLS/TCP overhead, and potentially duplicated bodies. Do not sum retries into 160 MiB of "useful" data. Record retry count, HTTP 206 Content-Range, transport retransmits (distinct from HTTP-level retries), and server/proxy logs.

### Conclusion

High interface throughput can coexist with low app efficiency; separate TCP retransmissions from HTTP-level repeated bytes.

## 39. Case P — 1,000 Requests/s with Low Total Bandwidth Yet High CPU

### Data

An API handles 1,000 req/s with 512-byte average bodies, yielding only ~4.096 Mbit/s of calculated response body, yet TLS/business logic CPU is near saturation and P99 rises.

### Analysis

Per-request overhead, TLS handshakes (if reuse is missing), JSON parsing, auth, DB queries, and logging can make a system CPU-bound well before link capacity is exhausted. Do not use 4 Mbit/s to assume the server is idle.

### Conclusion

For small-request APIs, **requests/s, latency, error rate, and CPU per request** are usually more practical metrics than a single Mbps number.

## 40. Controlled Experiment Matrix

| Question | Appropriate Test | Result Supporting Hypothesis | Notes |
|---|---|---|---|
| NIC negotiated low? | `ethtool`/switch port | Actual speed 100M instead of 1G | Verify exact interface, duplex |
| WAN shaped? | Policy/CIR logs + flow test | Plateau near configured cap | Port/protocol may be classified differently |
| RTT/window limiting one flow? | iperf3 single vs. multistream, `ss -ti` | BDP/cwnd explains rate | Multistream is not a remediation |
| Packet loss lowering goodput? | Retransmits + two-point capture | Loss/recovery correlates | Check offload/capture drops |
| Wi-Fi path limiting? | Wired baseline, radio metrics | High airtime/retries on Wi-Fi | Same client, same server |
| Proxy/app limiting? | Real curl vs. transport test, proxy logs | TCP good, HTTP body stalls | Document path/port differences |
| Disk bottleneck? | Download to file vs. test sink, disk metrics | Speed gap aligns with disk saturation | Cache/OS buffering differs |
| Compression skewing ratio? | Content-Encoding + byte counters | Wire bytes lower than logical bytes | Do not mix representations |
| Cache altering data path? | Cache status/edge logs | Origin transmits no body in window | Controlled cache policy |
| One network direction bad? | iperf3 normal/-R, HTTP PUT/GET | Upload/download results diverge | Check shaper/path asymmetry |
| Microburst hidden by average? | High-res queue/RTT/counters | Short peaks, drops, and P99 rise | Avoid misusing averages |
| HTTP/3 differs from HTTP/2? | Strict H3 vs. H2, qlog/UDP policy | Separate H3 loss/PMTU issue | Do not bypass policy |

**A single test rarely proves root cause**; combine at least one network metric and one application metric at the exact time window.

## 41. Multi-Layer Results Recording Template

| Attribute | Example Value |
|---|---|
| Source | client-17, `10.20.4.18`, VPN on |
| Target | `download.test.example → 203.0.113.50:443` |
| Measurement window | 2026-12-08T10:00:00+07:00 to 10:02:00+07:00 |
| Link capacity source NIC | 1 Gbit/s full-duplex |
| WAN policy | 500 Mbit/s egress CIR |
| TCP iperf3 C→S receiver | 420 Mbit/s, single stream, 15 s |
| TCP iperf3 S→C receiver | 410 Mbit/s, single stream, 15 s |
| HTTPS/HTTP2 GET unique object | 128 MiB validated by SHA-256 |
| GET end-to-end elapsed | 3.2 s |
| Calculated file goodput | ≈ 335.54 Mbit/s |
| Interface TX/RX counters | Captured separately with exact interval |
| Retransmissions/RTT | Compare baseline and deltas |
| Security | TLS verification enabled; production proxy path unchanged |
| Assessment | HTTP validated goodput below synthetic TCP; investigate overhead/app/route |
| Limitation | One client/one edge; not SLO proof for all workloads |

GET calculation:

\[
\frac{128\times2^{20}\times8}{3.2}
=335{,}544{,}320\ \mathrm{bit/s}
\approx335.54\ \mathrm{Mbit/s}
\]

All values are purely hypothetical. Do not assume the 84.46 Mbit/s gap between 420M `iperf3` and 335M HTTPS is **definitely** due to TLS: different ports, proxies, backends, time windows, or data paths can all contribute.

## 42. Self-Practice Exercises with Answers

### Exercise 1 — If a NIC is 1 Gbit/s, is the maximum file speed 1 GB/s?

**Prompt:** An Ethernet card negotiates 1 Gbit/s. A colleague claims maximum file copy speed is 1 GB/s.

**Answer:** Unit error. 1 Gbit/s = 125 MB/s ≈ 119.21 MiB/s **before overhead**, not 1 GB/s. Actual app goodput also depends on headers, protocols, RTT, loss, and endpoint bottlenecks.

### Exercise 2 — Downloading 1 GiB in 16 seconds equals how many Mbit/s?

**Answer:** \(2^{30}\times8/16 = 536{,}870{,}912\) bit/s ≈ **536.87 Mbit/s**, equal to **64 MiB/s**. Only call it validated file goodput if bytes are complete and checksum matches.

### Exercise 3 — Calculating utilization and useful ratio

**Prompt:** 1 Gbit/s link, 650 Mbit/s on-wire, and 500 Mbit/s validated file goodput in the same direction/window.

**Answer:** Utilization 65%; goodput/wire = \(500/650\approx76.9\%\); goodput/capacity = 50%. Do not treat 65% as the useful data ratio.

### Exercise 4 — Is a 1 Gbit/s link with 940 Mbit/s iperf3 receiver faulty?

**Answer:** Insufficient basis. Ethernet/IP/TCP headers, FCS/preamble/IFG, ACKs/options keep app data rate below PHY. Under the 1460/1538 model, the ideal upper bound is ~949 Mbit/s before other overheads; inspect errors/retransmits/CPU and test context.

### Exercise 5 — Why is 1460/1538 an approximate ratio?

**Answer:** It assumes Ethernet without VLAN, minimal IPv4/TCP headers, and full 1500 MTU IP packets; 1538 includes preamble/SFD, Ethernet header/FCS, and IFG byte-times. TCP options, VLANs, ACKs, loss, tunnels, and offload change real-world figures.

### Exercise 6 — WAN NIC shows 1G, ISP sells 100M

**Answer:** Physical NIC rate of 1 Gbit/s does not reflect WAN committed rate. If the shaper/ISP CIR is 100 Mbit/s, ~90–95 Mbit/s flow throughput may be as designed. Verify service contract, policer, and route.

### Exercise 7 — Single flow 80M, eight flows 500M

**Answer:** Suspect RTT/cwnd/receive window/per-flow shaping, congestion control, or ECMP. Check `ss -ti`, RTT, retransmits, and policy; multistream is a controlled comparison, not proof a single-connection app will hit 500M.

### Exercise 8 — Link TX 900M yet app receives only 300M

**Answer:** Cross traffic, retransmissions, overhead, proxies, or differing intervals/scopes may be involved. NIC TX alone does not tell how many bytes belong to the app. Obtain per-flow and validated recipient byte counts over the same window.

### Exercise 9 — 1 KiB HTTP response takes 40 ms; is the network only 0.2M?

**Answer:** \(1024\times8/0.04 = 204{,}800\) bit/s = 0.2048 Mbit/s **as a small-transaction average**, not the link's maximum throughput. Latency/TTFB dominates; use request timing and requests/s.

### Exercise 10 — 100 MiB decompressed from 10 MiB transferred in 4 seconds

**Answer:** Logical goodput is ~209.72 Mbit/s; compressed transfer payload rate is 20.97 Mbit/s. The two figures do not conflict because they are different representations. Record Content-Encoding and network bytes.

### Exercise 11 — 100 MiB file missing 1 MiB, curl still received HTTP 200

**Answer:** Do not report "100 MiB successful goodput". Check curl exit code, actual size, Content-Length/Range, expected SHA-256, and server/proxy logs. HTTP status alone does not confirm a complete body.

### Exercise 12 — Are 20 MB of TCP retransmissions equal to 20 MB of new useful data?

**Answer:** No. Those are resent bytes that can raise wire utilization without adding unique delivered bytes. To calculate useful ratio, use the same window, same flow, and properly scoped overhead; do not arbitrarily add counters from different layers.

### Exercise 13 — BDP for 1 Gbit/s and 80 ms RTT?

**Answer:** \(1{,}000{,}000{,}000\times0.08/8 = 10{,}000{,}000\) bytes = 10 MB. That is the approximate in-flight data needed to fill the pipe under ideal assumptions; it is not a hardcoded buffer size for every socket.

### Exercise 14 — Inflight window 1 MB, RTT 80 ms

**Answer:** Approximate upper bound \(1{,}000{,}000\times8/0.08 = 100\) Mbit/s if the window is the limit. TCP autotuning, ACKs, cwnd, loss, and protocol can make actual throughput differ.

### Exercise 15 — Upload 200M, download 50M

**Answer:** The two directions may have different WAN allowances/shaping or asymmetric routing. Compare `iperf3` normal/-R, HTTP PUT/GET, gateway policies, NAT/proxies, and source/dest. Do not infer from a 200M result that both directions reach 200M.

### Exercise 16 — A 100 MiB GET request served from CDN cache

**Answer:** The client can achieve high goodput while the origin WAN transfers very few bytes. Identify cache hit/miss, edge, and origin path when comparing counters; do not treat low origin TX bytes as packet loss.

### Exercise 17 — TLS/HTTP2 slow yet iperf3 TCP port 5201 fast

**Answer:** `iperf3` does not by default pass through the same proxy/TLS/HTTP/backend, and QoS by port may differ. Inspect curl timings, proxy logs, CPU/disk, HTTP flow control, and route; that is not enough to declare the network healthy for the real app.

### Exercise 18 — Is `speed_download` in curl reported in Mbit/s?

**Answer:** Curl typically reports download speed in **bytes/s** for this variable, not Mbit/s; to convert to Mbit/s, calculate bytes/s × 8 / 1,000,000. Note curl version/measurement semantics and distinguish body bytes from on-wire bytes.

### Exercise 19 — TCP RX bytes and file SHA-256

**Answer:** TCP/socket bytes measured at transport do not prove the file was durably saved or unaltered by the app. Require expected/received bytes and an independent digest, or a receipt per business contract.

### Exercise 20 — Poor P99 latency yet 20% average utilization

**Answer:** Microbursts/queueing or backend stalls may occur. Inspect dashboard granularity, 100ms/1s queue drops, RTT under load, and tracing. Never assume a 20% average means "the network cannot be congested".

### Exercise 21 — Wi-Fi PHY 866M yet TCP data ~250M

**Answer:** PHY rate is not app goodput. Check Wi-Fi airtime, SNR, channel utilization, MAC retransmissions, AP backhaul, and a baseline in the same radio environment. A figure below PHY does not prove a fault.

### Exercise 22 — Data transferred successfully yet p95 fails target

**Answer:** **Functionality/integrity PASS**, yet **performance SLO FAIL** if latency/throughput misses target. Report both dimensions separately and investigate congestion/queueing/server/proxy instead of closing the incident on checksum alone.

### Exercise 23 — Can a 1G full-duplex Ethernet port do TX=900M and RX=900M simultaneously?

**Answer:** Yes, under appropriate conditions since the two directions are independent. Do not sum to 1.8 Gbit/s and claim it exceeds 1G single-direction capacity. Measure and report TX/RX separately.

### Exercise 24 — 4 GiB received completely in 80 seconds

**Answer:**

\[
G=\frac{4\times2^{30}\times8}{80}
=429{,}496{,}729.6\ \text{bit/s}
\approx429.50\ \text{Mbit/s}
\]

If the file is verified complete and 80 seconds spans start→finish, that is the end-to-end validated file goodput.

### Exercise 25 — To measure capacity, should you run a full-speed load test on production immediately?

**Answer:** No. Link-saturating tests can breach SLOs, drop traffic, and impact others. Obtain approval, use lab endpoints/low-load windows, cap bandwidth/time/streams, coordinate with owners, and correlate telemetry. Even a bounded normal app test may suffice to refute a hypothesis.

## 43. Rules for Presenting Results and Scope Boundaries

A strong report uses complete statements, for example:

> "From client-vpn-17 (10.20.4.18) over the authorized tunnel to 203.0.113.50, a single-stream TCP `iperf3` test on port 5201 in the client→server direction over 15 seconds achieved 420 Mbit/s receiver. In the same window, downloading a 128 MiB HTTPS/HTTP2 object with a matching SHA-256 yielded 335.54 Mbit/s end-to-end file goodput. Physical NIC negotiated at 1 Gbit/s; WAN CIR is 500 Mbit/s. There is no proof yet that the 84.46 Mbit/s difference is caused by TLS because the two tests differ in protocol and timing."

That description specifies:

- Which layer each metric represents.
- Source/destination/direction.
- Units and time window.
- Whether bytes are unique/verified.
- Conclusion boundaries and remaining hypotheses.

### 43.1. Phrasing to Avoid

Never say "The network is 1G so the app must hit 1G", "TCP is slow so it must be MTU", "The file got HTTP 200 so it arrived completely", "iperf3 is good so the proxy has no bug", or "High throughput means good latency". These are inferences beyond the evidence.

### 43.2. Do Not Finalize Conclusions from a Single Test

One test might run near capacity while users still hit P99 failures during peak hours. Examine time distributions, cohorts/edges/paths, session reuse, concurrent load, and sufficient sample counts. When concluding, state the **tested scope** rather than generalizing from one client to all users.

## 44. Pre-Conclusion Checklist for Network Performance

- [ ] Clearly identified the link/capacity referenced: PHY, WAN CIR, shaper, cloud allowance, or path bottleneck.
- [ ] Separated TX/RX, full-duplex/Wi-Fi, avoiding summing bidirectional rates into single-direction capacity.
- [ ] Normalized Mbps, MB/s, MiB/s, GiB, bytes, and durations.
- [ ] Recorded measurement layer: L1/L2/IP/TCP/TLS/HTTP/file/business data.
- [ ] Recorded time window, aggregation step, peak/average, and timezone.
- [ ] Obtained unique bytes confirmed by client/server; hash/receipt where required.
- [ ] Excluded TCP retransmissions, HTTP retries, or Range overlaps from new useful bytes.
- [ ] Documented representation/edge/actual bytes if gzip/br/cache/HTTP 206 is present.
- [ ] Identified route, DNS, NAT, VPN, proxy, source identity, and actual test destination.
- [ ] Compared application tests with synthetic `iperf3` without assuming identical paths.
- [ ] Measured upload and download independently if symptoms involve both directions.
- [ ] Considered single-stream vs. multistream and similarity to the real application.
- [ ] Collected RTT, cwnd/receive window, retransmits, and NIC/queue stats when transport is suspected.
- [ ] Checked CPU, disk, TLS crypto, proxy buffering, and server queues.
- [ ] For Wi-Fi, avoided confusing PHY data rate with TCP/HTTP goodput; checked airtime/MAC retries.
- [ ] For HTTP/2/gRPC/HTTP/3, verified protocol, stream completion, and actual status.
- [ ] Inspected latency/TTFB/P95/P99, error rate, and SLOs alongside bulk throughput.
- [ ] Used multiple controlled runs, recording sample counts and inference limits.
- [ ] Avoided harmful load tests or changing MTU/firewall/QoS/TCP buffers by guesswork.
- [ ] Conclusions include evidence, owner, scope, remaining risks, and post-fix verification criteria.

**Conclusion:** **Link capacity** describes transmission capability at a defined hop/layer; **throughput** measures bytes/packets actually passing a point over time; and **application goodput** measures **unique, useful data completely received** per the application contract. The three quantities are not interchangeable, and differences between them do not automatically prove an incident. Normalize bits/bytes and measurement windows, account for overhead, packet loss/retries, compression/caching, RTT/windows, policy shaping, and resource constraints. Then measure both network and application within the exact DNS, routing, TCP, TLS, and HTTP/proxy context, correlating metrics by flow/request. This is how to distinguish real bottlenecks from definitional mismatches and perform evidence-based performance troubleshooting in the spirit of the `NETWORK_TROUBLESHOOTING` module.
