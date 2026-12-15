# Analyzing Flows to Build a Communication Graph

## 1. What Questions Does a Communication Graph Solve?

In **network forensics**, a common question is: *which device communicated with which device, when, over which protocol, and with how much traffic?* Answering this helps scope involved assets, reconstruct event sequences, detect cross-segment connections, and identify which evidence warrants deeper inspection.

A **flow** is a summary record of observed traffic. Depending on the technology, it describes packets sharing attributes such as source and destination IP addresses, protocol, ports, timestamps, packet counts, byte counts, TCP state, or firewall action. A record may represent **unidirectional** or **bidirectional** traffic, and multiple records may belong to the same session when split across time by an exporter. Flows primarily contain **metadata** and do not reveal full application content.

A **communication graph** uses **nodes (vertices)** to represent entities and **directed edges** to represent traffic between entities within a time interval. Converting flows into a graph highlights connection clusters that individual log lines obscure—for instance, a single host sequentially connecting to multiple TCP/445 targets, multiple devices calling a new server, or an unusual surge in outbound Internet flows.

This lesson belongs to the **SECURITY_NETWORK_SECURITY** module, connecting traffic analysis with network segmentation, firewalls, VPNs, IDS/IPS, DNS, and cloud infrastructure. The goal of the graph is to produce a **verifiable communication map** that supports intrusion monitoring and investigation. A single edge on a graph does not by itself prove an attack.

After completing this lesson, learners will be able to:

- Read and distinguish NetFlow/IPFIX, sFlow, Zeek, and cloud flow logs.
- Normalize data and address distortions caused by time, NAT, sampling, and multiple collection points.
- Choose node types, edges, weights, and time windows suited to the investigative question.
- Build a directed graph from sample flows using Python and export Graphviz DOT.
- Analyze fan-out, new destinations, cross-security-zone edges, and changes over time.
- Formulate hypotheses from a graph, seek corroborating evidence, and report conclusion limits.

## 2. Flow Sources Available for Use

| Source | Characteristics | Analytical Notes |
| --- | --- | --- |
| **NetFlow** | Exporters on routers/switches/network appliances emit aggregated flow records | Version and configuration determine available fields; cache timeouts can split one connection into multiple records |
| **IPFIX** | Transmits records using information elements and templates | Record template, exporter, observation domain, and counter semantics; extended fields may vary |
| **sFlow** | Packet sampling paired with interface counters | Usually does not capture all sessions; absence of observation does not mean absence of communication |
| **Zeek conn.log** | Connection summary, orig/resp direction, state, duration, bytes, and packets | Must understand Zeek's orig/resp fields and byte semantics before comparing with other exporters |
| **Cloud flow logs** | Traffic statistics on cloud network resources | Aggregation intervals, dropped data, actions, and collection points vary by platform |
| **Firewall, VPN, and proxy logs** | May provide rules, actions, NAT, users, sessions, and applications | Supplementary corroboration sources; do not necessarily share the exact semantics of raw flows |

For example, Zeek's **orig_bytes** and **resp_bytes** fields do not automatically correspond directly to two byte counters from NetFlow. Understand the units, direction, and byte scope of **each source** before summing metrics or scaling edge thickness.

Typically, flows cannot independently answer: what file content was transferred, who physically operated the device, whether data was sensitive, or whether an HTTPS request succeeded at the business level. Answering those requires lawfully collected PCAPs, proxy/DNS logs, authentication logs, EDR, asset management systems, and application logs.

### 2.1. Recommended Normalized Schema

| Field | Purpose |
| --- | --- |
| **start_time**, **end_time** | Determine timestamps and activity intervals; convert to UTC when aggregating multiple sources |
| **src_ip**, **dst_ip** | Two traffic endpoints at the observation point; not necessarily final device identities |
| **src_port**, **dst_port**, **protocol** | Distinguish services/protocols and identify TCP/UDP flows |
| **bytes**, **packets** | Edge weights; must document direction and counting definitions |
| **tcp_flags**, **conn_state** | Connection establishment or teardown indicators where supported by the source |
| **exporter_id**, **observation_point** | Trace measurement point and handle duplicate observed records |
| **sampling_rate**, **record_type** | Identify sampled data, completeness level, and record type |
| **ingress_if**, **egress_if**, **action** | Assist in determining path/policy if collected |
| **asset_id**, **src_zone**, **dst_zone** | Enrichment from CMDB, DHCP, and asset inventory |
| **source_record_id**, **case_id** | Link edges back to raw evidence and the investigative case |

If the protocol is ICMP or another protocol without TCP/UDP ports, use the appropriate fields (such as ICMP type/code); do not invent synthetic ports and treat them like TCP.

### 2.2. Understanding Record Direction Properly

For **unidirectional flows**, the source → destination arrow reflects traffic direction at the collection point. For bidirectional records, clearly identify the *originator* and *responder*; do not assume two separate records exist. Response-direction byte counts should not be blindly added to the outbound direction if the investigative goal is to identify traffic originators.

**Being the source in a flow does not equal being an attacker.** DNS resolvers, update servers, monitoring agents, or backend applications routinely initiate connections to many legitimate services. Conversely, a compromised system may appear on the destination side if controlled externally.

## 3. Process from Records to Graph

~~~mermaid
flowchart LR
    A["Collect NetFlow / IPFIX / sFlow / Zeek / Cloud"] --> B["Preserve raw data"]
    B --> C["Normalize fields and time"]
    C --> D["Flag gaps, sampling, duplicates"]
    D --> E["Enrich NAT, DHCP, DNS, assets, zones"]
    E --> F["Select nodes, edges, time, weights"]
    F --> G["Aggregate communication graph"]
    G --> H["Compare baseline, find notable changes"]
    H --> I["Verify with logs, PCAP, EDR, and policy"]
~~~

### Step 1 — Choose the Investigative Question

An IP → IP graph fits when you want to see which destinations a workstation contacted. A **zone → zone** graph is useful for spotting cross-segment flows; a **service → service** graph suits understanding application dependencies. To reconstruct lateral movement sequences, retain timestamped edges or split into multiple small-window graphs.

Do not pick a graph type just because it is easy to draw. Define upfront **what nodes are, what edges represent, which timeframe, which sources, and how weights are calculated**. For heterogeneous sources, build an explicit field mapping table.

### Step 2 — Preserve and Normalize

1. **Keep raw logs:** record source, collection time, export method, file ID, hash, and collector; create a separate derived copy for analysis.
2. **Unify time:** normalize timezones to UTC, check NTP, clock skew, export latency, and log gap windows. Retain both event time and collection time if available.
3. **Unify protocols and addresses:** handle IPv4/IPv6, protocol representations, ports, bytes, and packets; do not merge TCP/53 and UDP/53 merely because they share a port number.
4. **Deduplicate with justification:** a single packet may be seen by multiple exporters. Rely on observation point, interface, timing, counters, and record IDs. **Do not drop a flow simply due to a duplicate 5-tuple**: distinct connections can reuse the same address/port combination.
5. **Preserve uncertainty markers:** sampling, incomplete fields, unfinished sessions, unknown counters, and observation direction must be flagged.
6. **Enrich in time:** map IPs to devices, VLANs/zones, system owners, DHCP leases, NAT, and DNS history at **the time of the event**, avoiding erroneous backward inference from current state.

**NAT and collection points:** a single public IP can represent hundreds of devices, a load balancer can hide many backends, and a host can hold multiple addresses. Attributing a flow to a specific user or host requires correlating NAT translations, timestamps, ports, VPN/IdP logs, and inventory. Identity attributions must carry corresponding confidence levels.

**Sampling:** if data comes from sFlow, do not treat observed record counts or byte totals as complete figures. You may estimate using sampling parameters when methodologically sound, but must annotate error margins. Use sampled sources to pinpoint areas for deeper inspection, then verify with other sources before concluding.

## 4. Graph Design

We denote a directed graph over time window W as:

\[
G_W=(V_W,E_W),\qquad W=[t_0,t_1)
\]

Here, **V** is the set of nodes (IP, asset, service, or zone depending on analytical choice), and **E** is the set of edges derived from flows observed within W. If two nodes communicate over multiple services, retain separate edges or an edge structure partitioned by protocol/port.

For example, an aggregation key for an edge:

\[
e=(src,\ dst,\ protocol,\ dstPort,\ W)
\]

Common edge attributes:

\[
\begin{aligned}
records_e &= \operatorname{count}(flow\ records)\\
bytes_e &= \sum_{f \in e} bytes(f)\\
packets_e &= \sum_{f \in e} packets(f)\\
first_e &= \min_f(start(f)),\quad last_e=\max_f(end(f))
\end{aligned}
\]

**records_e is the count of flow records, not necessarily the count of TCP sessions.** An exporter may split one session into multiple records due to active timeouts. Summing bytes is only valid when sources use identical counting semantics and duplicates have been removed.

| Design Choice | Useful For | What to Avoid |
| --- | --- | --- |
| Directed A → B | Source–destination relationships and connection roles | Using an undirected graph and guessing the initiator |
| Edges by protocol/port | Distinguishing SMB, SSH, HTTPS, DNS | Merging all services into one edge and losing context |
| Byte or packet weight | Measuring traffic volume | Equating high volume with attacks; summing bytes with mismatched semantics |
| Record weight | Observing record intensity | Treating record count as successful connection count |
| 5–15 minute windows | Reconstructing short incident progression | Drawing conclusions from overly coarse windows |
| Day/week windows | Building baselines and long-term communication structure | Obscuring chronological ordering |
| Nodes by zone/VPC/VLAN | Checking segmentation policy | Equating an IP with a zone when assignments changed at incident time |

Flows spanning multiple windows can be **assigned to the starting window**, or kept as intervals and queried across intersecting windows. State the rule consistently; do not split bytes evenly across time without knowing actual traffic distribution.

## 5. Example: From Flows to Communication Graph

Suppose we collect normalized, deduplicated unidirectional records from a single observation point using consistent byte semantics. The 10.10.x.x IPs are private addresses and 198.51.100.42 is a documentation address. The investigation window is **09:00–09:15 on 2026-11-28, UTC+07**.

| Time | Source IP | Destination IP | Service | Observed Bytes |
| --- | --- | --- | --- | ---: |
| 09:00 | 10.10.10.21 | 10.10.20.11 | TCP/443 | 12.288 |
| 09:02 | 10.10.10.21 | 10.10.20.21 | TCP/443 | 102.400 |
| 09:04 | 10.10.10.21 | 10.10.30.11 | TCP/445 | 3.072 |
| 09:05 | 10.10.10.21 | 10.10.30.12 | TCP/445 | 4.096 |
| 09:07 | 10.10.10.21 | 10.10.30.13 | TCP/445 | 5.120 |
| 09:08 | 10.10.10.21 | 198.51.100.42 | TCP/443 | 83.886.080 |
| 09:09 | 10.10.20.21 | 10.10.30.21 | TCP/5432 | 2.097.152 |

Corresponding graph:

~~~mermaid
flowchart LR
    W["10.10.10.21 | Workstation"]
    IDP["10.10.20.11 | Auth Service"]
    APP["10.10.20.21 | Application"]
    DB["10.10.30.21 | Database"]
    H1["10.10.30.11"]
    H2["10.10.30.12"]
    H3["10.10.30.13"]
    EXT["198.51.100.42 | External"]
    W -->|"443"| IDP
    W -->|"443"| APP
    W -->|"445"| H1
    W -->|"445"| H2
    W -->|"445"| H3
    W -->|"443, 80 MiB"| EXT
    APP -->|"5432"| DB
~~~

Within this window, host 10.10.10.21 has **6 distinct destinations** (*out-degree = 6*), including **3 TCP/445 destinations**. It also generated a flow to an external address with roughly 80 MiB of observed bytes. That is a noteworthy signal if this host normally accesses only a few applications; it is **not yet enough to conclude network scanning, lateral movement, or data exfiltration**.

### 5.1. Standard-Library Python Example

The Python 3 snippet below takes illustrative CSV data and builds directed edges weighted by total bytes and record count. Each record is assigned to a 15-minute window based on its start time. Results are printed as a table and Graphviz DOT format for rendering with appropriate tools.

~~~python
import csv
from collections import defaultdict
from datetime import datetime, timezone
from io import StringIO

sample_csv = """start_time,src_ip,dst_ip,protocol,dst_port,bytes
2026-11-28T09:00:00+07:00,10.10.10.21,10.10.20.11,TCP,443,12288
2026-11-28T09:02:00+07:00,10.10.10.21,10.10.20.21,TCP,443,102400
2026-11-28T09:04:00+07:00,10.10.10.21,10.10.30.11,TCP,445,3072
2026-11-28T09:05:00+07:00,10.10.10.21,10.10.30.12,TCP,445,4096
2026-11-28T09:07:00+07:00,10.10.10.21,10.10.30.13,TCP,445,5120
2026-11-28T09:08:00+07:00,10.10.10.21,198.51.100.42,TCP,443,83886080
2026-11-28T09:09:00+07:00,10.10.20.21,10.10.30.21,TCP,5432,2097152
"""

def time_bucket(iso_value):
    dt = datetime.fromisoformat(iso_value)
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone information")
    dt = dt.astimezone(timezone.utc)
    return dt.replace(
        minute=(dt.minute // 15) * 15,
        second=0, microsecond=0
    ).isoformat()

edges = defaultdict(lambda: {"records": 0, "bytes": 0})
for row in csv.DictReader(StringIO(sample_csv)):
    byte_count = int(row["bytes"])
    port = int(row["dst_port"])
    if byte_count < 0 or not 0 <= port <= 65535:
        raise ValueError("Flow contains invalid data")
    edge = (
        time_bucket(row["start_time"]),
        row["src_ip"], row["dst_ip"],
        row["protocol"].upper(), port,
    )
    edges[edge]["records"] += 1
    edges[edge]["bytes"] += byte_count

for (window, src, dst, proto, port), metrics in sorted(edges.items()):
    print(f"{window} {src} -> {dst} {proto}/{port} "
          f"records={metrics['records']} bytes={metrics['bytes']}")

print("digraph communications {")
print('  graph [rankdir="LR"];')
for (window, src, dst, proto, port), metrics in sorted(edges.items()):
    label = (f"{proto}/{port}\\n"
             f"{metrics['records']} records, {metrics['bytes']} B")
    print(f'  "{src}" -> "{dst}" [label="{label}"];')
print("}")
~~~

This snippet illustrates aggregation and is **not a complete NetFlow/Zeek parser**. Production data requires IPv4/IPv6 validation, exporter identification, NAT handling, sampling, cross-window flows, portless records, and traceability from each edge back to original records. Graphviz DOT is a graph description format that can be rendered to images or queried using graph libraries/databases.

## 6. Graph Analysis for Network Forensics

### 6.1. Key Metrics

- **Out-degree(u)**: number of distinct destinations to which node u has outgoing edges, useful for seeing how broadly a host communicates.
- **In-degree(u)**: number of distinct sources with edges pointing to u, useful for spotting servers or services with many clients.
- **Fan-out by port/protocol**: number of destinations a source accesses over a specific service, e.g., TCP/445, TCP/22, or UDP/53.
- **Edge weight**: total bytes/packets or record count per agreed definition.
- **New peers**: destinations unseen relative to the baseline for the same host/role and comparable time window.
- **Cross-zone edges**: traffic across segments; must be compared against approved flow lists.
- **Community/connected component**: groups of interconnected nodes; helpful for spotting service clusters or structural shifts.
- **Betweenness**: intermediary position in the *communication graph*, which **does not prove the node forwarded packets** if edges only represent sessions between hosts.

Metrics depend on how the graph is built. A DNS resolver or proxy having high degree is normal for its function, whereas a user workstation suddenly connecting to multiple admin hosts may warrant review. Baselines should compare **device type, business hours, day of week, batch jobs, backup schedules, and deployment windows**.

### 6.2. Patterns and Hypotheses

| Pattern on Graph | Hypothesis to Test | Verification Sources |
| --- | --- | --- |
| One host connects to many new targets over TCP/445/22 | Administrative task, host discovery, or lateral movement | EDR, SMB/SSH logs, firewall, approved task list |
| Multiple hosts connect to a single new external IP | C2, update service, or new API | Historical DNS, proxy, TLS metadata, vendor catalog |
| Edge to same destination appears very regularly | Health check, sync, or beacon | Time series, task schedules, endpoint and app logs |
| Sudden spike in egress bytes | Backup, update, or potential data leakage | DLP/proxy, audit logs, backup schedule, service owner |
| Edge between two blocked zones | Misconfigured policy, sensor placed before firewall, or segmentation breach | Firewall action, routes/ACLs, NAT, measurement diagram |
| Sharp rise in a host's in-degree | New service, load spike, or scanning | Server logs, rollout actions, TCP states, metrics |

Do not infer intent from a single port or byte count. A flow with only SYN and no response may be a failed connection attempt, or asymmetric routing may hide the return packets from the sensor. Check topology, observation point, and supplementary sources.

### 6.3. Preserving Chronological Order

Merging an entire day into one graph makes two connections 12 hours apart look simultaneous. To reconstruct an incident:

1. Define start time, end time, and clock uncertainty for the event.
2. Build sequential graphs over 5- or 15-minute windows.
3. Compare edges **newly appearing**, disappearing, increasing in weight, or crossing zones.
4. Trace communication paths in timestamp order; avoid causal inference if sequencing is inconsistent.
5. Correlate login times, privilege changes, IDS alerts, DNS requests, firewall policies, and EDR events.

Always retain the ability to drill down from an aggregated edge to **individual raw records**, because the graph is an investigative navigation aid, not a replacement for detailed evidence.

## 7. Illustrative Investigative Case

**Scenario:** The SOC receives an alert that endpoint 10.10.10.21 shows activity deviating from its baseline. The team must evaluate communications during 09:00–09:15 and determine which systems require follow-up review.

**Step 1 — Lock Scope:** Define timestamps, timezone, collection point, and flow type; inventory missing or sampled logs. Preserve raw data, recording hashes and source metadata.

**Step 2 — Assign Identity:** Query DHCP/asset inventory and VPN/NAT history to determine which device held 10.10.10.21 at incident time. Never treat an IP address as a user identity.

**Step 3 — Build Graph:** From the example, the host has 6 peers, including 3 over TCP/445, followed by communication to an external IP with a relatively large observed byte volume.

**Step 4 — Formulate Hypotheses:** (A) the host ran a legitimate administrative/backup task; (B) the host was leveraged for lateral connections and outbound data transfer. Evidence is not yet sufficient to choose one over the other.

**Step 5 — Verify:** Check EDR for the process opening the connections; cross-check SMB/server logs and login evidence, DNS/proxy logs for the external IP, backup job schedules, and firewall rules. Inspect TLS/app logs if lawfully available. Do not label this "data theft" solely because TCP/443 carried 80 MiB.

**Step 6 — Act and Document:** If legitimate, update baselines and record supporting evidence. If strong compromise indicators emerge, transition to incident response, isolate within approved scope, and preserve traces. Clearly distinguish confirmed findings from unexplained gaps.

Sample report output:

~~~text
Case ID: NF-2026-EXAMPLE
Timeframe: 2026-11-28 09:00–09:15 +07:00
Sources: flow exporter A, collector B, EDR, firewall (raw record IDs)
Focal node: 10.10.10.21 (timestamped asset mapping)
Observations: three TCP/445 targets; 80 MiB to 198.51.100.42
Baseline: pending verification per device group
Hypotheses: legitimate job or behavior requiring investigation
Next verification: EDR, SMB, DNS/proxy, IdP/VPN, job schedules
Limitations: flows do not prove data content or intent
Status: under verification
~~~

## 8. Data Quality and Conclusion Limits

| Issue | Potential Distortion | Mitigation |
| --- | --- | --- |
| Cache timeout / split records | Counting one session as multiple fake connections | Distinguish records from sessions; inspect timing/5-tuple/TCP |
| Multiple collection points for same flow | Double-counting bytes/edges | Track observation points and deduplication method |
| Sampling, missing logs | Missing edges and skewed weights | Flag data quality, correlate with higher-detail sources |
| NAT, proxy, VPN, load balancer | Unable to identify original host or client | Check NAT translations, IdP, inventory, time-bounded session logs |
| Dynamic or reused IPs | Graph attributes wrong asset | Check DHCP lease and IP change history |
| Skewed clocks, wrong timezone | Inverted event ordering | Convert to UTC and document timestamp uncertainty |
| Asymmetric paths | Missing return direction | Check topology, exporters, and additional observation points |
| Port-based app inference | Confusing HTTPS/DNS with specific software | Verify via DNS, proxy, app logs, or TLS metadata |
| Allowed flows only | Blocked attempts invisible | Add firewall deny logs and security events |
| Early aggregation by subnet/day | Loss of identities and event sequences | Retain record-level data; build multi-granularity graphs |

**Evidence preservation:** Flows, graphs, and reports may contain internal addresses, connection structures, and personal data. Keep hashed originals, processing history, restricted access controls, appropriate retention, and edge-to-record traceability. When errors or data gaps exist, state them explicitly rather than presenting the graph as a complete picture of all network exchanges.

## 9. Reusable Playbook

~~~text
INPUT:
  Investigation window, focal IP/asset/zone, flow sources, and baseline
  Exporter details, sampling, NAT, DHCP, segmentation policy

1. Collect and preserve raw data; record provenance.
2. Normalize fields, time, direction, and counters.
3. Check duplicates, gaps, sampling, and confidence level.
4. Select nodes/edges, window, and weighting method.
5. Build graph; maintain traceability back to each flow.
6. Compute degree, per-port fan-out, new peers, and cross-zone edges.
7. Compare against baseline suited to role and schedule.
8. Investigate notable edges via firewall, DNS, EDR, PCAP,
   authentication logs, and service owner docs.
9. Separate observed facts, hypotheses, and verified conclusions.
10. Store graph, evidence, limitations, and handling decisions.

OUTPUT:
  Well-defined communication graph; prioritized edge list
  and verifiable, traceable findings report.
~~~

## 10. Self-Check Questions

1. Why might a DNS resolver have a high out-degree without indicating scanning?
2. An exporter logs two records with the same 5-tuple a few minutes apart. Why can't we conclude they are two independent TCP sessions?
3. If the external IP is a NAT gateway, which data sources are needed to identify the originating host?
4. How do you verify whether an edge from a user VLAN to a database VLAN truly violated policy?
5. The graph shows 80 MiB going out to the Internet. From flows alone, what can we **not yet** conclude?
6. Why should a graph be split into multiple windows when investigating potential lateral movement?

**Hints:** (1) DNS role requires contacting many targets; compare against baseline. (2) Exporters may split sessions due to timeouts. (3) NAT translations, timestamped session/VPN/IdP logs, and asset inventory. (4) Check collection point, routes, ACLs, firewall actions, and approved rules. (5) Content, data classification, intent, or operator identity remain unknown. (6) Event ordering must be preserved to spot new connections and verify behavioral sequences.

**Remember:** A communication graph is only trustworthy when nodes, edges, timeframes, weights, source quality, and evidence traceability are clearly defined. Graph analysis helps **prioritize investigative questions**; compromise conclusions must rest on corroborated evidence from multiple sources and operational context.
