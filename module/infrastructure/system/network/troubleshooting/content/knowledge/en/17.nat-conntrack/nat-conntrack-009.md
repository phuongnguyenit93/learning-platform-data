# Measuring Connection Creation Rate and Port Distribution Before Proposing Adjustments

## 1. Opening Scenario: Is "NAT Out of Ports" the Right Conclusion?

An internal application cluster calls an external API through a shared egress NAT. During peak hours, new requests occasionally time out while already established TCP connections keep transferring data. A dashboard shows **new connections climbing sharply** after a retry wave, and the firewall's conntrack table holds tens of thousands of entries.

Two proposals immediately surface:

- Immediately raise `nf_conntrack_max` or tune timeouts on the device.
- Expand the ephemeral port range on application hosts or add NAT IPs.

**None of the measurements above are enough to choose either option.** Perhaps the conntrack table hit its global limit; perhaps a single **destination IP:port** consumed too many NAT ports on one egress IP; perhaps an app ran out of **local source ports**; or the real fault lies in TCP SYN, firewall policies, the server accept queue, DNS, or TLS. Even tens of thousands of entries can be completely normal if they are active and within system capacity.

This lesson belongs to the **NAT and Conntrack** chapter of the **NETWORK_TROUBLESHOOTING** module. It trains diagnosing from symptoms, blast radius, and DNS/IP/routing/TCP/TLS/HTTP measurements—using tools, logs, and flow counters to **verify before editing configuration by guesswork**.

### What Will You Be Able to Do After This Lesson?

1. Distinguish **connection attempt rate**, **new conntrack flow rate**, **concurrent entries**, **connection lifetime**, and **NAT port occupancy**.
2. Explain NAT mappings by **5-tuple** and why port limits depend on egress IP, protocol, destination, implementation, and policy.
3. Collect and interpret Linux `ss`, `conntrack`, `nf_conntrack_count/max`, `insert_failed/drop` statistics, firewall/NAT logs, and packet captures.
4. Calculate connection creation rate using **counter deltas over a time window**, avoiding confusing TCP SYN retransmissions with new connections.
5. Break down port usage by **egress IP, destination IP:port, protocol, timestamp, and client group**, rather than staring at one aggregate sum.
6. Recommend **reducing connection churn, reuse/pooling, traffic/retry shaping, expanding NAT capacity, or adjusting policies** grounded in evidence and risk limits.
7. Produce a handoff-ready report for network/application teams without disrupting production systems.

> **Illustrative data:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation ranges. Commands below must only be run on devices you are authorized to administer. Never run stress tests, flush the conntrack table, alter timeouts, or add random SNAT rules in production just to test a hypothesis.

## 2. Five Metrics That Must Be Kept Separate

| Metric | Unit | What It Answers | What It **Does Not** Answer |
| --- | --- | --- | --- |
| **Connection attempt rate** | Attempts/s | How many new connections is the app trying to open? | How many actually completed TCP or received a NAT mapping |
| **New tracked-flow rate** | Flows/s | How many new conntrack entries did the observed device create? | How many HTTP requests ran; whether every entry got NAT translation |
| **Conntrack occupancy** | Entries at sample time | How many flows are currently tracked by stateful tracking? | How many distinct SNAT ports are busy; how many TCP sockets are `ESTABLISHED` |
| **NAT mapped-port occupancy** | Active ports/tuples | How many translated source ports is a specific egress IP and target set using? | Whether the global conntrack table is full |
| **Connection/entry lifetime** | Seconds | How long does each connection/mapping occupy resources? | Exact cause of a single SYN timeout |

One extra metric is the **TCP established rate**: how many connections finish the TCP handshake per second. It differs from **attempt rate** (client tries to open) and **tracked-flow creation rate** (device creates state upon seeing initial traffic). Retransmitted SYNs can inflate SYN packet counts without creating matching new flows.

### 2.1. Three Distinct Questions When Seeing Timeouts

1. **Does the client have local source ports to open sockets?** If not, failures happen before SYN even leaves the host.
2. **Can egress NAT allocate a translation for the new flow?** If not, SYN arrives pre-NAT with no post-NAT SYN, or platform drop/reject counters rise.
3. **Do the network and target complete TCP handshake/TLS/HTTP?** If conntrack/NAT mappings are created yet SYN-ACK never returns, the fault lies **past NAT or on the return path**, not port exhaustion.

Isolating the right layer prevents trying to fix IP routing or app failures by resizing state tables.

### 2.2. HTTP Request Count Does Not Equal TCP Connection Count

An application can send **1,000 HTTP/1.1 requests over a few keep-alive connections**, or multiplex many concurrent HTTP/2/gRPC requests on one TCP connection. Conversely, a misconfigured pool can open **one new TCP connection per request**. If the server uses HTTP/3/QUIC over UDP, transport/conntrack connection semantics differ again.

Therefore, access-log requests/s **cannot substitute** for connection creation/s, though they help explain why connection churn spiked.

## 3. What Do Conntrack and NAT Mappings Actually Record?

### 3.1. Flows and the 5-Tuple

A TCP/UDP flow is typically distinguished by:

\[
(\text{protocol},\ \text{source IP},\ \text{source port},\ \text{destination IP},\ \text{destination port})
\]

Beyond the 5-tuple, real systems may also use **network namespace, conntrack zone, VRF/interface, policy context**, or other metadata. Never model every NAT product as one flat table with identical rules.

Example of a LAN host opening TCP:

~~~text
Original:
  TCP 10.20.1.12:55012 -> 203.0.113.30:443

Egress SNAT:
  TCP 198.51.100.20:41880 -> 203.0.113.30:443

Reply:
  TCP 203.0.113.30:443 -> 198.51.100.20:41880

Post-reverse-NAT back to client:
  TCP 203.0.113.30:443 -> 10.20.1.12:55012
~~~

Here the client socket's **source port 55012** need not be preserved on the Internet; the NAT device assigned **mapped source port 41880** for egress. When investigating "out of ports," keep these two port spaces separate.

### 3.2. Diagram of the Two Port Spaces

~~~mermaid
flowchart LR
    A["Client A<br/>10.20.1.12:55012"] --> N["NAT egress<br/>198.51.100.20"]
    B["Client B<br/>10.20.1.13:55012"] --> N
    N -->|"mapped sport=41880"| S["API<br/>203.0.113.30:443"]
    N -->|"mapped sport=41881"| S
    S -.->|"reply to mapped sport"| N
    N -.->|"reverse NAT per state"| A
    N -.->|"reverse NAT per state"| B
~~~

Two internal hosts can share source port `55012`. NAT must build unambiguous translations outbound and on return; it may assign distinct mapped ports when two flows hit the same destination. **A bare "ports in use" number is meaningless without stating egress IP, destination, protocol, and timestamp.**

### 3.3. Why Can One Port Be Reused Across Different Destinations?

For TCP, connection uniqueness is generally defined by the **5-tuple**, not source port alone. Depending on implementation and policy, NAT can reuse the same mapped source port for flows with **different destination IP:ports** while still disambiguating return traffic.

Illustrative possibility:

~~~text
198.51.100.20:41001 -> 203.0.113.30:443   (TCP)
198.51.100.20:41001 -> 203.0.113.40:443   (TCP)
~~~

Because the two flows have different destinations, their 5-tuples do not necessarily collide. **Not every NAT permits such reuse**: port-allocation policies, endpoint-independent mapping, port preservation, filtering, port blocks, and explicit quotas can alter behavior. Hence total connections across all destinations **cannot simply be divided by "65k ports" to claim NAT is full**.

### 3.4. Conntrack Does Not Equal NAT

Linux conntrack can track **non-NAT traffic** as well for stateful firewalling. The table holds TCP, UDP, and other protocols across various states. `nf_conntrack_count` counts **tracked entries** in that kernel/netns scope, **not** occupied SNAT mapped source ports.

A firewall can hit **conntrack table full** with flows spread across many destinations and plenty of ports free for any one target. Conversely, a NAT device can run out of ports for one target while the global tracking table still has ample room.

## 4. How Are Connection Rate, Entry Count, and Lifetime Related?

### 4.1. Concurrent Flows Depend on Rate and Lifetime

When traffic is relatively steady over the same flow population, Little's Law provides a rough approximation:

\[
N \approx \lambda \times W
\]

Where:

- \(N\): average concurrent flows/entries in the observed set.
- \(\lambda\): average new flow rate (flows/second).
- \(W\): average duration each flow holds state (seconds).

For example, if a client group creates **400 flows/s** and each entry persists **100 seconds** on average, average entries generated by this group are roughly:

\[
400 \times 100 = 40\,000\ \text{entries}
\]

This is a **capacity estimation rule**, not an exact formula for short bursts. It assumes relative stability, a consistent population, no dropped events, and accurate knowledge of when entries are created/deleted. Each protocol/TCP state has its own timeout, and NAT may hold mappings after the client socket closes.

### 4.2. Peak Rate Is Where Risk Emerges

Suppose:

| Period | New flows/s | Avg Lifetime | Estimated Entries |
| --- | ---: | ---: | ---: |
| Off-peak | 120 | 80 s | 9,600 |
| Normal daytime | 400 | 80 s | 32,000 |
| Retry storm | 800 | 80 s | 64,000 |

Looking only at the daily average of 400/s misses the **800/s** window. Meanwhile, entries already present before a burst do not vanish instantly, so the true peak may differ from \(800 \times 80\). Collect **time series** instead of substituting one multiplication for peaks.

### 4.3. Separating New Creation from Retransmissions

A SYN receiving no reply can be retransmitted multiple times by the TCP stack while remaining **one connection attempt** on the same local socket/5-tuple. An app retrying by opening fresh sockets increases **new connection attempts**. Counting raw `SYN=1, ACK=0` packets without filtering SYN retransmissions **inflates the apparent connection creation rate**.

To measure accurately, combine:

- `NEW` state-creation events on NAT/conntrack where available;
- Client socket/connect telemetry and logs for fresh opens;
- Flow logs with **unique flow identity / 5-tuple and timestamp**;
- Packet traces with sequences/timestamps to separate SYN retransmits from new attempts;
- Ratio of answered SYNs and established connections.

### 4.4. `TIME_WAIT` Is Not Conntrack Occupancy

On client hosts, `TIME_WAIT` handles connection teardown. On NATs/firewalls, conntrack enforces **its own states and timeouts** and may retain entries per policy after the client process closed its socket. `ss` counts sockets in a host's network namespace, while `conntrack` inspects the netfilter tracking table on the tracking device.

Thus:

~~~text
Client host TIME_WAIT = 20,000
NAT conntrack total = 90,000
NAT tracked TCP entries = 60,000
Active mappings to API target X = 28,000
~~~

are four **different counting domains**. Never use one number to prove the other three.

## 5. NAT Port Quotas: Define the Target Group and NAT Type

### 5.1. Why "One NAT IP = 65,535 Connections" Does Not Hold Everywhere

TCP/UDP ports are 16-bit numbers, yet usable mapped source ports depend on:

- Valid/allocatable ports; reserved ranges or port-block policies.
- **Egress IP** and protocol.
- `destination IP:port` and whether source ports can be reused across distinct targets.
- NAT type, port preservation, endpoint-independent mapping, and collision rules.
- Cloud NAT gateway, firewall vendor, interface, or tenant quotas.
- Mapped ports still held by unexpired flows, including closing/waiting states.
- Port allocation per VM/subnet/host, quotas, or reserved blocks.

Never assume 64k or 65k per egress IP without confirming the **actual allocation range and quotas**. Some cloud NATs allocate fixed port blocks per instance/destination; verify product docs and corresponding metrics.

### 5.2. Grouping Needed to Measure Collision Risk

A useful observation grouping is:

\[
G=(\text{egress IP},\ \text{protocol},\ \text{destination IP},\ \text{destination port})
\]

For each group \(G\) and timestamp \(t\), measure:

- \(P_G(t)\): count of **distinct active mapped source ports** in the group per translation records at that moment.
- \(C_G(t)\): count of flows/translations occupying resources in the group.
- \(B_G\): **effective port budget** for that group per architecture/product limits.
- \(H_G(t)=B_G-P_G(t)\): illustrative headroom when the budget follows this measurement model.

**Note:** platforms vary in allocation models. \(B_G\) is not automatically a universal constant for all groups; unique ports per group do not replace other quotas like port blocks, flow tables, or CPS limits. Read vendor docs to confirm quota units.

### 5.3. Conditional Calculation Example

Suppose **the specific device under test** has a verified effective quota of **50,000 mapped source ports** for one egress IP to one destination IP:port over TCP. The group currently uses 42,000 mapped ports:

\[
\text{Utilization} = \frac{42\,000}{50\,000}\times100=84\%
\]

Remaining headroom under this model is **8,000 ports**, not 50,000. If an extra 10,000-connection burst must concurrently hold mappings in that same group, you face a **risk of exceeding budget**, though you cannot claim "2,000 connections dropped" without allocator metrics and policy evidence.

Another example:

~~~text
Egress IP: 198.51.100.20, TCP
Target 203.0.113.30:443 => 42,000 mapped ports
Target 203.0.113.40:443 => 20,000 mapped ports
~~~

**Do not add 42,000 + 20,000 and declare "62,000 ports used on the egress IP"** if NAT allows reusing ports across two different destinations. Conversely, a provider allocating port blocks per source IP may enforce a global allocation cap; check the actual mechanism.

### 5.4. Measuring a Hot Target Matters More Than Total Connections

If thousands of pods call **the same IP:443** of a payment API, group \(G\) is heavily concentrated. If they call many spread-out destination IPs:443, the same system-wide connection count produces a very different port distribution. CDN DNS or load balancing can rotate destination IPs, so record **actual IPs**, not just hostnames.

Destinations behind proxies differ too: if every HTTP client routes through a forward proxy, NAT may see **only one proxy IP:port**, not the downstream origins. Measure at the actual NAT boundary.

## 6. Placing Measurements at the Right Three Boundaries

~~~mermaid
flowchart LR
    C["Client / Pod<br/>socket & connect attempts"] -->|"A: pre-SNAT"| N["NAT / stateful firewall<br/>conntrack & port allocator"]
    N -->|"B: post-SNAT"| S["Server / Edge<br/>accept & SYN-ACK"]
    N -.->|"C: NAT/flow counters"| M["Monitoring"]
    S -.->|"D: server logs"| M
    C -.->|"E: application logs"| M
~~~

| Measurement Point | What You Can See | What It Does Not Prove Alone |
| --- | --- | --- |
| **Client/Pod** | Sockets, `SYN-SENT`, `TIME_WAIT`, `connect()` errors, retries, pools | Whether egress NAT ports remain available |
| **Just before NAT** | Original source IP:port → destination, SYN/UDP packets | Whether NAT allocated a mapping or packets exited to Internet |
| **NAT/firewall** | Conntrack entries, table utilization, new/failed allocations, translated tuples, policy drops | Whether HTTP/TLS/end application is healthy |
| **Just after NAT** | Mapped source IP:port, real target, packets exiting NAT | Whether SYN-ACK returned and reached client |
| **Server/edge** | TCP accept, HTTP status, TLS errors, request ID | How every packet traveled on client → NAT |

The critical measurement separating "NAT out of ports" from "server didn't return SYN-ACK" is **whether NAT created an outbound translation for the failing flow's SYN**. If a post-NAT SYN still exited the device, "could not allocate a port for that SYN" becomes weak; investigate the return path or server instead.

## 7. Reading Linux Conntrack Data Safely

### 7.1. Verify the Exact Network Namespace and Device

Example commands below apply when **Linux netfilter conntrack** actually tracks the flow. If NAT runs on a dedicated firewall, appliance, cloud NAT gateway, hypervisor, eBPF dataplane, or hardware offload device, Linux commands inside a pod **may not reflect real egress NAT**.

In containers, the network namespace may differ from the host. Some systems use conntrack zones, flowtable offload, or skip tracking certain flows; stats in one namespace or on one CPU do not represent the whole infrastructure. Always document **hostname/role, namespace, zone, and flow direction** when possible.

### 7.2. Reading Entry Counts and Table Limits

~~~bash
# Read-only; depends on kernel/netns and privileges
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# conntrack-tools if installed
sudo conntrack -C

# Kernel conntrack statistics if supported
sudo conntrack -S
~~~

- `nf_conntrack_count`: currently tracked entries in the command's scope.
- `nf_conntrack_max`: configured conntrack table ceiling per implementation.
- `conntrack -C`: queries entry count at sample time.
- `conntrack -S`: statistical counters; depending on kernel/`conntrack-tools` version, may print per CPU with names like `insert`, `insert_failed`, `drop`, `early_drop`, `search_restart`, or others.

**Not all systems expose identical counters or permissions.** Some counters are cumulative since boot/reset, not "errors per second." Compute **deltas between two timestamps**, checking for counter resets, reboots, or rollovers.

### 7.3. Example Distinguishing Table Occupancy from Table Failure

~~~text
NAT node X:
  nf_conntrack_count = 180000
  nf_conntrack_max   = 262144
  insert_failed 60s delta = 0
  early_drop 60s delta    = 0

NAT node Y:
  nf_conntrack_count = 261800
  nf_conntrack_max   = 262144
  insert_failed 60s delta = 1800
  early_drop 60s delta    = 500
~~~

On node X, the table is sizable yet **lacks direct evidence from those counters of entry-allocation failures** in the window. Node Y shows **strong signs of state-table pressure** at that time, though you must still verify affected flows and kernel counter semantics.

Do not automatically claim node Y is out of SNAT ports; **entry-table pressure** and **NAT port-allocation failure** are separate issues.

### 7.4. Viewing Small Subsets of Entries Without Dumping the Whole System

Example on an **authorized NAT node**:

~~~bash
# Inspect a few TCP entries matching a specific original source;
# avoid on multi-million-entry devices without evaluating cost
sudo conntrack -L -p tcp -s 10.20.1.12 -o extended
~~~

Simplified illustrative output:

~~~text
tcp 6 431999 ESTABLISHED
  src=10.20.1.12 dst=203.0.113.30 sport=55012 dport=443
  src=203.0.113.30 dst=198.51.100.20 sport=443 dport=41880
  [ASSURED]
~~~

Conntrack output usually shows an **original tuple** and a **reply tuple**. Under SNAT, the reply tuple destination is the egress IP:port; read `dst=198.51.100.20 dport=41880` on the reply tuple to deduce the outbound mapped source. Do not mistake `sport=55012` in the original tuple for the translated port.

**Limitations:** depending on kernel, output format, and NAT implementation, labels and field order vary. `-L` may scan large tables, add load, and expose sensitive metadata; use filters, observability exporters, or bounded sampling, and never paste full table dumps into chats or tickets.

### 7.5. `ss` on Application Hosts Is a Different Measurement

~~~bash
# Socket overview on the current Linux host
ss -s

# Established TCP on host (snapshot)
ss -Htan state established

# TCP SYN-SENT waiting on handshake (snapshot)
ss -Htan state syn-sent

# Host TIME_WAIT (snapshot), not NAT ports
ss -Htan state time-wait
~~~

`ss` shows **which sockets the host holds**, not SNAT mapped ports on an external firewall. High host `TIME_WAIT` does not prove port exhaustion; examine local port bindings, remote target counts, real errors, kernel behavior, and whether new connections are rejected.

### 7.6. Reading Host Ephemeral Range to Avoid Confusion

~~~bash
# Default ephemeral source port range selected by OS for local sockets
cat /proc/sys/net/ipv4/ip_local_port_range

# Ports reserved from local socket allocation if configured
cat /proc/sys/net/ipv4/ip_local_reserved_ports
~~~

These parameters **do not show "what ports NAT can allocate."** The SNAT allocator follows its own rules; cloud NATs/firewalls allocate independently of pod/VM ephemeral ranges. Raising `ip_local_port_range` on an app host does not fix port exhaustion on a NAT gateway.

## 8. Measuring New-Flow Rate Using Properly Windowed Deltas

### 8.1. Sampling Cumulative Counters

If a tool exposes `new_events_total` (or an equivalent flow-creation counter with known semantics), between two timestamps \(t_0\) and \(t_1\):

\[
\mathrm{NewFlowRate}
=\frac{\mathrm{NewTotal}(t_1)-\mathrm{NewTotal}(t_0)}
{t_1-t_0}
\]

Example:

~~~text
10:00:00  new_flow_total = 20,000,000
10:01:00  new_flow_total = 20,036,000
delta = 36,000 events / 60s = 600 new flows/s
~~~

**Never subtract an earlier `nf_conntrack_count` from a later one to compute new flow rate.** `count` measures current occupancy, so:

\[
\Delta\mathrm{Count}
=\mathrm{Created}-\mathrm{Removed}
\]

A table with flat occupancy can still be creating and deleting **tens of thousands of flows per minute**.

### 8.2. `insert` Counters Are Not Always Exact CPS

On some kernels, `conntrack -S` exposes `insert`, `insert_failed`, `drop`, etc. Exact names, definitions, and scopes **depend on kernel and netfilter version**. `insert` or new events may include protocols/states beyond TCP, while entry replacements or offload can skew numbers.

To measure **TCP new-flow/s**, prefer metrics with documented definitions filtered to TCP; if you only have a table-wide counter, **call it conntrack insert rate, not TCP CPS**. Correlate with client connect attempts and logs to see how many flows reached `ESTABLISHED`.

### 8.3. `conntrack -E` Event Stream: Useful but Risky

In **labs or approved windows**, watch events:

~~~bash
# Example event watch; manually stop after a brief window;
# do not run on high-traffic NAT without assessing load
sudo conntrack -E -p tcp -e NEW,DESTROY
~~~

Some `conntrack-tools` versions use different event mask/output syntax; check `conntrack --help` on the host. Netlink events can **drop when consumers lag**, or miss entries due to kernel config, namespaces, or offload—so received records do not automatically equal all connection attempts.

Avoid unbounded per-flow logging in production: volume is huge, drives CPU/IO, and contains sensitive IPs/ports. Prefer existing exporters/counters or bound **duration, protocol, source/destination, and event count** as authorized. Never inject stress traffic just to trigger an unmeasured threshold.

### 8.4. Distinguishing New, Established, and Failed

A 60-second observation table might show:

| Metric | Example | Meaning |
| --- | ---: | --- |
| App connect attempts | 36,500 | Times app tried opening TCP; may include retries |
| New tracked TCP flows | 36,000 | New entries tracked at NAT node if telemetry is accurate |
| TCP handshakes completed | 35,500 | Connections actually reaching established at the measured point |
| App HTTP requests | 500,000 | HTTP requests can multiplex/reuse connections |
| NAT allocation failures | 400 | Port allocator failed to assign a mapping per vendor metric |
| Conntrack insert failures | 0 | No evidence of table insert failure from this counter |

This hypothetical pattern shows **NAT allocation can fail even when `insert_failed` is 0**. Without allocation metrics, never deduce allocation failures by blindly subtracting counters from different layers; they may differ in scope and timing.

## 9. Measuring Mapped Source Port Distribution Properly

### 9.1. Recording Translation Entries at a Point in Time

A minimal record should capture:

~~~text
timestamp
protocol
orig_src_ip:orig_src_port
dest_ip:dest_port
egress_ip:mapped_src_port
conntrack_zone / NAT_node / VRF (if present)
state
created_at
last_seen_at
expires_at or lifetime (if available)
allocation_result: success / fail / unknown
~~~

Not every firewall exports every field. Mark missing fields **unknown** instead of guessing. **Point-in-time accuracy** is essential because ports get recycled once old flows expire; counting distinct ports over a full day is not concurrent occupancy.

### 9.2. Grouping by Egress, Destination, and Protocol

Example snapshot at 10:15:

| Egress IP | Protocol | Destination | Active Mappings | Unique Mapped Ports | Notes |
| --- | --- | --- | ---: | ---: | --- |
| `198.51.100.20` | TCP | `203.0.113.30:443` | 44,000 | 44,000 | Traffic-heavy API |
| `198.51.100.20` | TCP | `203.0.113.40:443` | 18,000 | 18,000 | Independent target |
| `198.51.100.21` | TCP | `203.0.113.30:443` | 12,000 | 12,000 | Second egress IP |
| `198.51.100.20` | UDP | `203.0.113.50:443` | 9,000 | 9,000 | QUIC/UDP mapping |

**Never add unique mapped ports across rows with different destinations/protocols and treat that sum as unique ports used across the whole IP.** One port number can appear in multiple 5-tuples depending on NAT policy. If the system enforces IP-wide port-block quotas, add **block allocation** counters rather than guessing from this table.

### 9.3. Example SQL for Analyzing a Structured Snapshot

If telemetry is loaded into table `nat_flow_snapshot` with one row per active mapping at a specific timestamp, group with an illustrative query:

~~~sql
SELECT
    nat_node,
    egress_ip,
    protocol,
    dest_ip,
    dest_port,
    COUNT(*) AS active_mappings,
    COUNT(DISTINCT mapped_src_port) AS distinct_mapped_ports
FROM nat_flow_snapshot
WHERE snapshot_id = '2026-12-08T10:15:00+07:00'
  AND is_active = TRUE
GROUP BY
    nat_node, egress_ip, protocol, dest_ip, dest_port
ORDER BY active_mappings DESC;
~~~

This SQL assumes an **existing schema**; it is not a live conntrack query command. If only flow events exist, reconstruct **active state** from create/delete events and timeouts so ports used at different times are not counted as concurrent occupancy.

One extra caveat: **one row per mapping**. If exporters duplicate entries across CPUs/nodes or fan-out mirrors, `COUNT(*)` overcounts; deduplicate by mapping identity and zone.

### 9.4. Analyzing Skew, Not Just Top 1

Useful questions:

- What percentage of mappings belong to the **top 1, top 5, and top 10 destination IP:ports**?
- Is one egress IP far hotter than others?
- Is one pod or workload group generating most `NEW` flows?
- **How long** does high mapped-port occupancy last: 1 second, 30 seconds, or 10 minutes?
- Do port allocation failures coincide with the exact hot **egress/destination group**?
- When DNS shifts A/AAAA/CDN targets, does port distribution shift at the same time?
- Are per-tenant or port-block quotas hitting limits despite overall NAT headroom?

Histograms/heatmaps across **time bucket × egress IP × destination** are far more informative than a device-wide "40% average port utilization."

## 10. Correlating Signals to Separate Four Resource Exhaustion Types

### 10.1. Local Source Port Exhaustion on the Host

**Possible signs:**

- App reports `EADDRNOTAVAIL`, bind/connect failures, or equivalent OS/socket errors.
- `ss` on that host shows large numbers of local source ports occupied toward the same target or across flows.
- No SYN **leaves the host** for failing attempts because the socket cannot acquire a local address/port.
- NAT node logs zero new events for those attempts.

**Do not conclude solely from high `TIME_WAIT`.** Check local ephemeral range, bind strategy, destinations, and exact socket errors. On multi-source-IP hosts, available local tuples differ from single-IP models.

### 10.2. Port Allocation Exhaustion on Egress NAT

**Possible signs:**

- NAT device reports **allocation failure/drop metrics** for mappings/SNAT ports.
- Mapped-port occupancy or port-block quotas are high for a **specific egress IP and target**.
- Pre-NAT SYNs appear while **matching translated SYNs are absent** post-NAT for failing flows, alongside allocation-failure logs.
- Global conntrack table may remain well below capacity.

Inspect port-allocation algorithms, hot targets, SNAT IP counts, port blocks, and connection lifetimes. Raising `nf_conntrack_max` does not create more mapped source ports.

### 10.3. Conntrack Table Full

**Signs:**

- `nf_conntrack_count` approaches `nf_conntrack_max` on the relevant node.
- Counters like `insert_failed`, `drop`, `early_drop`, or kernel `table full` logs rise during the incident per platform semantics.
- Multiple destinations/protocols are affected rather than only one target.
- Existing flows keep working while new entries struggle to be created.

Analyze table composition: TCP/UDP/ICMP, states, timeouts, unconfirmed/unreplied entries, zombie flows, attacks/spikes, conntrack zones, and `NOTRACK`/offload rules. **Never raise max immediately** without checking memory, hash buckets, CPU, and why entries grew.

### 10.4. Network Path or Backend Unresponsive

**Signs:**

- NAT allocated translations cleanly; outbound SYNs appear at egress.
- No SYN-ACK returns, or SYN-ACK is dropped by ACLs/routing/return path.
- Server backlogs, firewalls, overload, or upstream systems have matching logs.
- Zero allocation or table failures during the window.

With this data, changing NAT port ranges has **no justification**. Compare packets/counters on both sides to pinpoint where SYN/SYN-ACK failed.

## 11. Packet Capture: Proving Where Failing Flows Stop

### 11.1. TCP SYN Pre- and Post-NAT

On an authorized Linux device, briefly and filtered to one client/destination:

~~~bash
# A: pre-NAT, LAN interface, bounded to 300 packets
sudo tcpdump -ni lan0 -tttt -c 300 \
  'host 10.20.1.12 and host 203.0.113.30 and tcp port 443'

# B: post-NAT, WAN interface, bounded to 300 packets
sudo tcpdump -ni wan0 -tttt -c 300 \
  'host 203.0.113.30 and tcp port 443'
~~~

**These are examples**: verify interface names locally, and narrow filters by source/port as needed to avoid capturing unrelated traffic. Captures add overhead and capture sensitive metadata; on high-load devices prefer approved mirrors/telemetry.

Correlate:

~~~text
10:00:01.000 LAN  10.20.1.12:55012 -> 203.0.113.30:443 SYN
10:00:01.002 WAN  198.51.100.20:41880 -> 203.0.113.30:443 SYN
10:00:01.030 WAN  203.0.113.30:443 -> 198.51.100.20:41880 SYN,ACK
10:00:01.032 LAN  203.0.113.30:443 -> 10.20.1.12:55012 SYN,ACK
~~~

This confirms translation succeeded, SYN exited, and SYN-ACK returned. If the app still times out on TLS/HTTP, investigate **post-TCP-handshake layers**. If WAN misses SYN, pair with conntrack/NAT failure logs and rule counters; **never infer allocator port exhaustion solely from missing packets in one capture**—wrong filters, ECMP/alternate interfaces, or pre-SNAT ACL drops can also hide them.

### 11.2. When NAT Rewrites the Source Port

Grab the original tuple from the client, translated tuple from WAN, and matching mapping ID/conntrack entry. Record **timestamps, source/destination IP:ports, and protocol**, since hundreds of clients may hit the same `destination:443`. When NAT logs exist, use the mapping rather than matching two packets purely by close timestamps.

### 11.3. SYN Retransmissions Are Not New Connections

~~~text
10:00:00.000  10.20.1.12:55012 -> 203.0.113.30:443 SYN seq=1000
10:00:01.040  10.20.1.12:55012 -> 203.0.113.30:443 SYN seq=1000
10:00:03.100  10.20.1.12:55012 -> 203.0.113.30:443 SYN seq=1000
~~~

All three lines **can be** retransmissions of **one attempt**, not three new connections. Check identical 5-tuple, sequence number, timing, and socket lifecycle. If the app closes the socket and retries with a new port, that is a separate attempt; never count raw SYNs as CPS.

## 12. UDP/QUIC, DNS, and Timeouts: State Follows Different Rules from TCP

### 12.1. UDP Conntrack Has No TCP Handshake

UDP is a datagram transport; conntrack tracks UDP pseudo-sessions by 5-tuple using timers such as `nf_conntrack_udp_timeout` or `nf_conntrack_udp_timeout_stream` on certain Linux kernels depending on version/behavior.

QUIC/HTTP/3 runs over UDP yet keeps its own **QUIC connection IDs, TLS handshake, and idle timeouts**. NAT usually observes the 5-tuple and UDP state; a QUIC connection can migrate/rebind, changing the 5-tuple while the app treats it as the same QUIC connection. Never count QUIC connections one-to-one from conntrack entries.

### 12.2. UDP Amplification or DNS Bursts Filling Conntrack

A DNS resolver or UDP service experiencing bursts can create many unreplied entries; if timers retain them long enough, conntrack table occupancy climbs even while established TCP stays flat. To investigate:

- Split counts by **protocol**, source, destination, and state where telemetry permits.
- Check UDP request/reply ratios and unreplied entries.
- Inspect DNS timeouts/retries, client behavior, and firewall policies.
- Measure new flow rates, conntrack failures, and **UDP** timeouts—not just TCP.

Never slash all UDP timeouts blindly: that can break long-lived UDP apps, QUIC over NAT, or real-time protocols. Understand data paths and vendor timeout design first.

### 12.3. IPv6 Does Not Automatically Mean NAT66

Many IPv6 networks route end-to-end without IPv4-style NAT; others deploy NAT64 or NAT66 by design. Confirm **whether translation actually exists on the flow** before claiming "NAT port exhaustion" on an IPv6 failure. Address models and port budgets also differ when NAT64 translates IPv6↔IPv4.

## 13. From Measurements to Capacity Proposals: Accounting for Peaks and Headroom

### 13.1. Rate × Lifetime Example for a Hot Destination

A worker cluster connects to `203.0.113.30:443` through one IPv4 egress:

~~~text
Normal new connections: 450 /s
Burst new connections: 750 /s
Average translation lifetime: 75 s
Verified effective port budget for this group: 50,000
~~~

Steady-state estimates:

- Normal occupancy is roughly \(450 \times 75 = 33\,750\), or **67.5%** of the assumed budget.
- If a 750/s burst **lasts long enough** with similar lifetime, steady-state occupancy approaches \(750 \times 75 = 56\,250\), **exceeding 50,000**.
- A 2-second burst **does not** instantly push occupancy to 56,250; evaluate existing state, creations, and expirations across the window.

**This is strictly a risk estimate.** Decisions to add IP/port capacity require real mapped-port occupancy metrics, allocator failures, vendor quotas, per-target skew, and whether those new flows are actually necessary.

### 13.2. Do Not Mistake Current Utilization for Safe Headroom

If a 1-minute peak reaches 87% utilization, answer:

- Were **allocation failures** observed, or just a high peak?
- Is there enough budget for retry bursts, failover, or rolling deploys?
- Would losing one egress IP push the remaining IPs over quota?
- Is total port quota divided **evenly across instances/tenants**?
- Are there independent abuse policies, TCP CPS limits, or connection rate limits?
- What headroom is required by SLOs and failover tests?

Never apply "always stay under 80%" as an immutable engineering rule; target headroom must account for load variance, failover, policy, and reliability goals.

### 13.3. Selecting Actions Based on Evidenced Pressure Sources

| Evidenced Finding | Candidate Action | Risks / What to Verify |
| --- | --- | --- |
| Very high new connections because HTTP client disables reuse | Connection pooling, HTTP keep-alive, HTTP/2 multiplexing, gRPC channel reuse | LB idle timeouts, stale pools, per-connection fairness |
| Retry storm multiplies new connection rate | Exponential backoff with jitter, circuit breakers, client rate limiting | Avoid retrying non-idempotent POSTs; avoid slowing recovery |
| Hot destination IP:443 nears port quota with allocator failures | Add egress IPs, shard sources/targets cleanly, raise quotas, reduce lifetime/churn | DNS/anycast, NAT port-block policy, partner source allowlists |
| Conntrack table full from total flow volume | Curb flow churn, exclude non-tracked traffic per policy, plan capacity/memory/hash | Security policy, observability, stateful firewall impact |
| Local source-port exhaustion on client | Pooling/reuse, multiple local IPs, OS bind/ephemeral tuning where apt | Avoid confusing with NAT translated pool; host-wide side effects |
| UDP/QUIC state held too long or high churn | Tune app/idle strategy, review UDP timeouts/QUIC migration | Risk breaking active flows; vendor-specific |
| Zero port/table failures, SYN-ACK missing | Investigate return routing, ACLs, server overload, TCP backlog | Do not wastefully raise NAT quotas |

### 13.4. Why "Increasing Timeouts" Can Make Things Worse

Extending idle timeouts **increases \(W\)** in \(N \approx \lambda W\), pushing conntrack occupancy and retained mappings **up**, not down. Slashing timeouts too aggressively evicts needed mappings, causing timeouts/stale connections and forcing more client retries—ultimately **raising the new connection rate**.

Measure each TCP state group and UDP flow class before editing timeouts. For example, Linux exposes parameters like `nf_conntrack_tcp_timeout_established`, yet **no single value is safe for every workload**. When egress traverses an external appliance or cloud NAT, sysctls on the app node **do not control** the NAT gateway's timeouts.

### 13.5. Factors Beyond Port Count

Raising `nf_conntrack_max` increases memory needs and lookup/GC overhead; hash-bucket sizing, softirq CPU, allocation, offload, and firewall rule complexity also govern performance. Cloud NATs may enforce independent **connection rate quotas**, per-instance port allocations, available SNAT ports, throughput, and IP quotas.

Capacity proposals must specify **which metric hit its limit** and what hardware/product absorbs the load—never just submit "double max."

## 14. Eight Fully Evidenced Analysis Scenarios

### Case A — One Payment API Exhausts Mapped Ports for That Target

**Context:** one egress IP calls `203.0.113.30:443` with connection pooling disabled and tight retries when backend latency climbs.

**Data:** app connect attempts jump 200/s → 1,000/s, NAT port utilization for **that egress IP + target** hits actual quota, and allocation failures rise in that exact window. Other targets remain healthy; `nf_conntrack_count/max` has headroom.

**Inference:** evidence supports **hot-destination SNAT port pressure**, not global conntrack table exhaustion. Next steps: fix reuse/backoff, check idle timeouts, and add egress capacity/port quotas if needed. Do not just raise `nf_conntrack_max`.

### Case B — Conntrack Table Full Due to UDP Burst

**Context:** an abnormal DNS/UDP service generates huge numbers of unreplied flows; new TCP connections begin failing.

**Data:** `nf_conntrack_count` climbs right up to `nf_conntrack_max`, `insert_failed`/`early_drop` climb per second; UDP/unreplied occupancy surges; NAT mapped-port usage toward the payment target is low.

**Inference:** **table occupancy pressure**, not payment-target port exhaustion. Curb the flow-creating source, check firewall/rate-limit policies and authorized table capacity; never slash UDP timeouts blindly without understanding legitimate flows.

### Case C — Client Exhausts Ephemeral Source Ports While NAT Has Room

**Context:** one host opens rapid connections to the same target API without pooling.

**Data:** app logs `EADDRNOTAVAIL` on bind/connect; no SYN leaves the client for failing attempts; NAT allocation failures = 0, and conntrack has headroom.

**Inference:** **local source tuple/ephemeral allocation** bottleneck on the host, not NAT egress. Inspect local IPs, port ranges, socket states, pooling/reuse, and process errors; change OS port ranges only after risk analysis.

### Case D — TCP SYN Reaches Internet Yet No SYN-ACK Returns

**Context:** operators suspect NAT because clients hit connect timeouts.

**Data:** pre-NAT and post-NAT captures confirm SYN was translated to a mapped source port; allocation logs show success. Server edge sends no SYN-ACK due to an ingress ACL on the target side.

**Inference:** rules out "NAT failed to allocate a port" for that flow. Prioritize ACL/route/return-path checks past NAT rather than adding SNAT IPs first.

### Case E — HTTP/2 Reduces Connection Churn While Raising Stream Concurrency

**Context:** migrated from HTTP/1.1 connection-per-request to persistent HTTP/2.

**Data:** requests/s stay flat, new TCP connections/s drop sharply, and egress mapped-port occupancy drops. Some RPCs see higher latency from HTTP/2 stream limits and flow control.

**Inference:** reuse relieved NAT pressure; **it does not guarantee** all performance issues vanish. Monitor request/stream concurrency, backpressure, gRPC deadlines, and LB connection handling.

### Case F — UDP/QUIC Times Out After Idle While TCP Fallback Works

**Context:** HTTP/3 through NAT fails on the first request after several minutes idle, while HTTP/2/TCP works.

**Data:** NAT UDP mapping expired per policy; client QUIC connection still holds the old ID; requests sent on the prior 5-tuple get no reply. A fresh QUIC handshake succeeds.

**Inference:** supports **UDP state idle / QUIC path validation / rebinding**. Inspect QUIC and NAT flow logs by timestamp; do not assume TCP ports are exhausted or turn up aggressive UDP keepalives unmeasured.

### Case G — NAT Fails Only During Egress IP Failover

**Context:** three egress IPs normally balance load; one node loses routing, shifting traffic onto one IP.

**Data:** total flows barely rose, yet port usage on one egress IP and hot target spiked and allocation failures appeared. Cluster-wide egress dashboard still reports 50% average utilization.

**Inference:** **per-egress-IP skew and failover capacity shortage**; cluster averages hid a local threshold. Track per-egress/per-destination utilization, distribution policies, and N-1 survival capacity.

### Case H — Firewall Counts High SYNs While `NEW` Flows Stay Flat

**Context:** monitoring alerts "100k connections/s" after a routing flap.

**Data:** SYN packets/s rose 5×, yet conntrack `NEW` events/s stayed nearly flat; pcaps show identical 5-tuples and sequences retransmitting SYN with no returning SYN-ACK.

**Inference:** the dashboard's "connections/s" actually measures **SYN packet rate**, not new flow rate. Investigate packet loss/return path and fix metric labeling. Never expand NAT capacity based on a misread unit.

## 15. Decision Workflow: Do You Actually Need to Tune NAT/Conntrack?

~~~mermaid
flowchart TD
    A["Confirm user error, source/target, time, protocol"] --> B["Measure app connect attempts, errors, TCP/HTTP outcomes"]
    B --> C["Measure conntrack count/max + insert/drop/fail deltas"]
    C --> D["Measure new flows/s and mappings per egress IP/destination"]
    D --> E{"Does failing flow show pre-NAT SYN?"}
    E -->|No| F["Check app sockets/local ephemeral/routes"]
    E -->|Yes| G{"Did translated SYN exit NAT?"}
    G -->|No| H["Compare allocation fails, firewall drops, table pressure"]
    G -->|Yes| I["Check SYN-ACK/return path/server"]
    H --> J{"Table full or mapped-port quota?"}
    J -->|Table full| K["Analyze composition, memory/capacity, churn sources"]
    J -->|Port quota| L["Hot destinations, port blocks, SNAT IPs, reuse"]
    F --> M["Verify with controls and re-measure; no guesswork edits"]
    I --> M
    K --> M
    L --> M
~~~

### Step 1 — Create an Observation Ticket Over the Same Window

Record exact **client source IP:port, destination IP:port, protocol, NAT node/zone, egress IP:port, timestamp, TLS/HTTP status**, and app errors. If DNS returns multiple A/AAAA records, record the actual IP per flow rather than just the FQDN.

### Step 2 — Collect Both Metric Series Concurrently

- **Connection rate**: app connect attempts/s, conntrack new/s, established/s, retries/s on the same cadence.
- **Capacity/occupancy**: count/max, port utilization by egress-target, port allocation failures, drops, and timeout lifetimes.

Use short **1–10 second buckets** if supported, plus 1-minute and hourly rollups. Convert cumulative counters into **deltas/rates**; label charts with exact sources and definitions. Never infer p99 from a handful of samples.

### Step 3 — Gather Failure Evidence at Boundaries

For at least one failing attempt with a request ID/timestamp:

- Client: any `connect()` error? Was SYN emitted?
- NAT LAN: did the original tuple arrive?
- NAT state/counters: was a mapping/translation created, or an allocation failure?
- NAT WAN: did the mapped SYN exit?
- Destination: did SYN arrive? Any SYN-ACK or reject? Which return path?

Failures that never start due to **local `EADDRNOTAVAIL`** vs. connections reaching NAT and hitting **egress allocation failure** demand entirely different fixes.

### Step 4 — Try a Low-Risk Mitigation Before Buying Capacity

If logs point to app-driven churn, curb new opens via **reuse/pooling, jittered backoff, and circuit breakers** where appropriate, tested in lab/canary while keeping retries idempotent. If conntrack is truly saturating, verify sources and memory/CPU headroom before raising limits. If port allocations fail on a hot target, consider adding egress IPs/quotas and distributing flows while checking partner allowlists.

Every change needs a **rollback plan and before/after measurements**. "Timeouts stopped after bumping `conntrack_max`" does not prove capacity was the durable root cause if a retry storm persists.

## 16. Common Wrong Conclusions

| Hasty Conclusion | Why Insufficiently Grounded | Extra Measurement Needed |
| --- | --- | --- |
| "`nf_conntrack_count` 90,000 means 90,000 ports used up." | Count is total tracked entries, not unique mapped ports | Translation snapshot per egress/dest |
| "One NAT IP holds exactly 65,535 connections." | Quotas, port pools, endpoint reuse, and vendor policies vary | Effective budget & NAT metrics |
| "SYN/s = connections/s." | SYN retransmits double-count | Unique attempts / `NEW` events |
| "Flat count means no new connections." | Creations and expirations can balance out | Event/counter deltas |
| "High host `TIME_WAIT` proves NAT is out of ports." | Host `TIME_WAIT` differs from NAT mappings | Local bind errors and translated ports |
| "Raising `nf_conntrack_max` fixes SNAT port exhaustion." | Table quota differs from port allocator | Allocation failures vs. `insert_failed` |
| "Raising `ip_local_port_range` on pods fixes cloud NAT." | Local source pool differs from SNAT gateway | Egress quotas / port allocations |
| "Seeing many connections means cut all timeouts." | Short timeouts kill live flows and raise retries | Lifetimes, app idleness, flow drops |
| "Cluster-wide NAT average is enough." | One egress IP/target can saturate while total stays low | Per-egress/per-target peaks |
| "Counting unique ports all day gives occupancy." | Ports recycle over time | Point-in-time active snapshots |
| "All conntrack entries are established TCP." | Includes UDP/unreplied/half-open and other protocols | Protocol/state breakdown |
| "NAT translated SYN so NAT has no more bugs." | Return mapping, return path, or lifecycle can still fail | Bidirectional captures, state, and logs |
| "HTTP requests/s equals TCP connect rate." | Keep-alive, HTTP/2 multiplexing, gRPC reuse | Socket/conntrack new rate |
| "UDP/QUIC shares TCP `TIME_WAIT` behavior." | UDP state obeys separate rules | NAT UDP timeouts / QUIC logs |
| "No conntrack event means flow doesn't exist." | Event drops, offload, or another namespace can hide it | Counter/pcap/telemetry cross-check |
| "Zero timeouts for 5 seconds after fix means done." | Load moved off peak or state hasn't rebuilt yet | Compare peak windows and failover |

## 17. Exercises with Guided Solutions

### Exercise 1 — Calculating Rate from Counters

~~~text
10:20:00  tracked_new_total = 1,250,000
10:20:30  tracked_new_total = 1,265,600
10:21:00  tracked_new_total = 1,280,000
~~~

**Task:** calculate rates for the two 30-second windows and the 1-minute average; state one limitation of the result.

**Hint:** window 1: \(15\,600/30=520\) flows/s; window 2: \(14\,400/30=480\) flows/s; 1-minute average \(30\,000/60=500\) flows/s. Valid strictly for **`tracked_new_total`'s exact definition and counter scope**; does not imply 500 HTTP requests/s or 500 established TCP/s.

### Exercise 2 — Little's Law Under Increased Retries

An app group creates 300 new flows/s with an average 100 s lifetime. During faults, it generates 900 new flows/s while lifetime stays near 100 s if sustained.

**Task:** estimate steady-state average occupancy in each case; note what changes if the burst lasts only a few seconds.

**Hint:** **30,000** and **90,000** entries respectively under steady state. A brief burst does not jump immediately to 90,000; model creations/expirations over time plus pre-existing state.

### Exercise 3 — Why Not Sum Ports Across Two Destinations?

~~~text
Egress 198.51.100.20 TCP:
203.0.113.30:443 -> 40,000 mapped ports
203.0.113.40:443 -> 30,000 mapped ports
~~~

**Question:** can you conclude "70,000 ports are busy, exceeding one IP's limit"?

**Hint:** no; distinct destination groups can allow mapped source port reuse under the 5-tuple. Verify actual NAT allocation policy and quotas; if the device enforces a shared port-block quota, measure **block usage** via provider metrics rather than blindly summing the two numbers.

### Exercise 4 — Conntrack Table Full or Port Mapping Exhausted?

~~~text
nf_conntrack_count = 150,000
nf_conntrack_max = 500,000
insert_failed delta=0
NAT mapped-port utilization for egress X -> target Y = 99%
NAT allocation failure delta=800/60s
Only target Y experiences new connection failure.
~~~

**Question:** which hypothesis is stronger?

**Hint:** **mapped-port allocation pressure on egress-target** is much stronger than table full. Check real quotas, port blocks/allocator, retry/churn, lifetime, and NAT logs—do not reflexively increase `nf_conntrack_max`.

### Exercise 5 — Client Local Ports or NAT?

~~~text
Client connect(): EADDRNOTAVAIL
No SYN observed leaving client for failing attempts
NAT port utilization: 40%
NAT allocation failures: 0
Client repeatedly opens new sockets to the same destination
~~~

**Question:** what should you measure next?

**Hint:** check client source IP/port binds, ephemeral port range, `TIME_WAIT`/`ESTABLISHED`, connection pooling, and process errors. Current NAT metrics do not indicate exhaustion; do not expand SNAT capacity before verifying local errors.

### Exercise 6 — SYN Retransmissions Distorting CPS

~~~text
Packet capture: 10,000 SYN packets/10s
Unique tracked NEW flows: 2,000/10s
Most SYNs repeat same 5-tuple and sequence after timeout
TCP handshake completion: 1,200/10s
~~~

**Question:** what do these three measurements tell you?

**Hint:** SYN packet rate **1,000 packets/s** does not equal new flow rate **200 flows/s**, and established rate in that measurement is **120 connections/s**. Retransmissions/return-path loss may be the issue; verify scope and counter fidelity before altering NAT port quotas.

### Exercise 7 — Analyzing Port Budget and Bursts

A NAT device has a verified effective budget of **50,000 mapped ports** for one egress-target per vendor docs. Normal new flow rate is 450/s with 75 s average retention; sustained peak is 750/s with similar lifetime.

**Question:** estimate occupancy, headroom, and risk.

**Hint:** normal **33,750** (~67.5%), headroom **16,250**. If sustained peak reaches steady state: **56,250** (~112.5% of budget), risking mapping failures. Still verify peak active mappings, quotas, failures, and spread across multiple egress IPs rather than predicting exact drop counts from the model.

### Exercise 8 — Designing an Investigation Plan for a Production NAT Gateway

Ticket: "From 17:00–17:10, customer API occasionally timed out. There are 120,000 conntrack entries; we don't know NAT port counts or flows/s."

**Task:** propose a safe plan with at least six steps without modifying the system before measuring.

**Suggested solution:**

1. Record timestamps/timezone, client group, DNS hostname, actual destination IP:port, protocol, and TCP/TLS/HTTP symptoms.
2. Identify NAT node/zone, egress IPs, routes, and available capture/flow-log points.
3. Collect count/max and insert/drop/failure counter deltas over 1–10 second buckets in that window.
4. Measure new tracked-flow rate, app connect attempts, retries, established success, and connection reuse.
5. Collect mapped-port distribution by egress IP/destination IP:port/protocol, peaks/hotspots, and real quotas.
6. Pick a timestamped failing flow, trace pre/post-NAT SYN and SYN-ACK/return path, and match client errors to NAT failure logs.
7. Formulate at least two competing hypotheses (table pressure, port allocation, local ephemeral, or server/return path) with falsifying tests.
8. Propose pooling/backoff/port capacity/timeout changes only after proving cause with a rollback plan; re-measure under matching load.

## 18. Investigation and Change-Proposal Form Template

~~~text
Incident ID, symptom, user impact, SLA:
Start/end time, timezone, and sampling window:
Client source, pod/VM, network namespace, VPN/VPC/subnet:
Dest hostname, DNS A/AAAA, actual IP:port, protocol:
Original 5-tuple, NAT node/zone/VRF/interface:
Egress IP:mapped source port, translated destination:
App connect attempts/s, failures/s, retries/s:
Tracked flow NEW/s, established/s, SYN packets/s:
Conntrack count/max per node and timestamp:
Conntrack insert/insert_failed/drop/early_drop deltas:
NAT allocator: available ports, allocated ports/blocks, failures:
Port utilization grouped by egress/protocol/destination IP:port:
Top hot targets and source workloads, time-bucketed histogram:
Conntrack entry lifetime, state/protocol mix, and timeouts:
Client socket state, local ephemeral range, bind/connect errors:
Packets before NAT, after NAT, server/return path:
TCP SYN/SYN-ACK, TLS errors, HTTP status, gRPC status:
Cloud/firewall vendor quotas/metrics and unit definitions:
Peak levels, failover conditions, required headroom:
Verified observations, sample counts, metric sources:
Primary hypothesis and supporting evidence:
Competing hypotheses, missing data:
Selected mitigation, expected impact, and security risks:
Approved change scope, rollback, and owner:
Before/after measurements under identical load and window:
Root-cause conclusion with confidence level and follow-up monitoring:
~~~

The figure "120,000 conntrack entries" **is not a root-cause conclusion**. A report citing only that number without `count/max`, new flows/s, allocation failures, mapped-port distribution, and packet paths lacks the foundation to recommend adding capacity.

## 19. Things to Remember Before Touching Configuration

- **New connection rate**, **concurrent conntrack entries**, **mapped source port occupancy**, and **TCP socket states** are distinct measurements. Never substitute one for another.
- Conntrack tracks **many traffic types** and may not perform NAT. `nf_conntrack_count/max` describes the **tracking table**, not remaining SNAT ports.
- To analyze mapped-port pressure, group by **egress IP × protocol × destination IP:port × timestamp**, respecting platform quotas/port blocks and 5-tuple reuse rules.
- New-flow/s must come from **well-defined event/counter deltas**. Counting raw SYNs without removing retransmissions inflates new attempt rates.
- **Client `TIME_WAIT`**, **cloud NAT allocated ports**, **conntrack `insert_failed`**, and **HTTP requests/s** have no one-to-one relationship. Correlate logs/counters from the exact device with pre/post-NAT packet captures.
- Use \(N \approx \lambda W\) to **estimate demand**, while always verifying actual peaks, lifetimes, bursts, failover, and active mappings. Never rely on daily averages to size peaks.
- If port exhaustion stems from opening too many connections, **connection reuse/pooling and retry backoff** are usually worth trying safely before merely buying more quota. If the table is genuinely full, inspect entry-creation sources and memory/CPU limits. If SYN already exited NAT, inspect the return path and server.
- **Never change `conntrack_max`, TCP/UDP timeouts, ephemeral ranges, NAT pools, or firewall rules by guesswork.** Every proposal requires evidence, change authorization, impact assessment, and before/after measurements.

**Final rule:** before asking "should we add NAT ports or raise the conntrack limit?", answer **how many new flows are genuinely created per second, how long each flow holds state, which ports are busy for which egress-target, whether matching allocation/table failures occurred, and at which boundary failing packets stopped**. Without that evidence, the next step is **to measure**, not **to tune**.
