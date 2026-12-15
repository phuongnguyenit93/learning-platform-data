# Session recording coverage in PAM

## 1. What question does this metric answer?

In Privileged Access Management (PAM), **session recording coverage** is the degree to which privileged access sessions are recorded. This metric helps answer: among sessions requiring recording, how many produced a recording meeting requirements?

A session here might be an administrator's SSH connection, a vendor's RDP session, or a remote control session through a gateway. Depending on the system, evidence may include screen video, terminal streams, captured commands, and metadata linking the human user to the target account. Observability varies by protocol and architecture; do not assume every recorder captures all commands or application contents completely.

For example, an organization reports recording 980 sessions during the month. That number does not yet show coverage:

- If 1,000 sessions required recording that month, coverage may be 98%.
- If 400 additional direct connections bypassed PAM, the denominator must be re-examined.
- If 60 of the 980 recordings are corrupted or missing critical segments, usable evidence coverage is lower than "recording object exists."

Therefore, measuring coverage combines **policy scope, session reconciliation, and evidence quality**. Counting files in a storage repository is only part of the problem.

This lesson places the metric in the context of protecting administrative accounts, service accounts, and sensitive infrastructure. The goal is helping PAM teams operate controls, uncover blind spots, and supply evidence for audits and incident investigations.

## 2. Distinguishing recording from other PAM controls

Session recording typically sits within the following control chain:

```mermaid
flowchart LR
    A[Access Request] --> B[Approval and JIT]
    B --> C[Gateway or Broker]
    C --> D[Privileged Session]
    D --> E[Recording Capture]
    E --> F[Storage and Finalization]
    F --> G[Retrievability Verification]
```

Each step serves a distinct function:

| Control | Primary question | Relationship to recording coverage |
|---|---|---|
| Least privilege, JEA | What is the session allowed to do? | Reduces impact scope; does not prove the session was recorded |
| JIT | During what time window is the privilege active? | Narrows privilege duration; does not replace recordings |
| Vault and credential rotation | How are secrets issued, protected, and changed? | May compel users through a broker; insufficient alone to prove recording succeeded |
| Session recording | Was the session observed and stored as required? | Direct subject of coverage |
| Audit logs | Who requested, who approved, when did the session start and end? | Supplies metadata, reconciliation source, and recording access trail |
| Behavioral analytics | Are there anomalies requiring action? | Consumes session data, but is a separate measurement |

High coverage does not mean privileges are minimal, no bypass paths remain, or every malicious action is detected. Conversely, a validly approved session can still produce a corrupted recording.

Separate **capability to record**, **actually recorded**, and **usability of the recording as evidence**.

## 3. Defining the measurement unit before calculating percentages

### 3.1. What is a session?

Operations teams must agree on one definition applicable across data sources. Example:

> An interactive privileged session is one established access connection to a target asset using an identity capable of administration, distinguished by a normalized session ID.

Accompanying rules must clarify:

- Does one SSH connection opening multiple channels count as one session or multiple?
- Does an RDP disconnect followed by reconnect continue the session or start a new one?
- How is one portal launch reaching three target assets separated?
- Do access requests denied before reaching the target belong in the denominator?
- Are vendor sessions passing through a jump host linked with sessions on target machines?

No single rule fits every architecture. What matters is consistent application, versioning, and avoiding mid-period definition shifts to flatter numbers.

A sensible decision for many systems is excluding access requests denied before a target session forms from actual session coverage. However, denied requests still need tracking via a separate operational metric.

### 3.2. Do not mix interactive sessions with all privileged activity

Service accounts may call APIs or run background jobs without creating recordable interactive sessions. Do not mechanically place those activities into the interactive recording denominator.

Instead, classify:

| Activity | Typically appropriate evidence type |
|---|---|
| Supported SSH/RDP administration | Session recording and correlated metadata |
| Pipeline fetching secret then calling API | Secret issuance audit, workload identity, API logs, and pipeline history |
| Background task via service account | Execution logs, auth logs, change logs, and grant trails |
| Console or out-of-band channel activity | Evidence suited to the platform and dedicated policy |

If a session type falls under mandatory recording policy yet current tooling does not support it, that is a **control gap**. Do not silently relabel it "not applicable" merely because a suitable recorder does not yet exist.

### 3.3. Defining "sufficient" per session type

Terminal recordings and screen recordings may have different acceptance criteria. Metric documentation must describe criteria such as:

- Linkage identifying the real accessor and target account.
- Target asset, start timestamp, end timestamp, and completion status.
- Recording opens cleanly with supported playback tools.
- Covers the activity phase required for observation under policy.
- No data gaps exceeding defined thresholds.
- Access controls and integrity-verification metadata as designed.

Do not assume terminal recordings always capture everything inside every subprocess, or that screen recordings allow exact search of every command. Coverage must be read within the observability limits of the recording mechanism.

## 4. Building the denominator from policy scope

Notation:

- **E**: set of actual sessions within mandatory recording scope during the period.
- **N = |E|**: count of sessions in that set.
- **O**: subset of sessions in E with a created recording object.
- **V**: subset of sessions in E with finalized recordings passing technical checks.
- **A**: subset of sessions in E with evidence meeting all organizational acceptance criteria.

When layering under the same contract, require:

```text
A ⊆ V ⊆ O ⊆ E
```

This yields three ratios:

```text
Object coverage (%) =
    |O| / |E| × 100

Validated recording coverage (%) =
    |V| / |E| × 100

Accepted evidence coverage (%) =
    |A| / |E| × 100
```

These labels represent this lesson's way of structuring metrics, not a mandatory naming standard. When implementing, pick clear names and publish the conditions for numerator inclusion.

### 4.1. The flaw of taking the denominator solely from the recorder

Taking the session list solely from the recording table makes every session that failed to generate a recording disappear. Results then gravitate toward 100% even while access is being missed.

Sources determining `E` should reconcile multiple appropriate trails:

- PAM gateway session events.
- Target asset authentication or connection logs.
- Remote access, jump host, VPN, or bastion logs.
- Asset inventory and privileged account classifications.
- JIT grant schedules, access requests, and vendor access schedules.

An authentication log does not automatically equal a privileged session. Normalization must recognize event types, accounts, assets, and session relationships, while deduplicating events describing the same session.

If part of an identity or privilege cannot be determined, place it in an **unclassified** group. Do not assume harmlessness and drop it from investigation.

### 4.2. Scope, exceptions, and bypass routes

Distinguish three cases:

1. **Out of scope per baseline policy:** outside `E`; still provide scope figures so readers understand boundaries.
2. **In scope with temporary exception:** store exception info, owner, justification, and expiration; report missing recordings separately.
3. **In scope with unauthorized bypass connection:** remains a coverage gap and may require handling as a control violation.

An additional rate over the applicable post-exception group can be published, but do not use it to obscure baseline-scope coverage.

For example, 20 break-glass sessions approved to skip recording in an emergency remain 20 unrecorded sessions in baseline-scope coverage reports. Risk acceptance does not materialize a recording that never existed.

## 5. Choosing time windows and data cutoff timestamps

### 5.1. Session occurrence period vs. recording upload period

A session may start at month-end, finish early next month, and need extra time to finish uploading. Counting by upload date allows last period's recordings to artificially inflate next period's results.

One way to define this:

```text
Measurement period: sessions starting in [T0, T1)
Cutoff timestamp: T1 + completion wait window W
Reporting time zone: explicitly published
```

Wait window `W` is chosen by the organization from operational behavior and reporting needs, not a universal constant.

Reports should disclose still-active or upload-pending sessions. Do not count those as fully successful merely because the recorder opened a file.

Three report statuses can be used:

- **Provisional:** data has not yet reached cutoff.
- **Finalized:** consistent wait window and checks applied.
- **Revised:** late-arriving records or discrepancies discovered; store version and reason.

Do not silently overwrite old numbers and lose change history.

### 5.2. Two views for long-running sessions

Session-count coverage answers "how many sessions were satisfactorily recorded." For sessions spanning period boundaries, this metric usually must wait until the session ends and checks complete.

Duration-based coverage can observe activity intervals falling inside the period. Both measurements serve distinct purposes; do not swap them without stating so.

Additionally, recording finalization latency is a helpful metric. A recording may eventually be complete yet arrive too late for urgent investigations.

## 6. Calculation example with complete reconciliation

Suppose a reporting period has 1,000 sessions in baseline scope. Reconciliation finds:

| Session group | Session count | Outcome |
|---|---:|---|
| Complete recording, retrievable, full metadata | 900 | Meets A |
| Technically valid recording failing evidence retention requirements | 20 | Meets V, fails A |
| Recording exists but missing segments or unopenable | 40 | Meets O, fails V |
| Passed through PAM without creating a recording | 25 | In E only |
| Direct access bypassing PAM | 15 | In E only |
| **Total** | **1,000** | Disjointly categorized |

Results:

```text
|O| = 900 + 20 + 40 = 960
|V| = 900 + 20 = 920
|A| = 900

Object coverage = 960 / 1,000 × 100 = 96%
Validated recording coverage = 920 / 1,000 × 100 = 92%
Accepted evidence coverage = 900 / 1,000 × 100 = 90%
```

If counting only the 985 sessions passing through PAM, object coverage would be roughly 97.46%. That percentage can evaluate gateway operation specifically, but does not represent full in-scope access coverage.

What must drive operational decisions are the 100 sessions failing to produce compliant evidence, including 15 bypass sessions. The two problem groups require different treatments.

## 7. Measuring gaps via duration-based coverage

A 5-minute session and an 8-hour session carry equal weight in session-count coverage. To see the impact of recording gaps clearly, add:

```text
Time coverage (%) =
    Total valid recorded activity duration
    / Total activity duration requiring recording
    × 100
```

When summing durations, take the **union of intervals** rather than blindly adding segment lengths if segments overlap.

For example, a session runs from minute 0 to minute 60, with valid segments:

```text
Segment 1: [0, 25)
Segment 2: [20, 40)
Segment 3: [45, 60)
```

The union of recorded intervals is `[0, 40)` and `[45, 60)`, totaling 55 minutes:

```text
Time coverage = 55 / 60 × 100 ≈ 91.67%
```

Blindly adding 25 + 20 + 15 = 60 minutes would hide the missing gap from minute 40 to minute 45.

### 7.1. Limitations of duration metrics

One unrecorded minute while a user elevates privileges can matter more than hours of an idle screen. Time coverage does not fully reflect business severity.

Beyond total duration, track:

- Sessions with at least one recording gap.
- Longest recording gap.
- Sessions missing start or end segments.
- Recording gaps coinciding with critical privilege or configuration changes.
- Time from error occurrence to detection and remediation.

Duration metrics must also define "activity requiring recording." Do not automatically strip idle time without reliable policy and distinction mechanisms.

## 8. Designing data for verifiable measurement

A minimal data model may contain:

| Field | Meaning |
|---|---|
| `canonical_session_id` | Normalized session identifier |
| `source_session_id` | Session ID from origin source |
| `principal_id` | Identity performing the access |
| `privileged_account_id` | Privileged account or identity utilized |
| `target_asset_id` | Target asset |
| `protocol` | SSH, RDP, or classified access type |
| `started_at`, `ended_at` | Start and end timestamps |
| `recording_required` | Whether the session falls under recording requirements |
| `policy_version` | Applicable policy version |
| `exception_id` | Associated exception, if any |
| `recording_id` | Recording identifier, nullable when capture fails |
| `recording_state` | Capture and finalization status |
| `validation_result` | Technical validation outcome |
| `evidence_result` | Evidence criteria check outcome |
| `gap_reason` | Reason for non-compliance |
| `observed_at`, `report_cutoff` | Observation and cutoff timestamps |

Do not use `recording_id` as the unique key of the recordable-sessions table. Failed sessions are precisely the cases lacking a `recording_id`.

A session can have multiple segments; store segments in a separate table so joins do not multiply session counts. Final session status aggregates from segments and check outcomes per published rules.

### 8.1. Identity and time quality

Reliable reconciliation requires:

- Stable asset IDs with mappings when names or addresses change.
- Linkage between shared target accounts and actual access requesters.
- Time synchronization and clock-skew monitoring.
- Deduplication keys when receiving duplicate events.
- Confidence-backed correlation rules, rather than arbitrary matching by username and nearest minute.

When unable to determine whether two events belong to the same session, record the uncertainty and resolve it before treating numbers as firm conclusions.

### 8.2. Do not infer data gaps as success

If target logs stop arriving for six hours, the exact count of occurred sessions may be unknown. That situation provides no basis to claim 100% coverage.

Dashboards should feature an **incomplete data** or **undetermined** status alongside collection lag, missing sources, and last updated timestamp. Empty values or "N/A" must have specific meanings, never turning automatically into 0% or 100%.

## 9. Aggregation query example

The example below illustrates logic over normalized data. It is not the schema of a specific PAM product.

Assume table `session_cohort` has exactly one row per session per report version. Columns `object_created`, `technical_valid`, and `evidence_accepted` have already been aggregated per organizational criteria.

```sql
WITH eligible AS (
    SELECT
        canonical_session_id,
        object_created,
        technical_valid,
        evidence_accepted
    FROM session_cohort
    WHERE recording_required = TRUE
      AND started_at >= :period_start
      AND started_at < :period_end
      AND report_cutoff = :cutoff
),
counts AS (
    SELECT
        COUNT(*) AS eligible_count,
        SUM(CASE WHEN object_created = TRUE THEN 1 ELSE 0 END)
            AS object_count,
        SUM(CASE WHEN technical_valid = TRUE THEN 1 ELSE 0 END)
            AS valid_count,
        SUM(CASE WHEN evidence_accepted = TRUE THEN 1 ELSE 0 END)
            AS accepted_count
    FROM eligible
)
SELECT
    eligible_count,
    object_count,
    valid_count,
    accepted_count,
    100.0 * object_count / NULLIF(eligible_count, 0)
        AS object_coverage_pct,
    100.0 * valid_count / NULLIF(eligible_count, 0)
        AS validated_coverage_pct,
    100.0 * accepted_count / NULLIF(eligible_count, 0)
        AS accepted_evidence_coverage_pct
FROM counts;
```

When `eligible_count` is 0, rates return NULL instead of 100%. If genuinely zero sessions occurred, report "no in-scope sessions during the period." If observation sources were lost, report missing-data status; these two circumstances differ.

Before trusting results, the pipeline should assert:

```text
No duplicate canonical_session_id values in cohort.
accepted_count <= valid_count <= object_count <= eligible_count.
No technical_valid = true when object_created is not true.
No evidence_accepted = true when technical_valid is not true.
Every non-compliant session has a reason or active investigation status.
```

Rate queries cannot guarantee the denominator on their own. Normalization, reconciliation, and source completeness verification remain mandatory prerequisites.

## 10. Validating recordings as an evidence chain

A recording may pass through these states:

```text
SESSION_DISCOVERED
    -> RECORDING_STARTED
    -> RECORDING_FINALIZED
    -> TECHNICALLY_VALIDATED
    -> EVIDENCE_ACCEPTED
```

Failure states should be specific, such as `NO_RECORDING`, `INCOMPLETE`, `UNREADABLE`, `IDENTITY_UNRESOLVED`, `RETENTION_MISMATCH`, or `VALIDATION_PENDING`. These are illustrative names; live systems must map to their own rule sets.

### 10.1. Openability and linkage

Checks may include:

- Object exists with size fitting the format, not just a header.
- Manifest or index identifies segments.
- Supported tools can decrypt and play back within authorized permissions.
- Metadata correctly identifies session, user, and target.
- Recording timestamps align with session lifecycle.

Non-zero file length is insufficient to conclude a recording is complete.

### 10.2. Integrity and provenance

A checksum helps detect alteration relative to a trusted reference value. It does not by itself prove who created the recording or that the original recording was complete.

Depending on requirements, protection mechanisms may combine restricted write permissions, write-once/tamper-evident storage per configuration, manifest signatures or verification, access auditing, and key management. Evidence must maintain links to origin sources, transfers, and related administrative actions.

### 10.3. Retention and retrievability

Distinguish:

- **Coverage at session completion:** recording satisfied criteria at cutoff.
- **Retrievability within retention period:** evidence remains intact and openable when needed.
- **Timely disposition:** recording is disposed per policy after expiration, absent valid legal holds.

Do not judge a recording as unauthorized loss merely because it was deleted on schedule after expiration. Conversely, losing decryption keys before expiration can render evidence unusable even if files remain on disk.

Store evaluation results at cutoff and separately monitor active retention status of retained evidence. This prevents mixing historical metrics with current storage status.

### 10.4. Full checks vs. sampled checks

Not every check has equal scope. Systems may automatically verify manifests, durations, and checksums across all recordings, yet play back only a sample.

In that case, do not write "all sessions passed playback checks" based on sample results. Reports must separate full-population criteria from sampled results, sample size, and sampling method.

## 11. Decomposing coverage so risk is not obscured

A 99% overall rate can hide that the entire 1% missing recordings sits on the most sensitive systems. Decompose at minimum across operationally useful dimensions:

| Dimension | Question to answer |
|---|---|
| Asset criticality | Are sessions on critical systems adequately recorded? |
| Protocol | Is a specific connection type failing frequently? |
| Gateway, region, or site | Is any capture point creating gaps? |
| Staff, vendor, break-glass | Which access groups have exceptions or bypass routes? |
| Failure type | Missing file, missing segment, decryption failure, or missing identity? |
| Newly onboarded assets | Are assets entering service before controls operate? |

When aggregating across groups, sum numerators and denominators before dividing. Do not take simple averages of percentages when session counts differ across groups.

Example:

```text
Group A: 990/1,000 = 99%
Group B: 0/10 = 0%

Overall coverage = 990/1,010 ≈ 98.02%
Not (99% + 0%)/2 = 49.5%
```

An overall 98.02% rate still does not make Group B acceptable. Keep per-group numbers alongside absolute counts of sessions lacking evidence.

A risk-weighted metric can be added:

```text
Risk-weighted coverage =
    Sum of weights of sessions with compliant evidence
    / Sum of weights of in-scope sessions
    × 100
```

Weights require transparent criteria and stable versioning. This metric adds a remediation-prioritization view; it does not replace actual counts of missed sessions.

## 12. Building actionable dashboards

A useful dashboard should display simultaneously:

1. Measurement period, cutoff timestamp, and definition version.
2. In-scope session count, unclassified count, and source completeness status.
3. Created recordings, technically valid recordings, and accepted evidence counts.
4. Coverage by session count and, where applicable, by duration.
5. Bypass sessions, exceptions, and sessions pending finalization.
6. Breakdown by critical assets, protocols, and capture points.
7. Gap reasons, assignees, and issue age.

Every alert must lead to a concrete action. Example:

| Condition | Appropriate action |
|---|---|
| Session ended without recording past wait window | Check recorder, queues, uploads, and storage |
| Target session exists without gateway event | Verify correlation; investigate potential direct access |
| Multiple recordings from same gateway fail to open | Check format versions, keys, and playback infrastructure |
| Coverage drops while source logs stop updating | Flag incomplete data and troubleshoot observation source |
| Expired exception continues generating sessions | Require owner handling via exception process |

Thresholds and response times must match risk levels. One critical administrative session missing recording may require immediate action even if the monthly percentage stays high. No single percentage threshold suits every organization.

## 13. Operational scenario: coverage drop at a gateway

A PAM team observes valid recording rate dropping from 99.6% to 94% for SSH. Operations does not start by raising the alert threshold.

Handling may proceed as follows:

**Step 1 — Confirm impact scope.** Reconcile session counts against target logs, confirming no missing source. Breakdown shows failures concentrated at one site's gateway.

**Step 2 — Classify evidence.** Most affected sessions have recording objects but lack final segments. Those sessions are not marked valid merely because files exist.

**Step 3 — Inspect capture chain.** The team discovers an upload queue backlog following a storage connectivity disruption. Separate recoverable segments from data never recorded.

**Step 4 — Control ongoing access.** Under approved policy, the team may route new sessions to a healthy gateway, restrict access groups, or invoke emergency procedures. Deciding whether to block or allow access when recording fails must balance availability requirements and business authority.

**Step 5 — Recover and verify.** For surviving segments, finish uploads and re-run the same validation criteria. Lost data cannot be "patched" by editing status to success.

**Step 6 — Update reports with audit trail.** Sessions recovered after cutoff are recorded in a revised report. Retain before, after, and change rationale.

**Step 7 — Prevent recurrence.** Add alerts on queue depth, buffer capacity, and finalization latency; test transfer paths and behavior when storage is unavailable.

Coverage in this case helped detect and quantify the issue. The metric does not replace root-cause investigation or incident response procedures.

## 14. Protecting information inside recordings themselves

Recordings can contain secrets, personal data, customer records, or sensitive business content. Increasing coverage simultaneously increases the volume of sensitive data requiring protection.

Suitable safeguards may include:

- Restricting access strictly to personnel with investigation or audit duties.
- Separating recording-system administration from content-viewing privileges where architecture permits.
- Auditing searches, playbacks, and exports of recordings.
- Protecting data in transit, at rest, and protecting decryption keys.
- Setting retention limits tied to specific requirements.
- Providing monitoring notices and applying access workflows per organizational policy.
- Applying appropriate sensitive-content masking while disclosing observation limits.

If policy requires masking certain content, the definition of "complete recording" must state the acceptable observable portion. Do not treat compliant masking as a technical failure, nor claim full visibility into every action if data was masked.

During testing, use test accounts and test data. Never place real credentials into sample recordings or illustrative reports.

## 15. Common misinterpretations

| Misinterpretation | Why wrong | Proper interpretation |
|---|---|---|
| "PAM has recording enabled so coverage is 100%" | Configuration does not prove per-session outcomes | Reconcile actual sessions against recordings |
| "A file exists so evidence exists" | File may be corrupted, missing segments, or missing identity links | Publish technical criteria and evidence criteria |
| "Approved exceptions count as recorded" | Exceptions accept risk, they do not generate recordings | Display exceptions and impact separately |
| "No session events means zero sessions" | Observation sources may be down | Monitor source health and reconcile independently |
| "99% coverage means every system is fine" | Failures may concentrate on critical assets | Slice by risk and examine absolute counts |
| "Complete recording means all bad behavior is caught" | Observability and analysis have limits | Combine privilege controls, alerting, and investigations |
| "Late recordings automatically fix the prior period" | Loses adjustment trail and investigation delay visibility | Version reports and measure finalization latency |
| "Valid checksum means data is guaranteed authentic and complete" | Checksum only compares against a reference value | Verify provenance, write permissions, and chain of custody |

## 16. Self-check practice exercise

A period has 200 sessions within recording scope. Operations determines:

- 170 sessions have complete recordings meeting evidence criteria.
- 10 sessions have technically valid recordings lacking real-user attribution.
- 8 sessions have recordings missing active segments.
- 7 sessions passed through PAM without producing recordings.
- 5 sessions were direct accesses within mandatory recording scope.

Under the layered definitions in this lesson:

```text
Object coverage = (170 + 10 + 8) / 200 = 94%
Validated recording coverage = (170 + 10) / 200 = 90%
Accepted evidence coverage = 170 / 200 = 85%
```

In this example, technical criteria check openability and completeness of recordings; identity attribution belongs to evidence acceptance criteria. If an organization places identity attribution inside technical criteria, adjust the layering and explain clearly rather than altering the denominator arbitrarily.

Suppose the 5 direct accesses were approved break-glass sessions. Accepted evidence coverage on baseline scope remains 85%. You may also publish 170/195, about 87.18%, for the non-exception group, while retaining the 5 unrecorded sessions and 85% to reflect baseline scope.

Questions to answer during implementation:

1. Which source detects a session bypassing PAM?
2. How is a session with multiple segments deduplicated?
3. How are in-flight sessions at cutoff presented?
4. Does the system distinguish late-arriving records from lost data?
5. Can someone drill from a dashboard tile to the session list and failure reasons?
6. Who owns closing gaps on critical assets?
7. Does the metric definition explain unobservable portions caused by technical limits or data masking?

## 17. Key points when applying

Session recording coverage is meaningful only when both numerator and denominator are verifiable. The set of sessions needing recording must reflect policy scope and actual access routes; recordings must be evaluated against explicit criteria.

When operating PAM, combine coverage percentages with counts of sessions lacking evidence, asset criticality, source completeness, and finalization latency. Reading metrics that way turns a percentage into actionable data to fix controls, protect access, and prepare evidence for investigations.
