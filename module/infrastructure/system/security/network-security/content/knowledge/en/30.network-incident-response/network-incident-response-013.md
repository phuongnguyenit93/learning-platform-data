# Network Incident Response Exercises

## 1. Exercising to Verify Network Incident Response Capability

A **network incident response exercise** creates a controlled incident scenario to verify whether people, processes, and tools coordinate effectively from the moment an anomaly appears until services safely return to normal. The goal is not merely spotting a suspicious IP address: the response team must scope impact, collect auditable evidence, make sound containment decisions, coordinate communications, and prove remediation actually works.

For the **SECURITY_NETWORK_SECURITY** module, this lesson connects knowledge of network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless protection, and cloud infrastructure with live response operations. Traffic monitoring, threat modeling, alert analysis, and service recovery must all be tested under time pressure and cross-team collaboration.

After this lesson, learners will be able to:

- Distinguish tabletop exercises, functional exercises on simulated systems, and technical lab exercises.
- Write an exercise plan with clear scope, objectives, assumptions, permissions, stop conditions, and evaluation criteria.
- Coordinate SOC, NOC, network engineering, systems operations, IR/DFIR, incident management, and stakeholders.
- Investigate signals from DNS, NetFlow/IPFIX, firewalls, IDS/IPS, DHCP, VPN, IAM, EDR, and PCAPs; test hypotheses rather than guessing from a single alert.
- Practice the workflow: detect → triage → scope → contain → eradicate → recover → learn lessons.
- Measure progress via timeline milestones, decision quality, evidence integrity, and recovery outcomes.

### 1.1. Choosing the Exercise Format

| Format | Execution Style | Best Used to Test | Limitations |
|---|---|---|---|
| **Tabletop** | Facilitator injects scenario updates; participants discuss decisions | Roles, comms channels, approval authority, escalation paths | Does not prove real technical execution |
| **Functional** | Participants triage alerts, query sample data, open tickets, and run simulated changes | Cross-team handoffs, response speed, decision logging | Some technical outcomes are simulated |
| **Technical lab** | Uses VMs, virtual networks, logs, PCAPs, and defensive tools in an isolated environment | Detection quality, investigation, firewall edits, recovery checks | Requires lab infrastructure and sample data prep |
| **Cross-team joint exercise** | Combines tabletop, functional, and authorized lab steps | Operational pressure handling, communications, service prioritization | Harder to organize; requires facilitators and independent observers |

Teams can start with a 60–90 minute tabletop, then turn error-prone steps into technical lab exercises. Every scenario must clearly separate **actual live actions**, **simulated actions**, and **controller-provided outcomes**.

## 2. Organizational Framework and Safety Rules

### 2.1. Objectives, Scope, and Stop Conditions

Example measurable objectives for a 120-minute session:

1. SOC confirms, triages, and reports an anomalous DNS alert within **15 minutes of alert receipt**.
2. Investigators link the IP, device, user, or service with evidence from at least **two independent sources**.
3. The Incident Commander approves containment with a rollback plan; technicians verify risky traffic has stopped.
4. NOC and the application team prove essential services remain functional or record an approved disruption decision.
5. The team completes a timeline, decision log, situation report, and action list with assigned owners.

These time limits are **illustrative exercise SLOs**, not mandatory targets for every organization. Adjust them for severity, monitoring coverage, service criticality, and staffing.

The exercise plan (EX-PLAN) should specify:

| Element | Must Define |
|---|---|
| Asset scope | Subnets, VLANs, workloads, accounts, and services included in simulation; boundary with production |
| Schedule | Date, timezone, duration, inject release times, debrief time |
| Data | Logs, alerts, PCAPs, diagrams, and test accounts; data retention and handling rules |
| Change permissions | Who may view logs, edit ACLs/firewalls, isolate endpoints, redirect DNS, and restore services |
| Dependencies | Critical applications, DNS, DHCP, VPN, NAT, proxy, cloud, vendors, and escalation contacts |
| Tagging rules | Tickets, alerts, and messages must all carry the prefix **[EXERCISE]** |
| Stop conditions | Out-of-scope impact, discovery of a real incident, data corruption, loss of rollback capability |
| Lab recovery | Pre-exercise snapshots/configs, recovery owner, post-stop verification |

**Never deploy harmful payloads, take down production services, exploit live vulnerabilities, or transmit sensitive data externally.** If an exercise touches production systems, operate strictly within operations-approved boundaries and use simulated data/alerts wherever possible. Establish an unambiguous stop phrase, such as **EXERCISE STOP**, and a dedicated channel for real incidents. Facilitators immediately halt simulation activities if signs of a real incident appear.

### 2.2. Who Does What?

| Role | Exercise Responsibilities | Artifacts / Evidence |
|---|---|---|
| **Exercise Director / Controller** | Designs scenario, releases scheduled injects, enforces scope and stop conditions | EX-PLAN, inject cards, controller log |
| **Incident Commander (IC)** | Sets priorities, confirms severity, approves containment and recovery, decides escalation | Decision log, approvals, SITREP |
| **SOC / Detection Analyst** | Receives alerts, queries telemetry, builds timeline and confidence levels | Alerts/tickets, query outputs, investigative hypotheses |
| **NOC / Network Security** | Validates traffic paths, NAT/DHCP/VLAN, implements and verifies network rules | Flow data, firewall changes, pre/post verification |
| **System / Cloud / Endpoint Owner** | Identifies asset owners, inspects host/EDR/IAM, remediates cause, restores service | Host logs, remediation actions, health-check results |
| **DFIR / Evidence Custodian** | Collects evidence, verifies hashes, manages chain of custody and access control | Evidence manifest, handover records |
| **Service Owner / Comms / Legal** | Assesses business impact, updates stakeholders, evaluates notification requirements if needed | Impact assessment, comms updates, compliance items |
| **Evaluator / Observer** | Records timestamps, observes coordination, scores against criteria without giving answers | Scorecards and independent observations |

In small teams, one person may wear multiple hats, but **change decision-makers** should remain separate from **outcome evaluators**. Controllers must not give away investigation answers unless part of a planned inject.

### 2.3. Response Lifecycle Used in Exercises

~~~mermaid
flowchart LR
    A["Preparation<br/>Scope, people, logs"] --> B["Detection & analysis<br/>Alerts, verification, triage"]
    B --> C["Containment<br/>Scoping, controlled isolation"]
    C --> D["Eradication<br/>Accounts, configs, endpoints"]
    D --> E["Recovery & monitoring<br/>Service checks, recurrence watch"]
    E --> F["Post-incident review<br/>Lessons, owners, due dates"]
    F --> A
~~~

In practice, phases overlap: evidence must be preserved during containment, analysis continues during recovery, and stakeholders are updated throughout. Turning-point timestamps and decision rationale matter more than rigidly checking boxes in sequence.

## 3. Preparing a Repeatable Exercise Scenario

A good scenario specifies **normal baseline state**, **deviation**, **what players know at each timestamp**, and **how success is verified**.

### 3.1. Seven Preparation Steps

1. **Choose the risk:** e.g., a machine in a user VLAN generates anomalous DNS queries and connects to an unlisted external server.
2. **Identify critical assets:** device metadata, permitted disruption tolerance, access paths, owners, and dependent systems.
3. **Map baseline network flows:** source, destination, resolver, proxy, firewall, VPN, gateway, NAT, and sensor locations.
4. **Create synthetic telemetry:** timestamped alerts, DHCP mappings, DNS logs, NetFlow, firewall decisions, and endpoint events; include one plausible decoy signal so participants must cross-check.
5. **Define decision branches:** how to verify false positives, containment scope, service-owner pushback, and recovery sign-off.
6. **Define evidence and grading key:** each inject has a goal, expected behavior, pass condition, and safety criterion; answers stay hidden from players.
7. **Dry run:** verify data usability, read permissions on accounts, UTC time sync, rollback procedures, and stop conditions.

### 3.2. Pre-Exercise Observability Check

| Source | Questions It Can Answer | Frequently Overlooked Caveats |
|---|---|---|
| Firewall / NGFW / cloud flow | Was traffic allowed or blocked, by which rule, at what time? | NAT can mask internal IPs; logs may be sampled or lack byte counts |
| NetFlow/IPFIX | Source/dest/port/protocol/bytes/packets and deviation from baseline? | Metadata only; does not prove transmitted content |
| DNS resolver | Which device queried which domain, NXDOMAIN rate, and frequency? | Encrypted DNS or external resolvers reduce visibility |
| DHCP / IPAM / NAC | Which MAC/port/device held that IP at that timestamp? | IPs can change owners; check **lease time** |
| VPN / IAM | Identity, auth timestamp, device, and access location? | Gateway IP does not always uniquely identify a single user |
| IDS/IPS / NDR | Which alerts fired, confidence, signature/behavior? | A signature is an investigative lead, not a conclusion |
| EDR / OS / Proxy | Process, user, path, account, and host activity? | Endpoints may lose logs or lack agents |
| NTP / time service | Are logs across sources aligned to the same clock? | Clock skew can invert event order |

If a data source is missing, record an **observability gap** in the report; never fill assumptions with unseen "evidence."

## 4. Main Scenario: Anomalous DNS and Outbound Traffic

### 4.1. Context and Lab Architecture

All addresses and records below are **synthetic**, for training use only. The ranges 198.51.100.0/24 and 203.0.113.0/24 are reserved for documentation examples; `.example` domains are likewise illustrative.

- **Client-45:** 10.20.30.45, located in VLAN 30.
- **Approved internal DNS:** 10.20.0.53.
- **Simulated external resolver:** 198.51.100.53.
- **Simulated external TLS endpoint:** 203.0.113.80:443.
- **Business service:** internal application accessed via gateway; the service owner asks to avoid cutting off the entire VLAN.
- **Training data:** anonymized synthetic records and lab-generated PCAPs; no real production data is extracted.

~~~mermaid
flowchart LR
    U["Client-45<br/>10.20.30.45<br/>VLAN 30"] --> SW["Switch / NAC"]
    SW --> FW["Egress firewall<br/>Flow + rule logs"]
    SW --> DNS["Internal DNS<br/>10.20.0.53"]
    FW --> EX1["Simulated resolver<br/>198.51.100.53:53"]
    FW --> EX2["Simulated endpoint<br/>203.0.113.80:443"]
    SW -. "DHCP / IPAM" .-> SIEM["SIEM / Ticket"]
    FW -. "Flow / firewall logs" .-> SIEM
    DNS -. "DNS logs" .-> SIEM
    U -. "EDR telemetry" .-> SIEM
~~~

**Baseline:** Client-45 primarily queries internal DNS and uses business apps via approved destinations. The anomaly consists of many long domain queries, elevated NXDOMAIN volume, UDP/53 connections to an external resolver, and a TCP/443 session with outbound bytes higher than baseline. These indicators **do not automatically prove DNS tunneling or data exfiltration**. The team's job is to test hypotheses, establish confidence levels, and act proportionately.

### 4.2. Synthetic Dataset for Participants

Timestamps use **UTC on 2026-01-15**. The abbreviated log sequence below is exercise data, not real device logs.

~~~text
2026-01-15T08:58:40Z DHCP    lease_ip=10.20.30.45 mac=02:00:00:00:30:45 vlan=30 asset=Client-45
2026-01-15T09:00:12Z DNS     src=10.20.30.45 dst=10.20.0.53 qname=portal.lab.example result=NOERROR
2026-01-15T09:03:04Z NDR     src=10.20.30.45 indicator=long_qname_spike nxdomain_ratio=0.78
2026-01-15T09:04:21Z FLOW    src=10.20.30.45 dst=198.51.100.53 proto=UDP dport=53 flows=135 decision=ALLOW
2026-01-15T09:06:11Z FLOW    src=10.20.30.45 dst=203.0.113.80 proto=TCP dport=443 bytes_out=1843200 bytes_in=15781
2026-01-15T09:07:00Z SIEM    alert=EXERCISE-NET-013 severity=HIGH asset=Client-45
2026-01-15T09:11:32Z EDR     asset=Client-45 event=unusual_process_network_activity confidence=medium
~~~

The `nxdomain_ratio` and flow count are illustrative; evaluate them against baselines and time windows. The EDR event does not yet specify which process generated the traffic. During the exercise, evaluators release extra detail only when participants query the right source or run the corresponding investigative step.

### 4.3. Hypotheses to Distinguish

| Hypothesis | Supporting Data | Data Needed Before Concluding |
|---|---|---|
| Misbehaving app or misconfigured resolver | High DNS query errors, use of external DNS | Recent config changes, app owner, change logs, query pattern |
| Compromised endpoint exfiltrating data | Anomalous DNS + external connection with elevated bytes_out | Process/EDR details, authorized inspectable content, baseline, destination, asset identity |
| Legitimate service generating random queries | Long domain names, high query rate | Approved service inventory, proxy/app evidence, periodicity |
| Telemetry skew or IP mapping error | Conflicting or incomplete logs | Clocks, NAT, DHCP leases, VLAN, packet loss, sampling |

Record status clearly in the ticket: **fact** (observed), **hypothesis** (proposed explanation), **unknown** (unverified), **decision** (approved action), **next check** (following verification step). Never equate "suspicious" with "compromised."

## 5. Practical Runbook During the Exercise

### Step 1 — Receive Alert, Open Case, and Confirm Time

SOC logs in the ticket: ID, handler, UTC receipt time, alert source, indicators, suspected scope, initial priority, and rationale. Verify whether the alert falls under the **[EXERCISE]** program. If a real incident is spotted, switch to the real incident procedure and halt related simulation activities.

Initial checks:

1. Confirm the alerting system and log timeframe.
2. Cross-reference the DHCP lease at the event timestamp; check NAT if present.
3. Confirm asset owner, host criticality, and running services.
4. Search for related alerts sharing IP, MAC, user, VLAN, destination, or timeframe.
5. Distinguish **ALLOW** from **DENY** traffic; a successfully blocking rule still generates log alerts.

Example **hypothetical SQL query** for normalized data; adapt schema to the actual SIEM:

~~~sql
SELECT event_time_utc, src_ip, dst_ip, dst_port, protocol,
       action, bytes_out, bytes_in
FROM network_flows
WHERE src_ip = '10.20.30.45'
  AND event_time_utc >= '2026-01-15T08:50:00Z'
  AND event_time_utc <  '2026-01-15T09:20:00Z'
ORDER BY event_time_utc;
~~~

Never treat an empty query result as proof of no incident without checking log ingestion pipelines, retention, timezones, and field mappings.

### Step 2 — Analyze Traffic and Scope Impact

Investigators tabulate destination IPs, ports, protocols, session counts, inbound/outbound volume, DNS results, and baseline comparison. Separate "did communication happen" from "what data moved." NetFlow/IPFIX shows connection characteristics, not the contents of HTTPS or encrypted DNS.

In an **authorized lab**, confirm interfaces, routes, and sockets on the test machine:

~~~bash
ip -br addr
ip route
ss -tunap
~~~

When packet capture is genuinely necessary and authorized, use a narrow filter, short duration, and protected output file:

~~~bash
sudo tcpdump -i <IFACE> -n -s 128 -c 500 \
  -w /var/tmp/exercise-net-013.pcap \
  'host 10.20.30.45 and (port 53 or port 443)'
~~~

In this example, **-s 128** limits captured packet length to reduce payload exposure; it may also omit application-layer detail. If investigation requires full packet capture, obtain separate approval and assess sensitive data risk. In production infrastructure, prioritize existing telemetry before taking new PCAPs. Filter and inspect lab PCAPs using standard tools:

~~~bash
tshark -r /var/tmp/exercise-net-013.pcap \
  -Y 'dns && ip.src == 10.20.30.45' \
  -T fields -e frame.time_utc -e ip.src -e dns.qry.name

tshark -r /var/tmp/exercise-net-013.pcap \
  -Y 'ip.addr == 10.20.30.45 && tcp.port == 443' \
  -q -z conv,tcp
~~~

If your TShark build lacks those exact fields or flags, check the help output for your installed version. Annotate PCAPs with capture point, span/VLAN, filter, and time window; seeing zero packets at one sensor does not prove the host never transmitted.

Other checks to correlate: DNS queries/responses, NXDOMAIN ratio, QNAME length over time; firewall rule ID and NAT mappings; EDR events and spawning processes; VPN sessions or user identities; device config changes preceding the anomaly.

### Step 3 — Classify, Escalate, and Decide Containment

The Incident Commander evaluates three factors: **indicator confidence**, **asset/data criticality**, and **ongoing impact**. An internal scale like the following can be used, mapped to organizational policy:

| Illustrative Tier | Situation | Handling |
|---|---|---|
| P1 | Credible evidence of impact to critical services or sensitive data currently affected | Activate incident coordination, prioritize impact control and stakeholder alerts |
| P2 | Credible signal on one host, scope unclear or not yet spreading | High-priority investigation, prepare narrow containment, increase monitoring |
| P3 | Isolated low-confidence alert, no verified impact | Validate further, monitor, close with clear rationale if false positive |

In the scenario, options include blocking direct DNS to unapproved resolvers, temporarily restricting Client-45 egress, or isolating the endpoint via EDR/NAC in the lab. Every option must answer:

- **What is blocked?** Source, destination, port, direction, rule/ACL, VLAN scope, TTL if applicable.
- **Why block it?** Which indicators are credible enough; risk of waiting for more evidence.
- **Collateral impact?** Application DNS, shared devices, management paths, and forensic/response reachability.
- **Who approves and executes?** Timestamp, change ticket, and independent verifier.
- **How is it undone?** Pre-change configuration, rollback conditions, and execution owner.

Avoid blocking an entire VLAN by default over one suspicious endpoint. Network isolation can cut off EDR/evidence collection channels or disrupt business services. When urgent isolation is necessary, record the priority rationale and run feasible preservation steps in parallel.

### Step 4 — Preserve Evidence

For each artifact, record:

| Evidence Manifest Field | Example |
|---|---|
| Evidence ID | EX-NET-013-E03 |
| Source | VLAN 30 egress firewall |
| Time window (UTC) | 2026-01-15 08:50–09:40 |
| Collector / collection time | Authorized responder / 09:42 UTC |
| Artifact | Scoped CSV flow export |
| SHA-256 | File hash calculated after export |
| Storage location | Access-controlled evidence repository with retention |
| Chain of custody | Recipients, timestamps, purpose, access rights |

Example hash verification on a lab file:

~~~bash
sha256sum /var/tmp/exercise-net-013.pcap
~~~

A hash verifies **byte-level integrity** from the time of hashing; it does not by itself prove origin, completeness, or legal admissibility. Preserve originals, prevent direct editing, restrict permissions, log every transfer, and follow retention policies.

### Step 5 — Remediate Cause and Verify Recovery

Once suspicious traffic is controlled, endpoint and network owners collaborate to identify the cause: misconfigured legitimate app, unauthorized task, exposed credentials, weak DNS egress policy, or telemetry error. **Remediation follows investigation conclusions**: fix configurations, revoke credentials, clean tasks, update endpoints, add rules, or tune detections. Never conclude the root cause is fixed merely because the network flow paused.

Suggested recovery criteria:

1. Owners confirm the root cause is addressed or residual risk is accepted by proper authority.
2. Pre/post configs, recovery plan, heightened monitoring, and executor are ready.
3. DNS to internal resolvers works; egress travels solely via approved paths.
4. Business applications pass health checks and essential connectivity tests.
5. During the agreed observation window, the same indicators do not recur—or legitimate noise is clearly explained.
6. IC and service owner record closure decision and criteria for reopening if recurrence occurs.

If recovery carries RTO/RPO constraints, measure against the **service's own RTO/RPO definitions**. Never equate "rule removed" with "service recovered," nor rely solely on "no new alerts."

## 6. Facilitator Inject Schedule

An **inject** is new information delivered at a predetermined time to compel the response team to choose, coordinate, or verify. The table below is for a 120-minute exercise; T+ is measured from start. Only controllers/evaluators should view the "What to Observe" column in advance.

| Mark | Inject Sent to Players | Expected Actions | What to Observe |
|---|---|---|---|
| T+00 | "On shift; no alerts yet." | Verify staffing, comms channels, dashboards, and service owners | Role assignment and awareness of escalation paths |
| T+10 | SIEM sends **EXERCISE-NET-013**: DNS anomaly from 10.20.30.45 | Open ticket, verify IP/timestamp, assign investigation | Receipt timestamp and initial hypotheses logged |
| T+20 | Flows show external DNS and TCP/443 with high bytes_out | Compare baseline, check firewall/NAT/DHCP | Avoiding jumping to "exfiltration" from flow data alone |
| T+30 | "Business unit confirms Client-45 runs an important application." | Assess blast radius and lowest-impact containment | Explicit discussion of disruption risk |
| T+40 | EDR shows unusual process network activity, lacking details | Coordinate with endpoint team, request authorized evidence | Avoiding guessing process identity |
| T+50 | Service owner urges "don't block the whole VLAN"; suspicious activity continues | IC picks narrow control, records approval, checks rollback | Conditional decision and accountable owner |
| T+65 | Firewall log shows narrow rule blocked external DNS; internal DNS still works | Verify block efficacy across **multiple sources** | Distinguishing DENY action from prior alerts |
| T+80 | Endpoint team finds unapproved DNS config in lab image | Propose root-cause fix and testing | Conclusions matching available evidence |
| T+95 | Business health checks pass; no similar traffic seen in observation window | Propose recovery and heightened monitoring duration | IC/service owner decide against criteria |
| T+110 | Management requests a status update in 2 minutes | Send concise SITREP distinguishing facts/unknowns/next steps | Accuracy without speculative leak claims |
| T+120 | Facilitator calls end of exercise | Archive evidence, compile timeline, hold debrief | Conclusions, gaps, owners, and remediation deadlines |

Controllers may adapt injects based on player choices, but must document deviations so evaluators do not unfairly compare teams. If players reasonably demonstrate a false positive, allow that branch; grade **evidence quality** rather than forcing a predetermined conclusion.

### 6.1. Three Expansion Branches

**Branch A — Telemetry loss:** A NetFlow sensor stops reporting for 10 minutes. The team must spot the gap, pull compensating sources (firewall/EDR/DNS), report reduced confidence, and propose pipeline remediation.

**Branch B — Service-impacting firewall rule:** A simulated change accidentally blocks internal DNS. The team must catch the degradation via health checks, execute the prepared rollback, and preserve controls against the suspicious target.

**Branch C — Cloud infrastructure alert:** The same IOC appears on a cloud workload. The team must check VPC/VNet flow logs, security groups/NSGs, NAT gateways, DNS logging, account ownership, and IAM scope; never assume an on-premise firewall rule stops all cloud egress paths.

## 7. Logs and Report Templates Used in Exercises

### 7.1. Event and Decision Timeline

A timeline must separate **event time** from **team observation time**. Example:

| Event time (UTC) | Observed time (UTC) | Record | Confidence / source |
|---|---|---|---|
| 09:03 | 09:07 | DNS anomaly appeared and SIEM fired alert | High on alert existence; cause unconfirmed |
| 09:06 | 09:13 | Outbound TCP/443 flow spotted during investigation | High on metadata; payload unknown |
| 09:19 | 09:19 | IC raised priority and assigned isolation plan | Decision log |
| 09:37 | 09:39 | Simulated rule took effect; verified via logs and probes | Firewall + validation record |
| 10:55 | 10:55 | Service owner confirmed recovery criteria | Health check + approval |

In another exercise, evaluators may adjust all of these timestamps; they are **not** automatically derived from the T+ marks in the inject table above. This separate timeline is an independent example for practicing duration math.

### 7.2. Concise SITREP Template

~~~text
[EXERCISE] SITREP 02 — 2026-01-15 09:40 UTC
Incident ID: EXERCISE-NET-013
Coordinator: IC / on-call lead
Status: Contained, investigation ongoing

Confirmed:
- Client-45 (10.20.30.45 at log time) generated out-of-policy DNS egress.
- Firewall shows narrow isolation rule is active.
- Internal DNS responds to verification queries.

Unverified:
- Whether any sensitive data was accessed.
- Root cause and whether other hosts are involved.

Business impact:
- No failures observed in lab service health checks.

Next steps:
- Endpoint owner analyzes root cause before 10:00 UTC.
- NOC continues monitoring flows and keeps rollback ready.
- IC issues next SITREP at 10:10 UTC.
~~~

Updates should record recipients, timestamps, and channels used. Communicate with end users per organizational policy; never claim "data leaked" solely from unusual traffic volume.

### 7.3. Decision Log and Action Tracker Templates

| UTC Time | Decision Maker | Decision and Rationale | Scope / Risk / Rollback | Verification Result |
|---|---|---|---|---|
| 09:19 | IC | Priority P2; continue endpoint inspection | No network change yet; re-evaluate in 10 min | Ticket updated |
| 09:30 | IC + service owner | Approve egress rule solely for Client-45 to external DNS dest | ACL snapshot; rollback by NOC | Effective at 09:37 |
| 10:55 | IC + service owner | Close recovery phase based on health checks and monitoring | Retain heightened alerts | Assigned 24-hour simulated monitor |

| Improvement Action | Owner | Priority | Due Date / Done Criteria |
|---|---|---|---|
| Add DHCP lease and firewall NAT correlation in SIEM | SOC engineer | High | Tested with IP-change logs; auto-maps right asset |
| Create host isolation playbook with rollback steps | Network security | High | Re-run in lab, approved by service owner |
| Measure DNS/EDR ingest latency and telemetry-loss alerts | Observability | Medium | Dashboard and testable alert active |
| Add app-baselined DNS anomaly thresholds | Detection engineer | Medium | False-positive rate reported on lab dataset |

### 7.4. After Action Review (AAR)

Immediately after the session, the controller runs a 15–30 minute debrief. The AAR must answer:

1. Which objectives were met or missed, backed by which evidence IDs or observations?
2. Which decisions reduced impact? Which introduced unnecessary disruption risk?
3. Which steps stalled due to missing permissions, logs, processes, or contacts?
4. Were any initial hypotheses disproven as new data emerged?
5. Which lessons translate into concrete changes with owners, deadlines, and re-tests?

Write good findings in the format **observation → consequence → recommendation → owner → verification**, e.g.: "Unable to query historical leases for 8 minutes → delayed asset confirmation → build timestamped IPAM query → SOC team → re-run IP-change inject to verify."

## 8. Performance Measurement and Scoring

### 8.1. Distinguishing Measurement Intervals

Record timestamps in UTC and agree on conventions before the exercise:

- **Time to detect:** from first in-scope event to when the signal is detected by system/team; specify whether measuring automated alert or human awareness.
- **Time to acknowledge:** from alert to when an analyst acknowledges and takes ownership.
- **Time to triage:** from acknowledgment to a justified priority decision.
- **Time to contain:** from isolation decision to proven control effectiveness.
- **Time to recover:** from containment effectiveness to meeting recovery criteria.
- **End-to-end duration:** from first event to approved closure timestamp.

Using the illustrative timeline 09:03 (event), 09:07 (alert), 09:10 (ack), 09:19 (triage), 09:37 (containment active), 10:55 (recovery):

| Single-Scenario Metric | Calculation | Result |
|---|---|---|
| Time to detect | 09:07 − 09:03 | 4 minutes |
| Time to acknowledge | 09:10 − 09:07 | 3 minutes |
| Time to triage after ack | 09:19 − 09:10 | 9 minutes |
| Time to contain after decision | 09:37 − 09:19 | 18 minutes |
| Time from containment to recovery | 10:55 − 09:37 | 78 minutes |
| Total end-to-end duration | 10:55 − 09:03 | 112 minutes |

These figures are **durations** of one exercise run. Only use the terms MTTD/MTTC/MTTR after defining exact start/end points and averaging across enough incidents; MTTR has multiple definitions across organizations.

### 8.2. 100-Point Evaluation Rubric

| Competency Group | Max Points | Verifiable Criteria |
|---|---:|---|
| Detection & intake | 15 | Ticket has accurate scope, timestamps, and owner |
| Analysis & scoping | 20 | Multi-source correlation; separates fact/hypothesis; finds asset and impact |
| Decision-making / containment | 20 | Appropriate scope chosen, approved, rollback planned, efficacy verified |
| Evidence management | 15 | Manifest, hashes, sources, timezone, and chain of custody |
| Coordination & comms | 10 | Clear roles, factual SITREPs, and scheduled updates |
| Recovery & monitoring | 15 | Root cause or residual risk addressed, health checks, approvals, recurrence watch |
| AAR & improvement | 5 | At least one concrete action with owner and re-test |
| **Total** | **100** | Do not award points simply because a controller "said it's done" |

Evaluators should tie evidence to each item, such as ticket IDs, rule activation timestamps, dashboard links, or evidence IDs. **Score decision quality and explainability**, not raw minutes. A team may be slower precisely because it properly checked business impact.

## 9. Time Plan for an Exercise Session

| Window | Activity | Output |
|---|---|---|
| Pre-exercise | Confirm EX-PLAN, ROE, permissions, on-call roster, data, and backups/snapshots | Start criteria met |
| 00–10 min | Quick briefing, role assignments, comms channels | Roster and readiness status |
| 10–35 min | Alert + DNS/Flow/DHCP/EDR queries | Ticket, timeline, hypotheses, and scope |
| 35–65 min | Risk debate, containment approval, and verification | Decision log, rule change, verification results |
| 65–95 min | Remediate cause and restore simulated service | Health checks, service state, residual risk |
| 95–120 min | SITREP, quick review, artifact collection | Draft AAR and action backlog |
| Post-exercise | Full AAR, improvements, deadline assignment, re-test | Scorecard report and remediation plan |

Depending on goals, the 15–30 minute debrief can be split into its own session to avoid cutting investigation time short. The goal of an exercise is **not to finish every branch within 120 minutes**; a team that knows when to pause and clearly communicate unresolved risks can still score well.

## 10. Common Mistakes and How to Detect Them

| Mistake | Indicator | How to Improve |
|---|---|---|
| Concluding intrusion from one rule or alert | Report says "data leaked" without corroborating source | Separate fact/hypothesis/unknown; require listing needed evidence |
| Equating IP with user | Checking current IP only, ignoring historical leases/NAT/VPN | Correlate by timestamp, asset, MAC, user, and NAT path |
| Overly broad blocking | Whole VLAN isolated; other services lose DNS | Assess narrow scope, dependencies, and rollback plan |
| Losing evidence | Screenshots only; no raw files/hashes/timestamps | Evidence manifest, access policy, and custody handover |
| Skipping containment verification | Firewall rule added but flows take another path | Check rule hits, secondary telemetry, alternate paths, and app tests |
| Missing cloud/VPN | Only inspecting office perimeter firewalls | Trace flow from endpoint to VPC/VNet, VPN, proxy, and SaaS |
| Unsynced clocks | DNS/EDR/firewall show conflicting timelines | Enforce UTC, check clock skew and ingest delay |
| Missing scheduled updates | Ticket has logs but decision-makers lack SITREPs | Set fixed SITREP cadence and accountable owner |
| Rushed recovery | Alerts stopped so rules are deleted immediately | Require remediation evidence, health checks, and monitoring |
| Actionless AAR | "Need better coordination" with no owner | Convert into measurable improvement tickets with deadlines and re-tests |

## 11. Practice Drills and Self-Assessment Questions

### Drill 1 — Evidence-Based False-Positive Handling

The controller gives only: "Client-45 had 135 UDP/53 flows to 198.51.100.53 in 5 minutes." Record **three hypotheses**, **three data sources to check**, and **one interim decision**.

**Reference hints:** application changed resolver, anomalous software traffic, wrong IP mapping; check DHCP lease + DNS/EDR config + firewall/NDR; increase monitoring or apply narrow egress block after impact check. Never assume flow count proves exfiltration.

### Drill 2 — Containment Under Business Constraints

The suspected host runs a critical job while process inspection is pending. Write a brief decision log covering priority, evidence sources, narrowest effective containment option, potential impact, approver, rollback conditions, and verification method.

**Pass criteria:** learner balances threat severity against service continuity rather than picking an action merely because it is fast.

### Drill 3 — Proving Recovery

The firewall rule is active and SIEM shows zero new alerts for 10 minutes. Is that enough to close the incident? List at least four checks to complete.

**Reference hints:** verify telemetry is still healthy; inspect DNS/egress flows on an independent source; confirm root-cause fix or approved residual risk; run health checks; document approvals, observation window, and reopen triggers.

### Drill 4 — Missing Telemetry Branch

A NetFlow collector loses data while DNS and firewall logs remain intact. Describe how to report the evidence gap, compensating data, conclusion confidence, and one post-exercise improvement.

**Pass criteria:** does not equate sensor silence with "zero traffic"; provides pipeline verification steps and remediation ownership.

### Drill 5 — Writing an Actionable AAR Item

Given: "Alert fired at 09:07; device owner wasn't identified until 09:19 due to missing historical DHCP query." Write an AAR entry using observation → consequence → recommendation → owner → verification.

**Example answer:** "Took 12 minutes to confirm asset due to manual lease lookup → delayed triage → add event_time-indexed DHCP correlation query in SIEM → SOC platform owner → test with an IP-reassignment inject before the next drill cycle."

## 12. Delivery Checklist

- [ ] EX-PLAN, scope, permissions, stop conditions, and accountable leads are clear.
- [ ] Alerts and logs cite sources, UTC timestamps, asset details, and separate hypotheses.
- [ ] Investigation correlates independent sources and documents areas with insufficient data.
- [ ] Containment decisions capture rationale, approval, scope, rollback plan, and effectiveness verification.
- [ ] Evidence is stored with access control, IDs, hashes (for files), and handover records.
- [ ] System recovery is tested; service owner signs off on recovery criteria.
- [ ] Appropriate SITREPs distinguish known facts from unproven claims.
- [ ] Evaluators record timestamps, evidence, decision quality, and collateral impact.
- [ ] AAR specifies findings, remediation actions, owners, deadlines, and verification in the next exercise.

A network incident response exercise succeeds when the team **proves** its ability to coordinate, justify decisions with data, limit impact scope, and turn lessons into re-testable improvements. Completing technical commands is only part of the result; decision records, service state, and evidence quality reveal whether the organization is truly ready for a real incident.
