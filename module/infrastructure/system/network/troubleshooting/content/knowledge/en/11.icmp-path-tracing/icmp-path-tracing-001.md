# Using ICMP to Check Reachability and Measure RTT

A user reports that "the API is very slow." On the application host, `ping` to the destination address replies in 8 ms, yet some HTTPS requests take more than 5 seconds. Another user sees `ping` time out completely while web access still succeeds. These two results **do not contradict each other**: ICMP provides one view into packet exchange reachability and round-trip latency; the actual application also depends on DNS, IP, routing, TCP, TLS, HTTP, proxies, and backend services.

This lesson belongs to the **ICMP and Path** chapter of `NETWORK_TROUBLESHOOTING`. The goal is to use **ICMP Echo Request/Echo Reply**, ICMP error messages, and **Round-Trip Time (RTT)** measurements to gather evidence, assess packet loss and latency jitter, isolate the problematic hop, and know when to move on to packet capture, routing, TCP, or application logs. Never change firewall rules or routing based on guesswork just because a single ping fails.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain ICMP Echo, RTT, packet sequence numbers, TTL/Hop Limit, packet loss, and the meaning of unreachable/time exceeded messages.
- Use `ping` on Linux and Windows to probe a target by IP or hostname, select the right IPv4/IPv6 address family, and limit the number of probes sent.
- Calculate packet loss percentage, min/avg/max, and identify latency spikes; understand the difference between measured RTT and one-way delay.
- Distinguish "no Echo Reply" from "host down," and ICMP filtering/rate-limiting from TCP/TLS/HTTP errors.
- Combine measurements from multiple vantage points, routes, and packet captures to pinpoint the boundary where packets are no longer observed.
- Write an incident report containing source/destination, timestamp, sample count, protocol, metrics, and the confidence level of the conclusion.

## 2. What Is ICMP and How Does It Relate to Ping?

**Internet Control Message Protocol (ICMP)** carries control and diagnostic messages in an IP network. It is neither TCP nor UDP and does not carry service ports such as `443`. The `ping` tool typically sends an **ICMP Echo Request**, expecting an **ICMP Echo Reply** from the destination. ICMP also defines **Destination Unreachable**, **Time Exceeded**, and messages that support path discovery.

| Scenario | ICMPv4 | ICMPv6 | Interpretation |
| --- | --- | --- | --- |
| Ping probes and receives a response | Echo Request **type 8**, Echo Reply **type 0** | Echo Request **type 128**, Echo Reply **type 129** | The reply correlates to the request via identifier/sequence and matching payload |
| Destination/hop unreachable | Destination Unreachable **type 3** | Destination Unreachable **type 1** | The `code` value and the address of the device sending the error determine the specific cause |
| TTL/Hop Limit expired | Time Exceeded **type 11** | Time Exceeded **type 3** | May come from an intermediate router when the hop limit decrements to 0 |
| Packet too large for the path | IPv4 Destination Unreachable, `fragmentation needed` (type 3/code 4) | Packet Too Big **type 2** | Essential information for Path MTU Discovery if delivered properly |

In IPv6, **ICMPv6** also participates in core mechanisms such as Neighbor Discovery (Router Solicitation/Advertisement, Neighbor Solicitation/Advertisement). Therefore, "blocking all ICMPv6 for security" can break critical network functionality. Security policies should be based on **message type, source, and context**, rather than disabling ICMP altogether.

### A Trip of an Echo Request

~~~mermaid
sequenceDiagram
    participant C as Source Host 10.30.1.25
    participant R as Gateway / Router
    participant S as Destination Host 10.60.2.15
    C->>R: ICMP Echo Request (id, seq, payload)
    R->>S: Forward IP packet per route
    S-->>R: ICMP Echo Reply (id, seq, payload)
    R-->>C: Echo Reply along return path
    Note over C: RTT measured from sending Request to receiving Reply
~~~

If no Echo Reply is received, several possibilities exist: the Request never left the source host; it was lost on a link/router; a firewall blocked the Request; the destination host did not reply; the Reply was blocked on the return path; packets were rate-limited; or the measurement tool/local processing stack itself encountered an issue. Because **both directions are required**, a timeout alone cannot tell whether packet loss occurred on the forward path or the return path.

## 3. Distinguishing Three Questions: Reachable, Fast, or Usable by the Application?

| Question | Typical Measurement | Maximum Conclusion on Success | Not Yet Proven |
| --- | --- | --- | --- |
| Does the destination host answer ICMP Echo? | `ping -c 5 10.60.2.15` | Echo packets exchanged round-trip successfully at the time of measurement | TCP/443, TLS, HTTP, DNS hostname, or all application traffic |
| Which route does the router/host select? | `ip route get 10.60.2.15` or Windows route diagnostics | Which source IP, interface, and next hop the source host intends to use | That forward/return paths actually work and the destination replies |
| Can a TCP connection be opened? | `Test-NetConnection -Port 443` or an appropriate TCP client | TCP handshake to the tested IP/port succeeded | TLS certificate, HTTP request, backend |
| Does HTTPS process requests? | `curl -v https://hostname/health` | Observed DNS/TCP/TLS/HTTP for that specific test | That other applications share the same network namespace, proxy, auth, and path |

**A successful ping** is a useful indication that the destination host (or an entity replying on its behalf) answered Echo, but **does not mean "the service is healthy."** **A failed ping** means "no Echo Reply was observed" under the test conditions, **not that the host or API is down**.

For example, a firewall may allow TCP/443 while blocking ICMP Echo; HTTPS can work even if every ping times out. Conversely, ICMP may reply in 2 ms, yet if the API process is not listening on port 443, TCP will be refused or time out.

## 4. Designing a Meaningful Test

Before running commands, gather the **context of the failing session**:

1. **Actual source:** hostname/machine, container or VM, network namespace, interface, source IP; is a VPN or proxy enabled?
2. **Actual destination:** URL/hostname, specific IP, IPv4 or IPv6, service port/protocol; does DNS return multiple A/AAAA records?
3. **Scope:** a single user or everyone; one site/VLAN or multiple locations; a single backend IP or every IP in the pool?
4. **Timing:** timestamp with timezone, duration, continuous or intermittent; are device clocks synchronized?
5. **Measurement goal:** are you proving loopback, same subnet, gateway, a multi-hop destination, or measuring an API?

Testing from an admin laptop may use a different DNS server, source IP, route/VPN, or firewall path than the application host. If a process runs inside a container, `127.0.0.1` and routes inside the container often differ from the host. Place the test **at the actual source** before expanding to routers and servers.

### Choosing IP or Hostname?

| Target passed to ping | What is included in the test | Inference risk |
| --- | --- | --- |
| Literal IP such as `10.60.2.15` | No DNS lookup required for the target name | Does not prove the application's hostname resolves correctly |
| Hostname such as `api.example.test` | Includes name resolution before Echo | DNS may pick a different IP each time; name may have both A/AAAA |
| `127.0.0.1` or `::1` | Loopback **within the same network namespace** | Does not traverse NIC, gateway, or Internet |
| `fe80::...` IPv6 link-local | Meaningful only on the specified link/interface | Cannot be routed normally across routers to another link |

For domains with multiple addresses, record **the IP that ping actually used** and compare it with the IP of the application connection. On Linux, you can inspect `getent ahosts` (if the application uses the system resolver); on Windows, use `Resolve-DnsName`. When comparing IPv4/IPv6, force each address family separately rather than conflating two tests.

## 5. Practicing Ping on Linux

The following commands **do not change network configuration**; they only generate a small number of ICMP Echo packets. The address `10.60.2.15` is assumed to belong to a lab network or service you are authorized to test.

~~~bash
# Five Echo Requests to an internal IP (same/different subnet depending on topology)
ping -c 5 10.60.2.15

# Twenty packets, spaced one second apart; wait up to 2 seconds per Reply
ping -c 20 -i 1 -W 2 10.60.2.15

# Force IPv4 or IPv6 when using a hostname with multiple records
ping -4 -c 5 api.example.test
ping -6 -c 5 api.example.test

# Check loopback without leaving through the network card
ping -c 3 127.0.0.1
ping -6 -c 3 ::1
~~~

| Linux Parameter (common iputils) | Meaning | Notes |
| --- | --- | --- |
| `-c 20` | Send a fixed number of Requests, then exit | Do not leave `ping` running indefinitely in production |
| `-i 1` | Interval of roughly 1 second between sends | Do not set too small unnecessarily; rate limits can skew results |
| `-W 2` | Time to wait for a Reply per the ping version's mechanism, in seconds | Do not confuse with Windows `-w`, which is in milliseconds |
| `-4` / `-6` | Select IPv4 or IPv6 | Requires an appropriate address/route and corresponding DNS record |
| `-I eth0` | Specify source interface or address as supported by the `ping` build | Verify actual interface/IP, privileges, and policy routing; check real source when needed |
| `-s 56` | Default **ICMP payload** size, typically 56 bytes | Excludes ICMP and IP headers; relevant when testing MTU |

An **illustrative** Linux output:

~~~text
$ ping -c 5 10.60.2.15
PING 10.60.2.15 (10.60.2.15) 56(84) bytes of data.
64 bytes from 10.60.2.15: icmp_seq=1 ttl=61 time=11.2 ms
64 bytes from 10.60.2.15: icmp_seq=2 ttl=61 time=12.0 ms
64 bytes from 10.60.2.15: icmp_seq=3 ttl=61 time=13.1 ms
64 bytes from 10.60.2.15: icmp_seq=5 ttl=61 time=80.3 ms

--- 10.60.2.15 ping statistics ---
5 packets transmitted, 4 received, 20% packet loss
~~~

In this example, there is no Echo Reply corresponding to `icmp_seq=4`. The value `time=80.3 ms` on the fifth packet is higher than the rest; determine whether this is an outlier or a recurring trend. `ttl=61` is the **remaining TTL on the Echo Reply when it arrives at the source**, not directly "it traversed 61 hops." Estimating hop count from TTL requires knowing the destination system's initial TTL, which is not always known with certainty.

**Do not assume "one line of output = one application packet."** Ping is an ICMP Echo with its own payload size, interval, and handling; it may be prioritized or deprioritized differently from TCP/HTTPS in the network.

### Checking Source/Interface and Route Before Analyzing Timeouts

~~~bash
# List current interfaces/IPs, routes, and gateways
ip -br address
ip -4 route show
ip -6 route show

# Ask the kernel which source IP and next hop it picks for the destination IP
ip route get 10.60.2.15

# If needed, inspect ARP (IPv4) or ND (IPv6) for the gateway/link
ip neigh show
~~~

If `ip route get` reports a route via `10.30.1.1 dev eth0 src 10.30.1.25`, that is only the **routing decision on the source host**—it does not prove the path through every router and the return path are working. If VPN/VRF/policy routing is used, query the route in that exact context rather than reading only a default route in another namespace.

## 6. Practicing on Windows

Windows uses different flags from Linux; `-n` is the send count and `-w` is the timeout in **milliseconds**:

~~~powershell
# Send 10 Echo Requests; max timeout 2,000 ms each
ping -n 10 -w 2000 10.60.2.15

# Force address family when hostname has both A and AAAA records
ping -4 api.example.test
ping -6 api.example.test

# View current IP, gateway, DNS, and routes
ipconfig /all
route print

# Check which address DNS returns
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
~~~

An illustrative Windows output:

~~~text
PS> ping -n 4 -w 2000 10.60.2.15
Reply from 10.60.2.15: bytes=32 time=13ms TTL=61
Reply from 10.60.2.15: bytes=32 time=15ms TTL=61
Request timed out.
Reply from 10.60.2.15: bytes=32 time=14ms TTL=61

Packets: Sent = 4, Received = 3, Lost = 1 (25% loss)
Approximate round trip times in milli-seconds:
    Minimum = 13ms, Maximum = 15ms, Average = 14ms
~~~

Note that Windows normally displays `bytes=32` (default 32-byte Echo payload), unlike Linux's `56`. Tests across the two operating systems may differ in size, timeout, and ICMP handling; normalize them before comparing.

**Messages to read accurately:**

- `Reply from <IP>`: a reply was received; verify that the **reply source IP** matches the target being measured.
- `Request timed out`: no Echo Reply received within the wait window; **insufficient to conclude the server is down**.
- `Destination host unreachable` or `Destination net unreachable`: a device or the source host itself reports it cannot forward to the destination; check **the address of the reporting device** and current routes.
- `General failure`: may originate from the local network stack or local policy; check interface, route, VPN, firewall, and tool in the actual context.

If you need to inspect routing information on Windows:

~~~powershell
# Separate routing diagnostics
Test-NetConnection -ComputerName 10.60.2.15 -DiagnoseRouting -InformationLevel Detailed

# Separate TCP/443 connectivity test; do not combine -Port with -DiagnoseRouting
Test-NetConnection -ComputerName 10.60.2.15 -Port 443 -InformationLevel Detailed
~~~

In TCP results, `TcpTestSucceeded=True` can occur alongside `PingSucceeded=False` because TCP and ICMP are handled by different rules. Successful route diagnostics likewise do not prove TCP succeeds.

## 7. What Does RTT Actually Measure?

**Round-Trip Time (RTT)** is the duration from when the sender starts transmitting an Echo Request until it receives the corresponding Echo Reply:

\[
\mathrm{RTT} = t_{\mathrm{receive\ reply}} - t_{\mathrm{send\ request}}
\]

Measured RTT can include:

- Queueing and transmission time on the **forward path**.
- Processing/waiting time to answer ICMP on the destination device.
- Queueing and transmission time on the **return path**.
- Scheduling, timestamping, and network stack processing delay on the source host.

Because the two directions may take different paths or experience different loads, **a 20 ms RTT does not allow concluding each direction is exactly 10 ms**. Measuring one-way delay requires appropriate methods and clock synchronization at both ends. ICMP Echo measures RTT for the type of traffic it generates and does not automatically predict HTTP request latency.

### 7.1. Packet Loss: Counting Requests and Replies Correctly

Formula:

\[
\mathrm{Loss\ Rate} =
\frac{N_{\mathrm{sent}}-N_{\mathrm{received}}}{N_{\mathrm{sent}}}
\times 100\%.
\]

For example, sending 100 Echo Requests and receiving 94 valid Echo Replies:

\[
\frac{100-94}{100}\times100\%=6\%.
\]

**Always record the sample size.** One lost packet out of 4 attempts is 25%, which may not reflect the long-term loss rate. A test with 0% loss over 5 packets also does not prove the network has no intermittent issue; sample across the incident window and compare sources/destinations.

If there are delayed replies, duplicates, or ICMP error messages, some `ping` implementations count or display them differently. When results look unusual, cross-check the full output and packet captures rather than taking only the percentage line.

### 7.2. Min, Avg, Max, and Outliers

Suppose 5 RTT samples (ms) are received: `11, 12, 13, 14, 80`.

| Metric | Value | How to Read |
| --- | ---: | --- |
| Min | 11 ms | Lowest observed sample |
| Avg | (11 + 12 + 13 + 14 + 80)/5 = **26 ms** | Pulled upward significantly by the single 80 ms sample |
| Median | 13 ms | Typical level of these five samples |
| Max | 80 ms | Peak latency in the measurement window |
| Range | 80 − 11 = **69 ms** | Spread between min and max |

Latency can rise due to link congestion, queueing, low-priority ICMP handling on the destination/router, VM scheduling, Wi-Fi retransmissions, path changes, or other causes. **A single spike does not by itself prove congestion.** Compare multiple destinations and concurrent TCP/application measurements.

On Linux, some `ping` builds display `rtt min/avg/max/mdev`. `mdev` represents RTT dispersion as implemented by the tool, **not** a direct measurement of RTP-standard jitter or one-way delay. When analyzing tail latency, percentiles such as p95/p99 can be computed if the **sample size is large enough** and the same percentile definition is used; with 5 samples, p99 has little statistical value.

### 7.3. Continuous Observation to See the Shape of an Issue

To distinguish a stable baseline from bursty loss, capture over a long enough window while **keeping probe traffic moderate**:

~~~bash
# 60 packets, 1 packet per second; only run against systems you are authorized to measure
ping -c 60 -i 1 -W 2 10.60.2.15
~~~

Cross-check two questions:

1. **Does packet loss occur in clusters or evenly spaced?** A burst of 5 consecutive timeouts may correlate with a link/route flap or Wi-Fi drop; confirm with logs and packet captures.
2. **Does RTT climb gradually before timeouts, or spike without dropped samples?** Sometimes this fits a queueing hypothesis, though ICMP processing priority and destination CPU can produce similar patterns.

Avoid `flood ping` or running multiple high-frequency probes in production without approval; they add load and can distort the very measurements you need.

## 8. Hop-by-Hop Checking: From Source Host to Destination

If an IP does not answer Echo, a useful approach is to test **a few known points in the topology** rather than probing random addresses:

~~~mermaid
flowchart LR
    A["Source Host 10.30.1.25"] --> B["Gateway 10.30.1.1"]
    B --> C["Internal Router/VPN"]
    C --> D["Destination 10.60.2.15"]
    D --> E["TCP 443 → TLS → HTTP"]
~~~

On the Linux source host:

~~~bash
# 1. Verify the local network stack
ping -c 3 127.0.0.1

# 2. Verify expected IP/route/interface
ip -br address
ip route get 10.60.2.15

# 3. Check the gateway on the host's subnet (assumed)
ping -c 5 10.30.1.1

# 4. Check the internal destination (potentially multi-hop)
ping -c 10 10.60.2.15
~~~

| Result | What Can Be Stated | What Cannot Be Inferred |
| --- | --- | --- |
| Loopback fails | Inspect local stack/namespace/tools | Cannot immediately blame the physical switch |
| Loopback OK, no suitable IP/route | Source-side L3 configuration appears incomplete | Cannot conclude the gateway/switch is broken |
| Gateway does not answer Echo | ICMP to gateway failed; check ARP/ND, link, VLAN, ACL | Gateway is definitely down — it may block ICMP |
| Gateway replies, destination does not | ICMP to gateway works; destination/downstream hop or policy may differ | Path to the service is definitely down — need TCP, route, capture |
| Destination replies with stable RTT | Two-way Echo works within the measurement window | TCP/443/TLS/HTTP is healthy |

Specifically, pinging the gateway only proves ICMP communication with **the gateway's IP address**. It does not prove the router has a route to the service or that a firewall permits traffic through.

### 8.1. When You Need to Know Which Routers Packets Traverse

`traceroute`/`tracert` relies on decrementing **TTL (IPv4)** or **Hop Limit (IPv6)** so routers may return **ICMP Time Exceeded** when the hop limit expires. Tools and modes can send UDP, ICMP Echo, or TCP probes; thus the displayed path depends on the probe type and filters.

~~~bash
# Linux: traceroute using ICMP Echo if traceroute is installed
traceroute -I 10.60.2.15

# Inspect the kernel-selected route separately
ip route get 10.60.2.15
~~~

~~~powershell
# Windows: tracert uses ICMP-style Echo and displays hops
tracert -d 10.60.2.15
~~~

**Reading `*` in traceroute accurately:** a router that does not reply with TTL Exceeded may **still forward application packets normally**. The ICMP control plane may be rate-limited, filtered, or deprioritized relative to the data plane. If hop 4 shows `* * *` while hop 5 and the destination reply, you must not conclude hop 4 is dropping packets. ECMP paths can also cause each probe to traverse a different branch.

Correlate traceroute with the source IP, address family, and actual route/FIB rather than relying only on hop hostnames. When analyzing per-hop latency, the RTT shown at hop n is the **RTT between the source and that router**, not the standalone delay of segment (n−1 → n).

### 8.2. ICMP Errors Can Provide More Evidence Than Echo Timeouts

| Message | Follow-Up Questions |
| --- | --- |
| `Destination host/network unreachable` | Who generated the message — source kernel, gateway, or intermediate router? Are route, next hop, and ARP/ND present? |
| `Administratively prohibited` (if returned) | Which policy/ACL emitted ICMP? Does the rule match the exact IP/port/protocol? |
| `Time exceeded` | Where did TTL/Hop Limit run out? Is there a routing loop, an overly low initial TTL, or just a traceroute probe? |
| `Fragmentation needed` / IPv6 `Packet Too Big` | Which segment's MTU is too small? Does the message reach the source or get filtered causing a PMTU black hole? |

An ICMP error sent by an intermediate device must be matched against the **original packet** quoted in the message payload, especially in networks with NAT or multiple concurrent flows. Not every error triggers an ICMP message; silence does not mean there is no issue.

## 9. Using ICMP to Assist MTU Diagnostics

A common case: pings with small payloads succeed, but HTTPS connections or large data transfers hang over a VPN/tunnel. One hypothesis is a **Path MTU Discovery (PMTUD)** issue: oversized packets cannot pass, and the ICMP messages reporting the required MTU are blocked.

Assuming **Ethernet IPv4 MTU of 1500 bytes**, no IPv4 options, and a standard Echo packet:

- IPv4 header: approximately **20 bytes**.
- ICMP Echo header: **8 bytes**.
- Maximum ICMP payload for a 1500-byte total IP packet: **1500 − 20 − 8 = 1472 bytes**.

On Linux supporting `ping -M do`:

~~~bash
# Use only on your own systems; do not run large-payload probes against unfamiliar targets
# -M do requests no IPv4 fragmentation at the source
ping -4 -c 3 -M do -s 1472 10.60.2.15

# Compare with a smaller payload
ping -4 -c 3 -M do -s 1200 10.60.2.15
~~~

If small payloads succeed while large payloads fail, **that is not yet enough to prove MTU is the cause**: a firewall may filter ICMP by size, the destination may have processing limits, or the path may be asymmetric. Read results such as `message too long`, `Frag needed and DF set`, or capture ICMP `fragmentation needed` and compare with actual TCP traffic.

IPv6 is not fragmented by intermediate routers like IPv4. Routers can send **ICMPv6 Packet Too Big** when a packet exceeds a link's MTU; blocking this ICMPv6 type can black-hole applications needing large payloads. Test sizes only in a controlled manner, verify header/tunnel overhead, and understand that receiving large Echo payloads **does not mean** every application handles large payloads the same way.

**Do not change MTU or disable firewalls before gathering evidence** on the path, interfaces, ICMP PTB/fragmentation needed messages, and TCP/HTTPS symptoms.

## 10. Capturing ICMP Packets to Confirm Where Requests and Replies Went

When ping output alone cannot explain the behavior, observe the same probe at **the source and an intermediate/destination point** using authorized captures:

~~~bash
# Capture both ICMPv4 and ICMPv6 on the traffic-carrying interface
sudo tcpdump -nni eth0 'icmp or icmp6'

# To filter only Echo/ICMP related to an assumed IPv4 destination
sudo tcpdump -nni eth0 'icmp and host 10.60.2.15'
~~~

To identify the exact packet, match **source/destination IP, ICMP type, identifier, sequence, and payload/timestamp**. Depending on what is observed:

| Source | Post-Router Interface | Destination | Tentative Conclusion |
| --- | --- | --- | --- |
| Echo Request leaves host | Request not seen | Not seen at observed boundary | Check route, link, ACL, whether capture is on the right interface/VRF, and devices between the two points |
| Request seen | Request seen | Request seen, **no Reply** | Destination received the request at the capture point; check destination's ICMP policy/CPU/stack |
| Request seen | Request and return Reply seen | Reply seen at destination | If source does not see Reply, check return hop, NAT/firewall, and ingress capture |
| Request and Reply at source | Additional capture may be unnecessary | Destination replied | ICMP exchange succeeded; if the application fails, move to TCP/TLS/HTTP |

Accuracy depends on the capture point: capturing on a host NIC before/after NAT, on a bridge, veth/container, or gateway may show different IPs; kernel/hardware offload and sampling can also affect observations. **Not seeing packets on an interface** can result from capturing on the **wrong interface/namespace or with the wrong filter**, so cross-check routes, logs, and counters before concluding where packets are dropped.

Record short captures and filter tightly by specific destination/source addresses. Do not store unnecessary sensitive payloads; operate within system permissions and policies.

## 11. Common Reasoning Scenarios

### Scenario A: Ping Times Out but HTTPS Succeeds

**Symptom:** `ping -c 10 10.60.2.15` receives no reply; `curl -v https://api.internal.example.test/health` returns `200`.

**Grounded interpretation:** The destination or a firewall may rate-limit or block ICMP Echo while allowing TCP/443 and the application is serving requests. If `curl` actually connected to the **same IP `10.60.2.15`**, at the same time, without going through a different proxy, the HTTPS test is stronger evidence of service usability. If the hostname resolved to a different IP, the two measurements cannot be compared directly.

**Next steps:** compare the actual IP used by `curl`, proxy/VPN settings, firewall logs, and request IDs; investigate ICMP only if Echo responsiveness itself is an operational requirement.

### Scenario B: Gateway Ping Is Stable, Multi-Hop Server Ping Loses 30%

**Symptom:** gateway `10.30.1.1` replies in 1–2 ms; destination `10.60.2.15` loses 30% of Echo Replies across 100 samples.

**Grounded interpretation:** The observed ICMP loss occurs along the multi-hop journey or in how the destination replies, **not in the Echo test to the gateway**. However, it is not yet known whether application packets are being dropped. Possible causes include ICMP rate-limiting, deeper link issues, destination overload, or the return route.

**Next steps:** check route/VRF at the branching point, test service TCP at the same time, take captures on both sides of the suspected zone, and inspect link/firewall/server logs. Do not blame a traceroute hop merely because it does not reply.

### Scenario C: RTT Spikes Only During Data Backups

**Symptom:** normally RTT is 5–8 ms; during backup windows, packets hit 200–400 ms and HTTP requests occasionally time out.

**Hypotheses:** queueing/congestion, low-priority ICMP processing on a device, or endpoint CPU/storage load. **Discriminating tests:** correlate throughput, queue/drop counters, TCP retransmissions, RTT to gateway and destination, host CPU logs, and request duration. If RTT to the gateway stays stable while endpoint RTT rises, the suspect region lies beyond the gateway or at the destination itself; evidence is still needed to pick the cause.

### Scenario D: IPv4 Pings Work, IPv6 Pings Fail

**Symptom:** for the same hostname, `ping -4` succeeds while `ping -6` fails.

**Hypotheses:** A and AAAA resolve to different systems, IPv6 route is missing, IPv6 firewall policy differs, the destination does not answer ICMPv6, or the IPv6 path is broken. **Next steps:** record the IP of both tests; check `ip -6 addr`, `ip -6 route`/Windows routes, ICMPv6 Neighbor Discovery, and use an HTTPS client forcing `-4`/`-6` if the target supports it. Do not conclude "the entire Internet is down" from one address family.

### Scenario E: Small Pings Work, Large TCP Transfers Hang Over VPN

**Symptom:** 56-byte Echo works and TLS handshake succeeds, but large uploads/downloads stall.

**Hypotheses:** MTU/tunnel overhead/PMTUD black hole may be involved; congestion, proxy, or application timeouts are also possible. **Next steps:** run controlled ICMP payload tests, look for ICMP fragmentation-needed/Packet Too Big messages, observe TCP retransmissions and MSS, and check interface/tunnel MTU settings. Do not raise or lower production MTU based on a single ping test.

## 12. Quick Diagnostic Workflow and Evidence Sheet

~~~mermaid
flowchart TD
    A["Application reports slow / unable to connect"] --> B["Record source, hostname, IP, port, IPv4/IPv6, timestamp"]
    B --> C["Check interface/IP, DNS, route, and gateway"]
    C --> D["Ping with adequate sample size, rate-limited; record loss and RTT"]
    D --> E{"Echo Reply received?"}
    E -->|"Yes"| F["Inspect RTT level, outliers, scope/comparison targets"]
    E -->|"No"| G["Check ICMP policy, route, capture two-way request/reply"]
    F --> H["Test exact TCP, TLS, HTTP with same IP/hostname"]
    G --> H
    H --> I["Correlate logs/captures and timeline, locate failure boundary"]
    I --> J["Reach evidence-based conclusion; avoid guesswork changes"]
~~~

### Operational Checklist

1. **Source and destination:** confirm the exact host/pod/namespace, hostname, actual IP, IPv4 or IPv6, service port, and proxy/VPN.
2. **Baseline:** record timestamp with timezone; `ip/route` or `ipconfig/route print`; NIC, gateway, link, and ARP/ND neighbor state.
3. **Bounded ICMP:** choose `ping -c/-n` with enough samples and moderate interval; record sent/received counts, loss, and min/avg/max; describe spikes.
4. **Compare hops:** test relevant loopback/gateway/destination; use traceroute only as supporting evidence and never conclude from a single `*`.
5. **Correct application protocol:** test TCP to the exact IP/port, TLS with hostname, and HTTP status/logs; use matching test windows for comparison.
6. **Capture when needed:** place capture points before/after the suspected boundary to inspect Echo Request/Reply, ICMP errors, and forward/return TCP packets.
7. **Transparent conclusion:** state what was observed, what remains unproven, competing hypotheses, and the next test.

### Reusable Report Template

~~~text
Timestamp (ISO 8601 + timezone), clock synchronization:
Actual source (host/pod/namespace, interface, source IP, VPN/proxy):
Destination (hostname, DNS-selected IP, IPv4/v6, application port):
Test objective (loopback/gateway/site/final target):
Ping command, payload, packet count, interval, timeout:
Request/Reply counts, loss %, min/avg/max, and RTT variation:
Route/next hop, ARP/ND, interface/link status:
Observed ICMP errors (type/code, sender IP):
Capture points and timestamps for requests/replies:
TCP connect / TLS / HTTP, application logs or request ID:
Last hop with evidence of working:
First hop without evidence of working:
Hypotheses, discriminating tests, and conclusion with confidence level:
~~~

**Example standard conclusion:**

> **Symptom:** API calls from app `10.30.1.25` to `10.60.2.15:443` intermittently time out between 10:00–10:05 +07:00.
>
> **Observed:** Gateway `10.30.1.1` answered 30/30 Echo probes (RTT 1–2 ms); target `10.60.2.15` answered 25/30 Echo probes with a 180 ms spike. Some concurrent TCP SYNs retransmitted. No destination-side capture yet.
>
> **Tentative conclusion:** ICMP to the gateway was stable in the measured sample; round-trip measurements to the target show instability and TCP retransmissions correlate in time. **Cannot yet attribute root cause** to routing, firewall, or backend.
>
> **Next test:** capture TCP/ICMP at the ingress/egress router and server, compare the return route and NIC/firewall logs, then identify the first hop where packets are no longer seen.

## 13. Self-Check Exercises

**Question 1.** `ping` sends 50 packets and receives 45. What is the packet loss rate? Is that enough to prove the application loses the exact same percentage?

*Answer:* `(50−45)/50 × 100% = 10%` Echo Reply loss. You cannot yet conclude TCP loses 10%, because ICMP may be separately rate-limited/prioritized and packets are measured round-trip.

**Question 2.** `ping` to `127.0.0.1` gives 0% loss. What does that prove and what does it not prove?

*Answer:* ICMP loopback works within the same network namespace at the time of testing; it does not confirm the physical NIC, gateway, DNS, Internet, or remote service backend.

**Question 3.** Linux records RTTs of `11, 12, 13, 14, 80 ms`. What are the average, median, and max? Why can reporting only avg be misleading?

*Answer:* Average `26 ms`, median `13 ms`, max `80 ms`. The 80 ms outlier pulls the average up even though most samples are only 11–14 ms.

**Question 4.** Traceroute shows `* * *` at hop 3 while hop 4 and the destination reply. Is it correct to conclude hop 3 is dropping application packets?

*Answer:* No. Hop 3 may suppress ICMP Time Exceeded or rate-limit it while still forwarding traffic; packet capture, route checks, and application-protocol tests are needed.

**Question 5.** The server does not answer Echo, yet `Test-NetConnection -Port 443` reports `TcpTestSucceeded=True`. Is this contradictory?

*Answer:* No. ICMP and TCP use different rules and handling; the TCP handshake to the tested target/port succeeded, though HTTPS still requires checking TLS/HTTP.

**Question 6.** Pinging a remote destination loses 5/20 Echo packets while pinging the gateway loses 0/20. Have you pinpointed which router is dropping packets?

*Answer:* Not yet. The samples show different test outcomes, but ICMP rate limits, the endpoint, the return path, and timing can also play a role. Capture packets at relevant boundaries and test TCP at the same time.

**Question 7.** An IPv4 ICMP Echo packet needs a total IP packet size of 1500 bytes, with no IP options and an 8-byte ICMP header. What is the payload size? If 1472 bytes fails while 1200 bytes succeeds, is that enough to conclude a PMTU error?

*Answer:* Payload `1500−20−8=1472 bytes`. Not yet: you need to observe an ICMP fragmentation needed/Packet Too Big message or affected TCP packets and rule out size-based ICMP filtering policies.

**Question 8.** A ping command shows an RTT of 20 ms. Can you state that the forward path is 10 ms and the return path is 10 ms?

*Answer:* No. RTT includes two-way transmission and processing time; one-way delays can be asymmetric and cannot be derived by dividing by two.

## Key Takeaways

**ICMP Echo is a round-trip observation test, not a full service health check.** `ping` is useful to confirm replies, summarize loss and RTT, and spot issues over time; ICMP errors can provide clues about routing, TTL, or MTU. However, timeouts can stem from ICMP policy, rate limits, routing, the return path, or the destination; RTT reflects both directions and how the device handles Echo.

A reliable workflow is **identify exact source/destination → verify IP/DNS/route → run bounded ICMP with recorded sample count → compare gateway/destination by topology → test TCP/TLS/HTTP → correlate captures/logs at the first failing boundary**. Only from that evidence should you draw conclusions and propose verified changes, rather than "ping fails so open all ICMP."
