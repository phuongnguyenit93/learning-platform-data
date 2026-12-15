# Alert Severity

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** IDS and IPS  
> **Topic:** How to understand, normalize, calibrate, and use **alert severity** to prioritize analysis, response, and monitoring of network security events.

## Learning Objectives

After this lesson, learners will be able to:

1. Clearly distinguish **severity**, **confidence**, **risk**, **priority**, **impact**, and **handling status** of an IDS/IPS alert.
2. Explain why the same IDS signature can carry different severity depending on asset, network zone, observed behavior, and corroborating evidence.
3. Design a consistent severity scale, mapping data from sensors/IPS/WAF/NDR/SIEM without assuming all vendors share the same numeric ordering.
4. Perform contextual alert triage across segmentation, firewalls, VPNs, DNS, Wi-Fi, cloud flow logs, identity, asset criticality, and behavior chains.
5. Distinguish attack indicators, successful exploitation, IPS blocking actions, and likely false positives.
6. Establish correlation, deduplication, enrichment, escalation, tuning, testing, and audit rules to curb *alert fatigue* without hiding real risk.

## 1. Why Does Alert Severity Matter?

An **IDS (Intrusion Detection System)** detects and emits alerts when observing events or traffic patterns showing security-relevant indicators. An **IPS (Intrusion Prevention System)** can also enforce blocking actions per policy and placement, such as dropping a packet or rejecting a flow.

A monitoring platform can generate thousands of alerts daily: connections to closed ports, unusual DNS queries, suspicious HTTP patterns, exploit-like network events, or outbound transfer signals. **Not all alerts carry equal danger.**

**Alert severity** is a label reflecting the **assessed seriousness** of an event or situation. The label may be preset by the rule engine, normalized by a SIEM, or adjusted by the SOC after adding context.

For example:

- A request probing URLs that is **blocked by a WAF/IPS before reaching the app** typically calls for different handling than a backend audit confirming unauthorized access to a sensitive file.
- An odd outbound flow from a lab test laptop warrants lower urgency than the exact same signal originating from a **domain controller**, **network management host**, or **payment workload**.
- Several individually minor alerts chained together—**VPN login → odd admin access → IAM policy edit**—can form a high-priority case.

**Severity is a decision-making tool, not absolute truth that an attack succeeded.** It must sit alongside evidence, confidence, asset type, and response policy.

## 2. Distinguishing Commonly Confused Terms

| Term | Question to Answer | Example |
|---|---|---|
| **Alert severity** | How serious is this event/case under classification policy? | `High` |
| **Detection confidence** | How confident are we that the signal truly reflects the described behavior? | `Medium confidence` because only one flow anomaly exists |
| **Asset criticality** | How critical is the impacted asset to the organization? | An IAM admin host outranks an empty demo box |
| **Impact** | If true, what is the damage or blast radius? | Customer data leak, payment service outage |
| **Likelihood** | How probable is the threat/scenario in current context? | Exploitation indicators present and system exposed |
| **Risk** | What is the combined risk given likelihood, impact, and existing controls? | High risk even though raw alert was "medium" |
| **Response priority** | Which item should the on-call team handle first with current resources? | `P1` handled immediately |
| **Disposition / status** | What is the current conclusion and handling progress? | `New`, `Investigating`, `Benign`, `Confirmed`, `Closed` |
| **IPS action** | What did the device actually do to the traffic? | `Alert`, `Drop`, `Reject`, per platform |

**Do not equate:**

- `High severity` **does not mean** high detection accuracy.
- `High confidence` **does not mean** severe impact; a minor misconfiguration can be confirmed with 100% certainty.
- `IPS dropped` **does not mean** every stage of an attack chain was stopped.
- `P1` is an operational SOC response tier; it is **not necessarily** identical to a sensor's severity label.
- `Closed as false positive` describes an investigation conclusion, **not** a severity level.

### Intuitive Example

Two alerts share the signature "unusual connection on TCP 443":

- **A:** A workstation in the lab calls a simulated endpoint approved by the SOC; no sensitive data present. Signal is real, context is benign.
- **B:** A production database forbidden from Internet access initiates outbound traffic to an unapproved target immediately after an odd admin login. Multiple independent signals exist; urgent investigation is needed.

The signature name is identical, yet **case-level severity** should not be the same.

## 3. From Rule Severity to Incident Severity

An IDS/IPS usually assigns a priority or severity **tied to the rule/signature**. Monitoring platforms can then adjust it using **enterprise context**.

```mermaid
flowchart LR
    A["Packet / Flow / DNS / HTTP event"] --> B["IDS/IPS rule match"]
    B --> C["Raw alert + rule metadata"]
    C --> D["Normalize severity / category / action"]
    D --> E["Enrich asset / identity / zone / threat intel"]
    E --> F["Correlate multiple signals and assets"]
    F --> G["Case / incident severity"]
    G --> H["Response priority & owner"]
    H --> I["Triage / Containment / Review"]
    I -. "Feedback, false-positive analysis" .-> D
```

Separate three tiers to prevent confusion:

1. **Rule severity / priority:** How dangerous the rule author or vendor considers the pattern generally.
2. **Event severity:** How the SIEM/NDR scores a specific occurrence after inspecting source, destination, IPS action, visibility, and related signals.
3. **Case/incident severity:** How the SOC rates the **overall situation**, confirmed or plausible impact, affected asset count, and response urgency.

An event can start as `Low` and escalate to `High` after correlation. Conversely, a `High` signature alert may be deprioritized once verified as an approved test.

**Never overwrite original values.** Keep `original_severity`, `normalized_severity`, `case_severity`, rationale for changes, and applied policy/version side by side.

## 4. Reference Severity Scale

Many SOCs use four or five tiers. Below uses **Informational, Low, Medium, High, Critical**; this is an **illustrative design scale**, not a mandatory standard across all IDS/IPS tools.

| Severity | Suggested Operational Meaning | Relative Example | Handling Direction |
|---|---|---|---|
| **Informational** | Observation aiding baseline awareness; no clear signs of impact | Legitimate communication flow or known policy event | Log, aggregate trends |
| **Low** | Weak signal or minimal impact; no clear evidence of a dangerous chain | Isolated probe blocked on a test asset | Queue for review, enrich context |
| **Medium** | Credible indicator requiring investigation; impact unknown or limited scope | Repeated attempts to unapproved ports on internal network | Triage, verify owner and asset |
| **High** | Significant threatening behavior on critical assets, or corroborated evidence | Production workload contacts unapproved target alongside identity anomaly | High-priority investigation, assess isolation |
| **Critical** | Confirmed or strong evidence of severe impact, wide scope, or lost control of privileged assets | Confirmed unauthorized IAM edit paired with lateral spread indicators | Trigger formal incident coordination |

**Note:** A `Critical` incident can arise even when the original signature was not marked `Critical`. Conversely, do not assign `Critical` solely because bytes look like an exploit without verifying asset, action, and evidence.

### Parameters an Organization Should Define

- Level names, definitions, colors/numbers if used, and **exact ordering**.
- Distinction between **event severity** labels and **incident severity** labels.
- Who may raise/lower severity, under what conditions, and decision logging.
- Rules incorporating data classification, service criticality, and affected system count.
- Thresholds for paging on-call, incident commanders, legal/privacy teams, and leadership where appropriate.
- When to re-evaluate severity as new evidence arrives.

## 5. Vendor Mapping: Watch the Numeric Order

Each engine or schema can use **different numeric scales and directions**. For instance, many IDS tools include fields named `priority` or `severity` with integer values whose meaning must come strictly from that source's documentation and config version.

**Dangerous mistake:** Assuming "larger number = more severe" and merging feeds. Some systems use **smaller numbers for higher priority**, while others do the exact reverse.

| Source | Attributes to Look For | Safe Handling |
|---|---|---|
| Signature IDS/IPS | Rule ID, classification, priority/severity, message | Keep raw number and map with documented source/version |
| WAF | Rule ID, action, anomaly score, severity metadata | Do not equate WAF anomaly score with incident severity |
| NDR / behavioral detection | Score/confidence, category, entity | Separate model confidence from impact |
| SIEM | Normalized severity, risk score, incident priority | Verify mapping and correlation rules generating the new level |
| Endpoint/EDR | Detection severity, disposition, device criticality | Join by endpoint identity, not IP alone |
| Cloud security findings | Provider severity, resource importance, status | Map by finding type and actual resource |
| CVE/CVSS context | Vulnerability severity score | **Never** treat CVSS score as proof exploitation occurred |
| Firewall logs | Allow/Deny/Drop, rule, zone | Policy action alone cannot determine severity |

Hypothetical data record:

```json
{
  "sourceProduct": "Example-IDS",
  "sensorId": "sensor-dmz-01",
  "eventId": "evt-demo-0007",
  "signatureId": "demo-2107",
  "signature": "Suspicious outbound connection pattern",
  "originalPriority": 2,
  "priorityMeaning": "vendor-defined",
  "normalizedSeverity": "medium",
  "ipsAction": "alert",
  "srcIp": "10.20.10.21",
  "destIp": "203.0.113.77",
  "destPort": 443,
  "protocol": "TCP"
}
```

This is **not** an official schema for Suricata, Snort, or any specific product. Values are learning data. IP `203.0.113.77` belongs to a documentation range, not a real threat indicator.

### Illustrative Normalization Rules

```yaml
severityMapping:
  source: "Example-IDS"
  mappingVersion: "1.0"
  # Values below are hypothetical conventions, NOT a universal
  # table across all IDS, IPS, or product versions.
  originalPriority:
    1: high
    2: medium
    3: low
  unknown: needs_review
preserveOriginalFields: true
```

When ingesting into a SIEM, test mapping order, out-of-range values, null fields, new rules, and signature update versions. Every mapping edit should have tests catching accidental **Low/High inversions**.

## 6. Evidence- and Context-Driven Severity Assessment

To evaluate severity accurately, review at least six groups of information:

1. **Detection signal:** which signature or behavior, source detector, and whether the rule is tuned.
2. **Enforcement state:** did IDS only alert, or did IPS drop a packet, reject a session, or let the connection continue?
3. **Impacted asset:** production/staging, sensitive data, administrative privilege, business role.
4. **Location and boundary:** Internet → DMZ, user → data, guest Wi-Fi → management, cloud workload → control plane.
5. **Corroborating evidence:** do DNS, flow logs, proxy, VPN/IdP, WAF, EDR, endpoint, app, and IAM audits agree?
6. **Impact and scope:** completely blocked, one host affected, or multiple assets and sensitive data involved?

### Example: Same Signature, Different Urgency

| Observation | Added Context | Initial Triage Assessment |
|---|---|---|
| One path traversal request blocked by WAF | Demo endpoint, no backend access or file reads | Low/Medium depending on policy |
| Many traversal requests to public website | High frequency, multiple sources, exploit success unclear | Medium; check trend and targets |
| Traversal request bypasses WAF | Backend file audit shows out-of-root sensitive file read | High/Critical based on data and impact |
| Odd outbound connection from database | Data zone forbidden from Internet, flow permitted | High; investigate egress path |
| DNS query to rare domain | Part of authorized test, no other indicators | Informational/Low |
| Suspicious DNS query + odd admin login | Same workload, close timestamps, plus cloud IAM edit | High/Critical pending verification |

These are **analytical illustrations**, not universal auto-escalation/de-escalation rules. Being blocked by WAF/IPS reduces risk at one boundary, yet **does not prove** other hosts are clean or attackers lack alternate paths.

## 7. An Explainable Priority Scoring Model

**Risk-based triage** can help order queues. An illustrative model scores factors from 1–5:

- `T` — **Threat evidence:** behavioral threat strength (1–5).
- `A` — **Asset impact:** damage if asset is compromised (1–5).
- `E` — **Exposure / reachability:** path to asset and exposure scope (1–5).
- `C` — **Confidence:** detection reliability (1–5).

Example queue-ordering score (not an industry formula):

\[
S = 0.35T + 0.35A + 0.15E + 0.15C
\]

| Illustrative Case | T | A | E | C | Score S | Interpretation |
|---|---:|---:|---:|---:|---:|---|
| External scanner blocked in lab | 2 | 1 | 2 | 4 | 1.95 | Usually low; monitor trend |
| Production backend calls unfamiliar target | 4 | 4 | 4 | 3 | 3.85 | Needs rapid investigation |
| Sensitive file read without auth confirmed in audit | 5 | 5 | 4 | 5 | 4.85 | Very high priority |

**Do not turn scores into absolute decisions.** Events involving regulatory impact, human safety, lost control of privileged accounts, or widespread outages may trigger **mandatory overrides** even if a formula yields a moderate score.

Pseudo-policy example:

```text
IF confirmed_unauthorized_privileged_change
   OR confirmed_sensitive_data_exposure
   OR multiple_critical_systems_affected:
    case_severity = CRITICAL or HIGH according to incident policy
ELSE:
    calculate triage_score from validated evidence and asset context
    apply documented severity mapping
    require analyst review for ambiguous or missing evidence

ALWAYS:
    preserve original detection severity
    record rationale, reviewer, timestamp and rule version
```

This table and formula aim to **teach how to design explainable policies**. A real SOC must calibrate against live data, formal tier definitions, and checks for missed high-impact cases.

## 8. Correlating Signals Across Network Defense Layers

Severity should not rely on a single sensor when related context is available.

```mermaid
flowchart TB
    IDS["IDS / NDR alert"]
    FW["Firewall / Network flow"]
    DNS["DNS resolver / Proxy"]
    VPN["VPN / NAC / Wi-Fi identity"]
    APP["WAF / App / DB audit"]
    CLOUD["Cloud IAM / Control plane"]
    ASSET["Asset inventory / Criticality"]
    SIEM["SIEM correlation + entity resolution"]
    CASE["Case severity + priority"]
    IDS --> SIEM
    FW --> SIEM
    DNS --> SIEM
    VPN --> SIEM
    APP --> SIEM
    CLOUD --> SIEM
    ASSET --> SIEM
    SIEM --> CASE
```

### Value of Each Source

| Source | Questions It Answers | Limitations |
|---|---|---|
| **Firewall / flow** | Which zones did the connection cross; allowed or denied? | Does not validate payloads or app permissions |
| **DNS resolver** | Which domains did the host/client query? | Caching, DoH/DoT, direct IPs, alternate resolvers |
| **VPN / NAC / Wi-Fi** | Which user or device held the IP/zone at that time? | IP churn, NAT, short sessions require time-accurate mapping |
| **WAF** | Which HTTP request was blocked and to which endpoint? | Requires HTTP decryption/visibility; prone to FPs |
| **EDR** | Which process opened the connection; what host behavior occurred? | Not all hosts are managed with telemetry |
| **Application/DB** | Business actions, authz results, and affected data? | Requires proper auditing without logging secrets |
| **Cloud audit** | Were IAM roles, resource policies, or control plane modified? | Log sources vary in latency and coverage |
| **Asset inventory** | Is the asset production, what data does it hold, who owns it? | Data goes stale without continuous maintenance |

**Be careful joining on IP:** under NAT, DHCP, proxies, and Kubernetes, one IP can represent many workloads or users over time. Correlate using **timezone-aware timestamps**, session IDs, process IDs, workload identities, device identities, and reliable join keys.

## 9. Typical Alert Severity Scenarios

### 9.1 Reconnaissance / Port Scanning

An IDS reports connections across multiple ports. The signature reflects probing behavior, yet cannot prove target compromise.

**Triage:**

- Which asset is targeted—Internet-exposed or internal-only?
- Is the source a registered scanner, test team, or vulnerability management tool?
- Did the firewall deny traffic, or were connections accepted?
- Are there follow-on failed/successful logins, exploits, or state changes?

A scan inside a lab network may be Low; the same activity from a **guest VLAN into the management zone** paired with successful sessions and wrong permissions demands Higher severity.

### 9.2 Unusual DNS

IDS/NDR spots strange DNS patterns or heavy queries to specific hostnames. While some relate to **DNS tunneling**, others come from software telemetry, CDNs, service discovery, or test tools.

**Do not infer "long domain = malicious."** Check query cadence, record types, response sizes, process identity, resolver, known destinations, and evidence of data exfiltration. Severity must rest on **verified behavior**, not QNAME length alone.

### 9.3 Web Application Exploitation Patterns

WAF/IDS flags a request with path traversal or API injection traits. If the WAF returns BLOCK and the backend never receives it, impact from that request is lower than if the backend returned out-of-scope data.

Verify *request ID → WAF decision → backend response → file/DB audit*. An HTTP `200` alone does not prove exploitation succeeded; check what the API actually executed.

### 9.4 Unusual Access to Control Plane

A standard VPN user or app workload opens connections to firewall management, the Kubernetes API, or cloud IAM. Network **reachability** does not prove permission, yet paired with unauthorized policy changes, severity rises sharply.

Add context: before/after roles, MFA, change tickets, sessions, actions, resources, and asset criticality.

### 9.5 C2 / Unusual Outbound Egress

A database needing no outbound Internet access repeatedly opens connections to an unlisted destination. IDS may flag traffic patterns while firewalls/proxies log ALLOW/DENY.

If only **blocked attempts** exist, check for real impact or alternate paths. If accompanied by an unfamiliar host process and outbound transfers, re-assess case severity upward.

### 9.6 DDoS or Connection Surge

Alerts on volumetric traffic or SYN floods threaten availability. Rate severity by **impacted services, degraded legitimate traffic, blast radius, and resilience**, not raw packet counts.

A traffic spike from a valid marketing campaign is not an attack; conversely, a moderate-rate DDoS can be severe if it saturates a fragile resource.

## 10. How Does IPS Action Affect Classification?

IPS is typically deployed **inline** in the path; IDS usually only detects/notifies. Exact behavior depends on platform, mode, fail-open/fail-closed, rule actions, and actual routing.

| IPS/IDS Event | Valid Conclusion | Invalid Conclusion from Event Alone |
|---|---|---|
| `Alert` | Sensor detected and logged a signal | Request was blocked or exploit succeeded |
| `Drop` | Packets/traffic discarded by IPS per enforcement config | Entire attack campaign stopped, or zero packets reached target |
| `Reject` | Device rejected via specific mechanism/mode | Application completely untouched by other requests |
| `Pass` | Rule/policy allowed traffic per configured logic | Traffic is safe or user is authorized |
| `Would block / monitor` | Engine evaluated condition as block-worthy in monitor mode | Traffic was actually blocked |

**Effective IPS action does not automatically reduce severity to Low.** For example, waves of sources targeting critical services—even when blocked at one boundary—may constitute a High-severity campaign due to scope and alternate-path risks.

Conversely, a `High` default-rule alert triggered by approved test traffic can be closed as benign after verification.

### Controls for Automated IPS

- Enable prevention only on tested, baselined rules with rollback plans.
- Identify traffic sensitive to drops, especially in OT/IoT, payments, and real-time systems.
- Govern fail-open/fail-closed per safety and availability requirements; test real hardware.
- Combine severity **with** confidence, asset criticality, and policy for responses—never let a single numeric label unconditionally lock down critical assets.
- Keep full audit logs showing whether the engine alerted or dropped and who/what changed modes.

## 11. False Positives, False Negatives, and Detection Confidence

A good alert balances detection power against wasted analyst time.

- **True positive (TP):** Alert accurately reflects an event within the defined detection scope.
- **False positive (FP):** Alert flags behavior matching criteria yet failing the definition of a target threat.
- **False negative (FN):** Target activity occurs without the sensor generating an alert.
- **True negative (TN):** Normal traffic accurately left unflagged.

For IDS, classification relies on **verified ground truth**. An alert catching an exploit-like probe can be a **true positive for probing** even if exploitation failed. Specify "correctly detected *what*?" before labeling TP/FP.

### Selected Metrics

\[
\text{Precision}=\frac{TP}{TP+FP}
\]

\[
\text{Recall}=\frac{TP}{TP+FN}
\]

\[
\text{False Positive Rate}=\frac{FP}{FP+TN}
\]

In live IDS/IPS operations, tracking every `FN` and `TN` is hard; metrics are typically estimated from test suites, incident reviews, or labeled samples. Never claim "99% accuracy" without defining the dataset and denominator.

**Detection confidence** should explain why: high-precision signature, two independent log sources agreeing, endpoint telemetry confirming the process, or ambiguous traffic traits. Confidence can evolve as evidence grows without necessarily moving in lockstep with severity.

## 12. Tuning Alert Severity Without Hiding Risk

**Alert fatigue** sets in when alert volume exceeds capacity or repeated alerts lack context, causing critical signals to be missed. Good tuning cuts noise **without erasing investigative trails**.

Techniques:

1. **Thresholding:** Open cases only when event counts in a window cross justified criteria.
2. **Deduplication:** Merge duplicate events sharing rule, asset, principal, time, or behavior to shrink open cases.
3. **Scoped suppression:** Silence notifications for approved activities while keeping raw events/audits per policy.
4. **Contextual allowlisting:** Recognize internal scanners, change windows, or maintenance hosts with expirations and owners.
5. **Correlation:** Escalate when multiple related signals form a sequence instead of counting raw packets.
6. **Rule tuning:** Adjust matching criteria or parsing to fit the application, testing for false positives and gaps.
7. **Severity enrichment:** Tag critical assets, privileged identities, sensitive data, and plausible impact.
8. **Periodic review:** Audit missed incidents, suspiciously silent rules, and expiring exceptions.

### What Not to Do

- **Disable an entire signature category** over one noisy application without assessing exposure gaps.
- **Downgrade all alerts in a subnet to Low**, especially if critical services live there.
- **Drop raw events** during case deduplication; that destroys behavioral timeline evidence.
- **Create permanent IP suppressions** when IPs reassign or host shared workloads.
- **Override severity without logging reasons**, making quality audits unexplainable.
- **Watch only fired alerts** while ignoring disconnected sensors or packet drops.

### Controlled Tuning Example

An approved internal scanner generates 5,000 "port scan" events during inventory hours. Proper handling:

- Verify identity, IP, ticket, scan schedule, target list, and timeframe.
- Define suppression **strictly** for that approved scanner/target/rule/window.
- Preserve total event counts and audit logs of suppression rules.
- Investigate any off-schedule, out-of-scope flows or exploit signatures.
- Re-review when scan schedules or IP addresses change.

Tuning is not "hiding alerts"; the goal is **delivering the right alert to the right person at the right time**.

## 13. Deduplication and Correlation: Events Are Not Incidents

A single host can emit hundreds of packets tied to **one** activity; conversely, one incident can span multiple hosts, users, and rules.

### Grouping Events into Cases

```text
Input: normalized IDS/IPS events

For each event:
    validate timestamp, sensor, signature, action and entity identity
    join asset inventory, zone, user/workload, authorized change windows
    group duplicates by defensible correlation keys and time window
    preserve raw event IDs and counts

    if independent evidence indicates a linked threat chain:
        create or enrich one case
        recompute case severity using impact, confidence and scope
        record why severity changed

    route case by response priority and escalation policy
```

**Correlation keys must make semantic sense.** Joining solely on IP while ignoring NAT, DHCP, Kubernetes pod churn, or VPN leases merges unrelated people/assets. Counting 10,000 alerts from one scanner does not equal 10,000 incidents; a single alert with confirmed data exfiltration can outweigh them all.

### Illustrative Correlation

| Time | Source | Event | Viewed Alone | Correlated Chain |
|---|---|---|---|---|
| 09:00 | VPN | Successful login from uncommon device | Possibly Informational | Identity anchor |
| 09:03 | IDS | Workstation → management zone on unusual port | Medium | Tied to user/device |
| 09:05 | Firewall | Several flows to admin API ALLOWED | Medium/High per boundary | Confirms reachability |
| 09:07 | Cloud audit | Same principal makes unauthorized role edit | High | Privileged action proof |
| 09:09 | EDR | Unusual process on that endpoint | High | Raises confidence and scope |

When logs corroborate the same principal and valid timestamps, case severity can escalate. **Never conclude solely from matching IPs** across shared NATs without lease data at that timestamp.

## 14. Severity-Driven Triage Workflow in the SOC

A transparent triage workflow includes:

```mermaid
flowchart TD
    A["New alert"] --> B{"Data complete and valid source?"}
    B -- "No" --> C["Tag telemetry gap / request enrichment"]
    B -- "Yes" --> D["Verify event, rule, action"]
    D --> E["Enrich asset, user, zone, criticality"]
    E --> F["Correlate with DNS, firewall, endpoint, cloud, app"]
    F --> G{"Severe impact or urgent indicators?"}
    G -- "Yes" --> H["Raise severity, trigger response workflow"]
    G -- "Unclear" --> I["Set explainable severity, gather evidence"]
    G -- "No" --> J["Deprioritize/close benign with evidence"]
    I --> K["Assign owner and SLA"]
    H --> K
    K --> L["Containment, verification, remediation, review"]
    J --> M["Feed back to detection rules / suppression"]
    L --> M
```

### Detailed Steps

**Step 1 — Verify source and data trustworthiness.** Is the sensor online? Are there packet drops, ingestion backlogs, clock skew, duplicates, newly deployed rules, or monitor-only settings?

**Step 2 — Read the event properly.** Check timestamp, event ID, signature/category, source/destination, interface/zone, protocol, action, rule priority, and raw log. Read rule logic to tell whether it detects a **communication pattern** or an **exploitation outcome**.

**Step 3 — Enrich the asset.** Determine hostname, owner, business service, environment, sensitive data, device type, IAM/service identity, and permitted network flows.

**Step 4 — Correlate evidence.** Join firewall, DNS, VPN, EDR, WAF, application, database, and cloud audits using reliable keys. Ask whether activity remained an attempt, got blocked, or led to unauthorized actions.

**Step 5 — Assign severity and priority.** Apply official rubrics; document "why High" or "why only Medium." When evidence is missing yet potential damage is huge, temporarily escalate for rapid verification per playbook.

**Step 6 — Decide response.** Where justified and authorized, consider blocking flows, isolating endpoints, revoking tokens, or activating incident response. Assess outage risk, especially for production/OT.

**Step 7 — Close and learn.** Record disposition, root cause, evidence, rule/inventory updates, false positives, detection gaps, and lessons learned.

## 15. Example Escalation Conventions and SLOs

Below are **hypothetical internal examples**, not mandatory SLAs/SLOs. Organizations must tailor targets to scale, staffing, shift coverage, compliance, and risk appetite.

| Case Severity | Sample Priority | Illustrative Triage Start Target | Coordination Path |
|---|---|---|---|
| **Critical** | P1 | Within 15 minutes when on-call triggers | Incident commander, SOC, system owner, response team |
| **High** | P2 | Within 1 hour | SOC L2/IR and asset owner |
| **Medium** | P3 | Within business day | Analyst triage, enrichment, follow-up decision |
| **Low** | P4 | Scheduled review | Trend aggregation, rule tuning, baselining |
| **Informational** | No standalone case unless policy demands | Store/aggregate | Metrics and trend detection |

**Response SLOs** measure starting investigations or defined actions, **not a promise to resolve every incident** within that window. Clarify business-hours vs. 24/7 coverage, after-hours handling, unowned assets, and auto-escalation when scope expands.

### Quality Tracking Metrics

- **MTTA:** time from alert/case creation to analyst acknowledgment; specify exact start point.
- **MTTD:** time from actual activity to detection, given reliable ground truth.
- **MTTR:** specify clearly whether response or full remediation/recovery; avoid ambiguity.
- Alert distribution by severity, on-time triage rate, and open backlog.
- FP or benign rate by rule/source once labeling criteria are defined.
- High-severity cases detected late or initially misclassified.
- Time to update severity when new evidence emerges.
- Rates of sensor telemetry loss, packet drops, and un-normalized events.

Always pair metrics with denominators and scope. **Falling alert counts do not mean improved security**; sensors could be off or suppressions overly broad.

## 16. Full Case Study: Backend DNS and Outbound Egress

**Simulated context:** Backend `billing-api` in the application zone processes payments and is allowed to reach the DB and a partner API via proxy. Normally, the workload makes no direct Internet connections. The IDS reports "anomalous outbound behavior," and the DNS resolver logs an uncommon query sequence.

### Initial Observations

```text
10:01  IDS    billing-api -> 203.0.113.55:443   signature=outbound-pattern
10:01  FW     source_zone=APP destination=Internet action=DENY rule=EGRESS-APP-01
10:02  DNS    billing-api queried example-lab.invalid  result=NXDOMAIN
10:03  SIEM   asset=billing-api environment=production criticality=high
10:04  APP    no confirmed unauthorized transaction in current audit scope
```

Address `203.0.113.55` and name `example-lab.invalid` are for simulation only. Do not treat them as real IOCs.

**Initial assessment:**

- The source is a **critical production workload**, and the flow breaks the allowlist.
- The firewall logged a **denied connection**, proving this specific outbound attempt was blocked.
- DNS queries and an IDS pattern alone do not prove C2 or data exfiltration.
- No unauthorized actions appear in current app audits, though audit completeness must be checked.

**Illustrative triage:** Flag as **High for priority investigation** due to asset criticality and anomalous outbound attempt, while recording `confidence=medium` on the C2 hypothesis until EDR/process evidence or independent indicators confirm.

### Subsequent Evidence — Two Branches

**Branch A: Benign misconfiguration**

- A new release shipped an experimental telemetry library calling an unapproved endpoint.
- The owner and change ticket confirm the request source.
- No sensitive data left; firewall blocked cleanly.
- SOC lowers case severity and handles it as misconfiguration/policy compliance without opening direct Internet access unnecessarily.

**Branch B: Unauthorized activity**

- EDR confirms an unfamiliar process inside the container at that timestamp.
- Proxy/cloud logs reveal another permitted egress path transmitting unauthorized data.
- IAM/app audits show sensitive data queried outside normal duties.

SOC upgrades the case to **Critical** or equivalent policy level, triggers incident response, locks down egress, workload identities, and data exposure. From identical starting alerts, the divergence comes from **evidence and impact**, not swapping signature labels.

## 17. Policy Rule and Case Record Templates

### Illustrative Policy Configuration

```yaml
policy: soc-ids-alert-severity
version: "1.0"
severityLevels:
  - informational
  - low
  - medium
  - high
  - critical

enrichment:
  required:
    - sourceProduct
    - originalSeverity
    - sensorId
    - eventTime
    - alertAction
    - assetCriticality
  optional:
    - identity
    - zone
    - appAudit
    - cloudAudit
    - endpointEvidence

escalation:
  confirmedPrivilegedChange: high
  confirmedSensitiveDataExfiltration: critical
  multipleCriticalAssetsAffected: critical

review:
  preserveRawAlert: true
  requireReasonForOverride: true
  recordPolicyVersion: true
  unknownPriority: needs_review
```

This is a **learning schema**, not a config file to load directly into a SIEM/IDS/IPS. Conditions like `confirmedSensitiveDataExfiltration` must be verified per policy and may map to different tiers across organizations.

### Sample Case Record

```json
{
  "caseId": "CASE-DEMO-007",
  "eventIds": ["evt-demo-0007", "evt-demo-0008"],
  "originalSeverity": "medium",
  "normalizedSeverity": "medium",
  "caseSeverity": "high",
  "confidence": "medium",
  "responsePriority": "P2",
  "asset": "billing-api",
  "zone": "application",
  "alertAction": "alert",
  "relatedFirewallAction": "deny",
  "status": "investigating",
  "reason": "Production workload attempted an unapproved outbound path",
  "owner": "soc-l2",
  "mappingVersion": "1.0"
}
```

Ensure **evidence references** and severity-change histories are preserved; a log chain lacking sufficient evidence must not be treated as proof of infection or successful exploitation.

## 18. Lab Practice and Policy Testing

All test cases use **synthetic data or authorized environments**. Never inject harmful traffic into external systems to test severity logic.

### Exercise A — Classifying Alerts

| Event | Scenario | Preliminary Suggested Severity | Factors to Consider |
|---|---|---|---|
| A | IDS detects a request blocked by WAF on a demo page | Low/Medium | No impact evidence; low-value asset |
| B | Guest Wi-Fi attempts to reach management network; firewall denies | Medium | Sensitive boundary, but zero successful sessions |
| C | Unusual DNS + unfamiliar EDR process on employee laptop | High if correlation holds | Two independent sources; verify host activity |
| D | Cloud audit confirms unauthorized admin role grant | Critical/High | Actual privileged action with potentially wide blast radius |
| E | Flow spike caused by scheduled backup | Informational/benign once verified | Ticket/owner confirmed; non-attack activity |
| F | IPS logs repeated drops toward public production API | Medium/High depending on campaign/impact | Blocked at one point, yet scope needs review |

**Assignment:** For each event, list two corroborating evidence sources to check and describe conditions raising or lowering severity. Provide rationale rather than a bare label.

### Exercise B — Testing Normalization

```gherkin
Feature: IDS/IPS alert severity normalization

  Scenario: Preserve original priority while mapping
    Given an IDS event has original priority value 2
    And the source-specific mapping defines value 2 as medium
    When the SIEM normalizes the event
    Then normalized severity is medium
    And the original priority and mapping version are preserved

  Scenario: Unknown vendor values must not silently become low
    Given an IDS event has a priority value absent from the mapping
    When the event is ingested
    Then the normalized severity is marked needs-review
    And the event is retained for investigation
    And a data quality signal is generated

  Scenario: Critical confirmed impact can raise the case severity
    Given a medium-severity alert involves a production asset
    And independent audit confirms unauthorized privileged changes
    When the case is enriched
    Then the case severity follows the critical impact policy
    And the reason and evidence are recorded
    And the original alert severity remains unchanged

  Scenario: Approved scanner events are suppressed narrowly
    Given an approved scanner operates during a documented window
    When matching alerts occur within the approved scope
    Then duplicate notifications may be suppressed by policy
    And raw events remain available for audit
    And out-of-scope alerts are still investigated
```

### Exercise C — Scenario Evaluation

A SIEM logs 4,000 Low alerts from one sensor and 1 High alert from a critical data system. Analysts can process 50 cases per hour.

**Appropriate handling:**

1. Do not prioritize by **event volume** alone. Inspect the High case given its impact and evidence.
2. Deduplicate the Low alerts by rule/asset/time while keeping raw events for investigation.
3. Check sensor health and whether alert flooding risks dropping other signals.
4. Compare engine labels with post-enrichment severity/case priority.
5. Assign handlers per policy; if a wide campaign emerges, adjust linked case severities.
6. Review thresholds, false positives, and SLO compliance afterward.

## 19. Common Mistakes

**"High on the sensor means open a P1."** Not always. P1 is a policy response priority, whereas sensor labels lack full business context.

**"IPS dropped it, so downgrade all alerts to Low."** Wrong. The IPS may have blocked only part of the traffic; other sources or paths may remain exposed.

**"Zero IDS alerts means zero intrusions."** Wrong. Encrypted traffic, misplaced sensors, packet drops, missing signatures, sampling, or alternate paths all create blind spots.

**"Critical CVSS means a Critical incident."** No. CVSS scores vulnerability severity; incident severity also depends on actual exploitation, asset value, controls, and impact.

**"Severity = confidence."** No. An incident can be potentially catastrophic with weak initial evidence requiring urgent verification, or completely certain with trivial impact.

**"Higher priority numbers mean more urgent."** Never assume; each product/schema defines its own direction. Bad mapping inverts response priorities.

**"A false positive means the sensor failed completely."** Some alerts are **accurate on the network pattern** yet misread as successful exploitation. Define detection objectives before judging.

**"Disabling noisy rules improves SOC quality."** Not necessarily. It can inflate false negatives and cut coverage. Use scoped suppression, correlation, and testing instead.

**"Counting alerts measures security posture."** No. Measure sensor coverage, data quality, case outcomes, triage times, and missed incidents.

## 20. Alert Severity Operations Checklist

- [ ] Defined severity tiers, clear meanings, and explicit numeric ordering.
- [ ] Separated rule priority, normalized event severity, case severity, confidence, and response priority.
- [ ] Preserved source product/version, raw severity, mapping policy/version, rule ID, and IPS action.
- [ ] Maintained inventory of asset criticality, data classification, owner, production/staging, and security zone.
- [ ] Accounted for NAT, DHCP, VPN leases, user/workload identity, and timestamps during correlation.
- [ ] Integrated firewall/flow, DNS, VPN/NAC, WAF, EDR, cloud IAM, and app audits where appropriate.
- [ ] Distinguished attempts, blocked traffic, successful connections, and confirmed impacts.
- [ ] Prevented unknown/invalid priorities from silently defaulting to low.
- [ ] Enforced criteria for raising/lowering case severity with mandatory reason/evidence logs.
- [ ] Preserved raw events, scope, and expiry in dedup/suppression without hiding out-of-scope events.
- [ ] Tested false positives and false negatives on labeled event sets.
- [ ] Backed IPS prevention mode with risk assessment, tested rollouts, and rollback plans.
- [ ] Established escalation playbooks, owners, SLOs, and after-hours coverage matching operational needs.
- [ ] Monitored packet drops, sensor health, ingestion lag, and TLS/overlay/IPv6 blind spots.
- [ ] Reviewed rules and policies after topology shifts, new cloud/VPN/Wi-Fi setups, or service changes.
- [ ] Protected personal data and secrets in incident records without unnecessary raw payload copies.

## Conclusion

**Alert severity** turns raw technical signals from IDS/IPS into actionable guidance for SOC decisions. A rule label is only the starting point; true seriousness must be judged by **affected assets, network boundaries, identity privileges, IPS actions, corroborated evidence, likelihood, and impact**. Coordinating IDS/IPS with firewalls, DNS, VPN, NAC/Wi-Fi, WAF, segmentation, cloud IAM, endpoints, and applications prevents misprioritization. A sound process **preserves raw data, normalizes transparently, explains decisions, uncovers blind spots, and learns from every investigation**.

**Further reading:** NIST SP 800-94 (*Guide to Intrusion Detection and Prevention Systems*), NIST SP 800-61 (*Computer Security Incident Handling Guide* and updates), NIST SP 800-92 (*Guide to Computer Security Log Management*), MITRE ATT&CK (tactic/technique mapping), OWASP *Logging Cheat Sheet*, and Suricata/Snort documentation for your deployed versions. In production, always verify exact severity/priority schemas and action semantics of your tools.
