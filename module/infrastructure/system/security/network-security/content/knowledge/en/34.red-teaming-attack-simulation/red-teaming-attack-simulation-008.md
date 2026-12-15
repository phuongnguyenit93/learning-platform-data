# Measuring SOC Detection Capability

## 1. Context and Objectives

Within the **Red Teaming and Network Attack Simulation** chapter of **SECURITY_NETWORK_SECURITY**, this lesson focuses on the question: *when a threat behavior occurs inside a protected network, does the Security Operations Center (SOC) observe it, raise an accurate alert, understand its severity, and respond fast enough?*

Network security spans multiple defensive layers: network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, cloud networking, traffic collection, and intrusion monitoring. Each layer produces different traces. A detection test must measure the entire path of those traces—from simulated behavior to human analyst—rather than merely checking whether a SIEM rule is enabled.

After this lesson, learners can:

- Define scope and detection hypotheses for an authorized red-team or purple-team scenario.
- Build a **ground truth** dataset and test matrix linking attack techniques, telemetry sources, and expected SOC outcomes.
- Distinguish **observability (visibility)**, **detection capability**, **alert quality**, **triage capability**, and **response capability**.
- Calculate and interpret detection coverage, precision, recall, false positive rate, MTTD, MTTA, and supporting metrics.
- Diagnose root causes of misses, propose improvements, and run regression tests without impacting production systems.

**Testing scope:** use only organization-approved environments, accounts, data, and scenarios. Examples below use synthetic records or benign lab actions; the objective is evaluating defensive capability, not exploiting systems.

## 2. What Does It Mean for the SOC to Detect?

The SOC combines people, processes, and technology to collect events, analyze threat indicators, investigate, and coordinate response. A system with abundant logs does not necessarily detect well; a system firing many alerts does not necessarily help analysts decide.

Typical processing pipeline:

~~~mermaid
flowchart LR
    A["Simulated behavior\n(with ground truth)"] --> B["Devices & sensors\nFW / DNS / VPN / IDS / Cloud"]
    B --> C["Collect & normalize\ntelemetry"]
    C --> D["Correlation / rules / analytics\nSIEM - NDR - EDR"]
    D --> E["Contextualized alert"]
    E --> F["SOC triage & confirmation"]
    F --> G["Investigation / escalation\n/ response"]
    A -. "Empirical comparison" .-> H["Scorecard & evidence"]
    B -.-> H
    D -.-> H
    F -.-> H
    G -.-> H
~~~

Evaluate each layer separately:

| Layer | Question | Evidence |
| --- | --- | --- |
| **Prevention** | Did the firewall, segmentation, or IPS block the action? | Allow/deny decisions, policy ID, block events |
| **Visibility** | Did the behavior generate telemetry at the measurement point? | Raw events, authorized PCAPs, source/dest fields |
| **Detection** | Did tools emit a signal or alert matching the hypothesis? | Alert ID, rule ID, alert timestamp, involved entities |
| **Triage** | Did an analyst recognize the noteworthy alert and classify it accurately? | Case, classification, priority level, analysis notes |
| **Response** | Did the SOC act/escalate per runbook within target deadlines? | Acknowledgement, ticket, approved actions |

**Example:** An unauthorized connection is blocked by the firewall. That proves the preventive control worked. If the block record never reaches the SOC or fails to produce the expected signal, you cannot conclude the SOC detected it. Conversely, an alert fired that nobody claims or handles does not prove effective SOC operations.

### 2.1. Common Data Sources in Network Security

| Network Layer | Typical Telemetry | Common Limitations |
| --- | --- | --- |
| Firewall, ACL, segmentation | Source/destination IP, port, action, rule, zone | Missing east–west traffic, deny-only logging, NAT stripping identity links |
| IDS/IPS and NDR | Signatures, flows, protocols, anomalies, sessions | Sensor placement misses traffic; encryption reduces payload visibility |
| DNS | Queries, responses, resolvers, clients, timestamps | DNS-over-HTTPS/DoT bypassing managed resolvers; caching; missing client identity |
| VPN/ZTNA, NAC, auth | Logins, devices, users, risk scores, authorization outcomes | User-to-IP mappings shift; sessions span multiple addresses |
| Proxy, API gateway, load balancer | HTTP metadata, domains, URIs, statuses, request IDs | Missing request IDs across tiers; uneven log ingestion |
| Wi-Fi and switches | Associations, 802.1X, APs, VLANs, ports | Missing roaming history, unsynchronized clocks |
| Cloud VPC/VNet, Kubernetes | Flow logs, audit trails, security-group changes, workload IDs | Selective logging enabled; ephemeral resources; export latency |
| Endpoint and identity | Processes, hosts, accounts, device posture | Does not cover network appliances/IoT; requires correlation with network logs |

Not every environment has all these sources. Test matrices must reflect **actual architecture and coverage**, noting clearly where only metadata exists or sensors are absent.

## 3. Designing Tests: Start with a Verifiable Hypothesis

A vague request like "test if the SOC sees unusual behavior" is hard to measure. Formulate hypotheses stating trigger conditions, observation points, detection logic, expected outputs, and time limits.

**Sample hypothesis:**

> When multiple denied connections occur from the same source device to distinct service ports on a single target within 5 minutes in the lab zone, the firewall forwards complete logs to the monitoring platform and the SOC receives a "suspected service discovery" alert containing source IP, destination IP, time range, and rule ID within 10 minutes.

This is a *hypothesis*, not yet a result. Conclusions follow only after collecting test events, logs, alerts, and timestamps.

### 3.1. Ground Truth Dataset

**Ground truth** is maintained by the testing team independently of the alerting engine. At minimum, record:

- **scenario_id, execution_id:** identifiers for the scenario and specific run to prevent mixing runs.
- **Technique / tactic:** purpose and simulated behavior; reference MITRE ATT&CK where appropriate.
- **Authorized scope:** environment, sources/targets, time window, lead operator, impact bounds, and stop conditions.
- **Timestamps:** UTC start/end; clock synchronization status; timestamp semantics of each system.
- **Expected traces:** logs, sensors, fields, rules/analytics, and thresholds; one scenario may yield multiple signals.
- **Success criteria:** exact conditions to count as detected, triaged, and responded—e.g., alert must carry asset identity.
- **Negative control data:** similar benign activities to evaluate false-positive levels.
- **Actual evidence:** event IDs, PCAP hashes if any, alert IDs, case/ticket IDs, response timestamps, verifier.

If a test does not run as planned or ground truth is unreliable, mark it **INVALID_TEST** and re-run. Never turn test-harness failures into SOC failures.

### 3.2. Sample Scenario Matrix

The table below illustrates defensive hypotheses. Every activity is simulated under lab control or replayed from synthetic records.

| ID | Simulated Scenario | Observation Sources | Expected Detection |
| --- | --- | --- | --- |
| RT08-01 | Multi-port probing traffic inside test segment (ATT&CK T1046) | Firewall denies, NDR/IDS, NetFlow | Service-scan alert with source, destination, and port count |
| RT08-02 | Periodic DNS queries to a dedicated test domain | DNS resolver, NDR | Periodic DNS signal with context and exclusion support |
| RT08-03 | Test VPN login under predefined risk conditions | VPN, IdP, ZTNA | Anomaly alert tied to user and device |
| RT08-04 | East–west connection to segmented zone denied by policy | Internal firewall, switch flows | Policy-accurate block log; alert if scenario requires alerting |
| RT08-05 | Periodic HTTP metadata tagged as simulation | Proxy, NDR | Repeated-connection signal above threshold, independent of test tag |
| RT08-06 | Security group modification on lab cloud resource | Cloud audit logs, SIEM | Critical config-change alert with actor and resource ID |

**Candidate signals** (multiple ports, periodic queries, unusual logins) do not by themselves prove an attack. Well-tuned rules add asset context, baselines, reviewed allowlists, and corroborating evidence to avoid alerting on maintenance scans, health checks, or valid admin tasks.

### 3.3. Safety Conditions and Measurement Fairness

Before execution, confirm authorization scope, test window, maximum load, contacts, and stop mechanisms. Use dedicated test accounts, IP ranges, domains, and devices; **never** use real customer data to trigger sensitive events. For scenarios difficult to execute safely, use synthetic logs/PCAPs or security-tool simulation features.

Both measurement modes have value, yet must stay distinct:

1. **Informed exercise:** the SOC knows a simulation wave will occur; suitable for engineering validation, rule tuning, and workflow checks.
2. **Blind exercise:** only the authorized control team knows the scenario; suitable for evaluating recognition and response under realistic conditions.

State the mode explicitly in reports. An informed SOC team responds differently than a routine shift; never compare two runs directly as if conditions were identical.

## 4. End-to-End Measurement Process

### Step 1. Freeze Scope, Objectives, and Baselines

Record rule versions, log collection configs, connectors, retention settings, segmentation configs, timezones, and sensor uptime. Capture pre-test environmental baselines: background traffic, typical alert volume, backlog, and on-shift analysts. This separates simulated signals from incidental system changes.

Set target deadlines per outcome: e.g., **alert within 10 minutes**, **acknowledge within 15 minutes of alert**, **escalate within 30 minutes if high severity**. These are illustrative only; real thresholds must align with organizational SLAs and risk tolerance.

### Step 2. Verify the Telemetry Pipeline Before Evaluating Rules

Check NTP sync, event time, ingest time, IP/port formats, hostnames, user IDs, workload IDs, NAT mappings, and zone fields. Run one easily recognizable lab event and trace its event ID from sensor to log store/SIEM. If logs fail to arrive, record a visibility failure and diagnose before testing rules. Never treat data existing on a sensor as proof the SIEM received it.

Each logging point should capture milestones:

- **t0:** simulated behavior starts per ground truth.
- **t1:** sensor creates event.
- **t2:** SIEM/NDR ingests and indexes event for search.
- **t3:** first qualifying alert is generated.
- **t4:** analyst acknowledges.
- **t5:** analyst accurately classifies or escalates to responders.
- **t6:** authorized response action is executed and confirmed.

For timing analysis, convert timestamps to UTC. If only UI display times are available, note the lower precision compared to raw log timestamps.

### Step 3. Run Positive Tests and Negative Controls

A **positive test** actively generates events expected to trigger detection. For every run, record `execution_id`, inputs, and independent proof the event occurred. A **negative control** is a benign activity with similar traits that should not raise severe alerts—such as registered maintenance scans during an approved window or internal app DNS heartbeats.

Never make a `simulation=true` flag the primary trigger condition of a detection rule: that tests tag matching, not behavioral analysis. Simulation tags exist for correlation and post-exercise data cleanup.

### Step 4. Collect Evidence at Every Layer

For **every** run, verify:

1. Was the behavior successfully generated? Is there independent proof?
2. Which sensors saw it, which missed it, and why?
3. Did logs reach the destination store on time with identifying fields intact?
4. Which rule or analytic ran, and did it fire an accurate, contextualized alert?
5. Did the SOC receive, acknowledge, triage, and open a case as required?
6. If response occurred, was it authorized, executed, and verified?

When one scenario triggers 20 duplicate alerts, do not count it as 20 separate detections. Use a pre-defined evaluation unit (typically **one scenario execution**) and measure alert deduplication separately.

### Step 5. Correlate and Classify Outcomes

| Status | Interpretation |
| --- | --- |
| **DETECTED** | At least one qualifying alert links to the exact `execution_id` within the deadline |
| **DETECTED_LATE** | Accurate alert appeared after the deadline; track separately when evaluating SLAs |
| **NOT_DETECTED** | Behavior occurred, yet no qualifying alert fired before the deadline |
| **UNOBSERVABLE** | Behavior occurred, yet telemetry pipeline broke/lacked coverage; an end-to-end miss |
| **INVALID_TEST** | Scenario failed to run properly or ground truth undefined; exclude and re-run |
| **NOT_RUN** | Not tested; must not be reported as pass or fail |

**UNOBSERVABLE** must count as a failure when measuring live end-to-end detection capability. However, if a study evaluates only rule logic over available logs, track telemetry-missing samples separately and disclose the exclusion transparently. Never silently drop hard cases from the denominator.

## 5. Metrics and Formulas

### 5.1. Confusion Matrix: TP, FP, FN, TN

For a fixed evaluation unit and criteria:

- **TP (true positive):** target behavior occurred and the system accurately alerted.
- **FN (false negative):** target behavior occurred yet failed to meet detection criteria.
- **FP (false positive):** the system alerted on target behavior during a control unit lacking that behavior.
- **TN (true negative):** control unit lacked target behavior and the system did not alert.

**Denominator note:** use a consistent unit, such as labeled *asset–windows* or *scenario executions*. Never mix scenario-execution counts for TP/FN with raw alert counts for FP. TN is especially prone to inflation if every alert-free minute is counted as a negative sample; define control windows upfront.

| | Target Behavior Present | Target Behavior Absent |
| --- | ---: | ---: |
| System Alerts | TP | FP |
| System Silent | FN | TN |

Formulas:

\[
\text{Recall (Detection Rate)}=\frac{TP}{TP+FN}
\]

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

\[
\text{False Positive Rate}=\frac{FP}{FP+TN}
\]

\[
F_1=2\times\frac{\text{Precision}\times\text{Recall}}{\text{Precision}+\text{Recall}}
\]

If a denominator is 0, report **N/A**; never force 0 or 100%. With small sample sizes, always publish both numerator and denominator. High precision achieved by catching only 1 obvious case while missing everything else still reflects poor coverage; always examine Precision *alongside* Recall.

### 5.2. Separate Coverage by Layer

**Scenario detection coverage** = valid scenarios meeting detection criteria / total valid in-scope scenarios.

**Telemetry coverage** = valid scenarios with required observable data / total valid scenarios requiring that data.

**Technique coverage** = techniques in chosen catalog with at least one tested and passing scenario / total techniques in chosen catalog. Publish the catalog and "pass" criteria; detecting one variant of a technique does not mean all variants are covered.

**Response SLA compliance** = actionable cases handled within SLA / eligible cases requiring response. Do not count unopened cases as successful responses; report undetected cases alongside to avoid bias.

Coverage must pair with signal fidelity: whether alerts include source, destination, user, asset, correlation graph, and investigation guidance.

### 5.3. Detection and Handling Timings

For each run with an accurate alert:

\[
TTD_i=t3_i-t0_i
\]

\[
TTA_i=t4_i-t3_i
\]

\[
TTE_i=t5_i-t3_i
\]

Where **TTD** (time to detect) spans from behavior start to qualifying alert; **TTA** (time to acknowledge) spans from alert to claim; and **TTE** here spans from alert to accurate classification or escalation. Agree on definitions in the report since abbreviations vary across organizations.

**MTTD** is the mean TTD across detected runs, so always pair it with **detection rate and SLA miss rate**. A SOC catching 1 of 100 scenarios in 1 minute boasts a tiny MTTD yet poor overall capability.

Also report median and P95 TTD since distributions are often skewed. For small samples, state the percentile method (e.g., nearest-rank). Log ingestion lag is **t2 − t1**, and post-ingest detection delay is **t3 − t2**. This decomposition pinpoints bottlenecks in sensors, pipelines, or rules.

Runs without alerts represent **undetected within the observation window** (censored data). Never set TTD = 0 or substitute arbitrary infinite values into averages; include them in FN/coverage and track censored cases separately.

### 5.4. Operational Cost and Health

Other useful metrics:

- **Alert volume:** alerts per day, shift, rule type, and severity.
- **Duplicate alert rate:** share of alerts merged by scenario/asset key; helps prevent alert storms.
- **Actionable alert rate:** share of alerts carrying sufficient context and leading to valid next steps.
- **Case accuracy:** share of triage verdicts matching reviewer-approved ground truth.
- **Telemetry freshness and completeness:** log ingestion delay and rate of events missing mandatory fields.
- **Analyst workload:** cases per shift, triage duration, and backlog.

Never set KPIs like "more alerts is better." Balancing coverage, precision, and analyst effort reflects true detection capability.

## 6. Complete Calculation Example

A lab test wave pre-defines **8 windows with target behavior** and **10 negative control windows** using the same observation unit, with a **20-minute detection window**. Among the 8 positive tests, 6 generated accurate alerts within 20 minutes and 2 went undetected. Among the 10 negative controls, 2 triggered false alerts and 8 stayed silent.

| Outcome | Count | Notes |
| --- | ---: | --- |
| TP | 6 | Accurate alert within 20-minute observation window |
| FN | 2 | One lacked telemetry; one had logs yet rule failed to fire |
| FP | 2 | Two benign control windows triggered false alerts |
| TN | 8 | Eight control windows raised no alerts |

Therefore:

\[
\text{Recall}=\frac{6}{8}=75\%,\quad
\text{Precision}=\frac{6}{8}=75\%
\]

\[
\text{FPR}=\frac{2}{10}=20\%,\quad
F_1=0.75
\]

TTDs for the **six TPs**, in minutes, are 3, 5, 4, 10, 7, and 13.

\[
MTTD=\frac{3+5+4+10+7+13}{6}=7\text{ minutes}
\]

Sorted values are 3, 4, 5, 7, 10, 13; median = (5 + 7)/2 = **6 minutes**, P95 nearest-rank = **13 minutes**. If the detection SLA is **10 minutes inclusive**, only **5/6 alerts** meet SLA; the 13-minute case counts as **DETECTED_LATE** even though it is a TP within the 20-minute window. Measuring *on-time SLA recall*, timely detections are 5/8 = **62.5%**, whereas window recall is 6/8 = **75%**. Publish both criteria clearly and ensure negative controls use the same evaluation window.

Example single-case timeline (UTC):

| Milestone | Time | Interpretation |
| --- | --- | --- |
| t0 | 10:00 | Simulation starts |
| t1 | 10:01 | Firewall writes log |
| t2 | 10:02 | SIEM ingests log |
| t3 | 10:04 | SIEM fires accurate alert |
| t4 | 10:10 | Analyst acknowledges |
| t5 | 10:19 | Analyst classifies and escalates |

From the table: **TTD = 4 minutes**, **TTA = 6 minutes**, **TTE = 15 minutes**. Post-sensor ingest lag is 1 minute; ingest-to-alert delay is 2 minutes. These are observed timings, not evidence of prevention or recovery.

## 7. Hands-On: Distinguishing Signals and Alerts with Synthetic Data

Sample synthetic DNS event in a lab (using documentation addresses and a non-Internet-resolvable domain):

~~~json
{
  "event_id": "evt-rt08-002-001",
  "execution_id": "run-20261128-a",
  "scenario_id": "RT08-02",
  "event_time": "2026-11-28T03:00:00Z",
  "ingest_time": "2026-11-28T03:00:07Z",
  "event_type": "dns_query",
  "sensor": "dns-resolver-lab",
  "src_ip": "192.0.2.15",
  "query": "check.simulation.invalid",
  "rcode": "NXDOMAIN",
  "simulation": true
}
~~~

This record proves the sensor observed a DNS query. It is **insufficient** to claim beaconing, malware infection, or SOC detection. Detecting periodic behavior requires a sufficiently long time series, inter-query interval statistics, baseline comparison, and excluding maintenance/health-check tasks; followed by an alert tied to the right source and test timestamp.

Example analytic rule *in pseudocode* for RT08-01:

~~~text
INPUT: normalized firewall_logs (timestamp, src_ip, dst_ip,
       dst_port, action, sensor_id, policy_id)

FOR EACH (src_ip, dst_ip) IN sliding_window(5 minutes):
    denied_ports = distinct(dst_port WHERE action == "deny")
    IF count(denied_ports) >= threshold_for_segment
       AND src_ip NOT IN approved_scanners_for_this_window:
        EMIT alert(
            rule_id="NET-SERVICE-ENUMERATION-CANDIDATE",
            src_ip, dst_ip, port_count,
            first_seen, last_seen, sample_event_ids
        )
~~~

**Thresholds** must come from baselines and environment tuning; this pseudocode is merely a candidate detector. Never label something a "confirmed attack" without further verification. Testers evaluate three distinct points: whether the log appeared, whether the rule fired a signal, and whether the signal carried enough context for an analyst to act.

Inspecting a sample alert:

~~~json
{
  "alert_id": "soc-lab-404",
  "rule_id": "NET-SERVICE-ENUMERATION-CANDIDATE",
  "created_time": "2026-11-28T03:04:00Z",
  "src_ip": "192.0.2.15",
  "dst_ip": "198.51.100.20",
  "first_seen": "2026-11-28T03:00:00Z",
  "last_seen": "2026-11-28T03:03:20Z",
  "port_count": 18,
  "related_event_ids": ["evt-rt08-001-001", "evt-rt08-001-018"],
  "severity": "medium",
  "reason": "Multiple denied connections to distinct ports"
}
~~~

Correlate **execution_id** through ground truth, asset/IP mappings, and **related_event_ids**; never rely solely on close timestamps. Never allow test-labeling fields to become mandatory conditions in production rules.

## 8. When the SOC Misses: Diagnosing the Right Failure Layer

Use evidence to trace root causes rather than broadly concluding the SOC is weak.

~~~mermaid
flowchart TD
    A["Ground truth: did behavior occur?"] -->|No| X["INVALID_TEST: fix test"]
    A -->|Yes| B{"Sensor saw event?"}
    B -->|No| C["Blind spot: sensor placement,\nlog policy, encrypted traffic"]
    B -->|Yes| D{"Log reached analytics store?"}
    D -->|No| E["Pipeline: parser, drops,\nquotas, connectors, clocks"]
    D -->|Yes| F{"Rule fired accurate alert?"}
    F -->|No| G["Detection: filters, thresholds,\ncorrelation, field mappings"]
    F -->|Yes| H{"SOC handled adequately?"}
    H -->|No| I["Operations: routing, shifts,\nrunbooks, backlog, escalation"]
    H -->|Yes| J["PASS: store evidence\n& regression test"]
~~~

| Bottleneck | Symptom | Remeasurable Improvement |
| --- | --- | --- |
| Blind spot | No events on tested network segment | Add sensors/flow logs, adjust placement, or scope-limit conclusions |
| Data pipeline | Sensor logs exist; SIEM missing or late | Fix ingest, parsers, field mappings, retention, add log-drop alerts |
| Detection logic | Logs complete yet rule stays silent | Fix rules, thresholds, join keys; test with positive and negative data |
| Alert quality | Alert fires yet lacks source, asset, or evidence | Enrich user/asset/zone, correlation IDs, trace links |
| Triage workflow | Accurate alert closed or misclassified | Update playbooks, analyst training, escalation, SLAs |
| Response workflow | Case identified yet slow to act | Review approvals, owners, execution rights, coordination channels, drills |
| Measurement | Missing standard timestamps or unlinked `execution_id` | Improve ground truth, clock sync, matching criteria |

Every finding needs **an owner, priority, remediation plan, and retest scenario**. Tuning a rule can boost recall while raising FP; therefore always re-run negative controls before broad rollout.

## 9. Common Mistakes When Claiming "Strong SOC Detection"

1. **Equating rule count with coverage:** one rule may catch only a single behavior variant; validate with control datasets and an explicit technique catalog.
2. **Counting duplicate alerts as successes:** one scenario firing a hundred identical alerts does not prove a hundred detections; deduplicate by evaluation unit.
3. **Testing positives only:** catching every synthetic event with an overly broad rule causes severe FPs in production.
4. **Conflating prevention with detection:** a firewall dropping traffic is a prevention signal; prove logs or alerts reached the SOC if testing SOC detection.
5. **Ignoring data loss:** missing sensors or broken parsers prevent alerts from firing; tweaking rules alone fixes nothing.
6. **Failing to lock scope and windows:** alerts from prior tests or real admin work may be misattributed.
7. **Reporting MTTD of TPs only:** ignoring FNs makes the system look fast despite poor coverage.
8. **Silently dropping "unobservable" cases:** artificially inflates results by excluding telemetry-blind zones.
9. **Lacking safety conditions/consent:** tests can disrupt live systems or send analysts chasing out-of-scope assets.
10. **Skipping post-fix re-evaluation:** changes to parsers, network topology, IP mappings, cloud services, and rules can break once-working detections.

## 10. Report Template for a Testing Wave

A technical report verifiable across red team, blue team, SOC management, and platform engineers should contain:

| Field | Illustrative Content |
| --- | --- |
| Objective | Verify service-discovery alerting on the lab segment |
| Scope | Segment LAB-A to LAB-B, UTC dates/times, approved asset list |
| Mode | Announced purple team |
| Technique | ATT&CK T1046 (where matching scenario) |
| Ground truth | `execution_id`, `t0`, event generation outcome, evidence files/hashes |
| Expected | Firewall logs deny; SIEM raises alert with source/destination within 10 minutes |
| Observed | Sensor log ID, ingest `t2`, alert ID `t3`, case ID `t4`/`t5` |
| Outcome | DETECTED / DETECTED_LATE / NOT_DETECTED / UNOBSERVABLE / INVALID_TEST |
| KPIs | TP, FP, FN, TN, recall, precision, FPR, coverage, TTD, TTA, SLA compliance |
| Root cause | E.g., failed to map post-NAT `src_ip` or missing east–west logs |
| Actions | Owner fixing collector/rule/runbook, retest date, and acceptance criteria |

Store a summary table:

~~~text
test_run,scenario_id,execution_id,expected_signal,telemetry_present,
alert_id,t0_utc,t2_utc,t3_utc,t4_utc,triage_outcome,
detection_result,ttd_seconds,owner,evidence_reference
~~~

Never publish real IPs, PII, tokens, sensitive logs, or simulation methods that could harm systems. Restrict report access and evidence retention per organizational policy.

An actionable finding states clearly:

- **What was tested:** scope, run counts, sensor layers, and trigger conditions.
- **What was observed:** evidence and classifications, including failures and invalid tests.
- **Operational impact:** which scenarios risk going missed, which delays pose risk, and false-alarm levels.
- **How it will be fixed and retested:** owners, timelines, pass definitions, and accompanying negative controls.

## 11. Lab Hands-On Exercise

**Problem:** A SOC monitors a test network segment. Engineers want to evaluate log completeness and alert accuracy from firewall deny, DNS, and VPN events.

**Setup:** Use two VMs or synthetic records; UTC-synchronized clocks, lab collector/SIEM, candidate detection rules, and an approved asset list. Define three positive scenarios and at least three negative controls from normal operations. Set observation windows and SLAs before running.

**Execution:**

1. Write hypotheses and assign `scenario_id` and `execution_id` per case.
2. Generate or replay benign records; record `t0` and preserve event IDs.
3. Trace from sensor through collector to alert, recording `t1`, `t2`, `t3`; verify field completeness.
4. If analysts participate, record `t4` and `t5`, verifying triage against runbooks.
5. Score outcomes against ground truth, build a confusion matrix in a single unit, and compute metrics with full denominators.
6. Pick one FN or FP, identify root cause, fix config/rule in the lab, and re-run both positive and negative controls.

**Acceptance criteria:** includes a ground-truth table, traceability from `execution_id` to evidence, separation of visibility/detection/triage, published hit *and* miss rates, latency breakdown, one implemented improvement, and one retest confirming FPs did not spike unreasonably.

## 12. Self-Check

**Question 1.** An IPS blocks a suspicious connection yet the SOC receives no alert. Should this count as a TP for the SOC?

**Answer:** No, if criteria require an alert reaching the SOC. Record **prevention success** separately, then inspect sensors/pipelines/rules to learn why no qualifying detection fired.

**Question 2.** Out of 20 valid positive tests, 12 alert accurately, 5 lack logs, and 3 have logs without firing alerts. What is end-to-end detection recall?

**Answer:** TP = 12; FN = 5 + 3 = 8; recall = 12/20 = **60%**. The five cases missing logs are blind spots, still counting as end-to-end failures.

**Question 3.** After changing a rule, MTTD of detected cases drops from 8 to 3 minutes, yet recall drops from 80% to 30%. Can we conclude the SOC improved?

**Answer:** Not yet. Alerts arrive faster on the detected subset, yet far more cases are missed. Compare recall, precision, FN, FP, SLA attainment, and operational cost across the same test suite.

**Question 4.** A behavior is simulated properly yet produces zero logs because the sensor sits only at the Internet gateway while traffic flows east–west. What is the priority change?

**Answer:** Fix **visibility**: add appropriate east–west observation sources, verify log collection scope and telemetry routing, and only then re-evaluate rules.

**Question 5.** Why are negative controls needed when testing a rule for periodic DNS queries?

**Answer:** Many legitimate apps query periodically. Without controls, it is hard to tell whether the rule detects risky activity or simply false-alarms on normal heartbeats.

---

**Key takeaway:** SOC detection capability is an outcome measured across an evidence chain: **ground-truth behavior → telemetry → contextualized alert → accurate triage → adequate response**. Every testing cycle must publish exact denominators, pass criteria, latencies, misses, and improvement plans so conclusions hold technical and operational value.
