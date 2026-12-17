# Choosing Packet Capture Points by Hypothesis and Path Segment to Observe

## 1. Why Does Capturing Thousands of Packets Still Fail to Find the Bug?

An application accessing `https://api.example.test/orders` over a VPN is sometimes fast and sometimes times out. A technician captures packets on the application host, sees many TCP retransmissions, and concludes "the WAN network is dropping packets." The network team captures at the gateway's Internet port, does not see such retransmissions, and concludes "the application host is broken." Another person captures on the backend, sees no HTTP requests during the error window, and assumes "the firewall blocked them."

All three deductions miss one question: **is the capture point before or after the suspected boundary, which connection is it looking at, in which direction, and what would be observed there if the hypothesis were true?**

When the path consists of client → VPN → NAT → firewall → load balancer → reverse proxy → backend, capturing at each point sees **different connection sessions, IPs/ports, encryption layers, and timestamps**. Not seeing packets at the backend does not by itself prove the firewall blocked them: the proxy may have returned a response immediately, the backend may be a different replica, or the capture filter may be missing the flow. Seeing large packets on a host also does not prove large frames were transmitted onto the wire because of **GSO/TSO/GRO**.

This lesson belongs to the **Packet Capture** chapter of the **NETWORK_TROUBLESHOOTING** module: training how to diagnose from symptoms and blast radius through DNS, IP/routing, TCP, TLS, HTTP, and UDP/QUIC. The focus is on **hypothesis-driven observation design**: choosing the right capture points, measuring, correlating logs, and narrowing down the fault location instead of changing configurations by guesswork.

### Learning Objectives

After this lesson, you will be able to:

1. Map the actual path and place **packet capture points before/after each suspected boundary**.
2. Formulate **falsifiable hypotheses**, predicting which packets must appear and which packets cannot be seen at each point.
3. Distinguish captures on a client, physical NIC, VPN, NAT/firewall, L4 load balancer, L7 proxy/TLS terminator, container/pod, and backend.
4. Use `tcpdump`, `tshark`/Wireshark, and appropriate BPF capture filters without letting filters drop evidence.
5. Correlate **original and translated 5-tuples**, request/reply direction, TCP SYN/SYN-ACK/RST, DNS responses, ICMP errors, TLS handshakes, and QUIC indicators.
6. Recognize limitations caused by encryption, offload, SPAN/TAP, sampling, capture drops, clock skew, asymmetric routing, or ECMP.
7. Build a practical capture plan with scope, duration, data limits, stop conditions, and a handoff-ready report template.

> **Safety and example data:** `api.example.test`, `app.example.test`, and addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are used for illustration only. The `10.20.0.0/16` IP range represents an internal network. Only capture traffic on authorized systems; packet captures can contain IP addresses, cookies, credentials, and private content. Do not enable promiscuous mode, port mirroring, TLS decryption keys, or full-payload recording in violation of policy.

## 2. A Capture Point Is a Measurement, Not an Arbitrary Vantage Point

Every packet capture plan must answer **five questions** before opening a tool:

| Question | Example of a Good Answer | If Skipped |
| --- | --- | --- |
| **What is the symptom?** | "5/20 TCP connects to API timed out over VPN at 14:05–14:10" | Capture all traffic and not know what to look for |
| **What is the hypothesis?** | "SYN leaves the VPN gateway, but SYN-ACK is blocked at the firewall on the return path" | Any random packet gets called evidence |
| **Which boundary?** | "WAN egress of VPN and ingress of firewall after NAT" | Capture where the incident cannot be observed |
| **Expected signature?** | "Same flow shows SYN at A, SYN arriving at B; SYN-ACK present at B but absent at A" | Cannot distinguish outbound failure from return failure |
| **How to conclude?** | "Match post-NAT 5-tuple, timestamps, and drop counters on the exact rule" | Over-inferring from isolated missing packets |

An **observation boundary** is a place where a component can **receive, modify, drop, forward, or terminate** traffic: NIC, switch, NAT, ACL, tunnel, LB, TLS terminator, ingress, service mesh, or application.

### 2.1. Defining Evidence Before Capturing

Example hypothesis H1:

> "Firewall F drops TCP SYN from subnet A to `203.0.113.30:443`."

Expected observations if H1 is true:

- **Before F**: corresponding SYN appears.
- **After F**: SYN does **not** appear at the expected egress, provided interface/route/filter have been verified.
- **On F**: drop counters/logs show a matching rule and flow at the corresponding time.
- **At the server**: SYN may not be seen if there is no alternate path.

If SYN **is seen after F** with a matching tuple, H1 ("F drops that SYN") is weakened; investigate the return path, next hop, or higher-layer errors. Do not change firewall rules based solely on client-side timeouts.

### 2.2. How Do One-Sided and Two-Sided Captures Differ?

A client-side capture can prove **the client sent SYN**, but it cannot by itself determine which segment dropped the SYN. Adding a capture after router R narrows it down:

~~~mermaid
flowchart LR
    C["Client<br/>Capture A"] --> R["Router / Firewall<br/>Capture B before"]
    R --> X["Capture C after"]
    X --> S["Server<br/>Capture D"]
    R -. "ACL/NAT/routing" .-> X
~~~

When packets appear at A and B but not at C, inspect the **device between B and C**; if C has the packet but D does not, shift the suspected boundary to segment **C→D**. Comparisons must verify matching interfaces, direction, flow translation, and clocks. **Absence at C does not by itself prove a drop** if mirroring is not working or the filter is wrong.

## 3. Map the Real Path Before Choosing Capture Points

A service request may traverse multiple **independent connections**:

~~~mermaid
flowchart LR
    A["User machine<br/>10.20.1.12"] --> B["VPN gateway<br/>inner/outer tunnel"]
    B --> C["Egress NAT + firewall<br/>198.51.100.20"]
    C --> D["Edge / L4 LB<br/>203.0.113.30"]
    D --> E["L7 proxy<br/>TLS termination"]
    E --> F["Backend pod<br/>10.40.2.21"]
    F --> G["Database/cache"]
~~~

Do not assume this linear path is always accurate. DNS/CDN, IPv4/IPv6, split tunneling, local proxies, service meshes, ECMP, Kubernetes CNI, cloud gateways, or DSR can alter the flow. Use **routing, NAT translation, LB upstream selection, and logs** to verify the topology.

### 3.1. A Table of "What Each Point Can See"

| Point | Information Observable | What Must Not Be Inferred |
| --- | --- | --- |
| Client before VPN | Source socket, unencrypted DNS, SYN/UDP, packets entering tunnel | That packets have exited the Internet gateway |
| VPN **inner** interface | IP/transport of the flow inside the tunnel | Outer address/port on the WAN |
| VPN gateway **outer** | Encapsulated packets to VPN peer, outer source/dest | That inner HTTP Host is always visible |
| NAT/firewall **before SNAT** | Original source IP:port, destination IP:port, protocol | Mapped port on the Internet is unverified |
| NAT/firewall **after SNAT** | Translated source IP:port, actual egress packet sent | That the reply definitely reached the client |
| L4 LB TCP pass-through | TCP/UDP flow and possibly unencrypted ClientHello metadata | Cannot read HTTP requests under TLS from an L4 pcap alone |
| L7 proxy after TLS termination | Request headers/path/authority via logs or internal plaintext capture, if authorized | That TLS ciphertext on client→proxy has readable HTTP |
| Backend/pod | Direct connection from proxy/sidecar, requests received by backend | That the socket peer is necessarily the end-user source IP |
| Switch SPAN/TAP | Frames traversing the configured mirror/tap point | All traffic across all ECMP paths/ports |

### 3.2. Measure the Right Data Direction

A bidirectional TCP connection has **different paths and failure modes per direction**.

- **Client → server:** SYN, upload requests, TLS ClientHello, POST bodies.
- **Server → client:** SYN-ACK, TLS server flight, HTTP response bodies, TCP ACKs.
- **ICMP error:** may originate from an intermediate router and return **toward the sender of the oversized packet**, not always toward the client.

For stalled uploads, inspect data leaving the client and arriving at the server. For stalled downloads, inspect **data leaving the server and arriving at the client**. Capturing only one direction can trick you into thinking "no response" when the response traveled via a different interface.

### 3.3. Capture Points Must Be Named by Boundary, Not Just Hostname

Instead of writing "captured on server," write:

~~~text
P1: Laptop A, Wi-Fi interface, before VPN encapsulation
P2: VPN endpoint, tun0, inner decrypted traffic, inbound from user
P3: VPN endpoint, eth1, post-SNAT, outbound to Internet
P4: Edge LB node-2, external VIP listener, TCP inbound
P5: Ingress pod-7, socket/sidecar inbound, after LB/TLS processing
P6: Backend pod app-4, eth0, ingress from sidecar
~~~

A host has multiple interfaces/network namespaces. Saying only "on the VPN gateway" leaves others guessing whether you captured inner packets, outer UDP packets, or post-NAT source IPs.

## 4. Hypothesis-Driven Capture Point Matrix

| Symptom / Hypothesis | Point A | Point B | Distinguishing Observation |
| --- | --- | --- | --- |
| DNS response does not reach application | Client at resolver request | DNS resolver/proxy ingress/egress | Did query leave, was response generated, and did it return? |
| TCP SYN dropped by firewall | Before policy boundary | After policy boundary | SYN present before, missing after, ACL drop counter matches |
| SYN-ACK lost on return path | Server-side egress | Client-side ingress | SYN-ACK leaves server but does not reach client |
| Incorrect NAT mapping | Before NAT | After NAT + translation logs | Does original 5-tuple ↔ translated tuple match? |
| TLS handshake failure | Client side | TLS terminator | TCP completes, did ClientHello arrive, where does handshake/cert alert occur? |
| HTTP 502 from reverse proxy | Proxy ingress | Proxy upstream/backend ingress | Did proxy actually send upstream request and receive a reply? |
| Large download timeout due to PMTU | Server-side sender | Tunnel hop + receiver/ICMP return | Large packets/DF, PTB, does sender reduce packet size? |
| UDP/QUIC/HTTP3 not working | Client UDP/443 | Edge UDP listener | Does Initial arrive, is there response/ICMP/return? |
| gRPC deadline before backend processes | Client/ingress | Backend service + tracing | Was HTTP/2 stream forwarded by proxy, where is it queued? |
| Intermittent packet loss | Both sides of suspected segment | Router counters at same time | At which boundary do segments/gaps/retransmits appear? |

The matrix is a **starting point for choosing two observation points**, not a default conclusion. If the first hypothesis is falsified by data, **move the capture pair** to the next boundary; there is no need to capture in 10 places at once.

### 4.1. Capture Near the Symptom or Near the Hypothesis?

- When the drop point is unknown: capture at **client and server/edge** to determine whether an end-to-end flow exists.
- When a specific firewall/tunnel is suspected: capture **both sides of that exact device**.
- When HTTPS reaches the proxy but the backend has no logs: capture/log **proxy ingress and upstream egress**, do not keep capturing on the WAN client.
- When the error occurs on only one pod: capture **that replica's pod and node/sidecar**, not on a different backend.

An effective plan usually progresses via **path bisection**: find the boundary where the packet still appears before it but not after it, then narrow down.

## 5. Understanding Why Host Captures Can Differ from Wire Packets

### 5.1. Application, TCP Stack, NIC, and Switch Are Different Points

~~~mermaid
flowchart LR
    A["Application<br/>HTTP/gRPC"] --> B["TCP/IP stack<br/>GSO/TSO or GRO"]
    B --> C["NIC driver<br/>checksum/offload"]
    C --> D["Cable / vSwitch<br/>wire frames"]
    D --> E["Router/Firewall"]
~~~

A host capture (e.g., `tcpdump -i eth0`) may observe packets **before the NIC performs segmentation** or after the kernel coalesces received segments. Therefore:

- GSO/TSO can make outgoing captures show "TCP packets" larger than the actual Ethernet MTU.
- GRO/LRO can merge received segments into large units in host captures.
- Checksum offload can cause Wireshark to report **bad/partial checksums** for packets captured before the NIC finalizes them.
- Virtual switches, overlay encapsulation, and socket offloads can make byte counts/layers differ from on-wire traffic.

**Do not conclude MTU violation, corrupt checksums, or wire-level packet loss solely from a host pcap** when offload is active. Compare NIC counters, capture on a **wire-side SPAN/TAP**, or choose an appropriate post-/pre-offload point when authorized and non-disruptive.

### 5.2. Promiscuous Mode Does Not Replace SPAN/TAP

On a modern Ethernet switch, a NIC in promiscuous mode **does not automatically receive traffic traversing other ports** unless the switch forwards/mirrors that traffic to the port. You need:

- **SPAN/RSPAN/ERSPAN:** switch copies traffic by port/VLAN or flow for monitoring, subject to device limits, mirror bandwidth, and encapsulation.
- **Network TAP:** hardware device copying data on a specific link, with trade-offs in cost, synchronization, link speed, and bidirectional visibility.
- **Host capture:** useful because it is close to the process and can correlate with TCP state; however, it is subject to offload and namespace boundaries.
- **Cloud traffic mirroring:** only sees traffic eligible under provider/vNIC policies; does not automatically cover the control plane or all egress paths.

Mirroring a 10/25/100 Gb/s link into a 1 Gb/s receiver port can **drop many captured packets**, causing misdiagnosis. Measure capture drops and cross-check counters.

### 5.3. Capture Drops Differ from Network Packet Loss

When `tcpdump` exits, it typically reports statistics such as:

~~~text
15400 packets captured
15800 packets received by filter
400 packets dropped by kernel
~~~

These fields **depend on the OS/libpcap/kernel**, and not every line shares identical definitions across platforms. **Packets dropped by kernel** in a capture means the capture pipeline itself may have lost packets due to buffers/CPU; it is **not automatically production network packet loss**.

If packets are "missing" while capture drops are high, **reduce traffic with filters, choose a better observation point, or use a capture system designed for high traffic** before blaming a firewall drop.

## 6. Identifying the Right Network Namespace and Interface

A Linux host can have `eth0`, `bond0`, VLAN subinterfaces, `tun0`, `wg0`, `veth*`, `cni0`, `lo`, and bridges. A Kubernetes pod has its own **network namespace** and virtual interface; a sidecar proxy may open connections to the app via loopback or redirect rules.

### 6.1. Read-Only Commands to Locate Interfaces and Routes

~~~bash
# List interfaces and link state without changing configuration
ip -br link show
ip -br addr show
ip route get 203.0.113.30
ip -6 route get 2001:db8:2::20

# List interfaces recognized by tcpdump
tcpdump -D
~~~

`ip route get` reports the route/source/interface selection in that process's context; it does not automatically verify the actual path of **another pod namespace**, sockets with policy routing/marks, proxies, or VPN clients. If paths vary via ECMP, determine the actual flow's **5-tuple and hash**.

### 6.2. `-i any` Is Convenient but Does Not Replace Specific Interfaces

~~~bash
sudo tcpdump -ni any -c 120 'host 203.0.113.30 and tcp port 443'
~~~

On Linux, `-i any` lets you see multiple interfaces within the **current network namespace**, but it may use "cooked capture" link-layer encapsulation without full Ethernet/VLAN details like a direct interface capture. A single packet may appear **more than once** when traversing bridges/veths/overlays in the same namespace.

Do not claim "packets were sent twice on the network" simply because `-i any` shows two identical copies. To confirm on-wire duplicates, capture at a specific interface/boundary.

### 6.3. Containers and Kubernetes: Right Pod, Node, Sidecar

In Kubernetes, verify:

1. Which pod/replica **actually receives the request**, its namespace, and which node it runs on.
2. Whether traffic goes through a **Service VIP, kube-proxy, eBPF, or sidecar/service mesh**, or directly to the pod IP.
3. Whether SNAT/DNAT, `hostNetwork`, overlay, or node-level offload is involved.
4. Whether the capture runs **inside the pod namespace**, host namespace, or sidecar container; each sees different traffic.
5. Whether the system uses flow offload/XDP/eBPF and separate telemetry that causes `tcpdump` at one point to bypass part of the processing path.

For example, if an ingress pod terminates TLS and calls a backend over plain HTTP, capturing **ingress→backend** can show HTTP; capturing **client→ingress** shows only ciphertext. Conversely, if a service mesh enforces mTLS between pods, capturing on node/pod interfaces may show mesh TLS instead of HTTP headers.

**Do not launch privileged debug containers or modify DaemonSets to capture** on production clusters without authorization. Use approved observability tooling; if you lack permissions, ask cluster administrators to provide logs/captures for the right namespace.

## 7. NAT and Firewalls: Always Correlate Original and Translated 5-Tuples

A client calls an API:

~~~text
Pre-NAT:
TCP 10.20.1.12:51024 -> 203.0.113.30:443

Post-SNAT:
TCP 198.51.100.20:42011 -> 203.0.113.30:443

Reply on WAN:
TCP 203.0.113.30:443 -> 198.51.100.20:42011

Reply to LAN:
TCP 203.0.113.30:443 -> 10.20.1.12:51024
~~~

These are **two views of the same flow**, not two independent connections. Do not filter WAN packets by source `10.20.1.12` and conclude the SNAT gateway failed to send packets: that IP **already changed**.

### 7.1. Capture Points Before and After NAT

~~~mermaid
sequenceDiagram
    participant C as Client 10.20.1.12
    participant N1 as NAT inside capture
    participant N2 as NAT outside capture
    participant S as Server 203.0.113.30
    C->>N1: SYN src=10.20.1.12:51024
    N1->>N2: NAT translation
    N2->>S: SYN src=198.51.100.20:42011
    S-->>N2: SYN-ACK dst=198.51.100.20:42011
    N2-->>N1: Reverse translation
    N1-->>C: SYN-ACK dst=10.20.1.12:51024
~~~

Correlate **protocol, timing, original/translated tuples, NAT mapping ID, and zone** if available. With PAT, hundreds of clients may reuse the same pre-NAT source port; matching solely by hostname and timestamp is insufficient.

### 7.2. Capturing When SYN Drop by NAT/Firewall Is Suspected

On an **authorized** Linux NAT node (interface names below are examples only):

~~~bash
# LAN side: original source IP
sudo tcpdump -ni lan0 -tttt -c 150 \
  'src host 10.20.1.12 and dst host 203.0.113.30 and tcp dst port 443'

# WAN side: translated source IP; use exact NAT port mapping if known
sudo tcpdump -ni wan0 -tttt -c 150 \
  'src host 198.51.100.20 and dst host 203.0.113.30 and tcp dst port 443'

# WAN side return direction
sudo tcpdump -ni wan0 -tttt -c 150 \
  'src host 203.0.113.30 and dst host 198.51.100.20 and tcp src port 443'
~~~

Filtering on a shared egress IP can capture **many unrelated flows**; use the translated source port from conntrack/NAT logs to narrow it down when available. In practice, a packet might take a **different egress interface** due to policy routing/ECMP, so check routes/flow logs first.

### 7.3. Two-Sided Conclusion Table

| Before NAT | After NAT | NAT / Log / Rule | Reasonable Conclusion |
| --- | --- | --- | --- |
| SYN present | Translated SYN present | Translation success | For that SYN, NAT allocated a tuple and transmitted it on the observed interface |
| SYN present | Not seen | Concurrent allocation fail/drop | Suspect policy/NAT allocation at boundary; verify filter and alternate paths |
| SYN present | Not seen | No logs, high capture drop | **Inconclusive**; fix measurement first |
| Translated SYN exits WAN | SYN-ACK returns on WAN | Reply not seen entering LAN | Suspect reverse NAT, internal state/ACL/routing, or capture point |
| Translated SYN exits WAN | No SYN-ACK on WAN | Check server/edge logs | Investigate downstream/return path; cannot blame NAT port exhaustion yet |

**Absence of a packet in a pcap** is only evidence when you prove the capture genuinely monitored the right interface/flow, had no drops/sampling, and covered the entire error window.

## 8. Load Balancers and Proxies: Distinguishing One Connection from Multiple Connections

### 8.1. L4 Load Balancer

An L4 LB may:

- Forward packets or proxy TCP;
- Change destination IP:port via DNAT;
- Apply SNAT for the return path;
- Preserve source IP or use PROXY protocol depending on configuration;
- Hash on the 5-tuple to select a backend.

If the LB uses **TCP pass-through**, LB captures typically see only TLS ciphertext; HTTP Host is not visible in the data payload. Some LBs can inspect TLS ClientHello SNI when ECH is not used and the implementation supports it, but they **do not decrypt HTTP by themselves**.

To isolate a fault at an LB, two observations are needed:

1. **Inbound VIP listener:** did client packets reach the right VIP/port?
2. **Outbound selected backend:** which backend received packets, did tuples change, and was there a response?

Green LB health checks do not guarantee real traffic shares the same source/destination/SNI/Host/path. Record backend selection/health context per flow.

### 8.2. L7 Proxies Create a New TCP/TLS Connection

~~~mermaid
flowchart LR
    C["Client socket<br/>198.51.100.25:53111"] -->|"TLS connection A"| P["Reverse proxy<br/>203.0.113.30"]
    P -->|"TLS/HTTP connection B<br/>10.40.1.10:46000 -> 10.40.2.21:8443"| B["Backend"]
~~~

Connections A and B can have **different source/dest ports, TCP sequence spaces, TLS sessions, and lifetimes**. A TCP ACK on A has no "same sequence number" counterpart on B. The proxy may buffer requests, cache responses, retry upstream, or multiplex multiple requests over one connection B.

Therefore, **do not correlate two captures across a proxy by TCP sequence number alone**. Use **request ID/trace ID, URI/path, timestamp, upstream connection metadata, and proxy access/error logs**; if HTTP is encrypted, do not expect to find plaintext request IDs in the pcap.

### 8.3. TLS Termination Determines Where HTTP Headers Are Visible

| Point | HTTPS / TLS? | Are Host/path/status visible in raw pcap? |
| --- | --- | --- |
| Client → CDN edge | Usually TLS/QUIC encrypted | No, except some handshake metadata |
| After TLS termination at reverse proxy | Possibly internal plaintext HTTP | Possibly, **if architecture and capture permissions allow** |
| Proxy → backend re-encrypted TLS | New TLS session | Not from raw pcap; need endpoint logs |
| Service mesh mTLS | TLS inside mesh | Not from encrypted packets; use sidecar/app logs |
| Application handler | HTTP/gRPC data decrypted by library | Use server traces/logs with request ID |

**HTTP/2 `:authority`** and **HTTP/1.1 `Host`** can also differ from **TLS SNI** by design. When investigating 404/421/502 routing issues, compare Host/SNI at the **actual terminator** rather than guessing from an Internet-side packet capture.

### 8.4. When Proxy Returns 502 and Backend Has No Logs

Ask: did the proxy open an upstream TCP connection, did upstream TLS succeed, or did the proxy **generate 502 itself** before sending an HTTP request?

- Capture **proxy outbound → backend** to observe TCP SYN, SYN-ACK, RST, and TLS flight.
- Read **proxy error/upstream logs** to see connect/TLS/timeout/route failures.
- Capture **backend ingress** if the proxy sent packets and you still suspect a last-hop drop.
- Match request ID, upstream address, and attempt count because a single client request can trigger multiple upstream retries.

Do not conclude the backend "failed to respond to HTTP" if upstream TCP/TLS never completed.

## 9. Designing Safe and Sufficiently Broad Capture Filters

Two types of filters are frequently confused:

1. **Capture filter (BPF/libpcap):** decides which packets **are written into the capture file**. If excluded, they cannot be recovered from that file.
2. **Display filter (Wireshark):** filters **already-captured packets** and can be changed repeatedly without re-capturing.

### 9.1. Practical Capture Filters

~~~bash
# TCP/443 to/from a host in either direction
sudo tcpdump -ni eth0 -c 200 'host 203.0.113.30 and tcp port 443'

# Both endpoints of a TCP/443 connection, if source is pre-NAT
sudo tcpdump -ni eth0 -c 200 \
  'host 10.20.1.12 and host 203.0.113.30 and tcp port 443'

# UDP/TCP DNS on port 53, when resolver does not use DoH/DoT
sudo tcpdump -ni eth0 -c 150 'port 53 and (udp or tcp)'

# ICMPv4 and ICMPv6 to catch errors from intermediate routers
sudo tcpdump -ni eth0 -c 150 'icmp or icmp6'

# Common QUIC/HTTP3 on UDP/443
sudo tcpdump -ni eth0 -c 200 'udp port 443'

# ARP on an IPv4 Ethernet LAN
sudo tcpdump -ni eth0 -c 60 'arp'
~~~

Understand that BPF evaluates **expressions at the capture point**. `host 203.0.113.30` checks source/destination of the **outer packet**; it can miss ICMP errors because the outer source is a router and only the quoted packet mentions the server IP. Thus when hunting PMTU issues, **do not filter all traffic solely by server host**.

With VXLAN/GRE/IPsec/QUIC, the real inner flow IP/port may reside inside encapsulation or encrypted payloads. A BPF filter applied to outer headers on a tunnel underlay interface may need to filter on **tunnel endpoints and outer protocol** rather than blindly filtering on the inner host.

### 9.2. Capturing SYN While Preserving Useful Replies

A filter matching only **SYN without ACK**:

~~~bash
sudo tcpdump -ni eth0 -c 100 \
  'tcp port 443 and tcp[tcpflags] & (tcp-syn|tcp-ack) == tcp-syn'
~~~

is useful for finding connection attempts, but **drops SYN-ACK, RST, ACK/data, and TLS** needed to evaluate the handshake. When diagnosing "unanswered SYN," capturing the whole **`tcp port 443`** flow is more informative unless packet rates are very high and a separate return-path capture is already in place.

Some VLAN/encapsulation headers shift BPF offsets; depending on link type, low-level byte-offset filters may fail to match. Test with a few known packets before relying on "nothing matched."

### 9.3. Post-Capture Wireshark Display Filters

~~~text
tcp.port == 443
ip.addr == 203.0.113.30
ipv6.addr == 2001:db8:2::20
dns
tls
http
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
~~~

Display filters depend on decoders, protocol dissection, and capture completeness. `tcp.analysis.retransmission` is a **Wireshark heuristic**, not a wire flag; reordering, offload, missing packets in the capture, or capture drops can cause misclassification. HTTPS payloads do not automatically appear under `http` unless decrypted with authorized tooling and permissions.

### 9.4. Choosing Snaplen, File Output, and Limits

~~~bash
# Limit 300 packets, snaplen 192 bytes; lab example only
sudo tcpdump -ni eth0 -s 192 -c 300 \
  -w /tmp/lab-tcp-443.pcap \
  'host 203.0.113.30 and tcp port 443'
~~~

- `-s 192`: limits captured payload, reducing data exposure, though it may **truncate TLS/ICMP quotes**.
- `-c 300`: limits packet count, though the fault window might not occur within those packets.
- `-w`: saves **binary** packet data; avoid `-A`/`-X` printing sensitive payloads to console logs unnecessarily.
- Pcap files can still contain identifiable data; store them in authorized locations with proper permissions, encryption/retention, and delete according to policy.

For intermittent faults, a tool-supported **ring buffer** (such as `-C`/`-W` or `-G` options depending on `tcpdump` usage) can be used, provided file counts, disk limits, and duration are understood. Never leave unbounded captures running on production.

## 10. Correlating Two Captures: Time, 5-Tuple, Ordering, and Logs

### 10.1. Synchronize Clocks Before Comparing

Two hosts can drift by tens of milliseconds or seconds. If capture A shows `10:00:00.100` and capture B shows `10:00:00.080`, **do not infer packets "traveled backward in time"** without checking NTP/PTP and clock offsets.

Record reference markers:

~~~text
P1 capture host: 2026-12-08T10:00:00.100+07:00, NTP offset +3 ms
P2 capture host: 2026-12-08T10:00:00.116+07:00, NTP offset -2 ms
NAT mapping: src port 51024 -> 42011 at ~10:00:00.110
Firewall log: allow, same 5-tuple, ~10:00:00.111
~~~

Record timezones and **timestamp trustworthiness**. For sub-millisecond analysis, host/NIC/ASIC captures differ in precision, timestamp source, and clock sync; packet ordering can be affected by buffering, offload, or mirror transport.

### 10.2. Match According to Protocol and Boundary

**Across a non-NAT router**, TCP sequence/ACK numbers, IP ID (when present and applicable), payload length, 5-tuple, and relative timestamps help link packets. However, TTL/Hop Limit decreases and header checksums may change.

**Across NAT**, source/dest IP:port change; you need **translation logs, packet signatures, and timestamps**. Never match solely by source port.

**Across a full proxy**, upstream TCP sequence numbers **do not map directly** to downstream; use request IDs, proxy upstream logs, and application metadata. With TLS/mTLS or QUIC, do not expect to read HTTP/2 frames from encrypted pcaps.

**Across a tunnel**, correlate the outer flow (e.g., UDP tunnel endpoints) with the inner flow at the tunnel endpoint; do not require outer 5-tuple to equal inner 5-tuple.

### 10.3. Useful Identifiers

| Object | Identifying Signals | Limitations |
| --- | --- | --- |
| TCP connection | 5-tuple, sequence/ACK, SYN timestamp | NAT/proxy alters tuple/sequence space |
| UDP flow | 5-tuple, timestamp, datagram length | NAT rebinding, no TCP handshake |
| DNS transaction | Query name/type/ID, resolver/source/port/time | DNS IDs can collide; DoH/DoT are encrypted |
| HTTP request | Request ID/trace ID, host/path/method/status | TLS ciphertext hides IDs |
| gRPC call | Trace ID, service/method, `grpc-status`, stream metadata | HTTP/2 stream ID only has meaning within one connection |
| QUIC connection | Connection IDs if observable/decrypted, endpoint logs/qlog | CID changes, encrypted payload, migration |
| NAT translation | Original/reply tuples, mapping ID/zone/time | Ports can be recycled |

**Do not automatically link two events just because they occurred close in time** on a busy system with many concurrent connections; require sufficient tuple/ID/route evidence to avoid false matches.

## 11. DNS Scenarios: Where to Capture When "Resolution Fails"?

A DNS lookup can traverse:

~~~mermaid
flowchart LR
    A["Application<br/>getaddrinfo/OS resolver"] --> B["Local cache / stub<br/>127.0.0.53"]
    B --> C["VPN / recursive resolver"]
    C --> D["Authoritative DNS"]
    C -. "DNS response" .-> B
    B -. "IP returned to app" .-> A
~~~

### 11.1. Not Seeing UDP/53 on the Client Can Be Normal

Applications may use OS caches, hosts files, local stubs, DNS-over-HTTPS, DNS-over-TLS, or proxies. With DoH, DNS queries travel inside **HTTPS/TLS** to the resolver; seeing nothing on `port 53` does not prove "no DNS request occurred."

Choosing points:

- **Client/stub resolver:** did the app emit a query or get a cached answer?
- **Resolver ingress:** did the client's query arrive?
- **Resolver egress to authoritative:** only needed for recursive cache misses or upstream errors.
- **Client return path:** did the response arrive and get accepted by the OS?

### 11.2. Controlled Baseline Checks

~~~bash
# Valid only when DNS uses UDP/TCP 53 on this interface
sudo tcpdump -ni eth0 -tttt -c 80 \
  'host 192.0.2.53 and (udp port 53 or tcp port 53)'

# Separate DNS query for comparison, if authorized
dig @192.0.2.53 api.example.test A
dig @192.0.2.53 api.example.test AAAA
~~~

`dig` does not necessarily reproduce the application's resolver path (NSS, split-DNS, DoH, caching, search suffixes). If the capture shows a DNS response yet the app still fails, check resolver selection, TTL/caching, A/AAAA handling, and API calls; do not conclude packet loss solely from application logs.

### 11.3. Specific Drop Points

- Query present at client, absent at resolver: suspect **client→resolver**, VPN, firewall, wrong interface, or wrong resolver IP.
- Query reaches resolver, resolver returns NXDOMAIN: this is a **valid DNS response**, not packet loss.
- Resolver returns valid A/AAAA, client does not see it: suspect return path/middlebox/client filtering.
- Client receives response but HTTP still fails: move on to TCP/TLS/routing; do not cling to a DNS hypothesis once disproven.

## 12. TCP: Choosing Capture Points by Handshake Step

### 12.1. A Normal Handshake

~~~mermaid
sequenceDiagram
    participant C as Client capture
    participant F as Firewall / route boundary
    participant S as Server capture
    C->>F: SYN
    F->>S: SYN
    S-->>F: SYN-ACK
    F-->>C: SYN-ACK
    C->>F: ACK
    F->>S: ACK
    Note over C,S: TCP connection established
~~~

When a client connection times out, do not simply say "port 443 is closed." Record: **did SYN leave the client? did SYN reach the server? did the server send SYN-ACK? did any device send RST?** These are meaningful boundaries.

### 12.2. TCP Deduction Table

| Client Capture | Server Capture | Investigation Direction |
| --- | --- | --- |
| No SYN, app reports connect error | No SYN | Local socket/bind, routing, proxy, app never actually connected |
| SYN leaves, server does not see it | No SYN | Path, firewall, LB, NAT, wrong endpoint/filter |
| SYN leaves, server receives and sends SYN-ACK | Client does not receive SYN-ACK | Return path, stateful filtering, asymmetry, NAT |
| Client receives RST | Server did not send corresponding RST | Middlebox/proxy may have forged RST; verify TTL/flow/logs |
| Handshake OK, TLS incomplete | Did server receive TLS data or alert? | Pivot to TLS/certificate/ALPN/PMTU |
| Handshake + TLS OK, HTTP 502 | Corresponding backend logs? | Proxy/upstream/HTTP status; stop investigating SYN |

When RST appears, **the RST packet does not by itself prove who sent it**; it could be the TCP peer, a firewall, a proxy, or the host stack. Compare both ends on a common timeline along with source/TTL clues, avoiding absolute conclusions from differing TTLs if NAT or routing changes.

### 12.3. How Are Retransmissions Identified?

A capture showing:

~~~text
14:10:00.000 Client -> Server SYN seq=100
14:10:01.050 Client -> Server SYN seq=100
14:10:03.120 Client -> Server SYN seq=100
~~~

may be **retransmissions of the same SYN** because no SYN-ACK was received. They are not three new connections if the 5-tuple, sequence number, and socket remain the same.

If the server **receives all three SYNs** but SYN-ACK never reaches the client, suspect the return path. If the server receives only the third SYN, suspect packet drops on the forward path. **Only when the capture is drop-free** can absence be used to infer where packets were lost.

### 12.4. Zero Window and Where to Capture

If a TCP receiver advertises `Zero Window`, the sender pauses sending data due to **receiver-side flow control**, possibly because the application is not reading data or memory is constrained. A slow connection is not always caused by network packet loss.

Capture **both sides of the receiver** and inspect TCP window sizes, Zero Window probes, process CPU/IO, and application logs. Do not treat "server stopped sending packets" as evidence of a firewall drop if the receiver is advertising window=0.

## 13. TLS: Capturing Proves the Handshake Stage, Not Plaintext HTTP

### 13.1. TLS Over TCP

Basic stages:

~~~text
TCP 3-way handshake
TLS ClientHello (SNI/ALPN if present and observable)
TLS ServerHello and handshake messages
TLS Finished / application data
HTTP request/response inside the encrypted TLS channel
~~~

In TLS 1.3, much of the handshake after ServerHello is encrypted. **SNI may not be visible in plaintext when Encrypted ClientHello (ECH) is used**; a pcap showing only an outer ClientHello does not necessarily expose the true origin server name. Not seeing a certificate chain in Wireshark plaintext does not automatically mean certificates are missing in TLS 1.3.

### 13.2. Choosing Capture Pairs for TLS Failures

| Hypothesis | Capture Point A | Capture Point B / Log | Distinguishing Result |
| --- | --- | --- | --- |
| ClientHello lost before edge | Client | TLS terminator ingress | Did ClientHello reach the right VIP? |
| Edge sends TLS alert | Client/edge link | TLS terminator error log | Where was the alert generated and by which policy? |
| Upstream TLS proxy → backend fails | Proxy outbound | Backend inbound + upstream TLS log | Are SNI/cert/CA/mTLS/ALPN aligned? |
| Certificate mismatch on client | Client TLS trace | Certificate/config endpoint | TCP can still be OK while hostname/CA fails |
| Large TLS flight hits PMTU black hole | Server/terminator outbound | Tunnel + client/ICMP return | Packet size, PTB, and sender reaction |

Do not expect WAN captures to read HTTP headers/cookies inside TLS traffic. To separate HTTP 401/502/gRPC statuses, use **access logs, traces, request IDs, or authorized post-TLS-termination observation points** instead of unnecessarily decrypting user traffic.

### 13.3. Do Not Confuse TLS Session ID with Request ID

A single TLS connection can carry multiple HTTP/2 streams or sequential HTTP/1.1 requests. A single HTTP request can traverse multiple TLS sessions across proxies/re-encryption. Thus a TLS handshake identifies only the **TLS connection** on that hop, not the end-to-end business request.

## 14. HTTP/gRPC: Capturing in the Right Place Shows the Real Response

### 14.1. "Client Sees No HTTP Response" Can Have Multiple Layers

When an HTTPS request fails:

- DNS/TCP/TLS may not have completed → no HTTP response exists.
- Edge/proxy may return **HTTP 4xx/5xx** without the backend ever receiving the request.
- Proxy may retry a different upstream than the backend you are capturing.
- Backend may have returned HTTP, but the response was lost or delayed by proxy/buffering/ACL/PMTU.
- Browser JavaScript may be blocked from reading the response due to **CORS/CSP**, even though HTTP packets arrived and the browser enforced policy.

Capture point selection must follow **boundary questions**:

| Question | Where to Measure |
| --- | --- |
| Did the HTTPS request reach edge? | Edge ingress + TCP/TLS logs |
| Did the proxy forward the request to backend? | Proxy upstream access/trace + backend ingress |
| Did the backend receive the request ID and return a status? | Application/ingress logs on the actual replica |
| Did the response leave the proxy but vanish in transit? | Proxy egress capture + client ingress |
| Browser reports CORS while transport is OK? | DevTools Console/Network, actual response headers at TLS terminator |
| gRPC RPC fails despite HTTP/2 status 200? | gRPC client/server instrumentation, `grpc-status` trailers |

### 14.2. gRPC and HTTP/2 Streams

HTTP/2 multiplexes multiple streams over a single TCP connection. From a raw TLS pcap, individual streams/requests cannot be separated; even at a decrypted endpoint, an HTTP/2 stream ID **only has meaning within that connection**.

Record **trace ID/request ID, service/method, `grpc-status`, deadline, retry attempts, and endpoint replica**. A succeeding native gRPC client does not prove browser gRPC-Web/Connect works through a proxy: the browser may fail CORS `OPTIONS` or proxy policy before the actual RPC reaches the backend.

### 14.3. Proxy Buffering and Time-to-First-Byte

A backend capture may show the backend sent its response early while the client received the first byte late due to proxy buffering or queuing. Compare **backend egress, proxy ingress, proxy egress, and client ingress** using the same request ID; do not blame "slow server processing" from `curl` `time_starttransfer` without isolating proxy and network delays.

## 15. MTU and ICMP: Captures Must Include Oversized Packets and Returning Errors

### 15.1. An IPv4 PMTUD Flow

Suppose a tunnel path only carries an IP MTU of 1,400, and the sender transmits a 1,500 B IPv4 packet with DF=1:

~~~mermaid
sequenceDiagram
    participant S as Sender / server
    participant T as Tunnel router / MTU 1400
    participant R as Receiver / client
    S->>T: IPv4 packet 1500 B, DF=1
    Note over T: Cannot forward
    T-->>S: ICMP Type3 Code4, Next-Hop MTU=1400
    S->>T: Packet size <=1400 after handling PTB
    T->>R: Forwarded successfully
~~~

Useful capture pairs:

- **From sender outbound to tunnel ingress:** confirms oversized/DF packets were sent.
- **At tunnel/router:** confirms packet arrived and ICMP Type 3/Code 4 was generated.
- **On ICMP return path and sender inbound:** verifies the error reached the sender.
- **Sender outbound after error:** shows whether packet size decreased.

Filtering solely on `host receiver` can **miss ICMP** because the error's outer source/destination differ from the normal flow. Use a broader ICMP filter over a short window, then inspect the **quoted original packet**.

### 15.2. IPv4 vs. IPv6 Differences

| IPv4 | IPv6 |
| --- | --- |
| **ICMP Type 3/Code 4** Fragmentation Needed when DF=1 and exceeds next-hop MTU | **ICMPv6 Type 2/Code 0** Packet Too Big |
| Has DF flag; routers may fragment if DF=0 and policy permits | Intermediate routers **do not** fragment IPv6 packets |
| Next-Hop MTU may be reported in ICMP | 32-bit MTU field in ICMPv6 |
| IPv4 ping with DF can help test size | IPv6 has no DF flag in base header |
| Some legacy devices omit a useful Next-Hop MTU | IPv6 PMTUD relies heavily on ICMPv6 PTB or transport mechanisms |

A 1,500 B **IP packet** does not mean a 1,500 B **HTTP response**. TCP/QUIC packetizes data into segments/datagrams, and offloading can make host captures misrepresent on-wire packet sizes.

### 15.3. PMTU Black Holes Require Bidirectional Measurement

If a router emits ICMP but the sender never receives it, suspect firewall/NAT/return-path blocking of error messages. If the sender receives it but does not shrink packets, check quoted-flow validity, kernel/transport processing, and PLPMTUD. If the sender shrinks packets and the response completes, PMTUD may **already be working properly**; a single ICMP PTB is not automatically a fault.

Do not alter MTU/MSS before knowing **which packets are oversized, which link is smaller, whether ICMP was emitted and reached the true sender, and how subsequent packet sizes behave**.

## 16. UDP, QUIC/HTTP3: Do Not Apply TCP's SYN Model

### 16.1. UDP Has No TCP Handshake

On UDP/443, do not look for TCP SYN/SYN-ACK. QUIC has handshakes, packet numbers, connection IDs, ACK/loss recovery, and TLS inside QUIC, but **creates no TCP connection**. Thus:

~~~bash
# Capture UDP/443 at client and edge if authorized
sudo tcpdump -ni eth0 -tttt -c 180 'udp port 443'
~~~

shows **UDP datagrams**. To know why QUIC failed, you may need qlog/endpoint logs, UDP return path, NAT state, and version/ALPN negotiation; do not draw conclusions merely from seeing a few UDP datagrams.

### 16.2. QUIC Connection ID Differs from 5-Tuple

A QUIC connection can undergo NAT rebinding or path migration; the 5-tuple changes while the QUIC connection persists per protocol and implementation. Connection IDs in packets may change or be encrypted/partially obscured depending on stage. Hence you cannot always count QUIC connections by counting unique UDP 5-tuples.

When correlating client and edge, record UDP tuples at each hop, QUIC CID/context logs if authorized, packet timestamps/sizes, and error codes. **Do not claim "server never received the UDP flow on the old tuple" means the server missed the request** if NAT rebound the port.

### 16.3. HTTP/3 Fails While HTTP/2 Works

Competing hypotheses:

- UDP/443 is blocked at egress/edge or on the return path.
- NAT UDP idle timeout/rebinding differs from TCP.
- QUIC packet size/PMTU/fragmentation or ICMP PTB is blocked.
- QUIC version/TLS/ALPN/server configuration mismatch.
- DNS/CDN edge or IPv4/IPv6 differs when the client switches protocols.

Capture **client UDP/443** and **edge UDP listener**, then compare **matching IP/source/time** and QUIC logs. Success on TCP/443 **does not prove** UDP/443 is permitted.

## 17. Cloud, Service Mesh, and Path Asymmetry

### 17.1. Cloud NAT, Managed LB, and Opaque Fabric

With managed services, you may **lack permission to run packet captures directly inside the NAT/LB**. Do not pretend to have that visibility. Choose equivalent sources:

- VPC/subnet **flow logs** by IP/port/protocol/action/time;
- NAT translation/port allocation/conntrack metrics if provided by the cloud;
- LB access logs, target selection, HTTP/TLS error details;
- Host/VM egress & ingress pcaps on authorized sides of the boundary;
- Firewall policy counters and route tables.

**Flow logs are not packet captures**: logs may be aggregated, sampled, delayed, or lack packet-level timing, TCP flags, and payloads. Do not use absence of a flow-log record to conclude a specific SYN was dropped without knowing sampling and scope.

### 17.2. Asymmetric Routing and ECMP

Client → server and server → client can take two different paths. ECMP typically selects a next hop by hashing flow fields (IP/protocol/port and device-specific inputs). A `ping` or `traceroute` probe may **not follow the same path as TCP/443** because its 5-tuple differs.

When packets appear in only one direction, check:

- Forward route and **return route** in each zone/VRF.
- Whether stateful NAT/firewalls see both directions.
- ECMP/VPN failover, source policy routing, and load-balancer flow stickiness.
- Whether the capture is on the **actual interface carrying the flow**.

A packet absent from interface A may simply be **traversing interface B**, rather than dropped.

### 17.3. Pod Captures May Miss Sidecar Traffic

A service mesh may redirect inbound/outbound traffic to a sidecar via iptables/eBPF; capturing inside the application container may see loopback, plaintext, or ciphertext depending on the point. Identify **sidecar inbound/outbound, pod veth, node bridge, overlay encapsulation**, and where TLS/mTLS terminates.

Dedicated network observability tools (if deployed by your organization) can expose flow/service identities and drops that a standalone pcap lacks; however, telemetry must still be corroborated with packets and logs, and inferred service names must not be treated as real hop IPs.

## 18. A Repeatable Workflow for Selecting Capture Points

~~~mermaid
flowchart TD
    A["Record symptom, source, dest, protocol, time"] --> B["Map real path: DNS/VPN/NAT/LB/proxy/backend"]
    B --> C["State H1 and falsifiable signatures"]
    C --> D["Place capture A before and B after suspected boundary"]
    D --> E["Choose interface/namespace, tuple/filter, and duration"]
    E --> F["Verify capture receives packets without significant drops"]
    F --> G["Run lightweight test, record request ID/time"]
    G --> H{"Packet at both A and B?"}
    H -->|At both| I["Rule out drop on segment; check reply/higher layer"]
    H -->|Only at A| J["Check route/filter/drop counters, narrow boundary"]
    H -->|Not at A| K["Check client/route/interface/source"]
    I --> L["Correlate NAT/proxy/trace, confirm root cause"]
    J --> L
    K --> L
    L --> M["Verify baseline, propose approved fix, re-measure"]
~~~

### Step 1 — Nail Down Specific Symptoms

Record **who, from where, calling what, which error, and when**. Example: "VPN client `10.20.1.12` calling `203.0.113.30:443` over HTTPS hits TCP connect timeout 7/30 times between 14:00–14:05; direct LAN succeeds." Note IPv4/IPv6, source interface, corporate proxy, DNS results, and HTTP/TLS/gRPC status if available.

### Step 2 — Map the Path Using Available Evidence

Use routes/interfaces, firewall/NAT maps, LB upstream logs, CDN POP info, and proxy configs/traces. If a hop is unclear, mark it **unknown** instead of inventing an imaginary line. Only select capture points once you know whether they sit **before or after** the suspected segment.

### Step 3 — Write Hypotheses and Expected Observations

Example:

~~~text
H1: Client SYN is lost before firewall egress.
If true: SYN appears at client and firewall ingress,
absent at firewall egress; policy drop matches timestamp/tuple.

H2: SYN completes the forward path, but SYN-ACK drops on return.
If true: server sees SYN and sends SYN-ACK,
return-side firewall/client misses SYN-ACK on one segment.

H3: TCP/TLS is healthy, but proxy lacks an upstream route.
If true: client sees TLS/HTTP response from edge,
backend receives no request; proxy routing/error logs explain why.
~~~

These are three **competing** hypotheses, measurable without changing any configuration first.

### Step 4 — Prepare a Capture Sheet Before Running

Specify **two points, owners, IP/port/protocol scope, interface/namespace, start/stop times, snaplen, max size, sensitive data handling, clock sync, and file path**. Verify the filter captures a known packet—such as an authorized health-check TCP handshake—before concluding packets are missing.

### Step 5 — Reproduce with Minimal Requests and Monitor Capture Drops

Do not run arbitrary stress tests. Use a few side-effect-free requests or user traffic within an approved window, recording **request ID, source port, time, and response/error**. Stop once evidence is gathered or if capture drops/load increase.

### Step 6 — Correlate Packets on the Same Flow and Direction

Across NAT, map tuples; across proxies, use logs/IDs; across tunnels, compare inner/outer; across HTTP/2/QUIC, check stream/CID logs. Account for timezone/clock offsets and distinguish `-i any` duplicates from genuine TCP retransmissions.

### Step 7 — Move the Boundary When a Hypothesis Is Falsified

If SYN appears on both ingress and egress of the firewall, stop guessing at firewall ACL edits. Move the capture pair to **firewall→server** or **server→client**. If TLS succeeds but HTTP fails, pivot to proxy/request logs rather than capturing more SYNs.

### Step 8 — Report with Explicit Certainty Scope

Distinguish:

- **Verified:** "SYN reached firewall ingress and egress, matching NAT mapping, during failing request."
- **Hypothesis:** "SYN-ACK may be dropped on the return path."
- **Unmeasured:** "No capture from server egress; exact drop point undetermined."
- **Next test:** "Capture server egress and firewall WAN return for the same 5-tuple."

After an approved fix, re-measure **the same source/destination/protocol/time window or equivalent load**. Do not declare "fixed" just because a single `ping` works.

## 19. Eight Classic Scenarios: Picking the Right Point Over Capturing More

### Case A — DNS Fails to Resolve, Yet Client Capture Shows No UDP/53

**Symptom:** Browser reports DNS failure; `tcpdump port 53` on the NIC shows no queries. A technician wants to edit switch ACLs.

**Evidence:** OS uses a local stub resolver; browser has DNS-over-HTTPS enabled to a resolver over TCP/443. `dig @192.0.2.53` from terminal still succeeds.

**Sensible capture points:** Client process/resolver logs, **stub/DoH endpoint**, and the network path to the real resolver. Do not use `port 53` to claim no DNS occurred.

**Test:** Verify browser DNS mode, compare endpoint/cached results with OS, then measure the HTTPS path to the DoH resolver if authorized. **Conclusion:** Initial filter used the wrong protocol scope.

### Case B — Firewall Suspected of Blocking SYN, Yet Packet Exited to WAN

**Symptom:** TCP connect timeout from VPN to API.

**Evidence:** Firewall ingress capture has SYN; firewall egress has translated SYN; NAT log shows successful allocation. Edge server did not receive SYN per listener logs/capture.

**Next point:** Segment **firewall egress → edge ingress**, intermediate routes/ACLs, and ECMP. **Conclusion:** No basis to claim firewall ingress policy dropped that SYN; locate the boundary downstream of the firewall.

### Case C — SYN-ACK Lost on Return Path Due to Asymmetric Routing

**Symptom:** Server receives TCP SYN and sends SYN-ACK; client retransmits SYN.

**Evidence:** Server egress shows SYN-ACK; stateful firewall zone A sees only outbound SYN without reply, while server's return route exits through zone B.

**Capture points:** Server egress, zone A, and zone B on the return path. **Conclusion:** Suspect return-path asymmetry/stateful conntrack drop, not TCP/443 failing to listen. Inspect routing and policy before modifying anything.

### Case D — Proxy 502 with No Backend HTTP Logs

**Symptom:** `curl` receives fast HTTP 502 from edge; backend application logs no request.

**Evidence:** Proxy logs `upstream TLS handshake failed`; proxy outbound capture shows TCP established followed by TLS alert; backend ingress sees ClientHello with an SNI mismatched against the backend certificate.

**Useful points:** **Proxy outbound ↔ backend inbound** plus TLS terminator logs. **Conclusion:** Upstream TLS failure, not lost TCP SYN or an unfounded "backend not receiving data" claim. Fix SNI/CA per authorized design; do not disable verification as a long-term workaround.

### Case E — Slow Downloads Due to PMTU Black Hole Over VPN

**Symptom:** Lightweight HTTPS login succeeds, but large file downloads stall.

**Evidence:** Server emits IPv4 DF packets near 1,500 B; tunnel router has inner PMTU 1,400 and sends ICMP Type 3/Code 4 MTU=1,400; firewall drops ICMP on the return path toward the sender, so the server keeps retransmitting oversized packets.

**Capture points:** Server egress, tunnel ingress, firewall ICMP return, server ingress. **Conclusion:** Blocked PMTU feedback is a strong hypothesis; do not rely solely on small pings or host pcap super-packets.

### Case F — TCP/443 Works, Yet QUIC/UDP 443 Never Reaches Edge

**Symptom:** HTTP/2 works; HTTP/3 times out on network.

**Evidence:** Client sends UDP/443; firewall WAN egress shows no translated UDP, and UDP policy drop counter increments. TCP/443 traverses a different allowed policy.

**Capture points:** Client UDP/443 and firewall before/after, plus policy logs. **Conclusion:** UDP filtering on the measured segment; not TCP MSS. If UDP already exited WAN, inspect edge/return path and QUIC logs.

### Case G — Kubernetes Pod Sees No Requests Because Wrong Replica Was Captured

**Symptom:** Ingress logs HTTP 200, yet operator capturing inside pod `app-1` sees no traffic and concludes ingress cache served everything.

**Evidence:** Request ID in ingress log shows upstream was `app-3`; `app-1` was never selected. CNI uses eBPF, translating the Service VIP to the real pod IP.

**Capture points:** Node/namespace of **pod `app-3`** and ingress upstream; do not capture only on Service VIP at `app-1`. **Conclusion:** Wrong observation point, not traffic bypassing the backend.

### Case H — Host Capture Reports "Packet Loss" Retransmissions While SPAN Shows None

**Symptom:** Wireshark on client displays many "TCP Retransmission" entries, yet throughput is healthy and switch drop counters are 0.

**Evidence:** Host capture used `-i any`, traffic crossed bridge/veth causing duplicate appearances; host kernel capture drops were high; uplink SPAN shows a single valid packet stream without corresponding retransmissions.

**Right points:** Properly provisioned uplink SPAN/TAP and interface-specific capture, while checking offload. **Conclusion:** Separate capture/decoder artifacts from wire packet loss before blaming the WAN.

## 20. Eight Practice Exercises with Guided Solutions

### Exercise 1 — Choosing Two Points for TCP SYN Timeout

~~~text
Client 10.20.1.12 -> server 203.0.113.30:443
Path: client -> firewall A -> NAT B -> edge C
Symptom: 7/20 connections time out.
~~~

**Task:** Design the first two capture points and expected findings distinguishing "SYN never left client" from "dropped after NAT."

**Solution guide:** Start with client egress and NAT egress (verifying the mapped tuple). If client shows no SYN, inspect app/routing/sockets. If client has SYN but NAT egress does not, capture before/after firewall A and NAT B ingress, correlating ACL/translation logs. If NAT egress has SYN, pivot to edge C and the return path.

### Exercise 2 — Matching Original and Translated 5-Tuples

~~~text
Before SNAT:
  10.20.1.12:51024 -> 203.0.113.30:443 TCP

After SNAT:
  198.51.100.20:42011 -> 203.0.113.30:443 TCP
~~~

**Question:** Will filtering `src host 10.20.1.12` on the WAN capture the translated SYN? What must be correlated?

**Answer:** Usually **no**; the WAN source changed to `198.51.100.20:42011`. Correlate via NAT mapping, protocol, destination, timing, packet signature, and the correct interface. Do not conclude "no SYN on WAN" from an original-source filter.

### Exercise 3 — Which BPF Filter Drops PMTU ICMP?

Suppose a tunnel router sends IPv4 Type 3/Code 4 toward the server for a flow to `203.0.113.30:443`. The operator captures only:

~~~bash
sudo tcpdump -ni eth0 'host 203.0.113.30 and tcp port 443'
~~~

**Question:** Why might ICMP be missed?

**Answer:** The ICMP outer header has source/dest of **router and sender**, protocol **ICMP**, not TCP/443. The flow's server IP/port appear inside the **quoted original packet** inside ICMP, so the TCP BPF filter will not match. Add `icmp`/`icmp6` within a safe window, then correlate Type/Code and quoted tuples.

### Exercise 4 — Choosing Captures When Proxy Generates 502

~~~text
Client -> TLS edge -> reverse proxy -> backend.
Client receives HTTP 502.
Backend access log: no matching request ID.
~~~

**Task:** Choose the next observation points and two hypotheses.

**Solution guide:** Inspect proxy upstream logs for that request ID and capture **proxy outbound / backend inbound**. H1: proxy never initiated an upstream connection due to missing route; H2: proxy initiated TCP/TLS, which failed before HTTP. If upstream TCP/TLS succeeded yet HTTP was absent, inspect buffering/auth/routing. Do not conclude "backend down" solely from missing app logs.

### Exercise 5 — TCP Retransmission or Capture Duplicate?

~~~text
Host -i any:
  3 packet entries with same seq/time close together.
Switch SPAN:
  one packet on actual uplink.
Host capture dropped-by-kernel counter: elevated.
NIC TSO/GSO: enabled.
~~~

**Question:** Can you prove WAN loss?

**Answer:** Not yet. Host `-i any` can observe the same packet across multiple virtual interfaces, and offload/decoders can create misleading labels; high capture drops starve heuristics of context. Use a reliable wire-side point, interface-specific capture on the same flow/time window, and verify real TCP ACKs and retransmissions.

### Exercise 6 — Capturing in Kubernetes Without Seeing Requests

Ingress access log: upstream pod `10.40.2.21`, `app-3`. The operator captures only in pod `app-1` and sees no TCP traffic.

**Task:** What location change fixes the check?

**Solution guide:** Capture in **`app-3`'s network namespace**, ingress upstream egress, or the corresponding node veth/CNI path as authorized. Verify pod IP, node, Service DNAT, mTLS/sidecar, and request ID. Never use lack of traffic in `app-1` to claim the backend receives no traffic at all.

### Exercise 7 — UDP/443 Has No SYN

A ticket reads: "HTTP/3 sees no SYN-ACK, so firewall is blocking SYN." Client pcap shows UDP/443 datagrams and no TCP SYN.

**Question:** How should the diagnosis be corrected?

**Answer:** HTTP/3 uses **QUIC/UDP**, which has no TCP SYN/SYN-ACK. Capture UDP/443 at client and edge, check translated tuples/NAT return, QUIC Initial/handshake, UDP filtering, and qlog. If comparing against HTTP/2 TCP, measure separately—do not apply TCP MSS/handshake models to QUIC.

### Exercise 8 — Designing a Capture Plan for Slow VPN Downloads

Ticket: "VPN users downloading a 50 MiB file from an API hang after 2 s; small GETs work. Path includes client, VPN tunnel, egress NAT, reverse proxy, backend."

**Task:** Outline at least 8 steps without changing configurations before gathering data.

**Suggested solution:**

1. Record URL/hostname, resolved IP, IPv4/IPv6, client egress interface, source port, and timestamp.
2. Identify the failing direction as **server→client download**; avoid measuring only request upload.
3. Gather request ID, proxy upstream/backend selection, status, byte counts, and timestamps.
4. Map inner/outer VPN, NAT tuples, proxy TLS termination, and interfaces/namespaces.
5. Capture server/proxy outbound data and VPN router ingress to look for large/DF packets or retransmissions.
6. Capture ICMP Type 3/Code 4 or IPv6 Type 2 at router and sender inbound; inspect quoted flow.
7. Check whether sender shrinks packet sizes, TCP MSS/PMTU, and capture offload; cross-check NAT/ACLs.
8. Compare the same endpoint over direct LAN vs. VPN, holding IP/source/protocol and safe payload constant.
9. Rule out proxy buffering, HTTP body limits, TCP zero window, and queue drops.
10. Propose ICMP policy/tunnel MTU/TCP MSS or proxy changes only with evidence, approval, rollback, and post-change measurement.

## 21. Common Misconceptions That Cause Misdiagnosis

| Hasty Conclusion | Measurement Flaw | Accurate Interpretation |
| --- | --- | --- |
| "Client has SYN, so server received it." | Capture only on sender | Capture server ingress or intermediate boundaries |
| "Server has no packets, so firewall dropped them." | May be wrong replica, route, namespace, or filter | Verify observation point and LB selection |
| "No packets on WAN when filtering private source IP." | SNAT changed source IP/port | Use translated tuple from NAT logs |
| "Different timestamps across two pcaps mean packets vanished." | Clock skew, timezone, or buffering | Sync/record offset and flow markers |
| "Wireshark flags retransmission, so the network definitely lost packets." | Heuristic affected by capture loss/reorder/offload | Cross-check sequence/ACK and wire capture |
| "Host packet is 16 KB long, so wire MTU is broken." | GSO/TSO/GRO | Capture post-offload or SPAN/TAP |
| "Bad checksum in host pcap proves packet corruption." | Checksum offload may be unpopulated | Check wire-side/checksum counters |
| "Enabling promiscuous mode sees all switch traffic." | Switch forwards only by port/mirror | Use authorized SPAN/TAP |
| "L4 LB capture will show HTTPS Host." | TLS encrypts HTTP | Check TLS terminator/L7 logs |
| "Client and backend must share TCP sequence numbers." | Full proxy creates a new connection | Match via request ID/proxy logs |
| "All DNS uses UDP/53." | Local cache, DoH, DoT, proxy | Verify actual resolver path |
| "No ICMP seen with server TCP/443 filter means no PTB." | ICMP outer header differs from TCP flow | Capture ICMP and read quoted packet |
| "No plaintext HTTP in pcap means no request." | HTTPS/TLS/QUIC encrypted | Use application/terminator logs |
| "HTTP/3 failed because TCP SYN is blocked." | QUIC runs over UDP | Measure UDP/443/QUIC |
| "`-i any` sees two packets, so network duplicated them." | Bridge/veth double-observation | Capture on specific interface/wire |
| "`tcpdump` drop counter = switch packet loss." | Drops occurred in **capture path** | Separate capture drops from interface drops |
| "Flow log has no record, so packet never passed." | Logs may sample/delay/aggregate | Understand coverage and cross-check |
| "Green LB health means real requests reach backend." | Health checks use different source/host/path | Verify real flow/route/request ID |
| "One ICMP PTB proves a PMTU black hole." | PMTUD may already be working properly | Check if sender receives and shrinks packets |
| "Tweak firewall first to re-test faster." | Changing variables hides root cause | Form hypothesis, capture two boundaries, change only with approval |

## 22. Capture Plan and Results Handoff Template

~~~text
Incident ID / impact / ticket source:
Blast radius (user subnet, VPN, datacenter, region):
Specific symptom, DNS/TCP/TLS/HTTP/gRPC/UDP/QUIC error:
Start/end time, timezone:
Hostname, DNS A/AAAA, actual destination IP:port:
Client source IP:port, interface, VPN/proxy, protocol:
Path diagram: point A -> gateway/NAT/LB/proxy -> point B:
Hypotheses H1/H2 and expected outcomes at each boundary:
Capture point A: host/node/interface/namespace, before/after component:
Capture point B: host/node/interface/namespace, before/after component:
Direction: client->server, server->client, ICMP/error return:
Original 5-tuple; translated 5-tuple and NAT mapping ID:
LB selected backend, proxy upstream connection/request ID:
TLS terminator/mTLS/QUIC endpoint, HTTP visibility:
BPF capture filter and scope rationale:
Snaplen, packet limit, max file size, duration, stop condition:
Capture privilege, sensitive data handling, storage/retention:
Clock sync status, timestamp precision, timezone/offset:
Capture received/dropped stats, mirror/SPAN capacity:
Could offload/bridge/overlay/namespace cause duplicates/super-packets?:
Packet evidence: SYN/SYN-ACK/RST, seq/ACK, ICMP, MTU, UDP:
App/edge log evidence: status, request ID, upstream, timings:
Packets observed at A? B? Return path?:
Verified observations vs. unobserved points:
Supported or falsified hypotheses and evidence:
Next test for remaining unclear boundary:
Approved change, risk, rollback:
Post-change re-measurement under identical conditions and app confirmation:
~~~

**A useful capture need not be long.** A handful of packets and two matching logs can suffice to confirm "SYN appeared pre-NAT but received no translation due to allocator failure." Conversely, a 20 GB pcap without capture-point/flow/timestamp metadata is hard to verify and exposes excessive sensitive data.

## 23. Key Takeaways

- **Choose capture points by hypothesis**, not by where it is easiest to log in. A pair of points **before/after a suspected boundary** is usually worth far more than a huge capture at a random spot.
- **Mapping the real path is mandatory:** DNS/CDN, VPN inner/outer, NAT, firewall, L4 LB, L7 proxy/TLS termination, service mesh, and backend create distinct observation vantage points.
- **Not seeing a packet does not prove a drop.** Verify route/interface/namespace/replica, BPF filter, capture drops, SPAN bandwidth, offload, and clock sync.
- **IPs/ports can change across NAT**; TCP connections/sequences can change across full proxies; HTTP requests can span retries/streams. Correlate using translation logs and appropriate request/trace IDs.
- **TLS/QUIC encrypts HTTP**: pcaps outside the terminator provide handshakes, timing, and packet sizes, not Host/path/status. Use authorized logs/tracing where decrypted.
- **Offload and capture-path drops** can fabricate packet sizes, bad checksums, and retransmissions. To verify wire behavior, pick a trustworthy wire-side observation point.
- **DNS, TCP, TLS, HTTP, UDP/QUIC, and PMTUD** require different signals; never use one BPF filter or one ping to diagnose every layer.
- **Only change configurations with evidence** from captures, logs/counters, and baseline tests; keep scope small, obtain change approval, prepare rollback, and re-verify user experience.

**Final principle:** a packet has diagnostic meaning only when you know **where it appeared, what is visible there, which flow it belongs to, which direction it travels, and which hypothesis its presence or absence falsifies**. Capture at the right boundaries, correlate evidence, and narrow down the root cause before modifying the system.
