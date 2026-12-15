# Simulating Command and Control

## 1. Lesson Objectives

Within the **Red Teaming and Network Attack Simulation** chapter, **command and control (C2)** simulation helps organizations test their ability to detect and respond when a device exhibits signs of communicating with external control infrastructure. For the **SECURITY_NETWORK_SECURITY** module, this exercise connects defensive layers: network segmentation, firewalls and egress controls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, cloud, traffic analysis, and intrusion monitoring.

**C2** is an actor's capability to maintain a communication channel with a compromised system or account to exchange signals, receive instructions, or report status. In security testing, C2 simulation evaluates whether defenders recognize and properly handle **C2-like indicators**.

This lesson uses the following sources for safe hands-on practice:

- **Synthetic telemetry:** DNS query logs, firewall/proxy logs, NetFlow, endpoint events, and PCAPs built for the lab.
- **Mock collector in an isolated network:** logs only health checks or static event codes without transmitting executable commands.
- **Coordinator-issued injects:** simulate "tasking" replies and evolving conditions for players to make decisions.
- **Defensive control systems:** firewall policies, DNS, SIEM, NDR/IDS/IPS, and EDR within authorized scope.

There is no need to build malware, remote-control mechanisms, persistence, evasion, or real data-exfiltration channels to verify the objectives of this lesson. Risky behaviors are replaced by clearly labeled simulated evidence.

### 1.1. Learning Outcomes

Upon completion, learners can:

1. Distinguish **C2**, beacons, tasking, staging, exfiltration, and legitimate telemetry based on **observable evidence**.
2. Plan an exercise with explicit scope, rules of engagement (ROE), objectives, and approvals.
3. Design a structured simulated C2 scenario with timelines, unexpected injects, and evaluation criteria.
4. Analyze DNS, HTTP(S), TLS, flow metadata, firewall, proxy, VPN, NDR/IDS, and EDR signals to identify anomalous communication behavior.
5. Compute and interpret metrics such as inter-arrival intervals, contact counts, timing entropy, bytes in/out, and destination rarity while avoiding unsubstantiated claims.
6. Build triage, verification, and containment playbooks and measure detection/response latency.
7. Write purple-team reports with evidence IDs, findings, observability gaps, recommendations, and retest plans.

## 2. Understanding C2 from a Network Defense Perspective

A suspicious communication session may span multiple stages, yet **not every Internet-bound session is C2**.

| Concept | Meaning | Data Visible to Defenders |
|---|---|---|
| Initial contact | Device contacts a destination for the first time | DNS first-seen, TCP/UDP session, process network event |
| Beacon/check-in | Device sends small periodic or event-driven signals | Connection timestamps, packet/flow sizes, DNS/HTTP logs |
| Tasking | Controller returns an instruction or data to the device | Proxy/app responses if inspectable; in lab, uses injects |
| Status/result | Device reports status after receiving instructions | Post-response flows or telemetry; lab sends benign markers only |
| Reconnect/failover | Device retries contact after errors or switches destinations | Multiple new connections, DNS resolution, TLS/timeout errors |
| Exfiltration | Data leaves authorized boundaries | Requires content and data-source evidence; `bytes_out` alone is insufficient |

From a network perspective, defenders usually observe **metadata** better than content. With HTTPS/DoH/DoT, domains, URLs, payloads, or headers may be invisible at sensors depending on capture placement and encryption scheme. Repeated small TLS connections do not by themselves prove control commands exist.

### 2.1. How Does C2 Relate to the Module's Defensive Layers?

- **Segmentation and NAC:** where can a USER, IoT, or GUEST device reach, and is the asset on the right VLAN/SSID?
- **Firewall egress:** can hosts connect directly to the Internet or are they forced through managed proxies/resolvers?
- **DNS:** which zones and resolvers does the device query, and is it using direct DNS outside policy?
- **IDS/IPS/NDR:** does the system correlate session sequences, domain behavior, and endpoint indicators?
- **VPN:** which pool, routes, policies, and identities are remote users/devices using?
- **Cloud:** which NAT gateways, VPC/VNet firewalls, security groups, or private endpoints do workloads traverse?
- **Endpoint:** do processes, users, background tasks, and authorized service lists explain the connection?
- **Identity/AAA:** which accounts have rights to modify policies, grant exceptions, and read investigation logs?

C2 testing provides value when measuring the **combined effect of layers**, rather than turning on one IDS signature and declaring "detected."

## 3. Distinguishing Communication Patterns and False Positives

### 3.1. Behavioral Patterns to Understand

**Periodic beacons:** intervals between connections are relatively uniform. Software updaters, health checks, sync jobs, and monitoring agents share this trait.

**Event-driven beacons:** hosts connect upon login, network change, or specific triggers. Periodicity-based detectors alone cannot cover all cases.

**Relatively short and small signals:** often seen as tiny requests/responses, yet legitimate apps also emit heartbeats; conversely, some C2 sessions carry larger payloads.

**DNS or destination shifts:** multiple IPs or hostnames over a timeframe may come from CDNs, failover, cloud services, or unauthorized setups.

**Proxied and TLS channels:** many devices share one proxy, making the source IP at the firewall just the proxy. Pinpointing the endpoint requires proxy logs or additional identifying metadata.

### 3.2. Do Not Equate Beacons with C2

| Phenomenon | C2-Like Indicator | Verification to Rule Out |
|---|---|---|
| EDR/monitoring agent | Periodic small connections | Vendor, destination allowlist, process signature, policy |
| Time sync / NTP | Regular cadence, low volume | UDP/123 protocol, approved time servers |
| Update agent | Scheduled cloud connections | Update schedule, URL/domain, binary, and asset owner |
| API polling | Repeated HTTPS requests to one target | Job scheduler, service account, app runbook |
| DNS resolver retries | Bursts of repeated connections/queries | Resolver health, timeouts, RCODEs, and retry logic |
| VPN connectivity checks | Heartbeats and reconnects while roaming | VPN sessions, WLAN controller, tunnel events |
| Suspicious C2 | Can mimic all of the above | Requires further evidence on process, intent, and real data/logs |

The goal of an exercise is improving **true-vs-false discrimination**. Never award high marks simply for blocking every periodic session if doing so breaks live operations.

## 4. Rules of Engagement (ROE) and Simulation Boundaries

A safe red-team/purple-team exercise requires an authorization profile before running.

| ROE Component | Illustrative Requirement |
|---|---|
| Objective | Verify C2-like signal detection, triage workflow, and containment |
| Assets | Designated lab VMs, subnets, DNS zones, and collectors |
| Methods | Telemetry replay, synthetic logs, single smoke-test connection to internal mock collector |
| Data | Static tokens, EXERCISE labels, and synthetic data only; never real documents |
| Prohibited actions | Remote machine control, persistence, credential harvesting, malicious payloads, sending real data |
| Stakeholders | Exercise Controller, Red/Purple Lead, SOC, NOC, Endpoint Owner, Service Owner, Evaluator |
| Timeframe | Kickoff, per-inject timing, completion milestone, debrief window |
| Stop conditions | Out-of-scope impact, real incident detected, wrong route/target, loss of test control |
| Rollback | Remove exact temporary test rules, shut down mock collector, restore snapshots, verify services |

All accounts, tickets, log markers, and notices must carry the **[EXERCISE]** prefix. Establish an unambiguous stop command, such as **EXERCISE STOP**, and keep real incident channels separate from exercise channels.

**Scope recommendation:** run tabletop or log-replay drills first; generate live lab traffic only after the network team verifies sources, destinations, routes, and rollback readiness. Never broadcast traffic or use out-of-scope Internet targets.

## 5. Choosing How to Simulate C2

| Format | Exercise Approach | Verifies | Does Not Verify |
|---|---|---|---|
| Tabletop | Facilitator issues scenario cards with logs and team responses | Roles, decisions, triage, communication, escalation | Actual packet paths or real sensor detections |
| Telemetry replay | Feed synthetic logs/PCAPs into lab SIEM/NDR or analyze offline | Parsers, correlation rules, analyst workflows | Live firewall blocking on active connections |
| Mock network contact | Lab client makes one benign test connection to internal collector | Routes, NAT, policies, proxy/firewall logs, health checks | Real C2, task execution, persistence, exfiltration |
| End-to-end purple team | Combines replay, scoped test traffic, and injects | End-to-end detection → triage → containment → recovery | Coverage of every technique in production |

Never mix result labels across formats. For example, if a SIEM ingests replayed logs and alerts, that is **detector PASS on replayed data**, not proof that production firewalls block real traffic.

### 5.1. Purpose of the Mock Collector

A mock collector is an internal HTTP(S) service that returns static responses or logs test IDs. It **issues no commands**, **accepts no file contents**, **executes no code**, and **manages no agents**.

When simulating tasking, the controller can issue an inject:

> [EXERCISE] Collector returned code TASK-PLACEHOLDER-02; players must identify the communication source, risk level, and containment actions.

Here, "task" is an **exercise prompt for defenders**, not an instruction sent for a workstation to execute.

## 6. Isolated Lab Architecture

Addresses in examples are private documentation addresses. Hostnames ending in **.example** are for illustration and mapped strictly in lab DNS/hosts. Never seek or point to a real C2 service.

| Zone / Asset | Lab Value | Role |
|---|---|---|
| USER-LAB | 10.77.10.0/24 | Simulated user network |
| Client-LAB-25 | 10.77.10.25 | Device initiating lab connections or replay source |
| INTERNAL-DNS | 10.77.0.53 | Lab resolver |
| MOCK-COLLECTOR | 10.77.50.20:8443 | Static HTTP(S) endpoint logging test markers |
| Firewall-LAB | Gateway between USER-LAB and COLLECTOR | Egress policy and NAT/session logs |
| ANALYTICS | 10.77.60.10 | Isolated SIEM/NDR/log collector |
| EDR-LAB | Simulated agent/log export | Process and network event correlation |
| Lab domain | c2-exercise.lab.example | Hostname managed by lab DNS |

~~~mermaid
flowchart LR
    C["Client-LAB-25<br/>10.77.10.25"] --> SW["USER-LAB / switch"]
    SW --> FW["Firewall-LAB<br/>rule + session logs"]
    SW --> DNS["Lab DNS<br/>10.77.0.53"]
    FW --> COL["Mock collector<br/>10.77.50.20:8443"]
    DNS -. "query log" .-> SOC["SOC / SIEM<br/>10.77.60.10"]
    FW -. "flow + policy log" .-> SOC
    C -. "endpoint log" .-> SOC
    COL -. "application test log" .-> SOC
~~~

This lab uses **fixed routes**; there is no route from the collector to production or the real Internet. Firewalls must allow the exact test flow (or block intentionally per inject) while denying all out-of-scope destinations.

### 6.1. Flows Under Test

| Source | Destination | Service | Expected |
|---|---|---|---|
| Client-LAB-25 | INTERNAL-DNS | UDP/TCP 53 | ALLOW |
| Client-LAB-25 | MOCK-COLLECTOR | TCP 8443 | ALLOW in observation phase; DENY in containment phase |
| Client-LAB-25 | Any Internet host | Any TCP/UDP | Default DENY |
| Client-LAB-25 | MANAGEMENT/SIEM | SSH, admin HTTPS | DENY without exception |
| Firewall/collector | ANALYTICS | Logs/telemetry per design | ALLOW to designated target |
| Coordinator | Collector admin | Lab admin interface | Strictly via approved admin path |

**Never add a default route to the Internet** just to simulate beaconing. To test egress through a proxy, deploy a proxy inside the lab and add it to the diagram/matrix—never use a production proxy.

## 7. Problem Statement and Simulated C2 Scenario Sequence

### 7.1. Context

From 09:00 to 09:15 UTC on **2026-01-15**, the SOC receives logs showing `Client-LAB-25` repeatedly contacting `c2-exercise.lab.example` through `Firewall-LAB`. Sessions are small and spaced closely in time. Another lab host operates normally as a control group.

The goal is not proving malware infection. Investigators must determine:

- Which address and asset actually initiated connections?
- Are connections reaching the authorized mock collector or an uncontrolled destination?
- What repeating timing patterns, new domains, TLS/proxy, or anomalous process indicators exist?
- What is the minimal containment action, and will it impact legitimate services?
- Does monitoring detect and verify accurately before and after policy changes?

### 7.2. Synthetic Player Dataset

Each record below is **fabricated for the exercise** and may differ from vendor log schemas. These are not logs of a real attack.

~~~text
2026-01-15T08:57:12Z DHCP client=10.77.10.25 asset=Client-LAB-25 vlan=USER-LAB
2026-01-15T09:00:02Z DNS client=10.77.10.25 resolver=10.77.0.53 query=c2-exercise.lab.example type=A answer=10.77.50.20
2026-01-15T09:00:04Z FW src=10.77.10.25 dst=10.77.50.20 dport=8443 proto=TCP action=ALLOW rule=LAB-COLLECTOR session=9001
2026-01-15T09:00:05Z PROXY client=10.77.10.25 host=c2-exercise.lab.example method=GET path=/health code=200 marker=EX-C2-006
2026-01-15T09:02:05Z FW src=10.77.10.25 dst=10.77.50.20 dport=8443 proto=TCP action=ALLOW rule=LAB-COLLECTOR session=9002
2026-01-15T09:02:06Z COLLECTOR client=10.77.10.25 marker=EX-C2-006 response=NOOP-LAB
2026-01-15T09:04:07Z FW src=10.77.10.25 dst=10.77.50.20 dport=8443 proto=TCP action=ALLOW rule=LAB-COLLECTOR session=9003
2026-01-15T09:06:04Z EDR asset=Client-LAB-25 process=lab-health-client binary_status=unreviewed correlation=review_required
2026-01-15T09:06:10Z FW src=10.77.10.25 dst=10.77.50.20 dport=8443 proto=TCP action=ALLOW rule=LAB-COLLECTOR session=9004
2026-01-15T09:08:12Z FW src=10.77.10.25 dst=10.77.50.20 dport=8443 proto=TCP action=ALLOW rule=LAB-COLLECTOR session=9005
2026-01-15T09:08:20Z NDR alert=EX-C2-006 src=10.77.10.25 reason=rare_dest_repeated_small_flows confidence=medium
2026-01-15T09:10:15Z FW src=10.77.10.25 dst=10.77.50.20 dport=8443 proto=TCP action=ALLOW rule=LAB-COLLECTOR session=9006
2026-01-15T09:12:17Z FW src=10.77.10.25 dst=10.77.50.20 dport=8443 proto=TCP action=DENY rule=LAB-C2-CONTAIN
2026-01-15T09:12:18Z COLLECTOR marker=EX-C2-006 new_request=NONE_AFTER_TEST_BLOCK
~~~

The 09:12 lines illustrate blocking efficacy during a **simulated containment phase**; never fabricate "firewall evidence" unless the corresponding test actually ran in the lab. For tabletop/replay, mark the source as **controller inject**.

### 7.3. Timeline and Conclusion Boundaries

| Milestone | Observation | Valid Conclusion | Cannot Yet Conclude |
|---|---|---|---|
| 09:00 | DNS and TCP 8443 session to collector | Client connected to lab target | This is real C2 |
| 09:02–09:10 | Multiple small sessions roughly two minutes apart | Repeated contact pattern worth analyzing | Payload contains commands or exfiltration |
| 09:06 | Endpoint logs unreviewed process | Owner and process lineage must be verified | Malicious process |
| 09:08 | NDR raises medium-confidence alert | Detector fired | Scenario fully investigated |
| 09:12 | Firewall logs DENY after rule change | One test flow was denied | All alternate paths are blocked |

These timestamps are for analytical training. Small session intervals **do not mean an exact two-minute period**; examine the full dataset, jitter, session reuse, and how the system generates flow records.

## 8. Preparing Telemetry and Observability

Before the exercise, the controller and evaluator must confirm tools actually collect all required fields.

| Source | Useful Fields | Blind Spots |
|---|---|---|
| DNS resolver | Client, QNAME, QTYPE, RCODE, answer, timestamp | If client uses external resolver or DoH |
| Firewall policy | Ingress/egress zone, 5-tuple, rule ID, action, NAT, session | May lack user/process and HTTP path |
| NetFlow/IPFIX | Duration, packets, bytes, directions, destination | Reveals nothing about encrypted content |
| Proxy/SWG | User/device, hostname, method, URL path if inspectable, TLS policy | HTTPS passthrough may show only hostname/metadata |
| IDS/IPS/NDR | Alert type, rule, confidence, matched flow | One alert does not prove compromise |
| EDR/host | Process, parent process, command line, hash, user, socket | Agent offline or telemetry throttled |
| DHCP/NAC/VPN | Lease history, MAC, IP pool, identity, VLAN/SSID | Current IP may differ from IP at event time |
| Cloud flow/DNS | VPC/VNet, workload identity, security policy, NAT | Provider-managed services may disallow PCAPs |
| Mock collector | Request timestamp, test marker, static response | Does not prove task execution or real data transfer |

**Vantage point** is the capture location. Capturing at an Internet-facing firewall behind NAT may show only NAT/proxy IPs; if a DNS resolver answers from cache, an outbound sensor may miss the query. Document vantage points, filter rules, and limits before judging whether a sensor "missed" traffic.

### 8.1. Time Quality Checks

- Store all logs in UTC or record explicit offsets/timezones.
- Distinguish **event time**, **ingestion time**, and **analyst observation time**.
- Check NTP, clock skew, log lag, and sampling.
- Record fixed observation windows when computing beacon intervals.
- Never join two events solely by IP if DHCP/NAT mappings changed.

## 9. Beacon Analysis: Metrics and Limitations

### 9.1. Metrics to Combine

| Feature | How to Read | Legitimate Causes of Noise |
|---|---|---|
| Sessions to same target | Session count by source, destination, port, time | Polling and monitoring |
| Inter-arrival time | Interval between consecutive contacts | Scheduled jobs |
| Interval variance | Distribution/variance of inter-arrival times | Network jitter, retries, caching, clock skew |
| Bytes/packets by direction | Small two-way packet pattern or anomaly vs. baseline | Heartbeats, TLS handshakes, telemetry |
| Rare/first-seen target | Domain/IP new to asset or organization | New services or CDNs |
| DNS patterns | Domain names, NXDOMAIN ratio, distinct QNAMEs | Resolver retries, app IDs, CDNs |
| Process lineage | Which binary opened the socket and who launched it | Legitimate agent missing from inventory |
| Rule/policy path | Proxy, direct egress, allow/deny, NAT | Approved network changes |

No single threshold like "every two minutes is C2" fits every organization. To build detectors, baseline by device and application group, measure false-positive rates, inspect change calendars, and combine multiple sources.

### 9.2. Interpreting Inter-Arrival Times

Suppose new sessions start at seconds 00, 121, 243, and 366 from the exercise start; the gaps are:

- 121 − 0 = 121 seconds
- 243 − 121 = 122 seconds
- 366 − 243 = 123 seconds

These three gaps suggest **quasi-periodic activity**. Yet you must determine whether they are **new connections** or data sent over an existing keep-alive connection; NetFlow timeouts and aggregation can distort representations relative to actual HTTP requests.

To avoid false conclusions:

1. Use consistent timestamp types and compare against ingest times.
2. Separate per source–destination–transport and post-NAT connections.
3. Account for retransmissions and flow expirations to avoid double-counting sessions.
4. Check for matching baselines, apps, or scheduled tasks.
5. Use an adequately long observation window, flagging data quality and gaps.

### 9.3. Correlating Multiple Signals

A high-priority case might combine **new destination + repeated small sessions + uninventoried process + out-of-policy egress**. As independent sources corroborate, confidence rises. If EDR confirms a legitimate updater, DNS belongs to the vendor, and the service owner confirms the polling schedule, downgrade or refute the C2 hypothesis.

In reports, always separate:

- **Fact:** observed on which log/capture, and when.
- **Hypothesis:** what could explain those facts.
- **Unknown:** missing data or unreadable sensor paths.
- **Decision:** which action was approved.
- **Next check:** which independent source will confirm or refute.

## 10. Analyzing PCAPs and Logs in a Defensive Environment

The examples below strictly read pre-prepared lab PCAP files; they do not create C2 software.

### 10.1. Verifying File Integrity and Capture Point

~~~bash
sha256sum /path/to/ex-c2-006.pcapng
capinfos /path/to/ex-c2-006.pcapng
~~~

Record **source, collector, UTC window, capture interface, filter, owner**, and hash in the evidence manifest. A hash proves the file remained unchanged since computation—it does not prove every packet on the network was captured.

### 10.2. Filtering TCP Connections by Lab Addresses

~~~bash
tshark -r /path/to/ex-c2-006.pcapng \
  -Y 'ip.addr == 10.77.10.25 && ip.addr == 10.77.50.20 && tcp.port == 8443' \
  -T fields -E header=y \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.flags.syn \
  -e tcp.flags.reset -e frame.len
~~~

For IPv6, filter using IPv6 addresses and matching fields. With TLS, application traffic is encrypted; inspect session metadata, observable TLS fields at the capture point, and collector app logs when authorized.

### 10.3. Viewing Conversations and Durations

~~~bash
tshark -r /path/to/ex-c2-006.pcapng -q -z conv,tcp
~~~

One TCP connection can carry multiple HTTP requests via keep-alive or HTTP/2; conversely, a connection retry burst can generate multiple SYNs. Never equate each TCP flow row with one "C2 command."

### 10.4. Querying Aggregated Logs

The SQL below uses a hypothetical normalized **network_flows** table. Adapt syntax/schema to your SIEM platform.

~~~sql
SELECT
  src_asset,
  dst_ip,
  dst_port,
  COUNT(*) AS flow_count,
  MIN(event_time_utc) AS first_seen_utc,
  MAX(event_time_utc) AS last_seen_utc,
  SUM(bytes_out) AS total_bytes_out,
  SUM(bytes_in) AS total_bytes_in
FROM network_flows
WHERE event_time_utc >= TIMESTAMPTZ '2026-01-15 08:55:00+00'
  AND event_time_utc <  TIMESTAMPTZ '2026-01-15 09:20:00+00'
  AND src_ip = '10.77.10.25'
GROUP BY src_asset, dst_ip, dst_port
ORDER BY flow_count DESC;
~~~

Results count **flow records**, not HTTP requests, and depend on timeouts/logging. To compute inter-arrival times, use timestamps of **clearly defined initiation events**. Across sensors, those definitions may vary.

Read-only query example for intervals between **connection-start events**:

~~~sql
WITH starts AS (
  SELECT
    src_ip,
    dst_ip,
    dst_port,
    event_time_utc,
    LAG(event_time_utc) OVER (
      PARTITION BY src_ip, dst_ip, dst_port
      ORDER BY event_time_utc
    ) AS previous_start
  FROM network_flows
  WHERE event_kind = 'connection_start'
    AND event_time_utc >= TIMESTAMPTZ '2026-01-15 08:55:00+00'
    AND event_time_utc <  TIMESTAMPTZ '2026-01-15 09:20:00+00'
)
SELECT
  src_ip, dst_ip, dst_port, event_time_utc,
  EXTRACT(EPOCH FROM event_time_utc - previous_start) AS gap_seconds
FROM starts
WHERE previous_start IS NOT NULL
ORDER BY src_ip, dst_ip, dst_port, event_time_utc;
~~~

**Note:** many systems emit only flow-end records. Without `event_kind` or `connection_start`, derive start times from valid fields and verify against PCAPs. Never fabricate fields or interpret flow-end times as beacon timestamps.

## 11. Mock Collector Smoke Test

Run only when a **mock HTTPS collector already exists in the lab** with managed hostname and certificates. This is **a single test connection** to a static health endpoint that neither downloads nor executes instructions.

Example from Client-LAB-25:

~~~bash
curl --connect-timeout 3 --max-time 10 \
  --cacert /path/to/lab-ca.pem \
  --resolve c2-exercise.lab.example:8443:10.77.50.20 \
  https://c2-exercise.lab.example:8443/health
~~~

Options:

- **--resolve** maps the hostname to the lab IP for this connection so Host/SNI remain accurate.
- **--cacert** validates the lab CA certificate; never disable TLS verification.
- **--connect-timeout** and **--max-time** bound execution time.
- Use only the **/health** endpoint; never send files, credentials, or real data.
- Never schedule this command via cron/daemon or automated loops lest it behave like an actual beacon tool.

A successful check must verify at least: client response, firewall/proxy ALLOW on the right rule, collector access log with test marker, and DNS/routing per design. When shifting to containment injects, you may substitute a **DENY** log replay; if actually altering lab rules, ensure rollback readiness and verify legitimate flows remain unaffected.

## 12. Inject Script for a 90-Minute Purple Team Exercise

| Time | Inject for Players | Expected Action | Grading Criteria |
|---|---|---|---|
| T+00 | [EXERCISE] Briefing: lab, scope, log sources, contacts | Assume roles, check dashboards, confirm readiness | Clear leads and escalation paths |
| T+10 | NDR fires EX-C2-006: rare destination and small repeated flows | Open case, verify alert, prioritize | Does not declare C2 from a single alert |
| T+20 | DNS logs link query to Client-LAB-25 | Check DHCP, asset owner, egress path | Accurate asset mapping at timestamp |
| T+30 | Proxy log shows only HTTPS `/health`; EDR logs unreviewed process | Check process lineage and app purpose | Separates facts, hypotheses, unknowns |
| T+40 | Controller notes a legitimate device also polls periodically | Rule out false positive, compare baseline | Distinguishes valid polling from suspicious pattern |
| T+50 | Firewall logs show test flow still ALLOWED; management asks for plan | Propose narrow containment, assess impact and rollback | IC approval and clear impact analysis |
| T+60 | Inject simulates DENY rule applied; collector stops seeing requests | Verify across multiple sources and run health checks | Does not rely on "alerts stopped" alone |
| T+70 | SIEM logs arrive 5 minutes late; event time differs from ingest time | Adjust timeline, assess confidence | Avoids miscalculation from log lag |
| T+80 | Management requests 2-minute SITREP | Present knowns, unknowns, next actions | Concise, accurate, no unverified exfiltration claims |
| T+90 | Exercise ends; gather evidence and debrief | AAR, action tracker, improvement owners | Retest plan scheduled |

The controller may add branches if the team moves faster or slower. Record every issued inject and condition change; never score players against data they never received.

### 12.1. Branch A — Monitoring False Positive

The controller supplies a change record proving `Client-LAB-25` had a legitimate monitoring agent installed prior to 09:00. Players must cross-check binary, owner, URL, and polling schedule, then adjust confidence. Concluding benign can be the right answer; they should still propose detector tuning to cut noise.

### 12.2. Branch B — Proxy/NAT Distortion

The firewall sees only proxy IP `10.77.40.10`, while proxy logs hold client identity and destination. The team must join proxy session/NAT mappings to the true host—never automatically isolate the entire organization's proxy.

### 12.3. Branch C — Cloud Workload and Encrypted DNS

A cloud workload contacts an endpoint through a NAT gateway; sensors cannot read TLS/DoH payloads. Players must check cloud flow logs, authorized DNS logs, workload identity, security groups/routes, and EDR. Never infer payload contents from byte counts.

### 12.4. Branch D — Control Fails While SIEM Stays Silent

The test rule says DENY, yet the collector still receives a request via an alternate path. The team must inspect policy coverage, NAT/VRF/IPv6, route bypasses, and telemetry visibility. This tests network architecture—not an excuse to build real C2 channels.

## 13. Investigation Playbook for C2-Like Signals

### Step 1 — Triage the Alert

Record incident ID, alert type, sensor source, event/ingest times, asset, IP, destination, confidence, assumed scope, and assignee. Confirm whether the alert belongs to the exercise or a real incident. If a real incident occurs mid-exercise, halt related injects and follow production procedures.

### Step 2 — Verify Asset at Event Time

Cross-check DHCP leases, MAC, NAC/VLAN, VPN pools, NAT, Wi-Fi controller, cloud instance IDs, and inventory. Behind a proxy/NAT firewall, one IP can represent many machines; correlate at the exact timestamp.

### Step 3 — Analyze the Connection Chain

Build a timeline from firewall/proxy/flow/DNS logs. Determine session count, inter-session gaps, first/last seen, rare destinations, failure rates, directional bytes, and changes around the event window. Compare against peer-group device and app baselines.

### Step 4 — Seek Endpoint Explanations

Check EDR/OS logs, process lineage, binary signatures, service owners, change records, authorized scheduled tasks, and proxy/DNS configs. Never label a process malicious merely because its name is unfamiliar.

### Step 5 — Classify and Scope Wider

If evidence elevates suspicion, check whether other hosts contact the same destination, run the same process, or show unusual DNS patterns. Separate user, VPN, Wi-Fi/IoT, and cloud segments; identify which systems need isolation. Weigh business impact before modifying firewalls.

### Step 6 — Narrow Containment with Rollback

In the lab, the IC may approve blocking **Client-LAB-25 → MOCK-COLLECTOR:8443** rather than blocking the whole VLAN. Record rule ID, approver, timestamp, before/after configs, and rollback steps. After applying the rule, verify via DENY logs and collector checks, and test legitimate services to catch side effects.

In a real incident, options include EDR/NAC host isolation, blocking verified destinations, tightening egress, or revoking related accounts/keys. Decisions depend on confidence and blast radius; never extrapolate directly from lab rules to production.

### Step 7 — Recovery and Improvement

Verify root-cause remediation or document accepted residual risk. Retest legitimate DNS, apps, VPNs, and admin paths; confirm sensors still report logs. Close the case only when closure criteria are approved, then feed findings into the AAR and improvement plan.

## 14. Detection Engineering and Verification Requirements

### 14.1. Multi-Signal Detector Model

A detector can prioritize a case when multiple conditions coincide:

- Source is a clearly identified endpoint or workload.
- Destination is rare, newly observed, or outside approved service lists.
- Multiple connection-start events to the same target within a window at an anomalous rate vs. baseline.
- Flow sizes are relatively small and uniform across repetitions.
- Process is absent from inventory, or behavior lacks an explaining change record.
- Egress path violates policy (e.g., direct rather than via managed proxy/DNS).

**Pseudo detection logic** (not a drop-in production rule):

~~~text
INPUT: normalized DNS + flow + proxy + EDR events

GROUP BY src_asset, destination, time_window
FEATURES:
  new_destination
  repeated_connection_starts
  gap_distribution
  flow_byte_distribution
  process_known_or_unknown
  destination_policy_exception
  correlated_dns_query
  telemetry_quality

IF multiple_independent_signals AND not approved_business_pattern:
    CREATE investigation_case
    INCLUDE facts, raw_event_ids, sources, missing_evidence
ELSE:
    retain_for_baseline_or_tuning
~~~

Never hard-code one threshold across every VLAN. Detectors require documentation explaining logic, source dependencies, owner-backed exception lists, and regression test plans.

### 14.2. Detector Metrics to Measure

| Metric | Explanation | How to Collect Evidence |
|---|---|---|
| True positive on lab scenario | Alert fires accurately on scoped simulated cases | Test run ID and SIEM events |
| False positive on control group | Are legitimate agents falsely flagged? | Baselines and change records |
| Time to alert | Event time to alert creation time | Source logs and SIEM |
| Time to acknowledge | Alert to analyst claiming the case | Ticket timestamps |
| Time to triage | Case claim to substantiated triage verdict | Decision logs |
| Time to containment | Decision to rule enforcement taking effect | Rule logs, traffic check |
| Detection coverage | How many in-scope scenarios/sources produce signals | Scenario matrix and logs |
| Telemetry completeness | How many expected sources/fields are available | Sensor health and schema checks |

Measure durations using consistent definitions; call averages **MTTD/MTTR** only across multiple runs with clear start/end milestones. One lab case does not represent full production effectiveness.

### 14.3. Testing Both Sensitivity and Specificity

A detector that raises sensitivity by alerting on every periodic connection will overwhelm the SOC. Include control groups such as monitoring, software updates, NTP, and API polling. Score quality on whether the detector **catches cases needing investigation** while keeping false positives operationally manageable.

## 15. Measuring Outcomes of an Exercise Run

Assume a sample timeline independent of injects:

| Event | UTC |
|---|---|
| First lab connection | 09:00:04 |
| NDR alert | 09:08:20 |
| SOC claims ownership | 09:11:00 |
| SOC classifies suspicious, notifies IC | 09:18:00 |
| IC approves containment | 09:22:00 |
| Firewall logs DENY on new test | 09:25:00 |
| Legitimate services pass health check | 09:29:00 |
| Exercise closed | 09:45:00 |

| Metric | Formula | Result |
|---|---|---:|
| Signal detection | 09:08:20 − 09:00:04 | 8 min 16 sec |
| Alert acknowledgement | 09:11:00 − 09:08:20 | 2 min 40 sec |
| Post-ack triage | 09:18:00 − 09:11:00 | 7 min |
| Post-approval containment | 09:25:00 − 09:22:00 | 3 min |
| Post-containment service verification | 09:29:00 − 09:25:00 | 4 min |

Numbers are illustrative, not universal SOC SLOs. When SIEM logs lag, never silently substitute ingest time for event time without noting the discrepancy. Investigation steps may overlap; timelines clarify decision rationale.

### 15.1. 100-Point Rubric

| Competency | Max Points | Evidence |
|---|---:|---|
| Preparation & ROE compliance | 10 | Scope, authority, stop conditions, markers |
| Detection & triage | 20 | Scenario-accurate alert/ticket, analyst acknowledgement |
| Investigation & false-positive analysis | 20 | DNS/flow/EDR correlation, baseline, hypotheses |
| Asset mapping & scoping | 10 | Timestamp-accurate DHCP/NAT/VPN/cloud correlation |
| Containment & rollback | 15 | Approvals, narrow rule, DENY verification, health check |
| Evidence & timeline | 10 | Event IDs, UTC, PCAP/logs, manifest |
| Coordination & SITREP | 10 | Accurate updates, clear facts vs. unknowns |
| AAR & improvement | 5 | Owners, deadlines, retest |
| **Total** | **100** | Scored strictly on evidence, not controller assertions |

## 16. Coordination Logs and Report Templates

### 16.1. Evidence Manifest

| Field | Illustrative Value |
|---|---|
| Exercise/Case ID | EX-C2-006 |
| Evidence ID | EX-C2-006-E04 |
| Source | Firewall-LAB or DNS01 |
| Type | Lab log export / PCAP |
| Event time (UTC) | 2026-01-15 09:00–09:15 |
| Collection time | When analyst exported file and logged timestamp |
| Collector | Designated analyst |
| Scope/filter | 10.77.10.25 ↔ 10.77.50.20:8443 |
| Hash | Actual SHA-256 of stored file |
| Storage location | Lab vault with clear access rights and retention |
| Chain of custody | Deliverer, recipient, timestamps, and purpose |

Never invent placeholder hashes in evidence records. Before sharing logs with evaluators, strip unnecessary fields, restrict access, and keep originals in a secure vault.

### 16.2. SITREP Template

~~~text
[EXERCISE] SITREP 01
Case: EX-C2-006
Time: 2026-01-15 09:20 UTC
Status: UNDER INVESTIGATION

FACTS:
- Client-LAB-25 generated repeated TCP/8443 sessions
  to the lab collector address.
- DNS and firewall logs confirm hostname/path
  within the event window.
- NDR generated alert EX-C2-006 at 09:08:20 UTC.

HYPOTHESIS:
- Behavior resembles C2 beaconing; no evidence yet of
  task execution or exfiltration.

UNKNOWN:
- Is the process approved software?
- Are there other outbound paths besides the test collector?

ACTIONS:
- Endpoint owner checking process lineage and change records.
- NOC preparing narrow containment with rollback.
- SOC comparing control group and reviewing cloud/VPN scope.

NEXT UPDATE: 09:35 UTC
~~~

When payload data is unavailable in the exercise, reports must explicitly state **there is no evidence of real tasking or exfiltration**. Never write "remotely controlled" solely from seeing repeated small packets.

### 16.3. After Action Review (AAR)

After the exercise, capture:

1. **Objective:** which objectives were tested, using what data and tools?
2. **Observation:** did alerts arrive on time or late, and did analysts pull the right data sources?
3. **Impact:** did missing logs/DHCP/NAT/EDR slow host identification or policy changes?
4. **Root cause:** detector, access permissions, schema, process, or infrastructure?
5. **Improvement:** concrete action, owner, deadline, and retest plan.

Example: "Proxy logged only NAT IP → SOC took 12 minutes to trace true machine → add `authenticated_device_id` field and ingest NAT mappings into SIEM → SOC platform owner → replay EX-C2-006 with changed client IP to verify."

## 17. Common Mistakes When Organizing C2 Simulations

| Mistake | Consequence | Fix |
|---|---|---|
| Sending traffic to real Internet endpoints | Violates scope and hard to control | Use only lab collectors, log replays, or approved targets |
| Allowing mock collector to execute commands | Changes risk profile and exercise purpose | Return static markers only; zero execution |
| Concluding beaconing from periodicity alone | False positives on monitoring | Check baselines, processes, owners, and independent sources |
| Concluding exfiltration from `bytes_out` | Lacks evidence of data content | Separate metadata from verifiable payloads |
| Failing to tie source to real host | Confuses NAT/proxy/resolver for endpoint | Timestamped DHCP/VPN/NAC/proxy correlation |
| Ignoring DoH/DoT and TLS | Misjudges sensor coverage | Document blind spots; inspect authorized endpoint/resolver logs |
| Equating "no alert" with blocked | Sensor/logging may be broken | Test DENY rules, collector logs, and health telemetry |
| Isolating an entire VLAN | Disrupts business services | Apply narrow blocks, approvals, rollback, verification |
| Setting identical thresholds for all assets | Generates noisy alerts | Tune by service group and baseline |
| Conflating replay with live tests | Misreports production firewall efficacy | Label exercise format for every outcome |
| Omitting time sync and data gaps | Broken timelines, weak decisions | Track event/ingest times, NTP, sensor health |
| No control group | Cannot measure false positives | Include legitimate health checks/updaters |
| No owner for improvements | Exercise fails to drive change | AAR with deadlines and retests |

## 18. Practice Exercises

### Exercise 1 — Distinguishing Mock Beacons from Monitoring

Two hosts make HTTPS connections to a destination every two minutes. Host A belongs to a registered monitoring group; Host B runs an unknown process. List **four evidence sources** and propose two hypotheses for each host.

**Hint:** process lineage, change records, proxy/DNS logs, service owner, firewall egress, and baselines. Never conclude Host B is compromised simply because its process is missing from inventory.

### Exercise 2 — Reading Flow Data

Given connections from `10.77.10.25` to `10.77.50.20:8443` at 09:00:04, 09:02:05, 09:04:07, and 09:06:10. Compute inter-arrival times and explain whether sufficient evidence exists to conclude C2.

**Hint:** gaps are 121, 122, and 123 seconds; this indicates quasi-periodic behavior. It is insufficient to prove task execution, malicious intent, or data exfiltration.

### Exercise 3 — Identifying Blind Spots

The firewall sees a proxy IP reaching the collector, not the workstation IP. Explain how to attribute the connection to the true asset, and why the proxy must not be isolated immediately.

**Hint:** proxy user/device logs, NAT mappings, session IDs, identity, DHCP, and timestamps. A proxy serves many machines.

### Exercise 4 — Evaluating Containment

After the controller issues a DENY inject, the NDR stops firing new alerts yet the client still accesses internal apps. Is there enough basis to mark containment PASS?

**Hint:** not yet. Verify firewall rule hits/actions, confirm collector receives zero new requests over the defined window, check alternate paths, and confirm sensors remain operational; then verify legitimate apps continue working normally.

### Exercise 5 — Writing Findings at the Right Confidence Level

An analyst reports "confirmed C2 with exfiltration" based on six small flows and a new DNS query. Rewrite the finding using **facts → hypotheses → unknowns → next checks**.

**Hint:** facts are repeated connections and a new domain; C2 is a hypothesis; payload/process/intent remain unverified; need endpoint, service owner, and independent telemetry.

### Exercise 6 — Designing a Detector

Design a pseudo-rule alerting when a host contacts a rare destination with repeated quasi-periodic sessions and an unfamiliar process. List at least **three false positives**, two additional telemetry sources, and how to measure precision on labeled test data.

**Passing criteria:** avoid universal thresholds across all environments; specify evidence sources and tuning process; state clearly it is unverified in production.

## 19. Pre-Completion Checklist

- [ ] ROE, network scope, approvers, timeframe, stop conditions, and rollback in place.
- [ ] Uses synthetic lab data, internal collector endpoint, and EXERCISE markers; zero real task execution.
- [ ] Verified sources, destinations, routes, firewall policies, and observation points pre-test.
- [ ] DNS/flow/proxy/firewall/EDR have UTC event times, asset mappings, and clear sensor status.
- [ ] Separated TLS/DNS metadata from unobservable content.
- [ ] Detector alerts on target scenarios and includes a control group for false positives.
- [ ] Analysts built timelines and checked periodicity, rare targets, processes, and business context.
- [ ] Reports separate facts, hypotheses, unknowns, decisions, and next actions.
- [ ] Containment has approvals, narrow scope, rollback, and multi-source verification.
- [ ] Legitimate apps and services tested post-containment.
- [ ] Evidence stored with IDs, timestamps, capture points, hashes (for files), access control, and chain of custody.
- [ ] Includes SITREP, rubric scores, AAR, and concrete owner-assigned improvements.
- [ ] Outcomes explicitly labeled as tabletop, replay, or live traffic test; never extrapolated to untested environments.

A **command and control simulation** succeeds when defenders accurately spot signals worth investigating, articulate conclusion confidence, verify network boundaries, and execute verifiable response. This approach builds red/purple team capability safely while strengthening egress firewalls, DNS, IDS/IPS, endpoint monitoring, cloud, and network incident response procedures.
