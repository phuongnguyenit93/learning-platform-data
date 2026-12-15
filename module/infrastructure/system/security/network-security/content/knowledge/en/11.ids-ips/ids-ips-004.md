# Anomaly-Based Detection in IDS/IPS

## Learning Objectives

After this lesson, you will be able to:

1. Explain **anomaly-based detection** in **IDS/IPS** systems, distinguish it from signature-based detection, and understand why **anomalous does not mean malicious**.
2. Identify network observation sources such as **packet capture, NetFlow/IPFIX, DNS logs, firewall logs, proxies, TLS metadata, and cloud flow logs**, and state the limitations of each.
3. Design traffic baselines by **device, service, role, time window, and network zone**, avoiding invalid comparisons across distinct behavioral groups.
4. Compute and interpret core metrics such as **rate, unique destinations, error ratio, z-score, median absolute deviation (MAD), percentiles**, and time-series alerts.
5. Evaluate detection quality through **precision, recall, false-positive rate, detection latency**, label quality, and network behavior drift.
6. Build a workflow of **detection → context verification → investigation → response → improvement**, enabling automated blocking only when confidence is high and rollback is ready.
7. Conduct a safe lab using **synthetic data** to examine thresholds, false positives, and the contents of an actionable alert.

## 1. What Is Anomaly-Based Detection?

In network security, **anomaly-based detection** identifies an observation or sequence of behaviors that **deviates significantly from a normal state or expected behavioral model**. Depending on design, a system may rely on statistical rules, time-series models, feature sets, machine learning models, or a combination of signals.

Examples in an internal environment:

- A workstation normally connects to 20–60 destination addresses every 15 minutes. Suddenly it connects to 480 destinations.
- A DNS service normally exhibits a low `NXDOMAIN` response ratio, yet over a brief interval the ratio spikes sharply.
- An application normally makes only internal queries, but unexpectedly transmits a large volume of outbound data to the Internet.
- An administrative account normally uses a bastion during maintenance windows, yet multiple sessions appear outside those windows or target out-of-scope assets.

All of these phenomena can be **signals worth investigating**. They can also stem from legitimate changes: software rollouts, backups, scheduled tests, DNS outages, failovers, network changes, or monitoring systems. **The detector only reports an anomaly based on the data it observes; an analyst must check context before concluding malicious intent.**

In the `SECURITY_NETWORK_SECURITY` module, anomaly-based detection complements network segmentation, firewalls, VPNs, DNS security, access management, Wi-Fi security, cloud networking, and incident response. It helps surface activities **inconsistent with expected behavior** even when no specific attack signature exists.

### 1.1. Three Mandatory Questions

Before deploying a detector, answer:

1. **Normal for whom and when?** For a single host, host group, application, zone, or entire system; compared within the same shift and operational schedule?
2. **Deviation in which features?** Destination count, error ratio, outbound bytes, connection frequency, protocol distribution, DNS responses, or behavioral sequences?
3. **What evidence verifies security significance?** Asset owner, change ticket, VPN authentication, EDR, firewall policy, DNS logs, destination host data, and work schedules?

A useful model cannot be built simply by claiming to "detect all strange behavior."

## 2. Role of Anomaly Detection in IDS and IPS

An **IDS** (*Intrusion Detection System*) primarily **observes and emits alerts**. An **IPS** (*Intrusion Prevention System*) can **intervene in or block** traffic per policy. Anomaly detection is a **decision/detection method** usable in either system.

| Characteristic | Signature-Based Detection | Anomaly-Based Detection |
|---|---|---|
| Detection approach | Matches known characteristics/patterns of traffic or behavior | Compares observed behavior to baseline/model |
| Strengths | Easy to tie a pattern to a specific rule; accurate for well-described patterns | Can surface unusual behaviors lacking a signature |
| Weaknesses | Misses novel or mutated behavior; encrypted traffic limits visibility | Sensitive to legitimate changes; prone to false positives if baselines are flawed |
| Output evidence | Rule ID, matched pattern, corresponding packet/session | Deviating features, score, expectation, history, and context |
| Typical data used | Packet/protocol fields, signatures, application metadata | Flow statistics, DNS behavior, time series, host/identity context |
| Best-fit tasks | Detecting threats with clear indicators | Surfacing irregularities, prioritizing investigations, guiding threat hunting |
| Auto-blocking risk | Overly broad rules or bad signatures | Baseline drift, legitimate bursts misclassified as attacks |

**Not mutually exclusive:** a system can combine signatures, anomalies, threat intelligence, protocol analysis, and endpoint behavior to raise confidence. Agreement across multiple independent sources is usually stronger than a single anomaly score.

### 2.1. Passive IDS and Inline IPS

```text
Passive NIDS (observation):
Client ---- Switch/Router ---- Server
                  |
               SPAN/TAP
                  |
               NIDS sensor ----> Alert/SIEM

Inline IPS (can intervene):
Client ---- [ IPS policy / detection / enforcement ] ---- Server
                         |
                    Alert + action
```

- With **SPAN/TAP**, a sensor observes a copy of traffic and normally **cannot directly drop packets on the primary path**. SPAN may drop packets under overload; TAPs must also be sized for link speeds and bandwidth.
- With an **inline IPS**, computing anomalies and making decisions can add latency or risk false blocking. Plan capacity, processing limits, timeouts, sensor failure behavior, and HA.
- **Fail-open/fail-closed** is an architectural decision at the enforcement point: does a detection engine failure bypass inspection, retain prior policy, or block traffic? Never infer from the word "IPS" which mode a product chooses.
- A NIDS can signal a firewall/SOAR platform to isolate an asset, but that is an **action of another response system**, requiring approvals, limits, and auditing.

## 3. Where to Observe and Collect Data?

Detector design begins with **network coverage**. An accurate model fed incomplete data will still miss critical paths.

```mermaid
flowchart LR
    A["Packets / TAP / SPAN"] --> F["Collection + normalization"]
    B["NetFlow / IPFIX / cloud flow logs"] --> F
    C["DNS / proxy / firewall logs"] --> F
    D["VPN / IdP / asset inventory"] --> F
    F --> Q["Quality checks + time sync"]
    Q --> G["Features by entity + time window"]
    G --> H["Baseline + scoring"]
    H --> J{"Anomalous deviation?"}
    J -- "No" --> N["Store stats / controlled learning"]
    J -- "Yes" --> K["Enrich + correlate + classify"]
    K --> L["Alert / investigation"]
    L --> M["Approved response"]
    M --> P["Feedback + tuning"]
    P --> H
```

### 3.1. Telemetry Sources

| Source | Typical Contents | What It Can Detect | Limitations |
|---|---|---|---|
| **PCAP/full packet** | Observable headers and payloads | Protocols, connection sequences, unencrypted content, retransmissions | Storage-heavy; TLS/QUIC protects payloads; storing payloads carries privacy risks |
| **NetFlow/IPFIX** | Source/destination IP, ports, protocol, byte/packet counts, flow times, exporter extensions | Flow bursts, fan-out, egress volume, service changes | Sampling, active/inactive timeouts, NAT, and export lag |
| **Firewall/session logs** | Allow/deny rules, NAT, sessions, byte counts, actions, timestamps | Policy violations, deny spikes, cross-zone volume shifts | May log selectively by policy; long-lived sessions |
| **DNS resolver logs** | Query name/type, response code, client, timestamp | NXDOMAIN spikes, new domains, query shifts | DoH/DoT, caching, and external resolvers reduce visibility |
| **Proxy/HTTP gateway** | Host, method, policy-allowed path, response, user/session | Request anomalies, egress destinations, HTTP errors | Sees only proxied traffic; paths/queries can be sensitive |
| **TLS metadata** | Handshake/session details, certificates, versions, tool-derived fingerprints | Destination shifts, handshake traits, unusual traffic | SNI may be absent/encrypted; fingerprints change easily and do not prove malice |
| **VPN/ZTNA/IdP** | User, device, authentication, session, risk/posture | Off-pattern access, linking IP to principal | Identities can be compromised; does not see all actions |
| **Cloud/VPC flow logs** | Flow records at cloud-supported observation points | East-west, north-south, workload egress | Sampling/aggregation, not full packets |
| **Endpoint/EDR logs** | Processes, sockets, binaries, users, host events | Attributes traffic to processes, explains anomalies | Depends on agent deployment, privileges, and device coverage |

**Network-level evidence maps to IPs/flows, not automatically to people.** NAT/PAT, shared proxies, DHCP, and VPN tunnels cause multiple devices or users to share addresses. For attribution, join DHCP leases, NAT mappings, sessions, and IdP records at the **exact same timestamp**.

### 3.2. Defining the Unit of Observation

A detector typically operates over a **time window** and an **entity**:

```text
entity   = (asset_id, zone, role) or (workload_id, service_id)
window   = [10:00:00, 10:15:00) UTC
features = {
    flow_count,
    unique_destination_ip_count,
    outbound_bytes,
    blocked_connection_ratio,
    dns_nxdomain_ratio,
    failed_connection_ratio,
    ...
}
```

Windows that are too short produce noisy, sparse signals; windows that are too long smooth out spikes and delay detection. **Multiple window lengths** (1 minute, 5 minutes, 15 minutes, 1 hour) can be used depending on detection goals.

A flow may be reported by an exporter **after ending** or upon active timeout. Thus, flow timestamps may differ from collector ingestion times; when aggregating, distinguish **event time** from **ingestion time** and handle late-arriving data.

## 4. Choosing Security-Meaningful Features

A good feature has **clear units**, consistent measurement, and a link to a hypothesis about network behavior.

| Feature | Basic Measurement | Illustrative Examples |
|---|---|---|
| **Flow rate** | Observed flows / minute or window | Unusual spike on a host or service |
| **Unique destination count** | Distinct destination IPs/ports/hostnames per window | Host contacting far more destinations than baseline |
| **Destination port diversity** | Count or distribution of destination ports | Shift in service usage behavior |
| **Outbound/inbound byte ratio** | Egress bytes divided by ingress bytes handling zero denominators | Anomalous for applications that mainly consume data |
| **New external destinations** | Destinations unseen during baseline period | Egress to rare external systems |
| **Connection failure ratio** | Failed or rejected connections / total observed | Rise in failed connections; standardize measurement |
| **DNS NXDOMAIN ratio** | NXDOMAIN responses / total DNS responses by source type | DNS failures, misconfigurations, or behavior to inspect |
| **DNS name novelty** | New domains/groups compared to history | New app, unfamiliar telemetry, or suspicious activity |
| **Protocol distribution** | Share of TCP, UDP, ICMP, QUIC, etc. | Sudden surge in a specific traffic type |
| **East-west fan-out** | Distinct internal destination workloads / entity / window | Lateral movement or new operational job |
| **Auth/session anomalies** | Failure rate, off-hours sessions, device changes | Suspected anomalous access |

Features must reflect **asset roles**. For example, DNS resolvers, authorized vulnerability scanners, and internal web crawlers naturally have high fan-out; comparing them to employee laptops triggers false alerts. A backup server has a different egress/inbound ratio than a web app or printer.

### 4.1. Feature Enrichment and Asset Labels

To improve explainability, attach:

- `asset_id`, zone, environment, owner, service role, criticality.
- Operating windows, deployment/change tickets, backup or maintenance schedules.
- `internal/external` flags based on managed IP ranges; handle IPv4/IPv6 and NAT.
- Application name, service account/workload identity, cloud tags, or Kubernetes metadata.
- Firewall policy, ZTNA sessions, DNS views, and actual resolvers.
- Telemetry quality indicators: sample rate, packet loss, collector lag, missing fields.

**Do not include post-incident analyst labels like "suspected attack name" as features** and train on the same dataset being evaluated. That causes *data leakage* and overly optimistic test scores.

## 5. Building Baselines: "Normal" Is Not Static

A **baseline** describes expected behavior under defined operating conditions. It can be a value range, statistical distribution, time-series model, or behavioral profile of peer asset groups.

### 5.1. Grouping Dimensions

| Dimension | Why It Matters |
|---|---|
| **Asset role** | DNS servers, proxies, backup servers, and laptops behave differently |
| **Day/night; weekday/weekend** | Many services vary by work schedules |
| **Seasonality/campaign** | Month-end, quarter-end, shopping peaks, or periodic testing |
| **Environment** | Production, staging, and lab change at different frequencies |
| **Network zone** | Internet edge, management, east-west, and user egress carry distinct risk profiles |
| **Deployment/version** | New releases can alter endpoints and traffic volume |
| **Telemetry location** | Core switch flows differ from cloud ingress or post-NAT flows |
| **Identity/posture** | Service accounts and human employees follow different usage cycles |

For instance, a detector tracking unique destinations per **host per 15 minutes** may need a separate baseline for DNS resolvers, while workstations share baselines by role and time of day.

### 5.2. What Data Builds a Baseline?

A sound process:

1. Collect data long enough to cover main cycles (days, weeks, deployments).
2. Check for **log loss, sampling, exporter changes, timezones**, duplicate records, and legitimate bursts.
3. Exclude or tag **known incidents, stress tests, and DDoS events** before building baselines.
4. Apply the initial baseline conditionally and evaluate on a **separate** time period; never train and evaluate on the same data and report high accuracy.
5. Record `baseline_version`, data sources, applicability scope, training window, and approver.
6. Monitor **drift** and refresh baselines under controlled review to avoid "learning" prolonged attack behavior as normal.

If a new system lacks history, use a peer-group baseline or conservative thresholds during **learning mode**. Note lower confidence until sufficient history accumulates for that specific system.

### 5.3. "Normal" Can Change Legitimately

Deploying a new region, switching CDNs, adopting QUIC, or scaling nodes alters traffic. Link signals with **CMDB/IaC, change management, cloud inventory, and operational schedules** to update baselines promptly.

Permanently whitelisting an IP or disabling a detector after a few false positives creates blind spots. Prefer **conditional, time-bound suppression with clear ownership**.

## 6. Statistical Detection Methods

No single model fits every signal. Starting with **simple, explainable** methods is usually operationally stronger before adopting complex models.

### 6.1. Static Thresholds and Growth Ratios

Simple threshold:

```text
alert if unique_destinations_15m > 200
```

Pros: clear, testable, fast. Cons: fails to adapt per asset. 200 may be too low for a DNS resolver yet too high for an IoT device.

Relative ratio:

```text
alert if current_count > 5 * baseline_median
```

Pair with a **minimum absolute threshold** so near-zero baselines do not fire on trivial fluctuations, and handle `baseline=0` explicitly.

### 6.2. Z-Score

For a feature with mean `μ` and standard deviation `σ > 0` in the matching baseline group:

```text
z = (x - μ) / σ
```

A `z=3` value means the observation lies three standard deviations above the mean. However, **z-score does not produce a probability of attack**, and the "3-sigma" rule assumes an appropriate distribution. Network traffic is typically skewed, heavy-tailed, time-dependent, and full of outliers.

Do not compute z-score when `σ=0` without special handling; an all-zero series may require "unseen-in-baseline" logic or a separate minimum floor.

### 6.3. Median and MAD: Less Sensitive to Large Spikes

Given baseline data `x₁, x₂, ... xₙ`:

```text
median = median(x)
MAD    = median(|xᵢ - median|)
robust_z = 0.6745 * (x_current - median) / MAD
```

The factor `0.6745` scales MAD to approximate standard deviation under normal distribution assumptions; `MAD=0` requires separate handling. This is a **robust deviation score**, not an incident probability.

Suppose a host records these unique destinations/15 min across nine normal windows:

```text
32, 34, 40, 44, 46, 38, 42, 44, 48

median = 42
absolute deviations from 42:
10, 8, 2, 2, 4, 4, 0, 2, 6
MAD = 4

Current observation: x = 180
robust_z = 0.6745 * (180 - 42) / 4 ≈ 23.27
```

The high value indicates a **strong deviation from these nine baseline windows**. Nine samples are too few to constitute a complete baseline, and you must still verify whether the host ran a backup/crawler or approved change. This metric helps **prioritize inspection**, not prove port scanning or lateral movement on its own.

### 6.4. Percentiles, EWMA, and Seasonal Models

- **Percentile/quantile:** compare `x` to P95/P99 thresholds from comparable windows. Easy to explain, though P99 can still generate high alert volumes across many entities/windows.
- **EWMA (Exponentially Weighted Moving Average):** `m_t = α x_t + (1 - α) m_(t-1)` with `0 < α ≤ 1`; tracks trends while weighting recent data more heavily. Guard updates against anomalies to avoid baseline poisoning.
- **Seasonal models:** apply distinct thresholds by hour/day/week, or compare against matching time slots from previous cycles.
- **Change-point detection:** detects persistent shifts in behavioral distributions, useful when changes outlast a single spike.
- **Ratios and composite features:** e.g., rising egress bytes combined with new external destinations and deny counts; reduces single-feature false alerts.

### 6.5. Multivariate and Machine Learning Approaches

A **multivariate** detector evaluates multiple features simultaneously, catching unusual combinations even if individual features stay below thresholds. Common techniques:

| Method | Idea | Key Caveats |
|---|---|---|
| Isolation Forest | Isolates points easily separated in feature space | Must choose training data and contamination rate; explainability needs support |
| Clustering/distance | Compares observations to typical behavioral clusters | Poor asset grouping invalidates distances |
| Autoencoder | Learns to reconstruct normal data; high reconstruction error flags anomalies | Monitor overfitting and baseline shifts |
| Sequence/time-series | Learns event ordering/frequency over time | Requires synced timestamps and multi-cycle history |
| Supervised classifier | Uses benign/malicious labels to predict classes | This is **supervised classification**, not automatically an unsupervised anomaly model |

**Complexity ≠ security value.** A model achieving high AUC on a benchmark dataset can still flood or miss in a live network due to sampling, drift, asset churn, and class imbalance. Always evaluate in the target deployment environment.

## 7. Examples of Network Anomalies

| Signal | Security Hypothesis | Possible Legitimate Explanation | Corroborating Data |
|---|---|---|---|
| Host sharply increases target IPs/ports | Network discovery or lateral movement | Approved vulnerability scan, rollout/health checks | Change calendar, asset role, flows, EDR |
| Sudden spike in DNS NXDOMAIN | Malformed queries, DGA, unusual activity | DNS outage, misconfiguration, search suffixes | Resolver health, redacted query names, app logs |
| High egress bytes to new destination | Data exfiltration or abnormal transfer | Backups, valid data transfer, cloud region sync | Asset owner, DLP, data inventory, proxy logs |
| Many incomplete TCP SYNs | Potential scan, packet loss, or volumetric pressure | Service outage, NAT/timeout, LB change | TCP flags, retransmissions, server health |
| High out-of-scope east-west connections | Lateral movement or misconfigured policy | Ops tools, service discovery, workload shift | Microsegmentation policy, service map, identity |
| Rising denied traffic to management | Unauthorized admin access attempts | Misconfigured agent, legacy management tool | Firewall rules, login attempts, bastion audit |
| Workload uses unseen protocol/port | New service or bypass path | App deployment, migration/feature flag | IaC diff, deployment logs, protocol metadata |
| Long/unusual DNS queries over time | Potential hidden data in DNS names | Telemetry systems, valid app queries | DNS behavior baseline, host process, domain owner |
| Sudden large UDP streams | Potential DDoS, reflection, or real-time app | Streaming/VoIP, shift to QUIC | IPFIX, UDP services, ingress rate, upstream DDoS logs |

These rows are **not signatures proving an attack**. In particular, features labeled `DNS tunneling` or `exfiltration` need corroborating payload, process, destination, or policy evidence before declaring an incident.

### 7.1. Combining Multiple Sources with Clear Hypotheses

Example internal fan-out alert:

```text
Observed:
  host = workstation-024
  window = 15 minutes
  unique_internal_destinations = 180
  baseline_median = 42
  baseline_MAD = 4
  source = IPFIX exporter-01

Additional context:
  asset_role = office employee
  no approved maintenance ticket
  firewall denies to admin subnet increased
  EDR records unusual network activity from a process

Initial assessment:
  Potential unauthorized discovery or misconfigured software
  -> requires triage, process check, and owner verification
```

Without corroborating context, the alert should only state "high fan-out" rather than claiming "under attack."

## 8. Understanding False Positives, False Negatives, and Base Rate

An anomaly detection system cannot be evaluated by **how many alerts it produces**. Clear labels and criteria are required.

| | Ground Truth: Event Worth Detecting | Ground Truth: No Event Worth Detecting |
|---|---|---|
| **System Alerts** | **TP** (True Positive) | **FP** (False Positive) |
| **System Does Not Alert** | **FN** (False Negative) | **TN** (True Negative) |

Metrics:

```text
Precision = TP / (TP + FP)
Recall / True Positive Rate = TP / (TP + FN)
False Positive Rate (FPR) = FP / (FP + TN)
Specificity = TN / (TN + FP)
F1 = 2 * Precision * Recall / (Precision + Recall)
```

Metrics must use a consistent **unit**: packet, flow, window, alert, entity, or incident. Counting consecutive windows of a single incident as multiple TPs inflates results.

### 8.1. Example When True Event Rate Is Very Low

Out of **10,000 windows**, 50 truly involve behavior requiring detection. The detector emits 100 alerts:

| Outcome | Window Count |
|---|---:|
| TP | 30 |
| FP | 70 |
| FN | 20 |
| TN | 9,880 |

```text
Precision = 30 / 100 = 30%
Recall    = 30 / 50  = 60%
FPR       = 70 / 9,950 ≈ 0.70%
Accuracy  = (30 + 9,880) / 10,000 = 99.1%
```

**99.1% accuracy sounds high**, yet seven out of ten alerts are false positives. When target events are rare, **precision and triage cost** usually matter more than accuracy.

Lowering thresholds to raise recall can cause FPs to surge. Raising thresholds to cut FPs may miss small or slow-moving events. Choose thresholds based on **detection goals, impact, SOC triage capacity, and risk of misses**.

### 8.2. Other Operational Metrics

- **Time to detect:** elapsed time from event/anomaly to alert creation, accounting for telemetry delay.
- **Time to triage / investigate:** whether analysts receive sufficient context for fast decisions.
- **Alert volume:** alerts/entity/day; how many are duplicates or repeats?
- **Coverage:** percentage of assets/zones collecting adequate data.
- **Data quality:** missing field rate, sample rate, packet/log loss, ingest lag.
- **Precision by severity and asset group:** does the detector perform well on workstations yet poorly on DNS servers?
- **Drift and stability:** how performance shifts after deployments, telemetry changes, or seasonal peaks?

Note **label verification limits**: assuming "benign" just because nobody acted on an alert does not qualify it as a TN. Handle "unknown" labels separately during evaluation.

## 9. Building Actionable Alerts

A quality alert must answer: **what exceeded expectations, where is the exact evidence, how confident is it, and what should be investigated next?**

### 9.1. Illustrative JSON Event Example

```json
{
  "event_type": "network.anomaly.fan_out",
  "alert_id": "anom-20261128-0042",
  "occurred_at": "2026-11-28T04:30:00Z",
  "ingested_at": "2026-11-28T04:30:35Z",
  "asset_id": "workstation-024",
  "source_zone": "user-lan",
  "window_seconds": 900,
  "feature": "unique_internal_destination_ips",
  "observed_value": 180,
  "baseline": {
    "segment": "workstation-weekday-business-hours",
    "median": 42,
    "mad": 4,
    "version": "baseline-v12"
  },
  "score": 23.27,
  "rule_id": "fanout-mad-003",
  "telemetry": {
    "source_id": "ipfix-exporter-01",
    "data_quality": "complete_for_window"
  },
  "severity": "medium",
  "confidence": "requires_context",
  "action": "alert_only",
  "investigation_hint": "Correlate with change tickets, firewall denies, process and endpoint telemetry"
}
```

This is **hypothetical data**. The `severity=medium` field is an internal policy decision requiring a defined severity rubric, not something derived directly from the score. Likewise, `data_quality=complete_for_window` requires real checks; **never assume completeness** merely because a collector received some records.

### 9.2. Priority Scoring

Combine three layers:

1. **Anomaly magnitude:** deviation from baseline, persistence over time, number of features exceeding thresholds.
2. **Asset criticality:** production, management plane, sensitive data, identity infrastructure.
3. **Corroborating security evidence:** firewall denies, EDR, reliable threat intel, IdP anomalies, segmentation policies.

For example, a newly upgraded DNS resolver exhibiting a large spike during a maintenance window may receive lower priority than a user machine making unusual connections to the management subnet alongside multiple failed logins.

**Do not multiply scores and claim an intrusion probability** unless the model has been calibrated and validated against reliable labels.

## 10. From Anomaly Detection to IPS Response

Initially, many anomaly rules should run in **detect-only mode** to collect baselines, understand FPs, and measure impact. Automated blocking demands extra caution because bad decisions can trigger outages.

| Response Tier | Example | Typically Required Conditions |
|---|---|---|
| **Observe/log** | Record scores and features per time window | Sufficient collection without unbounded log growth |
| **Alert/ticket** | SIEM emits alert to SOC | Evidence, owner, severity, and rule version present |
| **Increase verification** | Prompt reauthentication, raise logging, or gather extra telemetry | Respect privacy and performance limits |
| **Controlled rate limit** | Throttle a specific flow/source per policy | Tested thresholds, TTL, rollback |
| **Block specific path** | Firewall denies verified flow or destination | Multiple independent signals, reliable identity, approval if needed |
| **Isolate device** | NAC/EDR quarantines endpoint | Strong evidence, recovery process, impact mitigation |
| **Manual investigation** | Analyst checks PCAP, processes, DNS, flows, and tickets | Ambiguous behavior or high blocking impact |

Response principles:

- **Scope tightly:** block the specific entity/path rather than an entire subnet unless necessary.
- **Time-bound actions:** give blocks/quarantines a TTL and release condition.
- **Revalidate:** re-check entity mapping, NAT/VPN sessions, policies, and timestamps.
- **Audit:** record which person/system initiated the block, signals, rules, execution state, and impact.
- **Rollback:** maintain recovery steps if verified as a false positive.
- **Never rely solely on source IP** when NAT, CGNAT, proxies, or shared egress are present.
- **Protect critical infrastructure:** DNS, IdP, NTP, logging, and the management plane need dedicated runbooks so detectors never break core operations.

### 10.1. When Is IDS More Useful Than Auto-Blocking?

An anomaly like "high DNS NXDOMAIN" may stem from an application bug and does not warrant an IPS blocking all clients. It is better to alert and inspect the DNS resolver, processes, recent deployments, and history. For **high-confidence intrusions corroborated by multiple sources**, the system can actively block the specific path under approved policy.

**The goal is reducing systemic risk**, not maximizing the number of blocks.

## 11. Practical Deployment: Data Quality, Drift, and Evasion Resistance

### 11.1. Causes of Inaccurate Detector Measurements

| Issue | Consequence | Mitigation |
|---|---|---|
| SPAN oversubscription/drops | Missing flows/packets, artificially low rates | Measure packet loss, improve sensor placement and capacity |
| IPFIX sampling changes | Cannot directly compare volumes across periods | Record sample rate, normalize properly, split baselines |
| NetFlow export delay | Spikes arrive late; windows misclassified | Use event time, watermarks, and late-data handling |
| NAT/PAT | Multiple users merged under one IP | Time-aligned mapping, asset/session identity |
| Autoscaling/cloud ephemeral IPs | Workloads change IPs frequently | Workload/service identity, cloud tags, and pod metadata |
| Encrypted DNS/QUIC/TLS | Loss of payload or hostname in network path | Use valid metadata and endpoint/resolver/identity logs where allowed |
| Planned backup/deploy | Legitimate bursts flagged malicious | Change enrichment and time-bound suppression |
| Timezone/clock drift | Broken correlation | UTC, NTP, measure clock drift and ingestion lag |
| Low-volume entities | Ratios swing wildly on small sample counts | Minimum count floors, asset grouping, low-confidence tags |
| Training during an attack period | Baseline absorbs malicious behavior | Label incidents, exclude from training, review updates |
| Detector on a compromised host | Telemetry can be deleted/altered | Separate collector/archive permissions, alert on missing telemetry |

### 11.2. Concept Drift and Data Drift

- **Data drift:** input distributions change, e.g., traffic shifts from TCP to QUIC or DNS moves to a new resolver.
- **Concept drift:** the relationship between signals and labels/meaning shifts, e.g., a previously suspicious behavior becomes an approved job or attacker tactics change.

These two drifts differ. If a host increases egress due to a new backup, statistics change without necessarily changing the threat landscape. Investigate the **root cause** and update baselines via change control; never automatically adopt every spike as normal.

### 11.3. Detectors Can Also Be Manipulated

Attackers may attempt to **blend into normal traffic**, space activities out over time, rotate targets, or generate noise to distract detectors. Unsupervised auto-learning models risk **baseline poisoning** if anomalous behavior persists long enough.

System-level defenses:

1. Maintain **hard policies** for forbidden paths (e.g., guest never reaches management) outside anomaly models.
2. Combine features from **multiple independent sources** and alert if any source disappears.
3. Bound baseline updates, validate new samples, and maintain rollback-ready versions.
4. Use multi-window detection and asset-specific models to reduce dependence on one statistic.
5. Test with benign scenarios, sanitized incident data, and time-based holdout datasets.
6. Monitor alert fatigue, false positives, and signs of prolonged behavioral shifts.

**Anomaly detection does not replace firewalls/segmentation, strong authentication, patching, or hardening.** It is an added defense layer highlighting what warrants review.

## 12. Safe Lab: Detecting Anomalous Fan-Out from Synthetic Data

This lab uses simulated data; there is no need to scan, generate anomalous traffic on live networks, or exploit any service.

### 12.1. Scenario and Data

We monitor `unique_internal_destination_ips` for a workstation over 15-minute windows. Historical values **solely for demonstrating the calculation**:

| Window | Unique Internal Destination IPs | Notes |
|---|---:|---|
| T1 | 32 | Baseline |
| T2 | 34 | Baseline |
| T3 | 40 | Baseline |
| T4 | 44 | Baseline |
| T5 | 46 | Baseline |
| T6 | 38 | Baseline |
| T7 | 42 | Baseline |
| T8 | 44 | Baseline |
| T9 | 48 | Baseline |
| T10 | 180 | Window under review |

From T1–T9, median=42 and MAD=4. At T10, robust z-score≈23.27. We test an illustrative threshold of **min count > 80 and robust z > 5**. This threshold is **hypothetical for the lab**, not a recommended network-wide value.

### 12.2. Python Code to Score a Simulated List

The code only runs arithmetic on fixed numbers—**no packets sent, no network access**:

```python
from statistics import median

baseline = [32, 34, 40, 44, 46, 38, 42, 44, 48]
observed = 180

center = median(baseline)
mad = median(abs(v - center) for v in baseline)

if mad == 0:
    # Avoid division by 0; route to low-variance baseline handling.
    print("Insufficient baseline variation; review separately")
else:
    score = 0.6745 * (observed - center) / mad
    alert = observed > 80 and score > 5

    print(f"median={center}, MAD={mad}, robust_z={score:.2f}")
    print(f"anomaly_alert={alert}")
```

**Expected output:**

```text
median=42, MAD=4, robust_z=23.27
anomaly_alert=True
```

This snippet does **not** incorporate seasonality, data coverage, validation-set threshold tuning, statistical significance, or incident correlation. Its goal is to show how a simple detector turns a feature into an alert.

### 12.3. From Anomaly Score to Investigation

Suppose an approved asset inventory scan ran during T10. Upon correlation:

- `change_ticket` authorizes running the inventory job from 10:00–10:15.
- `asset_owner` confirms the operations tool ran on the workstation managed by their team.
- `firewall logs` show traffic only to approved targets.
- `EDR` records a signed binary legitimately deployed.

The investigation outcome is a **security false positive**, even though the statistical metric correctly identified an anomaly. The system should **label the root cause** and consider suppressing by **ticket + entity + expiration**, rather than disabling the detector permanently.

In an alternative scenario, there is no ticket, firewall denies to the management zone spike, and EDR flags an unknown process. That requires escalation and procedural triage, still without jumping to conclusions from the number 180 alone.

### 12.4. Recommended Acceptance Test Matrix

| Test Case | Input Data | Expected Behavior |
|---|---|---|
| Normal within baseline | Fan-out 35–50, no other signals | No alert |
| Large spike with complete data | 180 targets, baseline median=42 MAD=4 | Anomaly alert with feature and score |
| Spike with approved maintenance | Same spike but matching change ticket | Enriched alert; eligible for deprioritization/time-bound suppression |
| IPFIX source drops 50% records | Low coverage or sample rate change | Tag data-quality issue; do not claim "normal traffic" |
| Baseline MAD=0 | All baseline windows identical | No division by zero; tested fallback logic runs |
| Gradual multi-day rise | Egress increases slowly step by step | Long-window/change-point detector flags drift check |
| Repeated alerts across windows | Same entity, same root cause | Correlation/dedup prevents alert storm |
| Entity changes role or IP | Host becomes DNS resolver; IP reassigned | Reassign baseline by asset identity; do not misgroup |
| False positive triggers block | Legitimate lab host blocked | TTL, audit, and rollback work; review thresholds before auto-blocking |
| Log pipeline loss | Collector lags or fails | Separate health alert; distinguish missing data from lack of anomalies |

## 13. Triage and Investigation of a Realistic Alert

When the SOC receives a `network.anomaly.fan_out` alert:

1. **Verify alert quality:** feature, window, baseline version, score, telemetry source, sampling, and late-arriving data.
2. **Identify exact entity:** asset ID, IP/DHCP lease, NAT/VPN session, user/role, workload ID, and zone.
3. **Check timing and legitimate changes:** backups, deployments, authorized vulnerability scans, route or CDN changes.
4. **Correlate security sources:** EDR process/sockets, firewall denies/allows, DNS resolver, IdP, proxy, IDS signatures, and target service logs.
5. **Form testable hypotheses:** e.g., "unauthorized discovery" vs. "legitimate inventory tool," listing supporting/refuting evidence.
6. **Assess impact and scope:** crossed segmentation boundaries, management plane, sensitive data, VPN, or new Internet destinations.
7. **Respond appropriately:** record/triage, raise monitoring, verify with owner, or isolate per policy when evidence justifies.
8. **Record investigation outcome:** label, confidence, evidence, false-positive reason, rule version, action, and timestamp.
9. **Improve detector:** refine features/segments/thresholds or asset metadata; avoid broad whitelists that blind detection.

A statistically accurate alert lacking malicious evidence should be closed as **"anomaly observed; security significance unconfirmed"** rather than declaring an incident.

## 14. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using one baseline for all hosts | DNS servers and laptops compared improperly; high FP | Group by role, zone, time |
| Assuming "anomaly = attack" | Misattribution, blocking legitimate services | Investigate with multiple sources and confidence labels |
| Relying solely on accuracy | Massive TN counts hide poor precision | Track precision, recall, FPR, FP/day, and SOC cost |
| Training baselines on incident periods | Detector learns attacks as normal | Label, clean training data, version baselines |
| Auto-updating models on all traffic | Prone to drift or poisoning with bad data | Gated retraining, holdout sets, approval, and rollback |
| Ignoring sampling/log loss | Miscounted flows, false conclusions | Quality metadata, coverage alerts, normalized rates |
| Merging multiple users behind NAT into one IP | True actor unknown, wrong entities blocked | Time-aligned NAT/DHCP/VPN correlation |
| Ignoring clock drift | Broken event sequences and misassigned windows | UTC and event-time processing |
| Treating TLS fingerprints as absolute IDs | App updates alter fingerprints; many apps share them | Combine asset/flow/identity and context |
| Auto-blocking every high score | Outages from valid backups, deploys, crawlers | Detect-only first, multi-signal checks, TTL/rollback |
| Watching only Internet traffic | Misses east-west/lateral movement | Sensor placement at critical zones |
| Inspecting only network payloads | Misses encrypted traffic or host processes | Flow/DNS/TLS metadata + endpoint telemetry |
| Missing owners or feedback loops | Repeating alerts and stale baselines | Auditable SOC/asset owner/tuning workflow |

## 15. Self-Check Questions

**Question 1.** A workstation's fan-out rises from 40 to 150 targets in 15 minutes. Can you immediately conclude it is running an unauthorized port scan?

**Answer:** No. This is a baseline anomaly. Check authorized vulnerability scan schedules, deployments, host processes, failed connections, specific destinations, and independent logs.

**Question 2.** A detector achieves 99% accuracy, yet only one-third of alerts are verified true. Why is accuracy insufficient?

**Answer:** Normal windows vastly outnumber anomalies, so TN dominates. Precision directly reflects useful alert ratio, while recall measures captured true events. Also track FP/day and analyst effort.

**Question 3.** A NIDS on SPAN sees no packets for 10 minutes. Can you conclude there is no anomalous activity?

**Answer:** No. SPAN may drop packets, the sensor may fail, or routes may shift. Check health/coverage, port counters, upstream flow logs, and independent telemetry sources.

**Question 4.** A team migrates HTTP/2/TCP to HTTP/3/QUIC; the model reports rising UDP and falling TCP. How should this be handled?

**Answer:** Check change tickets/deployments and protocol classification. This may be legitimate data drift; update baselines via change control and maintain risk checks on relevant paths.

**Question 5.** A PEP loses connection to the scoring model but retains its last-known-good policy. Is the system automatically failing open?

**Answer:** Not necessarily. Inspect whether new/existing flows are allowed or denied, cache TTLs, and prior policy conditions. A detector failure does not automatically dictate data-plane state.

**Question 6.** Why can a detector with a 1% FPR still produce huge alert volumes?

**Answer:** Because the count of normal windows can be enormous. Across one million normal windows, a 1% FPR yields roughly 10,000 false-positive windows before dedup/correlation.

**Question 7.** When can anomaly-based auto-blocking be considered?

**Answer:** When verified confidence criteria exist, scope/risk are evaluated, multiple signals agree, impact-limiting policies apply, and TTL, audit, and rollback mechanisms are in place. Critical systems require approval and operational readiness.

**Question 8.** Why shouldn't a DNS resolver share a fan-out baseline with a laptop?

**Answer:** Resolvers naturally communicate with many destinations/authorities and have completely different query distributions. Classify assets by function, timing, and observation point.

## 16. Anomaly-Based IDS/IPS Design Checklist

- [ ] Clearly defined **detection objectives, asset types, zones, and network paths** to monitor.
- [ ] Selected sensors/telemetry with suitable coverage for north-south and east-west as needed.
- [ ] Documented **units, windows, entities, and meaning** for every feature.
- [ ] Captured metadata on sampling, packet loss, missing fields, ingest lag, and clock drift.
- [ ] Built baselines by role, environment, and operating schedule; excluded known incidents.
- [ ] Separated training, tuning, and test data chronologically to prevent data leakage.
- [ ] Handled zero variance/MAD=0, missing values, and small sample counts in scoring logic.
- [ ] Set thresholds based on **precision/recall/FPR, FP/day, triage capacity, and impact**.
- [ ] Included entity, feature, current value, baseline, score, model/rule version, and data source in alerts.
- [ ] Enriched with asset inventory, firewall, DNS, VPN/IdP, cloud, and endpoint data where authorized.
- [ ] Established triage and feedback workflows for **false positive, unknown, confirmed incident**.
- [ ] Evaluated detect-only mode before enabling auto-block; ensured blocking has scope, TTL, audit, and rollback.
- [ ] Implemented drift controls, model performance monitoring, and reviewed baseline updates.
- [ ] Protected collectors, network data, and privacy; enforced retention limits and avoided unnecessary secret logging.
- [ ] Tested against anomalies, legitimate operational shifts, missing logs, failovers, and bypass paths.

## 17. References

- [NIST SP 800-94 — Guide to Intrusion Detection and Prevention Systems (IDPS)](https://csrc.nist.gov/pubs/sp/800/94/final): technical and operational foundations of IDS/IPS, signatures, anomalies, and deployment architectures.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity, asset context, and conditional access enforcement.
- [RFC 7011 — Specification of the IP Flow Information Export (IPFIX) Protocol](https://www.rfc-editor.org/rfc/rfc7011): collecting and exporting network flow information.
- [RFC 9232 — Network Telemetry Framework](https://www.rfc-editor.org/rfc/rfc9232): telemetry framework for network observability.
- [RFC 5424 — The Syslog Protocol](https://www.rfc-editor.org/rfc/rfc5424): formatting and transporting system events.
- [MITRE ATT&CK — Network Service Discovery (T1046)](https://attack.mitre.org/techniques/T1046/): example behavior to distinguish from authorized enterprise discovery.
- [MITRE ATT&CK — Exfiltration Over C2 Channel (T1041)](https://attack.mitre.org/techniques/T1041/): contextual reference for egress anomaly hypotheses, not a rule to conclude solely from byte counts.

**Remember:** *Anomaly-based detection detects deviations from expected behavior, not malicious intent by itself.* An effective IDS/IPS requires **context-aware baselines, quality-controlled telemetry, false-positive evaluation, multi-source verification, and responses proportional to confidence**.
