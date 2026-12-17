# Inspecting the Connection Tracking Table and Signs of Table Exhaustion

A system behind a NAT gateway suddenly begins experiencing `connect timeout` errors: already open HTTPS sessions still transfer data, yet many new TCP connections fail to complete the handshake. On the gateway, the number of connection-tracking entries climbs near the allowed limit, and the kernel log prints `nf_conntrack: table full, dropping packet`. One might suspect **the conntrack table can no longer accept new flows**. However, do not rush to raise `nf_conntrack_max`: the failure could also stem from **NAT source port exhaustion**, SYN backlog, firewall policy, packet loss, return routing, or application load. You must prove it with **entry counts, counter deltas inside the incident window, packet captures, and logs from the right device**.

This lesson belongs to the **NAT and Conntrack** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is to gather evidence across **DNS → IP/route → TCP/UDP → NAT/firewall → TLS/HTTP**, verify whether the connection-tracking table is genuinely overloaded, isolate where packets are dropped, and propose fixes grounded in observation rather than guesswork.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how **connection tracking (conntrack)** operates for TCP, UDP, and ICMP and how stateful firewalls/NAT use the table; distinguish application sockets from conntrack entries.
- Read `nf_conntrack_count`, `nf_conntrack_max`, `conntrack -S` statistics, events/logs, and packet drop traces.
- Distinguish **a nearly full table**, **actual flow-allocation failure**, **NAT port exhaustion**, and **other handshake/application errors**.
- Read original/reply tuples, NAT mappings, `UNREPLIED`, `ASSURED`, TCP states, and remaining timeouts without misinterpreting them.
- Build an evidence chain across LAN/WAN NAT, comparing before/after counters and correlating with client errors via timestamps/4-tuples.
- Recommend monitoring, root-cause grouping, and post-fix verification; **never flush the table, raise limits, or alter timeouts in production without approval**.

## 2. What Is Conntrack? Why Can the Table Fill Up?

Linux Netfilter uses **nf_conntrack** to remember information about flows traversing the network stack, supporting decisions such as stateful filtering, NAT, and reverse-path packet handling. For TCP, conntrack tracks packets passing through to identify the flow and communication phase. For UDP, despite having no TCP-style connection, conntrack can still create **temporary entries** when matching datagrams arrive.

A typical entry contains:

| Component | Illustrative Example | Diagnostic Meaning |
| --- | --- | --- |
| Protocol | `tcp`, `udp`, `icmp` | Multiple traffic types consume tracking resources together |
| **Original tuple** | `10.30.1.25:52346 → 198.51.100.20:443` | Endpoint pair for the first packet direction observed by conntrack |
| **Reply tuple** | `198.51.100.20:443 → 203.0.113.10:61001` | Return packet direction; may reflect NAT |
| State/flags | `SYN_SENT`, `ESTABLISHED`, `UNREPLIED`, `ASSURED` | Protocol-level clues and whether bidirectional traffic was seen |
| Remaining timeout | `110` seconds | Estimated seconds remaining before flow cleanup if not refreshed |
| Zone/mark/helper (if present) | Zone `1`, mark... | Contexts and policies that can cause similar tuples to be handled differently |

> **Fundamental distinction:** an `ESTABLISHED` socket in `ss` is the TCP endpoint state in **that host's** kernel; a conntrack entry is the **packet-tracker state** at the observed gateway/host. These two objects are not the same. A TCP connection can exist on the client while the gateway lacks a conntrack entry, or a conntrack entry can persist after the application closed its socket.

### Path Through NAT and Both Directions of a Flow

~~~mermaid
sequenceDiagram
    participant C as Client 10.30.1.25:52346
    participant N as NAT gateway
    participant S as Server 198.51.100.20:443
    C->>N: TCP SYN from 10.30.1.25:52346
    Note over N: Create conntrack entry<br/>and choose SNAT tuple
    N->>S: SYN from 203.0.113.10:61001
    S-->>N: SYN/ACK to 203.0.113.10:61001
    Note over N: Match reply tuple to entry
    N-->>C: SYN/ACK back to 10.30.1.25:52346
    C->>N: ACK and subsequent data
    N->>S: Corresponding ACK and data
~~~

Here `198.51.100.20` and `203.0.113.10` belong to **TEST-NET documentation ranges** for illustration only; they are **not real Internet endpoints** for running tests. The public source IP/port is an example assigned by NAT and does not have to equal the original source port.

### Where Can Conntrack Exist?

- A Linux gateway acting as router/NAT/forwarder or stateful firewall.
- A Linux host itself running a stateful firewall; conntrack can still exist **without SNAT**.
- Kubernetes nodes, container hosts, service meshes/overlays, and certain Netfilter-integrated datapaths.
- Other firewall/NAT appliances with similar session tables that **do not use Linux `nf_conntrack` interfaces**.

**Measure on the actual stateful device.** Running `conntrack -L` on a client laptop does not describe the table of a cloud NAT gateway, home router, or ISP CGNAT. If flows traverse multiple NAT/firewall layers, each device has its **own table and limits**. Verify the namespace/zone/VRF and real network path before concluding.

## 3. What Puts Pressure on the Connection-Tracking Table?

In familiar Linux Netfilter deployments, the system can enforce a maximum cap `nf_conntrack_max` on tracked entries. When traffic creates entries faster than expiration/cleanup removes them, entry count climbs. Common causes include:

1. **Sudden surge in new flows**: legitimate peak traffic, applications opening a TCP connection per request instead of reusing, autoscaling, or retry storms.
2. **Long-lived connections**: HTTP keep-alive, WebSockets, long-lived TCP sessions; some conntrack state timeouts can be quite long.
3. **High-volume UDP flows/peers**: DNS, media, gaming, QUIC, telemetry, or sources generating rapidly changing tuples.
4. **Timeouts mismatched to workload** or entries not aging out at the expected pace.
5. **Anomalous traffic**: scanning, spoofed/invalid traffic, or attacks—which must be confirmed with source/flow statistics.
6. **Multiple tenants/namespaces sharing finite conntrack capacity**, or NAT/LB concentrated on a single node.

Think of it conceptually via a simple balance:

\[
\text{Current entries} = \text{Previous entries}
+ \text{Newly created entries} - \text{Removed/expired entries}
\]

This is a conceptual model, **not an exact forecasting formula**, because conntrack involves offload, GC/early drop, version-specific structures, and continuously shifting states. If entries spike rapidly within a brief burst, once-a-minute snapshots may miss the peak and only capture numbers after drops already occurred.

### Two Core Quantities: Count and Max

- `nf_conntrack_count`: current number of conntrack entries in the kernel/configuration context you are querying.
- `nf_conntrack_max`: entry limit enforced by the kernel/configuration in that context.

Relative occupancy ratio:

\[
\mathrm{Occupancy} =
\frac{\mathrm{nf\_conntrack\_count}}
{\mathrm{nf\_conntrack\_max}}\times100\%
\]

Example: `64,900 / 65,536 × 100% ≈ 99.0%`. This indicates **very high pressure**, yet **does not by itself prove** specific packets were dropped because the table was full. To conclude that, add **timestamps, entry-insertion failure counters, kernel logs, and packet observations**.

Conversely, `count/max` at 40% **does not rule out** exhausting other resources, such as SNAT ports on a single public IP, per-policy/per-zone limits, or software bugs. "Table not full" does not mean "NAT is definitely healthy."

## 4. Common Symptoms and Distinguishing Signals

| Observed Symptom | Potentially Related to Table Full? | Other Possibilities That Cannot Be Ignored |
| --- | --- | --- |
| **New** TCP connections time out in bulk while old sessions keep working | **Yes**: new entry creation fails while flows with existing entries keep forwarding | SYN dropped by ACL, SYN backlog/listener, NAT port exhaustion, return path |
| DNS/UDP fails intermittently alongside new TCP | **Yes**: multiple protocols compete for tracking | DNS resolver overload, UDP policy/rate limits |
| `count` near `max` inside the exact failure window | Sign of tight capacity | Measured post-incident, wrong table, limit scoped to another namespace |
| `insert_failed`/`drop`/`early_drop` rising concurrently | **Important supporting evidence** | Counter meaning/availability varies by kernel; compare deltas and exclude other causes |
| Kernel logs `nf_conntrack: table full, dropping packet` | **Strong evidence** of table pressure on the logging device | Logs may be rate-limited and do not immediately identify which flow or hop failed |
| LAN capture sees SYN, WAN does not while logs report full | **Strongly aligns** with packets being processed/dropped at the gateway | Must exclude wrong interface, routing, firewall rules, and NAT datapath |
| Plenty of table headroom, yet only one destination/port times out | Less consistent with a global full-table hypothesis | NAT port collision, ACL, server down, DNS, MTU |
| HTTP 500/503 after TLS succeeds while new TCP connections succeed | No direct sign of table full | Backend, pool, upstream timeout, application |

**The strongest signal is not a single metric** but the chain: **app failure timestamp → count near/at limit → insertion/drop counters climbing → matching kernel logs → packets entering without exiting on the same gateway**. Each link narrows down competing hypotheses.

## 5. Before Running Commands: Identify the Exact Flow and Measurement Point

Record at a minimum:

| Information | Example | Purpose |
| --- | --- | --- |
| Actual source | `10.30.1.25` in pod/VM, ephemeral port `52346` | Avoid running probes from an admin laptop taking a different path |
| Actual destination | `api.example.test` → `198.51.100.20:443` | DNS may return multiple A/AAAA records; client picks a specific IP |
| Path/device | Client → LB/NAT Gateway G1 → Internet/server | Verify G1 is actually where conntrack is processing the flow |
| Address family | IPv4 or IPv6 | NAT44, NAT64, and IPv6 firewalls can behave differently |
| Error type | `connect timeout`, `RST`, DNS timeout, TLS alert, HTTP 504 | Indicates which stage needs capture |
| Time | UTC ISO 8601, timezone, clock sync | Align counters, firewall logs, pcaps, and request IDs |
| Load conditions | New flows/sec, concurrent connections, retries, per-site traffic | Assess whether abnormal growth occurred |

**Verify source/route:** the client may use a proxy, VPN, VRF, or another network namespace. If the real connection terminates at an LB, observe both **client → LB** and **LB → backend**: they may create conntrack state on different devices.

~~~mermaid
flowchart LR
    C["Client/pod<br/>10.30.1.25"] --> LI["G1 LAN ingress<br/>SYN enters"]
    LI --> CT["G1 conntrack/NAT<br/>entry, limit, rules"]
    CT --> WO["G1 WAN egress<br/>SNATed SYN"]
    WO --> S["TCP/443 Target"]
    S -. "Return SYN/ACK" .-> WO
    WO -. "Check reply tuple" .-> CT
    CT -. "Forward to LAN" .-> C
~~~

Distinguish **the conntrack table on G1** from session tables on **devices before/after G1**. If G1 uses offload or an alternate datapath, Netfilter tool counters may reflect only part of traffic; explicitly note observation limits.

## 6. Reading Counts and Limits on Linux (Read-Only)

The following commands apply when **an actual Linux gateway uses Netfilter conntrack**, the tools are installed, and you have read permission. They do not alter configuration:

~~~bash
# Current entry count and kernel-reported ceiling
sysctl -n net.netfilter.nf_conntrack_count
sysctl -n net.netfilter.nf_conntrack_max

# Entry count via conntrack-tools
sudo conntrack -C

# Global counters per CPU (format depends on kernel/version)
sudo conntrack -S

# Interface and route status to confirm the real gateway
ip -br address
ip -4 route show
ip -6 route show
~~~

If `conntrack` is not installed, `sysctl` may still read parameters, yet **do not install tools onto production outside change control**. If the sysctls do not exist, do not conclude "there is no stateful firewall": the device may not use `nf_conntrack`, lack the loaded module, reside in a different network namespace, or use a custom datapath.

### Reading `nf_conntrack_count/max` with Discipline

Assume **one snapshot**:

~~~text
$ sysctl -n net.netfilter.nf_conntrack_count
64900
$ sysctl -n net.netfilter.nf_conntrack_max
65536
~~~

Accurate interpretation:

- At that moment there were roughly **64,900 entries** out of a reported maximum of **65,536** in the queried context.
- Occupancy was approximately **99.0%**.
- It is **not yet known** how many new flows failed, which clients/destinations they belonged to, when the peak occurred, or which policies applied.
- You still need a time series, `conntrack -S`, logs, and captures. A post-incident snapshot may already have dropped rapidly as entries expired.

**Measure in series**, e.g., comparing snapshots a few seconds apart during reproduction without adding heavy load. Save standardized timestamps to correlate with logs; avoid continuously dumping the full table.

### Do Not Confuse Table Occupancy with NAT Port Limits

A gateway can have its conntrack table at just 40% occupancy yet have zero available SNAT ports **for a given public IP, protocol, and target endpoint set**. In that case the failure may be **NAT source port exhaustion / allocation collision**, not hitting `nf_conntrack_max`. Count/max metrics do not describe port-allocation capacity.

## 7. Reading Conntrack Counters and Computing Deltas

`conntrack -S` exposes kernel-reported status counters, typically per CPU. Depending on the kernel, you may see names like `found`, `insert`, `insert_failed`, `drop`, `early_drop`, `invalid`, or `search_restart`. **Exact names, scopes, and semantics depend on the Linux/conntrack-tools version**; do not assume every build exposes all of them.

Example of a **hypothetical summary summed across CPUs**:

| UTC Timestamp | Count / Max | `insert_failed` (cumulative) | `drop` (cumulative) | `early_drop` (cumulative) |
| --- | --- | ---: | ---: | ---: |
| 03:00:00 | 12,400 / 65,536 | 42 | 5 | 2 |
| 03:07:00 | 64,900 / 65,536 | 412 | 312 | 77 |
| 03:08:00 | 65,200 / 65,536 | 610 | 499 | 112 |
| 03:10:00 | 28,000 / 65,536 | 615 | 500 | 113 |

**Taking only the final number is insufficient**: counters are usually cumulative since boot or subsystem reset. Between `03:00` and `03:07`:

\[
\Delta\mathrm{insert\_failed}=412-42=370
\]

\[
\Delta\mathrm{drop}=312-5=307,\qquad
\Delta\mathrm{early\_drop}=77-2=75
\]

Across those 7 minutes there is a **rise** in failure/drop counters alongside occupancy climbing to ~99%. That is solid evidence to **investigate table pressure**; still verify log reasons, counter definitions, and affected packet flows. That count dropped by `03:10` does not mean the incident at `03:07` never happened.

### Common Counters and Inference Limits

| Counter / Signal | Common Operational Meaning | Conclusions to Avoid |
| --- | --- | --- |
| `insert_failed` | Kernel failed to insert a new entry under certain conditions | Do not assume every failure is `nf_conntrack_max`; check logs and allocation ability |
| `drop` | Tracker dropped a packet for a reason in that kernel's conntrack path | Not equivalent to all network drops; ACL/NIC/app have separate counters |
| `early_drop` | Some implementations evict entries early under allocation pressure | Does not mean the kernel cleans all stale sessions or show which app lost packets |
| `invalid` | Packet classified as invalid by tracking logic | Could be sequence, path, offload, timeout, or policy; does not prove an attack |
| `search_restart`/`clash_resolve` (if present) | Indicates table/hash activity and contention per version | Do not turn into a table-full alert without supporting evidence |
| Kernel message `table full, dropping packet` | Direct kernel warning of full table at the logging node | May be rate-limited; absence does not prove it did not occur |

Watch out for **per-CPU counters**: to aggregate, sum matching fields from the **same system at the same timestamp**. If the host rebooted, the module reset, or a counter wrapped, a negative delta reflects a reset rather than "negative drops." Record boot ID/reboot timestamps when available in telemetry; never merge windows across a reset as one continuous series.

### Non-Intrusive Observation Pattern

~~~bash
# On the gateway: three brief snapshots 5 seconds apart, each with a UTC timestamp
for i in 1 2 3; do
  date -u '+snapshot=%Y-%m-%dT%H:%M:%SZ'
  printf 'count='
  sysctl -n net.netfilter.nf_conntrack_count
  printf 'max='
  sysctl -n net.netfilter.nf_conntrack_max
  sudo conntrack -S
  sleep 5
done
~~~

This is only a **short sampling example**, not a complete monitoring system. Tools and permissions differ; if reading commands is too costly on a busy gateway, prefer existing metrics exporters/telemetry rather than tightening polling loops. Record snapshots close to the failing connection timestamp; do not assume counter increases from an hour ago explain the current incident.

## 8. Inspecting Specific Entries While Limiting Impact and Data Exposure

When you need to see **which flows hold entries**, use `conntrack-tools` if authorized:

~~~bash
# Can be resource-heavy on large tables: run only when genuinely needed
sudo conntrack -L -p tcp
sudo conntrack -L -p udp

# Filter by source and destination IP of the investigated flow if supported
sudo conntrack -L -p tcp -s 10.30.1.25 -d 198.51.100.20

# Watch conntrack events over a short window (Ctrl+C to stop)
# Note: event delivery may drop events under heavy load.
sudo conntrack -E -p tcp -o timestamp
~~~

**Important:** on some versions, `conntrack -L` filter flags still scan large numbers of entries across kernel/userspace. **Do not** loop full-table dumps every second on a stressed device, and do not store millions of sensitive entries just to compute occupancy. Prefer:

- `count/max` metrics + counter deltas to detect pressure.
- Flow telemetry grouped by IP/protocol/zone/timeout if already deployed.
- Filtering to the **exact source/destination** and reading a few sample entries to verify state types.
- Capturing by 4-tuple at the affected boundary rather than running prolonged full-network captures.

### An Illustrative NAT Entry

~~~text
tcp 6 110 ESTABLISHED \
src=10.30.1.25 dst=198.51.100.20 sport=52346 dport=443 \
src=198.51.100.20 dst=203.0.113.10 sport=443 dport=61001 \
[ASSURED] mark=0 use=1
~~~

This is an **abbreviated conceptual sample**; actual output varies by kernel, version, flags, zone, NAT, and format:

1. `tcp 6`: TCP with IP protocol number 6.
2. `110`: seconds of timeout remaining per entry logic at read time; not age since creation.
3. `ESTABLISHED`: TCP state in the tracker; **does not prove TLS or HTTP is healthy**.
4. First tuple shows `10.30.1.25:52346 → 198.51.100.20:443`.
5. Second tuple shows the corresponding **reply direction** `198.51.100.20:443 → 203.0.113.10:61001`; in this SNAT example, the gateway translates replies back to the private tuple.
6. `[ASSURED]` can indicate the flow has sufficient bidirectional evidence per conntrack logic for different retention handling; **it does not mean immortal**.

### `UNREPLIED` Does Not Mean the Server Is Broken

~~~text
udp 17 24 src=10.30.1.25 dst=198.51.100.53 sport=54000 dport=53 \
src=198.51.100.53 dst=203.0.113.10 sport=53 dport=61002 [UNREPLIED]
~~~

`UNREPLIED` means **conntrack on that device has not observed a matching reply** at read time. You cannot conclude the server failed to respond: the reply may have taken another path, been dropped upstream, arrived on the wrong gateway interface, timed out before observation, or been blocked by another NAT/filter. Also, never call `UNREPLIED` a "UDP `SYN-SENT`": UDP **has no** TCP handshake.

### Reading Timeouts Correctly

- UDP has different timeouts depending on flow logic/direction; some Linux kernels expose `nf_conntrack_udp_timeout` and `nf_conntrack_udp_timeout_stream`. The word "stream" in the sysctl name **does not** turn UDP into TCP.
- TCP conntrack has state-dependent timeouts, such as `nf_conntrack_tcp_timeout_established` and `nf_conntrack_tcp_timeout_time_wait`; exact names and values vary by version and config.
- Remaining timeout can be **refreshed** by valid packets; an entry staying high may simply reflect **active normal traffic**, not "never expiring."
- If a flow uses offload, zones, or custom timeout objects, do not assume all entries obey one default sysctl.

~~~bash
# READ common timeouts if supported by the kernel; do not use sysctl -w
sysctl net.netfilter.nf_conntrack_tcp_timeout_established
sysctl net.netfilter.nf_conntrack_tcp_timeout_time_wait
sysctl net.netfilter.nf_conntrack_udp_timeout
sysctl net.netfilter.nf_conntrack_udp_timeout_stream
~~~

Consider tuning timeouts only after classifying flows, application requirements (WebSocket, media, VPN, QUIC), NAT/keepalive settings, and the risk of evicting valid state. **Lowering timeouts too aggressively can disrupt low-traffic active connections**; raising them too high retains unneeded entries and worsens pressure.

## 9. Kernel Logs, Firewall, and When Drops Actually Occurred

When suspecting a full table, check **logs and counters in the same time window**, ideally on the actual gateway:

~~~bash
# Filter kernel logs within the incident window, in the host's timezone
sudo journalctl -k \
  --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:20:00' \
  --no-pager | grep -iE 'nf_conntrack|table full|dropping packet'

# Read-only rules/counters; may contain sensitive configuration
sudo nft list ruleset

# Link/NIC counters related to the capture point
ip -s link show dev eth0
~~~

Absence of a `table full` line **is not enough to rule it out**: messages may be rate-limited, logs may have aged out of retention, containers may not see host kernel logs, or the device may use a different datapath. Conversely, seeing a full log at `10:00` **cannot explain** HTTP errors at `10:30` if the table recovered by `10:05`.

**Separate the types of drops:**

| Drop Point | Supporting Evidence | How It Differs from Table Full |
| --- | --- | --- |
| Netfilter conntrack | `insert_failed`/`drop`, kernel logs, ingress sees packet without egress | Cannot allocate/retain state in the tracking mechanism |
| Firewall ACL/policy | Rule counters/logs by source/dst/port/proto | Intentionally rejects/drops even when conntrack has room |
| NAT port allocation | NAT allocation logs, public tuple/port utilization, translation failures | SNAT ports can be exhausted even with low count |
| NIC/queue congestion | Link drops, errors, qdisc stats, packet captures | Packets may be lost before/after conntrack |
| Server/listener | SYN reaches server, RST or SYN backlog pressure | Gateway forwarded the packet, but endpoint did not process it |
| DNS/resolver | Lookup timeout before any TCP SYN exists | No TCP/443 flow exists yet to test |

In environments using `iptables` rather than `nftables`, read counters with the appropriate authorized tool. **Do not edit rules, reset counters, clear tracking state, or alter NAT policy** during evidence gathering; doing so can mask the root cause and disrupt users.

## 10. Capturing on Both Sides to Prove the Failure Boundary

Suppose gateway G1 runs Linux NAT44, and client `10.30.1.25:52346` connects to server `198.51.100.20:443`. When authorized and once the exact interfaces are known, capture simultaneously:

~~~bash
# NAT LAN ingress: private flow from client
sudo tcpdump -i lan0 -nn -tttt -c 100 \
  'tcp and host 10.30.1.25 and host 198.51.100.20 and port 443'

# NAT WAN egress: public flow after SNAT
sudo tcpdump -i wan0 -nn -tttt -c 100 \
  'tcp and host 198.51.100.20 and port 443'

# Client or server: separately check TCP state/handshake if needed
ss -tan state syn-sent
~~~

`lan0`/`wan0` are **assumed names**. Use the real interfaces. When WAN carries many flows, also filter by the **observed public IP/port** and record the NAT mapping to link private 4-tuples with public 4-tuples. If traffic traverses **containers, VRFs, bridges, overlays, NAT64, or hardware offload**, capture points and visible addresses will differ; **missing packets** may simply mean wrong filter or wrong interface.

### Ingress/Egress Inference Matrix

| Client Capture | NAT LAN Ingress | NAT WAN Egress | Server Ingress | Defensible Conclusion |
| --- | --- | --- | --- | --- |
| SYN emitted | No SYN | No SYN | No SYN | Check link/client route/firewall before G1 and capture setup |
| SYN emitted | SYN seen | No SYN post-SNAT | No SYN | Suspect area is G1: conntrack, NAT, firewall, route, offload, or capture |
| SYN emitted | SYN seen | SYN seen | No SYN | Investigate WAN/upstream/route and server-side capture |
| SYN emitted | SYN seen | SYN seen | SYN seen, server sends SYN/ACK | Inspect **return path**, listener, NAT reply tuple; do not assume client received it |
| Client receives SYN/ACK | Bidirectional handshake | Bidirectional handshake | Server received ACK | TCP established; if HTTP fails, move to TLS/HTTP/upstream |

In the row "LAN sees SYN, WAN does not," a table-full conclusion is only strong if **at the same time** `count/max` is high, insertion/drop counters rise, related logs/counters exist, and other firewall/route causes are ruled out. Never treat an empty `tcpdump` screen by itself as root cause.

### NAT Changes the Tuple: Avoid Mismatching

~~~text
LAN before SNAT:
  10.30.1.25:52346      -> 198.51.100.20:443 SYN

WAN after SNAT:
  203.0.113.10:61001   -> 198.51.100.20:443 SYN

WAN return path:
  198.51.100.20:443    -> 203.0.113.10:61001 SYN/ACK

LAN after reverse translation:
  198.51.100.20:443    -> 10.30.1.25:52346 SYN/ACK
~~~

If you filter only on `10.30.1.25` on WAN, you will miss the post-SNAT packet and wrongly conclude "G1 dropped SYN." Likewise, flows via a **proxy/LB** can open a second TCP connection with a new source IP/port; you cannot correlate them solely on port 443 without request IDs or mappings.

## 11. Distinguishing Three Forms of "Connection Resource Exhaustion"

| Phenomenon | Constrained Resource | Strong Signals | What Not to Fix by Mistake |
| --- | --- | --- | --- |
| **Conntrack table exhaustion** | Netfilter conntrack entries/state | Count near max + rising insertion/drop + full logs + new packets lost at gateway | Do not just raise server SYN backlog |
| **SNAT port exhaustion** | Available public source IP:port per NAT policy and peer/protocol | NAT allocation failures/port utilization, specific targets/tuples affected despite low count | Do not blindly increase `nf_conntrack_max` |
| **Server accept/SYN backlog pressure** | Listener/kernel TCP server queues | SYN reaches server, SYN/ACK retransmits, accept queue/ListenDrops rising | Do not expand the NAT table when the gateway forwards SYN normally |

There are also **client ephemeral port exhaustion**, per-process file descriptor limits, upstream ISP conntrack, LB max-connection limits, firewall rule drops, and application connection pools. A "too many connections" message from a database or proxy does not by itself say anything about the gateway's `nf_conntrack`.

### NAT Source Port Exhaustion (SNAT) Has No Single Universal Number

Usable ports depend on protocol, public IP pool, NAT sources/destinations and algorithm, held ports, port ranges, endpoint-dependent mapping, and policy/collision rules. You cannot simply multiply "65,535 × number of IPs" to assert real capacity for every workload. To diagnose, read NAT port utilization/translation-failure telemetry and the actual device's tuple map.

## 12. From Observation to Cause: 8-Step Workflow

~~~mermaid
flowchart TD
    A["New connections time out or UDP fails"] --> B["Identify flow, source/dest, real IP, timestamp"]
    B --> C["Find actual gateway/namespace using conntrack"]
    C --> D["Read count/max and before/after counter snapshots"]
    D --> E{"Count near max or insertion/drop rising?"}
    E -->|"Yes"| F["Inspect kernel logs, top flows/timeouts, conntrack pressure"]
    E -->|"No"| G["Check NAT ports, ACLs, routes, server, app"]
    F --> H["Capture LAN/WAN and correlate tuples at same timestamp"]
    G --> H
    H --> I{"Packet enters G1 but fails to exit due to tracking?"}
    I -->|"Strong evidence"| J["Investigate flow-creation sources, timeouts, capacity, pressure relief"]
    I -->|"Unclear"| K["Expand captures/logs to rule out competing hypotheses"]
    J --> L["Approved change plan, re-measure, and monitor"]
    K --> L
~~~

**Step 1 — Lock down the actual symptom.** Did an API from pod A report `connect timeout` or `HTTP 504`? How far did DNS/TCP/TLS get? Record source IP:port, destination IP, port, IP family, request ID, and UTC timestamp.

**Step 2 — Map the network path.** Which route, LB/proxy/NAT actually handles the flow, is there SNAT/DNAT, multi-tier NAT, VRF/netns, offload, or a Kubernetes node? Do not confuse your admin workstation with the tracking device.

**Step 3 — Measure count/max over time.** Prefer continuous telemetry or brief snapshots inside the failure window; save UTC timestamps. Compare against peak-hour baselines before labeling numbers "abnormal."

**Step 4 — Compute counter deltas.** Collect `conntrack -S` at the same timestamps. Note counter resets/reboots, per-CPU layout, and actual kernel counter names. If `insert_failed`/`drop`/`early_drop` climb during the incident, prioritize the conntrack branch.

**Step 5 — Read kernel/firewall logs.** Look for `table full`, allocation failures, rule drops, and recent config changes; missing logs do not disprove the issue.

**Step 6 — Isolate the hop with captures.** Does SYN enter LAN and exit WAN? Does SYN/ACK return? Use pre/post-NAT mappings; synchronize clocks and note uncertainty.

**Step 7 — Explain why entry count is high.** Break down by protocol, top talkers, destinations, entry lifetimes, retry bursts, connection reuse, bots/scanning, or post-deploy changes. Gather evidence before labeling legitimate traffic an attack.

**Step 8 — Propose and verify changes safely.** Consider adjusting connection sources, pooling/reuse, gateway load distribution, legitimate policies, timeouts, or table capacity only after quantifying impact; re-measure error rates, insertion/drops, CPU/RAM, NAT ports, and end-to-end TCP/TLS/HTTP.

## 13. Monitoring and Safe Remediation

### 13.1. Monitoring Is Worth More Than a Single Snapshot

A reliable dashboard should include:

- `nf_conntrack_count`, `nf_conntrack_max`, and **occupancy %** for the right gateway/namespace.
- **New entries/sec** and **removed/expired entries/sec** if exposed by telemetry, broken down by TCP/UDP/ICMP.
- **Rates of increase** for `insert_failed`, `drop`, `early_drop`, and `table full` log occurrences.
- TCP connect success/timeout, SYN retransmissions, DNS/UDP success, HTTP 5xx, and p95/p99 (with sufficient samples).
- NAT port utilization/translation failures, CPU, RAM/slab, NIC/link drops, and firewall rule counters.
- Deploy/app retry events, autoscaling, NAT/firewall/route changes, reboots, and clock offsets.

An example alert can trigger when **occupancy stays above a validated operational threshold** *and/or* **insertion failure/drop rates increase**. No single 80% or 90% threshold fits every system: it depends on flow creation rate, load swings, and headroom. Use duration/hysteresis conditions so a one-second spike does not page unnecessarily.

### 13.2. Changes to Make Only After Identifying the Root Cause

| Option | When to Consider | Risks If Done by Guesswork |
| --- | --- | --- |
| Reduce connection churn/retry storms; use connection reuse/pooling | App opens far too many unnecessary new flows | Misconfigured app pooling can raise errors or prolong sessions |
| Spread load across gateways or public NAT IP pools | Single node/address is overloaded or out of ports | Complicates routing/return paths and stateful failover |
| Tune conntrack timeouts to workload | Evidence shows entries are kept far longer than needed | Too short drops valid idle sessions; too long holds state causing saturation |
| Raise `nf_conntrack_max` after capacity planning | Sufficient memory/headroom exists and bottleneck is entry limit | Increases memory/CPU/hash pressure; does not fix NAT port exhaustion |
| Adjust policy under least privilege | A rule is confirmed to drop legitimate traffic | Widening ACLs increases attack surface and does not solve table full |
| Scale/throttle abnormal connection sources | Evidence shows client/retries/deploy causing a flow burst | May block legitimate traffic or mask upstream bugs |

**Never run during evidence collection:** `conntrack -F` (flush), `conntrack -D` (delete), `sysctl -w ...nf_conntrack_max=...`, timeout/rule edits, or network/firewall restarts. These operations **can wipe state for active flows**. If a change is approved, prepare a rollback plan and compare before/after metrics—never just a single passing ping.

### 13.3. Memory/Headroom Cannot Be Deduced from Count Alone

Per-entry conntrack memory/overhead varies with kernel build, extensions/NAT/helpers/labels, slab allocation, and workload. Do not rely on a "count × 320 bytes" rule of thumb as a hard guarantee. Track memory/slab, packet-processing CPU, and real load capacity before raising limits. A high max without enough RAM/CPU can turn a "table full" outage into memory pressure or severe latency.

## 14. Contexts That Can Mislead Conclusions

### 14.1. Kubernetes, Containers, and Network Namespaces

Pods, nodes, CNIs, `kube-proxy`, eBPF datapaths, service meshes, and egress gateways can use conntrack at different points. Running `conntrack -C` inside a container or on one node **does not automatically represent** every flow in the cluster. Determine:

- Which IP does the pod use, and is SNAT at the node or egress gateway?
- Does the flow traverse iptables/nftables conntrack or an eBPF/offload datapath?
- Which namespace/zone holds the entry? Which post-NAT source/destination corresponds to the host-level record?
- Are retries from many replicas unexpectedly driving up the flow-creation rate?

Never dump tables or alter sysctls cluster-wide when only one pod fails. Scope down from the affected pod/site/zone and match the exact node/gateway.

### 14.2. Windows Clients and Non-Linux NAT

Windows can use `Get-NetTCPConnection` and `Test-NetConnection` to verify **client TCP**, yet **cannot inspect a Linux gateway's `nf_conntrack` from there**:

~~~powershell
# On a Windows client; read-only or single TCP probe
Get-NetTCPConnection -State SynSent,Established |
    Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State

Test-NetConnection -ComputerName 10.60.20.15 -Port 443 -InformationLevel Detailed
route print
~~~

If NAT is a firewall appliance, cloud gateway, or Windows NAT service, consult **that platform's own session tables/counters**; counter names, timeouts, and NAT algorithms may differ from Linux Netfilter. Never assume `nf_conntrack_count`/`max` exists on every device.

### 14.3. BGP/ECMP or Asymmetric Routing

A flow may leave through gateway A and return via gateway B, while tracking state resides only on A. Gateway B drops the reply due to **missing state** even though neither table is **full**. Signs include outbound SYN and returning SYN/ACK taking different paths, firewall logs showing `INVALID`/policy drop, or conntrack entries appearing on only one side. Check bidirectional routes, NAT mappings, and state-synchronization design; raising `nf_conntrack_max` on A will not fix asymmetry.

### 14.4. Short-Lived QUIC/UDP and Idle Sessions

UDP traffic can generate many entries when applications send to multiple server IP:ports; there is no TCP handshake to confirm the app is still alive. A client sending fresh UDP after timeout can **re-create a mapping**. Seeing "UDP works after resending" does not prove the old state survived. When suspecting idle timeout, use a controlled lab server-side probe toward the old mapping; when suspecting table full, examine **count/counters + failures when creating new flows**.

## 15. Evidence-Based Analysis Scenarios

### Scenario A — Conntrack Near Full and New Connections Time Out

**Facts:** Within 3 minutes after a deploy, new TCP flows/sec surge 8×; `nf_conntrack_count` rises from 25,000 to 65,000 out of max 65,536. `insert_failed` rises by 700, and kernel logs emit many `table full` warnings. Capture on G1 sees client SYN arriving at LAN ingress; during failures, no SYN exits WAN, and firewall policy has no matching DROP rule. Older TCP connections continue transferring.

**Provisional conclusion:** **Strong** evidence indicates G1's new conntrack entry allocation was saturated/failing during that exact window, preventing some new connections from being forwarded. **Still unknown:** whether the surge came from app retries, real client growth, or invalid traffic.

**Next steps:** classify flow sources by 4-tuple/protocol and deploy diff, measure retry rates, conntrack timeout distribution, CPU/memory, and NAT ports. If the app opened mass legitimate TCP connections because pooling was disabled, fixing the churn source may be better than merely raising max.

### Scenario B — Low Count but NAT Translations Fail

**Facts:** Count is 18,000/65,536, `insert_failed` is flat; clients connecting to one specific partner begin timing out. The NAT gateway reports public source port exhaustion in the mapping group configured for that IP/protocol/destination.

**Conclusion:** No evidence of global conntrack table exhaustion; symptoms match **SNAT port exhaustion** scoped to that destination/public IP. **Next steps:** check port pools, mapping collisions, connection reuse, adding egress IPs per policy, and NAT impacts. Do not attempt to fix by raising `nf_conntrack_max`.

### Scenario C — Table Not Full, SYN/ACK Returns via Another Gateway

**Facts:** SYN exits G1 after SNAT, and the server emits SYN/ACK. The return route goes to G2; G2 logs missing-state packet and drops it. Both G1 and G2 sit below 50% max count.

**Conclusion:** The issue is **asymmetric return path / state sharing**, not a full table. **Next steps:** inspect ECMP/policy routing/NAT mappings, state synchronization, and path design; capture on G1/G2 for the same 4-tuple.

### Scenario D — HTTP 504 Despite Normal New TCP/TLS Connections

**Facts:** At the VIP proxy, TCP handshakes and TLS verification PASS; HTTP 504 rises alongside backend/upstream p95 latency. Gateway conntrack count is steady and insertion counters are flat.

**Conclusion:** No evidence of conntrack table exhaustion. Prioritize upstream queues, application logs, backend networking, and HTTP retries. Some post-connect data errors can still involve packet loss, but verify with captures/retransmissions rather than blaming the conntrack table.

## 16. Lab Exercise: Reading Simulated Telemetry

Analyze the **hypothetical** dataset for G1 below. Do not alter configs or generate load on a real system.

~~~text
Gateway G1, IPv4 SNAT; nf_conntrack_max = 65536
App client 10.30.1.25 → API 198.51.100.20:443
All timestamps UTC; cumulative counters from the same boot

03:00:00 count=12400 insert_failed=42  drop=5   early_drop=2
03:06:50 count=63500 insert_failed=80  drop=37  early_drop=12
03:07:00 count=64900 insert_failed=412 drop=312 early_drop=77
03:07:10 count=65150 insert_failed=532 drop=419 early_drop=96
03:10:00 count=28000 insert_failed=615 drop=500 early_drop=113

03:07:01 APP: connect timeout, 10.30.1.25:52346 -> 198.51.100.20:443
03:07:01 G1_LAN: SYN ingress, orig tuple 10.30.1.25:52346 -> 198.51.100.20:443
03:07:01 G1_WAN: no matching SYN observed in capture window
03:07:01 KERNEL: nf_conntrack: table full, dropping packet
03:07:02 APP: existing TCP connection 10.30.1.25:52201 still exchanges data
03:07:12 APP: TCP new connection from same client succeeds
~~~

### Questions

**Question 1.** At `03:07:00`, roughly what percentage of the table is full? Can you conclude all packets are dropped?

*Answer:* `64,900/65,536 ≈ 99.0%`. No. Table occupancy is not packet-loss rate; existing entries can continue forwarding traffic and other packets may succeed.

**Question 2.** From `03:06:50` to `03:07:10`, how much did `insert_failed`, `drop`, and `early_drop` increase?

*Answer:* `insert_failed = 532−80 = 452`; `drop = 419−37 = 382`; `early_drop = 96−12 = 84`. These are **counter deltas** over 20 seconds, not necessarily 452 failed application TCP connections.

**Question 3.** Why is the statement "G1 saturated at `03:07:01`" better supported than "count was high so G1 must be broken"?

*Answer:* **Multiple time-aligned sources** agree: near max, rising insertion/drops, kernel `table full` notice, SYN entering G1 LAN without exiting G1 WAN; you should still verify capture points, NAT mappings, and policies to cement the cause for that specific flow.

**Question 4.** Does the fact that older TCP connections keep exchanging data refute table full?

*Answer:* No. Flows with existing entries can keep forwarding while new entry allocation fails. Conversely, not every old flow is guaranteed safe under high pressure or early eviction.

**Question 5.** If at `03:10:00` count drops to 28,000, should you dismiss the earlier incident conclusion?

*Answer:* No. Time-series metrics and logs show pressure/failures during the `03:07` window. A post-load measurement does not reflect prior state.

**Question 6.** Is there enough justification to "immediately quadruple `nf_conntrack_max`"?

*Answer:* Not yet. Identify the source of the flow surge, memory/slab/CPU, NAT port pool, offload, load-distribution options, and risks of raising max; apply an approved change with verification and rollback criteria.

**Question 7.** If the WAN capture missed SYN because its filter searched for private IP `10.30.1.25`, is the table-full capture conclusion still reliable?

*Answer:* No. SNAT rewrites the source to a public IP:port. Fix the filter, cross-check mappings/tuples, and re-verify real SYN packets on WAN.

**Question 8.** If a new flow establishes TCP but TLS reports `certificate verify failed`, should you keep prioritizing table full for that specific flow?

*Answer:* There is no evidence table full directly caused a certificate validation failure. For a flow with TCP established, inspect SAN/SNI, chain, trust store, and clock; you can still monitor conntrack as general infrastructure health.

### Sample Lab Incident Report Summary

> **Symptom:** New TCP connections to the API from client `10.30.1.25` intermittently timed out around `03:07 UTC`, while established sessions remained operational.
>
> **Observed:** On G1, `count/max≈99%`; `insert_failed/drop/early_drop` rose sharply between `03:06:50–03:07:10`; kernel logged `table full`. LAN capture showed the failing flow's SYN, whereas WAN capture did not observe a matching SYN. Confirm that the WAN filter accounted for SNAT and clocks across sources are synchronized.
>
> **Provisional conclusion:** Evidence **strongly aligns** with G1 conntrack pressure/entry-allocation failure dropping some new connections during the incident window. Root cause of the flow surge is not yet known, and separate NAT port limits, firewall rules, or capture misses for individual flows are not completely ruled out.
>
> **Next actions:** Classify flow sources, check deploy/retry diffs, NAT port logs/metrics, and CPU/RAM; verify on both sides of G1. After an approved remediation, re-measure TCP connect rate, HTTP errors, count/max, and counter deltas under comparable load.

## 17. Reasoning Pitfalls to Avoid

| Mistake | Why It Is Wrong | Correct Action |
| --- | --- | --- |
| "Count is near max so all connections are dead" | Table occupancy is not drop rate | Check counter deltas, logs, success rate, and captures |
| "`drop = 10,000` means 10,000 current requests failed" | Counters are cumulative and do not map 1:1 to requests | Compare deltas over windows, exclude reboots/resets, correlate flows |
| "A low count snapshot proves it was never full" | Spikes can happen before the snapshot | Use continuous telemetry and timestamped logs |
| "No `table full` in journald so it wasn't full" | Logs may be rate-limited, expired, or on another node | Check counters/pcaps on the exact device |
| "NAT didn't exit WAN so conntrack must be full" | ACLs, routes, NAT ports, or bad filters/captures also cause this | Check mappings, state, logs, and packets on both sides |
| "`UNREPLIED` = server down" | Reply may not traverse that device | Check return path, routing/ECMP, and server captures |
| "`[ASSURED]` means UDP is definitely healthy" | Tracking seeing both directions does not prove app delivery | Check client sockets and the application |
| "Raising max always solves it" | Could be port exhaustion, server backlog, or low RAM | Capacity plan and diagnose the real bottleneck |
| "Lowering timeouts for all flows is safe" | Breaks legitimate idle sessions, QUIC/media/VPN | Quantify workloads and test with approval |
| "Flushing conntrack to clear the table fixes it" | Breaks active sessions, hides symptoms, and recurs | Never flush by guesswork; fix the flow-creation source |
| "Private IP must appear on WAN after SNAT" | NAT can rewrite addresses and ports | Correlate original/reply tuples and public mappings |
| "Counting conntrack in a container = cloud NAT table" | Tables live on different devices/namespaces | Measure on the actual egress gateway/NAT/zone |

## 18. Incident Checklist and Reusable Template

### Operational Checklist

1. **Confirm the flow:** app/host/pod/namespace, hostname, actual IP, port, IPv4/IPv6, request ID, and UTC time.
2. **Confirm the path:** route/VPN/LB/NAT/firewall, egress IP, SNAT/DNAT, observation point on G1, and any upstream NAT.
3. **Count/max:** collect time-series state across the error window, occupancy %, sample count, and time-of-day/load baseline.
4. **Counter deltas:** `insert_failed`, `drop`, `early_drop`, per-CPU origins, and resets/reboots.
5. **Kernel/policy logs:** check `table full`, DROP/REJECT rules, NAT allocation failures, and recent changes.
6. **Entry samples:** original/reply tuples, TCP/UDP state, flags, timeouts; avoid prolonged full-table dumps.
7. **Packet trace:** same flow across LAN/WAN/server, correlate public/private tuples and SYN/SYN-ACK/ACK; verify capture interface/filters.
8. **Competing causes:** NAT ports, TCP SYN backlog, client ephemeral ports, ACLs, asymmetric routing, DNS, TLS, HTTP/backend.
9. **Remediation and verification:** approved fix, monitor RAM/CPU, re-test new flow creation and end-to-end API; maintain rollback.

### Reusable Incident Record Template

~~~text
Incident ID, ISO 8601 UTC timestamp and timezone:
App symptom: connect timeout / RST / DNS / UDP / HTTP:
Actual source (host/pod/namespace) and src IP:port:
Target hostname, actual IP, port, protocol, SNI:
Route / VRF / proxy / NAT gateways / public egress tuple:
Measured conntrack device/zone/ns and version if known:
Baseline count, max, occupancy, create/delete rate:
Incident count/max, peak timeline, sample size, time window:
Before/after conntrack counters, deltas, and counter resets:
Kernel logs: table full? time? rate limits/retention?:
Firewall/NAT port allocation logs and rule counters:
Sample entries: original tuple, reply tuple, state, timeout:
LAN/WAN/server captures: which packets seen where, clock offset:
NAT translation: private → public tuple and return path:
CPU/RAM/slab, NIC drops, load, recent deploys/retries:
Competing hypotheses and supporting/refuting evidence:
Provisional/confirmed root cause, confidence level:
Approved change, impact, rollback:
Post-fix results: errors, count/max, deltas, TCP/TLS/HTTP:
Verifier, follow-up milestones, and open items:
~~~

## 19. Key Takeaways

**A nearly full conntrack table is a symptom to investigate, not an automatic verdict on every packet.** To prove the table lacks capacity to handle new flows, combine **`count/max` over time, `insert_failed`/`drop`/`early_drop` deltas, kernel logs, entry/timeout inspections, and packets on both sides of the gateway**, tied to the exact client/destination and failure timestamps. Distinguish **conntrack table exhaustion** from **SNAT port exhaustion**, TCP listener limits, firewall ACLs, asymmetric routing, and TLS/HTTP errors.

Short workflow: **lock down the flow → locate the real gateway/namespace → measure occupancy and counter deltas → read logs/state → capture LAN/WAN and match original/reply tuples → rule out NAT ports/ACL/server → identify what drives entry growth → remediate with approval and re-verify end-to-end**. The best outcome is an evidence-backed, scoped conclusion with a verification plan rather than raising limits or flushing state by guesswork.
