# Mean Time to Detect (MTTD): Measuring Security Incident Detection Time with Reliable Data

## 1. Learning Objectives

After this lesson, learners can:

- Explain **Mean Time to Detect (MTTD)** in a **security assurance** program, distinguishing MTTD from alert acknowledgement time, triage time, response time, and remediation time.
- Establish clear operational definitions for **incident start**, **detection point**, **incident scope**, **measurement period**, **observation window**, and inclusion/exclusion rules.
- Calculate MTTD from a timestamped incident set and present it alongside **median**, **p90/p95**, sample size, coverage, missing data, and distribution properties.
- Distinguish **event time**, **ingestion time**, **alert generated**, **alert delivered**, **analyst acknowledged**, and **incident confirmed**; avoid collapsing these milestones into one misleading figure.
- Identify biases from **selecting only detected incidents**, log retention, unconfirmed incidents, telemetry blind spots, clock skew, delayed ingestion, and detection rule changes.
- Design data models, audit queries, dashboards, and evidence so MTTD calculations are reproducible, explainable, and comparable under consistent conditions.
- Evaluate detection engineering improvements based on **detection quality, coverage, false negatives, precision, operations, and business risk**, rather than optimizing MTTD in isolation.
- Design tests and the **claim → control → test → evidence → assessment** chain for early incident detection objectives.

This lesson belongs to the **Metrics and Reporting** chapter in the `SECURITY_SECURITY_ASSURANCE` service. This service builds an **evidence-based** evaluation that systems meet security objectives—from risk analysis, requirements, and security controls to testing, auditing, and finding remediation; the assurance program operates continuously across development and operations. MTTD is a useful measure of detection capability, yet **does not prove on its own that the entire security program is effective**. Definitions, source data, scope, and potentially unseen incidents must also be assessed.

## 2. What Is MTTD and What Question Should It Answer?

**Mean Time to Detect (MTTD)** is the **average time from a defined incident start milestone to a predefined detection milestone**, across eligible incidents within an observation period.

For Security Operations/SOC programs, the common intuition is:

> On average, how long does it take from when a security incident begins until systems or people recognize an actionable signal according to organizational criteria?

**"Detection"** is measured differently across organizations: an actionable alert appearing in SIEM/SOAR, a detector publishing a finding, or an analyst confirming suspected compromise. Therefore, **no default timestamp means the same thing across all systems**. Comparing MTTD requires locking definitions and stating them explicitly in every report.

For example, an attacker logs in without authorization at 10:00, the audit source sends the event to SIEM at 10:02, the detector sends an alert to the SOC at 10:07, an analyst opens a ticket at 10:14, and the incident is confirmed at 10:30. If the organization defines detection as the **first actionable alert delivered to the SOC queue**, detection time is **7 minutes**. If detection is defined as **analyst confirms the incident**, time is **30 minutes**. Both figures **must never share the label MTTD without specifying the end milestone**.

### 2.1. What Is MTTD Used For?

- Measure whether detection controls emit **timely** signals for known in-scope incidents.
- Track improvements from adding log sources, fixing rules, correlating events, cutting pipeline lag, or adjusting on-call schedules.
- Track hard-to-spot intrusions: credential abuse, data exfiltration, privilege escalation, lateral movement, insider misuse.
- Link outcomes to BIA, risk appetite, and the ability to limit damage before an attacker executes the next step.
- Evaluate threat detection and security assurance programs through scenario-based testing, not dashboards alone.

### 2.2. What MTTD Cannot Say on Its Own

A low MTTD **does not** guarantee that:

- The system detects **all incidents**.
- Detection rules have good precision or few false positives.
- SOC triage and containment are fast enough.
- The attacker has not already read/altered data.
- All assets, regions, tenants, and identities are monitored.
- Logs remain complete and untampered by the attacker.
- Actual business risk has decreased.

**A good metric is meaningful only when its measurement scope and unmeasured limits are disclosed.**

## 3. Distinguishing MTTD from Closely Related Time Metrics

An incident passes through multiple stages. Each stage has different accountable owners and latencies.

| Metric/Concept | Start | End | Meaning |
|---|---|---|---|
| **Time to telemetry availability** | Event at source | Event available in pipeline/warehouse | Ingest health and time to deliver data to detector |
| **Detection latency** | Observable signal per rules | Detector emits valid signal | Speed of rule/correlation logic |
| **MTTD (per approved definition)** | In-scope incident starts | Selected detection milestone | End-to-end detection capability per definition |
| **Mean Time to Acknowledge (MTTA)** | Alert/finding enters queue | Responder/team confirms receipt | On-call readiness and intake speed |
| **Time to triage / confirm** | Qualifying alert | Validity and initial scope verified | Triage quality and speed |
| **Time to contain / MTTC (if used)** | Disclosed start milestone | Containment effective per criteria | Damage-limitation capability |
| **MTTR** | Org-defined milestone | Restore/remediate/respond per definition | Must specify whether "R" means respond, recover, resolve, or repair |
| **Attacker dwell time** | Attacker holds unauthorized presence/privilege | When that presence ends | Not synonymous with MTTD or containment time |

The acronym **MTTR** has multiple usages; reports must write the full metric name, milestones, and units. A falling "MTTD" paired with a rising MTTA may leave total time to containment unchanged.

### 3.1. Example Timeline

```mermaid
flowchart LR
    A["T0: unauthorized activity starts"] --> B["T1: log written at source"]
    B --> C["T2: log arrives at SIEM"]
    C --> D["T3: detector emits actionable signal"]
    D --> E["T4: alert arrives at SOC queue"]
    E --> F["T5: analyst acknowledges"]
    F --> G["T6: incident confirmed"]
    G --> H["T7: containment effective"]
    H --> I["T8: eradication / recovery verified"]
```

Milestones may not appear in strict order across all systems: an analyst might spot an issue manually before a rule fires, a source might backfill post-incident, or alerts might route straight to on-call bypassing the SOC. Therefore store **actual timestamps and detection methods**, rather than forcing a rigid hypothetical timeline onto every case.

### 3.2. Never Use Ticket Creation Time as "Incident Start"

A ticket opened at 10:30 may describe activity that started at 09:00. Using `ticket.created_at` as start time artificially shrinks MTTD. Conversely, an alert carrying the original event timestamp that was backfilled into SIEM hours later must not be treated as if the detector knew immediately when the event occurred.

## 4. Defining the Start Milestone: Incident Start / T0

**T0** must be defined by **scenario type and assessment goal**. Not every incident has an exact start timestamp.

### 4.1. Common Options

| Scenario | Usable T0 | Risk to Avoid |
|---|---|---|
| Credential compromise | First evidenced unauthorized use of credential in scope | Using time key leak was discovered instead of first abuse |
| Unauthorized login | Unauthorized login session starts | Confusing failed logins or valid attempts with compromise |
| Privilege escalation | First unauthorized privilege takes effect or escalation action confirmed | Confusing submitted request with committed change |
| Lateral movement | First confirmed lateral movement behavior | Omitting unlogged assets |
| Malware execution | First evidenced malicious execution | Using only file discovery timestamp |
| Data exfiltration | When unauthorized data extraction begins per definition | Avoid inferring from legitimate downloads or total egress |
| Ransomware | May choose first unauthorized activity, not merely visible encryption | Compromise may sit quiet for days |
| Synthetic detection exercise | When tester actively initiates approved scenario | Do not equate with real incidents if attack paths differ |

Organizations should document **`start_definition`** per incident type, or a consistent general rule enabling comparison. **Never switch T0 from "initial compromise" to "first known malicious activity" between periods without disclosing the methodology change.**

### 4.2. When Only a Start Interval Is Known

For long-running intrusions, forensics may confirm the incident began **no later than** 02:00 while pre-02:00 logs expired past retention. Then:

- `earliest_confirmed_at` may be 02:00.
- `true_start_at` remains **UNKNOWN**.
- Time from 02:00 to detection is only a **lower bound** if compromise actually started earlier.
- Do not include this value in the "exact MTTD" set without noting estimation method and uncertainty.
- You can report an **interval/range** or group under "start estimated."

Good reporting keeps a **primary cohort** with reliable timestamps and separates **insufficient-data cases**.

### 4.3. Do Not Conflate Vulnerabilities with Incidents

When a flaw enters code or a patch is released is not by default T0 of an **intrusion incident**. That belongs to another metric such as **time to remediate vulnerabilities**. Only if a program explicitly defines measuring *time to discover a vulnerability* should the metric name and formula reflect that purpose, never folding it into security-incident MTTD.

## 5. Defining the Detection Milestone: Detection Timestamp / Td

The MTTD endpoint should be an **observable, traceable event** aligned with team objectives.

### 5.1. Differing Milestones

| Milestone | Meaning | Should It Be Called "Detected"? |
|---|---|---|
| First malicious event logged | Source records activity | Not yet; event may sit unread in storage |
| First ingestion at detector | Detector has input data | Not yet; detector may emit no signal |
| Rule match | Rule condition satisfied | Only if agreed and signal is actionable |
| Alert generated | Detector generates alert | Possibly, if alert has quality and is emitted |
| Alert delivered to SOC | Signal reached where humans or automation can act | Suitable as Td if predefined |
| First analyst recognition | Analyst notices signs suspected as incident | Suitable for dedicated human-detection definition |
| Incident confirmed | Real incident verified | Typically a triage/confirmation metric; do not mix with alert-based MTTD |
| Ticket opened | Workflow records case | Meaningful only if timestamp genuinely reflects detection |

### 5.2. Recommended Convention for a Program

An organization might adopt:

> **Td is the earliest timestamp at which an actionable security signal, later confirmed related to the incident, is published to the SOC queue or accountable responder.**

Minimum conditions:

- Signal is properly linked to `incident_id` and `detection_id`.
- Reliable `signal_available_at` or `alert_delivered_at` exists; never use `event.occurred_at` as when the detector knew.
- Defined **actionable**: conveys actor, target, behavior, scope, and confidence sufficient to begin triage.
- Subsequent confirmation clarifies it is a **true incident**, but **never rewrites when the signal arrived**.
- If human-detected manually, record source and when the info was recognized per procedure.

This is **one illustrative definition**, not the only standard. What matters is documenting the chosen method and never shifting it to suit desired numbers.

### 5.3. Do Not Backdate Detection Using Event Time

A cloud log has `event_time = 10:00`, arrives at SIEM at 10:15, and the detector runs at 10:18. If the related alert is created and available at 10:18, **Td = 10:18 under alert-based convention**, not 10:00.

If a pipeline backfills after 24 hours, the detector cannot claim real-time detection at T0. Measure **event-to-ingest latency** and **ingest-to-alert latency** separately.

## 6. MTTD Formula and Conditions for Use

For `N` eligible incidents with reliable T0 and Td:

\[
\mathrm{TTD}_i = T_{d,i} - T_{0,i}
\]

\[
\mathrm{MTTD} = \frac{\sum_{i=1}^{N}\mathrm{TTD}_i}{N}
\]

Where:

- `TTD_i`: detection duration of incident `i`.
- `T0_i`: incident start timestamp per convention.
- `Td_i`: detection timestamp per convention.
- `N`: number of **validly measured** incidents, not automatically total incidents.
- Unit: seconds, minutes, hours, or days; must be explicitly stated.

Negative values, misordered timestamps, inconsistent timezones, or missing T0/Td **must never be rounded to 0**. They must generate **data-quality findings** for investigation and separate reporting.

### 6.1. Manual Calculation Example

Suppose four confirmed incidents share the same T0/Td definition:

| Incident | T0 (UTC) | Td (UTC) | TTD |
|---|---|---|---:|
| `INC-01` | 00:00 | 00:06 | 6 min |
| `INC-02` | 10:00 | 10:18 | 18 min |
| `INC-03` | 12:00 | 12:03 | 3 min |
| `INC-04` | 20:00 | 20:33 | 33 min |

\[
\mathrm{MTTD}=\frac{6+18+3+33}{4}=15\text{ minutes}
\]

Sorted TTD ascending: **3, 6, 18, 33**.

- **Mean:** 15 minutes.
- **Median:** average of second and third values, `(6 + 18)/2 = 12` minutes.
- **p90 by nearest-rank rule:** value at position `ceil(0.9 × 4) = 4`, which is **33 minutes**.
- **Sample size:** `N = 4`.

Four incidents is a very small sample, so percentiles shift sharply and must not be interpreted as stable properties of the whole environment.

### 6.2. Example with an Outlier

Adding one incident taking **8 hours = 480 minutes** to detect yields a new MTTD:

\[
\mathrm{MTTD}=\frac{6+18+3+33+480}{5}=108\text{ minutes}
\]

Whereas the **median of the five values** is only **18 minutes**. Mean jumps markedly due to one long detection. That likely reflects a serious issue, not a "statistical error" to delete from reporting.

Present **mean alongside median, tail latency, sample size, and outlier details with root-cause analysis**.

## 7. Selecting Cohorts and Denominators: Which Incidents Count?

A program cannot compare MTTD if each month selects incident sets differently.

### 7.1. Mandatory Decisions

- **Unit:** incident, attack campaign, affected asset, finding, or detection episode?
- **Period:** incidents started in period, detected in period, or closed in period?
- **Confirmation level:** confirmed incidents only, or include validated simulations?
- **Severity/risk:** all levels or high/critical only? Classified when?
- **Environment:** production, staging, lab, DR, tenant-managed?
- **Detection source:** automated SOC, external notice, user report, red team, retrospective audit?
- **Duplicate incidents:** does a campaign firing 30 alerts count as 1 incident or 30?
- **Missing T0/Td:** excluded from mean yet still reported by count and reason?
- **Undetected by period end:** how handled?
- **Reopened/merged incidents:** do they alter samples and report versions?

### 7.2. Two Frequently Confused Cohort Rules

**Occurrence-time cohort:** take incidents with T0 in the month. Answers "how fast were incidents starting this month detected?", yet at month-end cutoff some may remain **undetected or unverified**, causing right-censoring.

**Detection-time cohort:** take incidents with Td in the month. Answers "how old were the lingering incidents the SOC caught this month?", yet can mix incidents that started months earlier and skew trends.

Both are useful, **but never mix them** inside one MTTD series. Every report must state the cohort rule and restatement policy when investigations uncover more data.

### 7.3. Avoid Counting Alerts as Incidents

An attacker sends 200 requests firing 30 alerts, creating 5 findings consolidated into one incident. If the metric is defined per **incident**, compute **one TTD** per approved rule rather than splitting one case into multiple records simply because multiple alerts fired.

Conversely, if one incident spans two distinct attack phases, you may need metrics per **detection objective/attack stage** to avoid masking early phase-1 detection paired with missed phase-2 escalation. Name the metric and unit-of-analysis clearly in that case.

## 8. Undetected Incidents and the Censoring Problem

**MTTD computed on detected incidents is a conditional metric.** It never reveals how many incidents went completely undetected.

### 8.1. What Is Right-Censoring?

Suppose a simulated exercise begins at 10:00 and the measurement window closes at 11:00 without any detector alert. True TTD, if ever detected later, is **greater than 60 minutes**; never:

- Record TTD = 0.
- Record TTD = 60 minutes as if detected at 11:00.
- Drop the test from the sample without reporting a detection failure.
- Claim the detector saw "no incidents" because zero alerts fired.

This is a **censored** observation: we know only that detection had not occurred by window end. For synthetic exercises, T0 is known precisely and you can report **detection rate within time budget** alongside MTTD for successful detections.

### 8.2. Missingness Types to Distinguish

| Status | Example | How to Report |
|---|---|---|
| `DETECTED_VALID` | T0 and Td evidenced, consistent convention | Include in TTD distribution |
| `START_UNKNOWN` | Incident detected but start time unknown | Exclude from exact mean; report gap |
| `DETECTION_TIME_UNKNOWN` | Case exists but signal arrival time unknown | Fix audit/ticket pipeline |
| `NOT_DETECTED_WITHIN_WINDOW` | Exercise with known T0 finishes window without signal | Censored / negative outcome |
| `CLOCK_INCONSISTENCY` | Td earlier than T0 due to bad timestamps or differing rules | Data-quality error; never clamp to 0 |
| `OUT_OF_SCOPE` | Scenario outside approved measurement program | Report out-of-scope with rationale |
| `DUPLICATE` | Multiple alerts for same incident | Deduplicate per rules, keep lineage |
| `RETROSPECTIVE_DISCOVERY` | Next month's investigation uncovers last month's incident | Document period restatement and actual detection date |

### 8.3. Why Can a Low MTTD Be a Bad Sign?

Suppose period A catches 90 of 100 test scenarios with mean TTD = 18 minutes. Period B catches only the 30 easiest scenarios with mean TTD = 3 minutes. Looking at MTTD alone, period B **looks better** while detection coverage plunged from 90% to 30%.

**Without detection rate/recall or canary coverage, MTTD incentivizes ignoring hard scenarios.**

For real incidents, undetected counts cannot be directly observed completely. Use **authorized red-team/purple-team exercises, backtesting, threat hunting, external reports, and retrospective incident discovery** to estimate and surface gaps; never treat observed incidents as the entire truth.

## 9. Mean, Median, p90/p95, and Distribution Analysis

MTTD is an average, yet time distributions are usually **right-skewed**, with long tails from intrusions lasting weeks or months before discovery.

### 9.1. Metrics to Present Together

| Metric | Answers | Limitation |
|---|---|---|
| **Mean TTD** | Average time over valid cohort | Sensitive to outliers and misses undetected incidents |
| **Median TTD (p50)** | Half of incidents detected faster than this | Hides the very slow tail |
| **p90/p95 TTD** | Threshold covering most sample incidents | Unstable on small samples; state percentile method |
| **Maximum TTD** | Slowest detected incident in cohort | Dependent on sample size |
| **N valid** | How many incidents were accurately measured? | Low N makes trends noisy |
| **Excluded/unknown/censored** | How many cases lacked exact TTD? | Cannot be omitted from conclusions |
| **Detection coverage** | Share of scenarios/subjects with valid mechanisms & tests | Paper coverage ≠ real recall |
| **Within-target detection rate** | % scenarios with Td within approved threshold | Denominator must be all eligible tests |
| **Severity/risk breakdown** | Are high-risk groups detected early? | Small groups and shifting classifications |

### 9.2. Percentiles Have Multiple Definitions

With four observations, **nearest-rank p90 = 33 minutes**, whereas continuous interpolation in SQL/stats tools can return a different number. Dashboards must state the **percentile method**, tie-handling, and denominator. Never compare directly if two systems use different definitions.

### 9.3. Never Take an Unweighted Average of Averages Arbitrarily

Suppose team A has 2 incidents averaging 10 minutes; team B has 18 incidents averaging 30 minutes. Simple average `(10+30)/2 = 20` minutes is **not** the mean over 20 incidents. Incident-level mean is:

\[
\frac{2\times10+18\times30}{20}=28\text{ minutes}
\]

Use unweighted averages across teams only if **team is the explicit target unit**, clearly defined and never labeled incident-level MTTD.

### 9.4. Should You Set an MTTD Target?

Set targets by **risk scenario**, e.g., "simulated misuse of privileged cloud IAM must alert the SOC within 10 minutes for production accounts with compliant telemetry." One blanket threshold across all incidents makes little sense when mixing credential theft, stealthy exfiltration, noisy ransomware, and physical issues.

Thresholds in this lesson are **hypothetical for learning**, not universal standard or vendor mandates.

## 10. Segmenting Results Before Comparing

Overall MTTD can fall simply because easy-to-spot incidents grew as a share, not because detection improved for the same threat.

### 10.1. Useful Segmentation Dimensions

- **Threat/use case:** account takeover, privilege escalation, lateral movement, suspicious API access, exfiltration.
- **Asset:** endpoints, cloud control plane, Kubernetes, identity provider, applications, OT if relevant.
- **Severity and business criticality:** high/critical and BIA-critical systems.
- **Detection source:** EDR, SIEM rules, cloud-native findings, human reports, vendor notices, threat hunts.
- **Environment:** production, staging, region, tenant, data sensitivity.
- **Operating hours:** on-shift, after-hours, holidays; separate MTTA to avoid blaming detectors for intake delays.
- **T0 type:** known-from-exercise, first confirmed malicious activity, forensic-estimated.
- **Evidence confidence:** exact, estimated, interval, retrospective.
- **Control maturity:** before/after rule rollout or pipeline/normalization changes.

Groups with tiny N must be annotated; avoid slicing into many tiny subgroups and claiming absolute rankings without uncertainty.

### 10.2. Simpson's Paradox Intuitively

If period A's incidents are mostly **stealthy intrusions** taking hours to spot while period B's are mostly noisy **brute force**, overall MTTD can improve even if MTTD **within every category** worsened. Segment consistently and explain **cohort composition shifts** before crediting a new rule.

### 10.3. Severity Is Often Assigned Post-Detection

Measuring only "critical incidents" by final severity introduces bias because slow-to-detect incidents often escalate to higher severity due to accumulated damage. Reports should state when severity was assigned and whether reclassifications occurred; never claim causality from a correlation chart alone.

## 11. Data Model for Auditable MTTD Calculation

An auditable record separates **incident facts**, **detection signals**, **timestamp provenance**, and **assessment metadata**.

### 11.1. Minimum Fields

| Group | Fields | Purpose |
|---|---|---|
| Incident identity | `incident_id`, `scenario_id`, `case_version` | Deduplication and lineage across merges/reopens |
| Scope | `environment`, `asset_ids`, `tenant_ids`, `risk_tier` | Identifies measured systems |
| Incident start | `started_at`, `start_method`, `start_confidence` | Determines T0 |
| Detection record | `detection_id`, `detector_id`, `signal_available_at` | Determines Td |
| Signal quality | `actionable`, `validated_relevance`, `rule_version` | Excludes unrelated noisy alerts |
| Lifecycle | `alert_created_at`, `alert_delivered_at`, `acknowledged_at`, `confirmed_at` | Separates MTTD from triage |
| Pipeline | `event_time`, `ingested_at`, `collector_health` | Diagnoses source lag |
| Measurement | `metric_version`, `cohort_rule`, `unit`, `cutoff_at` | Reproduces reports |
| Evidence | `start_evidence_ref`, `detection_evidence_ref`, `reviewer` | Verifies sources |
| Data quality | `quality_flags`, `exclusion_reason`, `clock_sync_status` | Surfaces blind spots |
| Accountability | `incident_owner`, `detection_owner`, `assessor` | Resolves gaps and approves |

### 11.2. Sample Incident Measurement Record

```yaml
measurement_id: MTTD-ASMT-2026-028
metric: mean_time_to_detect
metric_definition_version: "2.0"
unit_of_analysis: confirmed_incident
cohort_rule: incident_started_in_period
cohort_period_utc:
  from: "2026-11-01T00:00:00Z"
  to_exclusive: "2026-12-01T00:00:00Z"
detection_milestone: first_valid_actionable_signal_delivered_to_soc
incident:
  incident_id: INC-2026-042
  scenario: "Unauthorized privileged role grant"
  environment: production
  asset_scope: ["cloud-account-prod-a"]
  started_at: "2026-11-28T10:00:00Z"
  start_method: "First confirmed unauthorized role assignment"
  start_confidence: confirmed
  start_evidence_ref: "evidence://incident-042/iam-action"
detection:
  detection_id: DET-2026-772
  detector: "iam-privilege-escalation-rule"
  rule_version: "4.1"
  signal_available_at: "2026-11-28T10:07:00Z"
  actionable: true
  validated_relevance: confirmed
  evidence_ref: "evidence://incident-042/alert-delivery"
measurement:
  ttd_minutes: 7
  status: VALID
  checked_at: "2026-11-28T13:00:00Z"
  reviewer: "security-assurance"
limitations:
  - "Do not use this value to conclude overall detection rate"
```

This is **illustrative data**, not a real incident or real evidence. `evidence://` paths are simulated references. `ttd_minutes: 7` is trustworthy only after T0/Td evidence and measurement rules are verified.

### 11.3. Data Invariants to Check

- `signal_available_at >= started_at` for primary measurements; reversed orders must be investigated rather than silently fixed.
- Incident identifiers must be unique; multiple alerts reside in a child table preserving links.
- Timestamps use UTC with offset or governed conversion standards.
- Every result carries `metric_definition_version` and report generation date.
- Post-investigation edits to T0 require history/versioning, never silent overwrites.
- Detection signals marked valid require sources and verification methods.
- Missing events must never default `null` to `now()`, 0, or averages.
- Never shorten TTD after fixing a rule by reusing original event timestamps from backfilled events.

## 12. Calculating MTTD with SQL and Verifying Results

Suppose the organization normalized two tables:

- `incidents(incident_id, started_at, incident_state, scenario, environment, start_confidence)`.
- `detection_signals(signal_id, incident_id, signal_available_at, actionable, validated_relevance, source)`.

Convention: cohort is **confirmed incidents starting in November 2026**, Td is **earliest confirmed-relevant actionable signal**, UTC timestamps; insufficient data surfaces in separate groups.

### 12.1. Illustrative PostgreSQL Query

```sql
WITH cohort AS (
    SELECT
        incident_id,
        started_at,
        scenario,
        environment,
        start_confidence
    FROM incidents
    WHERE incident_state = 'confirmed'
      AND started_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
      AND started_at <  TIMESTAMPTZ '2026-12-01T00:00:00Z'
      AND environment = 'production'
),
first_actionable AS (
    SELECT
        incident_id,
        MIN(signal_available_at) AS detected_at
    FROM detection_signals
    WHERE actionable = TRUE
      AND validated_relevance = 'confirmed'
      AND signal_available_at IS NOT NULL
    GROUP BY incident_id
),
measured AS (
    SELECT
        c.incident_id,
        c.scenario,
        c.started_at,
        f.detected_at,
        CASE
            WHEN c.start_confidence = 'confirmed'
             AND f.detected_at >= c.started_at
            THEN EXTRACT(EPOCH FROM
                (f.detected_at - c.started_at)) / 60.0
            ELSE NULL
        END AS ttd_minutes,
        CASE
            WHEN c.start_confidence IS DISTINCT FROM 'confirmed'
                THEN 'START_NOT_VERIFIED'
            WHEN f.detected_at IS NULL
                THEN 'NO_VALID_DETECTION'
            WHEN f.detected_at < c.started_at
                THEN 'INVALID_TIMESTAMP_ORDER'
            ELSE 'VALID'
        END AS measurement_status
    FROM cohort AS c
    LEFT JOIN first_actionable AS f
      ON f.incident_id = c.incident_id
)
SELECT
    COUNT(*) AS cohort_incidents,
    COUNT(*) FILTER (
        WHERE measurement_status = 'VALID'
    ) AS valid_ttd_count,
    COUNT(*) FILTER (
        WHERE measurement_status = 'NO_VALID_DETECTION'
    ) AS missing_detection_count,
    COUNT(*) FILTER (
        WHERE measurement_status = 'START_NOT_VERIFIED'
    ) AS uncertain_start_count,
    COUNT(*) FILTER (
        WHERE measurement_status = 'INVALID_TIMESTAMP_ORDER'
    ) AS invalid_timestamp_count,
    ROUND(AVG(ttd_minutes), 2) AS mean_ttd_minutes,
    ROUND(
        CAST(PERCENTILE_CONT(0.50)
          WITHIN GROUP (ORDER BY ttd_minutes) AS numeric), 2
    ) AS median_ttd_minutes,
    ROUND(
        CAST(PERCENTILE_CONT(0.90)
          WITHIN GROUP (ORDER BY ttd_minutes) AS numeric), 2
    ) AS p90_ttd_minutes
FROM measured;
```

### 12.2. Reading Results Properly

- `AVG` and `PERCENTILE_CONT` ignore `NULL`, so time stats reflect only the **VALID** set. Dashboards must display `cohort_incidents` and `valid_ttd_count` alongside results.
- `PERCENTILE_CONT` uses **continuous interpolation**, which may differ from the nearest-rank example in section 6; never mix methods.
- Confirmed incidents with **no valid signal in the store** yield `NO_VALID_DETECTION`; this **does not prove the SOC missed detection via other channels** if the signals table omits human/vendor reports.
- Queries never discover **completely unknown incidents**; that is a structural limit of the dataset.
- `start_confidence = confirmed` and `incident_state = confirmed` must be governed by evidence workflows rather than cosmetic string flags.
- If an incident is merged, reopened, or discovered retrospectively, versioning and cohort-update rules are required.

### 12.3. Improvements Needed Before Production

This example illustrates learning logic only. Real systems need **source coverage**, **evidence references**, deduplication conditions, event identities, detection channel types, timezone/clock sync, reporting cutoffs, start-time uncertainty, and data access controls. Incidents lacking `started_at` cannot enter a timestamp-filtered cohort, requiring a **separate data-quality report** counting missing-T0 cases. SQL queries never replace forensic validation of start milestones.

## 13. Telemetry Pipeline Latency and Its Impact on MTTD

A good rule still yields high MTTD if events fail to arrive on time. Fixing the root cause requires decomposing the **end-to-end detection path**.

### 13.1. Commonly Measured Segments

```mermaid
flowchart LR
    A["Event at source"] --> B["Log emitted"]
    B --> C["Collector receives"]
    C --> D["Normalizer/ingester processes"]
    D --> E["Detection rule/correlation runs"]
    E --> F["Alert created"]
    F --> G["SOC queue receives"]
    G --> H["Analyst triages"]
```

Calculable segments:

- **Source emit lag:** `log_emitted_at - event_occurred_at`.
- **Collection lag:** `collector_received_at - log_emitted_at`.
- **Ingest lag:** `queryable_at - collector_received_at`.
- **Rule processing lag:** `alert_created_at - queryable_at` for single-event matches; correlation windows complicate calculation.
- **Delivery lag:** `alert_delivered_at - alert_created_at`.
- **Acknowledgment lag:** `acknowledged_at - alert_delivered_at`.

Do not mechanically add segments when events span multiple sources, correlations, retried deliveries, or manual detection prior to detectors. Identify the **actual path producing the first detection** per incident.

### 13.2. Late Arrival and Backfill

An event carrying `event_occurred_at = 02:00` arrives at the warehouse at 04:00. A retrospective rule firing at 04:05 **did not** detect at 02:00. Using event time instead of `signal_available_at` artificially improves MTTD.

Also separate **rule match `evaluated_at`** from **`alert_delivered_at`**: the detector may calculate promptly while queues stall for 20 minutes. The endpoint must match the chosen definition, with sub-metrics pinpointing bottlenecks.

### 13.3. Pipeline Health Is a Security Control

Reliable MTTD requires telemetry sources to maintain:

- Inventory of mandatory data sources and coverage by account/cluster/region.
- Heartbeats or canaries, especially for low-volume sources.
- Ingestion lag distributions and backlogs over time.
- Schema validation, parser errors, and dropped events.
- Monitoring of log permissions, retention, and tamper resistance.
- Alerts when pipelines disable or behave anomalously.
- Record/sequence reconciliation where sources support it.
- Backfill workflows and data-state flags post-recovery.

**Zero logs does not mean zero attacks.** When collectors fail, report **`DEGRADED/UNKNOWN`** monitoring status instead of a green MTTD dashboard from fewer detected incidents.

## 14. MTTD and Detection Engineering Quality

Detection is not about firing as many alerts as possible. Useful signals require **accuracy, coverage, actionability, and triageability**.

### 14.1. Properties to Examine Alongside MTTD

| Property | Question | Check |
|---|---|---|
| **Coverage** | Do critical attack paths and assets have detections? | Threat/use-case mapping, test matrix |
| **Recall/sensitivity** | How many malicious test scenarios are detected? | Authorized attack simulation, replay |
| **Precision** | % alerts verified as genuinely relevant? | Triage outcomes over alert set |
| **Actionability** | Does the alert carry actor, target, outcome, context, and next steps? | Analyst evaluations, case reviews |
| **Timeliness** | Do signals arrive soon enough to limit impact? | TTD, target-based detection |
| **Resilience** | Does detection survive a source/collector outage? | Pipeline fault tests, alert health |
| **Integrity** | Are data and rules protected from unauthorized edits? | Rule change audits, log access controls |
| **Explainability** | Can rule matches and evidence be explained? | Rule versions, event lineage |
| **Sustainability** | Do noise and operations overload the SOC? | Queues, MTTA, false-positive trends |

### 14.2. Example of an Overly Sensitive Alert

A new rule alerts whenever any user accesses an admin endpoint, seemingly cutting MTTD on admin-abuse incidents. Yet if tens of thousands of valid actions match daily, alerts become non-**actionable**, overloading analysts, raising MTTA, and burying real signals.

If Td is defined as **first valid actionable signal delivered**, noisy generic alerts must not automatically qualify to shrink MTTD.

### 14.3. Avoid Optimizing Dashboards by Shifting Semantics

Never switch from `analyst confirmed` to `rule matched` without bumping the metric version. Never drop hard-to-investigate outliers, split one incident into multiple alerts to inflate successes, drop failed test scenarios from detection-rate denominators, or shift start times to ticket creation. These are forms of **metric gaming** that destroy assurance value.

## 15. Threat Model, Asset Criticality, and Detection Objectives

MTTD should link to **risk to be reduced**, not merely pipeline technical speed.

### 15.1. Start from High-Impact Scenarios

Example:

| Scenario | Asset | Detection Objective | Business Rationale |
|---|---|---|---|
| Unauthorized admin role addition | Cloud production account | Rapid alert on out-of-approval privilege changes | Stop IAM and infra abuse |
| API key exfiltration and abnormal use | Customer-data integration | Spot token misuse within logged scope | Reduce bulk data-read risk |
| Out-of-baseline K8s privileged workload | Production cluster | Detect admission bypass or privileged Pod | Prevent node escalation |
| Bulk reading of sensitive documents | SaaS/data platform | Spot abnormal bulk access | Limit confidentiality impact |
| Logging disabled | Security telemetry plane | Alert on observability degradation | Prevent blind spots and evidence loss |
| Backup deletion/restore failure | DR/backup platform | Detect dangerous backup modifications | Preserve recovery capability |

Targets **should stem from threat modeling, risk appetite, BIA, and system characteristics**. Never assume all attack paths progress at identical speeds or that a 5-minute threshold suits everything.

### 15.2. Detection May Be Early Yet Too Late

Suppose an attacker steals a key and exfiltrates data in 2 minutes; the SOC gets an alert in 4 minutes. MTTD = 4 minutes looks technically fast yet **failed to stop exfiltration**. Evaluate **time-to-impact** alongside preventive/containment controls like least privilege, egress restrictions, rate limits, and policy enforcement.

Security assurance should ask **"did signals arrive early enough to alter the risk outcome?"**, not merely **"was the detector faster than last month?"**.

## 16. Measuring via Purposeful Testing Rather Than Historical Incidents Alone

Real incidents are often rare, have elusive T0, or leave missed incidents unknown. **Authorized purple-team exercises, synthetic injections, and replays** establish controlled T0 and evaluate in-scope detectors.

### 16.1. Test Design

1. Select a **threat scenario** tied to control objectives and critical assets.
2. Define **scope and authorization**: environment, account, timing, safety bounds.
3. Choose **safe operations** causing zero data loss or out-of-scope privilege escalation.
4. Record **T0** from an independent test source: timestamped test harness/control plane.
5. Verify source data and logging health are recorded.
6. Observe **first actionable signal delivered** and its timestamp.
7. Record **true positive/false negative**, detector ID, rule version, and test coverage.
8. Measure TTD if detected; otherwise mark `NOT_DETECTED_WITHIN_WINDOW`.
9. Verify pipeline latency, actionability, and whether analysts needed help interpreting signals.
10. Store evidence and findings; fix rules/pipelines and re-run to verify.

### 16.2. Example Test Matrix

| Test | Approved Scenario | Expected | FAIL/UNKNOWN Condition |
|---|---|---|---|
| `DET-T01` | Unapproved test IAM role change in lab | Alert hits SOC within target window | Missing alert or missing event source |
| `DET-T02` | Valid approved IAM action | No false incident created | Excessive false positives causing overload |
| `DET-T03` | Disable collector in controlled test env | Pipeline-health alert within target | Collector fails while dashboard stays green |
| `DET-T04` | Delayed log arrival/replay with old event-time | Td reflects when signal actually became available | MTTD is backdated |
| `DET-T05` | Authorized Kubernetes security-policy violation | Detection names namespace, workload, actor | Alert unactionable or misses queue |
| `DET-T06` | Simulated bulk access on test data | Detected per approved rule/threshold | Source set not yet onboarded |
| `DET-T07` | SOC queue delivery delayed in sandbox | Alert delivery lag measured and alerted | Only `alert_created_at` stored |
| `DET-T08` | Multiple signals emitted for one scenario | One detection outcome per scenario | Double-counting skews denominator |
| `DET-T09` | Scenario unsupported by detector | Coverage gap logged with owner | Dropped from dashboard undisclosed |
| `DET-T10` | Source logs lack accurate timestamps | Quality flag raised; no bad math | Negative values clamped to 0 |

These are **suggested tests in authorized environments**, not instructions for unauthorized exploitation.

### 16.3. Detection Rate in Test Sets

If 20 independent eligible scenarios run and 16 are detected within a 30-minute window, **within-target detection rate = 16/20 = 80%**. MTTD computed across the 16 detected scenarios must be reported as **MTTD conditional on detection, N=16**; the other four are **undetected within window**.

Never insert `30 minutes` as TTD for the four undetected tests and call it ordinary MTTD. Time-to-event analysis with censoring requires proper statistical methods and explicit footnotes; ordinary mean/median over detected cases alone misrepresents risk.

## 17. Evidence-Based Assurance: MTTD Is an Outcome, Not Standalone Proof

An assurance claim might read:

> "For unauthorized privilege-change scenarios across designated production cloud accounts, the system detects and delivers actionable signals to the SOC within the target time under approved coverage and test conditions."

Proof chain:

**Security objective → Threat scenario → Control → Data source → Detection rule → Test → T0/Td evidence → Result → Scoped conclusion.**

### 17.1. Argument Model

```mermaid
flowchart TD
    G["G1: Detect unauthorized IAM within target across production scope"]
    C["Context: Accounts, attack scenarios, metric version, target"]
    S["Strategy: Check sources, rules, delivery, and response"]
    A["G1.1: Complete audit coverage in scope"]
    B["G1.2: Detector emits actionable signals"]
    D["G1.3: SOC receives signals on time"]
    E1["Evidence: Audit canaries + asset inventory"]
    E2["Evidence: Simulations and rule versions"]
    E3["Evidence: Delivery timestamps + queue health"]
    G -.-> C
    G --> S
    S --> A
    S --> B
    S --> D
    A --> E1
    B --> E2
    D --> E3
```

This is an illustrative argument diagram, not certification or proof that a specific environment complies.

### 17.2. Separating Claims to Avoid Misinterpreting Results

| Claim/Subclaim | Required Evidence | Is MTTD Sufficient? |
|---|---|---|
| Source events fully generated | Coverage map, canaries, configs, pipeline health | No |
| Detector emits suitable signals | Rule tests, validation, precision/recall | No |
| Signals reach responders on time | Signal-available timestamps, delivery logs | Partial |
| Incidents detected early | Reliable T0/Td and proper cohort | Conditional |
| SOC acts in time | MTTA, triage logs, containment timelines | No |
| Business impact reduced | Risk/control outcomes, incident analyses | Not directly |
| Results hold after changes | Change/retest and drift monitoring | No |

An `MTTD = 5 minutes` cannot automatically mark **G1 SUPPORTED** if a production cloud account's log source was completely disabled during the period.

### 17.3. Required Evidence Package

- Metric definition/version and approver.
- List of incident IDs, cohort rules, observation cutoff, deduplication rules.
- Start/detection timestamps with sources, confidence, and reviewers.
- Query/logic versions and reproducible calculations.
- Asset inventory and in-period detection coverage.
- Data-quality report: source health, exclusions, missing values, clock skew.
- Detection rule versions, test plans, and positive/negative/failure case outcomes.
- MTTA/triage/containment results when linking to impact.
- Findings, exceptions, remediation, post-fix evidence.
- Conclusion boundaries and reassessment schedule.

## 18. Security Assurance Controls for Measuring MTTD

A program should control both **detection capability** and **measurement reliability**.

| Control ID | Objective | Verification and Evidence |
|---|---|---|
| `MET-MTTD-01` | T0/Td milestones consistently defined | Metric policy, versioned field dictionary |
| `MET-MTTD-02` | Incident and signal IDs never double-counted | Dedup rules, case merge history |
| `MET-MTTD-03` | Timestamps have provenance and proper time sync | Clock checks, event/source metadata |
| `MET-MTTD-04` | In-scope detection sources have coverage | Asset/data-source inventory and canaries |
| `MET-MTTD-05` | Data loss/lag is detected | Collector heartbeats, dropped events, backlogs |
| `MET-MTTD-06` | Actionable signals are verified | SOC reviews, detection rule tests |
| `MET-MTTD-07` | Missing T0/Td and undetected cases reported separately | Data-quality dashboards, censored test outcomes |
| `MET-MTTD-08` | Aggregations include cohort/version, stats, and N | Reproducible queries, report metadata |
| `MET-MTTD-09` | Rule/pipeline changes revalidated | CI/CD/detection-as-code checks, change evidence |
| `MET-MTTD-10` | Evidence protected from unauthorized edits | Access logs, retention, provenance checks |
| `MET-MTTD-11` | Alert delivery to SOC measured independently | Queue timestamps and delivery health |
| `MET-MTTD-12` | Threat/risk-based targets and owned findings | Threat mapping, risk sign-offs, retests |

### 18.1. Testing Negative Cases

Good testing checks more than whether a rule fires. Test **a dropped log source**, **a disabled rule**, **an alert failing to reach the queue**, **clock skew**, **two merged incidents**, or **backfilled events**. Expect the metric to **surface anomalies** rather than producing artificially low TTD.

### 18.2. Limits of Self-Testing

If the same pipeline both generates alerts and evaluates whether alerts reached the SOC, a pipeline outage can vanish both measurement and detection together. Where suitable, use **independent verification sources** (test harnesses, queue audits, canaries, asset inventories outside the tested log pipeline) to raise confidence.

## 19. What Should an MTTD Dashboard Display?

An actionable dashboard separates **summary**, **coverage**, **data quality**, **risk segments**, and **problem cases**.

### 19.1. Suggested Structure

| Block | Fields Displayed | Interpretation |
|---|---|---|
| Summary | Mean, median, p90; unit; period and metric definition | Trend across valid set |
| Population | Total incident cohort, N valid, missing, censored | Prevents looking at one average alone |
| Risk breakdown | MTTD by threat, severity, asset, environment | Identifies slow-to-detect groups |
| Telemetry health | Source coverage, ingest p90, backlog, drop rate | Spots measurement blind spots |
| Detection quality | Exercise recall/within-target rate, precision | Prevents trading time for noise |
| Workflow | MTTA, triage/confirmation lag, containment lag | Identifies post-detection bottlenecks |
| Outliers | Slowest incident IDs with root-cause timelines | Prioritizes remediation |
| Findings | Coverage gaps, stale rules, missing evidence, owners | Ties metrics to action |
| Trend annotations | Rule releases, cohort shifts, onboarding | Prevents misattributing fluctuations |

### 19.2. Example Period Report

```text
MTTD REPORT — PRODUCTION / NOV 2026 (ILLUSTRATIVE)
Metric definition : v2.0 — incident start -> first actionable SOC signal
Cohort           : incidents started Nov 1–30 UTC, confirmed only
Total known      : 18
Valid TTD        : 12
Start uncertain  : 3
No matched signal: 2
Bad time order   : 1
Mean (N=12)      : 42 minutes
Median (N=12)    : 17 minutes
p90 (N=12)       : 96 minutes (continuous percentile)
Source health    : 2 production accounts had audit gaps
Simulation       : 23/30 scenarios detected inside target window
Conclusion       : Conditional MTTD improved on measured incidents;
                   overall coverage and source reliability remain limited.
```

Numbers above are **simulated**. Total 18 breaks cleanly as 12+3+2+1=18 under an agreed priority classification. Yet `no matched signal` does not automatically mean **nobody ever detected the incident**: another detection channel may not have fed the table. Similarly, "source health: 2 accounts had audit gaps" needs specific sources and windows before inferring impact.

### 19.3. Responsible Trend Comparisons

When MTTD drops from 60 to 20 minutes, check:

- Did the cohort rule change?
- Were there more easy-to-detect incidents?
- Did improved start-time accuracy push T0 earlier, raising MTTD even as evidence improved?
- Were recent alerts genuinely actionable?
- Did undetected incidents and data gaps increase?
- Did the new rule raise false positives/MTTA?
- Did p90/p95 tails and critical risk scenarios improve?
- Do controlled before/after tests support causal attribution?

Never claim **"security improved 67%"** solely from MTTD reduction without proving the improvement came from controls without negative side effects.

## 20. Case Study: Slow Detection of Cloud Privilege Escalation

**Hypothetical context:** an organization runs multiple cloud accounts. The SOC has a rule for unusual privilege grants, yet an investigation uncovers an overprivileged automation account used to grant an admin role without approval.

### 20.1. Reconciled Timeline

| UTC Milestone | Event | Evidence |
|---|---|---|
| 09:00 | Unauthorized admin role granted | Cloud audit + effective IAM change |
| 09:01 | Audit event logged at source | Source event metadata |
| 09:12 | Collector pushes event to SIEM | Ingestion metadata |
| 09:15 | Rule creates admin-grant finding | Detection engine record |
| 09:17 | Finding reaches SOC queue | Delivery log |
| 09:35 | Analyst acknowledges and starts triage | SOC workflow |
| 09:48 | Analyst confirms privilege escalation | Investigation timeline |
| 10:10 | Old tokens revoked and effective permissions reduced | IAM state + access checks |

Under the convention Td = **first actionable signal delivered to SOC**, **incident MTTD/TTD = 17 minutes**. The interval `09:17 → 09:35 = 18 minutes` is **time to acknowledge**, excluded from TTD under this definition. `09:00 → 10:10 = 70 minutes` is time to the stated containment milestone, **not MTTD**.

### 20.2. Root-Cause Analysis

From the timeline:

- Event-to-SIEM: **12 minutes** from 09:00 to 09:12; verify source timestamp accuracy.
- SIEM-to-rule: **3 minutes**.
- Rule-to-SOC: **2 minutes**.
- SOC-to-ack: **18 minutes**.
- Ack-to-confirm: **13 minutes**.
- Confirm-to-revoke verified: **22 minutes**.

The biggest MTTD delay sits in **data collection**, not rule logic. Optimizing the rule from 3 minutes to 1 minute trims little TTD while collector blind spots persist.

### 20.3. Improvement Decisions

1. Audit data-source inventories across all accounts and audit permissions.
2. Fix collector lag, add event-delivery canaries, and backlog alarms.
3. Refine rules distinguishing approved grants from out-of-policy grants; cut alert noise.
4. Add health alerts when sources stop emitting expected events.
5. Audit automation/service account privileges and reduce permissions to block exploits.
6. Evaluate SOC staffing and MTTA across shifts.
7. Build an authorized synthetic scenario: test grant in lab, measure T0 and Td independently.
8. Re-run tests under identical definitions and compare TTD, detection rate, p90, and precision.
9. Save evidence and findings; review residual risk.

**The overarching goal is not just faster alerts**, but shrinking how long attackers hold privileges and blocking unauthorized actions upfront with preventive controls.

### 20.4. Misreporting Scenario

The detection team takes `cloud audit event time 09:00` from the alert payload as the detection milestone, reporting MTTD = 0 minutes. This is semantically wrong: the detector got the event at 09:15 and the SOC received it at 09:17. Accurate reporting preserves both `event_occurred_at` and `signal_available_at` to expose latency.

## 21. Another Case Study: MTTD Drops While Detection Capability Deteriorates

Suppose a SOC runs two testing periods with the same 40 scenarios, environment, and 30-minute max window:

| Period | Scenarios with Valid Alert in 30 Min | MTTD on Detected Scenarios | Gap |
|---|---:|---:|---|
| Before change | 34/40 (85%) | 11 minutes | 6 scenarios undetected |
| After change | 22/40 (55%) | 4 minutes | 18 scenarios undetected |

Reading MTTD alone makes results look "7 minutes faster." Yet detection rate plunged **30 percentage points**, likely because rules only caught obvious cases. One must not conclude security effectiveness improved.

### 21.1. Investigation Steps

- Which threats/assets lost scenario coverage?
- Did new rule filters drop a data source?
- Did collectors/normalizers change schemas?
- Did alert noise drop while false negatives rose?
- Did `actionable` scoring change between periods?
- Were any source incidents dropped for lacking T0?
- Do skipped scenarios carry higher risk impact than fast-detected ones?

### 21.2. Bounded Assurance Conclusion

> "Average detection time among detected scenarios fell in the later period, yet detection rate within the 30-minute window dropped from 85% to 55%. Therefore, there is no basis to conclude overall detection improved. Restore coverage for scenarios that lost signals, recheck rules/telemetry, and then compare under identical criteria."

This illustrates **not optimizing an indicator by trading away security objectives**.

## 22. Complementary Indicators and Building a Security Scorecard

MTTD belongs inside a **cause-and-effect scorecard**.

| Group | Indicator | Why Needed |
|---|---|---|
| Threat coverage | Validly tested detection use cases / critical threat scenarios | Shows protective scope |
| Telemetry | Source health, dropped events, p90 lag | Shows observability |
| Detection quality | Precision and recall on test/control cohorts | Verifies speed pairs with accuracy |
| Timeliness | Mean, median, p90/p95 TTD, within-target rate | Shows typical speed and tail |
| Workflow | MTTA, triage confirmation time | Shows whether signals are acted on promptly |
| Response | Time to containment, time to eradication | Shows whether progression is stopped |
| Data quality | Unknown starts, bad ordering, retrospective restatements | Shows measurement trustworthiness |
| Operations | False-positive queue load, analyst capacity, repeat alerts | Shows sustainability |
| Assurance | Overdue findings, retest pass rates, evidence freshness | Shows controls improve and get verified |
| Business risk | Impact, affected data/assets, recovery objectives | Ties metrics to business goals |

**No single score formula** should sum all KPIs into one number without explanation. Especially never let a low MTTD "offset" missing ransomware detection or disabled auditing on critical assets.

## 23. Data Governance and Privacy in Measurement Systems

Calculating MTTD draws on audit logs, alerts, and incident timelines holding sensitive data. Protect the measurement pipeline itself.

### 23.1. Governance Principles

- **Data minimization:** store metadata sufficient for metrics; avoid copying plaintext credentials, secrets, or sensitive payloads unnecessarily.
- **Access control:** role-based access per incident, separating aggregate reports from case details.
- **Integrity and audit:** log edits to T0, Td, severity, merges, and status changes.
- **Retention:** define lifecycles per applicable policy/obligations; never invent universal limits.
- **Privacy:** aggregate and restrict personal identification when reporting team/shift performance.
- **Provenance:** source and test records carry reviewers and evidence references.
- **Versioning:** retain metric definitions, queries, and report revisions to re-verify published periods.
- **Incident confidentiality:** never expose detailed TTPs or unpatched weak configs on broad dashboards.

### 23.2. Using Metrics for Learning and Improvement

If indicators serve as blunt tools to blame individuals, operators get incentives to shift timestamps, downgrade severities, or skip hard cases. Foster a **verifiable reporting culture separating human, process, and technology causes**, prioritizing systemic root causes.

A worse MTTD resulting from better retrospective discovery may reflect **increased transparency**, not automatically operational failure.

## 24. Continuous Measurement and Improvement Loop

A mature MTTD program follows a loop:

1. **Define:** publish T0/Td, unit, cohort, target, rule version, and missing-data handling.
2. **Instrument:** ensure sufficient logs, clock sync, IDs, alert delivery audits.
3. **Validate:** test sources, positive/negative detections, pipeline failure cases.
4. **Measure:** compute TTD per incident and stats with N/missing/censoring.
5. **Review:** analyze risk segments, tail cases, outliers, false negatives, and data sources.
6. **Decide:** prioritize remediation by greatest risk, not easiest indicator.
7. **Implement:** fix sources/collectors/rules, IAM, networks, workflows, or staffing.
8. **Re-test:** use consistent scenarios and semantics; record improvements and regressions.
9. **Report:** present scoped conclusions, limitations, reviewers, and decisions.
10. **Maintain:** spot drift when assets, pipelines, cloud accounts, or threats change.

### 24.1. Definition of Done for a Finding

For example, finding "Slow MTTD due to cloud audit ingest lag" closes only when:

- Source is identified and lag root cause fixed.
- Collector health has matching canaries/alerts.
- Lag is re-measured under representative conditions.
- Detection rules and delivery paths are re-tested.
- End-to-end TTD of target scenarios is measured and meets criteria or residual risk is approved.
- New evidence has IDs, timestamps, asset scope, reviewer, and traceability.
- No unaddressed blind spots remain hidden from reporting.

Merging pipeline code or tweaking config is an **action**, not **evidence of effectiveness**.

## 25. Hands-On Exercise: Calculating MTTD and Assessing Data Quality

**Scenario:** a SOC monitors cloud IAM and Kubernetes. Official definition is `Td = first valid actionable signal delivered to SOC`; T0 is **first confirmed malicious activity**, unit is minutes, cohort is incidents starting in the period.

Simulated data:

| Incident | T0 UTC | Alert Delivered UTC | Status | Notes |
|---|---|---|---|---|
| A | 08:00 | 08:04 | CONFIRMED | Cloud IAM role grant |
| B | 09:10 | 09:28 | CONFIRMED | Suspicious workload identity use |
| C | 10:00 | 10:07 | CONFIRMED | K8s privileged workload |
| D | 11:20 | 12:00 | CONFIRMED | Abnormal bulk data access |
| E | 13:00 | None by 14:00 | TEST_SCENARIO | Purple-team scenario with known T0 |
| F | Unknown | 15:20 | CONFIRMED | Early forensic logs missing |
| G | 16:00 | 15:58 | CONFIRMED | Suspected clock skew or wrong incident linkage |
| H | 17:00 | 17:12 | CONFIRMED | Analyst confirmed only at 17:40 |

### 25.1. Tasks

1. Determine whether A, B, C, D, and H qualify for `TTD`; compute each value.
2. Calculate **mean, median, and maximum TTD** across the five valid cases A, B, C, D, and H.
3. If using p90, state the **calculation method** and explain why N=5 introduces uncertainty.
4. Handle **E**: why not assign TTD = 60 minutes, and why exclude E from the real-incident mean?
5. Handle **F**: what evidence is needed to determine T0, and can a lower bound on dwell/detection time be reported?
6. Handle **G**: propose checks for clock sync, event-time semantics, and incident linkage; why not force TTD = 0?
7. For **H**, explain why Td = 17:12 rather than 17:40 per convention.
8. If the cloud audit pipeline lags 10 minutes and detection rule processing takes 2 minutes, distinguish the sub-metrics to track.
9. Build a **measurement record** for A with start evidence, detection evidence, rule version, asset, reviewer, and result.
10. Design an SQL table or query logic displaying N valid, N missing, and N invalid alongside statistics.
11. Propose an **MTTD scorecard** adding detection coverage, precision, MTTA, pipeline health, and findings.
12. Write an assurance conclusion of 150–250 words: what is proven, what is UNKNOWN, sample limits, and next verification steps.

### 25.2. Self-Assessment Hints

- **A:** 4 minutes.
- **B:** 18 minutes.
- **C:** 7 minutes.
- **D:** 40 minutes.
- **H:** 12 minutes, because 17:12 is when the signal reached the SOC; 17:40 is the confirmation milestone.
- **Mean:** `(4 + 18 + 7 + 40 + 12)/5 = 16.2 minutes`.
- **Median:** sorted `4, 7, 12, 18, 40`, median **12 minutes**.
- **Maximum:** **40 minutes**.
- **E:** undetected within the 60-minute window; a `NOT_DETECTED_WITHIN_WINDOW` test requiring separate detection-rate reporting.
- **F:** missing T0; never assign 0; investigate other forensic sources and show uncertainty.
- **G:** negative ordering is a data-quality finding; verify timestamp sources before computing.
- **H:** never switch Td definition from alert-based to confirmed-based when comparing results.

A strong solution **separates real-incident cohorts from synthetic exercises**, keeps ineligible cases visible in reporting, and plans evidence improvements.

## 26. Common Mistakes

1. **Failing to define T0/Td:** teams call two different milestones MTTD.
2. **Using event timestamp inside an alert as detection time:** hides backfill and delivery lag.
3. **Using ticket creation as T0:** measures from case opening rather than intrusion start.
4. **Using analyst confirmation as Td while comparing to alert-based metrics:** changes measurement silently.
5. **Omitting cohort rules:** mixes incident-start periods with detection-time periods.
6. **Counting 20 alerts as 20 incidents:** distorts denominators and distributions.
7. **Dropping undetected incidents without disclosure:** pretty MTTD achieved via blind spots.
8. **Replacing missing T0/Td with 0:** creates fake fast detections.
9. **Assuming earliest log timestamp is definitely initial compromise:** log retention may hide earlier activity.
10. **Dropping negative values as outliers:** clock skew and mapping bugs must be investigated.
11. **Showing mean only:** hides slow detection tails and uncertainty.
12. **Computing unweighted averages of averages:** mismatches incident-level mean when group sizes differ.
13. **Failing to state percentile methods:** two p90 dashboards can disagree.
14. **Treating small-sample noise as firm trends:** random swings mislead.
15. **Mixing severities/asset types:** cohort-mix shifts yield false conclusions.
16. **Measuring only confirmed cases to claim full coverage:** selection bias and unknown incidents.
17. **Ignoring telemetry blind spots:** disabled sources report fewer incidents and lower MTTD.
18. **Failing to separate detection from acknowledgment:** optimizes the wrong root causes.
19. **Treating noisy alerts as good:** fast yet unactionable alerts overwhelm the SOC.
20. **Using staging tests to prove production:** wrong environment, identities, and network conditions.
21. **Omitting rule versions:** logic changes while dashboards compare across incompatible metrics.
22. **Disconnecting from threat/risk objectives:** low average while exfiltration finishes before detection.
23. **Skipping end-to-end delivery checks:** rules match while queues drop signals.
24. **Failing to preserve sources/evidence:** results cannot be reproduced in audits or incident reviews.
25. **Fixing dashboards instead of controls:** collector/data-source root causes persist.
26. **Failing to track findings and retests:** unknown whether changes actually shortened detection.
27. **Concluding "lower MTTD = safer organization" without proof:** lacks detection rate, impact, and preventive controls.

## 27. Summary

**Mean Time to Detect (MTTD)** measures **average detection time** over a clearly defined set of incidents, yet its meaning depends strictly on **T0, Td, cohort selection, timestamp reliability, observation coverage, and undetected incidents**. Arithmetically correct math still produces wrong messages when logs arrive late, T0 is missing, only easy cases are selected, or rule-matching is mixed with incident confirmation.

In `SECURITY_SECURITY_ASSURANCE`, MTTD holds assurance value only when connecting **security objective → threat scenario → detection control → telemetry sources → tests → T0/Td evidence → scoped results → findings and rechecks**. Report **mean alongside median/p90, N valid, missing/censored counts, detection coverage, and pipeline health**, while clarifying risk context. The ultimate goal is not shrinking the MTTD number, but **seeing critical intrusions early enough, emitting actionable signals, limiting damage, and proving it with reproducible evidence**.
