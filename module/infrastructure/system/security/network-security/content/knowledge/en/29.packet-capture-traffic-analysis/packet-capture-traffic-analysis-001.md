# When Is Packet Capture Needed?

## 1. What Questions Does Packet Capture Answer?

**Packet capture** (often abbreviated **PCAP**) is the process of recording network packets observed at an interface, a mirror/SPAN point, or a dedicated sensor over a period of time. The results are typically saved as a **.pcap** or **.pcapng** file for analysis using Wireshark, tcpdump, tshark, and other appropriate tools.

Within the scope of **Packet Capture and Traffic Analysis** in the **SECURITY_NETWORK_SECURITY** module, PCAP is a tool that provides packet-level evidence when you need to verify how network segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless connections, or cloud infrastructure actually behave. For example, an application's access log might record "upstream timeout"; PCAP lets you see whether the client sent a SYN, whether the server returned a SYN-ACK, and whether there are retransmissions, TCP resets, or anomalous DNS responses.

However, **PCAP is not the default first step for every network incident**. It consumes storage resources, may contain sensitive information, and only sees traffic at the point where the sensor is placed. Use PCAP when you have **a specific question that logs, metrics, or flow telemetry cannot sufficiently answer**, and when you can capture the right traffic within the required timeframe.

After this lesson, learners will be able to:

- Recognize situations that require packet-level evidence versus situations where logs, metrics, or flows are sufficient.
- Select the appropriate capture location, timing, interface, traffic direction, and capture filters.
- Identify the limitations of PCAP caused by TLS, NAT, VPN, offloading, sampling, and observation point placement.
- Collect only the necessary amount of data, protect sensitive information, and maintain evidence quality.
- Interpret results chronologically, combining PCAP with firewall logs, IDS/IPS, DNS logs, and distributed tracing.

## 2. Comparing PCAP with Other Telemetry Sources

Network observability data sources differ in granularity, cost, and the questions they answer:

| Data Source | Typically Answers Well | Common Limitations |
| --- | --- | --- |
| **Metric** (latency, error rate, packet drop, CPU, bandwidth) | When did an incident occur, and how severe is the impact? | Does not show individual packets, TCP flags, or specific protocol fields |
| **Application/access log** | Which requests failed, and which routes and HTTP statuses were involved? | May not see blocked requests or failures occurring before the application |
| **Firewall/WAF/IDS/IPS log** | Which rule or signature matched, and what was the allow/drop/alert decision? | Depends on logging verbosity; may lack the packet sequence needed to determine root cause |
| **Flow telemetry** (NetFlow/IPFIX, VPC Flow Logs depending on platform) | Who communicated with whom, on which port, and how many bytes/packets? | Aggregated metadata; does not fully reconstruct packet sequences or contents |
| **Distributed trace** | Which services did a request traverse, and which span was slow? | Primarily reflects instrumented services; does not replace TCP/IP observation |
| **PCAP** | What packets, ordering, flags, and protocol fields were seen on the wire at the observation point? | Does not explain root cause on its own; may miss packets or be unable to decrypt encrypted content |

For example: a dashboard shows a sudden spike in connection error rate, firewall logs have no obvious deny entries, and traceroute has not pinpointed the failure point. At this point, capturing packets on **both sides of the firewall** can distinguish whether packets never reached the firewall, reached it without passing through, or passed through but the upstream did not respond.

A single PCAP **does not prove absolutely** that a packet "does not exist on the network." It only indicates whether a packet appeared at the **capture location and time**, with confidence depending on sensor quality and tool packet loss.

## 3. When Should Packet Capture Be Enabled?

### 3.1. Suspected Network or Transport Layer Faults

PCAP is especially useful when you need to confirm phenomena at the TCP, UDP, ICMP, IP, or link layer:

- **TCP connection fails to establish:** inspect SYN, SYN-ACK, ACK, RST, and the direction of each packet.
- **Timeouts, retransmissions, resets:** inspect retransmissions, duplicate ACKs, zero window, RST, disconnection timing, or one-way traffic.
- **Intermittent disconnects:** compare the path and connection state at the time of failure against normal operation.
- **MTU / Path MTU Discovery issues:** inspect packet sizes, the IPv4 Don't Fragment flag, required ICMP responses, and signs that large packets are being blocked.
- **Path asymmetry:** check send/receive directions across multiple hops; a single sensor may only see one direction.
- **ARP or IPv6 Neighbor Discovery:** detect Layer 2 address resolution issues or next-hop reachability problems within the same segment.

For example, application logs only report "connection timed out" while the client continuously sends SYNs. A PCAP at the client confirms the client sent SYN, but **does not confirm** that the SYN reached the server. Attributing responsibility to the network path or firewall requires correlating PCAPs, counters, and logs at subsequent hops.

### 3.2. Suspected DNS or Protocol Handshake Issues

Capture packets when you need to see what is actually being sent and received:

- DNS queries receive no response; slow responses, abnormal RCODEs, repeated queries, or unexpected returned addresses.
- TCP/UDP 53 is blocked, fallback from UDP to TCP fails, or DNS packets experience fragmentation/truncation.
- TLS handshakes are interrupted, connections are reset before reaching the application, or the two peers negotiate unexpected protocols/versions.
- DHCP fails to assign addresses, or Discover/Offer/Request/Ack messages are not traversing the right segment.

Keep in mind that **DNS-over-HTTPS (DoH)** and **DNS-over-TLS (DoT)** encrypt DNS contents; a PCAP outside the connection only sees partial metadata. Similarly, HTTPS/TLS 1.3 does not allow reading the HTTP body or encrypted handshake fields without authorized decryption data and appropriate tools.

### 3.3. Verifying Network and Security Policies

PCAP is valuable when verifying whether a policy **actually takes effect on packets**:

- **Network segmentation:** does traffic cross the boundary between VLAN/subnet A and subnet B; do responses return?
- **Firewalls and ACLs:** is SYN dropped or forwarded; do rule logs match packet behavior both in front of and behind the device?
- **NAT:** how do source/destination addresses or ports change; is a missing mapping preventing responses from returning to the right endpoint?
- **VPN and tunnels:** does the outer tunnel carry traffic while inner packets fail to reach the destination; is tunnel MTU causing stalls; are packets observed before or after encapsulation?
- **IDS/IPS:** do alerts correspond to actual packet flows; does the sensor see both directions to analyze accurately?
- **Monitoring DNS or anomalous traffic:** a host generates unusual query or connection patterns; packets must be correlated with endpoint, DNS server, and IDS logs.

Only capture on systems, segments, and connections that the operator is authorized to monitor. When evaluating security alerts, PCAP serves as technical supporting evidence; anomalous packet behavior **does not automatically confirm a successful attack**.

### 3.4. Reproducing Elusive Bugs and Verifying Fixes

When an incident occurs only briefly, you can configure a **ring buffer capture** with a size limit to automatically capture right when the fault happens. Define trigger criteria in advance, such as "as soon as timeouts increase on connections from the partner subnet to the API" or "when TCP resets spike during a deployment."

PCAP is also useful before and after changing firewall, route, VPN, load balancer, or DNS configurations. For a meaningful comparison, keep test conditions consistent: same client, destination, route, packet size, and other influencing factors.

## 4. When Is Packet Capture Unnecessary or Inappropriate?

Before collecting a PCAP, check whether the issue is already clear enough at higher layers:

| Situation | Reasonable First Step | When to Escalate to PCAP? |
| --- | --- | --- |
| HTTP 401/403 where the app clearly reports a permission error | Authentication logs, authorization policy, traces | When suspecting a gateway/WAF/proxy is modifying or blocking requests abnormally |
| Database returns a specific SQL error | Query logs, schema, connection pool metrics | When logs show unexplained network/transport timeouts |
| High CPU/memory on a service | Host metrics, profiler, workload logs | When needing to verify an abnormal incoming packet rate or accompanying retransmissions |
| Firewall logs record an intended deny rule | Check policy and rule order | When packets appear inconsistent with logs/counters or are blocked elsewhere |
| Flow logs confirm normal traffic | Metrics, application-side logs | When needing to know why a session failed at the handshake or specific packet level |
| Need total traffic statistics over multiple days | Flow telemetry, counters, sampled metrics | When needing to verify a specific protocol pattern missing from telemetry |
| Traffic contains sensitive data without collection authorization | Request authorization and define data minimization | Capture only after meeting data protection requirements |

A sign that **the investigation question is too broad** is a request to "capture all traffic on all servers to see if anything looks weird." First narrow the scope using dashboards, SIEM, firewall logs, endpoint telemetry, routes, timestamps, and relevant addresses; only then target a specific PCAP.

## 5. Decision Tree: Should You Use PCAP?

~~~mermaid
flowchart TD
    A[Detect error or anomalous behavior] --> B{Do logs, metrics, and flows already explain the root cause?}
    B -->|Yes| C[Remediate and monitor using existing telemetry]
    B -->|No| D{Is there a specific question requiring packet-level visibility?}
    D -->|No| E[Narrow down time, source, destination, and hypothesis]
    E --> D
    D -->|Yes| F{Is capture authorized and is a suitable sensor point available?}
    F -->|No| G[Resolve authorization, observation point, or choose another data source]
    F -->|Yes| H[Design filters, duration, size limits, and data protection]
    H --> I[Capture packets while reproducing the incident]
    I --> J[Check packet drops and correlate with logs, traces, and timestamps]
    J --> K{Is the evidence sufficient?}
    K -->|No| L[Refine hypothesis or capture point]
    L --> H
    K -->|Yes| M[Formulate bounded conclusion and store evidence per policy]
~~~

Three conditions should all be met before enabling PCAP:

1. **A testable investigative question**, for example: "Does the TCP SYN from client A reach the inside of firewall B?".
2. **An observation point that sees the relevant traffic**, including the right interface, right direction, and both directions if needed.
3. **A narrow and valid capture scope** for safe operations: right timeframe, host, protocol, size limit, access permissions, and retention.

If any of these three conditions is missing, you may capture gigabytes of data and still fail to answer the question.

## 6. Choosing the Capture Location Based on the Problem

A request may traverse many components:

~~~text
Client ── LAN/Wi-Fi ── Firewall/NAT ── VPN/Internet ── Edge/WAF
                                                       │
                                                 Load Balancer
                                                       │
                                                Reverse Proxy
                                                       │
                                                 Application
~~~

| Location | What Can Be Seen | What Should Not Be Inferred |
| --- | --- | --- |
| **Client host** | Packets leaving/arriving at the client's network stack | Whether packets definitely reached the server |
| **Server host** | Packets observed by the host on the captured interface | Every packet that passed through the upstream firewall |
| **Both sides of firewall/NAT** | IP/port changes, forwarded/dropped packets, return-path faults | All internal device decisions without logs/counters |
| **Switch SPAN/TAP** | Frame copies from configured mirrored ports/VLANs | All network traffic if the mirror misses ports/VLANs or is overloaded |
| **Outside VPN** | Outer tunnel, peer, port, packet sizes, and traffic cadence | Encrypted inner packet contents |
| **Inside VPN, at decryption endpoint** | Inner IP/protocol after tunnel processing, if an appropriate interface exists | All other traffic not traversing that endpoint |
| **Cloud traffic mirror** | Traffic at mirror sources supported by the platform | Traffic of endpoints or services outside the mirror scope |
| **IDS sensor** | Packets actually received by the sensor | That the sensor definitely sees both request and response directions |

**Two-point observation principle:** when suspecting a packet is dropped or altered between two devices, capture nearly simultaneously **before and after** the suspected segment. For example, if the client sends SYN but the server does not see it, step through hops to find the last segment where SYN appears and the first segment where it disappears. Time synchronization across hosts is essential for correlation.

In Kubernetes or a service mesh, identify whether you are observing a **pod veth, node interface, ingress, sidecar, or overlay network**. Multiple layers of encapsulation, internal proxies, and NAT can cause addresses/ports to differ from application data. In the cloud, traffic mirroring may be constrained by interface type, topology, or service; verify the exact platform capabilities before relying on PCAP.

## 7. Defining Capture Scope Before Execution

Write down a brief plan template, for example:

| Item | Example in an API Timeout Incident |
| --- | --- |
| Question | Does the SYN-ACK from the API return to the client? |
| Source / destination | Client 10.10.10.25, API VIP 10.20.30.40 |
| Protocol | TCP/443; optionally include DNS if the address is not yet resolved |
| Capture points | Client and server/VIP ingress, optionally both sides of the firewall |
| Timing | Start a few seconds before reproduction, stop immediately after the error |
| Data detail | Prefer headers first; escalate to full packets if needed and authorized |
| Expected inspection | SYN, SYN-ACK, ACK, RST, retransmissions, timestamps, traffic direction |
| Limits | Disk size, packet count, retention, groups authorized to read the file |

Distinguish three types of filters:

- **Capture filter:** applied during capture to decide which packets are recorded, typically using **libpcap/BPF** syntax such as `host 10.20.30.40 and tcp port 443`.
- **Display filter:** applied after the file exists in Wireshark/tshark; uses its own syntax such as `tcp.flags.syn == 1 && tcp.flags.ack == 0`.
- **Log/query filter:** applied to log or flow data, with platform-specific syntax. Do not mistakenly use this syntax for tcpdump.

Filtering too narrowly can drop response packets, DNS queries preceding the connection, ICMP MTU errors, ARP/ND, or NAT flows with different addresses. When the question involves routing paths and connection establishment, choose a filter broad enough to keep **decisive evidence**, then use display filters to narrow down during analysis.

## 8. Minimal Packet Capture with tcpdump and Analysis with Wireshark

The following commands illustrate Linux usage on traffic **authorized for monitoring**. Interface names and addresses are examples only and must be replaced with actual parameters.

### 8.1. Identifying the Interface to Use

~~~bash
sudo tcpdump -D
~~~

Do not pick `any` out of habit: on Linux, the **any** pseudo-interface may suit a high-level overview, but it does not provide the same link-layer details as capturing on a specific NIC. If you need to verify VLAN tags or Ethernet frames, select the specific interface that exposes that information.

### 8.2. Capturing with a Packet Count Limit

~~~bash
sudo tcpdump -i eth0 -nn -s 160 -c 5000 \
  -w api-timeout.pcap \
  'host 10.20.30.40 and tcp port 443'
~~~

Explanation:

- `-i eth0`: selects the actual interface.
- `-nn`: disables DNS/service port name resolution, keeping output stable and avoiding extra queries.
- `-s 160`: saves at most the first 160 bytes of each packet; may suffice for some header analysis, **not guaranteed** to cover IPv6 extensions, VLAN tags, encapsulation, or long TLS ClientHello messages.
- `-c 5000`: stops after receiving 5,000 packets, preventing indefinite runs; if the issue does not occur before hitting the cap, redesign the capture window.
- `-w`: writes packet data to a file instead of printing text to the console.
- The quoted expression is a **BPF capture filter**.

When you need to inspect full handshakes, extensions, and payloads permitted by policy, you can use `-s 0` to capture the entire packet provided by the tool. **Do not default to full capture** when headers or flow details suffice; sensitive data exposure and storage costs will increase.

### 8.3. Ring Buffer for Intermittent Faults

~~~bash
sudo tcpdump -i eth0 -nn -s 160 \
  -C 20 -W 5 -w api-ring.pcap \
  'host 10.20.30.40 and tcp port 443'
~~~

With `-C 20 -W 5`, tcpdump rotates files when approaching **20 million bytes per file**, keeping at most **5 rotating files** (roughly 100 MB of PCAP data, plus actual overhead). This is a **size-based limit**, not time-based; stop the capture per operational procedures and save a copy of the evidence as soon as the incident occurs before subsequent rotations overwrite it. Ensure sufficient free disk space and configure appropriate permissions on the output directory.

### 8.4. Reading Back and Post-Capture Filtering

~~~bash
tcpdump -nn -r api-timeout.pcap

# Example: display only SYN packets without ACK:
tshark -r api-timeout.pcap \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0' \
  -T fields -e frame.time_relative -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.stream
~~~

In Wireshark, you can use these display filters:

| Purpose | Display Filter |
| --- | --- |
| Find initial SYN | `tcp.flags.syn == 1 && tcp.flags.ack == 0` |
| Find TCP resets | `tcp.flags.reset == 1` |
| Find packets marked by Wireshark as retransmissions | `tcp.analysis.retransmission` |
| Filter a TCP stream **within the open file** | `tcp.stream == 3` |
| DNS queries | `dns` |
| Only DNS responses with RCODE other than NOERROR | `dns.flags.response == 1 && dns.flags.rcode != 0` |
| TLS handshake where metadata can be dissected | `tls.handshake` |
| IPv4 ICMP | `icmp` |
| IPv6 ICMPv6 | `icmpv6` |

The `tcp.stream` index is assigned by Wireshark/tshark **per analyzed file**, not as a persistent identifier across all capture points. When correlating PCAPs across two devices, compare the 5-tuple (source/destination IP, source/destination port, protocol), sequence/ack numbers, and timestamps; with NAT, you will need address/port translation logs.

## 9. Patterns Where PCAP Proves Useful

### Scenario A: TCP Connection to API Times Out

Suppose a client application cannot connect to `10.20.30.40:443`.

~~~text
Client capture
12:00:00.000  Client -> API  SYN
12:00:01.020  Client -> API  SYN (retransmission)
12:00:03.060  Client -> API  SYN (retransmission)
                 (no SYN-ACK observed)
~~~

**Evidence:** the client attempted to send SYN, and no SYN-ACK appears in the client-side capture. **Not enough evidence** to conclude a firewall drop. Inspect the ingress/router/firewall/server: if the server does not see SYN, suspect the path before the server; if the server sees SYN and sent SYN-ACK but the client did not receive it, suspect the return path or NAT/stateful firewall; if the server actively sends RST, check the service, ACLs, and host policies.

### Scenario B: DNS Occasionally Returns Slow Results

~~~text
10:15:00.000  Client -> Resolver  DNS query example.internal A
10:15:02.001  Client -> Resolver  DNS query example.internal A (repeated)
10:15:02.015  Resolver -> Client  DNS response
~~~

In this pattern, there is a repeated query and a delayed response. To find the root cause, correlate resolver logs, server-side response speed, caching, packet loss, firewall rules, and the DNS-issuing application. **Repeated queries alone do not prove the resolver is faulty**: the client might retry due to a timeout, or the application itself may issue multiple queries.

### Scenario C: MTU Issues After Enabling VPN

Small TCP connections work, while large uploads are slow or stall. Inspect packet sizes, TCP retransmissions, ICMP IPv4 type 3 code 4 ("Fragmentation Needed") or ICMPv6 Packet Too Big packets; check tunnel MTU and firewall policies for required ICMP traffic. If no ICMP appears at the capture point, it could be due to capturing at the wrong place, an incomplete filter, or the network path genuinely blocking it; additional evidence is needed.

### Scenario D: IDS Reports Scanning Flow or Anomalous Connections

A PCAP at the sensor helps inspect TCP flags, connection counts, targets, request cadence, and response directions; correlate with alert signatures, flow logs, firewall decisions, and endpoint telemetry. If the sensor only sees one direction, some heuristics may misfire; prioritize multi-source verification before classifying as a false positive or a true incident.

## 10. Limitations That Easily Lead to Wrong Conclusions

| Limitation | Consequence | How to Verify |
| --- | --- | --- |
| **TLS/SSH/VPN encryption** | Cannot read payload at observation points outside the encryption layer | Analyze metadata or capture at an authorized decryption endpoint |
| **NAT / load balancer** | IPs/ports change between observation points | Use NAT/session logs, VIP/backend mappings, and time synchronization |
| **Capture tool packet drops** | Some packets are not saved | Check tcpdump packet received/dropped statistics and device load |
| **SPAN oversubscription** | Sensor drops packets when mirrored traffic exceeds capacity | Check ports, mirror direction, counters, and sensor throughput |
| **NIC offloading (TSO/GSO/GRO/LRO/checksum)** | Host PCAP shows unusually large packets or false "bad" checksums | Compare against on-wire capture, offload settings, and packet position in the network stack |
| **One-way capture** | Responses or ACKs are not visible | Capture both directions at a suitable point, check for asymmetric routing |
| **Clock skew** | Event ordering does not align across two hosts | Synchronize NTP/PTP, record timezone and estimated offset |
| **Overly narrow capture filter** | Misses DNS, ICMP, or auxiliary flows | Adjust filter to hypothesis; consider capturing before NAT |
| **Snaplen too low** | Missing fields required for decoding | Choose snaplen appropriate for the protocol and investigation needs |
| **Cloud/overlay encapsulation** | Only outer packets or altered headers are visible | Choose the right interface/mirror point, verify tunnel and offload modes |

In particular, Wireshark marks **TCP retransmission**, **out-of-order**, or **bad checksum** based on observed packets and heuristics. Capture packet loss, offloading, and asymmetric paths can produce false positives. Do not conclude "the network is dropping packets" simply because `tcp.analysis.retransmission` returns many matches; inspect sequence numbers, ACKs, TCP windows, RTT, capture statistics, and a second observation point.

HTTP/3 uses QUIC over UDP, typically on port 443; therefore filtering only `tcp port 443` can miss entire HTTP/3 flows. When diagnosing modern web connections, determine whether the application actually uses HTTP/1.1, HTTP/2, or HTTP/3 before setting filters.

## 11. Safe and Verifiable PCAP Collection

**PCAPs can contain email contents, credentials, cookies, internal IPs, application data, or identifying information** if traffic is unencrypted or captured at a decryption point. Even when payloads are encrypted, metadata and timing can still be sensitive data in some environments.

Before capturing:

1. Have authorization to collect on the specific system/interface; comply with organizational policies and applicable data protection regulations.
2. Select the minimal host, subnet, port, and duration needed to answer the question; prefer short snaplen or metadata by default where appropriate.
3. Bound storage size, save to a dedicated location with proper permissions, and do not store in publicly shared directories.
4. Record UTC time, timezone, device, interface, tool version, filter, snaplen, and operator for reproducibility.
5. Upon stopping, check dropped packet statistics and verify whether the capture includes both request and response directions.

After capturing, transfer files over a secure channel, restrict access, and apply organizational retention and secure deletion procedures. When preserving evidence for an incident or security investigation, generate a hash to detect unintended modification:

~~~bash
sha256sum api-timeout.pcap
~~~

Record the hash and metadata in the investigation report. A hash **does not by itself prove the data was collected at the right place**; its value is to verify whether the file has been modified since it was recorded. When sharing with vendors or other teams, minimize, anonymize, or filter sensitive content per policy, and clearly track which copy is the original.

On high-load systems, consider CPU, I/O, storage, and sensor packet loss risk. If capturing risks impacting live services, prefer a dedicated TAP/traffic mirror port or less intrusive telemetry options. **Multi-point packet capture** is only effective if storage capacity, time synchronization, and security boundaries are prepared in advance.

## 12. Practical Workflow for Investigating a Connection Fault

Suppose an internal Java service reports timeouts when calling an API through a firewall and reverse proxy. A sound workflow:

1. **Identify symptoms:** extract timestamp, source host, domain name or destination IP, port, correlation ID, and error rate from application logs. Review latency dashboards and firewall logs first.
2. **Formulate a testable hypothesis:** "SYN is not traversing the firewall" or "SYN-ACK is sent out but does not return to the client." Avoid overly broad questions like "what is wrong with the network?".
3. **Select observation points:** at the client and at a point behind the firewall; if NAT is present, obtain mappings from the device to correlate IPs/ports across both sides.
4. **Design the capture:** capture both directions of TCP/443 for the endpoint pair, set duration or packet limits, and pick snaplen for the question. If the IP is unknown due to DNS, resolve the target first or include DNS within authorized scope.
5. **Controlled reproduction:** run a test request, record exact timestamps, correlation ID, and start/end times; avoid mixing multiple test flows if possible.
6. **Compare PCAPs:** inspect SYN/SYN-ACK/ACK/RST, retransmissions, RTT, and asymmetry. Mark the last location where the packet was observed and the first point where it no longer appears.
7. **Correlate multiple sources:** combine with firewall policy, NAT table, routes, IDS/IPS alerts, DNS logs, metrics, and application traces. Distinguish observed facts from hypotheses.
8. **Remediate, verify, preserve evidence:** apply configuration changes through change control; reproduce the original condition to confirm the fix, archive the PCAP, and document with controlled access.

Example of a well-evidenced investigation report:

> 14:03:12 UTC, client 10.10.10.25 sent SYN to 10.20.30.40:443. The client-side PCAP recorded three SYN attempts and no SYN-ACK. A simultaneous PCAP on the inside of the firewall did not see these SYNs; the deny rule counter incremented matching the source, destination, and port. Conclusion: traffic is blocked at the firewall by the identified rule; review the access policy for this segment. Limitation: data was collected during a 30-second window on the two described interfaces.

Conclusions are stronger when they include **time, location, filter, observations, corroborating logs, and limitations**. If you do not have a PCAP at a point, do not infer the entire path solely from client packets.

## 13. Quick Decision Checklist

Before proposing packet capture for a network or cybersecurity incident, answer:

- **Why:** what specific packet-level question needs verification that metrics, logs, or flows have not answered?
- **Where:** which interface/segment/tunnel actually sees the flow before and after the suspected point?
- **When:** what time window or trigger is guaranteed to coincide with the phenomenon to capture?
- **What:** IP, port, protocol, both directions, and whether DNS/ICMP or Layer 2 data is needed?
- **How much:** what are the limits on packet count, duration, disk size, and snaplen?
- **Who can view:** have capture authorization, file read permissions, storage, encryption, and retention been defined?
- **How to interpret:** who will correlate packets with firewall, DNS, IDS/IPS, traces, and application events?

**Selection principle:** use PCAP when you need evidence of packet sequence and protocol field contents that existing telemetry cannot provide, when you can place sensors at the right locations, and when you can safely control capture scope. Effective network analysis starts with a testable question, then chooses the smallest amount of data sufficient to answer it; PCAP is the deep-dive tool when you need to verify actual packet behavior on the wire.
