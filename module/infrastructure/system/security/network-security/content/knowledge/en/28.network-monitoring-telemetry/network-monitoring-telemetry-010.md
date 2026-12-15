# Threshold and Behavioral Alerting: Designing Anomaly Detection in Network Monitoring

## 1. Why Does Network Monitoring Need Both Threshold and Behavioral Alerts?

In modern infrastructure, traffic traverses firewalls, VPNs, load balancers, Kubernetes CNIs, cloud VPCs/VNets, DNS resolvers, proxies, IDS/IPS, and TLS-encrypted services. Monitoring collects **metrics, flow records, event logs, and traces**, yet **having data does not mean knowing when to act**. A sound alerting system turns raw observations into **contextual, trustworthy signals tied to a response workflow**.

For instance, a 1 Gbit/s Internet link that normally runs at 200 Mbit/s climbs to 900 Mbit/s today. A **threshold alert** can trigger when utilization exceeds 80% of capacity for 5 minutes. In another scenario, an administrative jump host that normally connects to two internal servers starts probing dozens of ports across many hosts overnight. Total bandwidth stays tiny so throughput thresholds stay silent, yet a **behavioral alert** catches the deviation from **that workload's own baseline**.

Conversely, during a product launch, the API gateway serves 10x baseline requests while still meeting SLOs. Relying purely on behavioral deviations could flood responders with thousands of alerts, while relying purely on fixed capacity thresholds can miss a sensitive API being probed slowly. **Both approaches complement each other**, yet both must account for sampling, seasonality, maintenance windows, brand-new assets, missing data, and the risk of automated overreaction.

Within the **Network Monitoring and Telemetry** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson connects directly to **network segmentation, firewalls, VPNs, IDS/IPS, DNS protection, traffic analysis, threat modeling, cloud security, and intrusion monitoring**. The objective is not to turn every anomaly into an incident, but to **detect signals genuinely requiring action, cut time-to-awareness, and curb false alarms**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **threshold alerts** (static/conditional), **baseline/adaptive thresholds**, **behavioral/anomaly alerts**, and **signature/rule detections**.
2. Select appropriate **telemetry sources**, units, asset groupings, time windows, and aggregation methods.
3. Design **high/low thresholds, rate-of-change, ratio, duration, hysteresis, and multi-signal alerts**.
4. Explain **baselines scoped by workload, hour/day, seasonality, and peer group**, along with the limits of z-score, MAD, and EWMA.
5. Detect patterns of **port scanning, lateral movement, DNS tunneling, data exfiltration, VPN brute-force symptoms, DDoS, and telemetry outages** without overreaching conclusions.
6. Evaluate **false positives/false negatives, precision, recall, detection latency, alert fatigue, and business impact**.
7. Architect the pipeline **normalize → enrich → detect → deduplicate/correlate → triage → respond → learn**.
8. Complete an **offline Python lab** with synthetic data, build a verification matrix, and operate SOC triage runbooks.

## 2. Core Concepts: Signal, Event, Alert, Incident, and Baseline

| Term | Practical Meaning | Do Not Confuse With |
| --- | --- | --- |
| **Metric** | Numeric value with timestamp and labels, e.g., bps or dropped packets/s | A proven security incident |
| **Event/log** | Discrete record at a timestamp or interval: firewall DENY, failed login | Every packet or every actual connection |
| **Flow record** | Metadata summarizing packets/flows at an observation point; may be sampled/aggregated | A complete TCP session or HTTP request |
| **Signal** | Observable trait or feature informing decisions, such as distinct ports/minute | Proof an actor holds malicious intent |
| **Detection rule** | Condition, statistic, or model flagging noteworthy events | Authority to auto-block every match |
| **Alert** | Detection output carrying enough context for human or automated handling | A confirmed incident |
| **Finding** | Inspection output or risk hypothesis possibly combining multiple alerts | Proof unauthorized behavior definitely occurred |
| **Incident** | Security occurrence triaged under organizational response procedures | Every single metric threshold breach |
| **Baseline** | Expected operating profile derived conditionally from history or peer groups | Guaranteed safe state |
| **Threshold** | Numeric bound or condition triggering evaluation | Any universal or legally binding limit |
| **SLO/SLI** | Service quality target and indicator | An IDS/IPS attack threshold |
| **False positive (FP)** | Alert fired when actual activity was benign/valid | Proof missing evidence guarantees benignity |
| **False negative (FN)** | In-scope event worthy of detection missed by the detector | Absence of logs proving zero issues exist |

### 2.1. Flow from Telemetry to Action

~~~mermaid
flowchart LR
    A["Firewall / DNS / VPN / IDS / VPC / App"] --> B["Collect + normalize"]
    B --> C["Validate health, timestamps, schema"]
    C --> D["Enrich asset/identity + baseline"]
    D --> E["Threshold and behavior detectors"]
    E --> F["Group, dedupe, correlate, score"]
    F --> G["SOC triage / alert routing"]
    G --> H["Validate incident / respond"]
    H -. "Feedback / detection tuning" .-> D
~~~

**Never put expensive ML models or complex rules ahead of validating input data.** If a pipeline drops flow logs from half the subnets, even the smartest algorithm cannot declare the unmonitored half safe.

### 2.2. Four Essential Alert Dimensions

A well-crafted alert answers:

- **What?** Metric/event, rule ID/version, observed value, threshold or baseline.
- **Where/Who?** Account/project, VPC/VNet, interface, source/destination, time-verified workload/owner, and environment.
- **When?** UTC event time, evaluation window, ingestion timestamp, duration, and data freshness.
- **What next?** Severity, confidence, impact, linked evidence, runbook, assigned owner, and verification steps.

Sending bare alerts like “CPU HIGH” or “Network anomaly” without **resource, window, owner, and evidence** causes alert fatigue even when the detector math is accurate.

## 3. Three Common Detection Layers

### 3.1. Static Thresholds

Conditions such as:

~~~text
IF interface_utilization_percent > 85
FOR 5 consecutive valid minutes
THEN raise WARNING
~~~

Easy to explain and well suited for **capacity, SLOs, queue depth, packet drops, sensor health, and link-down detection**. Yet “normal” differs drastically between a 100 Mbit/s link and a 100 Gbit/s trunk, and 1,000 requests/s is routine on a major API while anomalous on a bastion.

### 3.2. Adaptive / Seasonal Thresholds

~~~text
IF current_dns_queries_per_minute >
   expected_range_for_this_resolver_and_time
FOR 3 valid windows
THEN investigate
~~~

Expected bounds can derive from **rolling medians, percentiles, EWMA, time-of-week bands, or learned models**, provided **trustworthy history, minimum sample counts, and drift controls** exist.

### 3.3. Behavioral Detection

Focuses on **relationships, sequences, novelty, or shifts in communication structure**:

~~~text
An application workload that normally talks to 3 known internal
services starts contacting 45 distinct internal hosts on 14 ports,
with repeated rejects outside its deployment window.
~~~

Behavioral detection does not require AI: **SQL distinct counts, graph diffs, rare-destination checks, time-of-day modeling, and event-sequence rules** already constitute behavioral detection. AI/ML can complement them, provided explainability, accuracy validation, cost, and anti-poisoning defenses are enforced.

### 3.4. Practical Comparison

| Criterion | Static Threshold | Adaptive Threshold | Behavioral / Sequence |
| --- | --- | --- | --- |
| Explainability | High | Moderate if baseline is clear | Depends on rule/model |
| History needed | Minimal or none | Yes, across full cycles | Typically needs context/history profiles |
| Catching capacity faults | Very strong | Suitable | Possible, not primary |
| Catching low-and-slow scans | Poor if volume-only | Partial | Strong when checking peers/destinations |
| Seasonality sensitivity | Prone to error | Handles when modeled | Must embed into baseline/model |
| Tuning effort | Choose bound | Choose model, window, and bounds | Requires domain context and ground truth |
| Drift/poisoning risk | Low on fixed caps | Present | High if training on unvetted traffic |
| Operational complexity | Low | Moderate | Potentially high |

**No single class wins everywhere.** Strong designs pair **static safety guardrails** for capacity and telemetry outages with **behavioral rules** for anomalous traffic inside one shared triage workflow.

## 4. Accurate Units and Aggregations Are Mandatory

Many false alerts come from **wrong units and wrong aggregations**, not unintelligent thresholds.

### 4.1. Counters Differ from Gauges

- **Counter:** monotonically increasing total—such as `network_bytes_total`, `packets_dropped_total`, or `requests_total`—which resets only upon agent/process restart.
- **Gauge:** instantaneous quantity that rises or falls—such as `active_connections`, `interface_utilization_percent`, or `queue_depth`.
- **Histogram:** bucketed latency/size distributions requiring **rates** and proper engine quantile math.
- **Event/flow record:** not a continuous counter; each row carries an interval/timestamp and sensor completeness flags.

For byte counters:

\[
\mathrm{bps} =
8 \times \frac{\Delta(\mathrm{bytes\_total})}{\Delta t}
\]

If a counter resets mid-window, raw subtraction yields negative spikes; apply **counter-reset-aware rate functions** or discard invalid reset intervals per telemetry semantics.

### 4.2. Bandwidth and Utilization

Given a nominal **1 Gbit/s** interface carrying **825 Mbit/s** egress:

\[
\mathrm{utilization} = \frac{825}{1000} \times 100\% = 82.5\%
\]

Nominal line speed does not always equal **effective throughput**: consider shaping/QoS, half vs full duplex, tunnel overhead, cloud NIC caps, burst credits, and upstream bottlenecks. On full-duplex links, **ingress and egress** have independent ceilings—never sum both directions and divide by unidirectional capacity carelessly.

### 4.3. COUNT, SUM, AVG, MAX, and DISTINCT Mean Different Things

| Aggregate | Question Answered | Misuse Risk |
| --- | --- | --- |
| COUNT(records) | How many log records arrived? | One flow record does not equal one connection |
| SUM(bytes) | Total bytes across collected records | Sampling, multi-NIC double counting, retransmissions |
| AVG(rate) | Mean rate across window | Smooths away short microbursts dropping packets |
| MAX(gauge) | Peak instantaneous reading | Single transient outlier triggers false alarms |
| P95/P99(latency) | Distribution tail | Small samples or poor buckets make tails unstable |
| COUNT(DISTINCT dst_ip) | Distinct destinations observed | NAT, CDNs, shared IPs, and ephemeral IPs mislead |
| RATIO(deny, all) | Fraction denied | Tiny denominators blow 1/1 into an alarming 100% |
| Rate of change | Speed of rise/drop | Counter resets, sample gaps, rolling artifacts |

### 4.4. Ratios Demand Minimum Sample Floors

A bastion logging **1 REJECT out of 1 attempt** shows 100% deny ratio. A WAF logging **10,000 DENYs out of 100,000 requests** shows 10%. The first ratio lacks volume stability; the second shows scale. Pair ratios with **minimum denominator/volume guards**, while keeping count-independent policy rules for low-volume high-sensitivity assets.

## 5. Time Windows: Event Time, Ingestion Time, and Late Data

Network telemetry often arrives late due to **aggregation intervals, sampling, backpressure, collector outages, or cross-region shipping**. Streaming rules evaluated on receipt timestamps misplace incidents on timelines.

| Timestamp | Meaning |
| --- | --- |
| **Event time** | When the packet/connection/event occurred at the source |
| **Window start/end** | Boundaries over which detectors group events or compute rates |
| **Ingestion time** | When the collector/SIEM received the record |
| **Evaluation time** | When the rule or model executed |
| **Alert emission time** | When the system emitted the alert |
| **Acknowledgement time** | When SOC acknowledged the alert |
| **Containment time** | When risk-mitigating controls took effect |

### 5.1. Tumbling, Sliding, and Session Windows

~~~text
5-minute tumbling windows:
  [10:00,10:05), [10:05,10:10), [10:10,10:15)

5-minute sliding windows, 1-minute step:
  [10:00,10:05), [10:01,10:06), [10:02,10:07), ...

Session windows:
  Group events separated by less than an inactivity gap;
  require clear max durations and care around long-lived flows.
~~~

**Sliding windows** react faster across steps yet fire **overlapping duplicate alerts** from the same traffic unless deduplicated and cooled down. **Tumbling windows** stay simple, though a burst straddling a boundary splits across two buckets and may miss both thresholds.

### 5.2. Event-Time Watermarks and Late Arrivals

In stream analytics, **watermarks** track event-time progression and bounded lateness; overdue records get **dropped, routed to side outputs, or update prior results** depending on engine design. Whenever alerts fire on incomplete windows, tag **provisional vs final**, provenance, and revisions—never rewrite timelines silently.

### 5.3. Sampling and Gaps

If VPC flow logs sample **10%** per provider semantics, a detector observing “50 unique destinations” **never proves** only 50 destinations exist. Some engines attach sampling weights/estimators, yet never naively multiply distinct counts by 10 and present them as exact truth.

**Missing data requires its own distinct state:** never conflate `NORMAL`, `ALERTING`, and `NO_DATA/STALE`. A sudden plunge to zero firewall DENYs while application requests remain strong likely indicates **broken log collection**, not a miraculously safer network.

## 6. Designing Static Threshold Alerts

### 6.1. High, Low, Sustained, and Rate-of-Change Bounds

| Rule | Scenario | Conditional Example |
| --- | --- | --- |
| **High threshold** | Saturation | Egress utilization >85% across 5 valid minutes |
| **Low threshold** | Lost connectivity / health check | `VPN tunnels_up` below minimum for 2 windows |
| **Rate of change** | Sudden jump | Reject rate >4x prior window with sufficient sample size |
| **Threshold ratio** | Error/deny share | SYN fail ratio >20% when total attempts >=500 |
| **Multi-condition** | DDoS indicators | High PPS AND high drops AND rising latency |
| **SLO burn rate** | Fast error-budget burn | Multi-window burn exceeding approved budget rules |
| **No-data threshold** | Silent collector | Zero heartbeats/records past freshness SLA while asset stays active |

**Numeric thresholds above are illustrative only**, not universal defaults for 1 Gbit/s links, VPNs, or IDSs. Derive bounds from **business SLOs, link capacities, baselines, risk, and false-positive costs**.

### 6.2. Duration: Don't Page on Single-Sample Spikes

A 1-second microburst is often harmless, yet brief attacks exist too. Match **measurement resolution and minimum duration** to the threat model:

~~~text
Metric: firewall_dropped_packets_per_second
Evaluation: every 1 minute
Open condition: rate > 5000 pps in 3 of last 5 valid windows
Clear condition: rate < 2000 pps in 5 valid windows
No-data: separate DATA_QUALITY alert after 2 missed windows
~~~

This combines **M-of-N persistence** with **hysteresis**. It cuts flapping at the price of slightly higher **detection delay**; high-confidence hard stops like **successful unauthorized admin login** may require instant single-event alerting.

### 6.3. Hysteresis: Separate Trigger and Clear Bounds

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> PENDING: Value > high threshold
    PENDING --> ALERTING: Condition persists M-of-N
    PENDING --> NORMAL: Condition cleared before trigger
    ALERTING --> RECOVERING: Value < low threshold
    RECOVERING --> NORMAL: Stable low for clear window
    RECOVERING --> ALERTING: Value rises again
    NORMAL --> NO_DATA: Missing required measurements
    ALERTING --> NO_DATA: Missing data, preserve incident state
    NO_DATA --> PENDING: Measurements resume, re-evaluate
~~~

Never let **NO_DATA** transition silently into **NORMAL** and auto-close active severe incidents. Once telemetry returns, policies must explicitly handle **existing alert state, last known severity, and resolution evidence**.

### 6.4. Asset-Role-Specific Thresholds

| Resource | Same Metric, Different Context | Baseline/Threshold Factors |
| --- | --- | --- |
| Public API ingress | High RPS/connection churn is normal | Capacity, latency, 5xx, WAF/edge telemetry |
| Database subnet | Very narrow client fan-in | Approved peers, fresh source identities, query owners |
| Bastion/jump host | Low volume, rare admin sessions | Unfamiliar targets, MFA/session verification |
| DNS resolver | High QPS, diverse QTYPEs | Per-client profiles, NXDOMAIN ratio, entropy/suspicious names |
| VPN concentrator | Shift-driven login waves | Fail/success ratio, geo/ASN, user baselines |
| Backup host | Scheduled massive egress bursts | Job schedules, approved storage targets, deviations |
| Service mesh | Inter-service RPS/mTLS handshakes | Dependency graphs, AuthZ denies, retries, cert expiry |

**A single global threshold** misses anomalies on bastions while spamming false alarms on public APIs. Partition minimally by **environment, service role, link capacity, and time of day**.

## 7. Telemetry Quality and Self-Monitoring Alerts

Before applying thresholds or baselines, verify **sensors are online, coverage is whole, and schemas parse cleanly**.

### 7.1. Eight Sources of Data Faults

1. **Missing source:** new Pod/VM/NIC lacks collectors; region never enabled logs.
2. **Partial scope:** logging ACCEPT only while rules inspect DENY; missing IPv6/VPN/DR.
3. **Sampling/aggregation:** rare events vanish; byte totals diverge from raw wires.
4. **Clock/timezone skew:** events bucket into wrong intervals.
5. **Schema drift:** vendor renames fields; parsers map values to UNKNOWN or silently drop rows.
6. **Duplicate delivery:** shipper retries inflate counts.
7. **High cardinality:** IP/port/request_id labels crash time-series collectors.
8. **Delayed delivery:** alerts fire long after attacks end, scrambling sequence analysis.

### 7.2. Pipeline Health Alerts

| Health Signal | Useful Alert | Do Not Conclude |
| --- | --- | --- |
| Missing collector heartbeat | Sensor offline or stale | Zero traffic or zero attacks |
| Rising p95 ingestion lag | Detections may lag | Endpoints are safe |
| Sharp drop in per-source volume | Data quality incident; check scope/IAM | Network demand fell everywhere |
| Rising parse/schema errors | Mapping/version break; fallback triggered | Remaining parsed rows represent everything |
| Rising duplicate IDs | Retries/replays inflating counts | Attackers sent more packets |
| Flow logs showing SKIP/UNKNOWN | Incomplete coverage | Verdict was ACCEPT |
| Large NTP/clock offset | Unreliable cross-host timeline | User tampered with clocks |
| SIEM rule execution failures | Detectors failing silently | Metrics stayed under threshold |

### 7.3. Separate Detection Availability from Security Claims

Emit an independent **data-quality alert** whenever mandatory streams stop rather than showing “0 incidents” on security dashboards. When **collectors drop out**, mark dependent detectors **DEGRADED/NO_DATA** and document confidence limits on reports.

## 8. Behavioral Baselines: “Normal” Must Be Conditional

A baseline is a **conditional reference profile** compared against new observations. Treating the entire network as one homogeneous norm ignores stark differences between **bastions, databases, CDN edges, backup workers, DNS resolvers, and VPN gateways**.

### 8.1. Key Baseline Dimensions

| Dimension | Examples | Why It Matters |
| --- | --- | --- |
| **Resource identity** | VM/Pod/ServiceAccount/ENI at event time | IPs/Pods rotate; fresh workloads must not inherit stale norms |
| **Service role** | Database, ingress API, bastion, backup | Typical traffic profiles differ dramatically |
| **Environment** | Prod, Dev, DR | Dev runs scans/tests; Prod enforces tight boundaries |
| **Time-of-day/week** | Business hours, on-call shifts, weekends | VPN/SSO and batch cycles follow strong schedules |
| **Business calendar** | Releases, month-end, sales campaigns | Authorized spikes are not attacks |
| **Protocol/operation** | DNS, TCP/443, SSH, gRPC, HTTP POST | Equal bytes carry vastly different security meaning |
| **Network direction** | Internet ingress, East–West, egress | Outbound transfers differ in sensitivity from allowed internal calls |
| **Peer group** | Replicas inside the same application cohort | One outlier replica deserves scrutiny |
| **Asset criticality** | Production DB vs sandbox demo | Priorities and sensitivity tiers differ |
| **Data quality** | Complete, sampled, stale, missing | Never train baselines on broken measurements |

### 8.2. Cold Starts and New Assets

Newly launched Pods lack traffic history. Initializing baselines at **0** triggers alerts on their very first request; blindly learning everything during their first 5 minutes allows **baseline poisoning**.

Solution:

1. Start with a verified **service-role or peer-group baseline**.
2. Tag state as **COLD_START / insufficient evidence** while keeping **static security guardrails** active.
3. Enforce **training horizon, minimum sample counts, and acceptable variance checks**.
4. Exclude windows with **active incidents, failed rollouts, stress tests, or telemetry outages**.
5. Graduate to an asset-specific baseline only once clean samples suffice and owners verify.

### 8.3. Baselines Become Stale

Applications reshape traffic after releases, region moves, 5x scaling, or new customer onboarding. Outdated baselines fire false alarms, while auto-updating too aggressively **absorbs prolonged attacks**. Maintain **versioned baselines** with **provenance**, track drift alongside change tickets, and gate retraining carefully.

## 9. Statistical Techniques for Behavioral Alerting

These methods **never prove malicious intent on their own**—they quantify **deviation from a reference model**. Choose methods based on data distributions, seasonality, sampling, and explainability needs.

### 9.1. Mean and Standard Deviation / Z-Score

For baseline samples \(x_1,\ldots,x_n\):

\[
\mu = \frac{1}{n}\sum_{i=1}^{n}x_i,\qquad
\sigma=\sqrt{\frac{1}{n}\sum_{i=1}^{n}(x_i-\mu)^2}
\]

Z-score for a new observation:

\[
z=\frac{x-\mu}{\sigma}
\]

On stable hourly DNS QPS, a high z-score flags **values well above expectation**. However, **\(\sigma=0\)** needs explicit guards, and **heavy-tailed flows, bursts, small counts, and autocorrelated samples** break Gaussian assumptions. Never claim “z>3 means 99.7% probability of attack.”

### 9.2. Median, MAD, and Robust Deviation

When outliers distort mean and standard deviation:

\[
m=\mathrm{median}(x),\qquad
\mathrm{MAD}=\mathrm{median}(|x_i-m|)
\]

A robust score when MAD is positive:

\[
z_{\mathrm{robust}}=0.6745\cdot\frac{x-m}{\mathrm{MAD}}
\]

The 0.6745 factor calibrates scale to match a normal distribution **without turning skewed network telemetry Gaussian**. Whenever **MAD=0** (because most samples tie), use a fallback policy—**minimum absolute delta, quantile bound, raw count floor, or explicit unknown**—and never divide by zero.

### 9.3. Exponentially Weighted Moving Average (EWMA)

\[
E_t = \alpha x_t + (1-\alpha)E_{t-1},\qquad 0<\alpha\le1
\]

EWMA adapts to recent behavior, with **larger alpha** tracking shifts faster and **smaller alpha** smoothing noise. Feeding active attack traffic into EWMA every minute makes the baseline **chase the attack**, silencing alerts. Decouple **detection evaluation** from **baseline updates**, pause learning during incidents, and preserve static hard stops.

### 9.4. Quantiles and Time-of-Week Bands

For stable cyclical QPS or throughput, build **p95/p99 bands** grouped by hour and day of week across prior weeks:

~~~text
Baseline cohort:
  Resolver prod-dns-1, weekday 09:00-10:00,
  non-incident windows, data quality OK.

Expected DNS QPS band:
  median = 240, p95 = 420, p99 = 650 (illustrative)

Candidate detector:
  QPS > 650 for 3 valid windows
  AND NXDOMAIN ratio rising
  AND no approved rollout / DNS migration.
~~~

A p99 estimated from 10 samples **lacks the stability of p99 over thousands of independent intervals**. Holidays and campaigns skew history; enforce **sample-size floors, missingness checks, seasonal segmentation, and baseline reviews**.

### 9.5. Multi-Seasonal Robustness

Systems experience overlapping **daily, weekly, payroll, release, and backup** cycles. Condition baselines by calendar, detect **change points**, and exclude approved maintenance windows—without granting blanket “month-end high traffic” exemptions that disable **hard security guardrails or auth-failure detections**.

### 9.6. Behavioral Features Beyond Raw Volume

| Feature | Interpretation | Verification Needed |
| --- | --- | --- |
| Distinct destinations per source/window | Possible fan-out / lateral movement | Service discovery, authorized scanners |
| Distinct destination ports | Port sweep / connection anomalies | Monitoring, active probes, IDS context |
| New peer outside service dependency graph | Service-to-service topology drift | Deployments, Pod churn, mesh routing |
| Small flows at steady intervals | Beacon-like periodicity | Metrics agents, NTP, scheduled jobs |
| Unusually long/rare DNS labels | Candidate for DNS tunneling triage | CDNs, DNSSEC, legitimate encoded keys |
| NXDOMAIN ratio surge | Misconfiguration or DGA-like symptom | Bad deploy, search suffixes, randomized tracing labels |
| High egress bytes to rare targets | Possible data transfer | Backups, artifact registries, NAT mapping |
| Auth failures followed by success | Possible credential compromise | User typos, expired tokens, SSO refresh |
| Connectivity graph structural shift | Lateral movement or new path | Rollouts, DR/failover, IP reuse |
| Repeated security policy DENYs | Scanning or misconfiguration | Authorized scanners, rule updates, path tests |

**A “rare destination” could easily be a fresh CDN edge or legitimate new SaaS endpoint.** Behavioral rules require **asset criticality, verified identity, and business context**—never automatic blocking based on rarity alone.

## 10. Seasonality, Concept Drift, and Baseline Poisoning

### 10.1. Seasonality and Business Evolution

A backup running **Sundays at 02:00** transfers 500 GB to approved storage. An early-morning volume baseline unaware of job schedules alerts every week. Rather than disabling detectors on Sundays:

- Baseline **specific to the job/service identity**, target class, volume, and schedule window.
- Link **change calendars and approved backup plans**.
- Still alert if **targets look unfamiliar, identities differ, runs occur off-schedule, or bytes diverge sharply from historical peers**.
- Pair **SLOs and DLP/object-access audits** so network bytes are never equated blindly with stolen sensitive documents.

### 10.2. Concept Drift

An API migrating from one monolith database to dozens of shards triggers fan-out alerts despite being a planned rollout. Handle drift by:

1. Tracking **drift signals** alongside rollout events.
2. Auditing against updated **service dependency graphs and policy-as-code**.
3. Retraining baselines strictly over **verified benign operating windows**.
4. Retaining **prior baseline versions and change rationales** for audits.
5. Testing that detectors still catch **unauthorized new destinations** even with wider peer counts.

### 10.3. Baseline Poisoning

If adversaries ramp up exfiltration slowly day by day, continuously adapting models normalize the theft. Defend against poisoning by:

- **Freezing retraining whenever open incidents or unexplained deviations exist**.
- Keeping **slow/frozen reference baselines** for sensitive data flows.
- Enforcing **hard policy checks**: unapproved targets, banned protocols, and unauthorized sources still alert/DENY regardless of volume.
- Benchmarking against **trusted peer cohorts** and **approved communication graphs**.
- Requiring **human review and reproducible versions** before promoting adaptive baselines to production.

### 10.4. Peer-Group Comparisons Require Comparable Peers

Comparing a database VM to every VM in a VPC makes no sense. Peer cohorts should match on **application, role, tier, region, instance class, and time window**. Even among replicas, one Pod serving sticky sessions or hot shards can run hotter legitimately without compromise.

## 11. Alert State Machines: Duration, Cooldown, Suppression, and Recovery

Healthy detectors avoid re-paging every minute throughout one ongoing incident, tracking explicit states like **NORMAL, PENDING, FIRING, ACKNOWLEDGED, SUPPRESSED, RECOVERING, RESOLVED, and NO_DATA**.

~~~mermaid
flowchart TD
    N["NORMAL"] -->|"Condition first true"| P["PENDING"]
    P -->|"M of N valid windows"| F["FIRING"]
    P -->|"Condition false"| N
    F -->|"SOC acknowledged"| A["ACKNOWLEDGED"]
    F -->|"Matched approved maintenance"| S["SUPPRESSED"]
    A -->|"Clear threshold for required duration"| R["RECOVERING"]
    S -->|"Maintenance expires / alert still true"| F
    F -->|"Clear threshold"| R
    R -->|"Stable clear"| Z["RESOLVED"]
    R -->|"Condition returns"| F
    Z --> N
    N -->|"Telemetry stale"| D["NO_DATA"]
    F -->|"Telemetry stale"| D
    D -->|"Data restored"| P
~~~

### 11.1. M-of-N Evaluation

A “3 of 5 minutes” rule must specify whether it checks **3 distinct valid 1-minute buckets** or **3 overlapping sliding 5-minute evaluations**. Those behave differently. If 2 of 5 buckets read **NO_DATA**, should 3/3 remaining count as “3-of-5”? Rules must explicitly govern missingness rather than treating NULL as 0 or true.

### 11.2. Cooldown and Deduplication Keys

Alert fingerprints commonly combine:

~~~text
detector_id + detector_version + environment
+ source asset/workload identity + destination class
+ relevant protocol/service + incident scope
~~~

**Omit per-event timestamps from fingerprints** when consolidating episodes, while avoiding overly broad fingerprints like “network-anomaly-prod” that collapse a bastion port scan into an ingress DDoS. Deduplication must retain **first_seen, last_seen, max observed value, occurrence count, and sample evidence**.

### 11.3. Scoped Silences and Maintenance Exceptions

During a load test, teams may **suppress capacity throughput pages** scoped tightly to that service, time window, and owner—without silencing **unauthorized management logins, malware hits, or collector outages**. Every silence needs **a ticket, approver, expiration, affected rule/asset scope, and audit trail**—never global production mutes.

### 11.4. Escalation and Safe Auto-Resolution

Unacknowledged alerts should escalate across **on-call tiers**. However, auto-closing simply because metrics dropped to zero after collector loss fakes recovery. Security incidents require **confirmed remediation, healthy visibility, and owner verification** prior to closure.

## 12. Telemetry Nuances by Device and Application Source

| Telemetry Source | Commonly Useful Metrics/Events | Interpretation Traps to Avoid |
| --- | --- | --- |
| **Router/switch SNMP/streaming telemetry** | Interface octets, errors, drops, link state, utilization, BGP state | Link-up never proves apps are reachable |
| **Firewall/NGFW** | Rule verdicts, session counts, drops, threat hits, NAT state | Firewall ACCEPT does not prove HTTP 200 |
| **IDS/IPS** | Signature/severity, detection/drop verdicts, sensor health | Signature match alone never confirms compromise |
| **NetFlow/IPFIX/sFlow** | 5-tuples, bytes/packets, sampled flows | Sampled flows are not exact TCP session counts |
| **Cloud VPC/VNet flow logs** | Per-ENI/subnet flow metadata, ACCEPT/REJECT | Not full PCAP; pre/post-NAT addresses may differ |
| **DNS resolvers** | QPS, NXDOMAIN, query names/types, client baselines | Shared CDN IPs do not map 1:1 back to one domain |
| **VPN/ZTNA/SSO** | Login outcomes, durations, posture, auth methods, revocations | Having a tunnel does not authorize all API actions |
| **TLS/PKI/service mesh** | Handshake errors, cert expiry, mTLS principals, authZ denies | Valid mTLS never grants tenant/object access |
| **Load balancers/API gateways/WAF** | RPS, latency, 4xx/5xx, WAF blocks, upstream errors | Gateways can emit 503 before touching backends |
| **Kubernetes CNI/eBPF** | Pod flows, policy verdicts, host/socket/process context | Pod IPs churn and get reused rapidly |
| **Endpoint/EDR** | Processes, malware alerts, host posture, socket calls | Process detections differ from wire packet confirmation |
| **Application/cloud audits** | User/action/resource, IAM/config edits, business outcomes | App logs miss packets dropped upstream |

### 12.1. Never Collapse Distinct Action Semantics

**Firewall DROP, IDS DETECT, IPS BLOCK, WAF CHALLENGE, DNS NXDOMAIN, VPN AUTH_DENY, and VPC Flow Logs REJECT** do not share identical meaning. Normalization may expose a unified **outcome_category**, provided **source_action, source_product, rule_id, observation_point, and evidence_version** stay intact. Crushing everything into `deny=1` misrepresents real enforcement impact.

### 12.2. Record Resource Identities Historically

NAT gateways share one public IP across hundreds of Pods; VM/Pod IPs rotate. Alerting that “Orders workload called an unknown IP” requires **historical IP leases / Pod UIDs, interface IDs, account/VPC IDs, time windows, and NAT mappings**, never static joins to current inventories.

### 12.3. Multi-Hop Paths and Double Counting

One flow crossing a host NIC, NAT gateway, and destination NIC can appear **three times**. Summing bytes blindly across vantage points inflates traffic artificially. Pick one **explicit accounting boundary** per metric and document methodology whenever verifying multi-hop paths.

## 13. Detecting Port Scans and Lateral Movement

**Port scans and host sweeps** produce high-fanout attempts across ports/hosts with high reject rates; **lateral movement** often appears as a workload contacting new internal peers or management ports outside its approved dependency graph. However, vulnerability scanners, monitoring probes, rollouts, and service discovery emit matching footprints.

### 13.1. Multi-Feature Reconnaissance Detector

~~~text
Entity:
  Source workload identity/Pod UID + network scope + time window

Window:
  10 minutes of valid, sufficiently complete flow records

Candidate signals:
  distinct_destination_ips >= 20
  AND distinct_destination_ports >= 8
  AND rejected_attempts >= 50
  AND new_destination_ratio > 0.8

Context:
  Not an approved scanner, not an expected deployment/maintenance
  Source is not a service discovery/health-check infrastructure host

Result:
  "Suspected network reconnaissance" with evidence and confidence
  Do not automatically label "compromised" or block a broad CIDR.
~~~

Numbers are **illustrative design parameters** requiring calibration for your network and sampling settings. Slow adversaries evade 10-minute bursts, justifying **longer 24-hour unique-target aggregations** balanced against storage and cost.

### 13.2. “Low-and-Slow” Scan Patterns

An account probes **one unfamiliar port per hour** across 20 servers over 20 hours. Short 10-minute rate rules stay completely silent; behavioral tracking over **24-hour sequences** paired with **approved service graphs** catches the drift—provided approved vulnerability scanners and SRE tools are cleanly contextualized.

### 13.3. When Should Severity Escalate?

Severity jumps sharply when reconnaissance pairs with **unapproved admin protocols to critical subnets, successful authentication after repeated failures, suspicious EDR processes, or novel peer edges**. A scan 100% dropped by firewalls still merits review, yet carries **far less immediate impact** than an accepted unauthorized admin login.

### 13.4. Never Equate Port Numbers with Business Actions

TCP/443 can carry HTTPS, gRPC, or custom protocols; TCP/22 can carry legitimate port-forwarding; reaching a DB port never proves records were queried. Verify using **app/auth logs, verified endpoints, and ownership context**.

## 14. DDoS and Saturation: Separating Organic Load from Attacks

DDoS detection demands **corroborated signals**: PPS/BPS, connection setup rates, incomplete SYN ratios, L4 drops, upstream latency, CDN/WAF challenges, application error rates, and user SLIs. A lone bandwidth spike never proves an attack.

### 14.1. Multi-Signal Example

~~~text
IF inbound_pps > threshold_for_edge
AND SYN_incomplete_ratio > 0.6 with sample_count >= 1000
AND upstream_connection_failures rising
FOR 3 valid windows
THEN "Possible L4 resource exhaustion"

Escalate if:
  application SLO breached or edge mitigation confirms attack.
~~~

This is **pseudocode**, not production config. SYN ratios depend heavily on **protocols, SYN cookies, sensor vantage, asymmetric routing, NAT, and client mixes**—and do not apply to UDP floods at all.

### 14.2. Business-Contextualized Baselines

Product launches can multiply requests/s while **latency, error rates, and firewall drops stay flat**. Conversely, an attack flooding a rare port can **saturate interfaces** while app RPS barely moves. Monitor **ingress edge capacity + service golden signals + mitigation telemetry** together.

### 14.3. Automated Mitigations Demand Guardrails

Automated **rate limits, bot challenges, traffic scrubbing, route shifts, and IP blocks** risk taking down legitimate users. Automate strictly with **high confidence, narrow blast-radius limits, formal approval, instant rollback, and false-block tracking**. Never blanket-block shared CDN/proxy IPs based solely on isolated anomalous flows.

## 15. DNS Tunneling, DGA-Like Symptoms, and DNS Behavior Analysis

DNS exists for name resolution yet can be abused to tunnel metadata or signal beacons. **Never assert confirmed DNS tunneling solely from QPS, NXDOMAINs, or long hostnames**, because legitimate SDKs and CDNs encode strings in labels too.

### 15.1. Useful Behavioral Features

| Feature | Potential Interpretation | Common False Positives |
| --- | --- | --- |
| Queries to many unseen subdomains | DGA-like patterns or label-encoded exfil | Tracking pixels, service discovery, telemetry IDs |
| Long / high-entropy labels | Encoded payloads inside QNAME | CDN/cache keys, legitimate crypto/UUID identifiers |
| High NXDOMAIN ratio | DGA, misconfigured app, or typos | Rollout bugs, search suffix expansion, resolver faults |
| Rising TXT queries | Nonstandard data channel | SPF, DKIM, domain verification, service discovery |
| Fixed-interval periodic lookups | Beacon-like cadence | Monitoring agents, health probes, SDK polling |
| Lookups to unapproved resolvers | Policy bypass, unmanaged DoH/DoT | Newly rolled-out approved resolver, VPN split DNS |
| Fast-changing DNS answers | Fast flux or volatile infra | CDNs, geo-routing, active failover |

### 15.2. Conditional Detector Example

~~~text
Source: DNS resolver logs preserving authenticated client or host
Entity: client_workload + queried_domain_suffix
Window: 15 min, good-quality records
Signals:
  many unique subdomains under a newly seen suffix
  AND long labels/high estimated entropy versus workload baseline
  AND unusual DNS query types or NXDOMAIN ratio
Risk context:
  source is sensitive asset, destination unknown,
  no approved vendor/monitoring purpose
Follow-up:
  Correlate DNS responses, egress flows, endpoint process,
  proxy logs and actual data classification.
~~~

**Never inject real sensitive data into DNS labels to test detectors.** Use synthetic test tokens or dedicated lab zones. Remember **DoH/DoT** bypasses internal resolver logs unless endpoint/proxy/egress controls provide authorized visibility within privacy bounds.

### 15.3. Role of Entropy

Shannon entropy \(H(X)=-\sum_i p_i\log_2 p_i\) quantifies character randomness in labels, yet **high entropy never proves encryption or malicious intent**. Label length, character sets, punycode, legitimate random IDs, and sample size swing scores sharply—calibrate against baselines and require corroborating signals.

## 16. Data Exfiltration Hypotheses: Byte Volume Is Not Enough

Exfiltration means **unauthorized data crossing trust boundaries**. Flow logs measure metadata, IPs, ports, and bytes at one vantage point, while **DLP, object storage audits, proxy/app logs, and EDR** establish data sensitivity, entitlements, destinations, and outcomes.

### 16.1. Signals Worth Correlating

- Production workloads contacting **brand-new external IPs** instead of approved cloud endpoints.
- **Outbound bytes** spiking far above backup schedules without matching workload RPS.
- Long-lived TCP/443 or QUIC sessions to **new ASNs/regions** absent from approved service graphs.
- Rare DNS lookups paired with **heavy HTTPS egress from unfamiliar processes**.
- IAM/object storage audits showing **bulk read/list/download on sensitive stores** right before egress spikes.
- EDR/DLP catching **archive/compression tools or unusual bulk file reads** on source hosts.

### 16.2. Combined Rule Illustration

~~~text
Candidate:
  outbound_observed_bytes > workload_time_of_week_p99
  AND destination_not_in_approved_peer_graph
  AND unique_external_destinations > typical_workload_baseline

Corroboration:
  cloud storage object reads / DB exports,
  endpoint process/command, DNS/proxy identity,
  remote ownership and data classification

Alert title:
  "Unusual outbound data movement - investigate"

NOT:
  "Confirmed data theft"
~~~

Behind shared NAT IPs, always resolve **pre/post-NAT tuples with timestamps and ports** before naming a workload. On sampled flows, clearly report **observed/estimated bytes**—never add counts across overlapping NICs to inflate volume.

### 16.3. Slow Exfiltration and Drift

Trickling a few megabytes per minute toward an unauthorized host for days slips past byte-spike thresholds. Behavioral detectors should watch **new destinations, unusual data-access sequences, multi-day cumulative egress per peer, and departures from approved data flows**. Never let gradual drift legitimize unapproved destinations.

### 16.4. Visibility Under TLS and IPsec

TLS and VPNs obscure payloads across intermediate links. **Outer ESP flows** identify gateways, not inner URLs. Where authorized proxies terminate TLS, application/proxy logs supply request context. Enforce **privacy, lawful basis, data minimization, and clear decryption boundaries**—never harvest private keys or break controls outside policy.

## 17. VPN, ZTNA, TLS, and Authentication: Detecting Anomalous Sequences

### 17.1. Repeated Failures and Credential Stuffing Symptoms

~~~text
Entity: account + app + source-device/session context
Window: 10 minutes
Signals:
  failed_login_count high relative to that account/app baseline
  AND distinct user accounts targeted by same origin may be high
  AND successful login to sensitive resource later (optional)
Correlate:
  IdP risk, MFA method, device posture, known VPN proxies,
  app authorization and approved load test.
~~~

A **shared NAT IP** represents many employees, so “100 failed logins from one IP” does not equal one attacker. Conversely, distributed attackers spray **low rates per IP** while driving **high failures per target cohort**. Key detectors by **user, device, session, ASN, and risk context** while respecting privacy.

### 17.2. VPN Tunnel Flaps and Routing Anomalies

Threshold alerts track **tunnel_up=0**, **SA rekey failures**, **BGP down**, or **packet drops**. Behavioral detectors spot **rapid flapping, abnormal route churn, or cross-region traffic shifts**. Diagnose using **IKE/IPsec logs, BGP control-plane logs, tunnel counters, MTU/PMTU checks, and app latency**—not assuming every rekey fault is an attack.

### 17.3. Certificate and Handshake Anomalies

During mTLS rotations, unsynchronized trust bundles spike **handshake failures**. Separate:

- **Expired certs**, **unknown CAs**, and **hostname/SPIFFE ID mismatches**.
- **Protocol/cipher mismatches** post-upgrade.
- **Clock skew** breaking `notBefore`/`notAfter` checks.
- **Peer AuthZ DENYs** after clean handshakes.
- **Network timeouts** before TLS negotiation starts.

Never lump everything together as a “TLS attack.” Fix broken cert issuance or trust reloads via change controls rather than turning off verification.

### 17.4. Lateral Movement Through Allowed Channels

Adversaries holding valid credentials ride **allowed TCP/443 or mTLS paths**, rendering **L3/L4 firewall ACCEPT** useless alone. Catch them via **workload identities, novel service edges, unusual API methods, privileged call sequences, object access patterns, and auth/session anomalies**.

## 18. Alert Pipeline: Normalization, Enrichment, Detection, and Routing

~~~mermaid
flowchart TB
    N["Network / cloud / app sources"] --> IN["Ingest with source ID, event time"]
    IN --> QA{"Schema, sampling, coverage OK?"}
    QA -->|"No"| DQ["Data quality alert + mark degraded"]
    QA -->|"Yes"| E["Enrich asset, identity, owner, topology"]
    E --> R["Threshold + behavior detectors"]
    R --> C["Correlation, dedupe, confidence"]
    C --> S["Severity + ticket/pager routing"]
    S --> T["SOC triage, evidence, response"]
    T --> F["Feedback: label + tune + canary"]
    F -. "Rule/model version changes" .-> R
~~~

### 18.1. Normalizing Without Losing Ground Truth

A normalized record retains:

~~~json
{
  "event_start_utc": "2026-11-28T04:00:00Z",
  "event_end_utc": "2026-11-28T04:01:00Z",
  "ingested_at_utc": "2026-11-28T04:01:20Z",
  "source_system": "example-firewall",
  "schema_version": "example-v2",
  "account": "acct-example",
  "environment": "prod",
  "resource_id": "fw-ingress-01",
  "observation_point": "edge-firewall",
  "source_ip": "192.0.2.25",
  "destination_ip": "10.20.0.15",
  "destination_port": 443,
  "protocol": 6,
  "source_action": "DENY_BY_RULE",
  "normalized_outcome": "DENIED",
  "rule_id": "policy-allowlist-17",
  "packets_observed": 5,
  "quality": "COMPLETE_FOR_SOURCE_SCOPE",
  "sampled": false
}
~~~

This is a **synthetic schema**, not vendor-standard output. Never stamp `COMPLETE` unless coverage is verified, and treat `TEST-NET` IPs purely as documentation illustrations.

### 18.2. Enrichment Is a Temporal Join

Once Pod IP `10.20.0.15` gets reassigned, joining against **current inventory** misattributes yesterday's flows. Join using **Pod UIDs, ServiceAccounts, ENI IDs, account/VPC scopes, historical IP leases, and validity intervals**. NAT/proxies demand **translation/request IDs**, and DNS IP→domain mappings stay probabilistic behind shared CDNs.

### 18.3. Routing by Ownership and Severity

| Alert Class | First Responder | Initial Action |
| --- | --- | --- |
| Edge saturation / packet drops | NOC / Network SRE | Inspect link/QoS/scrubbing and app SLOs |
| Repeated privileged access from unknown identity | SOC + IAM | Verify principal/session and protect accounts |
| Suspected internal scanning | SOC + Platform | Check asset/service discovery and approved scanners |
| Unexpected egress / sensitive data movement | SOC + Data owner | Correlate DLP/app/EDR and assess risk |
| DNS query anomalies | DNS/Network + SOC | Check resolver/client/process against baseline |
| Certificate expiry / handshake failures | PKI / Platform | Fix cert/CA rotation without insecure bypass |
| Flow log collector outage | Observability Platform + SOC | Restore telemetry and mark blind spots |

### 18.4. Never Put Secrets in Alert Payloads

Strip **raw JWTs, cookies, PII, full internal IP maps, raw DNS payloads potentially holding secrets, and decrypted packet bodies** from pager messages, Slack channels, and open tickets. Attach **triage metadata plus RBAC-protected links to redacted evidence**.

## 19. Correlation and Reducing Alert Fatigue

A single incident can spawn 300 raw alerts across WAF blocks, IDS signatures, firewall DENYs, egress anomalies, TCP resets, and app 5xx errors. Reviewing them individually crushes **signal-to-noise ratio**.

### 19.1. Grouping Preserves All Evidence

Group around an **incident hypothesis**:

~~~text
CASE: Suspected credential abuse from source cohort
Timeline:
  04:01 failed SSO logins rising
  04:03 VPN authentication success for one identity
  04:05 new admin connections to 3 internal servers
  04:07 EDR suspicious process alert

Evidence:
  source event refs, principal, device,
  src/dest traffic observations, policy decisions,
  confidence and remaining unknowns.
~~~

Never collapse alerts into one actor solely from **shared NAT IPs**; require identity, session, connection, and valid temporal alignment.

### 19.2. Dedupe, Correlation, Suppression, and Inhibition

| Mechanism | Example | Risk When Misused |
| --- | --- | --- |
| **Dedupe** | Repeated rule firings on same asset/window → one ongoing alert | Overly broad keys swallow distinct issues |
| **Correlation** | Firewall DENY + EDR + auth success → one hypothesis | IP reuse/shared NAT merges unrelated actors |
| **Suppression/silence** | Approved 30-min load test mutes capacity pages | Masks concurrent out-of-scope threats |
| **Inhibition** | Upstream link-down silences downstream no-traffic noise | Wrong parent state masks real outages |
| **Cooldown** | Limits repeat pages after initial trigger | Misses escalating episodes inside window |
| **Escalation** | Unacked critical alert pages senior tier | Routes off-team or out of rotation |
| **Auto-resolution** | Metric drops below clear threshold steadily | Telemetry loss mistaken for recovery |

### 19.3. Alert Budgets and Priority Queues

Track **alerts per engineer shift, actionable fraction, median triage latency, and repeat noisy sources**. Never chase “0 alerts” by turning off detectors. **Rare high-impact actions** like unauthorized privileged logins demand instant alerts on single events; **high-volume low-confidence signals** triage cleanly via batched cases.

### 19.4. Parent–Child Topology

When an upstream WAN link fails, hundreds of downstream services throw DNS/HTTP alerts. Dependency-graph correlation groups a **parent outage incident** while preserving **independent child security alerts**—never letting a “network outage” mute **active compromise** signs merely due to overlapping timestamps.

## 20. Severity, Confidence, Impact, and Triage Priority

**Severity** never equals **how far a number crossed its threshold**. 1,000 blocked scans hitting a public firewall carry less urgency than one **successful unauthorized admin login**.

### 20.1. Three Evaluation Axes

1. **Detection confidence:** how thorough, complete, and corroborated is the evidence?
2. **Business/security impact:** asset criticality, data sensitivity, blast radius, and success vs failure.
3. **Urgency:** ongoing exploitation, SLO breach, or time-sensitive containment.

| Scenario | Confidence / Impact | Handling |
| --- | --- | --- |
| One TCP/22 REJECT on public bastion | Low–medium / zero impact | Group, log, triage only if pattern escalates |
| 50,000 DENYs from verified scheduled scanner | High observation / benign | Scope suppression keeping audit evidence |
| Verified compromised identity + admin action | High / potentially severe | Priority IR engagement and containment |
| Heavy egress bytes to approved backup target | High observation / likely benign | Verify job ticket; avoid premature compromise tag |
| High DNS entropy without process context | Low / unknown | Enrich process and domain before escalating |
| Region-wide VPC flow log ingestion lost | High missingness / severe blind spot | Telemetry quality incident; lower confidence flags |

### 20.2. Risk Scoring Helps Queue Order, Not Auto-Blocking

Composite formulas like **asset sensitivity × confidence × observed impact** guide triage queues, yet naive multiplication falters on edge cases and missing fields. Require **explainable categories, rule owners, human overrides, and audits**—never auto-block entire tenants or CIDRs from numeric scores alone.

### 20.3. Distinguish Triage Hypotheses from Declared Incidents

A “possible port sweep” alert starts as a **hypothesis**. After checking scanner authorization, policy verdicts, EDR telemetry, and owners, SOC assigns **benign, misconfiguration, policy violation, unresolved suspicious, or confirmed incident** per policy. Never stamp “attack confirmed” just to inflate dashboards.

## 21. Query Examples: Metric and Behavioral Flow Detections

Queries below are **conditional illustrations**, not ready-to-run defaults. Adjust metric names, tables, and dialect to match your actual exporters and engines.

### 21.1. PromQL — Counter Rate and Capacity Alert

Assuming:

- **network_interface_transmit_bytes_total** is a clearly defined per-interface counter.
- **interface_capacity_bits_per_second** is a matching directional capacity gauge.
- **instance/interface** labels uniquely identify each interface.

~~~promql
# Conceptual capacity utilization check for labeled interfaces.
(
  rate(network_interface_transmit_bytes_total[5m]) * 8
  /
  interface_capacity_bits_per_second
) > 0.85
~~~

Add `for: 5m` in alerting rules per scrape interval and SLOs. Guard against **missing capacity, zero capacity, counter resets, interface renames, and label cardinality mismatches**.

### 21.2. PromQL — DNS Error Ratio with Sample Guard

~~~promql
(
  sum by (resolver) (rate(dns_responses_total{rcode="NXDOMAIN"}[5m]))
  /
  sum by (resolver) (rate(dns_responses_total[5m]))
) > 0.4
and on (resolver)
sum by (resolver) (increase(dns_responses_total[5m])) >= 100
~~~

Illustrative syntax assumes exact matching metric names and labels. Verify zero denominators, sampling, duplicates, and label alignment. Note that misconfigured search domains after deployments also cause benign NXDOMAIN spikes requiring config fixes rather than tunneling alarms.

### 21.3. SQL Pseudocode — Internal Fan-Out / Scan

~~~sql
-- PSEUDOCODE: normalized_flows is an illustrative table.
-- Use event time, time-bound identity, and verified quality.
SELECT
  source_workload_id,
  COUNT(DISTINCT destination_ip) AS distinct_hosts,
  COUNT(DISTINCT destination_port) AS distinct_ports,
  SUM(CASE WHEN normalized_action = 'DENIED' THEN 1 ELSE 0 END)
    AS denied_records
FROM normalized_flows
WHERE event_start_utc >= TIMESTAMP '2026-11-28 03:00:00'
  AND event_start_utc <  TIMESTAMP '2026-11-28 03:10:00'
  AND environment = 'prod'
  AND destination_zone = 'internal'
  AND log_quality = 'VALID'
GROUP BY source_workload_id
HAVING COUNT(DISTINCT destination_ip) >= 20
   AND COUNT(DISTINCT destination_port) >= 8;
~~~

`denied_records` does not equal exact dropped packets or raw connection attempts when records are aggregated or sampled. In production SQL, flows starting earlier and spanning into the window may also require `event_end_utc >= window_start` depending on flow-export semantics.

### 21.4. SQL Pseudocode — New Peer in Service Dependency Graph

~~~sql
-- Conceptual join; adapt syntax to target SQL dialect.
SELECT
  f.source_workload_id,
  f.destination_workload_id,
  SUM(f.bytes_observed) AS bytes_observed
FROM normalized_flows f
LEFT JOIN approved_service_edges e
  ON f.source_workload_id = e.source_workload_id
 AND f.destination_workload_id = e.destination_workload_id
 AND f.event_start_utc >= e.valid_from_utc
 AND f.event_start_utc <  e.valid_until_utc
WHERE f.environment = 'prod'
  AND e.source_workload_id IS NULL
GROUP BY f.source_workload_id, f.destination_workload_id;
~~~

**Never treat every new peer as malicious.** Check rollouts, batch jobs, DR failover, CNI identity lag, and NAT/proxy resolution first.

### 21.5. Query Outputs Must Carry Source Metadata

Every incident table or panel should display **UTC window, source coverage, filters, record quality, sampling settings, ingestion lag, schema/parser versions, and sample sizes**. An unadorned “Top 10 Suspicious IPs” table easily triggers accidental blocks against shared CDN edges.

## 22. Evaluating Detectors with Evidence, Not Alert Counts

A rule emitting abundant alerts is **not necessarily good**. Flooding FPs wastes SOC hours and masks genuine compromises; firing too rarely from sky-high thresholds **misses critical attacks**.

### 22.1. Confusion Matrix

| | Event Truly Warrants Detection | Event Does Not Warrant Detection |
| --- | --- | --- |
| **Detector Fires** | **TP** — true positive | **FP** — false positive |
| **Detector Silent** | **FN** — false negative | **TN** — true negative |

These terms require **consistent ground truth and labeling policy**. In operations, ground truth is often incomplete; track **unknown/unreviewed** explicitly rather than silently marking uninvestigated alerts as FP.

Key ratios:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN},\qquad
\mathrm{F1} = 2\cdot\frac{\mathrm{Precision}\cdot\mathrm{Recall}}{\mathrm{Precision}+\mathrm{Recall}}
\]

If a **reliably labeled test set** gives **TP=24, FP=6, FN=8**, precision = **24/30 = 80%** and recall = **24/32 = 75%**. That measures the test set only, **not live production accuracy**. At millions of daily network events, even a tiny FPR generates overwhelming noise given low attack base rates.

### 22.2. Event-Level vs Incident-Level Evaluation

Emitting 200 duplicate alerts on one DDoS flood scores high event recall while failing operations. Track:

- **Incident-level recall:** did we catch the real incidents in our benchmark?
- **Actionability/precision:** what share of alerts produced useful investigations, fixes, or insights?
- **Time to detect (TTD):** delay from true onset to first reliable alert.
- **Mean time to acknowledge/triage/resolve:** real SOC throughput.
- **Duplicate alerts per incident:** residual noise post-correlation.
- **Missed critical controls:** missed unauthorized admin wins, network bypasses, or collector outages.
- **Availability harm:** unintended blocks, spurious rate limits, or excessive MFA prompts.

### 22.3. Testing on Grounded Labeled Data

Valuable test sets include:

1. **Synthetic lab traffic and logs** with known expected outcomes.
2. **Historical incidents** with curated timelines, labels, and evidence chains.
3. **Approved load tests and scanner schedules** testing false-positive control.
4. **Offline redacted log replays** matching real production schemas.
5. **Negative controls:** telemetry dropouts, clock skew, duplicates, late arrivals, IP reuse.
6. **Canary shadow evaluations:** new detectors running silently side by side with active rules.

**Never port-scan unauthorized systems just to create test TPs.** Synthetic data covers logic checks safely; run live end-to-end tests strictly inside authorized labs.

### 22.4. Tuning vs Overfitting

Tuning thresholds against one incident corpus and evaluating on **that exact same corpus** yields artificially rosy scores. Keep **tuning windows** distinct from **holdout validation**, test across distinct dates, environments, regions, and asset roles, and never assume one p99 works identically everywhere.

### 22.5. Acknowledge What Cannot Be Measured

You cannot compute true FNs without **independent visibility into missed attacks**. A dashboard boasting “100% recall” because SOC validated every fired alert as TP is statistically invalid—it ignores **unalerted events**. Run tabletop scenarios, authorized purple-team tests, and coverage audits to bound unknowns honestly.

## 23. Detector Governance: Policy-as-Code, Ownership, and Safe Rollouts

Alert rules are **operational production code**. A careless edit can blind on-call responders or trigger millions of pages—enforce **owners, code review, versioning, tests, canarying, change tickets, and rollbacks**.

### 23.1. Minimal Rule Specification

~~~yaml
# Conceptual schema ONLY — NOT a Prometheus/Elastic/Splunk manifest.
detector_id: network-bastion-new-peer
version: 3
owner: soc-detection-engineering
description: New admin target outside allowed service graph
data_sources:
  - normalized_network_flow
  - asset_inventory_history
  - approved_admin_target_registry
scope:
  environment: production
  resource_role: bastion
  protocol: TCP
window:
  duration: 15m
  evaluation_interval: 1m
  event_time_based: true
quality_requirements:
  source_coverage: required
  late_event_grace: 2m
  sampled_data_handling: mark_uncertain
condition:
  new_destination_count: 3
  admin_port_profile: matching_approved_list
baseline:
  profile: bastion-identity-time-of-week
  min_history_days: 21
action:
  emit: suspected_unapproved_admin_connectivity
  auto_block: false
  dedupe_scope: workload_and_destination_class
  triage_runbook: soc-network-new-peer
security:
  evidence_access: restricted
  redact_auth_material: true
~~~

**This specification is conceptual**, not directly loadable into a SIEM. Real engines enforce specific query languages, state limits, permissions, and evaluation semantics, and sample bounds require local calibration.

### 23.2. Safe Change Lifecycle

1. State the **detection objective** and threat hypothesis, not just a rule title.
2. Verify **schemas, data quality, and sensor coverage**.
3. Define **asset scope, criticality, business schedules, and authorized scanners**.
4. Author rules alongside **unit/replay tests** covering TP, FP, missing, late, and counter-reset cases.
5. Run in **shadow mode** without paging or blocking.
6. Canary in one **environment, cohort, or region** with reviewed bounds.
7. Measure **precision/actionability, alert volume, TTD, and SLO impact**.
8. Promote to production with **owner, runbook, pager routing, version pins, and rollback**.
9. Verify **live effective rules and source coverage post-deploy**, not just passing CI.
10. Re-audit periodically for **concept drift, new techniques, and sensor migrations**.

### 23.3. Detector Lifecycle States

| State | Meaning |
| --- | --- |
| DRAFT | Hypothesis drafted; untested |
| VALIDATING | Running against labeled corpora and quality checks |
| SHADOW | Evaluating live streams silently without paging or blocking |
| CANARY | Alerting inside a bounded test scope |
| ACTIVE | Fully backed by owner, runbook, SLO, and routing |
| DEGRADED | Missing source streams, anomalous sampling, or parser errors |
| SUSPENDED | Temporarily paused with approval, scope, and expiration |
| RETIRED | Decommissioned or replaced; rationale archived for audit |

**Never leave stale, orphaned rules running unmonitored.** An unmaintained detector whose logs silently changed format yet displays “0 alerts” is a **coverage blind spot**, not healthy coverage.

### 23.4. Optimize Operational Value Rather Than Vanity Metrics

Cutting a threshold from 100 to 10 can boost **lab recall** while burying production analysts in FPs; hiking thresholds solely to shrink alert counts hides slow reconnaissance. Balance tuning decisions around **cost of missed detections, analyst capacity, data fidelity, preventive controls, and organizational risk tolerance**.

## 24. Security and Privacy of the Alerting Pipeline

Network telemetry contains **internal IPs, admin ports, queried domains, volumes, user identities, device metadata, and partner IPs**. Joining IAM/EDR/DLP enrichment raises sensitivity further.

### 24.1. Protective Controls

| Control | Purpose |
| --- | --- |
| **Least-privilege ingest** | Collectors read/ship scoped telemetry without firewall-edit permissions |
| **Query/evidence RBAC** | SOC sees investigative scope; app devs cannot browse everyone's logs |
| **Encryption** | Protect streams in transit and at rest with managed keys |
| **Tamper detection** | Audit edits to rules, parsers, suppressions, retention, and collectors |
| **Log redaction** | Strip Authorization headers, cookies, API keys, and excess customer PII |
| **Retention/minimization** | Tier hot/search/cold archives and purge per data classification |
| **Data residency** | Keep logs within mandated regional boundaries |
| **Export controls** | Share evidence via access-controlled links, never raw pastes in chat |
| **Source integrity** | Authenticate shippers, verify schemas/versions, monitor replays/dupes |
| **Safe automation** | Least privilege, scope caps, safe rollbacks, human sign-off on broad actions |

### 24.2. Defending the Alert System Against Adversaries

Attackers actively try to **disable flow logs, widen suppressions, flood noise to mask intrusions, poison baselines, or hijack admin accounts to edit rules**. Independently monitor:

- **Rule and alert-manager policy mutations** with actor and timestamp.
- **Sensor coverage drops, IAM/KMS failures, dropped records, and ingestion lag**.
- **Suppression/silence durations**, owners, and target scopes.
- **Baseline retrains and model version changes** with dataset provenance and sign-off.
- **Pager routing/webhook edits** that could redirect alerts into silence.
- **Automated block executions** and customer availability impact.

An unauthorized “alert disabled” event should immediately fire a **configuration audit finding**. Enforce separation of duties so no single account can **execute an intrusion and erase alerting trails unchecked**.

### 24.3. Bounds on Automated Remediation

Auto-blocking IPs can:

- Knock out **shared proxy, CDN, or NAT IPs** serving legitimate users.
- Break **monitoring, service-mesh control planes, DNS, or VPNs**.
- Trigger **cascading retry storms** across dependent systems.
- Destroy volatile forensic state or tip off adversaries to switch channels.

Whenever automated containment is authorized, bind it with **narrow asset scopes, strict confidence bars, critical dependency allowlists, expiration TTLs, full audits, instant rollback, and kill switches**—requiring human authorization for sweeping edits like **production firewall rules, cloud routing, or admin lockouts**.

## 25. Case Study A: Static Thresholds Miss Slow Bastion Scanning

**Hypothetical scenario:** a production bastion normally SSHs strictly to two approved admin servers. A rogue process begins probing TCP/22 or 3389 against one new subnet host every 30 minutes—producing only 16 flow records and under 1 MB over 8 hours, with most SYNs rejected.

### 25.1. Why Bandwidth Alerts Stayed Silent

An 800 Mbit/s link utilization cap and 1-minute SYN failure ratio threshold **never triggered** because volume and rate stayed tiny. Yet the bastion's **communication behavior** shifted clearly:

- **New destination count = 16** vs a baseline of 2 approved peers.
- Administrative protocols targeted **unauthorized hosts**.
- Activity stretched over hours generating repeated internal DENYs.
- Host process/EDR telemetry may corroborate execution if instrumented.

### 25.2. Corroborating Sources and Validity

| Evidence | Question |
| --- | --- |
| CNI/VPC flow logs | Did traffic truly come from the bastion interface/Pod in that window? |
| Approved admin target inventory | Are those targets under scheduled maintenance? |
| OS/EDR process logs | Which binary/job opened sockets under which principal? |
| IAM/bastion sessions | Was an authorized admin or cron active? |
| Firewall policies | Were all attempts blocked, or did any admin connection succeed? |
| Change/scan calendar | Was an authorized security scanner or SRE test scheduled? |

### 25.3. Better Rule Design

Alert on **distinct new admin destinations over 24 hours** diverging from the **known service graph**, gated by **unapproved source identity**. Never auto-block immediately on port scans alone—rule out **SRE checks or authorized scans** first.

**Lesson:** behavioral detection catches **low-and-slow** threats missed by rate thresholds, provided **asset-specific baselines** and context exist.

## 26. Case Study B: API Traffic Jumps 8x During a Product Launch

**Hypothetical scenario:** an API gateway normally serves 2,000 requests/s on weekdays, then climbs to 16,000 requests/s for 15 minutes during a sale launch. Adaptive detectors treat the surge as anomalous and page security critical every minute. Meanwhile, user SLIs stay healthy: steady p95 latency, low 5xx, and zero attack surges in CDN/WAF mitigations.

### 26.1. Separating Signals

| Observation | Likely Meaning |
| --- | --- |
| Request rate up 8x | Genuine statistical deviation, not automatically an attack |
| User/session counts scale proportionally | Matches legitimate customer demand |
| Latency, errors, and drops stay low | No signs of saturation |
| WAF/edge threat scores remain calm | Supports legitimate-traffic hypothesis without proving total safety |
| CDN traffic and geography diversify | Aligns with marketing launch reach |
| Backend autoscales cleanly | Capacity handling load as engineered |

### 26.2. Improving the Detector

1. Incorporate **campaign calendars and business owners**, conditioning baselines without disabling security rules altogether.
2. Separate **capacity alerts** (latency, drops, CPU, queues) from **security DDoS hypotheses** (edge signatures, SYN failures, suspicious client cohorts).
3. Enforce **M-of-N persistence, dedup, and cooldowns** to eliminate per-minute pages.
4. Keep **hard security guardrails** enabled for unauthorized admin access, TLS faults, malicious WAF hits, and unusual egress.
5. Post-launch, review **false positives, alert volume, missed signals, and threshold updates**.

**Lesson:** **statistical deviation from history does not equal malice**. Pair anomalies with business calendars and **application health outcomes**, not traffic counts alone.

## 27. Case Study C: Unverified DNS Anomalies and Suspected Exfiltration

**Hypothetical scenario:** DNS resolver logs show a production Pod issuing frequent TXT queries with long labels to a brand-new domain, while flow logs record outbound TLS/443 traffic to a new cloud IP. SOC triggers an alert for “suspected data movement.”

### 27.1. Key Questions to Answer

1. Which exact Pod queried DNS? Do **historical Pod UID, ServiceAccount, and IP mappings** match?
2. Does the domain belong to an **authorized vendor/telemetry SDK** or an unknown host?
3. How far do **queries/min, QTYPEs, NXDOMAIN ratios, label lengths, and entropy** diverge from that workload's baseline?
4. Do the TLS flows come from the **same process/session**, or merely share Pod/Node NAT?
5. Do **EDR process trees, scheduled jobs, cloud audits, or DLP/object storage logs** confirm actual reads or exports?
6. Did sampling, ingest lag, or batch jobs align with the burst?

### 27.2. Phrasing Conclusions Accurately

**Observation:** anomalous TXT queries and new HTTPS egress logged from one workload. **Hypothesis:** potential DNS tunneling or data exfiltration. **Unverified:** payload content, initiating user/process, and whether sensitive data exited remain unproven.

If corroboration reveals an unapproved binary, unauthorized domain, and bulk object reads, escalate immediately per IR plan. If traced to an approved newly deployed telemetry SDK with change tickets, refine the baseline/service graph cleanly without turning off DNS anomaly detections.

**Lesson:** multi-signal chains deserve prompt investigation, yet **correlation alone never proves causality or confirmed exfiltration**.

## 28. Case Study D: Zero DENYs Because Collectors Lost Write Permission

**Hypothetical scenario:** SOC notices all firewall DENY alerts disappear right after an IAM role / KMS key update on the central log sink. Dashboards celebrate “100% segmentation success,” even as app requests/s and interface throughput stay completely normal.

### 28.1. Corroborating Evidence

| Metric | Before | After | Interpretation |
| --- | --- | --- | --- |
| Firewall records/s | 2,000 (illustrative) | 0 | Visibility anomaly |
| App requests/s | 4,000 | 4,100 | Real traffic continues normally |
| Network throughput | Normal | Normal | No evidence of network outage |
| Log sink permission errors | 0 | Spiking | Delivery pipeline failing |
| Cloud audit | Unchanged | IAM/KMS edit | Plausible root cause to verify |
| NO_DATA alert | Absent | Should be FIRING | Missing pipeline health rule |

### 28.2. Appropriate Response

1. Declare a **data-quality incident** and mark affected detectors **DEGRADED/UNKNOWN**.
2. Inspect **collector status, coverage, IAM writer grants, KMS permissions, sink quotas, and parser failures**.
3. Restore permissions using **least privilege** under an approved change ticket—never grant broad admin rights.
4. Log the exact **blind-spot start/end timestamps**, inspect unaffected firewall/EDR/app logs, and never promise backfill if dropped upstream.
5. Add **synthetic heartbeats, per-source volume floors, ingestion lag alarms, and routing checks**.
6. Once restored, test detector liveness with **authorized synthetic events/replays**.

**Lesson:** **zero alerts never means zero threats**. One of your highest-value alerts watches whether **the detection pipeline itself went blind**.

## 29. Offline Python Lab: Thresholds, Behavioral Rules, and NO_DATA State

This lab runs on **Python 3.10+** using strictly in-memory synthetic inputs—**reading no files, opening no sockets, scanning no ports, calling no SIEM/cloud APIs, altering no firewalls, and handling no real secrets**. It illustrates **consecutive bounds with hysteresis**, **new-peer behavioral detection**, and preserving **NO_DATA** on missing inputs.

### 29.1. Design

Two independent detectors:

1. **Interface utilization:** fires when utilization exceeds **85% across three consecutive valid buckets**, clearing only when dropping below **65% across three consecutive valid buckets**. Any non-OK bucket shifts state to **NO_DATA**, never 0%.
2. **Bastion new peers:** compares flow destinations against the bastion's approved peer set; finding **at least three new administrative-port targets** across healthy records emits **SUSPECTED_NEW_ADMIN_PEERS** for SOC triage without declaring a confirmed scan.

**Thresholds serve educational illustration only**, not production deployment norms.

### 29.2. Stateful Threshold Simulation

~~~python
from dataclasses import dataclass
from ipaddress import ip_address


@dataclass(frozen=True)
class UtilBucket:
    event_time: str
    percent: float | None
    quality: str


def threshold_states(
    buckets: list[UtilBucket],
    high: float = 85.0,
    clear: float = 65.0,
    consecutive: int = 3,
) -> list[tuple[str, str]]:
    """Illustrates duration/hysteresis without schedulers or network calls."""
    if high <= clear or consecutive < 1:
        raise ValueError("Invalid thresholds")

    state = "NORMAL"
    above_count = 0
    below_count = 0
    output: list[tuple[str, str]] = []

    for bucket in buckets:
        if (
            bucket.quality != "OK"
            or bucket.percent is None
            or not 0 <= bucket.percent <= 100
        ):
            state = "NO_DATA"
            above_count = 0
            below_count = 0
            output.append((bucket.event_time, state))
            continue

        if state == "NO_DATA":
            # Recover visibility, but do NOT claim the previous
            # incident was resolved by its missing data.
            state = "NORMAL"
            above_count = 0
            below_count = 0

        if state == "NORMAL":
            if bucket.percent > high:
                above_count += 1
            else:
                above_count = 0
            if above_count >= consecutive:
                state = "FIRING"
                below_count = 0

        elif state == "FIRING":
            if bucket.percent < clear:
                below_count += 1
            else:
                below_count = 0
            if below_count >= consecutive:
                state = "NORMAL"
                above_count = 0
                below_count = 0

        output.append((bucket.event_time, state))

    return output


utilization = [
    UtilBucket("10:00", 90.0, "OK"),
    UtilBucket("10:01", 91.0, "OK"),
    UtilBucket("10:02", 92.0, "OK"),
    UtilBucket("10:03", 58.0, "OK"),
    UtilBucket("10:04", 61.0, "OK"),
    UtilBucket("10:05", 60.0, "OK"),
    UtilBucket("10:06", None, "COLLECTOR_MISSING"),
    UtilBucket("10:07", 90.0, "OK"),
    UtilBucket("10:08", 92.0, "OK"),
    UtilBucket("10:09", 93.0, "OK"),
]

states = threshold_states(utilization)
for time, state in states:
    print(time, state)

assert states[2][1] == "FIRING"
assert states[5][1] == "NORMAL"
assert states[6][1] == "NO_DATA"
assert states[9][1] == "FIRING"
~~~

Expected output:

~~~text
10:00 NORMAL
10:01 NORMAL
10:02 FIRING
10:03 FIRING
10:04 FIRING
10:05 NORMAL
10:06 NO_DATA
10:07 NORMAL
10:08 NORMAL
10:09 FIRING
~~~

**Key limitation:** after `NO_DATA`, this simplified example resets state to `NORMAL` for fresh evaluation; **that is unsafe as a universal production incident rule**. Production engines require **alert episode IDs**, dedicated **data-quality incidents**, and explicit policies governing **when prior open episodes may close** once streams return.

### 29.3. Behavioral Detector Using Service Graphs and Record Quality

~~~python
@dataclass(frozen=True)
class ObservedFlow:
    src_asset: str
    dst_ip: str
    dst_port: int
    action: str
    quality: str
    event_time: str


APPROVED_BASTION_PEERS = frozenset(
    {"10.20.0.10", "10.20.0.11"}
)
ADMIN_PORTS = frozenset({22, 3389, 5985, 5986})


def detect_new_admin_peers(
    flows: list[ObservedFlow],
    source_asset: str,
    approved_peers: frozenset[str],
    min_new_peers: int = 3,
) -> dict:
    """Does not prove scan/compromise; only flags peer drift."""
    owned = [f for f in flows if f.src_asset == source_asset]
    if not owned:
        return {
            "result": "INSUFFICIENT_DATA",
            "new_peers": [],
            "observed_records": 0,
        }

    if any(f.quality != "OK" for f in owned):
        return {
            "result": "DEGRADED_DATA_QUALITY",
            "new_peers": [],
            "observed_records": len(owned),
        }

    candidates = set()
    for f in owned:
        # Validation detects malformed IPs rather than silently treating
        # arbitrary strings as destination assets.
        ip_address(f.dst_ip)
        if (
            f.dst_port in ADMIN_PORTS
            and f.dst_ip not in approved_peers
        ):
            candidates.add(f.dst_ip)

    result = (
        "SUSPECTED_NEW_ADMIN_PEERS"
        if len(candidates) >= min_new_peers
        else "NO_BEHAVIOR_ALERT"
    )
    return {
        "result": result,
        "new_peers": sorted(candidates),
        "observed_records": len(owned),
    }


flows = [
    ObservedFlow("bastion-prod", "10.20.0.10", 22, "ACCEPT", "OK", "10:00"),
    ObservedFlow("bastion-prod", "10.20.0.21", 22, "REJECT", "OK", "10:02"),
    ObservedFlow("bastion-prod", "10.20.0.22", 3389, "REJECT", "OK", "10:05"),
    ObservedFlow("bastion-prod", "10.20.0.23", 22, "REJECT", "OK", "10:07"),
    ObservedFlow("orders-api", "10.20.0.31", 443, "ACCEPT", "OK", "10:08"),
]

finding = detect_new_admin_peers(
    flows, "bastion-prod", APPROVED_BASTION_PEERS
)
print(finding)
assert finding["result"] == "SUSPECTED_NEW_ADMIN_PEERS"
assert len(finding["new_peers"]) == 3

degraded_flows = flows + [
    ObservedFlow("bastion-prod", "10.20.0.24", 22,
                 "UNKNOWN", "SKIPPED", "10:09")
]
degraded = detect_new_admin_peers(
    degraded_flows, "bastion-prod", APPROVED_BASTION_PEERS
)
print(degraded["result"])
assert degraded["result"] == "DEGRADED_DATA_QUALITY"
~~~

Expected output:

~~~text
{'result': 'SUSPECTED_NEW_ADMIN_PEERS', 'new_peers': ['10.20.0.21', '10.20.0.22', '10.20.0.23'], 'observed_records': 4}
DEGRADED_DATA_QUALITY
~~~

### 29.4. Why This Behavioral Toy Represents Only One Piece

- **Hardcoded approved peers:** production requires versioned **service graphs** joined across **workload identities, timestamps, and account/VPCs**, not raw IP sets.
- **Implicit window:** code lacks explicit 10-minute event-time bucketing and late-arrival watermarks.
- **Strict quality gate:** flipping to DEGRADED on a single SKIPPED row illustrates conservative caution rather than a one-size rule for sampled streams.
- **Distinct new peers:** authorized vulnerability scans require **scanner identity, change tickets, and time windows**.
- **Port-only assumptions:** TCP/22 or 3389 alone never guarantees specific L7 protocols or malicious actions.
- **No sampling correction:** sampled flows undercount unique peers and never equal exact connection totals.
- **No network attribution:** NAT, shared IPs, Pod IP reuse, and overlays can scramble `src_asset`.
- **Zero automated actions:** this lab **never** edits firewalls, disables accounts, or scans networks.

### 29.5. Extension Exercises

1. Add **tumbling/sliding windows**, event timestamps, allowed lateness, and late-event counters.
2. Separate **alert state** from **data-quality state**, ensuring lost telemetry never closes active `FIRING` episodes.
3. Implement **3-of-5 valid buckets** with explicit missing-bucket floors.
4. Apply rolling **median/MAD** to throughput metrics, handling `MAD=0` and minimum sample counts cleanly.
5. Add **time-of-week baselines** for VPN logins and scheduled backup egress.
6. Integrate **historical asset metadata** and approved scan calendars to cut false positives.
7. Join **new peer alerts** with auth/EDR telemetry separating **suspected vs confirmed**.
8. Add **dedup fingerprints**, `first_seen`, `last_seen`, occurrence counts, and cooldowns.
9. Simulate a **shared NAT source IP** showing why temporal NAT mappings are essential.
10. Evaluate **labeled false-positive corpora and holdout windows** computing precision and recall where ground truth exists.

**This exercise builds mental models and unit logic—it is not a production IDS/IPS.** Never copy illustrative thresholds or peer lists straight into production.

## 30. Detector and Alert Pipeline Test Matrix

Tests below apply strictly to **authorized labs, staging clusters, synthetic streams, or permitted assets**. Never launch real port scans, floods, live exfiltration, or credential attacks against unauthorized systems. Any change affecting live firewalls, routing, or rate limits requires **a change owner, approval, canarying, and rollback**.

| Test ID | Scenario | Expected Result / Evidence |
| --- | --- | --- |
| AL-01 | 1 Gbit/s NIC runs steady 900 Mbit/s egress | High-utilization alert fires after configured duration |
| AL-02 | 1-second burst inside 5-minute window | Matches granularity rules without reflexively firing |
| AL-03 | Byte counter resets during exporter bounce | Reset-aware rate shows no negative dips or fake spikes |
| AL-04 | Capacity gauge reports 0 or missing | Data-quality finding; no division by zero or fake 100% |
| AL-05 | 3-of-5 windows cross bound | Distinguishes 3 valid buckets from 3 overlapping slides |
| AL-06 | Only 2/5 buckets contain data, both above bound | Does not pass 3-of-5 check from missing buckets |
| AL-07 | Metric oscillates between 84–86% | Hysteresis and persistence prevent alert flapping |
| AL-08 | FIRING drops steadily below clear threshold | Clean transition to RESOLVED with recovery trace |
| AL-09 | FIRING loses collector heartbeat | Shifts to NO_DATA/DEGRADED without auto-closing healthy |
| AL-10 | Collector recovers after outage | Prior episode and fresh streams reconciled cleanly |
| AL-11 | DNS NXDOMAIN reads 1/1 query | Sample guard prevents critical paging on n=1 |
| AL-12 | DNS NXDOMAIN hits 500/1000 queries | Fires ratio+volume alert subject to baseline/policy |
| AL-13 | High DNS QPS during approved maintenance | Contextualized/bounded without disabling security rules |
| AL-14 | High-entropy vendor DNS labels | Triaged cleanly rather than declared confirmed tunneling |
| AL-15 | DoH/DoT bypasses enterprise resolver | Coverage gap or endpoint/egress alert, never “zero DNS” |
| AL-16 | One-to-many internal port probes over 10 min | Suspected recon alert carrying distinct counts and identity |
| AL-17 | Synthetic 24-hour low-and-slow scan | Long-horizon behavioral rule catches pattern per threat model |
| AL-18 | Authorized vulnerability scanner runs inside ticket | Context reduces paging while keeping audit logs |
| AL-19 | Rotated Pod IP gets reused | Historical workload identity avoids misattribution |
| AL-20 | VPC flows sampled, hiding rare targets | Quality flag warns against assuming full peer visibility |
| AL-21 | Shared NAT public IP behind multiple apps | Never pins alert on single actor purely from public IP |
| AL-22 | Flow captured across two overlapping ENIs | Accounting boundary prevents double-counted bytes |
| AL-23 | Cloud flow logs ACCEPT while backend errors | Never claims HTTP success from L3/L4 ACCEPT |
| AL-24 | Allowlist deployment bug spikes firewall REJECTs | Triaged as misconfiguration rather than external scan |
| AL-25 | IDS signature DETECTs without IPS blocking | Preserves alert-only action semantics |
| AL-26 | Buggy VPN client update spikes auth failures | Correlates client release/device/IdP before calling stuffing |
| AL-27 | Synthetic stolen-credential sequence | Escalates priority when verified session signs appear |
| AL-28 | Marketing campaign drives API traffic surge | Business/SLI context prevents false DDoS escalation |
| AL-29 | Synthetic L4 UDP flood | Detects without gating on TCP SYN ratios |
| AL-30 | Heavy egress bytes to authorized backup target | Validated cleanly without data-theft labels |
| AL-31 | Slow steady trickle to unapproved peer | Long-horizon volume/peer checks catch low-rate drift |
| AL-32 | Fresh HTTPS session to shared CDN IP | Avoids attributing single domain/attacker from IP alone |
| AL-33 | gRPC/HTTP2 multiplexes streams on one socket | Never counts TCP flows as exact HTTP requests |
| AL-34 | CA rotation triggers mTLS handshake errors | Keeps accurate error class without disabling validation |
| AL-35 | Valid TLS peer denied by app AuthZ | Separates transport authentication from app authorization |
| AL-36 | Telemetry timestamps drift off UTC | Timeline normalization + clock-quality alert triggers |
| AL-37 | Events arrive past stream watermark | Explicit late-data policy runs rather than silently faking 0 |
| AL-38 | Forwarder retries duplicate logs | Producer-ID dedup handles replays without inflated metrics |
| AL-39 | Provider upgrade breaks parser action field | Flags parser error rather than coercing UNKNOWN to ACCEPT/DENY |
| AL-40 | Cloud log sink loses IAM/KMS write access | Fires telemetry outage and marks coverage degraded |
| AL-41 | DR region PEP/IDS/collector health tested | Failover maintains sensor parity and alert routing |
| AL-42 | Alert re-evaluates every minute while active | Consolidated episode updates counts/last_seen without paging spam |
| AL-43 | Two distinct incidents hit same rule on different assets | Separate fingerprints prevent improper merging |
| AL-44 | Maintenance silence scoped to Gateway A utilization | Out-of-scope security alerts continue paging normally |
| AL-45 | Suppression TTL expires while condition stays active | Alerting resumes cleanly under policy and audit |
| AL-46 | Parent link outage triggers child HTTP errors | Dependency correlation preserves independent compromise clues |
| AL-47 | Brand-new workload lacks history | Applies COLD_START/peer baseline + static guardrails |
| AL-48 | Attempted baseline retrain during open incident | Blocked cleanly with provenance and audit logging |
| AL-49 | Gradual unauthorized destination drift | Hard policy guardrails still fire even as EWMA adapts |
| AL-50 | Baseline evaluates with `MAD=0` | Fallback bound / insufficient-data branch prevents divide-by-zero |
| AL-51 | Misjoined instance label breaches threshold | Join validation catches broken enrichment mapping |
| AL-52 | Deny rate jumps on newly rolled firewall rule | Cross-checks ticket, enforcement verdict, and bypass paths |
| AL-53 | App throws 5xx while network flows stay clean | Correlates app/gateway instead of blaming network drops |
| AL-54 | Rule edit unleashes 1000x alert flood | Shadow/canary/rollback gates protect on-call responders |
| AL-55 | Pager webhook route modified | Synthetic heartbeat audit validates true on-call delivery |
| AL-56 | Test log contains synthetic Authorization header | Redacted across SIEM, tickets, and pagers |
| AL-57 | Automated rate limit blocks valid customers | Bounded TTL, narrow scope, rollback, and false-block SLO hold |
| AL-58 | Policy forbids blocking shared NAT endpoints | Guardrail overrides numeric risk score |
| AL-59 | Offline replay of past incident | Accurately separates TP, FP, FN, and unknown |
| AL-60 | Holdout test across distinct weeks and regions | Confirms rule tuning did not overfit |
| AL-61 | Unprivileged webhook attempts false FP labeling | AuthZ check and audit block baseline poisoning |
| AL-62 | SIEM stops ingesting while security page reads 0 | Telemetry health incident lowers detection confidence |

### 30.1. Test Record Template

~~~text
TEST / CHANGE ID:
Rule ID/version, owner and environment:
Asset/workload identity, VPC/account/region, observation point:
Event time UTC, ingestion time, evaluation window:
Source log schema, quality, sampling, duplicate/late handling:
Metric/counter/gauge unit and aggregation:
Threshold/baseline version + expected feature values:
Expected state NORMAL/PENDING/FIRING/NO_DATA/RESOLVED:
Actual alert, severity, confidence and dedupe fingerprint:
Correlated IDS/firewall/DNS/EDR/app/change evidence:
Authorized maintenance/scan context:
False-positive / false-negative evaluation:
Pager and on-call delivery, required action:
Safe rollback / approver / remaining gaps:
~~~

### 30.2. Three Verification Layers

1. **Logic:** unit tests for thresholds, windows, baselines, state machines, schema transforms, and zero-division guards.
2. **Pipeline:** event ingestion, late/sampled/no-data paths, correlation, deduplication, and pager dispatch.
3. **End-to-end:** in authorized environments, policy-matching anomalies alert the right owner, legitimate traffic stays uninterrupted, and telemetry loss raises explicit **quality alerts** instead of silence.

**Never treat passing unit tests alone as complete production assurance.** Verify **live coverage, collector health, production routing, runbook readiness, and false-positive costs**.

## 31. Operational Runbook When Detectors Alert

Runbooks help analysts decide **whether an alert is trustworthy, whether assets suffered impact, what evidence is needed, and whether immediate action is safe**. High-confidence active compromises may demand containment prior to finishing forensics per IR authority, whereas low-confidence anomalies require **triage**, never automatic quarantines.

### 31.1. Triage Workflow

~~~mermaid
flowchart TD
    A["Alert FIRING"] --> B["Check quality, source scope, time and rule version"]
    B --> C{"Telemetry complete enough?"}
    C -- "No" --> D["Data-quality incident + alternate sources"]
    C -- "Yes" --> E["Enrich asset, service owner, identity, approved changes"]
    E --> F["Cross-check independent evidence / baseline"]
    F --> G{"Credible threat or availability impact?"}
    G -- "Unclear" --> H["Investigate / track hypothesis and gaps"]
    G -- "Yes" --> I["Contain or mitigate per approval/runbook"]
    I --> J["Verify impact, recovery, ALLOW/DENY and SLO"]
    H --> K["Label finding, update baseline/rule feedback"]
    D --> K
    J --> K
~~~

### 31.2. Step 1 — Validate Source and Scope

1. Record rule ID/version, threshold/model, exact **event-time window**, and UTC stamps.
2. Check source health, sampling/aggregation, skipped rows, and ingestion lag.
3. Verify account/project, region, subnet/ENI, Pod UID/VM ID, and IP family.
4. Resolve **source/peer ownership at event time**, checking NAT/LB/sidecar mappings.
5. Check for **approved maintenance, scans, launches, backups, or DR failovers**.

### 31.3. Step 2 — Clarify What the Detector Actually Says

| Alert | Right Questions | Unwarranted Claims |
| --- | --- | --- |
| High utilization | Which interface nears cap? Are drops or latency rising? | Confirmed DDoS |
| New peer | Which new target? Did a deploy or backup change? | Confirmed lateral movement |
| Spike in firewall REJECTs | Which rule, source, and target? Was everything dropped? | Attacker owns the host |
| DNS anomaly | Process, domain, rate/entropy, and resolver attribution? | Confirmed secret exfiltration via DNS |
| Unexpected egress | Data owner, expected peer, process, and storage reads? | Confirmed data theft |
| VPN failures | User, device, MFA, client version, NAT/geo context? | Confirmed credential stuffing |
| TLS handshake failures | Expiry, CA/trust, reloads, ciphers, peer identity? | Confirmed network intrusion |
| Zero events | Is the collector healthy and upstream volume active? | Zero traffic or total safety |

### 31.4. Step 3 — Minimum Corroboration

Depending on case:

- **Network:** flow logs, packet/drop counters, firewall verdicts, NAT logs, VPC routes.
- **Identity:** IdP logins/MFA, VPN/ZTNA sessions, ServiceAccounts/mTLS principals.
- **Endpoint:** EDR processes, host firewalls, startup/deployment logs.
- **Business data:** DLP, object storage audits, app audits, data owners.
- **Control plane:** IAM, security group/route/NAT changes, DNS and mesh rollouts.

Keep **observation → hypothesis → verification needed → finding** structurally separate. Never declare a breach solely from a firewall ACCEPT, unfamiliar IP, or port 443 flow.

### 31.5. Step 4 — Action Calibrated to Confidence

**High-confidence active unauthorized activity:** SOC or incident commanders may **revoke credentials, quarantine workloads, apply rate limits, or block verified network paths** under scoped authority. **Low-confidence anomalies:** preserve **evidence, check business context, and open tickets**. When genuine false positives arise, refine **rule scopes or baselines**—never wipe raw telemetry or blind enterprise detectors.

### 31.6. Step 5 — Verify Recovery

- Valid services satisfy **SLOs, latency, and success rates**.
- Unauthorized paths **remain DENIED** after policy fixes.
- Collectors and telemetry streams report **healthy**, with no unexplained `NO_DATA` gaps.
- Alert queues stabilize without flapping, and open cases hold assigned owners.
- Compromised credentials/workloads are **revoked/reissued** at identity verifiers with verified effect.
- Document **timeline, change IDs, policy versions, root-cause confidence, and remaining blind spots**.

### 31.7. Incident Report Template

~~~text
INCIDENT ID / DETECTOR ID/VERSION:
UTC start / first signal / alert / ack / containment / recovery:
Affected accounts/VPCs/regions/resources/workloads:
Telemetry sources, sampling/aggregation, coverage and gaps:
Observed feature values and baseline/threshold:
Rule fingerprint, suppression, correlated alerts:
Context: deployment/maintenance/approved scans:
Evidence: firewall, flow, DNS, VPN, IDS, EDR, app, audit:
Confirmed impact vs suspected hypotheses:
Actions, approvals, blast radius, rollback:
ALLOW functionality and DENY security regression:
Detection quality (TP/FP/FN/UNKNOWN), false positives:
Postmortem owners, deadlines, retention and follow-up:
~~~

### 31.8. Post-Tuning Verification

After editing thresholds or allowlists, re-run **positive and negative test suites** checking **missed scenarios**. Allowlisting a vendor domain must never open bastion egress to an **entire shared CDN ASN**. Every rule version needs **before/after impact measurements** and owner sign-off.

## 32. Common Alerting Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “Exceeding a threshold means an attack happened.” | Only confirms the measured metric crossed a bound; root cause requires investigation. |
| “AI/ML always beats thresholds.” | Both have trade-offs; data quality and validation outweigh buzzwords. |
| “One static threshold fits every router/VM/Pod.” | Capacities, service roles, and schedules vary sharply. |
| “One NetFlow/VPC record equals one TCP session.” | Records can aggregate, sample, or split long flows across timeouts. |
| “Highest traffic volume is always worst security risk.” | Tiny unauthorized privileged actions often outrank huge valid transfers. |
| “Zero alerts proves zero incidents.” | Rules, sensors, sinks, or pipelines may have lost coverage. |
| “`COUNT(flow records)` equals packet count.” | Records, packets, and sessions measure different quantities. |
| “Summing bytes across sensors equals total traffic.” | Multi-hop logs double-count; sampling, headers, and retransmits skew totals. |
| “Firewall ACCEPT proves HTTP 200.” | Only reports enforcement at firewall; app health requires app telemetry. |
| “IDS signature HIT confirms compromise.” | May reflect blocked probes, false positives, or authorized tests. |
| “One public NAT IP equals one person.” | Shared NAT gateways mask many endpoints and ephemeral ports. |
| “Current Pod IPs resolve last week's flows.” | Ephemeral Pod/VM IPs churn; historical identity mappings are required. |
| “Z-score >3 means ~100% attack probability.” | Z-scores measure deviation under Gaussian assumptions, not attack odds. |
| “When MAD=0, divide by 0 or skip detection.” | Enforce minimum delta fallbacks or explicit insufficient-evidence states. |
| “p99 of 8 samples equals p99 of large cohorts.” | Sample size and independence dictate tail accuracy. |
| “Adaptive baselines always improve automatically.” | Unchecked learning risks poisoning, incident contamination, and drift. |
| “EWMA catching up means the attack ended.” | The baseline may have adapted to absorb the attack. |
| “Weekly baselines don't need business calendars.” | Launches, backups, DR drills, and maintenance create major seasonality. |
| “Any 100% error rate is critical.” | 1/1 differs completely from 1000/1000 in weight and confidence. |
| “Empty data buckets can default to zero cleanly.” | Missing never equals zero; raise NO_DATA/DEGRADED explicitly. |
| “Ingestion time equals packet timestamp.” | Event time, aggregation, and delivery lag are distinct. |
| “5-minute sliding windows fire one clean alert.” | Overlapping steps trigger duplicates without dedup keys. |
| “Every FIRING minute must re-page on-call.” | Update existing episode counts and `last_seen` without flooding humans. |
| “Blanket maintenance silences are harmless.” | Scope mutes tightly by owner/expiry while preserving hard security guards. |
| “Authorized scanners are automatically benign everywhere.” | Enforce targets, ports, UTC windows, and verified identities strictly. |
| “Lots of port REJECTs prove malicious port scanning.” | Broken monitoring and configs produce identical deny patterns. |
| “High DNS entropy proves DNS tunneling.” | UUIDs, telemetry keys, and CDNs generate high entropy legitimately. |
| “High NXDOMAIN always means DGA.” | Rollout typos, search suffixes, and misconfigurations also trigger NXDOMAINs. |
| “High bps confirms DDoS.” | Sales campaigns, backups, and imports spike volume cleanly. |
| “Rising egress bytes prove stolen secrets.” | Confirm with DLP, object audits, processes, identities, and external context. |
| “New IP destinations mean adversary infrastructure.” | Shared CDNs, failovers, and SaaS rollouts rotate IPs constantly. |
| “HTTPS/VPN blinds all network telemetry.” | IP/port/bytes/timing metadata remains useful alongside endpoint/proxy logs. |
| “Mesh/PEP allow means full app authorization.” | Transport/workload authN differs from object-level app AuthZ. |
| “Auto-blocking risky IPs beats human review.” | Shared IPs and false positives risk sweeping outages without strict guardrails. |
| “100% precision because all triaged alerts were TPs.” | Requires measuring FNs and evaluating unalerted traffic. |
| “Tune once after launch and forget it.” | Drift, new workloads, schema updates, and new threats evolve constantly. |
| “Passing CI rules proves production works.” | Audit live effective rules, sensor health, routing, and on-call acks. |
| “Auto-closing when metrics hit 0 means recovery.” | Collector outages emit 0 events too—verify liveness first. |
| “Putting raw Authorization headers in alerts speeds triage.” | Leaks live bearer tokens; redact and store strictly behind RBAC. |

## 33. Self-Check Questions and Design Exercise

1. **What is a static threshold?** A rule checking metrics/events against fixed values or bounds over a window.
2. **How do dynamic thresholds differ?** They derive bounds from conditional baselines over time, requiring clean history and quality gates.
3. **Does behavioral detection require AI?** No; service dependency graphs, distinct peers, and event sequences form strong behavioral rules.
4. **Why do low-and-slow port scans slip past PPS alerts?** Per-window volume stays tiny even as unique targets/ports grow over long periods.
5. **How must counters and gauges be handled differently?** Counters require reset-aware rates/increases; gauges measure values directly at timestamps.
6. **Why avoid dividing by capacity when capacity reads 0?** Missing/zero denominators lack meaning; flag a data-quality fault instead.
7. **What should a 100% SYN fail rate on 1 attempt trigger?** Apply sample-size guards and context rather than confusing it with a flood.
8. **What hazard do sliding windows introduce?** Overlapping evaluations fire duplicate alerts unless deduplicated.
9. **How can tumbling windows miss bursts?** Bursts straddling window boundaries split into halves under threshold.
10. **How does event time differ from ingestion time?** Event time records source occurrence; ingest time records pipeline receipt after aggregation/lag.
11. **How does sampling distort distinct destination counts?** It undercounts sparse targets; avoid naively extrapolating exact counts.
12. **When collectors fail, should metrics report 0?** No; missing streams demand explicit `NO_DATA`/`DEGRADED` states.
13. **Why maintain historical identity mappings?** NAT and Pod IP reuse misattribute past flows when joined to current inventories.
14. **What is the poisoning risk of EWMA on attack traffic?** The baseline chases elevated traffic until alerts silence themselves.
15. **What if `MAD=0` in a baseline?** Switch to fallback minimums, percentiles, or `insufficient_data` rather than dividing by zero.
16. **Is a p99 from 8 samples as dependable as one from 8,000?** No; sample size and dependence determine tail reliability.
17. **What problems do hysteresis and duration solve?** Flapping and single-sample noise, trading off slightly higher detection delay.
18. **How does dedup differ from correlation?** Dedup merges identical episode repeats; correlation connects related signals into shared hypotheses.
19. **What safeguards keep suppressions safe?** Scope, owner, approval, expiration TTL, audit trail, and preserving critical guards.
20. **What do repeated firewall DENYs prove?** Policies blocked attempts at that observation point—not whether attackers compromised anything.
21. **Can entropy alone detect DNS tunneling?** No; combine client/process/domain context and corroborating telemetry.
22. **How many HTTP/2 requests fit in one TCP flow?** Many multiplexed streams; you cannot count requests from L4 flow records alone.
23. **Which signals should DDoS detectors combine?** PPS/BPS, connection state, drops, WAF/CDN, app SLIs, and mitigation metrics.
24. **Do high egress bytes confirm exfiltration?** No; require data ownership, object/app/EDR/DLP evidence.
25. **How do precision and recall differ?** Precision measures true-alert ratio among alerts; recall measures fraction of real events caught.
26. **Why use holdout validation sets?** Prevents overfitting thresholds to specific past incidents.
27. **Why is auto-blocking shared CDN IPs dangerous?** Disrupts legitimate traffic across customers while rarely isolating one actor.
28. **Which metadata belongs in a high-quality alert?** Rule/version, scope, UTC window, observed/expected bounds, quality, evidence, owner, and runbook.
29. **How do bastion thresholds differ from public ingress thresholds?** Bastions prioritize peer/admin identity anomalies; public ingress prioritizes capacity, RPS, errors, SLOs, and edge threats.
30. **Why doesn't healthy app latency rule out compromise?** Stealthy low-volume unauthorized actions thrive even on fast apps.
31. **How do you verify a detector actually works in Prod?** Check effective rules, source health/coverage, permitted synthetic probes, routing, and on-call acks.
32. **What must you inspect if a rule goes silent right after a schema migration?** Parser versions, action mappings, filters, collector health, and replays.

### Integrated Design Exercise

An enterprise operates **Internet-facing APIs** behind CDN/WAF/load balancers, **VPN/ZTNA** for staff, **Kubernetes microservices**, private-subnet production databases, internal DNS resolvers, and cloud VPC flow logs. Simultaneously, SOC sees three reports: surging API traffic, a bastion reaching unfamiliar servers, and one collector going silent.

Design the detection-engineering architecture covering:

1. **Telemetry pipeline diagram** from sensors to SIEM, PDP/PEP/firewalls/app audits, and on-call routing.
2. **Source inventory, metric types/units** (counter/gauge/events/flows), and observation points.
3. **Static threshold rules** for utilization/drops, link/VPN health, and collector `NO_DATA`.
4. **Adaptive baselines** for API QPS, DNS NXDOMAIN, VPN logins, and time-of-week backup egress.
5. **Behavioral rules** for new bastion peers, rare DNS lookups, East–West graph drift, and unauthorized admin actions.
6. **Time window specs:** event time, aggregation, sampling, allowed lateness, M-of-N, and hysteresis.
7. **Risk/severity routing** tied to asset criticality, confirmed impact, and confidence/quality.
8. **Correlation** across firewalls/IDS/flows, WAF, IdP/EDR, Kubernetes, and business change calendars.
9. **Suppression design** for authorized load tests preserving critical security and data-quality alerts.
10. **Validation testing** for TP/FP/FN/unknown using lab replays without live unauthorized attack traffic.
11. **Safe responses** for DDoS, credential abuse, and suspected exfiltration with tight scope, rollbacks, and SLO guards.
12. **Operational dashboards** tracking precision/actionability, TTD, duplicate ratios, stale sensors, delivery lag, and false-positive hours.
13. **Triage runbooks** guiding alerts through verified conclusions with owners, evidence, and remaining unknowns.

**Grading criteria:** designs must explain **why detectors fire or stay silent, whether input data is trustworthy, whether activity aligns with service/workload context, and which responses are safe**—while proving **no multi-hop double counting and clear tracking of blind zones**.

## 34. Checklist for Threshold and Behavioral Alerting Deployment

- [ ] **Inventory of network sensors and log sources** mapped across accounts/VPCs/VNets/interfaces/Pods, IPv4/IPv6, and DR?
- [ ] Every detector defines clear **use case, owner, asset scope, severity, and runbook**?
- [ ] **Network capacity/SLO alerts** kept distinct from security threat hypotheses?
- [ ] Appropriate **counter/gauge/histogram/event/flow schemas** and units selected?
- [ ] Counters use **reset-aware rates**, and zero/missing capacities never divide by zero?
- [ ] Queries using **COUNT/SUM/AVG/MAX/P95/DISTINCT/RATIO** verified for exact semantics?
- [ ] Ratio thresholds enforce **minimum denominators/sample sizes** and negative controls?
- [ ] Time windows specify **UTC event time, ingestion lag, aggregation, and late arrivals**?
- [ ] **Tumbling/sliding geometry, M-of-N persistence, duration, and high/clear hysteresis** documented?
- [ ] **NO_DATA/STALE** treated explicitly as distinct states, never coerced to 0 or healthy?
- [ ] Alerts active for **collector heartbeats, source coverage, parser faults, sampling/skipping, and ingestion lag**?
- [ ] Flows recognized cleanly as potentially **sampled, aggregated, duplicated, or multi-vantage**?
- [ ] Volume tracking uses a strict **accounting boundary** avoiding double counting?
- [ ] Source verdicts (**ACCEPT/REJECT/DROP/DETECT/CHALLENGE**) retain original semantics?
- [ ] IP/asset/Pod/ServiceAccount enrichments use **time-aware mappings** with NAT/proxy context?
- [ ] Baselines grouped by **workload/service role, environment, time-of-week, and business calendars**?
- [ ] **Cold-start / peer-group baselines** prevent prematurely learning early traffic as normal?
- [ ] Baselines enforce **minimum samples, versions/provenance, and incident exclusions**?
- [ ] **Seasonality, concept drift, and baseline poisoning** mitigated explicitly?
- [ ] Statistical calculations (**z-score, MAD, EWMA, percentiles**) document assumptions and boundaries?
- [ ] Low-and-slow detectors employ **long-horizon features** for unfamiliar peers and ports?
- [ ] Coverage addresses **DNS anomalies, lateral movement, unusual egress, auth, TLS/VPN, and DDoS** per threat model?
- [ ] Never concludes **confirmed attack/exfiltration** from high bytes, entropy, or REJECT counts alone?
- [ ] Alerts carry **identity, resource, UTC window, baseline/threshold, confidence, and quality**?
- [ ] **Deduplication and correlation** prevent repeated paging per evaluation on ongoing incidents?
- [ ] Suppressions specify **scope, owner, expiration, and approval/audit** without masking out-of-scope critical alerts?
- [ ] **Parent–child dependency incidents** preserve independent compromise evidence?
- [ ] Severity weights **criticality, confidence, actual impact, and urgency**, not merely threshold exceedance?
- [ ] **Precision, recall, TTD, and actionability** evaluated on properly labeled and holdout datasets?
- [ ] **Unknown/unreviewed** tracked cleanly instead of auto-marking untriaged alerts as FPs?
- [ ] Managed via **policy-as-code, peer review, shadow mode, canaries, rollback, and detector versioning**?
- [ ] Post-rollout checks verify **effective rules, source health, pager receivers, and owner acks**?
- [ ] **Auto-blocks/rate limits** enforce narrow asset scopes, safe rollbacks, and false-block SLOs?
- [ ] Protected by **IAM, encryption, privacy controls, redaction, retention, and evidence RBAC**?
- [ ] Independently monitors **disabled detectors, edited suppressions, sink IAM/KMS changes, and model retrains**?
- [ ] Verified with **authorized synthetic positive/negative tests** including missing and late edge cases?
- [ ] Triage runbook follows **observation → hypothesis → corroboration → response → feedback**?
- [ ] Post-mitigation checks verify **legitimate service recovery and continued DENY on unauthorized paths**?
- [ ] Blind spots, quality gaps, and residual risks clearly documented in incident reports?

**Conclusion:** **Threshold alerting** excels at catching metrics crossing operational or policy limits; **behavioral alerting** catches unusual connection topologies, timing, identities, and service relationships even at tiny volumes. Both remain reliable only when **telemetry is complete and quality-labeled, aggregations hold cleanly, baselines stay conditional, windows stay explicit, rules pass tests, and alerts correlate against independent evidence**. Effective network monitoring aims to **detect early, cut false alarms, surface sensor blind spots immediately, route cleanly to owners, and execute high-impact responses only under verified safety bounds**—always balancing **risk reduction against connectivity, segmentation integrity, and data protection**.
