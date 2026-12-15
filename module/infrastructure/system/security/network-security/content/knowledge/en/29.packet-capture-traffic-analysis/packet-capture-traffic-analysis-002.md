# Capture Points and System Impact: Placing Sensors Correctly and Gathering Sufficient Evidence Without Disrupting Services

An application reports that connections to the database occasionally time out. The operations team captures packets on the application host and sees multiple TCP SYN packets with no SYN-ACK. They conclude that the database is not responding. However, if a firewall in the middle is blocking SYNs, the database **has never even seen the request**. If the application connects through a load balancer/NAT, the addresses and ports on the database side may also differ from those used by the application host. If capturing on a virtual switch that cannot see traffic between two containers in the same Pod, an empty PCAP file **does not prove** there were no requests.

That is why the **capture point** must be selected before running any tool: *where to place the sensor, which packets can pass through it, how the data has been transformed, and to what extent the capture process affects system resources?*

**Packet capture** is the activity of taking copies or recording network packets/frames at an authorized interface or observation point, then using tools such as `tcpdump`, Wireshark, or a network packet broker system for analysis. Captured data is typically stored in **PCAP/PCAPNG** format. A capture can reveal headers, timing, flags, and partial or full payloads depending on snap length, location, and encryption status. It is not a full network recording and is not complete evidence without understanding the limitations of the capture point.

This lesson belongs to the **Packet Capture and Traffic Analysis** chapter of the **SECURITY_NETWORK_SECURITY** module. The objective is to apply knowledge of segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless, cloud, network monitoring, and secure architecture to select capture points with appropriate fidelity, reduce operational risk, and protect data during investigations.

After this lesson, you will be able to:

1. Identify the appropriate packet capture point for DNS, TCP, TLS, HTTP, NAT, firewall, VPN, overlay, or Kubernetes questions.
2. Distinguish **on-host capture, SPAN/port mirroring, TAP, virtual switch mirroring, cloud traffic mirroring, and proxy/endpoint logs** and the role of each source.
3. Describe the differences between packets observed **pre/post-NAT, pre/post-encryption, pre/post-proxy/LB**, and before/after an enforcement point.
4. Explain why a capture misses packets: wrong interface, asymmetric routing, mirror loss, offloads, filtering, sampling, packet drops, or traffic bypass.
5. Evaluate the impact of capture on CPU, memory, NIC, disk I/O, network, latency, TLS/secret exposure, and IDS/IPS operation.
6. Roughly calculate throughput → PCAP storage size and set limits on duration, snaplen, buffers, BPF filters, ownership, and retention.
7. Analyze the difference between **capture filters (BPF)** and **display filters (Wireshark)**; construct safe test commands in a lab.
8. Design multi-point comparisons to pinpoint the segment dropping packets or altering traffic.
9. Build a runbook and test matrix to verify data completeness and impact on services.
10. Propose safeguards for PCAPs, privacy, chain of custody, and access control based on sensitivity level.

> **Practice scope:** Hostnames/IPs, log examples, and figures in this lesson are hypothetical. The ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are documentation addresses, not targets to scan. All capture commands are strictly for lab use or systems where the learner is **authorized to monitor**, with bounded target/time/data and avoiding capturing payloads containing real sensitive data.

## 1. What Is a Capture Point and Why Does Placement Determine the Conclusion?

### 1.1. A Capture Point Is an Observation Vantage, Not an Omniscient View

A capture point can be:

- A physical interface of a client/server/router/firewall.
- A virtual interface of a VM/host/vSwitch.
- A container's network namespace, `veth`, bridge, or CNI datapath.
- A mirror/SPAN port on a switch or virtual switch.
- A network TAP placed inline on a physical link; a packet broker receiving traffic from a TAP/mirror.
- A cloud mirror session on a provider-supported network interface.
- A gateway/proxy/service mesh, or interfaces in front of and behind a middlebox.
- A Wi-Fi adapter in monitor mode, only when appropriate and authorized.

Common characteristic: a sensor can only record **packets/frames that actually pass through that point**, within the constraints of throughput, filters, drivers/hardware, protocols, and access permissions.

### 1.2. A Connection Path Has Multiple Observation Angles

```mermaid
flowchart LR
    C["Client"] --> P1["A: client NIC"]
    P1 --> FW["Firewall / NAT"]
    FW --> P2["B: behind firewall"]
    P2 --> LB["TLS reverse proxy / LB"]
    LB --> P3["C: backend NIC"]
    P3 --> S["Backend service"]
```

Suppose a client calls:

```text
https://api.example.test/orders

Client-side tuple:
  192.0.2.20:52134 -> 203.0.113.10:443

After a hypothetical DNAT:
  192.0.2.20:52134 -> 198.51.100.25:443

After an illustrative reverse proxy:
  198.51.100.30:41127 -> 198.51.100.25:8080
```

These are **three hypothetical 5-tuples**. A reverse proxy typically opens a **new** upstream connection rather than simply rewriting headers on the same TCP connection; TLS may be terminated at the proxy and then re-established or forwarded as plaintext upstream depending on the design.

Therefore:

- **A** shows the client sent a request toward the public destination; it does not prove the backend received it.
- **B** shows the packet/flow passed a specific hop; DNAT or an interface change may have already occurred.
- **C** shows the upstream connection to the backend; `source IP`, `source port`, and TLS state may differ.

If you only have A, concluding "the database saw the SYN" is **unfounded**. If you only have C, concluding "the public client presented certificate X" may also be wrong if an LB/proxy terminated TLS upstream.

### 1.3. Four Mandatory Questions Before Capturing

1. **What do I need to prove?** For example, whether the client sent SYN, whether the firewall forwarded it, whether the proxy opened upstream TCP, or whether the server returned SYN-ACK.
2. **Where does the actual path go?** Including DNS, routes, NAT, tunnels, ECMP, LB, proxy, IPv4/IPv6, and the return path.
3. **Which location is likely to see the needed packets?** Does it observe before or after transformations? Does it see both directions?
4. **What risks does capturing introduce?** Authorization, privacy, CPU/disk/port capacity, packet drops, physical link impact, or connection state changes.

Only after answering these four questions should you choose the tool and capture filter.

### 1.4. Direct Observation vs. Inference

| Observed | What You Can State | **What You Cannot Conclude on Its Own** |
|---|---|---|
| Client sends SYN | The stack/network interface emitted or prepared to emit SYN at the measurement point | The server definitely received SYN |
| Server NIC receives SYN | The packet reached the server-side capture point | The application processed the request |
| SYN-ACK sent at server | The TCP stack/proxy responded to SYN at the measurement point | The client received SYN-ACK |
| TLS handshake succeeds at proxy | Both endpoints of **this TLS channel** finished negotiating | Upstream/backend TLS also succeeded |
| HTTP 403 at gateway | The gateway returned an L7 rejection | The L3 firewall dropped the packet |
| Packet not seen | The sensor did not observe the packet under the current configuration | No packet exists on any path |

**A PCAP file is evidence at a single observation point**; it does not on its own pinpoint the root cause at another component outside its field of view.

## 2. Map of Capture Points and Suitable Questions

### 2.1. Capture Point Categories

| Capture Point | Best Suited For | Limitations / Impact |
|---|---|---|
| **Client NIC** | Did the client send DNS/TCP/TLS and receive a response? | Blind to downstream hops; affected by offloads/host stack |
| **Server NIC** | Did the server receive packets and how did it respond? | Blind to packets blocked upstream; may miss localhost app traffic |
| **Firewall/Router interface** | Pre/post-ACL/NAT/route visibility, packet drops | Capturing on a busy device can impact the control/data plane |
| **Switch SPAN** | Traffic traversing mirrored ports/VLANs | Oversubscription, drops/duplicates, missing a direction/path |
| **TAP + broker** | Observing a physical link without enabling full capture on app hosts | Installation and active TAPs can impact the link; sees only traversing path |
| **Hypervisor/vSwitch mirror** | VM-to-VM and same-host overlay workloads if mirrored properly | Port groups/host migration/offloads create visibility gaps |
| **Cloud traffic mirror** | Provider-supported interfaces/network segments | Cost, quotas, encapsulation, source/target limits |
| **Kubernetes Pod namespace** | Container/Pod connections, DNS, local TCP | Requires privileges; hostNetwork, node traffic, eBPF CNI paths differ |
| **Kubernetes node/CNI** | Pod flows, overlay, policy drops, service translation | Sees pre/post-encapsulation differently; must map Pod UIDs |
| **Ingress/egress proxy** | TLS termination, upstream request/response | Proxy opens separate flows; PCAP may only see TLS ciphertext |
| **Wi-Fi monitor-mode adapter** | 802.11 management/control/data frames on a specific channel | Channel hopping, encryption, RF coverage, and privacy |

**There is no "best point" for every incident.** The best point is the location that can test the hypothesis with sufficiently high fidelity and acceptable impact.

### 2.2. Verification Path A → B

```text
Source application
  [A] App process/socket instrumentation
  [B] Source host/Pod interface
   |
  [C] Firewall/virtual switch input
  [D] Firewall/virtual switch output
   |
  [E] Gateway/LB ingress
  [F] Gateway/LB egress
   |
  [G] Destination host/Pod interface
  [H] Destination application logs
```

Choose **two points bracketing the suspected component** if you need to identify where packets disappear or change tuples. For example, C has SYN, D does not have SYN, and firewall logs report DENY → there is evidence of a firewall block. However, if D is an overloaded mirror port, the **absence of SYN at D could still be due to packet loss in the mirror**, so you also need firewall counters/logs/capture status.

### 2.3. When One Point Suffices and When Multiple Points Are Required

**One point is often enough** to verify which IP a source resolver actually sends DNS queries to, inspect local SYN/ACK sequences, or check whether a TLS ClientHello reaches the tested server.

**Multiple points are required** when the question is:

- At which hop was the packet dropped?
- From what to what did NAT translate the source/destination?
- Do client and server observe the same TCP segments?
- Did the load balancer open a new upstream request?
- Is tunnel encapsulation/decapsulation working properly at both ends?
- Is packet loss occurring on the wire or merely dropped by the capture tool?

Do not add capture points just to collect more data; for each point, define the hypothesis and verification goal.

## 3. Packet Path Model: L2/L3/L4, Direction, and Return Path

### 3.1. Packets Can Traverse Asymmetric Paths

```mermaid
flowchart TB
    C["Client"] --> F1["Firewall A"]
    F1 --> S["Server"]
    S --> F2["Firewall B"]
    F2 --> C
```

If the **client → server** path traverses Firewall A while the **server → client** response traverses Firewall B, a SPAN port at A may see only SYN without SYN-ACK. This does not by itself mean the server is unresponsive.

Possible causes:

- ECMP/hashing selects different paths for the two directions.
- Routing policy/VRF and asymmetric WAN routing.
- Failover between two firewalls that do not share session state.
- NAT/load balancer path redirection.
- A VM/Pod moving to another node after rescheduling.

To verify the true handshake, correlate captures at source/destination or across multiple hops using timestamps and appropriate 5-tuples.

### 3.2. Physical Interfaces, Loopback, and Network Namespaces

An application calling `127.0.0.1`/`::1` may generate only loopback traffic within the host or Pod network namespace. Capturing on a physical NIC will not see that request.

In Linux:

- `lo` observes loopback traffic of the **current network namespace**.
- `eth0` inside a Pod is typically a virtual interface of the Pod's network namespace.
- The host-side `veth` peer can see packets before routing/bridging/eBPF policy.
- The `any` interface (when supported by `tcpdump`) aggregates multiple interfaces in the current namespace, but **does not equate to seeing the entire cluster**.

In containers, two containers in the same Pod typically share a network namespace; `localhost` traffic between them can travel over `lo` and bypass external CNI policies applied between two Pods.

### 3.3. VLAN Tags and Layer 2 Details

A capture on a trunk/SPAN/TAP may reveal `802.1Q` VLAN tags, whereas a capture on a VM or host NIC may **not show tags** due to switch stripping or driver/hardware VLAN offloading.

Therefore:

- Not seeing a VLAN header in a PCAP **does not prove** the frame lacked a VLAN tag on the wire.
- Mirror configurations must verify the device's VLAN tag preservation/copy behavior.
- VLAN-related packet filters must match the actual DLT/link-layer format; BPF `vlan` shifts decoding offsets in some implementations.

### 3.4. MTU, Fragmentation, and PMTUD

Packets dropped due to MTU/tunnel overhead may only appear at the hop performing encapsulation. Depending on the capture point:

- The client sees an IP packet sized legally for its local route.
- Tunnel ingress adds outer headers, making the frame exceed the path MTU.
- A router may emit ICMP Packet Too Big/Fragmentation Needed.
- A firewall/ACL may inadvertently block the ICMP required for Path MTU Discovery.

Diagnosing a PMTUD black hole requires inspecting the route/tunnel interface and relevant ICMP responses, not just TCP retransmissions on the client.

### 3.5. NAT and Connection Tracking

```text
Before SNAT:
  10.2.1.10:43512 -> 198.51.100.45:443

After SNAT:
  203.0.113.8:60901 -> 198.51.100.45:443
```

A post-NAT packet capture does not inherently know the workload `10.2.1.10`, and a pre-NAT capture does not necessarily know the actual public tuple. Correlation requires:

- NAT translation/session logs with timestamps.
- Interface/route and packet direction.
- Flow hash/5-tuple, TCP sequence/timing where appropriate.
- Cloud instance/node/Pod identity when available.

Do not treat a shared source NAT IP as proof that multiple services belong to the same workload.

## 4. On-Host Capture: Quick Choice, but Impacts the Subject Under Investigation

### 4.1. Advantages

Capturing directly on the client or server typically:

- Allows inspecting the exact interface/route/network namespace.
- Is useful for TCP/DNS/TLS handshakes and application listeners.
- Does not require SPAN/TAP infrastructure if permissions allow.
- Can tightly filter by host/port/protocol.

However, it consumes **the host's own CPU, kernel buffers, memory, and disk I/O**, so writing a PCAP can contribute to slowing down the service or altering symptoms.

### 4.2. A Host Capture Can Differ from Wire Packets

Effects of network stack/NIC offloading:

- **TSO/GSO:** the OS may pass large TCP/GSO segments to the NIC to split later; host captures can show "unusually large" packets.
- **GRO/LRO:** the NIC/kernel may coalesce multiple received packets; host captures can show payload lengths differing from wire frames.
- **Checksum offload:** some host captures see checksums not yet populated by hardware, causing Wireshark to report "incorrect"; do not assume wire corruption by default.
- **VLAN offload:** VLAN tags may be stripped from frames before packet capture records them.
- **RSS/multi-queue/driver behavior:** kernel receive queues/buffers and packet fanout affect capture drops.

A PCAP showing "TCP checksum incorrect" on a host with checksum offload enabled **does not prove** network packets were corrupted on the wire. Verify the capture point and offload status before concluding.

### 4.3. Do Not Blindly Disable Offloads

In a test environment, disabling offloads may clarify certain deep analyses, but it can also:

- Increase CPU and PPS overhead.
- Alter packetization and network stack behavior.
- Cause performance regressions in production.
- Make measurements unrepresentative of the prior configuration.

**Do not modify `ethtool -K` on systems serving live users** just to get a "pretty" PCAP. Prefer recording offload settings and, when ground truth on the wire is needed, comparing against an independent TAP/SPAN.

### 4.4. Capturing from a Process/Container Does Not Guarantee Attributing the Right Application

In Kubernetes, running `tcpdump` inside a Pod may be prohibited or the container may lack the tool/capability. Using an ephemeral debug container also requires RBAC/Pod Security, can alter resource behavior, and does not on its own prove traffic belongs to a specific process.

Distinguish:

- `tcpdump` sees packets traversing an interface.
- Socket/process telemetry (eBPF/OS) can provide PID/cgroup identity depending on the tool.
- Application logs/traces can provide request IDs/transactions.

Do not blindly attribute packet captures on a shared host to a specific process solely based on the node's source IP.

## 5. Switch SPAN/Port Mirroring: Off-Host Capture Without Guaranteeing Every Packet

### 5.1. How Does SPAN Work Conceptually?

**SPAN (Switched Port Analyzer)**, port mirroring, or a similar mirroring mechanism copies traffic from one or more source ports/VLANs to a destination monitoring port.

```mermaid
flowchart LR
    A["Client"] --> S["Switch"]
    S --> B["Server"]
    S -. "Mirror copy" .-> M["Monitoring NIC / sensor"]
```

Strengths:

- No need to install capture tools on application hosts.
- Can centralize observation of multiple trunks/ports simultaneously.
- Useful for spotting L2/L3 packet anomalies and confirming frames traverse the switch.
- Sensors can record data and analyze outside production application processes.

Key caveat: the SPAN destination port receives a **copy** of traffic, not the original data plane path. A dropped copy **does not necessarily drop the packet forwarded to the server**, and a complete PCAP on SPAN **does not prove** the server application processed the payload.

### 5.2. Oversubscription Causes Lost Copies

Suppose:

```text
Source A:  700 Mbit/s
Source B:  600 Mbit/s
Mirror output link: 1 Gbit/s

Offered aggregate (simplified): 1.3 Gbit/s
Available mirror link:         1.0 Gbit/s
```

When both flows carry traffic simultaneously under this mirror configuration, the SPAN destination can become **oversubscribed**. The device may drop **mirrored copies** even while production traffic continues operating normally. If traffic is mirrored in both ingress and egress directions across multiple interfaces, the total mirrored volume can be even larger than expected useful traffic.

This scenario illustrates capacity constraints without guaranteeing every switch handles drops identically; actual behavior depends on ASIC, buffers, port configuration, filtering, and mirror priority.

### 5.3. Duplicate Copies and Direction

If mirroring both directions on a trunk alongside its associated access ports:

- A single frame may be seen **twice** across ingress/egress source ports.
- Mirroring both an uplink and an access port can duplicate the same traffic.
- Mirroring only ingress can miss server responses.
- Mirroring multiple VLANs can inadvertently capture sensitive data outside scope.

When counting packets or computing TCP retransmission rates from SPAN, you must exclude **mirror duplicates** before concluding the network actually retransmitted.

### 5.4. SPAN Can Distort Ordering/Timestamps

Some devices mirror traffic after switching/queue processing; copies enter a separate queue and may be reordered/dropped or receive timestamps upon reaching the collector rather than hardware timestamps when traversing the production link.

If high-precision microsecond latency or packet ordering analysis is required, evaluate:

- Timestamp source and accuracy.
- Mirror/capture path latency.
- Packet loss at mirror source/destination.
- NIC hardware timestamps and synchronized clocks.
- Differences between observed arrival order and wire order.

Do not use PCAP timestamps from two unsynchronized sensors to infer accurate **one-way latency**.

### 5.5. Mirroring VLANs/Trunks/Routed Interfaces

A switch may support mirroring by port, VLAN, ACL, or routing context. However:

- Traffic between two VMs on the **same hypervisor/vSwitch** may never reach the physical switch.
- Traffic tunneled/encapsulated across an underlay may only expose outer headers.
- An ASIC may mirror before or after ACL/QoS/VLAN transformations, depending on the platform.
- Source traffic not traversing the selected port/VLAN will not appear.

Map the **actual data path** and verify mirror scope using an identifiable lab flow.

### 5.6. Safe Actions Before Configuring a Mirror

1. Document source ports/VLANs/directions and owner.
2. Measure peak/pps of source traffic, not just average Mbps.
3. Verify mirror destination port capacity and sensor NIC/disk.
4. Restrict scope/time/payload; consider packet broker filtering.
5. Confirm no impact on production services or switch functions.
6. Monitor drop/queue counters on mirror/sensor if the platform exposes them.
7. Set a timeout/expiry on the mirror session and review data retention.

Do not leave a "temporary" mirror session recording all traffic across multiple VLANs for months simply due to forgotten cleanup.

## 6. Network TAP: Physical Link Observation and Infrastructure Trade-offs

### 6.1. A TAP Is Not Equivalent to SPAN

A **Network TAP (Test Access Point)** is placed inline on a transmission path to supply a copy of signals/traffic to monitoring equipment. Several types exist:

- Passive optical TAPs splitting optical signals.
- Electrical TAPs with pass-through/monitor port mechanisms.
- Aggregation TAPs combining both directions into a single monitor port.
- Regeneration TAPs replicating copies to multiple monitoring tools.
- Active TAPs/packet brokers offering filtering/selection/timestamping functions.

Not all TAPs are purely passive or unpowered. Failure impact, optical budget, bypass behavior, redundancy, and link negotiation **depend on device design**.

### 6.2. Visualizing a TAP Path

```mermaid
flowchart LR
    A["Firewall"] --> T["Inline TAP"]
    T --> B["Core switch"]
    T -. "Monitor A→B" .-> M1["Capture RX1"]
    T -. "Monitor B→A" .-> M2["Capture RX2"]
```

With a dual-monitor TAP, the sensor can observe both directions **separately**. If a TAP aggregates into one output, verify capacity and duplicate behavior.

### 6.3. What Does a TAP Gain Over SPAN?

Under appropriate hardware conditions, a TAP can:

- Observe traffic on a **specific physical link** with higher fidelity than an overloaded SPAN.
- Avoid having the switch clone packets at the SPAN source.
- Support packet loss/ordering analysis when paired with proper timestamping.
- Keep both directions separate to avoid directional confusion.

However, **a TAP does not by itself guarantee zero packet loss end-to-end**:

- Sensor NICs or disks can still drop packets.
- Monitor outputs can still saturate.
- Aggregators/brokers may filter, sample, or reorder.
- A TAP on link A does not see link B/ECMP paths or internal cloud paths.

### 6.4. Impact When Installing a TAP

Even a passive optical TAP introduces **optical attenuation**, requiring a sufficient optical power budget. Installing or re-cabling can cause a **link interruption** without proper bypass architecture or cutover procedures. Active devices have power, firmware, and failure modes.

Pre-change production checklist:

- Optical TX/RX levels, cable/connector types, compatibility, and link margin.
- Speed/duplex/auto-negotiation with electrical equipment.
- HA links/maintenance window, rollback plan, and responsible owner.
- Do monitor ports have sufficient throughput and clock/timestamp precision?
- Fail-open/fail-safe/bypass semantics for the specific selected model.
- Impact on routing adjacency, LACP, stateful firewall sessions, and SLOs.

**Do not ask learners to unplug/replug production cables just to "get a clearer capture."** Practice exercises should use a test link/virtual lab with change authorization.

### 6.5. TAPs/Packet Brokers Also Require Data Policies

A packet broker can filter L2–L4, deduplicate, slice payloads, and distribute traffic to multiple sensors. However, packet broker administrators can see sensitive metadata or payloads.

Required controls:

- Admin AuthN/AuthZ for the broker.
- Separate monitoring VLAN/VRF and ACLs for mirrored traffic.
- Restrict data delivery to approved sensors.
- Redact/mask/slice where appropriate, but never assume keeping only 96 bytes eliminates all PII.
- Encrypt traffic if monitoring copies must traverse untrusted networks.
- Audit access and changes to filters/mirror mappings.

## 7. Intermediary Devices: Firewalls, NAT, IPS, VPN, and Load Balancers

### 7.1. When Two Points Before and After Enforcement Are Needed

```mermaid
flowchart LR
    A["Client / Source"] --> P1["Capture IN"]
    P1 --> F["Firewall / IPS / NAT"]
    F --> P2["Capture OUT"]
    P2 --> B["Backend / Destination"]
```

A connection failure across a firewall could mean:

1. The packet never reached firewall ingress.
2. The packet reached ingress but was dropped by policy/routing/IPS.
3. The packet exited egress but was dropped at a downstream hop.
4. The response took a different path or was rejected by stateful policy.

To decide, compare **before/after** captures alongside rule/session counters, forwarding paths, and timestamps. If capturing directly on a security appliance risks high CPU, prefer logs/counters or an authorized external TAP first.

### 7.2. NAT Changes L3/L4 Identity

Example:

```text
Client → public VIP:
  192.0.2.20:52910 -> 203.0.113.10:443

Firewall DNAT:
  192.0.2.20:52910 -> 198.51.100.25:443

Firewall SNAT (if policy applies):
  198.51.100.5:61510 -> 198.51.100.25:443
```

Correlating packets between two capture points requires knowing **both DNAT and SNAT**. Captures with different tuples do not prove two distinct client requests; conversely, proxies can create an entirely separate second flow with different TCP sequence numbers.

### 7.3. IDS/IPS Differ in Observation Point

- **Passive IDS** typically receives mirrored/TAP traffic and raises alerts; it **does not directly drop original traffic** unless integrated with an active response.
- **Inline IPS** can inspect/block traffic traversing its enforcement path, though throughput/latency, bypass, and fail-mode behavior must be evaluated.
- **Network detection and response (NDR)** can analyze flows/metadata/traffic copies and respond through approved integrations.

A sensor seeing a packet with a malicious signature does not necessarily mean the packet reached the application. An IPS `BLOCK` log does not prove data was persisted on the server. Determine whether the sensor sits before or after the enforcement point and correlate with backend logs.

### 7.4. VPN/IPsec/WireGuard: Capturing Outside vs. Inside the Tunnel

```mermaid
flowchart LR
    C["Client LAN"] --> V1["VPN endpoint A"]
    V1 -->|"Encrypted tunnel"| WAN["Untrusted network"]
    WAN --> V2["VPN endpoint B"]
    V2 --> S["Server LAN"]
```

For an IPsec site-to-site VPN:

- Capturing **on the WAN interface** may primarily show ESP packets or UDP encapsulation (NAT-T), hiding inner application TCP/HTTP.
- Capturing **inside the tunnel/after decryption** may reveal inner source/destination/IP payloads subject to permissions and VPN endpoint design.
- With WireGuard, outside the tunnel typically shows encrypted UDP packets, while the logical interface can show inner IP packets.

If capturing outside the tunnel shows no `TCP/443` to an internal server, **do not conclude** the client failed to send HTTPS; inner TCP may reside inside the encrypted tunnel.

Do not attempt to capture or decrypt user traffic simply because you have firewall privileges. Decryption/payload inspection must have a business purpose, valid authorization, and data handling controls.

### 7.5. TLS Termination/Re-encryption at a Load Balancer or Proxy

```text
Client -- TLS #1 --> Gateway
Gateway -- TLS #2 or HTTP --> Backend
```

TLS channel #1 and TLS channel #2 may:

- Use different certificates/CAs/SNIs.
- Have different handshake timestamps.
- Use different source/destination addresses and ports.
- Enforce different authorization policies.

Capturing on the gateway's external interface reveals **client-facing** TLS; capturing on the backend interface reveals **upstream** traffic. If upstream uses plaintext HTTP, that does not mean client-side TLS does not exist.

### 7.6. One Direction Dropped by a Stateful Firewall

A stateful firewall can drop responses when request and response traverse two different firewalls without synchronized session state. A capture at the source may show repeated SYN retries; a capture at the server may show SYN and SYN-ACK.

A valid explanation requires capturing the return direction or inspecting firewall state/event counters, not relying solely on a server-side PCAP. **TCP retransmissions alone do not pinpoint the exact hop causing drops.**

## 8. Virtualization and SDN: Traffic May Never Touch a Physical NIC

### 8.1. VM-to-VM on the Same Host

```mermaid
flowchart TD
    subgraph H["Hypervisor host"]
      A["VM A"] --> SW["Virtual switch"]
      SW --> B["VM B"]
    end
    SW -. "Does not necessarily traverse" .-> PN["Physical NIC / external switch"]
```

If two VMs communicate internally across the same vSwitch/host overlay datapath, a physical switch SPAN **may see nothing**. To inspect this path, use:

- Captures inside VM A/B, or
- Product-supported vSwitch/virtual NIC mirroring, or
- Hypervisor/SDN flow logs/counters.

Host migration, distributed vSwitch port bindings, and offloads (SR-IOV/DPDK/SmartNIC) can alter the packet path. Capturing on a vSwitch that no longer hosts a VM after migration will also lose visibility.

### 8.2. SR-IOV, DPDK, and Hardware Offloads

Some workloads use hardware virtual functions or userspace datapaths to boost throughput; traffic can bypass kernel hooks or virtual-switch mirrors under certain configurations.

When investigating:

1. Identify the interface type and driver.
2. Determine whether traffic traverses the kernel stack or a DPDK/hardware datapath.
3. Verify which tools/providers support mirroring/counters at that location.
4. Use source/destination captures or NIC hardware telemetry if needed.

Do not assume `tcpdump -i any` on a hypervisor sees **all** traffic traversing a DPDK userspace datapath.

### 8.3. Overlay/Tunnel Encapsulation

```text
Inner packet:
  Pod A 10.244.1.10 → Pod B 10.244.2.20  TCP/8080

Outer VXLAN example:
  Node A 10.0.1.10 → Node B 10.0.2.20  UDP/4789
```

Capturing on an underlay link may reveal **outer node IPs/UDP tunnel** traffic without showing Pod IPs if the tool does not decode the inner layer; capturing inside a Pod or at an appropriate bridge/CNI hook can expose inner packets.

Do not assume VXLAN/Geneve encapsulation provides encryption: it is typically **encapsulation**, not confidentiality/integrity equivalent to TLS/IPsec. When traffic is inside an encrypted tunnel, inner headers/payloads may be unavailable at external observation points.

### 8.4. Virtual Switch Mirroring Also Has Performance Impact

Mirroring traffic via a virtual switch requires copying packets/buffers and forwarding them to a sensor VM; this can increase:

- Host CPU/memory bandwidth.
- vSwitch queue pressure.
- Virtual NIC PPS.
- East–west host/network bandwidth if the sensor resides on another node.
- Sensor storage throughput.

Monitor both **production VM SLOs** and **capture completeness**. A CPU-starved sensor VM dropping packets at its mirror output does not mean the production source suffered packet loss.

## 9. Cloud Traffic Mirroring: Where Can You Look and What Is the Cost?

### 9.1. No Permission to SPAN the Entire Cloud Fabric

In public cloud environments, the network underlay is operated by the provider; customers generally **cannot install physical TAPs** on the fabric or arbitrarily mirror every interface. Instead, you can use:

- Traffic mirroring on supported network interfaces/VMs.
- Host/guest packet capture inside an instance/container.
- Managed gateway/firewall flow logs.
- VPC/VNet flow logs.
- Load balancer/CDN/ingress access logs.
- Application/service mesh metrics and traces.

**Service names, supported ENI/NIC types, filters, quotas, zone constraints, and billing vary by provider.** Check the documentation and quotas of your exact deployment environment rather than assuming AWS/Azure/GCP features have one-to-one semantics.

### 9.2. Cloud Mirror Source/Target

```mermaid
flowchart LR
    A["Workload NIC source"] --> B["Cloud virtual network data path"]
    B --> C["Normal destination"]
    B -. "Mirrored packet copy, often encapsulated" .-> D["Mirror target / sensor"]
```

The capture point may sit at the workload NIC/virtual network scope rather than along the entire routing/transit path. Packets that:

- Are handled via guest OS loopback.
- Traverse a provider-managed service component outside mirror scope.
- Are dropped before the mirror hook.
- Are hardware-offloaded in ways the product does not mirror.

may not appear in the mirrored PCAP. Verify with lab traffic and independent telemetry sources.

### 9.3. Packet Mirror Tunnel/Encapsulation

Cloud mirroring may encapsulate copies into tunnel packets (for instance, a VXLAN/GRE-like mechanism depending on provider). When the sensor receives them:

```text
Outer packet:
  mirror source host/fabric → mirror target
  tunnel headers

Inner packet:
  original workload source → destination
```

Proper analysis requires decapsulating and preserving source interface/observation domain metadata. Filtering only by the original destination IP on the **outer interface** with a tunnel-unaware BPF filter may yield empty results even while mirrored packets are arriving.

### 9.4. Cost and Quota Impact

Cloud mirroring can incur:

- Charges per mirrored packet/byte or service resource, depending on provider.
- Cross-zone/region data-transfer charges if sender/target span AZs/regions.
- CPU/network load on the sensor VM.
- Storage and logging costs.
- Extra egress bandwidth/queue pressure/quotas.
- Security exposure when copies contain tenant data/secrets.

**Monitoring capture cost is part of monitoring the change.** A full 10 Gbit/s capture running for hours can consume massive resources and budget, even if application traffic is barely affected.

### 9.5. Flow Logs Do Not Fully Replace Mirroring

Cloud flow logs typically provide 5-tuple/bytes/action/time with aggregation and some latency; they are well suited for capacity/forensics, but cannot prove exact TCP retransmission timing or payloads. Mirroring/PCAP provides finer detail at the capture point, but lacks source workload IAM/user context without enrichment.

When the goal is verifying a **security group rule action**, audit/flow logs may be better than PCAP. When inspecting a **TLS handshake sequence** or TCP flags/timing, packet mirroring or host capture may fit better, with privacy guardrails.

## 10. Kubernetes: Capture Points Across Pod, Node, CNI, Service, and Mesh

### 10.1. A Packet May Traverse Multiple Layers

```mermaid
flowchart LR
    P1["Pod A eth0"] --> V1["Host veth / CNI"]
    V1 --> R["Service translation / routing"]
    R --> O["Overlay or host fabric"]
    O --> V2["Destination CNI / veth"]
    V2 --> P2["Pod B eth0"]
```

Actual paths vary by CNI (eBPF, iptables, IPVS, native routing, VXLAN/Geneve), Service type, node placement, network attachments, and versions. The diagram simply locates **multiple points where a packet can change shape or be dropped**.

### 10.2. Capturing in the Pod Network Namespace

**When Pod A calls Pod B directly**, capturing on Pod A's `eth0` shows packets leaving the Pod; on Pod B's `eth0` it checks whether packets reached Pod B.

**When Pod A calls a Kubernetes Service**, two views may appear:

```text
Application destination:
  orders-api.commerce.svc.cluster.local:80
DNS response:
  Service ClusterIP (example) 10.96.10.20

Actual destination Pod:
  10.244.2.30:8080
```

In some CNIs, destination IP/port translation happens before or after a specific capture hook. Therefore, do not assume Pod-side and node-side PCAPs share the exact same tuple. When testing NetworkPolicy, understand the CNI's policy enforcement semantics and NAT stage.

### 10.3. Capturing at the Node/Host

On a node, you may encounter:

- The Pod's host-side `veth` peer.
- A bridge interface (if used).
- An overlay tunnel interface.
- A physical NIC.
- eBPF/XDP datapath counters.
- Host-level forwarding/conntrack state.

If a packet is dropped by the CNI **before the chosen capture point**, you may not see it. If `tcpdump -i any` displays the same packet multiple times across interfaces in the same namespace, that may reflect observing the packet at **multiple stages**, not wire retransmissions.

### 10.4. Ephemeral Debug Containers and Privileges

Minimal container images often omit `tcpdump`. A properly configured ephemeral debug container can help observe a Pod network namespace, but requires RBAC, Pod Security, appropriate capabilities/privileges, and operations team approval.

**Risks:**

- Creating an ephemeral container alters the Pod's resource footprint.
- It may expose internal traffic/secrets.
- The tool may not be able to access host CNI interfaces.
- Security policies may prohibit packet sockets/capabilities.
- Container/Pod names or namespaces may change after rescheduling.

Prefer **CNI flow logs, service mesh telemetry, proxy counters, and application traces** first if they answer the question. Only add full PCAP when packet-level evidence is truly needed.

### 10.5. `hostNetwork` and Intra-Pod Traffic

If a Pod uses `hostNetwork: true`, its network namespace is the host namespace. Running `tcpdump` inside the container can observe **host interfaces** if permitted, expanding sensitive data scope.

Two containers in the **same Pod** share a network namespace; `localhost` traffic between them may traverse only `lo` and never appear on the node's physical NIC or service mesh overlay.

### 10.6. Service Mesh Sidecar and Ambient Mode

**Sidecar:** application → local Envoy → mTLS Envoy-to-Envoy → destination Envoy → app. Capturing on the app-side Pod interface may see local plaintext or loopback traffic, whereas capturing on the network path between nodes sees ciphertext.

**Ambient:** ztunnel typically handles L4 mTLS/tunneling; waypoint handles L7 for enrolled/routed traffic. Capturing at the node physical NIC may see tunnel traffic, while proxy telemetry can log service/request context unavailable in outer-tunnel PCAPs.

Do not infer **JWT subject or application HTTP method** from an outer encrypted flow record without L7 telemetry. Do not assume all traffic traverses a waypoint if the Service/workload is not enrolled and the capture point does not lie on that path.

### 10.7. Pod UID and Timestamp Correlation

```text
08:00 Pod frontend-a UID=A gets 10.244.1.10
08:30 Pod frontend-a terminated
08:31 Pod batch-b UID=B gets 10.244.1.10
```

If a PCAP at 08:05 shows `src=10.244.1.10`, you cannot run `kubectl get pods` at 09:00 to attribute the flow to `batch-b`. You need event-time **Pod UID/IP assignment/node/service account** history and synchronized clocks.

### 10.8. In Kubernetes, Flow Monitoring Does Not Equal Packet Capture

CNI telemetry can:

- Log policy allow/deny verdicts.
- Enrich source/destination Pod metadata.
- Sample/aggregate flows.
- Count packets/drops or capture headers at a hook.

It does not necessarily retain every packet byte, TCP sequence, and timing like PCAP. **Collect only the detail needed for the question**, rather than increasing payload capture simply because a tool supports it.

## 11. Wi-Fi Capture: Capture Points Tied to Channel, Location, and Frame Type

### 11.1. Differences from Wired Ethernet

In Wi-Fi, a receiver must be **within radio coverage and tuned to the right channel/bandwidth** to observe the relevant frames. A laptop associated with an AP normally operates in managed mode; observing raw IEEE 802.11 management/control/data frames typically requires **monitor mode** and a supporting adapter/driver.

Not all adapters support monitor mode or expose radiotap metadata identically.

### 11.2. Observation Vantages

| Capture Point | Typically Sees | Does Not See by Default |
|---|---|---|
| On Wi-Fi client (managed mode) | The client's own IP traffic after driver processing | Raw frames of other clients/channels |
| Monitor-mode adapter near AP | Frames on the listened channel, plus RF metrics if driver supports | Frames on other channels/hidden nodes/out of range |
| AP/controller telemetry | Associations, RSSI/SNR, retries, roaming, authentication | Full payloads of all users or external RF evidence |
| Wired side of AP | Ethernet/IP traffic after wireless bridging/tunneling | Full 802.11 management frames/radio details |

### 11.3. Channel Hopping and Loss of Completeness

A monitor-mode adapter continuously hopping channels can miss frames while listening on another channel. With multi-radio APs, 2.4/5/6 GHz clients, and varying channel widths, choose appropriately configured sensors/adapters.

Therefore, **not seeing an EAP frame** in a monitor-mode capture does not prove the authentication message was never sent. Correlate with AP/controller logs/RADIUS events and single-channel captures at the exact time.

### 11.4. Encryption and Privacy

WPA2/WPA3 protects data according to configuration, but does not hide all metadata. 802.11 PCAPs can contain MAC identifiers, SSIDs, management frames, timing, and traffic patterns. Do not capture/decrypt out-of-scope user traffic; never request production Wi-Fi keys to create examples.

### 11.5. Enterprise Wi-Fi Scenario

When a client reports strong signal but cannot access the network:

```text
RF visibility:
  Association / retries / roaming

Authentication:
  802.1X/EAPOL exchanges, AP and RADIUS outcomes

Network:
  DHCP, ARP/ND, DNS, VLAN/ACL

Application:
  HTTPS/TLS success, user journey
```

Checking **AP/controller/RADIUS logs** for authentication and a **client-side capture** for DHCP/DNS can be safer and more effective than mirroring an entire office's Wi-Fi traffic.

## 12. Pre/Post-TLS and QUIC: Understanding Visibility Limits from Encryption

### 12.1. Where Is TLS Observed?

```mermaid
flowchart LR
    C["HTTPS client"] --> E1["External wire capture: ciphertext"]
    E1 --> G["TLS terminating gateway"]
    G --> E2["Internal side: HTTP or re-encrypted TLS"]
    E2 --> A["Application"]
```

A capture point on the client ↔ gateway wire can see TCP/TLS metadata, packet sizes, timings, IP addresses, and partial handshake fields depending on protocol/features. It **cannot read HTTP request bodies** when TLS is properly established.

TLS 1.3 encrypts more handshake messages than older versions; ECH (Encrypted ClientHello), if deployed, can further conceal the target server name in ClientHello. Do not assume SNI is always visible or that the certificate chain can always be observed in plaintext from PCAP alone.

### 12.2. HTTP/2 and HTTP/3/QUIC

- HTTP/2 typically multiplexes multiple streams over a single TLS connection; one TCP 5-tuple does not equal one HTTP request.
- HTTP/3 uses QUIC over UDP, encrypting handshake/transport details and supporting connection migration; the IP/port tuple can change while a QUIC connection remains active.
- Passive network sensors cannot necessarily read request URLs, user identities, or application errors from ciphertext.

When L7 investigation is required, prefer **gateway access logs, service mesh telemetry, and application traces** over trying to "find HTTP paths" inside an encrypted PCAP.

### 12.3. Decryption Creates a New Security Boundary

A TLS inspection proxy can decrypt and re-encrypt traffic under an approved design, but doing so:

- Changes trust boundaries and certificate handling.
- Increases the risk of exposing credentials, payment/health data, or private payloads.
- Can affect mutual authentication, pinning, and protocol compatibility.
- Increases CPU/latency/resource demands.
- Must comply with purpose, scope, and privacy/legal requirements.

**Never instruct exposing session secrets or disabling TLS** just to obtain a readable PCAP. When packet-level data outside a tunnel is insufficient, use authorized endpoint/proxy metadata.

### 12.4. Beware of "Plaintext at the Backend"

If a proxy terminates TLS and sends plaintext HTTP to the backend, an internal capture may contain:

- Session cookies.
- Bearer tokens.
- Authorization headers.
- Request/response payloads, PII, or secrets.

This can be the **highest data-risk point** even inside a private subnet. Restrict captured content with BPF/snaplen, access controls, redaction, and approved retention. **A 96-byte snaplen does not guarantee excluding secrets**: cookies/headers can still fit in short packets, and metadata itself can be sensitive.

## 13. How Capture Impacts CPU, Memory, Disk, Network, and Latency

### 13.1. There Is No "Free" Packet Capture

To write a PCAP, the system generally must:

1. Receive or copy the packet/frame at a capture hook.
2. Evaluate the capture filter.
3. Place the packet or metadata into memory/ring buffers.
4. Transfer data from kernel/device to the process/collector.
5. Timestamp, serialize, and write to a file/stream.
6. Optionally forward copies to a remote sensor or perform further analysis/decryption.

The cost of each step depends on the technology: libpcap/AF_PACKET, AF_XDP, DPDK, eBPF, NIC hardware capture, switch mirroring, cloud fabric, or packet broker. **Do not assume every tool or hook carries the same cost on every device.**

### 13.2. Four Critical Limits

| Limit | Symptom | What to Measure |
|---|---|---|
| **CPU/PPS** | Capture process or host CPU spikes, packet processing lag | CPU utilization, per-core saturation, packets/s |
| **Buffer/memory** | Kernel ring/packet socket overflows | Capture drop counters, buffer occupancy if available |
| **Storage I/O** | Disk queue grows, write stalls, filesystem fills up | Disk throughput/latency/free space |
| **Network mirror path** | SPAN/TAP/cloud mirror output saturates | Mirror drops, target NIC drops, tunnel packet loss |

On firewalls/routers, there is also the risk of **packet capture enabled on the control-plane CPU** slowing down route control processes or failover. If the device supports vendor-approved hardware captures/counters or an external TAP, prefer those for production.

### 13.3. High-Volume Small Packets Cause High PPS

Two flows at 1 Gbit/s with different packet sizes can involve vastly different packets/s rates. With small packets, per-packet processing overhead is higher and capture tools drop packets more easily due to CPU/interrupt rates even without higher throughput.

Do not rely solely on Mbps to size sensor capacity. Test **PPS, packet size distribution, burstiness, and concurrent flows**.

### 13.4. PCAP Size Grows Rapidly

Suppose a capture point sees an average of 1 Gbit/s **and writes every corresponding byte** for 10 minutes:

\[
1{,}000{,}000{,}000\ \mathrm{bit/s}
\times 600\ \mathrm{s}
\div 8
= 75{,}000{,}000{,}000\ \mathrm{bytes}.
\]

That is **roughly 75 GB (decimal)** before format/timestamp/metadata overhead and before any difference between on-wire bytes and captured bytes. This is a **rough estimate**; actual size depends on snaplen, capture filters, VLAN/tunnel headers, frame padding, link utilization, and file format.

Capacity planning examples:

| Average Traffic Rate | 1 Minute | 10 Minutes | 60 Minutes |
|---|---:|---:|---:|
| 100 Mbit/s | 0.75 GB | 7.5 GB | 45 GB |
| 500 Mbit/s | 3.75 GB | 37.5 GB | 225 GB |
| 1 Gbit/s | 7.5 GB | 75 GB | 450 GB |
| 10 Gbit/s | 75 GB | 750 GB | 4.5 TB |

Figures represent **nominal bit rate × duration**, not a guarantee that the resulting PCAP file will match that column exactly. Bidirectional mirroring, tunnel headers, or mirror duplicates can substantially change total capture size.

### 13.5. What Do Snaplen and Packet Count Limit?

**Snapshot length (`snaplen`)** limits the maximum bytes recorded per packet. For example:

```text
Full packet: 1500 bytes
Snaplen:       96 bytes
Captured:      96 bytes (plus per-record metadata)
```

A short snaplen retains L2/L3/L4 headers and some context using less space. However:

- Extension headers/VLAN/tunnels can consume all 96 bytes, cutting off inner headers.
- TLS records/HTTP payloads become insufficient to parse.
- The PCAP can still contain sensitive data.
- Large packets are **truncated by capture settings**, not by network truncation.

Thus snaplen is a **trade-off between evidence and privacy/storage**, not a universally "safe" setting for every protocol.

### 13.6. Ring Buffers and File Rotation

An operationally sound capture should include:

- Bounded memory/ring buffers.
- A duration or packet-count stop condition.
- Bounded file size + bounded file count.
- Disk quotas and filesystem health checks.
- A verified kill switch/stop command.
- Dropped-by-kernel/dropped-by-interface metrics where supported.
- File access permissions and cleanup/retention.

**Rotating by file size alone without capping the number of files can still fill the disk.** For tools with `-C`/`-W` or similar options, verify exact semantics, path, and quotas before running.

### 13.7. Monitor SLOs Concurrently in Production

During an authorized capture, monitor:

```text
Before capture:
  host CPU, memory, network PPS/throughput
  p95/p99 service latency
  disk free space, I/O latency
  packet drops at interface/CNI/mirror

During capture:
  same metrics + capture drop counters + PCAP growth

After capture:
  same metrics + successful cleanup
```

If p99 latency rises or disk approaches capacity, stop the capture at agreed thresholds. **Do not sacrifice availability just to collect more evidence** when lower-impact alternatives exist.

### 13.8. Impact on Firewalls, VPNs, and Wi-Fi APs

Some devices have dedicated forwarding CPUs/accelerators. Enabling capture/debug may:

- Punt packets from the ASIC to the CPU.
- Compete for CPU between TLS/IPsec processing and capture.
- Saturate storage/management planes with log volume.
- Force a Wi-Fi AP to switch channels or radio modes during specialized captures, disrupting clients.

Do not run vendor "capture all packets" debug commands on core firewalls/routers without understanding the mode, supportability, and rollback plan.

## 14. Choosing Filters and Granularity: Capture Filters vs. Display Filters

### 14.1. Capture Filters (BPF/libpcap)

A capture filter reduces the packets delivered to user space or written to disk **at capture time**. For example with `tcpdump`:

```bash
# Illustrates BPF syntax only; replace with an authorized lab IP.
tcpdump -i eth0 -nn -c 100 \
  'host 192.0.2.10 and tcp port 443'
```

This command requests only TCP packets with one endpoint IP `192.0.2.10` and port 443 on interface `eth0`, capped at 100 packets. It does **not** prove traffic actually exists, and it can miss DNS, ICMP errors, outer VPN encapsulation, or QUIC UDP/443 belonging to the investigated connection.

### 14.2. Wireshark Display Filters

Display filters are applied when reading a PCAP or viewing already-captured packets:

```text
tcp.port == 443
ip.addr == 192.0.2.10
dns
tcp.analysis.retransmission
```

They differ in syntax and semantics from BPF; for example:

```text
BPF capture filter:    tcp port 443
Wireshark display:     tcp.port == 443
```

**A display filter cannot recover packets discarded by a capture filter, lost at a mirror, or never reaching the capture point.**

### 14.3. Overly Narrow Captures Hide Root Causes

Filtering only `tcp port 443` can miss:

- DNS queries preventing HTTPS from starting.
- ICMP Fragmentation Needed/Packet Too Big.
- TCP to a different upstream port behind a proxy.
- QUIC UDP/443.
- VXLAN outer UDP/4789.
- ARP/ND resolving the L2 gateway.

Formulate the **hypothesis before filtering**:

| Question | Suitable Initial Filter | Supporting Evidence |
|---|---|---|
| Did the client send DNS? | `port 53` and resolver IP | For DoH/DoT, endpoint/proxy logs are needed |
| TCP handshake to IP/port? | `host X and tcp port Y` | ICMP, routes, firewall policy logs |
| HTTPS over TCP? | `tcp port 443` matching actual endpoint | DNS, TLS proxy logs, NAT mappings |
| QUIC/HTTP3? | `udp port 443` matching actual endpoint | Application/QUIC logs |
| VPN traffic on WAN? | ESP / exact VPN UDP tunnel ports | Inner capture at endpoint |
| CNI VXLAN? | `udp port 4789` if VXLAN is actually used | Inner interface/CNI flow telemetry |
| PMTUD issue? | Relevant ICMP/ICMPv6 path errors | Source/destination packets, MTU settings |

### 14.4. Choosing `-nn` and Name Resolution

`tcpdump -nn` avoids resolving hostnames/port names in output, which helps:

- Reduce extra DNS traffic generated by the tool itself.
- Preserve numeric addresses/ports for NAT comparison.
- Avoid hostname confusion from unstable reverse DNS mappings.

However, IP addresses and ports can still be sensitive data. Mask/redact them in reports when specific identities are unnecessary.

### 14.5. Decoding the Correct Link-Layer Type

PCAPNG can contain multiple interfaces and timestamp resolutions. Linux `any` can emit Linux cooked capture framing rather than raw Ethernet frames with MAC/VLAN headers as seen on a physical NIC. A display filter referencing `eth.src` may fail if Ethernet headers are not present in the expected format.

Record the **DLT/link-layer encapsulation**, interface name, and expected packet format in capture notes.

### 14.6. Choosing Header-Only vs. Full Payload

| Capture Level | Suitable For | Risks |
|---|---|---|
| Flow metadata | Who talked to whom, timing, bytes | Lacks TCP sequence-level detail |
| Packet headers/short snaplen | TCP flags, fragmentation/RTT at capture point, network diagnosis | Misses payload; still contains PII/identifiers |
| Full packet bytes | Deep protocol forensics when truly needed | Sensitive data, heavy disk/CPU/storage footprint |
| Application/proxy logs | HTTP status/identity/path under controlled schema | May miss underlying packet loss |

Limiting payload aligns with **data minimization**, but verify that snaplen suffices for the investigative question. Changing snaplen mid-test requires clear documentation.

## 15. Safe Lab Capture: From Inspection to Bounded PCAP Writing

The commands below are **guidance**, not executed during lesson authoring. Use only on authorized hosts/containers or controlled lab networks with verified interfaces and targets.

### 15.1. Inspect Before Capturing

```bash
# Read-only checks on a Linux lab host.
ip -br address
ip route
ip -6 route
ss -ltn

# If ethtool is available (may require appropriate read permissions):
ethtool -k eth0
ethtool -S eth0
```

Before choosing `eth0`, verify the **actual** interface in use. With VPNs/VRFs/containers/veths, `eth0` may not be the observed network path. When unsure, check routes and the source network namespace first.

### 15.2. Tiny Console Capture

```bash
# Captures at most 30 matching packets; does not write a file.
# Use only lab IP/port targets.
sudo tcpdump -i eth0 -nn -c 30 -s 96 \
  'host 192.0.2.10 and tcp port 443'
```

Never run a capture **without `-c` or a duration limit** and leave it running indefinitely on a busy server. Console output itself can expose sensitive metadata; never paste raw logs into public tickets.

### 15.3. Saving to File in a Test Environment

```bash
# Illustrative only: lab directory must exist with quotas and restricted permissions.
# Packet count bounded. Replace with valid target IP/interface.
sudo tcpdump -i eth0 -nn -s 96 -c 1000 \
  -w /var/tmp/lab-capture.pcap \
  'host 192.0.2.10 and tcp port 443'
```

This file may contain metadata/short payloads requiring protection; **the path and filename are illustrative, not outputs created by this lesson**. Ensure you do not write to a production filesystem lacking space. For longer captures, configure rotation, quotas, and explicit stop criteria per tool/version. Note that `-c 1000` only caps **matching packets**, not **wait duration**: if no matching traffic arrives, the process can keep running; set an explicit time limit or separate stop procedure.

### 15.4. Reading Back a Capture File

```bash
# Only on a legitimately created lab file.
tcpdump -nn -r /var/tmp/lab-capture.pcap
```

Do not open PCAPs from untrusted sources with outdated decoders on machines holding secrets. Capture files can contain malformed inputs; use an isolated analysis environment, updated tools, and least privilege.

### 15.5. Wireshark Workflow

For an approved PCAP file:

1. Open the file in the analysis environment.
2. Check capture metadata, interfaces, link-layer type, and timestamps.
3. Apply display filters for the actual flow/5-tuple.
4. Compare TCP flags/sequence/timing, distinguishing retransmissions from mirror duplicates.
5. Locate the "first failed step" without inferring causes at hops outside vantage.
6. Correlate with firewall/route/NAT/proxy logs and a second capture if needed.
7. Export only redacted screenshots/sliced files when sharing.

### 15.6. Do Not Inject Secrets Into Tools to "Decrypt"

Do not arbitrarily collect production private keys, session keys, or credentials onto PCAP/analysis hosts. When L7 evidence is needed, prefer **controlled application traces/proxy logs**; any special decryption must go through organizational security and privacy approvals.

## 16. Comparing Two Capture Points: Finding Where Packets Disappear or Change

### 16.1. When Is Dual-Point Capture Needed?

If the question is "why did the source send packets that the destination never received?", capture at two locations **bracketing the suspected network segment**:

```mermaid
flowchart LR
    C["Client"] --> A["Capture A"]
    A --> N["NAT / Firewall / Tunnel"]
    N --> B["Capture B"]
    B --> S["Server"]
```

A structured process:

1. Identify real source/destination IPs/ports and **potential NAT/proxy stages**.
2. Place capture points before and after the suspected component.
3. Synchronize sensor clocks and record clock accuracy.
4. Start bounded captures ahead of an **identifiable lab transaction**.
5. Record request ID, timestamps, and policy/config versions.
6. Stop captures and compare packet sequences/5-tuples per segment.
7. Check capture counters/drops before concluding packets disappeared.

### 16.2. Analyzing a Lost SYN

Assuming no proxy/NAT and no sensor drops:

```text
09:00:00.100 Capture A: Client SYN seq=x → Server:443
09:00:00.103 Capture B: same SYN seen
09:00:00.108 Capture B: Server SYN-ACK seq=y ack=x+1
09:00:00.109 Capture A: SYN-ACK NOT SEEN
```

This is a **logical** illustration, not a real packet trace. If Capture A is at a client-side hop and B is near the server, one hypothesis is a **problem on the response path from B to A**. However:

- Capture A may have dropped the copy.
- The response may have taken a different route.
- NAT/IPS may have altered the tuple.
- Timestamps may be skewed.

Therefore, do not identify a specific hop solely from two "seen/not seen" lines without verifying the other hypotheses.

### 16.3. Correlating Packets Across NAT

Two captures before and after NAT need not share the same 5-tuple. Use:

- NAT translation logs and session IDs.
- TCP sequence/ACK numbers if NAT only modifies IP/port without a TCP proxy in between.
- Payload length/timing within privacy limits where appropriate.
- Flow direction/interface and connection setup timestamps.
- Correlation IDs/application logs if a proxy opens a new flow.

**Do not correlate two distinct TCP flows solely because they share an HTTP URL.** With a reverse proxy, upstream connections may be pooled/reused across multiple requests; HTTP/2 multiplexes multiple streams inside one TCP connection.

### 16.4. Realistic Time Synchronization Precision

Suppose Capture A and B have a 40 ms clock skew. Attempting to measure a 3 ms one-way delay simply by subtracting timestamps will not be reliable.

To measure short delays:

- Use NTP/PTP/hardware timestamps as appropriate, documenting clock sync quality.
- Know whether timestamps are applied at the driver, NIC, kernel, userspace, or collector.
- Account for capture/mirror buffering and packet reordering.
- Without sufficient accuracy, conclude only on **relative ordering/presence** or use RTT probes instead of fabricating one-way latency.

### 16.5. Network Packet Loss vs. Capture Tool Packet Drop

Two distinct concepts:

```text
Production packet drop:
  A packet is lost/blocked along the real data path.

Capture packet drop:
  Monitoring copy was not saved by the observer.
```

Tools like `tcpdump` report **packets captured**, **received by filter**, and **dropped by kernel** depending on OS/libpcap; exact counter semantics vary across OSes and capture backends. Moreover, drops at the **SPAN switch, packet broker, cloud mirror, or sensor NIC** are **not counted** in `tcpdump` kernel counters.

A capture reporting `0 packets dropped by kernel` **does not prove** zero packet drops occurred upstream at the mirror source before the sensor.

### 16.6. Comparison Validity Requirements

| Requirement | Consequence If Missing |
|---|---|
| Known traffic path | May capture the wrong link/interface |
| Known NAT/proxy stage | Cannot correlate original and translated flows |
| Both directions captured | Mistakes asymmetric routing for server non-response |
| Time-synchronized sensors | Computes wrong one-way delays |
| Drop counters across entire mirror path | Uncertain if "not seen" is network or sensor loss |
| Request/test ID | Confuses concurrent connections |
| Same test window/config versions | Compares data from different states |
| Authorization/data minimization | Risks collecting out-of-scope data |

## 17. Evidence Quality and PCAP Privacy

### 17.1. PCAPs Are Sensitive Data, Even When Encrypted

A capture file can contain:

- Internal IPs, MACs, VLAN IDs, endpoint inventory.
- DNS queries, server names, and access timestamps.
- Session cookies, bearer tokens, credentials if payload is plaintext.
- API request paths, IDs, PII, database protocol commands.
- TLS/QUIC traffic metadata, flow sizes, and timing.
- Internal topology/management traffic.

Encrypted traffic limits payload readability but does not turn a PCAP into public data. A trace with IPs and timestamps can still reveal activity patterns or identities via correlation.

### 17.2. Purpose-Driven Minimal Collection

Before capturing:

```text
Purpose:
  Diagnose TCP handshake loss for a specific lab service

Scope:
  Allowed source and destination
  TCP/443 only, plus required ICMP metadata if appropriate

Duration:
  Short approved window

Snaplen:
  Header-only where sufficient

Access:
  Named responders/analysts

Storage:
  Restricted path, encryption, file size cap

Retention:
  Delete or archive according to incident policy
```

Do not default to "capture everything for evidence"; scope must match the incident and be reviewed under organizational policy.

### 17.3. Chain of Custody for Investigations

When a PCAP supports a security incident or forensic evidence, maintain an auditable process:

1. Record who requested the capture, who approved it, and for what purpose.
2. Record capture point, source interfaces, packet filters, snaplen, and time window.
3. Record OS/driver/tool versions, capture backend, and clock state as needed.
4. Record drops/limitations to avoid overclaiming.
5. Store files in protected storage; generate a hash/checksum for the **original** if policy requires.
6. Perform analysis only on **copies**; keep the original immutable when required.
7. Log every access/transfer/decode/export and who performed it.
8. Enforce retention/secure deletion per policy and legal obligations.

A hash proves **the file contents have not changed since hashing**, not that the sensor saw every packet or that the source network could not be spoofed.

### 17.4. Redaction and PCAP Slicing

You can reduce shared data by:

- Exporting only relevant flows/time ranges.
- Slicing payloads when sufficient.
- Anonymizing unnecessary IP/MAC/user identifiers.
- Replacing raw packets with verified statistics/logs.
- Keeping raw PCAPs in restricted storage and sharing only verified conclusions.

**Redaction can invalidate checksums or strip fields needed for decoding**, so clearly distinguish originals from transformed copies and document the method.

### 17.5. Permissions and Compliance Scope

Captures can touch user, partner, employee, or multi-tenant data. Organizations must account for:

- Device admin privileges differ from permission to **inspect payloads**.
- Cloud/managed service contracts and data locality/sovereignty.
- Applicable security and privacy policies.
- Notice/approval requirements when monitoring users.
- Separation of duties between network admins and raw PCAP viewers.

For basic networking analysis, **decrypting user credentials/secrets is unnecessary** to prove packet drops.

### 17.6. Handling Potentially Malicious Files

PCAPs or capture metadata can contain protocol fields crafted by an attacker to exploit parsers. Analysis tooling requires:

- Up-to-date versions and a sandboxed analysis environment where possible.
- Least privilege, avoiding elevated privileges for decoders unless needed.
- Never opening untrusted files on hosts storing production secrets.
- Bounded file sizes/decompression/resources per environment.

## 18. Safe Capture Execution Workflow on Live Systems

### 18.1. Phase 1 — Define the Question and Pick the Lowest-Impact Source

Ask:

- Do you need **packet-level timing/flags**, or only flow direction/action?
- Are firewall/CNI/NetFlow/IPFIX/cloud logs already enough?
- Can you use a bounded synthetic test instead of recording real user traffic?
- Do you need payloads, or is header metadata enough?

If the goal is "did the firewall block the source?", **policy verdicts/counters** may be more reliable and lower impact than full PCAP. If the goal is "at which step did the TLS handshake fail?", endpoint/proxy logs + a short PCAP may fit.

### 18.2. Phase 2 — Create a Capture Change Plan

```text
Capture request ID:
Owner/on-call:
Business/security question:
Approved systems and interfaces:
Expected path / NAT / tunnel points:
Capture source and destination:
Direction / protocol / BPF:
Snaplen / duration / file count / storage cap:
Expected PPS/bandwidth and sensor capacity:
Privacy classification and retention:
Clock sync and drop monitoring:
Start/stop and rollback procedure:
Evidence of low impact:
```

Do not run broad captures because "the destination is unclear." When the path is unknown, use routes/flow logs/topology/read-only commands first.

### 18.3. Phase 3 — Preflight Health and Capacity

Measure baseline:

- User-facing latency/error rate/SLO.
- Host/sensor CPU/memory/disk I/O.
- Free disk space and quotas.
- Link throughput/pps and mirror port capacity.
- Interface drops, queue metrics, CNI/agent health.
- Time synchronization and source inventory.

Define stop conditions if any metric exceeds approved thresholds. Confidence improves when using an **independent monitoring path** separate from the capture sensor itself.

### 18.4. Phase 4 — Short Canary

Start with a **very small** capture at one clearly scoped point and verify:

1. Are the expected test packets visible?
2. Is the capture point correctly positioned pre/post-NAT/encryption?
3. Are both directions visible?
4. Is the PCAP valid and parseable?
5. Are there packet drops/duplicates/clock skew?
6. Did production CPU/disk/SLOs shift?

If checks fail, **do not immediately escalate to full payload/all interfaces**; investigate the path and filter first.

### 18.5. Phase 5 — Bounded Collection and Continuous Observation

During capture:

- Monitor actual PCAP growth and free storage.
- Monitor capture/mirror drop counters.
- Compare service SLOs against baseline.
- Record start/stop times and concurrent policy/network changes.
- Tag intentional lab/synthetic transactions.
- Stop when reaching the target packet count/time or stop condition.

If capturing increases p99 latency or hits resource thresholds, switch to SPAN/TAP capture or approved logs/metadata-only rather than prolonging full PCAP.

### 18.6. Phase 6 — Stop and Restore

After stopping:

1. Confirm the capture process/session has terminated.
2. Tear down temporary mirror sessions/debugging rules.
3. Verify network/service SLOs and exporter health.
4. Secure files and metadata per permissions/retention.
5. Document packet drops, clock uncertainty, filters, and visibility gaps.
6. Share only redacted conclusions/files with authorized recipients.
7. Clean up temporary resources per procedure without touching out-of-scope production data.

**Claiming "capture finished with no impact" requires metrics/SLO evidence**, not merely the absence of user complaints.

## 19. Twelve Scenarios of Wrong Capture Point Selection and How to Investigate

### Scenario A — Client Sees SYN Retransmits, Database Is Blamed

**Symptom:** `tcpdump` on client shows SYN/SYN/SYN with no SYN-ACK.

**Wrong inference:** "The database is definitely not responding."

**Additional capture points needed:** firewall ingress/egress or server-side interface, plus route/NAT/firewall verdicts. If SYN never reached the server, the backend cannot reply. If the server sent SYN-ACK but the client never got it, investigate the return path.

**Impact control:** avoid enabling full capture on a core firewall; use events/counters or a short scoped external capture if sufficient.

### Scenario B — SPAN Misses Some ACKs

**Symptom:** Server works fine; SPAN-based PCAP shows apparent TCP gaps/retransmissions.

**Possible causes:** Mirror output oversubscribed, SPAN mirroring only one direction, host sensor drops, or duplicate traffic from multiple source ports.

**Verification:** check switch mirror port counters, sensor drop counters, endpoint captures, and business SLOs. Do not blame `tcp.analysis.lost_segment` on production packet loss when the capture itself is missing segments.

### Scenario C — "Bad" TCP Checksums on Host

**Symptom:** Wireshark flags many outgoing packets as `checksum incorrect`, yet the application communicates normally.

**Possible cause:** TX checksum offload; the checksum is computed by the NIC after the capture hook.

**Action:** record offload settings and compare with a wire-level capture if needed. Do not disable production checksum offload or report a faulty NIC solely from a host PCAP.

### Scenario D — Host PCAP Shows TCP Payloads Larger Than MTU

**Symptom:** On a 1,500-byte MTU server, captures show TCP segments tens of kilobytes long.

**Possible causes:** TSO/GSO/GRO/LRO or capturing before/after packet segmentation/coalescing.

**Action:** distinguish kernel superpackets from wire Ethernet frames, verify NIC/driver settings, and capture at TAP/SPAN if ground truth is needed.

### Scenario E — Wi-Fi Monitor Misses Authentication Retries

**Symptom:** AP/RADIUS shows EAP failures, but the monitor-mode adapter misses parts of the EAPOL exchange.

**Possible causes:** Monitor tuned to wrong channel, channel hopping, RF range/hidden node, or driver limitations.

**Action:** correlate AP/controller/RADIUS logs with same-channel captures, verify band/channel width and association timing. Do not conclude the client failed to send frames.

### Scenario F — No Backend HTTP Visible Despite Active User Access

**Symptom:** Capture in front of a TLS gateway shows only ciphertext; analyst searches for HTTP `GET` and finds nothing.

**Cause:** HTTPS is encrypted, or using HTTP/2/QUIC multiplexing. Proxy backends may also use a separate channel.

**Action:** use gateway access logs, upstream traces, or authorized backend-side captures if truly needed, with privacy controls. Do not disable TLS verification.

### Scenario G — Underlay Shows UDP/4789 Instead of Pod IPs

**Symptom:** Capturing on a Kubernetes node's physical NIC shows only UDP tunnels while investigating `pod-a → pod-b:8080`.

**Cause:** VXLAN encapsulation with outer node IPs. With other CNIs (Geneve/native routing), tunnel ports/formats differ.

**Action:** capture at the Pod/veth/CNI inner hook, or decapsulate the appropriate format when authorized. Do not filter the outer NIC for `tcp port 8080` and conclude the flow does not exist.

### Scenario H — A DPDK VM Does Not Appear in Host tcpdump

**Symptom:** vSwitch/host capture is empty, while NIC counters and application packets are increasing.

**Possible causes:** Userspace/hardware-accelerated datapath bypassing kernel capture hooks, SR-IOV VF, or capturing on the wrong PF/VF.

**Action:** check NIC driver/DPDK configuration and hypervisor mirror support; use endpoint/tools suited for the datapath. Do not assume host `any` sees every packet.

### Scenario I — Mirroring Two Ports Creates False Retransmissions

**Symptom:** The same IP ID/TCP segment/near-identical timestamp appears twice in the PCAP.

**Possible cause:** A packet is mirrored on ingress at port A and egress at port B.

**Action:** check VLAN/interface metadata and packet broker deduplication; do not count "two copies" as two real network transmissions.

### Scenario J — Capture Fills Disk and Slows the Database

**Symptom:** After 15 minutes of full packet recording, free disk drops sharply, database I/O latency climbs, and service p99 degrades.

**Cause:** PCAP stored on a filesystem/device shared with the database or excessive write rate without caps/rotation.

**Action:** stop capture per runbook, safeguard needed data, isolate storage/quotas, and use snaplen/BPF or external sensors. Do not delete out-of-scope files or keep full capture running to "get enough evidence."

### Scenario K — Two-End Captures Skewed by 80 ms

**Symptom:** Subtracting server and client timestamps yields "negative network latency."

**Cause:** Clock skew, capture queueing, or differing timestamp sources.

**Action:** synchronize/assess clock accuracy, compare sequences/presence, and avoid inferring one-way delay from uncalibrated clocks.

### Scenario L — Cloud Flow Logs Show Traffic, Mirror Target Receives Nothing

**Symptom:** Cloud flow records show NIC traffic, but the sensor sees zero packets.

**Possible causes:** Overly narrow mirror filter, unsupported source NIC, unreachable mirror target, wrong tunnel decapsulation/filter, cloud quota/cost limit, or sensor drops.

**Action:** check session configuration, target routes/SGs, tunnel outer headers, quotas, and sensor PPS/disk; generate an authorized synthetic flow to verify and document coverage. Do not treat an empty mirror as proof that flow logs are wrong.

### 19.13. Summary of Lessons from the Scenarios

| Error Category | Scenarios | Verification |
|---|---|---|
| Wrong path/hop | A, F, G, H | Map data path, proxy/tunnel/driver |
| Capture fidelity | B, C, D, I | Offloads, mirror drop/duplicate counters |
| RF/channel visibility | E | AP/RADIUS + matching monitor channel |
| Capture impact | J | CPU/I/O/SLO + file/duration limits |
| Timing/correlation | K | Clock sync, timestamp source |
| Provider/sensor gap | L | Mirroring config/quotas/target health |

## 20. Lab: Comparing Capture Points and Measuring Actual Impact

### 20.1. Objective

The lab does not require attacking or sniffing other people's traffic. The goal is to generate **authorized test traffic**, observe it from multiple points, verify which fields differ, and measure whether capturing degrades service quality.

### 20.2. Lab Diagram

```text
             Test Client
                 |
          [A] Client NIC
                 |
         Lab NAT / Gateway
          [B] Gateway OUT
                 |
          Test HTTPS Server
          [C] Server NIC

Side observation:
  D = mirror/virtual switch, if supported by lab
  E = service/proxy logs
```

All components are under lab administration. You can substitute NAT with a Linux router in a sandbox if authorized; never modify production firewalls or install TAPs on live links.

### 20.3. Assumptions to Record

- Client and server have assigned addresses, routes, and ports.
- Valid HTTPS test certificate or lab CA trusted by the client.
- Bounded traffic/request counts and experiment duration.
- If using NAT, translation/session logs exist to correlate tuples.
- Capture points have verified timestamps and drop counters.
- Dedicated storage/quotas; do not write to filesystems hosting production DBs.
- No sensitive payloads/tokens in test requests.

### 20.4. Sample Steps

**Step 1 — Read-only preflight:**

```bash
ip -br address
ip route
ip -6 route
ss -ltn
```

**Step 2 — Record a timestamped test transaction:**

```bash
# Lab-assigned hostname; HTTPS trust must be valid.
curl --max-time 8 --silent --show-error \
  --output /dev/null \
  --write-out 'total=%{time_total} status=%{http_code}\n' \
  https://api.lab.example.test/ready
```

**Step 3 — Capture at A/C with bounded filters/counters:**

```bash
# Example on each lab sensor; replace with real interface/IP.
sudo tcpdump -i eth0 -nn -s 96 -c 200 \
  'host 192.0.2.20 and tcp port 443'
```

If C observes a NATed tuple or a reverse proxy, the filter at C must match the **actual post-NAT/post-proxy tuple**; copying A's filter verbatim can leave C empty.

**Step 4 — Check drop counters, session mapping, application responses, and CPU/disk metrics**, then stop all lab capture sessions.

### 20.5. 24-Test Matrix

| ID | Test | Expected Outcome / Required Evidence |
|---|---|---|
| **CP-01** | Client initiates a TCP connection to test server | Capture A has SYN, logs confirm transaction |
| **CP-02** | Server-side capture of same session | Capture C sees incoming SYN, if routing permits |
| **CP-03** | Lab gateway DNAT/SNAT | Original and translated tuples mapped accurately |
| **CP-04** | Gateway reverse proxy instead of NAT | Distinct upstream TCP flow identified |
| **CP-05** | Capture only ingress direction on mirror | Explicitly note missing reverse direction; do not conclude server didn't reply |
| **CP-06** | Mirror both input/output of a packet across two source ports | Duplicate copies detected |
| **CP-07** | Rate-limited sensor mirror PPS in lab | Record capture drops/limitations, do not infer production loss |
| **CP-08** | Host TX checksum offload enabled | Identify checksum artifact rather than wire corruption |
| **CP-09** | TSO/GSO/GRO behavior in lab | Distinguish large host packets from wire frames |
| **CP-10** | BPF `tcp port 443` on HTTPS test | Reduces capture volume but omits DNS/ICMP |
| **CP-11** | Wireshark display filter on existing PCAP | Changes display only without altering recorded data |
| **CP-12** | Snaplen 96 vs. full in lab non-secret traffic | Compare file sizes and decoding limits |
| **CP-13** | Fixed 30–60s capture with bounded packets | Confirms stopping at time/size limits |
| **CP-14** | Measure CPU/disk/latency before, during, after capture | Stays within approved guardrails |
| **CP-15** | Simulated small clock skew in analysis | Avoids false one-way latency conclusions |
| **CP-16** | Controlled endpoint policy drop | Use pre/post captures + policy verdict to locate |
| **CP-17** | VPN outer vs. inner capture if lab supports | Outer tunnel metadata differs from inner flow |
| **CP-18** | VXLAN/Geneve overlay if lab supports | Tunnel headers vs. Pod packets observed |
| **CP-19** | Pod-to-Pod on same node in lab | Compare veth/CNI vs. physical NIC visibility |
| **CP-20** | HTTP/2 or QUIC test if endpoints support | Recognize encrypted/multiplexed flows |
| **CP-21** | Wi-Fi monitor on right/wrong channel in authorized lab | Observe channel-dependent coverage |
| **CP-22** | Cloud traffic mirroring if test environment has it | Verify quotas/outer tunnel and sensor health |
| **CP-23** | Simulated PCAP with metadata needing redaction | Share only approved trimmed output |
| **CP-24** | Incident drill + mirror/sensor/file cleanup | SLO recovers, session stopped, complete evidence metadata |

**CP-07 and CP-16–CP-22** require specialized lab environments or approved fault injection; if unavailable, record **NOT RUN**. Never force mirror oversubscription, disrupt networks, reset offloads, alter production firewalls, or capture real users' Wi-Fi.

### 20.6. Sample Test Record Template

```text
Test ID: CP-03
Question: Did lab gateway translate the tuple?

Source:
  Test client identity / address / port:
  Capture A interface and timestamp:

Middlebox:
  Gateway/NAT instance:
  Translation log / session ID:
  Capture B interface and timestamp:

Destination:
  Capture C interface and timestamp:
  Backend listener confirmed healthy:

Capture quality:
  Snaplen / BPF / duration:
  Clock synchronization:
  Capture and mirror drop counters:
  DLT / encapsulation:

Expected:
  A and B/C tuples differ by documented NAT translation
  Application request succeeds
  No service SLO regression from capture

Result: PASS / FAIL / INCONCLUSIVE
Analyst:
Evidence location / access:
Retention / cleanup:
```

### 20.7. What Makes a Test INCONCLUSIVE?

- No real server listener/transaction to correlate against.
- One traffic direction took an uncaptured path.
- `tcpdump` kernel drops or saturated SPAN port.
- Unknown NAT/proxy mapping.
- Clock skew too large for timing requirements.
- Data plane uses SR-IOV/DPDK outside the capture hook.
- Overly narrow filters or snaplen dropping required analysis fields.
- Storage filled up or capture stopped before the transaction.

**INCONCLUSIVE is the correct result** when evidence is insufficient; never force a PASS simply because `tcpdump` exited with code 0.

### 20.8. Lab Summary

Upon completion, learners should produce an **evidence table**:

| Capture Point | Request Seen? | Response Seen? | Tuples | Capture Drops? | Host/Service Impact? |
|---|---|---|---|---|---|
| Client NIC | Per test | Per test | Pre-NAT | Record counters | Record p95/CPU |
| Gateway OUT | Per test | Per test | Post-NAT/upstream | Record counters | Record latency/NAT |
| Server NIC | Per test | Per test | Backend tuple | Record counters | Record server load |
| Mirror sensor (if any) | Per scope | Per scope | DLT/tunnel-specific | Record mirror drops | Record sensor PPS/disk |

The most important outcome is **explaining differences** across capture points without causing disruption to obtain that evidence.

## 21. Runbook: Investigating from Capture Points Without Breaking Services

### 21.1. General Workflow

```mermaid
flowchart TD
    A["Error to investigate"] --> B["Formulate hypothesis + map actual traffic path"]
    B --> C{"Are logs/flows/counters enough to prove it?"}
    C -- Yes --> D["Use lower-impact source; skip full PCAP"]
    C -- No --> E["Select capture points pre/post suspected hop"]
    E --> F["Review authorization / privacy / CPU-disk-mirror capacity"]
    F --> G["BPF + snaplen + time/packet/file limits"]
    G --> H["Canary capture with verifiable transaction"]
    H --> I{"Sensor drops or SLO degradation?"}
    I -- Yes --> J["Stop/narrow scope, choose another source"]
    I -- No --> K["Short scoped capture, stop and read evidence"]
    K --> L["Compare PCAP + counters + logs + clocks"]
    L --> M["Confirm root cause, approved remediation"]
    M --> N["Re-test service and security boundaries, cleanup"]
```

### 21.2. Runbook A — SYN Sent but No SYN-ACK

**Goal:** determine whether SYN did not reach the server, the server did not reply, or the reply did not return to the client.

1. Verify actual client IP/port and route; does DNS point to the right target?
2. Check listener/server health; run a positive control if authorized.
3. Take a short header capture at client and destination or both sides of the firewall.
4. If NAT/proxy exists, collect session mappings/translated tuples and capture at the right hop.
5. Compare SYN seq/time and server SYN-ACK. Check for asymmetric routing.
6. Verify mirror/sensor drop counters before saying "packet not seen."
7. Use firewall policy verdicts and route logs to locate any block.

**Do not assume** the database is down just because the client retransmits; never open all firewall ports to test.

### 21.3. Runbook B — PCAP Shows Many "Bad Checksums" and Retransmissions

1. Was capture on-host or external TAP/SPAN? Are TSO/GSO/GRO/checksum offloads active?
2. Is the tool seeing duplicates from mirroring multiple ports?
3. Are there packet drops/short reads/reordering at the sensor?
4. What do application success rates, TCP counters, and wire packet loss show?
5. If needed, compare against an independent capture at another point.
6. Only conclude network corruption when supported by actual datapath evidence.

**Do not disable all NIC offloads** in production without change approval and performance evaluation.

### 21.4. Runbook C — Capture Too Large or Slowing Application

1. Stop the capture session per stop procedure, preserving legitimately collected files.
2. Check free storage, disk I/O queues, CPU, memory, and service p99.
3. Confirm no lingering process/mirror session continues replicating traffic.
4. Narrow scope: specific host/port, short snaplen, fewer packets/duration.
5. If packet-level fidelity is still needed, consider an external TAP/SPAN or dedicated sensor.
6. Review quotas, rotation, and alerts before retrying.
7. Verify SLOs and security controls returned to baseline.

**Do not arbitrarily delete other systems' files to free space for capturing.** Handle cleanup via proper owners and incident retention.

### 21.5. Runbook D — Cloud/Kubernetes Mirror Is Empty

1. Check source workload/interface and actual packet path.
2. Is there hostNetwork/SR-IOV/DPDK/overlay/service NAT bypass?
3. Are mirror session, source filters, target routes/SGs, and tunnel endpoints correct?
4. Are sensor NIC/CPU/disk/drops/capture interface healthy?
5. Send an authorized lab synthetic packet along the path to verify.
6. Compare source flows/counters with mirror data; document sampling/visibility gaps.
7. If the path is unsupported, use alternative endpoint/CNI/host/log telemetry.

Do not conclude traffic does not exist before verifying the mirror actually works.

### 21.6. Runbook E — Suspected Lateral Movement/Exfiltration Event

1. Verify source identity, event-time IP/Pod/VM mapping, and destination classification.
2. Verify whether flows violated policy or were merely rejected attempts.
3. Prefer firewall/CNI/EDR/proxy logs and capture only necessary metadata.
4. Restrict target, duration, and PCAP access; maintain chain of custody.
5. Investigate IAM/credentials/app audit and known change windows.
6. If clear compromise indicators exist, contain under IR authority; preserve evidence.
7. After remediation, test that the negative path stays blocked and the positive business path works.

**Do not upload full PCAPs containing multi-user data to external analysis tools** without transfer authorization.

### 21.7. Runbook F — TLS Handshake Failure Through Gateway

1. Capture on the **client-facing** side and inspect TLS termination logs at the gateway.
2. Verify SNI/hostname, certificate trust, and authorized TLS alert metadata.
3. If the gateway re-originates TLS, inspect **upstream-facing** captures/logs separately.
4. Distinguish TLS #1 vs. TLS #2, source/destination/ports, and peer identities.
5. Avoid trying to read HTTP payloads in encrypted wire captures unnecessarily.
6. After fixing, verify both HTTPS transactions and authorization policies remain intact.

### 21.8. Minimum Incident Record Template

```text
Incident ID:
Question / hypothesis:
Approved capture owner and scope:
Traffic path / NAT / proxies:
Capture points and interfaces:
Capture filters, snaplen, time windows:
Clock synchronization and timestamp sources:
Mirror/capture drops and missing directions:
Service SLO before/during/after:
File identifier, hash and access location:
Observation at A:
Observation at B:
Contradictory evidence/limitations:
Root-cause conclusion and confidence:
Remediation and rollback:
Cleanup and retention:
```

## 22. Misconceptions About Capture Points and System Impact

| Incorrect or Incomplete Statement | Correct Understanding |
|---|---|
| "Capturing on the core switch sees every east–west flow." | Same-hypervisor/overlay/host traffic may never traverse the physical switch. |
| "Not seeing a packet at one sensor means there is no traffic." | Could be wrong path, filter, mirror loss, sampling, encryption/tunnel, or offline sensor. |
| "SPAN is a lossless copy." | SPAN destinations can be oversubscribed, drop, or reorder packets. |
| "SPAN duplicates mean TCP retransmitted." | A single packet can be mirrored across multiple ports/directions. |
| "TAPs are always 100% impact-free on links." | Installation, optical loss, active power/failures, and maintenance can cause impact. |
| "One TAP sees every path through the data center." | A TAP only sees the links/directions passing through it. |
| "`tcpdump -i any` on a host sees every VM/container." | Only interfaces in its network namespace/hook; DPDK/SR-IOV can bypass. |
| "Pod IP is enough to know which process sent a packet." | Need UID/SA/process/time; IPs are reused, and nodes/NAT are shared. |
| "Underlay captures must show Pod IPs." | VXLAN/Geneve/WireGuard/IPsec wrap traffic in outer headers/ciphertext. |
| "Server PCAP missing SYN means the firewall dropped it." | Could be sensor/drop/filter/different path; need policy verdict and upstream capture. |
| "Bad TCP checksums on host prove wire errors." | Checksum offloading can create false artifacts. |
| "Host capture seeing TCP packets larger than MTU is a network error." | TSO/GSO/GRO coalescing/segmentation alters packet appearance. |
| "Disabling offloads always makes diagnosis more accurate." | Can alter packetization/performance, cause outages, and invalidate representativeness. |
| "Capturing both directions on one SPAN is always sufficient." | Asymmetric routing or mirror scope can omit one direction. |
| "Clock synchronization doesn't matter when comparing two PCAPs." | Clock skew corrupts one-way latency and event ordering. |
| "`0 packets dropped by kernel` proves zero mirror packets were lost." | Excludes drops prior to the capture socket: switch/broker/cloud path. |
| "A single source NAT IP identifies one Pod." | Many workloads share NAT; need translation/UID/time correlation. |
| "Capture filters and Wireshark display filters are the same." | Capture filters discard packets before saving; display filters only filter recorded ones. |
| "Filtering TCP/443 shows all HTTPS." | QUIC uses UDP/443; DNS, ICMP, proxies/tunnels use other ports. |
| "TLS packet capture always reveals HTTP URLs/JWTs." | Ciphertext hides payloads; use authorized endpoint/proxy logs. |
| "TLS 1.3 always shows plaintext certificates." | Many handshake messages are encrypted. |
| "A 96-byte snaplen PCAP holds no sensitive data." | Headers/identifiers and partial payloads can still be sensitive. |
| "PCAP files only consume throughput/8, no quota needed." | Metadata, duplicates, tunnels, and long durations fill disks rapidly. |
| "Recording PCAP in production has zero system impact." | CPU, memory buffers, disk, NIC, mirror copies, and latency all carry cost. |
| "Capturing on a firewall/IPS is always cheap." | Some appliances punt packets to CPU or contend with data/control planes. |
| "Cloud mirroring can always be enabled on any NIC." | Support, quotas, filters, tunnels, and billing depend on provider. |
| "An empty mirror proves VPC flow logs are wrong." | The mirror target/config/sensor may simply not see the traffic. |
| "A PCAP hash proves no packets were missed." | Hashing only verifies file integrity since creation/hashing. |
| "Having root access means permission to read any payload." | Technical admin privileges do not override security/privacy/legal authorization. |
| "PCAP alone proves a user is authorized to access data." | Network reachability differs from JWT/IAM/app/DB authorization. |

## 23. Review Questions and Guided Answers

### Question 1. What is a capture point?

**Guidance:** A specific location along a transmission path, host, or virtual datapath where packets are copied/recorded, with visibility and impact determined by its position and technology.

### Question 2. Why does a client-side PCAP not prove the server received a packet?

**Guidance:** Packets can be dropped or misrouted at any hop between client and server; captures or logs downstream or at the server are required.

### Question 3. Why place two capture points before and after a firewall?

**Guidance:** Comparing packets and policy verdicts pre/post-device determines whether the firewall blocked/translated traffic or the issue lies at another hop, while accounting for sensor drops.

### Question 4. How does SPAN differ from a TAP?

**Guidance:** SPAN is a switch mechanism mirroring packet copies; a TAP sits inline on a physical link providing copies with distinct hardware/failure semantics. Both have fidelity and capacity limits.

### Question 5. Why can SPAN miss packets even when the network operates normally?

**Guidance:** Mirror output oversubscription, ASIC/buffer drops, missing source/direction configuration, or sensor NIC/CPU/disk bottlenecks. Dropping a copy does not necessarily drop original traffic.

### Question 6. When can mirroring a single packet create two copies?

**Guidance:** When the same packet traverses both mirrored ingress and egress source ports/VLANs, or multiple monitoring stages. Deduplication and interface context are needed.

### Question 7. Is a passive TAP guaranteed to have zero link impact?

**Guidance:** No. Physical insertion, optical attenuation, and cutover can disrupt the link without maintenance planning and optical power budget verification; active TAPs have their own failure modes.

### Question 8. Why might same-subnet VM-to-VM traffic not appear on a core SPAN?

**Guidance:** Virtual switching on the hypervisor/SDN can forward traffic internally without traversing the monitored physical switch.

### Question 9. How do SR-IOV/DPDK affect host tcpdump?

**Guidance:** Traffic can traverse userspace/hardware datapaths that bypass kernel capture hooks; tools/sensors at the right NIC/VF/virtual switch/endpoint are needed.

### Question 10. Why can TCP checksums appear invalid in host captures while valid on the wire?

**Guidance:** Checksum offloading may compute the checksum in hardware after the host capture hook records the packet.

### Question 11. What artifacts can TSO/GSO/GRO create?

**Guidance:** Packet coalescing/segmentation in the kernel/NIC causes captures to show superpackets/oversized segments differing from wire frames; do not assume MTU errors by default.

### Question 12. Does `-i any` capture the entire Kubernetes cluster?

**Guidance:** No. It only covers interfaces within the running namespace/capture backend, and does not automatically observe all nodes, overlay bypasses, or hardware offload paths.

### Question 13. Capturing on a Pod's `lo` helps investigate what kind of traffic?

**Guidance:** Loopback/localhost communications within the same Pod network namespace, which take a different path from physical NIC traffic.

### Question 14. Where can Service ClusterIP and Pod IP appear differently?

**Guidance:** Before vs. after Service NAT/translation, depending on kube-proxy/IPVS/eBPF CNI and the capture hook.

### Question 15. What does a capture on a VXLAN node underlay usually show?

**Guidance:** Outer node IPs/UDP encapsulation; decapsulation or inner interface capture may be needed to observe Pod source/destination.

### Question 16. Can a capture outside a VPN see plaintext application HTTP?

**Guidance:** Usually not if inner traffic resides inside an IPsec/WireGuard tunnel; use authorized inner captures or endpoint telemetry per policy.

### Question 17. Does HTTPS through a reverse proxy create one or multiple TLS flows?

**Guidance:** It can involve a client-facing TLS #1 and an upstream TLS #2 or plaintext HTTP, with distinct source/destination addresses and certificate/trust contexts.

### Question 18. Why can't a PCAP see HTTP requests over TLS 1.3?

**Guidance:** Application data is encrypted; use endpoint/gateway logs for L7 context instead of attempting to read ciphertext.

### Question 19. How does QUIC change flow tracking?

**Guidance:** QUIC runs over UDP, encrypts many transport details, and supports connection migration; the 5-tuple can change within the same logical connection.

### Question 20. Does a single NAT source IP prove a single workload is sending?

**Guidance:** No; NAT translation/session logs and event-time workload identity are needed because an IP may be shared.

### Question 21. How do capture filters differ from display filters?

**Guidance:** Capture BPF filters discard packets at collection time; display filters only filter what is displayed from already-recorded data. Discarded packets cannot be recovered.

### Question 22. Why might BPF `tcp port 443` miss the root cause of an HTTPS failure?

**Guidance:** DNS queries, ICMP PMTUD, QUIC UDP/443, or different upstream proxy ports will not match.

### Question 23. Is a 96-byte snaplen sufficient for all protocols?

**Guidance:** No. Tunnels/VLANs/IPv6 extension headers can consume many bytes; payloads and TLS/HTTP decoding will be truncated. It also does not strip all sensitive metadata.

### Question 24. Roughly how much raw bandwidth data does saving 1 Gbit/s for 10 minutes produce?

**Guidance:** Roughly 75 GB (decimal) before packet record overhead, filters, snaplen, and duplicate/mirror effects.

### Question 25. Which resources can continuous capture impact on an application?

**Guidance:** CPU/PPS processing, memory/ring buffers, disk I/O/space, NIC/mirror bandwidth, management/control-plane CPU, and latency.

### Question 26. Why is `0 dropped by kernel` insufficient to prove a complete capture?

**Guidance:** Packet copies may have been dropped at the switch SPAN, TAP broker, cloud mirror, NIC, or paths never reaching the capture socket.

### Question 27. What role does timestamp synchronization play between two sensors?

**Guidance:** It enables correlation and prevents false conclusions about event ordering/one-way delay; clock accuracy and timestamp source must be known.

### Question 28. When a server-side capture is empty, what should be checked before concluding?

**Guidance:** Correct interface/namespace, filter, real route/NAT tuple, listener, proxy path, sensor health/drops, clock window, and source-side evidence.

### Question 29. Does a monitor-mode Wi-Fi adapter necessarily see all APs/clients?

**Guidance:** No. The radio only listens per channel/bandwidth/range and driver capabilities; channel hopping can miss frames.

### Question 30. What does seeing UDP/ESP outside a VPN without inner TCP/443 mean?

**Guidance:** Inner packets may reside inside the encrypted tunnel; do not infer the client failed to send HTTPS.

### Question 31. Why do full PCAPs carry high data risk?

**Guidance:** They can contain network inventory, credentials, cookies, PII, payloads, identifiers, and user-related metadata.

### Question 32. What does a PCAP hash prove and what does it not prove?

**Guidance:** It verifies file integrity since the hash was generated; it does not prove completeness, source authenticity, or zero sensor packet loss.

### Question 33. What costs can a temporary cloud mirror session incur?

**Guidance:** Mirrored bytes, cross-zone/region transfer, sensor VM CPU/network, disk storage, processing, and retention depending on provider.

### Question 34. Why shouldn't production TSO/GRO be disabled just for PCAP?

**Guidance:** It can increase CPU and alter performance/packetization, making the capture unrepresentative of prior state; requires change approval or an alternative wire capture.

### Question 35. How do you prove capturing did not impact service SLOs?

**Guidance:** Measure service latency/errors and CPU/memory/disk/network drops before, during, and after; enforce stop conditions, canary scope, and verify recovery.

### Question 36. What is the main goal when selecting a capture point?

**Guidance:** Choose a location capable of answering a specific hypothesis with sufficient fidelity/coverage and minimal impact, while protecting data and understanding limitations.

## 24. Capture Point Selection and Impact Control Checklist

### 24.1. Purpose and Authorization

- [ ] Defined the question to answer: DNS, TCP flags, firewall verdict, NAT, TLS, VPN, overlay, application, or security incident.
- [ ] Obtained business/IR owner approval with documented purpose and source/destination scope.
- [ ] Chose the **least detailed data type providing sufficient evidence**: metrics/flows/logs before resorting to full PCAP.
- [ ] Did not confuse host/switch/cloud admin rights with authorization to inspect traffic payloads or user data.
- [ ] Established appropriate privacy/legal/data retention policies and access controls.
- [ ] Did not request credentials/session keys to "decrypt" out-of-scope flows.
- [ ] Did not run packet captures/scans on unauthorized environments.

### 24.2. Identifying the Network Path and Capture Point

- [ ] Mapped source → DNS → route → firewall/NAT → gateway/proxy → destination.
- [ ] Identified direction, network namespace, interface/VRF/VLAN, and IPv4/IPv6 address family.
- [ ] Distinguished capturing before vs. after SNAT/DNAT/LB, proxy re-origination, and TLS termination.
- [ ] Checked the return path and potential **asymmetric routing/ECMP**.
- [ ] Accounted for Service VIP/Pod IP translation, hostNetwork, same-Pod localhost, and CNI datapath.
- [ ] Identified underlay/overlay/tunnel paths: VXLAN/Geneve, VPN/IPsec/WireGuard.
- [ ] If L7 context is needed, identified where TLS terminates and where app/proxy logs reside, avoiding searching for plaintext in ciphertext.
- [ ] Verified cloud/virtual NIC mirror support and actual hook traversal rather than assuming the provider sees everything.
- [ ] For Wi-Fi captures, identified channel, radio mode, RF location, driver capability, and user scope.

### 24.3. SPAN/TAP/Virtual Mirrors

- [ ] Selected exact SPAN source ports/VLANs/directions without capturing the entire network unnecessarily.
- [ ] Verified destination mirror throughput/PPS suffices for **total copies**, including potential duplicates.
- [ ] Checked counters/telemetry for SPAN/packet broker/target drops, not just `tcpdump` kernel drops.
- [ ] Evaluated reordering, timestamp source, data-link type, and VLAN tag handling.
- [ ] If using a TAP, reviewed installation window, optical power budget/speed, and failure modes of the chosen model.
- [ ] Avoided altering production physical links without approved maintenance/rollback.
- [ ] Checked virtual switch/hypervisor port mappings, VM migration, and SR-IOV/DPDK/hardware offloads.
- [ ] Ensured cloud mirror sessions have an owner, quotas, network cost tracking, target security, and a cleanup plan.

### 24.4. Offloads, Fidelity, and Completeness

- [ ] Recorded NIC/driver/OS/capture backend and TSO/GSO/GRO/LRO/checksum/VLAN offload settings.
- [ ] Avoided assuming host checksum errors/large packets are wire faults.
- [ ] Kept clear distinction between BPF capture filters and Wireshark display filters; avoided expecting to recover pre-dropped packets.
- [ ] Verified BPF does not accidentally drop relevant DNS/ICMP/QUIC/tunnel packets.
- [ ] Chose snaplen sufficient for needed headers/protocols rather than assuming one number fits all.
- [ ] Accounted for sampling, mirror drops, capture socket drops, and packet duplication.
- [ ] Used a positive test with real packets traversing the path to prove the sensor **sees** traffic.
- [ ] When packets are missing, evaluated alternative paths and sensor loss before claiming packets never existed.
- [ ] When comparing two captures, ensured clock synchronization, request/flow correlation, and NAT mappings.

### 24.5. Performance and Storage Guardrails

- [ ] Estimated Mbps, PPS, burstiness, and total data volume over the capture window.
- [ ] Confirmed sensor/host has sufficient CPU, memory/ring buffer, NIC, and disk I/O headroom.
- [ ] Enforced duration/packet count limits and file size/count/quota caps; no unbounded writes.
- [ ] Avoided writing full PCAPs to database filesystems or critical OS disks when alternatives exist.
- [ ] Defined stop conditions if disk, CPU, drops, latency, or business errors cross approved thresholds.
- [ ] Recorded baseline service SLI/p95/p99, CPU, disk, and packet drops before, during, and after.
- [ ] Prepared to pivot to an external sensor, short capture, or metadata/logs if full capture causes impact.
- [ ] Avoided disabling offloads, ACLs, encryption, or IPS just to make PCAPs easier to read without evaluating changes.

### 24.6. Protecting and Using Evidence

- [ ] Treated PCAPs as sensitive data even when containing encrypted flows.
- [ ] Stored capture files in restricted, encrypted, permissioned locations with explicit retention.
- [ ] Documented timestamps, capture settings, interface ID, filter, snaplen, tool/version, and drop counters.
- [ ] For investigations, generated a hash of the original and maintained an auditable chain of custody per policy.
- [ ] Distinguished working/redacted copies from the original.
- [ ] Prevented spreading raw bearer tokens, cookies, PII, TLS private keys, or admin credentials.
- [ ] Opened untrusted PCAPs using updated analyzers in appropriately isolated environments.
- [ ] Clearly separated **direct observations**, **inferences**, and confidence levels in reports.

### 24.7. Stopping, Cleanup, and Post-Check

- [ ] Stopped capture; verified no lingering debug processes/temporary mirror sessions remain.
- [ ] Confirmed no lingering filesystem/network CPU/I/O impact.
- [ ] Restored temporary configurations per approved changes without leaving security controls disabled.
- [ ] Verified service SLOs and network positive/negative checks returned to normal.
- [ ] Recorded pass/fail/inconclusive results, including blind spots, dropped packets, and clock uncertainty.
- [ ] Scheduled retention, secure deletion, or archiving on time.
- [ ] Updated the runbook: which capture points worked, which failed, and lower-impact alternatives for next time.

### 24.8. Quick Selection Table by Goal

| If You Want to Know... | Preferred Capture Point / Source | Additional Checks |
|---|---|---|
| Did the client send SYN? | Client NIC/namespace | Offloads, correct interface, actual destination |
| Did the server receive SYN? | Server NIC or CNI destination hook | Listener and capture drops |
| Did the firewall block the packet? | Firewall verdict + pre/post captures if needed | NAT, routing, state, mirror loss |
| Why didn't the server response reach the client? | Server-side + client-side + return route | Asymmetry/ECMP, NAT, time sync |
| Does the link have wire errors/reordering? | TAP/external capture with suitable timestamps | Sensor PPS/drops, offload artifacts |
| Why was a VM-to-VM flow lost? | VM/vSwitch/SDN capture | Same-host path, SR-IOV/DPDK |
| Why was Pod-to-Pod traffic dropped? | Pod veth/CNI flow verdict and node logs | Service VIP/NAT, NetworkPolicy, overlay |
| Is the VPN carrying traffic properly? | Tunnel inner/outer captures at endpoints | ESP/UDP encapsulation, key/security boundaries |
| Why did HTTPS return 403? | Proxy/application authorization logs | TLS termination, JWT/peer identity, L7 policies |
| Is there packet loss in SPAN? | Mirror port + sensor counters | Production link counters/endpoint capture |
| Is it real packet loss or capture loss? | Independent capture + path counters | Mirror, offload, timing, and duplication |
| Why is PCAP slowing the service? | Host/sensor CPU/I/O/disk and SLOs | Capture PPS, snaplen, rotation, storage |
| Need to detect lateral movement? | CNI/firewall flow logs + workload identity/EDR | Limit PCAP scope; IR authorization |
| Need to check Wi-Fi authentication? | AP/RADIUS logs + client/channel-specific monitor mode | RF coverage, DHCP/DNS, and privacy |

**Remember:** **The capture point determines what can be observed, while the capture method determines the fidelity and cost of the evidence.** Start from the question to be proven, map the actual path, understand differences before and after NAT, proxies, VPNs, TLS, and overlays, and then select the point capable of answering with the smallest scope. Always measure **sensor drops, offload artifacts, clock uncertainty, and impact on CPU/disk/network/SLOs**; protect PCAP data as a sensitive asset. A good investigation is not about collecting the most packets, but about **reaching a well-grounded conclusion, stating limitations clearly, and avoiding creating a new incident while observing**.
