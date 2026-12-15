# Alerting on data exports

## 1. Legitimate exports can still be risk signals

An employee is permitted to export customer lists to perform their job. Within a short period, that account generates far more reports than usual, selects broad data scopes, and acts immediately after receiving additional privileges. Every request passes authorization, yet the combination of behaviors still warrants review.

A **data export alert** is an alert based on events and context surrounding the creation or transfer of data to a specified format, location, or recipient. The goal is to detect activity requiring investigation, not to assume by default that every large export is a leak.

In the Monitoring and Detection chapter, requirements must link risks to telemetry sources, measurement semantics, evaluation rules, alert recipients, and test evidence. Saying "alert on unusual exports" is insufficient for implementation or acceptance.

After this lesson, learners will be able to:

- Identify export stages and what each signal actually proves.
- Select thresholds by volume, frequency, sensitivity, and context.
- Specify time windows, deduplication, late-arriving data, and missing telemetry.
- Design actionable alerts without copying exported data or secrets.
- Connect detection requirements to architecture, testing, and response workflows.

## 2. Defining which exports are in scope

### 2.1. It is not just the UI Export button

Paths to evaluate may include:

| Path | Observable signals |
|---|---|
| Exporting CSV, spreadsheets, or reports | Requests, jobs, artifacts, and download events |
| Paginated data-retrieval APIs | Request counts, scopes, and returned volumes per contract |
| Scheduled integration jobs | Service principals, data sources, destinations, and batch outcomes |
| Sending reports to external systems | Send commands, classified destinations, and delivery outcomes |
| Generating time-limited download links | Issuance of download capability, separate from actual download |
| Downloading objects via CDN or storage | Events at the actual serving layer within observability |
| Admin or data-query tools | Tool audits and controlled retrieval scopes |

Not all paths use the same rule. What matters is having an inventory and owners to avoid claiming export monitoring while watching only one UI button.

If a paginated API can retrieve an entire dataset, single-file export limits do not cover that path. Separate requirements are needed, or it must be explicitly documented as unmonitored.

### 2.2. Detection complements prevention

Authorization, query-scope limits, quotas, approvals, and destination controls are preventive mechanisms. Alerts do not replace them.

A blocked attempt can still produce a signal worth reviewing. An allowed action can also still produce an alert. Distinguish attempts, control decisions, and actual outcomes.

Never use "we'll get an alert" as an excuse to permit unauthorized data exports. Nor turn every alert into an automatic account lock unless policy explicitly defines that action.

## 3. Distinguishing requests, file creation, and data transfer

### 3.1. Milestones carry different meanings

```text
Export requested
  -> authorization and mandatory conditions
  -> job accepted
  -> artifact materialized
  -> download capability issued or delivery requested
  -> delivery progress
  -> delivery completed / partial / failed
```

Event names may vary by system, but contracts must clarify each milestone.

| Milestone | What can be concluded | What cannot yet be concluded |
|---|---|---|
| Requested | An export request occurred | Data was created or sent |
| Job accepted | System accepted the job | Job completed |
| Artifact materialized | Artifact recorded within declared scope | User downloaded or read the artifact |
| Link issued | A download capability was granted | Link was used |
| Delivery progress | Serving layer reported data volume sent per metric | Recipient read or saved every record |
| Delivery completed | Source layer confirmed completion per delivery contract | External leak occurred or who the true human actor was |

If an alert relies on materialized artifacts, its title should state "large export data created," not assert "all data downloaded."

### 3.2. Errors do not mean zero data left

A download may transmit partial contents before failing. A report-delivery service may finish on the receiver side yet time out before getting an acknowledgment.

Preserve `partial` or `unknown` states where appropriate. Do not count only successful HTTP responses while ignoring error paths, nor assume every failure sent the full artifact.

For direct downloads from object storage, the application may observe only link issuance. Without serving-layer events, document that limitation rather than equating link-API success with data transferred.

## 4. Choosing the right metrics before choosing thresholds

### 4.1. Row counts are not people; bytes are not rows

| Metric | Definition to lock down |
|---|---|
| Completed export count | Which logical events or export IDs count, at which stage? |
| Materialized rows | Output rows creating the artifact or unique business entities? |
| Artifact size | Size in which format, compressed or uncompressed? |
| Network bytes transferred | Actual bytes sent at which layer, counting retries and duplicates? |
| Data breadth | Which data groups, tenant scopes, time spans, or field types? |
| Sensitivity | Classification from which data-governance source, at which revision? |

One person may appear in multiple rows. Multiple exports may also contain overlapping records. Never call total rows "unique individuals" without a mechanism actually computing that property.

A partial download cannot prove how many rows reached the client by scaling byte ratios. Headers, compression, format structures, and record ordering can invalidate that inference.

### 4.2. Do not mix counts across stages

Do not add a job's `materializedRows` to the same row count logged by a download event to compute total exports. Those may be two observations of one dataset.

Each rule must state whether it measures data preparation, access issuance, or data transfer. Separate rules can link via the same export ID.

For range requests, resumes, or retries, distinguish bytes transferred over the wire from non-duplicate logical content. If the system only has transport bytes, retain that name and meaning; do not relabel it as unique bytes retrieved.

### 4.3. Metrics must come from trusted sources

Client-asserted row counts must not be the sole basis. Source counts from jobs, artifact builders, or serving layers under their contracts.

Check for negative values, size bounds, units, and addition overflows. Invalid data must emit quality signals or follow policy—never silently become zero so rules fail to trigger.

## 5. Context distinguishes routine work from risk

### 5.1. Principals, scopes, and roles

Identify separately the human initiator, the job-executing principal, and the tenant scope. If all jobs run under one service account and grouping uses only that account, many users collapse into uninvestigable activity.

Do not take raw subjects or tenants from unverified headers. For automated workloads, explicitly mark machine principals and their relationship to schedules, policies, or requesters.

Data groups and actions also matter: a group permitted to export aggregate reports does not share the same normal baseline as a team handling detailed individual records.

### 5.2. Signals that can be combined

- High volume or frequency in one or multiple windows.
- Data scope broader than typical work for the role.
- Highly sensitive data, even when volume is small.
- New, out-of-policy, or unassessed destinations.
- Exports occurring near privilege changes or access-method changes.
- Many consecutive small requests by the same principal and data group.
- Jobs outside schedules or differing from registered scopes, destinations, and quotas.

Temporal proximity is a signal, not proof of causation. A legitimate privilege grant prior to heavy data processing can produce the same pattern.

### 5.3. Destinations must be classified without logging access capabilities

When evaluating destinations, prefer references and statuses from trusted registries or policies. Never put signed URLs, tokens, or credentials into events or alerts.

Approved destinations, out-of-policy destinations, and undetermined destinations are three distinct states. Never convert missing assessment data into "approved." Preventive behavior when destinations cannot be verified is a separate flow requirement.

## 6. Rule tiers and threshold choices

### 6.1. Absolute thresholds

Example fixture rule:

> Within a 15-minute sliding window, if one subject within one tenant materializes artifacts in the same data group reaching at least 50,000 rows or at least 8 completed exports, generate a candidate alert.

These numbers serve only as examples and test cases. Real thresholds must align with data, roles, business purpose, and project risk.

Rules must specify comparison operators. `>= 50,000` differs from `> 50,000`; tests must include below-, exact-, and above-boundary cases.

### 6.2. Frequency and multiple windows

Small files may stay under volume limits, yet many files over a long span remain notable. Use separate rules for short and long windows with clear semantics.

Do not sum results across overlapping windows and treat that as new total data. Each rule must maintain appropriate event sets and calculations independently.

Volume-only rules can miss small amounts of highly sensitive data. Data classification or out-of-policy operations may need separate conditions independent of large thresholds.

### 6.3. Cohort and behavioral baselines

Baselines help spot deviations from roles, schedules, or the subject itself, but require sufficient data quality and observation history.

New subjects, seasonal tasks, or organizational changes may lack reliable baselines. Require cold-start states and static rules or supplemental review; never equate "no baseline" with "no anomaly."

Prevent behaviors under investigation from automatically becoming the new normal and silencing alerts. Baseline updates need policy, revisions, and review evidence.

### 6.4. Conditional exceptions

An approved job can have explicit data scope, principal, schedule, destination, and budget. Exceptions apply only while those conditions match and remain active.

Never allowlist entire service accounts, admin roles, or large tenants indefinitely just to reduce noise. Changed destinations or out-of-bounds quantities may still require review even under the same job name.

Separate continuing to log export events from reducing notifications. Suppression should not delete evidence or make activity vanish from reconciliation.

## 7. Minimum telemetry contract

### 7.1. Fields and value sources

| Group | Illustrative fields | Source |
|---|---|---|
| Contract | `schemaVersion`, `eventType` | Producer and schema registry |
| Identifiers | `eventId`, `exportId`, `artifactRef` | Server-side export state |
| Principals | `initiatorRef`, `executorRef`, `tenantRef` | Verified auth and delegation context |
| Stage | `stage`, `outcome` | Export or delivery state machine |
| Data | `datasetGroup`, `classification`, `catalogRevision` | Governed metadata |
| Measurements | `materializedRows`, `artifactBytes`, or separate delivery metrics | Actual generation or serving layer |
| Destination | `destinationRef`, `destinationAssessment` if applicable | Flow registry and policy |
| Time | `occurredAt`, separate ingestion time | Originating source and collector |
| Conditions | `approvalRef`, `scheduleRef`, `policyRevision` if applicable | Trusted records, never client-asserted |

Not every event needs every field. For example, the `requested` milestone does not yet know actual row counts; missing that measurement must not be filled with zero so readers assume confirmed results.

### 7.2. Artifact creation event example

```json
{
  "schemaVersion": 1,
  "eventType": "EXPORT_ARTIFACT_MATERIALIZED",
  "eventId": "ff80b022-4e62-47da-95b6-5db18ee544cb",
  "exportId": "abbc8ddc-933b-4f73-834b-979fe3dd52c6",
  "artifactRef": "artifact-fixture-61",
  "initiatorRef": "subject-fixture-17",
  "executorRef": "svc-report-worker",
  "tenantRef": "tenant-fixture-4",
  "datasetGroup": "CUSTOMER_PROFILE",
  "classification": "RESTRICTED",
  "materializedRows": 52000,
  "artifactBytes": 12400000,
  "outcome": "SUCCEEDED",
  "occurredAt": "2026-11-27T06:30:00Z",
  "policyRevision": "export-policy-r6"
}
```

All values are synthetic. This event proves an artifact was created per contract; it does not prove 52,000 rows were downloaded or data left the organization.

References must not grant permission to download artifacts. Never put record contents, email lists, tokens, cookies, or signed URLs into telemetry to feed rules.

## 8. Time windows, deduplication, and data quality

### 8.1. Event time differs from ingest time

Rules must lock down whether they use occurrence time or ingestion time. With event time, define policies for accepted lateness, malformed timestamps, arrival order, and updating results on late data.

An export at 09:00 arriving at 09:20 does not become new activity at 09:20. Historical replays also need explicit handling modes to avoid firing live notifications as if events just happened.

Clock skew or client-supplied timestamps can mis-group rules. Define trusted sources, validation bounds, and quality signals rather than assuming all timestamps are accurate.

### 8.2. Event and logical export identifiers

Event IDs eliminate duplicate deliveries of the same event. Export IDs link milestones and prevent counting one export multiple times in the same metric.

Do not deduplicate distinct events sharing an `exportId` if they represent different stages or separate downloads. Conversely, never recount one materialized artifact just because an exporter retried emitting the same event.

For progress events, specify whether numbers are deltas or cumulative totals. Summing cumulative totals as deltas creates inflated byte counts.

### 8.3. Missing data does not mean zero exports

Distinguish at least:

- Data complete per contract for scope and window.
- Valid data known to be incomplete; observed counts represent a lower bound.
- Data untrustworthy in content or aggregation.

If valid observed parts already exceed thresholds, emit alerts noting missing data. If observed counts stay below thresholds while sources are missing, do not conclude with certainty the threshold was not crossed.

When measurements become untrustworthy due to unit mismatches, overflows, or broken dedup, use a dedicated quality state. Never use a known-bad number as proof of export levels.

### 8.4. Isolating tenants and principals in state

Aggregation keys must express rule scope. For example, subject, tenant, and dataset group must be kept distinct; never group un-namespaced subject references globally if they can collide across tenants.

Detector state itself is sensitive behavioral data. Control its access permissions, TTL, and size—not solely the raw event store.

## 9. Java example: evaluating volume rules with three outcomes

This example uses Java 17+ and illustrates only a rule for materialized artifacts. An external aggregator is responsible for selecting windows, scope, and deduplicating deliveries before building the summary.

```java
import java.util.Objects;

public final class ExportVolumeRule {
    private ExportVolumeRule() {}

    public enum SignalQuality {
        COMPLETE,
        PARTIAL_VALID,
        UNTRUSTWORTHY
    }

    public enum Decision {
        MATCHED,
        NOT_MATCHED,
        INSUFFICIENT_DATA
    }

    public record WindowSummary(
        long observedMaterializedRows,
        long distinctCompletedExports,
        SignalQuality quality
    ) {
        public WindowSummary {
            if (observedMaterializedRows < 0 || distinctCompletedExports < 0) {
                throw new IllegalArgumentException("NEGATIVE_MEASUREMENT");
            }
            Objects.requireNonNull(quality);
        }
    }

    public record Policy(long rowThreshold, long exportCountThreshold) {
        public Policy {
            if (rowThreshold <= 0 || exportCountThreshold <= 0) {
                throw new IllegalArgumentException("INVALID_THRESHOLD");
            }
        }
    }

    public static Decision evaluate(WindowSummary summary, Policy policy) {
        Objects.requireNonNull(summary);
        Objects.requireNonNull(policy);

        if (summary.quality() == SignalQuality.UNTRUSTWORTHY) {
            return Decision.INSUFFICIENT_DATA;
        }

        boolean thresholdReached =
            summary.observedMaterializedRows() >= policy.rowThreshold()
            || summary.distinctCompletedExports()
                >= policy.exportCountThreshold();

        if (thresholdReached) {
            return Decision.MATCHED;
        }
        if (summary.quality() == SignalQuality.PARTIAL_VALID) {
            return Decision.INSUFFICIENT_DATA;
        }
        return Decision.NOT_MATCHED;
    }
}
```

Notable design choices:

- Uses only materialized row counts and completed export counts under locked semantics.
- Thresholds are inclusive: exact threshold produces `MATCHED`.
- Valid yet partial data can still prove thresholds were exceeded if the lower bound is large enough.
- Below threshold with partial data is not equated with `NOT_MATCHED`.
- Untrustworthy data cannot assert volume was exceeded.

`INSUFFICIENT_DATA` must feed appropriate quality tracking rather than silently becoming "safe." If independent risk signals exist from another trusted event, other detectors can still alert under their contracts.

This sample does not implement baselines, event-time windows, dedup, alert read permissions, or notifications. Nor does it prove summaries isolate tenants, principals, or avoid overflow during aggregation. Those properties require separate requirements and tests.

## 10. From rule match to actionable alerts

### 10.1. Minimum contents for responders

An alert should tell responders:

- Rule ID, revision, scope, and match reason.
- Observed milestone: request, artifact creation, or delivery.
- Tenant, principal reference, and data group per recipient permissions.
- Window, observed value, units, and applied threshold.
- Data quality, unknowns, and latency if applicable.
- Event or export references for tracing in authorized tools.
- Handling owner, priority, and corresponding runbook.

Never attach export files, sample rows containing PII, or tokenized download links. Contents sent to notification channels constitute a new data release and require appropriate detail constraints.

### 10.2. Notification deduplication without hiding new events

A rule may keep matching on each window update. Define how matches group into one alert or incident, reminder intervals, and priority escalation conditions.

If more sensitive data, a different destination, or sharply higher volume appears, old suppressions must not mask every new development. Retain update histories and evidence even when not sending a separate notification per event.

Alert delivery retries need stable identifiers so receivers or incident tools avoid creating duplicate records for one logical emission. Never claim exactly-once just for generating a UUID.

### 10.3. Delivery and authorization

Specify who receives alerts for which tenants or systems. Responders need appropriate evidence access permissions, not authorization-bypassing URLs.

When notifications fail, require retries, undelivered statuses, and operational signals per contract. Never treat "rule matched" as received or acknowledged for handling.

## 11. Triage and evidence-based response

A runbook may guide:

1. Verify source, metric semantics, and deduplication.
2. Reconcile initiating principal with job executor.
3. Inspect business purpose, schedule, and active exceptions.
4. Review data classification, privilege scope, and destination assessment.
5. Distinguish materialized artifacts, issued download capabilities, and observed delivery volumes.
6. Correlate with privilege changes, auth, or other signals within authorized scope.
7. Decide actions per policy and evidence confidence.
8. Record investigation findings, bounds, and closure or escalation rationale.

Actions may include requesting work verification, pausing a job, restricting download links, or escalating to incident response. Action selection depends on permissions, architecture, and product risk.

Never automatically lock entire accounts solely for one export exceeding baseline unless policy and testing authorize that response. Wrong responses disrupt legitimate work or create denial-of-service vectors.

Revoking links after download does not revoke copies recipients already hold. Deleting artifacts also does not prove data was never transmitted. Runbooks must state the exact limits of each measure.

## 12. Verifiable security requirement set

These IDs are samples for projects, not verification results of a specific system.

| ID | Requirement | Evidence |
|---|---|---|
| EXP-DET-01 | Inventory of export paths, serving layers, and owners is defined | Inventory and data-flow diagrams |
| EXP-DET-02 | Events distinguish request, artifact, capability, and delivery with partial or unknown outcomes | State machine, schema, and fixtures |
| EXP-DET-03 | Metrics, units, sources, and aggregation keys are locked per rule | Summary contract and field mappings |
| EXP-DET-04 | Thresholds, windows, comparison operators, sensitivity, and exceptions are revisioned | Rule registry and boundary cases |
| EXP-DET-05 | Duplicate deliveries, multiple stages, and cumulative progress are not mis-summed | Retry, delta, and cumulative tests |
| EXP-DET-06 | Late data, replay, anomalous clocks, and missing telemetry have explicit behaviors | Event-time fixtures and source quality |
| EXP-DET-07 | Missing or untrustworthy baselines do not become non-anomalous conclusions | Cold-start and cohort-change cases |
| EXP-DET-08 | Exceptions match exact principal, scope, destination, timeframe, and budget | Expired or mismatched exception tests |
| EXP-DET-09 | Events, state, and alerts omit export payloads, credentials, or capability-granting links | Canaries and sink inspections |
| EXP-DET-10 | Rule matches generate alerts with evidence, data quality, and owners; notifications track delivery state | Payload, routing, and channel failure tests |
| EXP-DET-11 | Search, investigation, and evidence exports match tenant and role permissions | Permission matrix and cross-tenant tests |
| EXP-DET-12 | Automated reactions, if any, use separate conditional policies with verifiability | True/false reaction and recovery tests |
| EXP-DET-13 | Telemetry gaps, backlogs, and failing rules emit operational signals | Fault injection and observability records |
| EXP-DET-14 | Acceptance ties to builds, rule revisions, data catalogs, inventories, and coverage limits | Outcome records and remaining gaps |

### 12.1. Detailed specification for a volume rule

```text
Purpose:
  Detect a subject generating large artifact volumes in one tenant and data group.

Source:
  Materialized events from trusted producers; exclude client-asserted row counts.

Aggregation:
  Window and aggregation key per rule revision.
  Deduplicate transport deliveries and count only the selected stage.

Decision:
  MATCHED when trusted metrics meet inclusive thresholds.
  NOT_MATCHED only within contract-complete data scope.
  INSUFFICIENT_DATA when there is no basis to conclude below threshold.

Alert:
  Explicitly state artifacts were materialized; do not assert downloads finished.
  Include thresholds, units, timestamps, quality, and safe investigation references.

Acceptance:
  Boundary cases, retries, late data, missing sources, and failing channels are exercised.
```

A rule detecting delivery needs its own contract with serving-layer metrics. Never swap field names and reuse all conclusions from the materialized rule.

## 13. Testing with synthetic events and artifacts

### 13.1. Illustrative test matrix

| Case | Trigger condition | Pass condition |
|---|---|---|
| TC-EXP-01 | Artifacts hit volume threshold | Alert matches exact rule, states materialized, does not assert downloaded |
| TC-EXP-02 | Volume below threshold with complete sources | Does not match that rule; not treated as ruling out all other risks |
| TC-EXP-03 | Values below, at, and above boundary | Comparison operators and units match contract |
| TC-EXP-04 | Multiple small exports in same scope within window | Summed accurately rather than checking each file individually |
| TC-EXP-05 | Event redeliveries, multiple stages, and cumulative progress | No double-counting or summing cumulative totals as deltas |
| TC-EXP-06 | Late events, out-of-order events, and historical replay | Windows, updates, and notification modes follow policy |
| TC-EXP-07 | Lost telemetry or untrustworthy summary | Quality status set; no false safety conclusion |
| TC-EXP-08 | Multiple initiators sharing one worker | Activity not wrongly merged into one person or tenant |
| TC-EXP-09 | Scheduled job has exception, then changes destination or exceeds scope | Exception applies only when all conditions hold |
| TC-EXP-10 | Link issued only without download | Artifact size not reported as data transferred |
| TC-EXP-11 | Partial, range, resume, or post-delivery timeout | Metrics retain exact semantics; row counts not inferred from byte ratios |
| TC-EXP-12 | Export via API or non-UI path in inventory | Path has appropriate signals and rules, or limits explicitly recorded |
| TC-EXP-13 | Canaries in payloads, signed URLs, or upstream errors | Events and alerts do not leak prohibited data |
| TC-EXP-14 | Wrong role or other tenant reads alerts and evidence | No data returned outside permission scope |
| TC-EXP-15 | Notification failures, retries, and suppression | Delivery status tracked; duplicates avoided without hiding escalating developments |
| TC-EXP-16 | New subject, changed baseline, or new rule revision | Cold start and policy changes follow contract rather than defaulting normal |

### 13.2. Proving the right branch executed

Creating a test file without triggering the event producer or pipeline does not verify the real rule. If notifications fail to arrive due to misrouting, observing `MATCHED` in memory does not prove alerts were delivered.

Deduplication tests must preserve exact IDs for identical events; tests for two independent exports must use distinct IDs to ensure filters did not drop legitimate data too.

For missing-telemetry tests, confirm the source truly lacked completeness per contract. For `partial valid`, verify observed parts were not miscounted before calling them a lower bound.

### 13.3. Real data is unnecessary to prove rules

Use synthetic tenants, principals, artifacts, and destinations. There is no need to export real records or send live production links into alert channels to verify leak prevention.

Fixtures must state volumes, stages, event times, delivery times, and exception conditions. Fixture values ensure reproducibility rather than becoming operational thresholds.

## 14. Measuring effectiveness and operating detectors

### 14.1. Latency must be segmented

Specify measurement start points: when behavior occurred, when producer emitted events, when detector held complete evidence, or when rule matched. Notification latency differs from source latency.

Long windows need not wait until window close to alert if a valid lower bound already hits threshold. Conversely, never promise behavior-to-alert latency without controlling telemetry emission and delivery times.

Specify limits, source conditions, and measurement methods per project. Do not use an unanchored "real time" figure as acceptance criteria.

### 14.2. Alert quality and coverage

Track useful alerts, noise from legitimate jobs, rules frequently missing data, unmonitored export paths, and confirmed incidents missed by rules.

False-positive rates or detection capability mean something only with known evaluation sets and label quality. Do not extrapolate a small replay set as representing all attacker behaviors or seasonal operations.

Rule tuning requires revisions, rationale, and regression suites. Never simply raise thresholds until alerts vanish while ignoring risk scenarios requiring detection.

### 14.3. Observing pipelines without increasing data risk

Metrics can use rule IDs, error groups, priorities, or delivery statuses over controlled label sets. Never use tokens, artifact URLs, subject IDs, or event IDs as per-time-series labels.

Control retention for events, window states, alerts, and investigative exports. Retries or restores must not inadvertently turn history into indefinitely retained data or fresh alerts.

Changes to routes, catalogs, exporters, CDNs, privilege policies, and scheduled jobs can invalidate rule assumptions. Re-examine inventories and related evidence whenever those changes occur.

## 15. Tracing risks to acceptance evidence

An illustrative chain:

```text
Risk:
  A subject extracts data via multiple small exports to stay under per-file limits.
    -> EXP-DET-01, EXP-DET-03, EXP-DET-04, EXP-DET-05
    -> telemetry with consistent scope and accurate aggregation window
    -> TC-EXP-03, TC-EXP-04, TC-EXP-05, TC-EXP-08
    -> logical events, summaries, rule decisions, and delivered alerts
    -> conclusion tied to tested inventory, rule revision, and fixtures
```

Acceptance records must document build, telemetry sources, schemas, rule revisions, data catalogs, tenant scope, fixtures, results, and observation limits.

A measurable criterion might be:

> Across listed export paths and rules, all mandatory cases execute the right branches; metrics and windows follow contracts; designated risk scenarios emit alerts with safe investigation references; missing data is not reported as normal; notifications and read permissions satisfy policy. Unverified items are recorded separately and do not count as PASS.

This does not assert every anomalous export is a leak or every extraction behavior is detected. Scope limits of conclusions must accompany inventories, signal semantics, and risk models.

## 16. Specification practice for a customer support platform

A platform has CSV exports, paginated APIs, and scheduled sync jobs. Support staff can generate reports per tenant; workers share one service account. Files are stored in object storage, and users download via time-limited links. Currently, the system alerts only when an export request declares more than a client-supplied row-count threshold.

Create a specification containing:

1. An inventory of data-retrieval paths and observable layers per path.
2. A state machine distinguishing requests, materialization, link issuance, and delivery.
3. Trusted sources for row counts, artifact sizes, and transfer metrics.
4. Aggregation keys separating initiator, executor, tenant, and data groups.
5. Volume, frequency, or sensitivity rules with explicit windows and comparison operators.
6. Policies for missing baselines, late events, retries, replays, and insufficient telemetry.
7. Time-limited exceptions for scheduled jobs, constraining scope and destination.
8. Alerts omitting exported data, tokens, or signed URLs, with owners and runbooks.
9. Test matrices for multiple small exports, unused links, partial downloads, and failed notifications.
10. Acceptance criteria linking risks, architecture, rule revisions, and evidence.

A finished dossier must let others see exactly what the detector observed, what it still does not know, why alerts fire, and where authorized responders should verify next without spreading sensitive data through the monitoring system.
