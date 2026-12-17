# Identifying Interrupted Flows When NAT Mappings Change

An active HTTPS download suddenly stalls after a router switches from the primary Internet link to the backup link. The client still has a valid IP, DNS still returns the right address, and the new VPN or WAN link shows "up," yet existing TCP sockets time out while **new connections succeed**. One cause to verify is that the **Network Address Translation (NAT)** mapping or flow-tracking state (**connection tracking, conntrack**) changed mid-session: subsequent packets went out with a different public IP/port, or reply packets no longer matched any surviving binding.

This lesson belongs to the **NAT and Conntrack** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to distinguish interruptions caused by NAT mapping changes, lost conntrack state, asymmetric routing, firewalls, TCP retransmissions, UDP/QUIC timeouts, and DNS/TLS/HTTP failures using **measurable evidence**. Never change timeouts, flush the conntrack table, open firewalls, or add SNAT before verifying the flow and blast radius.

> **Example conventions:** addresses `198.51.100.20`, `203.0.113.10`, `203.0.113.11`, and `192.0.2.80` belong to documentation TEST-NET blocks; `10.24.8.42` and `10.24.8.1` are hypothetical LAN addresses. Diagrams, tuples, timestamps, and logs in this lesson are **illustrative** lab data, not traces from a live network. Only inspect authorized systems, and treat pcaps/conntrack logs as potentially sensitive operational data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Correctly interpret **SNAT, DNAT, PAT/NAPT, conntrack, original tuple, reply tuple, and flow state**, distinguishing them from routing and firewalling.
2. Write **pre-NAT – post-NAT** tables for both outbound and return directions of a TCP/UDP session, matching sources/destinations/ports across packet captures and logs.
3. Recognize when **external source IP or source port changes mid-session**, when bindings expire or are evicted, when they are not synced on failover, or when replies hit a gateway lacking state.
4. Explain why **TCP typically breaks when NAT changes an active tuple**, whereas UDP/QUIC may have application- or connection-migration recovery mechanisms without any universal guarantee.
5. Inspect read-only conntrack status/counters/config on Linux alongside routes, firewalls, load balancers, and cloud NAT telemetry.
6. Distinguish conntrack timeouts from application timeouts, TCP retransmission/backoff, keepalives, and NAT port exhaustion.
7. Use **two-sided NAT packet captures** and synchronized timestamps to isolate the last point packets were seen; produce reports noting evidence limits and recovery verification steps.

## 2. First: What Is a NAT Mapping vs. Conntrack?

**NAT** rewrites IP addresses and sometimes ports in packet headers as packets traverse a device or service. **PAT/NAPT** is a form of NAT where multiple connections share one IP by multiplexing transport ports. **Conntrack** is the flow-state storage function that firewalls/NATs can use to enforce policies and maintain consistent translations on the return direction.

| Component | Role | If State Changes |
| --- | --- | --- |
| **SNAT** | Rewrites source IP and possibly source port of outbound packets | Remote peer may see a new source endpoint |
| **DNAT** | Rewrites destination IP/port to forward traffic to an internal host | New packets may hit a different backend if policy changes |
| **PAT/NAPT** | Multiple private flows share a public IP via port mappings | Port reuse/collisions or pool exhaustion affect flows |
| **Conntrack table** | Records tuples/direction/state/timeout; backs reverse NAT and stateful firewall | Replies may be flagged `INVALID` or fail to match a NAT binding |
| **Routing/FIB** | Chooses next hop/interface/VRF for destination | Gateway switch can send the same flow through a different NAT instance |
| **Stateful firewall** | Relies on flow state, policy, and tuple | Out-of-state replies may be dropped even when routing is valid |
| **Application/transport** | TCP/QUIC/UDP app manages connections and deadlines | Retries/reconnects can mask or amplify NAT failures |

Not every router, cloud NAT, or firewall uses **Linux netfilter conntrack**. Field names and state-export capabilities vary by product. **NAT mapping** is a broader protocol/operational concept; `conntrack` commands and `nf_conntrack_*` apply when the relevant dataplane uses Linux conntrack in the right namespace/zone.

### 2.1. NAT Does Not Automatically Create Routes or Access Permissions

SNAT can make the cloud see a different source IP, yet it **cannot fix** return routing if a gateway/attachment fails to forward packets properly, nor bypass traffic blocked by a WAF or firewall. DNAT can forward port 443 to a private server, yet the server still needs a listener, host firewall permission, route, and valid return path. NAT and routing/firewalling are related decisions, **not synonymous**.

### 2.2. Five Fields Commonly Used to Identify a Flow

An IP/TCP or UDP flow is typically distinguished by its **5-tuple**:

```text
(source IP, source port, destination IP, destination port, transport protocol)
```

Example: `(10.24.8.42, 51520, 198.51.100.20, 443, TCP)`. When SNAT/PAT is active, an external receiver may observe a different tuple: `(203.0.113.10, 42017, 198.51.100.20, 443, TCP)`. Devices also consider **network namespace, conntrack zone, ingress interface, VRF, tenant, NAT pool, protocol timeout, and policy**; do not assume a 5-tuple alone links all logs when proxies or multi-tier NAT exist.

## 3. Sample Topology: Both Sides of a NAT Gateway

```mermaid
flowchart LR
    C["Client C<br/>10.24.8.42:51520"] --> L["LAN<br/>10.24.8.0/24"]
    L --> G["NAT gateway<br/>LAN 10.24.8.1<br/>WAN 203.0.113.10"]
    G == "SNAT/PAT<br/>203.0.113.10:42017" ==> W["WAN / Internet"]
    W --> S["Server S<br/>198.51.100.20:443"]
    N["Conntrack state<br/>original ↔ reply"] -. "Holds bidirectional mapping" .-> G
```

During an active TCP session, suppose the gateway chose one binding:

| Observation Point | Outbound C → S | Return S → C |
| --- | --- | --- |
| **A. LAN, pre-SNAT** | `10.24.8.42:51520 → 198.51.100.20:443 TCP` | `198.51.100.20:443 → 10.24.8.42:51520 TCP` |
| **B. WAN, post-SNAT** | `203.0.113.10:42017 → 198.51.100.20:443 TCP` | `198.51.100.20:443 → 203.0.113.10:42017 TCP` |

These are two views of **the same hypothetical flow**, not two distinct TCP connections. When the gateway receives a reply destined for `203.0.113.10:42017` while the binding is valid, it applies reverse translation to deliver it to `10.24.8.42:51520`. If state does not exist, or the reply enters a **different gateway**, the packet may not be delivered back to C.

### 3.1. The Mapping Table Has a Lifetime

NAT state can be created on the first packet of a flow, refreshed by active traffic, and expired by protocol/state or policy. It can also vanish due to restarts, memory pressure, unsynchronized failover, NAT pool changes, or interface/route shifts. **Established TCP bindings are usually held far longer than many UDP states**, yet exact durations vary by OS, cloud, and firewall—never guess a universal threshold.

### 3.2. Both Packet Directions Must Match the Same Translation

```mermaid
sequenceDiagram
    participant C as Client 10.24.8.42:51520
    participant N as NAT gateway
    participant S as Server 198.51.100.20:443
    C->>N: SYN 10.24.8.42:51520 → S:443
    Note over N: Create binding to 203.0.113.10:42017
    N->>S: SYN 203.0.113.10:42017 → S:443
    S-->>N: SYN-ACK S:443 → 203.0.113.10:42017
    N-->>C: SYN-ACK S:443 → 10.24.8.42:51520
    C->>N: ACK / TLS / HTTP on same flow
    N->>S: Forward + reuse NAT binding
```

If you capture only at the client, you will **miss the post-SNAT public IP/port**. If you capture only at the server, you will **miss the pre-SNAT private IP/port**. To prove a binding changed, you need NAT translation logs or captures on **at least both relevant sides** within the same time window.

## 4. Pre/Post-NAT When a Binding Changes Mid-Session

Suppose at 10:00:00 a TCP session is established over ISP-A:

```text
10:00:00 — LAN: 10.24.8.42:51520 → 198.51.100.20:443 TCP
10:00:00 — WAN-A: 203.0.113.10:42017 → 198.51.100.20:443 TCP
10:00:01 — S replies to 203.0.113.10:42017; C receives normally
```

At 10:05:00, the gateway fails over egress to ISP-B and a new policy applies SNAT:

```text
10:05:00 — LAN: 10.24.8.42:51520 → 198.51.100.20:443 TCP
10:05:00 — WAN-B: 203.0.113.11:49602 → 198.51.100.20:443 TCP
10:05:00 — S receives packet with NEW source endpoint while old session
            remains bound to 203.0.113.10:42017
10:05:01 — ACKs/responses still sent to old binding or S ignores packets
            not matching old TCP session; C sees retransmissions/timeouts
```

**Observed in the example:** same private source and TCP destination, yet the WAN tuple translated to a **new IP/port** after a route/NAT change. That is a strong sign of an unstable mapping. However, to prove **the outage stemmed from the NAT change**, verify packet failure timestamps, conntrack state, WAN failover logs, server handling, and the return path.

### 4.1. Why Does TCP Usually Fail to Continue When the Public Tuple Changes?

A server-side TCP connection is bound to its endpoint address/port pair. If mid-session it receives a segment from a **new source IP/port** carrying sequence numbers from the old connection, that segment normally **does not match the established TCP socket**. The server may reply with RST, drop it, or handle it per policy, rather than "attaching" the new segment to the old session. The application usually must **open a new connection** and, if appropriate, resume at the application layer (range requests, safe retries, session resumption).

Do not conclude every TCP failover must break sessions: if an HA system synchronizes **state and the external NAT address**, or preserves path/tuple and return routing, sessions can survive. Prove that pre/post mappings actually changed.

### 4.2. A New Source Port Is Not Always an Error

If the client **intentionally opens a new TCP connection**, it may pick a new ephemeral port, and NAT may select a different translated port. That is **normal**. The symptom to investigate is **an external tuple changing while the client believes it is still using the same connection**, or mappings shifting without a corresponding fresh connection on the inside.

To distinguish them, track TCP SYN/SYN-ACK/FIN/RST, private client address/port, sequence/ACK numbers, and socket identity—rather than comparing two access log lines with different IPs/ports a few minutes apart.

## 5. Conntrack Original/Reply Tuples: How to Read Without Confusion

In Linux netfilter, a conntrack entry normally stores **original direction** and **reply direction** details (field names depend on tool/version). Illustrative example:

```text
tcp 6 431900 ESTABLISHED
  src=10.24.8.42 dst=198.51.100.20 sport=51520 dport=443
  src=198.51.100.20 dst=203.0.113.10 sport=443 dport=42017
  [ASSURED]
```

**Meaning:** the original tuple describes the initiating direction from conntrack's viewpoint; the reply tuple is the expected tuple for return packets. With SNAT/PAT, you can observe the private original source and the translated external IP/port as the reply destination. Some tools also display NAT status flags, counters, marks, zones, labels, timeouts, TCP state, and offload flags.

Do not read the two `src=... dst=...` blocks as "two different clients." They represent **two linked directions** of a single tracked flow. DNAT entries show the inverse address pattern: original destination is public, reply source is the private backend. Exact interpretation depends on hook, namespace, zone, and NAT type.

### 5.1. Is Conntrack a List of TCP Sockets?

**No.** Conntrack tracks packets traversing a host/router per dataplane policy; it can hold entries for **forwarded traffic** with zero local application sockets open. `ss -tin` lists local kernel TCP sockets and will not necessarily show client sockets behind a gateway. Conversely, a cloud-managed NAT keeps its own state inaccessible via `conntrack -L` inside a VM.

### 5.2. Conntrack TCP State Differs from TCP Socket State

`ESTABLISHED` in conntrack is how the tracker models the flow, not proof an application request succeeded. It can linger after the application failed; flows can be one-way, have abnormal handshakes, or have stale NAT state. **`[ASSURED]`** is a conntrack state/flag, not a guarantee that the end-to-end connection is healthy or accepted by the server.

## 6. Types of NAT Mapping Changes That Cause Disruptions

| Event Type | Observed on Flow | What to Check |
| --- | --- | --- |
| **WAN failover changes public IP** | Public source IP changes mid-session | Per-interface NAT policy, HA/state sync, routes |
| **PAT changes source port** | Private 5-tuple stays the same, external port changes | Old mapping expired/lost; NAT allocator; failover |
| **Conntrack entry timeout** | Entry vanishes after idle; later reply fails to match | UDP/TCP state timeouts, keepalive/cadence, firewall |
| **Conntrack table full/eviction** | New flows fail, entries dropped or not created | Count/max, `insert_failed`/`drop` counters, memory |
| **NAT gateway restart/upgrade** | Many established flows break simultaneously | Reboot/state persistence, active/standby synchronization |
| **Asymmetric routing across two NAT devices** | Egress via NAT-A, reply enters NAT-B lacking state | Next hops, ECMP, return routes, HA design |
| **NAT pool/port range changes** | New/continuing mappings use different IPs/ports | Pool rules, translated tuple logs, port utilization |
| **Upstream CGNAT changes mapping** | Site gateway keeps private/WAN tuple while Internet tuple shifts | Measure at ISP/remote peer and CGNAT telemetry if available |
| **DNAT/VIP target changes** | New flows hit new backend; old flows may misroute if state lost | LB flow pinning/state, backend health, DNAT rules |
| **NAT hairpin/loopback path changes** | Same hostname works from Internet, fails inside LAN | Internal DNS, hairpin SNAT/DNAT, return routing |
| **UDP NAT rebinding** | External UDP source port changes after idle/network switch | QUIC migration/path validation, app peer binding |
| **Container/service mesh SNAT** | Pod/node source changes after reschedule/egress policy | CNI conntrack, node NAT, pod IP, overlay routing |

**Correlation warning:** a flow failing during failover does not prove missing NAT state; simultaneously, route withdrawals, tunnel drops, DNS resolver outages, health-check failures, or return-path shifts may occur. Gather logs and packets from both sides to isolate variables.

## 7. TCP, UDP, and QUIC React Differently

### 7.1. TCP: Connection Bound to Endpoints

TCP identifies sockets by both endpoints' addresses and ports. If NAT state vanishes yet the **exact same** external address/port is recreated and the return path still works, the flow may recover transparently; if the tuple changes, the remote socket usually rejects data as outside the existing session. Check **SYN/SYN-ACK, established data, ACKs/retransmissions, RSTs, and timeouts**.

A string of TCP retransmissions after NAT failover is a **symptom**, not proof of whether packets dropped at NAT or at the server. Capture on LAN and WAN to see which tuple the sender is retransmitting with and whether replies return to the right external address/port.

### 7.2. UDP: No TCP Handshake, State Usually Time-Based

UDP is connectionless at the transport layer. Many NATs/firewalls track a **UDP pseudo-flow** by tuple and idle timer. If the app does not send datagrams frequently enough, the mapping can expire. Inbound packets lacking a matching mapping may be dropped. A new outbound datagram after idleness can establish a **new binding** with a different port.

Consequently, VoIP, DNS over UDP, gaming, or telemetry services can "stop receiving replies after silence" even though initial tests succeeded. Separate **app intentionally stopping sends**, **NAT UDP timeout**, **firewall UDP policy**, and **server changing peer**.

### 7.3. QUIC: Connections Can Survive NAT Rebinding, but Not Always

QUIC over UDP uses **Connection IDs**, path validation, and implementation-specific rebinding/migration handling. If the client's public IP/port changes, some QUIC connections can continue if the server recognizes the CID/path and policy permits it. However:

- Not every implementation, proxy, firewall, or server allows all migration modes.
- CIDs can rotate or vary in length; short-header CIDs are not self-describing.
- IP/port changes can trigger **path validation**, anti-amplification limits, congestion resets, and brief stalls.
- Some apps/proxies bind sessions to network addresses or other identities and still time out or reconnect.
- 1-RTT QUIC packet numbers/ACK frames are encrypted; **UDP pcaps without secrets do not show loss recovery details**.

An HTTP/3 request succeeding after a Wi-Fi→4G switch **might** be QUIC migration, or the app might have retried on a new connection. Inspect **client/server QUIC event logs/qlog**, request IDs, and connection identities rather than inferring from the UDP 5-tuple alone.

### 7.4. HTTP/2, HTTP/3, and Retries Can Mask Flow Breaks

Clients/proxies may reconnect and automatically retry safe GETs, leaving users seeing only a latency spike. For POST/PUT or requests with side effects, retries are unsafe without server-side idempotency keys/logic. NAT failure analyses should log **socket lifecycles, HTTP request attempts, and gRPC retries/deadlines** to separate "transport session broke" from "business transaction ultimately succeeded."

## 8. NAT Binding Timeouts and Conntrack Timeouts

An entry can be deleted after enough time without new packets, yet **no single timeout value** applies across all TCP/UDP/ICMP/NAT implementations. Linux conntrack has per-protocol and per-TCP-state timers; cloud NATs, home routers, firewalls, and CGNATs enforce different policies. Base your reasoning on **the active state at failure time**, not another article or guessed defaults.

| Protocol / State | What to Observe | Common Mistakes |
| --- | --- | --- |
| TCP pre-established | SYN/SYN-ACK/ACK, half-open state timers | Using established timeout to explain SYN timeouts |
| TCP established | Last activity, retransmissions, conntrack TCP state, FIN/RST | Assuming no payload means the connection stays alive forever |
| TCP closing/FIN/`TIME_WAIT` | Entry cleanup/reuse, socket state | Counting lingering entries as active flows |
| UDP request/reply | Bidirectional datagrams, UDP timeout/stream timer | Treating UDP as an "established" TCP socket by handshake semantics |
| UDP one-way/keepalive | Actual idle timer and send cadence | Increasing keepalives without checking overhead/authorization |
| QUIC post-migration | CID/path validation, UDP tuple/time, qlog | Assuming QUIC always survives every NAT rebinding |

### 8.1. Keepalives Do Not Automatically Cure NAT Issues

Apps or transports can use keepalives to lower NAT idle-timeout risk, but keepalives must fit network, device, battery/bandwidth, and policy constraints. **OS TCP keepalive** intervals may exceed NAT idle timeouts; **HTTP/2 pings**, **QUIC PINGs**, or UDP app heartbeats behave differently. If keepalives traverse a **different path** or are not counted as valid activity by the NAT tracker, mappings can still expire.

Do not aggressively increase keepalive frequency everywhere to "hold connections forever": that increases load, mobile/battery drain, and masks state-sync bugs. First measure actual idle periods, mapping lifetimes, and application needs.

### 8.2. Conntrack Saturation Causes Failures with a Different Pattern

When the conntrack table runs out of room, new flows may fail to be tracked/forwarded while established flows keep working. If an incident reports "existing sockets work, only new connections time out," inspect **count/max, `insert_failed`, drops**, queues, NAT port exhaustion, and connection rates—rather than assuming existing flow bindings changed.

A `table full, dropping packet` log signals conntrack pressure, but verify the **exact namespace/zone** and timestamped counters; never raise `nf_conntrack_max` arbitrarily because of memory cost and because it leaves the flow-generation cause unaddressed.

## 9. CGNAT, Multi-Tier NAT, and Failures from External Port Changes

In a site with a NAT router/modem and an ISP running **Carrier-Grade NAT (CGNAT)**, a flow can be translated **twice**:

```mermaid
flowchart LR
    C["Client<br/>10.24.8.42:51520"] --> R["Site router<br/>100.64.1.10:42017"]
    R --> I["ISP CGNAT<br/>203.0.113.10:60312"]
    I --> S["Server<br/>198.51.100.20:443"]
```

`100.64.0.0/10` is the shared address space for carrier-grade environments; in the diagram, `100.64.1.10` is illustrative. The public peer on the server side sees `203.0.113.10:60312`, not the site's internal NAT mapping. Therefore:

- The site router's `conntrack` can **stay steady** while the upstream CGNAT mapping changes.
- A `curl` traversing a proxy may report the **proxy's remote peer**, not the egress IP seen by the server.
- Cross-check **server access/network logs** or an authorized egress-check endpoint, plus ISP logs if available; never assume the modem's WAN IP is the true public IP.
- CGNAT can enforce **per-subscriber port limits**; inspect port/byte/session caps rather than looking solely at bandwidth.

**NAT hairpinning** can also produce "calling the public hostname fails inside LAN, works from the Internet": internal clients hit the site's own public IP, requiring DNAT and potentially hairpin SNAT so replies return through the right device. Check split DNS, hairpin rules, and actual backend-seen sources before changing anything.

## 10. Asymmetric Routing and NAT State

A flow may exit via **NAT-A** yet replies return via **NAT-B** due to ECMP, BGP failover, gateway routing, or inconsistent cloud attachments:

```mermaid
flowchart LR
    C["Client"] --> A["NAT-A<br/>holds binding"]
    A --> S["Server"]
    S -. "Reply via new route" .-> B["NAT-B<br/>lacks state"]
    B -. "Drop / no reverse mapping" .-> C
```

NAT-B may drop the reply for lacking a binding, or apply a wrong mapping; **replies never cross NAT-A**, so reverse NAT back to the client never runs. This is a state/path failure, not necessarily a "hung TCP server."

### 10.1. Asymmetric Routing Does Not Automatically Break Every Network

Pure L3 routing permits forward and return paths to differ if routes are valid. Problems arise when NAT/stateful firewalls must inspect **both directions** or enforce reverse-path filtering. To verify:

1. Capture packets on **ingress/egress of both NAT-A and NAT-B** inside the error window.
2. Record the outbound translated 5-tuple and which gateway actually receives replies.
3. Inspect conntrack/state-sync/HA failover counters and pre/post-change routes/policies.
4. Check capture/log blind spots: hardware offload, ECMP hashing, NAT zones, VRFs.
5. If HA design requires session preservation, verify **state replication and public VIP ownership**, not just that the standby node reports "up."

Do not suggest "forcing all traffic back through NAT-A" without weighing redundancy design and policy; route edits require coordination with network owners.

## 11. When Two NAT Gateways Share One Public VIP

An active/standby cluster can move ownership of the **same public IP/VIP** between nodes A and B. Here the **public source IP does not change**, so checking only the NAT external IP cannot tell you whether state survived.

At least three possibilities exist:

| Post-Failover | Binding and Reply Behavior | Signs |
| --- | --- | --- |
| **Full state replication** | B holds matching NAT mappings and connection state; route/MAC/VIP ownership intact | Old flows can continue; pcaps show replies returning to client |
| **VIP kept, NAT table unsynced** | B receives packets with old public IP/port but lacks reverse translation | Old flows time out; new flows allocate mappings and succeed |
| **State present, route/policy broken** | B has entries, yet replies are filtered or sent out the wrong interface | Conntrack present, drop counters or route lookups abnormal |

To prove an **old flow truly survived failover**, observe post-switch packets/ACKs/responses—not just an HA table showing `state: active`. Testing with a **new connection** does not prove continuity for pre-failover connections.

## 12. Reading NAT/Conntrack State on Linux Without Altering Config

The following commands are **read-only examples** on a Linux gateway using conntrack inside an authorized namespace. They may require admin privileges for full output. Fields/paths vary by kernel, `iproute2`, nftables/iptables, and platform config; missing tools or entries do not mean the device **performs no NAT**.

### 12.1. Inspecting Routes, Rules, Interfaces, and Netfilter

```bash
# Read-only routes/interfaces
ip -br addr
ip -4 route show table all
ip -4 rule show
ip -4 route get 198.51.100.20 from 10.24.8.42 iif lan0

# Read IPv4 forwarding state without writing
sysctl net.ipv4.ip_forward

# nftables: inspect ruleset, noting nat hooks/prerouting/postrouting
sudo nft -a list ruleset

# If using iptables frontend, view NAT/filter rules
sudo iptables -t nat -S
sudo iptables -S FORWARD
```

**Note:** `ip route get ... from ... iif ...` simulates a kernel lookup for the given inputs; it sends no packets and does not prove NAT/conntrack rules fired. With fwmark/VRF policy routing, tunnels, eBPF/XDP, offload, or other namespaces, results may diverge from live flows. `nft -a list ruleset` or `iptables -S` lists active rules without showing which ones matched the flow; use counters/trace if permitted.

### 12.2. Inspecting Conntrack Entries and Counters

```bash
# Read conntrack table if the tool is installed
sudo conntrack -L -p tcp
sudo conntrack -L -p udp

# Filter by original source if supported by conntrack version
sudo conntrack -L -s 10.24.8.42

# Summary stats from conntrack tool
sudo conntrack -S

# Common read-only sysctl values
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# Selected timers; exact names/availability depend on kernel and modules
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
```

`conntrack -L` output can contain **user connection details/target addresses**; read only within scope and restrict sharing. On busy gateways, dumping the whole table produces massive output and load; filter by IP/protocol and the specific session under study. For cloud-managed NAT or dedicated appliances, use **official APIs/telemetry** instead of assuming these Linux commands exist.

### 12.3. Recording Conntrack Events Over a Short Window

```bash
# Observe events over time only; DO NOT delete/flush state
# Requires authorization; avoid huge output on busy gateways
sudo conntrack -E -p tcp
```

Depending on kernel/modules/event masks/tool version, events may include **NEW, UPDATE, DESTROY**, tuples, state, and timeouts. **Not seeing a `DESTROY` event does not prove an entry was not deleted**: netlink events may drop, be disabled, start too late, or flows may run in offload/another dataplane. To diagnose timeout causes, pair events with **before and after** conntrack snapshots and NAT/route logs.

**Never use `conntrack -D`, `conntrack -F`, or `sysctl -w` in production to "test"**: those destroy state and can drop large numbers of live connections.

## 13. Understanding Netfilter NAT Hooks and Why Bindings Do Not Follow New Rules

In Linux netfilter, NAT typically participates on the initial packet of a connection, establishing a binding in conntrack; subsequent packets of the same flow reuse the **stored state** rather than re-running full NAT selection like the first packet. Therefore:

- **Changing a NAT rule does not necessarily remap established flows immediately.**
- While state holds the old binding, traffic may keep using the old public IP/port until the connection expires or closes.
- If state vanishes or traffic enters a **different conntrack zone/namespace**, the same private 5-tuple can be **treated as a new flow** and pick a different binding.
- DNAT and SNAT can combine; a mid-path capture may observe a partially translated tuple.
- An incrementing rule counter does not prove the **specific** failing flow matched that rule, especially on multi-client gateways.

### 13.1. Path of an SNAT Flow (Conceptual)

```text
Client packet ingress (LAN)
  -> routing / policy / filtering (order depends on hook/context)
  -> SNAT decision in NAT postrouting for new flow
  -> create/retain conntrack NAT binding
  -> transmit WAN with translated source
Reply ingress (WAN)
  -> match conntrack reply tuple and reverse NAT
  -> route/filter toward LAN client
```

This is a **conceptual** diagram and does not replace exact hook-priority charts across all kernels, bridges, NATs, or tunnel setups. Interface captures do not always reflect netfilter hook order; with hardware offload, some packets bypass software hooks.

## 14. Recording Packet Captures on Both Sides of NAT

The aim of capturing is to correlate **matching payload/sequence/timing** across two different tuples. Pick a brief window capturing **LAN ingress**, **WAN egress**, **WAN reply**, and **LAN return**, alongside NAT/conntrack events if available.

```bash
# Terminal A: LAN side, pre-SNAT
sudo tcpdump -i lan0 -nn -s 0 -w nat-lan.pcap \
  'host 10.24.8.42 and host 198.51.100.20 and tcp port 443'

# Terminal B: WAN side, post-SNAT; filter by actual public tuple
sudo tcpdump -i wan0 -nn -s 0 -w nat-wan.pcap \
  'host 198.51.100.20 and tcp port 443'

# When investigating UDP/QUIC, capture UDP and MTU-related ICMP separately
sudo tcpdump -i wan0 -nn -s 0 -w nat-udp.pcap \
  'host 198.51.100.20 and (udp port 443 or icmp or icmp6)'
```

**Capture both sides simultaneously** while reproducing, or ensure clocks are tightly synchronized. `-s 0` saves headers/payloads and can capture sensitive data; run only on authorized paths with strict retention and access controls. If the actual post-NAT IP differs from the example or DNS/LB rotates the server IP, update filters accordingly.

### 14.1. Correlating TCP When NAT Changes the 5-Tuple

On a **standard L3/L4 NAT that does not terminate TCP**, TCP sequence/ACK numbers and payload typically remain intact across address/port rewrites, though checksums are recalculated. You can correlate via:

1. Matching timestamps within the same window.
2. Identical TCP flags (SYN, ACK, FIN, RST) and relative/absolute sequence numbers.
3. Matching TCP payload length and payload fingerprints where security policy allows.
4. NAT mapping logs linking original↔translated tuples.
5. Corresponding reply packets returning with the reverse-translated tuple.

**Exceptions:** TCP proxies/L7 gateways terminate the connection and open a separate one; TCP SEQ/ACK will **not match**. Offload (GSO/GRO/TSO), checksum offload, capture packet loss, and tunnel encapsulation can also alter observed packet sizes or timings. In those cases, prioritize logs/connection IDs/traces over forcing frame-for-frame matching.

### 14.2. Wireshark Display Filters for Each Side

```text
# Apply one display filter at a time, not the whole block at once
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.analysis.retransmission
tcp.flags.reset == 1
ip.addr == 10.24.8.42 && tcp.port == 443
ip.addr == 203.0.113.10 && tcp.port == 443
ip.addr == 203.0.113.11 && tcp.port == 443
udp.port == 443
icmp
icmpv6
```

These are Wireshark **display filters**, distinct from `tcpdump` capture filters. After a binding change, WAN packets may carry a **new** public IP; filtering only on the old IP creates a **false negative** suggesting zero egress. For DNAT, filter by the private destination inside and the public VIP outside.

### 14.3. Missing Packets at One Point Is Conditional Evidence

Not seeing packets at a capture point can result from:

- Wrong interface/namespace/VLAN/VRF/bridge or missing tunnel inner/outer view.
- NAT rewrote IP/port so the filter excluded the packets.
- Hardware offload/fast path, oversubscribed SPAN, `tcpdump` dropped packets, or clock skew.
- Packets traversed an alternate ECMP/backup path.
- Flow dropped before the actual capture point.

Only assign "packets vanished between A and B" after verifying capture coverage and adjacent observation points.

## 15. Workflow for Isolating a Flow Broken After NAT

**Guiding question:** "Where was the last packet of **that exact session** still observed, with what tuple, before and after disconnect?" Follow repeatable steps:

1. **Lock down the initial flow:** private client IP:port, server IP:port, protocol, timestamp, and socket/connection/request ID if available.
2. **Capture the healthy binding:** conntrack original/reply tuples, translated public IP:port, egress interface/gateway, last activity, and state/timeout.
3. **Record the exact disruption time:** WAN failover, conntrack destroy event, NAT pool update, timeout, idle duration, node restart, or port allocation errors.
4. **Trace the first packet after failure:** on LAN, does it keep the old original tuple or did the client open a new socket? Is there a fresh SYN or only ACK/data/retransmissions from the old connection?
5. **Compare the WAN translated tuple:** did public source/port stay the same? If it changed, was old state lost or did egress policy shift to another NAT?
6. **Find the server's reply:** did it send to the old public tuple, the new tuple, or send nothing? Any TCP RST or ICMP errors?
7. **Locate missing reverse NAT:** which gateway received the reply, does its conntrack hold a valid entry, and what do firewall rules do?
8. **Separate app from transport:** did TLS/HTTP time out **after** repeated TCP retransmissions, or did the server return an explicit error? Check backend logs and deadlines.
9. **Compare with a new connection:** run an authorized fresh request after recording old traces; distinguish "old connection broke, new connection works" from a full network outage.
10. **Write a scoped conclusion:** state the binding change, drop location, and measurement limits; only authorized owners change routing/NAT/firewalls and then verify recovery.

### 15.1. Before/After Observation Table to Save

| Attribute | Before Incident | After Incident | Meaning If Different |
| --- | --- | --- | --- |
| Client private 5-tuple | `10.24.8.42:51520 → S:443 TCP` | Identical | Likely the same old TCP socket; verify SEQ/SYN |
| WAN external source | `203.0.113.10:42017` | `203.0.113.11:49602` | SNAT binding/path changed |
| Handling gateway | NAT-A | NAT-B | Check state sync and return routing |
| Conntrack original/reply | Present, `ESTABLISHED` | Missing / different zone | Flow may have been treated as new |
| TCP flags | ACK/data | ACK/retransmission, no SYN | Client likely has not reconnected |
| Server response | ACK/TLS/HTTP | RST or missing | Verify server capture/return path |
| Client outcome | HTTPS works | Timeout / connection reset | Symptom; insufficient alone to blame NAT |
| New TCP connect | Not tested | Succeeds | Supports old-state failure; does not prove sole cause |

**Hold comparison conditions constant.** If "before" was client A and "after" was client B, differing private sources and NAT mappings are normal. If DNS returned a different IP or an LB picked another peer, do not call it "NAT randomly changed binding" without correlating the specific flow.

## 16. Distinguishing NAT Remapping from Normal Reconnects

In apps using connection pools, browsers, mobile VPNs, or HTTP/2, many sockets can coexist. Two probes showing different source ports may reflect the client **opening a new connection**, not an existing binding changing.

| Evidence | Legitimate Reconnect | Suspicious Mid-Session Binding Change |
| --- | --- | --- |
| Client TCP capture | **New SYN** with new source port or socket | No new SYN; still data/ACK/SEQ from old session |
| Conntrack | New entry created after fresh SYN/flow | Old original tuple shows unexpected new reply tuple/translated port |
| App logs | Connection closed then new connection opened for new request | App retains connection and hits retransmissions/timeouts |
| QUIC/UDP | UDP tuple changes alongside migration or new CID/session per qlog | Unexpected rebinding, failed path validation, or server rejects new peer |
| Timing | Matches idle close, pool rotation, or browser behavior | Coincides with NAT HA failover/restart/timeout/route flap |

**Especially with HTTP/2:** one TCP connection carries many streams; if it breaks, the client may retry some requests over a new connection. **Do not conclude each HTTP request has its own NAT binding** when they share one socket. With gRPC streaming, a NAT state shift can kill a long-running stream even while new unary RPCs succeed.

## 17. TCP State Matrix: SYN, Data, FIN, RST, and Timeouts

| LAN/WAN Capture | What Can Be Concluded | Next Inspection Target |
| --- | --- | --- |
| Client sends SYN, no WAN SYN seen | Unverified whether packet left NAT | Route, firewall, conntrack table/full, wrong interface/filter |
| WAN SYN shows translated tuple, server sees nothing | Suspect WAN/ISP/remote ingress segment | Two-sided pcaps, routes/ACLs/CGNAT |
| Server sees SYN and sends SYN-ACK to public tuple, WAN misses it | Suspect return path/ISP/NAT ownership | Remote egress, NAT ingress, routing |
| WAN sees SYN-ACK, LAN does not | Suspect reverse NAT/state/firewall or capture | Reply tuple, conntrack state, FORWARD rules |
| Established LAN data, WAN tuple changes, server sends RST | Strong evidence remote endpoint rejects unknown tuple for old socket | NAT failover/state logs, TCP tuple/SEQ |
| Established LAN data, WAN misses it | Packet filtered/routed elsewhere or wrong capture | NAT state/zone, policy, routes, counters |
| Server ACKs old public tuple, new gateway drops lacking state | Likely return-path/state mismatch | HA state sync, public VIP ownership, conntrack |
| Clean FIN/RST and client sends fresh SYN | Normal session lifecycle | App pool, idle timeout, server keepalive |
| TCP retransmissions climb, no RST | Sender awaits unreceived ACK | Bidirectional pcaps, NAT tuples, server logs |

When the server sends RST, do not immediately declare "NAT is broken": RST can also stem from the app closing the socket, firewall TCP resets, proxy timeouts, or out-of-state segments. Inspect **the exact RST source hop, sequence context, NAT mapping, and server-side events**.

### 17.1. TCP Retransmission Is a Symptom of Missing ACKs

If a client retransmits bytes after failover, at least three possibilities exist:

1. Packets **never leave the gateway** due to conntrack/policy/routing.
2. Packets exit the gateway via a **new binding**, so the server does not recognize them as the old TCP connection.
3. Packets reach the server under the old binding, yet **returning ACKs** drop due to routing/NAT state.

`tcp.analysis.retransmission` alone in Wireshark cannot separate these three. Correlating ACK/SEQ with pre- and post-NAT captures is the decisive measurement.

## 18. UDP and QUIC: Interpreting Timeouts by Actual Activity Cadence

A UDP app may send a datagram after 45 seconds of idleness and fail because a specific NAT retains bindings for less than that duration. Yet **45 seconds is not a universal default**; measure/read the actual timeout. Since UDP has no TCP SYN to flag a "new flow," collect:

- Socket/client session ID or authorized QUIC Connection ID/qlog.
- Datagrams before and after idle, private/translated source ports, destination, and protocol.
- Conntrack NEW/DESTROY events or state snapshots in the window.
- Which source endpoint the server sees, and whether it pins peer tuple/session.
- Whether server replies return to the new public mapping or keep targeting the old mapping.

### 18.1. Example of Post-Idle UDP Request/Response

```text
t=0 s    Client 10.24.8.42:53001 → S:50000 UDP
         NAT maps to 203.0.113.10:41001
t=1 s    Server replies to 203.0.113.10:41001, client receives
t=90 s   No application datagrams in this period (hypothetical)
t=91 s   Conntrack old entry no longer present at gateway
t=92 s   Client sends again with same private tuple
         NAT maps to 203.0.113.10:49231
t=93 s   Server still sends unsolicited data to 203.0.113.10:41001
         -> old binding no longer exists; client misses response
```

**Supports the hypothesis:** old entry vanished before the new packet; NAT picked a new external port; the server replied to the old port because it cached the prior peer endpoint. **Cause of entry loss remains unknown** without timers/events/logs: could be idle expiration, eviction, manual flush, failover, or NAT restart.

### 18.2. Endpoint-Dependent Mapping and Filtering

Some NATs reuse external bindings or admit inbound packets differently depending on **remote IP/port**. This affects UDP P2P, STUN/TURN, VoIP, and QUIC. Never label any NAT "full cone" from a single test; **mapping** and **filtering** behaviors are separate, and real environments vary by policy, timeout, and NAT tier.

When investigating authorized UDP apps, record the **actual remote peer**, per-peer NAT binding, and inbound policy. One UDP datagram reaching a public port does not prove the app can receive from all sources.

### 18.3. QUIC Connection Migration: Do Not Mix Up with NAT Port Mapping

QUIC can switch from an old tuple to a new tuple via path validation; in `qlog`, check packets received/sent/lost, path validated/failed, transport/app close reasons, and connection identity. For HTTP/3, verify with the same request ID/protocol; a webpage succeeding via **HTTP/2/TCP fallback** does not prove the old QUIC session survived.

## 19. Port Exhaustion: Running Out of PAT Ports Is Not "Mapping Changed"

A public IPv4 address holds a finite number of TCP/UDP ports per protocol and allocation policy. When too many flows contend for an address/port pool, NAT may fail to allocate new mappings. Common signs:

- New connection timeouts/failures rise while existing established flows continue.
- NAT logs report **port allocation failure**, pool exhaustion, or per-subscriber session limits (naming varies by platform).
- Many clients/containers share an SNAT public IP, with a traffic burst toward one or a few targets.
- New workloads/deploys spike flow volume while failure counters climb concurrently.

### 19.1. Do Not Estimate Available Ports by Counting 65,535 Naively

Port 0/reserved ranges, policy, per-destination tuple reuse, protocol separation, port preservation, collisions, quotas, and addresses in the NAT pool all affect usable mappings. Some NATs can share the same external port across distinct remote endpoints when mapping/filtering permits; others cannot. **Never apply a rule like "one public IP = exactly N concurrent connections"** without knowing the platform and policy.

### 19.2. Verification Checks

Correlate NAT pool utilization, failed allocations, conntrack count/max, new-flow rate, 5-tuple distribution, backend connection pooling, retries, and timestamps. On cloud NAT, inspect **drops, out-of-ports, active connections/allocations** for the specific service. A `no free ports` log is stronger than inferring from missing SYN-ACKs in a pcap, yet still verify scope, timestamp, and tenant.

## 20. Cloud NAT and Kubernetes: State May Not Live on the VM

Cloud paths can apply SNAT at node egress, managed NAT gateways, load balancers, firewall appliances, or service meshes. State can live entirely outside the application VM. Therefore:

| Where to Check | What to Identify | Evidence |
| --- | --- | --- |
| VM/client | Source IP, route, socket/UDP session, DNS | `ip route get`, socket metrics, pcap |
| Kubernetes pod | Pod IP, container network namespace, CNI policy | Pod/host dataplane logs, CNI metadata |
| Node/egress gateway | SNAT address/port, conntrack namespace/zone | Conntrack/logs/captures on the exact node |
| Cloud NAT gateway | Public egress IP, port allocation, flow lifetime | Official cloud NAT metrics/logs |
| LB/firewall appliance | L4 state, DNAT/SNAT, HA sync, ACLs | Per-flow logs/state, VIP/routes |
| Server/Internet peer | Public source tuple and TCP/UDP response | Peer capture, application/network logs |

**Namespace note:** `conntrack -L` inside a pod or VM cannot see state on the **node** or a managed NAT. A path through cloud NAT outside the VM leaves VM pcaps showing only private sources, even if the public egress IP changes on failover. Ask cloud admins for flow mappings and event logs from the exact service.

### 20.1. Recording IPs Before/After Each Layer

With multi-layer NAT, a two-column table is insufficient. Build a chain:

```text
Client private tuple
  -> pod/node tuple (if Kubernetes SNAT)
  -> VPC/private egress tuple
  -> cloud NAT public tuple
  -> ISP/CGNAT tuple (if any)
  -> server peer tuple
```

In some architectures, a proxy/WAF **terminates TCP** and opens a new connection; that is no longer pure NAT. Switch from matching TCP sequences across NAT to **request IDs/traces** to link the two connections.

## 21. DNAT: How Changing the Target Backend Causes Disruptions

Although typically illustrated with SNAT, **DNAT** also relies on state and flow pinning:

```text
External client: 192.0.2.80:55000 -> VIP 203.0.113.10:443 TCP
After DNAT:     192.0.2.80:55000 -> backend 10.50.3.11:443 TCP
Return:         backend 10.50.3.11:443 -> 192.0.2.80:55000
Reverse NAT:    VIP 203.0.113.10:443 -> 192.0.2.80:55000
```

If a DNAT rule switches target to `10.50.3.12`:

- **New connections** may route to B under the new rule.
- **Established connections** may remain pinned to A via the existing conntrack binding.
- If state is lost, mid-session packets are treated as a new flow and sent to B; B has no matching TCP socket and may reset/drop them.
- If the frontend is an **L7 proxy**, individual requests may route to different backends by design; do not infer DNAT remapping merely because HTTP upstream host changed.

With DNAT, verify whether **replies are reverse-NATed back to the VIP**. If a backend routes directly to the ISP, replies can bypass the NAT gateway carrying a private source or wrong public endpoint, preventing client receipt. That is a return-path/translation fault, not necessarily broken backend code.

## 22. Separating NAT Faults from DNS, Routing, TLS, and HTTP

| Symptom | Evidenced Layer | Could NAT Be Involved? | Distinguishing Check |
| --- | --- | --- | --- |
| DNS NXDOMAIN, no packet sent to IP | DNS | Not the direct cause of that lookup | Resolver, zone, cache |
| Client route chooses wrong gateway | IP routing | Intended gateway's NAT may be bypassed | `ip route get`, traceroute/pcap |
| TCP SYN leaves LAN, not WAN NAT | Forwarding/NAT/firewall | Possibly | Conntrack, NAT rules, drop counters, alternate egress |
| TCP established then drops on failover | State/route/transport | **Suspect** if public binding shifted/vanished | Compare tuples, conntrack, reply path |
| TLS certificate mismatch from the start | TLS | NAT does not cause wrong certs | SNI, Host, TLS terminator/proxy |
| HTTPS HTTP 403 from WAF | HTTP/L7 policy | SNAT can affect IP-based rules but does not generate 403 itself | WAF rules, observed source IP, request ID |
| HTTP 404 from app | HTTP/app routing | Insufficient evidence of NAT fault | Gateway routes, app logs |
| TCP retransmissions rising | UnACKed transport | Could be NAT/drop/ACK loss/queue | Two-sided pcaps, tuples, ACKs |
| Small requests work, large packets hang | PMTU/congestion/policy | NAT/tunnel may contribute, not guaranteed | ICMP Frag Needed/PTB, MSS, MTU, pcap |
| UDP/QUIC loses replies after idle | UDP mapping/app session | **Possible** expired binding | Before/after port mappings, qlog, server peer |
| Old HTTP/2/gRPC stream fails, new unary succeeds | Long-lived connection lost | Possible conntrack timeout/failover | TCP socket, conntrack, deadline/retry logs |

A flow whose **public source IP changed** can also be rejected by server-side policy (IP allowlists) or auth/session IP binding. Separate **transport-path issues** from **application policies reacting to the new egress IP**. Never open allowlists without verifying architecture, identity, and access ownership.

## 23. Diagnostic Scenarios with Solutions

### Scenario A — WAN Failover: Old TCP Sessions Die, New Sessions Succeed

**Hypothetical facts:** ISP-A used `203.0.113.10:42017`. On failover to ISP-B, the same private TCP tuple `10.24.8.42:51520 → S:443` appears on WAN as `203.0.113.11:49602`. The server has no established socket for the new endpoint. The client retransmits and times out; a fresh TCP connection with a new SYN succeeds over ISP-B.

**Assessment:** the external binding changed while the client continued the old flow. That plausibly caused the server to reject subsequent segments for the old socket. Check HA/state, policy routing/SNAT, WAN ownership, and server pcap to confirm RST/drop/ACK rather than just tweaking HTTP timeouts.

**Recovery check:** after design-aligned remediation, test **both pre-existing sessions across planned lab failover** and new session establishment; record tuples, ACKs, and application responses. If the architecture does not preserve sessions across public IP changes, app reconnect/retry behavior must be explicitly handled.

### Scenario B — NAT Table Full, New Connections Fail

**Hypothetical facts:** `nf_conntrack_count` approaches `nf_conntrack_max`, `insert_failed`/`drop` rise in the same window, and new client SYNs do not appear mapped on WAN. Existing established TCP connections keep transferring.

**Assessment:** suspect conntrack capacity/flow-allocation exhaustion, not existing bindings changing. Check burst sources, connection pooling, leaks, per-client quotas, and actual NAT port pools. Never raise max without sizing RAM and analyzing traffic causes.

### Scenario C — UDP Receives Replies Before Idle, Fails After Idle

**Hypothetical facts:** server recorded source `203.0.113.10:41001`. After 90 seconds of silence, the gateway has no entry; the client sends fresh UDP and receives public port `49231`, while the server sends events to `41001`.

**Assessment:** the external source endpoint changed after the old binding expired; replies to the old port lost reverse NAT. Inspect idle timers, app heartbeat cadence, server peer-update logic, NAT events, and UDP policy. Do not default to infinite timeouts.

### Scenario D — HA Shares Same VIP but Lacks State Replication

**Hypothetical facts:** public VIP stays `203.0.113.10` across active/standby failover, yet the new node lacks `:42017 → 10.24.8.42:51520`. The server replies to VIP:42017; the new node drops it for lacking state. New LAN connections create fresh mappings and work.

**Assessment:** public IP **did not change**, yet NAT/conntrack state was lost. Check HA state-sync logs, VIP ownership/routing, reverse mappings, and pcaps on the new node; do not assume healthy continuity just because VIP/HA status is green.

### Scenario E — ECMP Sends Replies to the Wrong Firewall

**Hypothetical facts:** outbound traffic via NAT-A creates an entry; ECMP return routing selects NAT-B. NAT-B logs `INVALID`/no state for the reply, while NAT-A sees no reply. Client sees only SYN retransmissions.

**Assessment:** asymmetric routing/state mismatch is a strong candidate. Verify both gateways and routes to the public VIP; coordinate with networking on session-aware routing, state sharing, or topology. Never down a production gateway to test.

### Scenario F — App HTTP 403 After Egress IP Change

**Hypothetical facts:** TCP/TLS/HTTP reach the edge, yet after WAN failover the public source shifts from `203.0.113.10` to `203.0.113.11`. WAF logs return HTTP 403 for the new IP under an allowlist rule for that exact request ID.

**Assessment:** the **new** transport/connection reached L7; the failure is **policy against the new public source** tied to NAT egress, not necessarily conntrack breaking old TCP. Verify approved egress IPs and rule owners; do not widen the WAF blindly.

### Scenario G — Kubernetes Node Reschedule Changes Egress Source

**Hypothetical facts:** old pod ran on node-A with SNAT `203.0.113.10`, new pod runs on node-B with egress `203.0.113.11`. External API allows the old IP and rejects the new IP.

**Assessment:** a **new workload/socket** got a different egress IP after rescheduling; this does not prove an old conntrack entry was remapped. Check pod lifecycle, node/CNI egress NAT, cloud NAT policy, and server allowlists. Maintain consistent egress identity/policy per design.

### Scenario H — Calling Public Hostname from LAN Loses Replies

**Hypothetical facts:** a LAN client calls a hostname resolving to the router's own public VIP; DNAT sends the request to a LAN server with **no hairpin SNAT** while the server has a direct route to the client. The server replies directly from its private IP→client, while the client expects the public VIP as peer.

**Assessment:** the return path bypassed NAT so reverse DNAT never ran, causing a tuple mismatch. Check server→client packets, hairpin rules, and split DNS. Depending on architecture, choose split DNS or properly scoped hairpin NAT after analyzing sources/destinations and policies.

### Scenario I — QUIC Keeps Session Alive After Rebinding

**Hypothetical facts:** a QUIC client uses `203.0.113.10:50001` then shifts to `203.0.113.10:53321`. Server `qlog` records successful path validation and the request ID continues on the same connection; HTTP/3 streams succeed.

**Assessment:** NAT rebinding occurred without **disrupting the application** in this example. Never claim "changing public source port always drops connections"; base conclusions on the specific transport and endpoint evidence.

### Scenario J — "Conntrack Entry Vanished" Due to Checking Wrong Namespace

**Hypothetical facts:** an engineer runs `conntrack -L` inside an application container and finds no flow; node egress NAT actually runs in the host namespace, and cloud NAT sits outside the node. HTTPS flows work normally.

**Assessment:** the inspected table does not belong to the NAT dataplane in use. Locate the **right node/namespace/zone/managed service** and re-measure. Never infer conntrack deletion after checking a table that never tracks those flows.

## 24. Quick Decision Table: What You See vs. Where to Investigate

| Initial Signal | Minimal Explanation | Priority Next Checks |
| --- | --- | --- |
| Private TCP 5-tuple stays fixed, translated tuple shifts mid-session | Mapping/path changed | Conntrack state, NAT rules, failover, server response |
| Public VIP unchanged yet old flows break after failover | State may be lost despite same IP | HA sync, reverse mapping, new vs. old flow |
| NAT-A holds entry, NAT-B receives reply and logs `INVALID` | Asymmetric path/state mismatch | ECMP/route/VIP ownership |
| UDP source port shifts after idle, server sends to old port | Rebinding + stale peer endpoint | UDP timeout, server peer updates, qlog |
| New TCP SYNs fail, established flows work, conntrack full counters climb | Capacity/port allocation likely constrained | Count/max, `insert_failed`, NAT pool |
| WAN pcap sees no packets post-failover | Routed/filtered elsewhere or wrong capture | Selected route, interface, logs, alternate WAN capture |
| WAN sees packets, server does not | Suspect WAN/remote policy segment | ISP/cloud path, CGNAT, remote capture |
| Server sends ACKs to old external tuple | Return path uses stale endpoint | NAT state, route, app endpoint tracking |
| TCP data ACKed both ways yet HTTP 403 | Transport worked for that request; L7 policy | WAF/auth/app logs and egress source IP |
| HTTP/3 succeeds after NAT rebinding | QUIC/app handled path change | `qlog`/path validation, HTTP version |
| No conntrack visible on VM | State location unknown | Namespace, CNI, cloud NAT/managed firewall |
| 4xx/5xx only in one region or ISP | Pool, policy, edge, route, or NAT differs | Per-region egress IP, request IDs, flow logs |

## 25. NAT Mapping Change Investigation Report Template

```text
Incident ID / ISO 8601 timestamp + timezone:
Symptoms, start time, and affected clients/sites:
Target DNS/hostname, actual peer IP, protocol, and port:
Private source IP:port, destination IP:port, 5-tuple:
NAT devices/cloud services along the path:
Capture A LAN original tuple and timestamp:
Capture B WAN translated tuple before failure:
Capture B WAN translated tuple after failure:
Conntrack namespace/zone, original tuple, reply tuple, state:
Last seen, timeout, ASSURED/UNREPLIED flags (if any):
NAT pool IP/port utilization, failed allocations:
WAN route/ISP/HA events and public VIP ownership:
Firewall ACCEPT/DROP/INVALID or reverse NAT logs:
Which tuple server received, which tuple server replied to:
Which boundaries outbound/return packets reached:
TCP SYN/SYN-ACK/ACK/SEQ/retransmissions/RST or UDP session:
QUIC connection ID/path validation/qlog if applicable:
Client/app HTTP/gRPC status, TLS, retries, and deadlines:
Capture filters, offload, clock offset, log coverage:
Timestamp when binding changed or vanished per evidence:
Supported hypotheses / uneliminated hypotheses:
Authorized change, owner, rollback, and window:
Re-measurement of old flow/new flow and app outcome:
```

**How to write a solid conclusion:** state the **observed data**, **timing correlation**, **evidence limits**, and **measurements needed to confirm cause**, for example:

> "At 10:05:00, the TCP flow with original tuple `10.24.8.42:51520 → 198.51.100.20:443` kept sending ACK/data on LAN, yet the WAN translated source shifted from `203.0.113.10:42017` to `203.0.113.11:49602` coinciding with failover. The client emitted no fresh SYN and saw retransmissions; the server has not confirmed accepting the new source. Mid-session NAT binding change is a strongly supported hypothesis; server pcap and HA conntrack logs are still needed to pinpoint the drop."

Never write "NAT completely broke" from one session, nor "server reset due to firewall" without a server RST or log.

## 26. Practice Exercises: Reading Tuples and Isolating Breaks

Use only an **isolated lab** or authorized systems. Never run state-modifying/deleting commands, inject malformed packets, or stress-test production gateways.

### Exercise 1 — Matching Pre/Post-SNAT Tuples

Given original `10.24.8.42:51520 → 198.51.100.20:443 TCP` and translated `203.0.113.10:42017 → 198.51.100.20:443 TCP`.

**Task:** write the source/destination in the reply packet on WAN and after reverse NAT on LAN.

**Answer:** WAN receives `198.51.100.20:443 → 203.0.113.10:42017`; LAN receives `198.51.100.20:443 → 10.24.8.42:51520`. If the WAN reply hits a NAT gateway lacking the entry, it cannot automatically translate it.

### Exercise 2 — Does a New Port Always Mean NAT Failed?

A first GET request uses private port `51520` and public `42017`. A second request uses private port `51544` and public `43019`, and both complete TCP handshakes.

**Answer:** no. Those may be two **valid new connections**. To suspect mid-session remapping, prove the same live original socket/5-tuple kept running while its translated tuple changed.

### Exercise 3 — Failover Sharing One Public IP

Gateways A/B share VIP `203.0.113.10`; failover occurs, old TCP flows die, new flows work, and B lacks old conntrack mappings.

**Answer:** suspect HA state replication or reverse-NAT handling even though the public IP stayed identical. Check reply tuples, B's state table, HA sync logs, and WAN→LAN captures.

### Exercise 4 — UDP Timeout After 90 Seconds

A UDP app sends at t=0, stays silent until t=90, then WAN source port changes; the server keeps sending to the old port.

**Answer:** suspect NAT idle expiration/rebinding and stale server peer endpoint. Check actual timeouts, DESTROY/NEW events, keepalive policy, and whether the app updates peer addresses. Never assume a fixed system-wide timeout without verifying.

### Exercise 5 — Conntrack Table Full

`nf_conntrack_count` nears `max`, `insert_failed` climbs; 200 new clients time out while established clients keep working.

**Answer:** priority issue is capacity or new-entry allocation, not proof existing bindings changed. Check new connection rates, flow sources, NAT port pools, authorized sysctl/policy, and sizing.

### Exercise 6 — Server Sees Only RST After Failover

The server receives packets from a client's new public source port but has no established TCP socket for that tuple; the server sends RST.

**Answer:** source endpoint change causing mid-session segments to miss the old socket is a strong hypothesis. Check whether the client sent a new SYN, NAT translated tuples, and server TCP captures; do not assume the app voluntarily reset.

### Exercise 7 — NAT-A Sends, NAT-B Receives Reply

Two nodes have asymmetric egress/ingress routes; NAT-B logs `INVALID` on replies while NAT-A holds the entry.

**Answer:** stateful NAT lacks return-path symmetry or appropriate state sharing. Review ECMP, gateway ownership, and state sync with network owners before altering routes.

### Exercise 8 — HTTP 403 After Egress IP Change

After moving to ISP-B, the client succeeds in opening a **new TCP connection**, yet the WAF returns 403. WAF logs show deny for public source IP-B under an allowlist.

**Answer:** L7 policy rejected the new egress IP. Do not blame old TCP conntrack for the 403; review WAF rules and egress address inventory with owners.

### Exercise 9 — QUIC Keeps Downloading After UDP Source Port Change

The UDP 5-tuple changes; server `qlog` shows successful path validation and the same QUIC connection continues streaming.

**Answer:** NAT rebinding happened without breaking this application session. QUIC can adapt, unlike TCP. Verify via `qlog`, not merely CIDs or matching UDP packet sizes.

### Exercise 10 — DNAT Switches to a New Backend

VIP `203.0.113.10:443` previously DNATed to A. A new rule points to B; mid-session packets hit B after old state vanishes, and B lacks the old TCP socket.

**Answer:** likely lost DNAT flow pinning and mid-stream packets forwarded to the wrong backend. Inspect original/reply mappings, state lifecycle, LB health/change logs, and backend pcaps. Do not edit app routes before proving B received mid-session packets.

### Exercise 11 — NAT Bug or Just Wrong Capture?

An engineer runs `tcpdump` on WAN-A after failover while flows traverse WAN-B, and claims "the router stopped sending packets."

**Answer:** check `ip route get`, egress interfaces/counters, NAT policy, and capture on the actual WAN-B. Missing packets on one interface never proves packets were dropped.

### Exercise 12 — NAT Hairpin

A LAN client calls the public VIP of a server on the same LAN; the server replies directly from its private IP, and the client rejects it as not matching the public endpoint.

**Answer:** suspect missing reverse NAT/hairpin SNAT in this topology; inspect bidirectional packets, server routes, split DNS, and hairpin rules. Pick only a design-aligned, authorized fix.

## 27. Capstone Lab: Building a Fully Evidenced Timeline

**Lab prompt:** There are two NAT gateways A/B, two WANs, client C, and server S. A long-lived HTTPS connection opens through A; A then ceases to be next hop and B takes over traffic. You receive read-only logs and two-sided pcaps; **you may not stop/restart gateways or clear state**.

Write a report answering:

1. Did the client **keep the same TCP socket** or reconnect? Which SYN/SEQ evidence supports that?
2. What were the **before/after** external IP:ports? Did B preserve A's original/reply mapping?
3. Which tuple did the server receive before/after, and which tuple did it reply to?
4. Were packets lost **outbound** or were **return ACKs/responses** lost? If indistinguishable, what extra capture point is needed?
5. Are RTO/retransmissions and HTTP timeouts merely symptoms, or is there evidence of a separate app fault?
6. Did a **new** connection succeed post-failover, and why does that not prove the old connection survived?
7. Which fixes belong to the network/HA/NAT team vs. the application team (reconnect/retry/idempotency)?

### Sample Solution with Hypothetical Evidence

```text
10:00:00 A conntrack:
  original C:51520 -> S:443 TCP
  reply S:443 -> 203.0.113.10:42017
10:00:01 WAN-A: bidirectional established data/ACK
10:05:00 HA event: A -> B, egress route changes
10:05:01 LAN-B: client C:51520 still sends ACK/data, no new SYN
10:05:01 WAN-B: source 203.0.113.11:49602 -> S:443
10:05:01 B conntrack: NEW entry, no old reply mapping
10:05:02 S pcap: TCP RST toward new tuple (hypothetical)
10:05:04 C: TCP retransmissions, app timeout
10:05:06 C emits fresh SYN to S, new NAT-B mapping, HTTPS 200
```

**Sample conclusion:** the existing connection broke after HA failover, evidenced by the changed public endpoint and B lacking the old binding. Packets arriving at the server from the new tuple did not belong to the established connection and triggered resets in the hypothetical trace; TCP retransmissions and HTTP timeouts are consequences, not evidence of broken DNS. The new connection succeeding confirms only that the current data plane works for **new flows**. Remediation depends on architecture: preserve state/public VIP/return path if session continuity is required, or implement idempotent reconnect/retry if tuples cannot stay invariant across failover.

**Required caveats:** this conclusion relies on trusted hypothetical logs. Without a server pcap or pre-failover state snapshot, you cannot assert whether the server sent the RST or a middlebox altered the mapping.

## 28. Common Mistakes and How to Correct Your Thinking

| Mistake | Why Invalid | Required Evidence |
| --- | --- | --- |
| "NAT only rewrites source IP, never source port" | PAT/NAPT can rewrite ports | Before/after 5-tuple, mapping logs |
| "Public IP stayed the same so conntrack survived" | VIP can move while HA state is lost | Reply tuple, state sync, pcaps |
| "Conntrack ESTABLISHED means HTTP is healthy" | Tracker stores flow state only | TCP/TLS/HTTP outcomes, app logs |
| "Empty `conntrack -L` means gateway has no NAT" | Wrong namespace/zone/platform or offload | Dataplane location and tool privileges |
| "Every NAT rule update immediately remaps established flows" | Bindings are typically held by state | State lifecycle + packet mapping |
| "New WAN source port means old session was remapped" | Could be a normal new connection | SYN/socket identity and original tuple |
| "UDP always accepts inbound from any peer after outbound" | Filtering/policies differ | Remote peer tuple, NAT rules, mapping/filtering |
| "QUIC changing 5-tuple always drops" | Migration/rebinding may handle it | `qlog`/path validation, HTTP version |
| "Every TCP retransmission is a NAT drop" | Congestion, ACK loss, PMTU, firewalls also cause it | Bidirectional pcaps, counters |
| "Old connection fails and new succeeds means NAT is fixed" | New flows get fresh state; old flows still break | Continuity test across the event |
| "NAT full → raising max is always the fix" | Could be port exhaustion, flow leaks, memory cost | Count/max, allocation failures, traffic sources |
| "Conntrack always logs DESTROY when entries vanish" | Events can drop or be disabled | Snapshots, kernel counters, other logs |
| "No WAN packet means NAT didn't send it" | Wrong interface/filter/fast path | Route, alternate WAN, capture coverage |
| "Checking VPN status 'up' is enough" | Tunnel up does not prove NAT state/return route | Inner/outer flows and reply translation |
| "Adding SNAT will fix return-path bugs" | NAT can alter policy matching and mask routing | Complete bidirectional route/ACL/NAT design |

## 29. Quick Review Questions

1. **What identifies an active TCP flow through NAT?** Correlate at least original/reply tuples, protocol, socket/connection context, and timestamp; wire 5-tuples differ across NAT.
2. **What does an SNAT conntrack reply tuple usually represent?** The expected return packet targeting the translated public endpoint for reverse NAT back to the client.
3. **What can changing the WAN public IP mid-established TCP cause?** The remote peer rejects packets from the new tuple as belonging to a different connection; check state/failover and reconnects.
4. **If the public VIP stays identical, is session continuity guaranteed?** No; the new HA node may lack state.
5. **Without TCP SYN, how do you spot a new UDP flow?** Tuple/timing, NAT events, app session/QUIC IDs, and peer logs.
6. **Is a NAT timeout the same as TCP RTO?** No. NAT idle timeout expires the binding; TCP RTO is the retransmission timer for unACKed data.
7. **Does NAT port exhaustion show the same signs as mid-session binding changes?** Not necessarily; it primarily blocks creating new mappings—verify with counters.
8. **If the server sends no ACK, can you blame outbound packet loss?** No; returning ACKs can also be dropped by NAT/routing.
9. **`conntrack -L` in a container shows no flow—conclusion?** Inconclusive; check the real namespace/node/cloud NAT.
10. **Can hairpin NAT failures happen strictly inside the LAN?** Yes, when clients call the public VIP and replies bypass the device performing reverse NAT.
11. **Can QUIC survive NAT rebinding?** Potentially yes, depending on endpoints/migration/policy; check `qlog`.
12. **Does cloud flow log ACCEPT prove reverse NAT works?** No; it logs only the decision at that scope and log point.
13. **Is an HTTP 403 after egress IP change definitely conntrack's fault?** No; a WAF IP allowlist may be blocking the new connection.
14. **How do you separate a broken old connection from a newly opened one?** Check SYN/SEQ/socket or session identity and before/after original tuples.
15. **Why never run `conntrack -F` during investigation?** It wipes state, disrupts other flows, and destroys diagnostic evidence.

## 30. Diagnostic Completion Criteria

An incident is classified as **flow interrupted when NAT mapping changes** only with solid evidence covering:

- **Exact flow:** private client IP:port, server IP:port, protocol, timestamps, and request/socket identity.
- **Prior binding:** conntrack original/reply tuples or pre/post-NAT logs while the flow worked.
- **Specific change:** external IP:port shifted, state expired/evicted/lost in HA, packets hit another NAT, or replies stopped matching the binding.
- **Failure boundary:** LAN→NAT, NAT→WAN, server→WAN, or WAN→LAN, established by pcaps/logs with right interfaces, tuples, and timestamps.
- **Transport/application impact:** TCP RST/retransmissions/timeouts, unresponsive UDP session, QUIC migration/path validation, or HTTP/gRPC deadlines—without conflating layers.
- **Competing hypotheses checked:** DNS/routes, firewalls, CGNAT, proxies, server/backends, PMTU, new connections, or faulty captures.
- **Safe remediation path:** executed only by owners, with rollback, re-verifying both existing flows across failover (if required by design) and new flows.

A strong conclusion does not stop at **"NAT dropped the connection"**; it pinpoints **which mapping changed, when, where, which packets broke, and who holds the evidence**. Aligned with **NETWORK_TROUBLESHOOTING**, trace from symptoms through DNS/IP/routing/NAT/conntrack/TCP/UDP/QUIC/TLS/HTTP, tying measurements and logs together instead of guessing config edits.
