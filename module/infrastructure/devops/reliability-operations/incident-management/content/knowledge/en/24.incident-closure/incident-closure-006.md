# Archiving Records, Evidence, and Linking to Remediation Work

Once an incident is mitigated and users begin recovering, responders often move on to other tasks. If knowledge about the incident survives only in a few dashboard URLs defaulting to "Last 15 minutes", a scrolled-away chat thread, or a ticket saying "rolled back", weeks later it becomes very hard to answer: **Who did the incident actually affect? What was proven vs. merely hypothesized? Why did the team choose that option? Which temporary mitigations remain active? Who must handle remaining risk, and when is it verified done?**

**Archiving records, evidence, and linking to remediation work** is creating a **traceable, secure, reusable set of facts** spanning the entire incident lifecycle: impact milestones, alerts, Incident Command decisions, system changes, user metrics, data consequences, communications, closure conditions, and follow-up items. Good documentation is not meant to prove an individual "did everything right"; it enables people who were not directly in the incident to **audit conclusions, continue accountability, and conduct blameless learning** without relying on shift memory.

This lesson belongs to the **Incident Closure** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module, which builds capabilities in incident detection and classification, Incident Command, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and drills. Here, the focus is **record quality and lifecycle**, as distinct from merely "marking a ticket Closed".

## Learning Objectives

After this lesson, learners can:

1. Distinguish the *incident record*, primary/raw evidence, derived extracts/analyses, decision logs, postmortems, follow-up trackers, and runbook documentation.
2. Design an incident record with a **stable ID, sourced timeline, impact scope, recovery status, residual risks, approval roles, and evidence links**.
3. Store metrics, logs, traces, audits, reconciliation data, and communication evidence so that **timeframes, queries, scope, versions, certainty, and measurement limits** remain auditable.
4. Tie mitigations, fixes, risks, and improvement items into a **bidirectional link graph** with owners and acceptance criteria.
5. Apply principles of **access control, data minimization, policy-based retention, integrity verification, and legal hold handling when applicable**.
6. Verify prior to closure that no critical evidence or obligation is omitted; know how to amend records when late facts emerge.

## 1. Which Questions Must an Incident Record Answer?

An incident record serves at least four groups of readers:

- **Next on-call shift:** Which config is running? How do we spot recurrence? What hasn't been removed yet?
- **Technical and data owners:** Is there enough evidence to fix bugs, reconcile transactions, and verify acceptance?
- **Product, Support, Leadership, and stakeholders:** Who was impacted, for how long, to what extent, and what obligations remain open?
- **Postmortem, audit, or risk governance teams where applicable:** Which decisions were made with what facts available at the time? Is there traceability from detection to improvement?

Records must prove **both process and outcomes**, not merely list commands executed.

| Question | If Only Chat/Summary Ticket Exists | Evidence That Should Be Kept |
|---|---|---|
| When did users start feeling impact? | "Around 9 o'clock" lacking timezone/precision | SLIs/queries, time range, buckets, source, and onset interval |
| When did the team detect and declare? | Relies on memory | Alert event, incident creation, SEV/IC decision |
| Which action actually took effect? | "Rollback succeeded" from controller | Change audit + revision + live traffic/worker behavior |
| When did users truly recover? | HTTP 5xx dropped on traffic-drained service | Valid completion over original demand, by region/tenant |
| Was data lost or duplicated? | "Saw no errors in logs" | Ledger reconciliation, pending, duplicates/missing, and source scope |
| Why choose a workaround over immediate fix? | Missing rationale or context | Decision log: hypotheses, risks, trade-offs, approver |
| Which risks remain? | "Follow up later" | Risk register, active mitigations, owner, guardrails, and deadline |
| Is long-term work truly finished? | PR merged, ticket Done | Fix/version, deployment scope, acceptance, SLI/test evidence |
| Were customers notified? | "Comms sent" | Published message, timestamp, cohort, coverage, and exceptions |

**Record quality is measured by its ability to answer meaningful questions**, not screenshot count or write-up length.

## 2. Distinguishing Document Types and Avoiding Multiple "Sources of Truth"

### 2.1. Core Components

| Component | Role | Typical Management Home |
|---|---|---|
| **Incident record** | Central index: ID, status, timeline, impact, owners, decisions, links | Incident management system |
| **Evidence manifest** | Evidence catalog: ID, source, format, timeframe, scope, security class, location | Controlled document/evidence repository |
| **Raw/primary evidence** | Telemetry, audit events, ledger records, provider replies, historical messages | Protected source systems or authorized archives |
| **Derived evidence** | Query exports, frozen charts, screenshots, reconciliation tables, aggregates | Versioned objects linked in manifest |
| **Decision/action log** | Hypotheses, who approved, when, why, and observed consequences | Incident record or audited log |
| **Communication record** | Content and publish times, recipient cohorts, distribution status | Status page, Support/Comms, and audit links |
| **Fix/mitigation/risk register** | Verified/unverified changes, active workarounds, residual risks | Linked trackers/runbooks |
| **Postmortem** | System-condition analysis and blameless lessons | Review document linked to incident |
| **Action item / change ticket** | Outcome, DRI, deadline, dependencies, acceptance | Issue/change management system |

The incident record is an **index page and decision history**, not a dump copying every byte from other systems. Sensitive evidence must live in **protected source systems or access-controlled stores**, recording only metadata and controlled links in the incident record.

### 2.2. Designating the Primary Living Source per Item

For example, a fix's live status lives in the deployment/change tracker. The incident record states **"FIX-12 — status at closure: validating in staging; see change ticket ..."**. Post-closure, the fix deploys to production and passes acceptance; **the change ticket** holds live progress, while the incident record preserves the **snapshot at closure** and links to current status.

Do not manually update the same status across five disconnected tables hoping they stay in sync. Establish clear roles:

- **Incident record:** events and decisions *as-of* response/closure.
- **Evidence repository:** evidence bytes, access permissions, versions, timestamps, and retention policy.
- **Issue/change tracker:** live status of remediation tasks.
- **Runbook:** reviewed operational procedures—**not** a copy-paste of incident chat.
- **Postmortem:** reasoning, lessons, hypothesis validation, and improvement decisions.

## 3. Minimum Record Skeleton Before Closing

A self-contained record should let readers understand **what happened** even before accessing every source system.

| Field Group | Minimum Content | Notes |
|---|---|---|
| **Identity** | Stable Incident ID, title, service, environment, policy SEV | Never use chat channel name as sole ID |
| **Scope** | Journeys, endpoints, regions, tenants/cohorts, dependencies, impact types | Note unmeasured regions/paths |
| **Timeline** | Onset, detect, declare, mitigation applied/effective, recovered, closed | Timestamps with timezone and certainty |
| **Measured impact** | Failed/completed/pending/rejected, latency, backlog, lost/duplicate counts | Units, denominator, window, and snapshot |
| **Progression** | Observations, hypotheses, decisions, changes, and outcomes | Separate FACT/HYPOTHESIS/DECISION |
| **Mitigations** | Actions taken, revisions/configs, side effects, and rollback notes | Accepted command ≠ changed behavior |
| **Recovery** | SLIs and guardrails proving core flow/data recovery | Cover downstream resources and affected cohorts |
| **Remainders** | Workarounds, pending transactions, queues/DLQ, DR gaps, unfixed bugs | Owners, deadlines, monitors, escalation triggers |
| **Communications** | Public/internal/support/vendor notices, send times, and evidence | Never infer sent = delivered/acknowledged |
| **Evidence** | Evidence IDs, links, query/time ranges, security class, and owners | Never embed secrets in incident record |
| **Remediation** | Links to FIX/MIT/RISK/ACT, DRI, priority, acceptance, dependencies | Live tracking in tracker |
| **Closure decision** | Which gates passed/failed, approved exceptions, authority, timestamp | Closure ≠ permanent fix |
| **Record governance** | Version, `as_of`, preparer/approver, amendment rules | Preserve history instead of silent edits |

Fields can span multiple tabs or documents, yet should have one **root index** linking them with clear data definitions.

## 4. Evidence Principle: Provenance Matters More Than Pretty Charts

**Provenance** is metadata describing origin, collection method, transformations, and handlers of evidence. A PNG chart lacking metric name, time range, or units may look persuasive yet is nearly useless for verification.

### 4.1. Five Questions for Every Piece of Evidence

1. **Where did it come from?** Which system, service, metric/query, database table, audit log, or provider case?
2. **When is it about?** Event time, ingestion time, observation range, export timestamp, and timezone?
3. **What does it cover?** Production/staging, region, revision, endpoint, tenant, cohort, sampling?
4. **How was it processed?** Filters, grouping, retry deduplication, PII redaction, joins, sampling, reconciliation, script version?
5. **Which conclusions does it support—and NOT support?** E.g., upstream 5xx dropping does not prove checkout succeeded while a breaker is OPEN.

### 4.2. Example Evidence Metadata

| Field | Illustrative Value |
|---|---|
| Evidence ID | `EVD-EDGE-014` |
| Source | Edge gateway metric store; logical checkout operations |
| Purpose | Verify valid checkout completion rate |
| UTC time range | `2026-11-20T09:00:00Z` to `2026-11-20T09:35:00Z` |
| Query/version | Saved query `checkout-impact-v3`; completion defined via ledger |
| Labels/scope | Production, region A, checkout, measured client types |
| Outcome | Completed/failed/pending by operation ID, with as-of snapshot |
| Sampling | Unsampled if ledger; record sample rate if sampled metrics |
| Collected at | `2026-11-20T10:10:00Z` |
| Confidentiality | Internal restricted; no public transaction IDs |
| Link | Link to pinned query or managed artifact snapshot |
| Limitations | Excludes user operations that never reached the edge |

**IDs and values are illustrative only.** Never invent query names in real records to fill blanks; metadata must reflect sources actually used.

### 4.3. Separating FACT, HYPOTHESIS, and DECISION

| Type | Illustrative Statement | Evidence to Keep |
|---|---|---|
| **FACT** | 09:06 UTC, checkout completion alert fired | Alert event and rule revision |
| **FACT** | 09:13 UTC, rollback command accepted by controller | Change audit |
| **FACT with limits** | 09:18–09:19 UTC, new requests mostly stopped hitting v2 | Routing telemetry; long sessions unmeasured |
| **HYPOTHESIS** | v2 retries may amplify Inventory latency | Traces and competing hypotheses to test |
| **DECISION** | IC approved rollback over scaling database | Decision log, assumptions, trade-offs, and approver |
| **OUTCOME** | Checkout completions recovered in 09:24–09:26 UTC window | User SLIs, sample/denominator, and data guardrails |

Do not move an unverified hypothesis into "Root cause confirmed" merely because charts turned green after an intervention. The postmortem may refine/narrow hypotheses with new evidence; the decision log should still show **what the team knew at decision time**.

## 5. Locking a Reconstructible Timeline

### 5.1. Which Milestones Must Exist?

Typically:

- **Impact onset:** earliest evidence users/data began experiencing impact.
- **Detection:** when systems or humans detected the signal.
- **Declared/escalated:** when SEV and Incident Command activated.
- **Mitigation proposed/approved:** hypothesis, decision, and authority timestamps.
- **Change applied:** command/policy accepted by management plane.
- **Change effective:** actual behavior of requests/jobs/routes shifted.
- **User recovery verified:** when user journeys met criteria in an appropriate window.
- **Residual impact resolved/transferred:** remaining consequences settled or safely handed off per policy.
- **Closure approved:** authorized role confirmed closing active response.

These milestones **are not always identical**. For example, rollback approved at 09:12, controller accepted at 09:13, traffic actually shifted at 09:18, yet checkout met recovery criteria only at 09:24. Using 09:13 as recovery time distorts impact reporting.

### 5.2. Timestamps and Precision

Prefer ISO 8601 with timezone, e.g., `2026-11-20T09:24:00Z`. Distinguish:

| Timestamp Type | Reflects | Common Pitfall |
|---|---|---|
| **Event time** | Event occurred at source | Clock skew, untrusted client timestamps |
| **Ingestion time** | Collector/broker received event | Buffering/delay makes onset look late |
| **Observed time** | Human/on-call saw or noted signal | Does not equal when users felt impact |
| **Decision time** | IC approved action | Does not prove deployment happened |
| **Effective time** | Config/traffic/jobs actually changed | Can differ across regions/instances |
| **Export/snapshot time** | When archive was taken or query ran | Late data can shift subsequent outcomes |

With only 1-minute or 5-minute metric buckets, record an **estimated interval** instead of fabricating second-level accuracy. For clock skew, use request IDs, traces, queue offsets, and causal relations when timestamps lack precision; note limits rather than silently reordering events.

### 5.3. Recording Rationale and Stop Conditions

A decision log entry should include:

> "09:12 UTC — IC ordered checkout v2 rollback after traces showed elevated retries and valid checkout completions dropped. DB scaling was rejected at that time because connections neared limits and risked increasing contention. Expected outcome: new requests leave v2; guardrails: zero duplicate orders/payments, DB pool does not worsen, checkout completions over original requests must improve. If no improvement after a sufficient sample window or data discrepancy appears, halt expansion and evaluate alternatives."

Keep **observed post-action outcomes**, not just intended goals. Reasoning need not be perfect; blameless postmortems examine the information and conditions behind decisions, not individuals to blame.

## 6. Archiving SLIs, Metrics, and Dashboards for Future Use

### 6.1. Why Dynamic Dashboard Links Are Insufficient

A link to "Last 15m" shows completely different numbers days later. Dashboards may change queries, metric retention expires, labels evolve, or invited viewers lack permissions. Good metric evidence includes:

1. **Exact metric/query or saved-query version**.
2. **Absolute time range** and timezone.
3. **Scope** (prod, region, service, revision, tenant class) and exclusions.
4. **Aggregation window, sampling, and units**.
5. **Frozen images/charts or exported data** where retention rules allow.
6. **Numerator/denominator formulas**, especially for business outcomes.
7. **Confidence limits**, such as dropped logs or clients not reaching edge.
8. **Access permissions and durable storage surviving source retention**.

### 6.2. Distinguishing Original Requests from Attempts

Suppose the service receives 1,200 *logical checkout operations*, yet retries log 3,100 HTTP calls. Never report "3,100 users affected". If 200 operations fail definitively, failure rate in the observed set is \(200/1{,}200 \approx 16.7\%\), **not** \(200/3{,}100\).

If 40 operations are pending at the snapshot, separate **completed, failed, pending, and rejected**; neither count all pending as permanent failures nor drop them from the denominator. When late callbacks arrive, save a **new snapshot** linked to the old one to explain why counts evolved.

### 6.3. Before/After Must Share Definitions

A prettier chart after load shedding may reflect requests rejected before reaching the app. If pre-mitigation counted all incoming requests while post-mitigation counted only admitted requests, success rate rises **because the denominator shrank**. Capture all of:

- Original operations at edge/client where reliably measurable.
- Admitted/rejected/pending.
- Valid business completions.
- Backend attempts, retries, breaker rejects, and fallback outcomes.
- Region/tenant/client scope, load levels, and time cycles.

Conclusions hold only within the **recorded scope and window**. Never generalize from a small canary to full system recovery.

### 6.4. Illustrative Query Example

This PromQL snippet only illustrates saving queries; metric names and labels must match real systems—never copy directly into production without checking semantics:

```promql
# Example: count business outcomes over original operation set.
# Only accurate if each operation_id emits exactly one final result in metric source.
sum(increase(checkout_logical_operations_total{
  environment="production",
  region="region-a",
  final_result="completed"
}[5m]))

# Example: total rejected requests at edge, must pair with original demand.
sum(increase(edge_original_requests_total{
  environment="production",
  region="region-a",
  outcome="rejected"
}[5m]))
```

**Counting caveat:** if a service only emits counters upon completion, pending/unknown items are absent from the denominator. If one logical operation can emit multiple final events due to retries/replays, the example counter also fails to deduplicate. For payment outcomes, business ledgers/sources-of-truth and idempotency are far more reliable than summing raw HTTP statuses.

## 7. Archiving Logs, Traces, Audits, and Other Evidence

### 7.1. Logs

Retain **queries, time ranges, service/version, severity, sampling, row counts, and export paths** where policy allows, rather than pasting thousands of raw lines into the incident record. Note:

- Logs may drop when collectors overload; note missing gaps.
- Request IDs/trace IDs correlate an operation across hops, yet do not convert into unique user IDs.
- Changing log levels mid-incident alters before/after verbosity.
- Fewer exceptions after a breaker opens **does not** prove improved user journeys.

### 7.2. Distributed Traces

Attach **access-controlled** trace IDs, sampling policies, service graphs, and meaningful timestamps. One sampled trace illustrates a timeout path yet **does not** prove every request shares that cause. Traces containing headers/tokens require redaction or restricted access before sharing.

### 7.3. Deployments and Configuration

Archive:

- Immutable commit/image digest or revision, environment, and deploy timestamp.
- Before–after config/feature flag/routing values, scope, and approver.
- Evidence of desired state **and actual serving behavior**.
- Controllers capable of auto-reverting or overwriting config.
- Rollback paths and irreversible stateful changes.

Never store only mutable tags like `latest` and assume future readers can pinpoint the artifact.

### 7.4. Queues and Asynchronous Work

Capture accepted/enqueued/completed/failed/pending, oldest message age, DLQ, retention/TTL, retry counts, ACKs/leases, and drain state. **Zero queue depth does not prove all jobs completed**; messages may have hit TTL, moved to DLQ, ACKed prematurely, or dropped.

### 7.5. Business Data and External Systems

For payments, billing, authorization, inventory, and user data:

- Keep transaction IDs/idempotency keys in **access-controlled sources**.
- Record reconciliation timestamp, source system, pending/unknown classification rules, duplicates/missing, and verifier.
- Store safe aggregates in the incident record, linking details to authorized tools.
- Distinguish response timeouts from true transaction failures; responses can get lost even after side effects commit.
- Record vendor case/reply revisions, webhook event time vs. delivery time.

Never re-run payment charges or alter data merely to produce "clean evidence". **Protecting systems and customer entitlements always outranks record neatness.**

### 7.6. Communications and Coordination Decisions

Keep final versions or version references for status pages, Customer Support bulletins, leadership updates, and vendor cases. For voice bridges/meetings, the designated scribe should record **decisions, timestamps, authorities, hypotheses, and next actions**—full call recordings are unnecessary unless legally grounded and permitted by policy.

## 8. Evidence Lifecycle from Detection to Retention

```mermaid
flowchart TD
    A["Sources: metrics, logs, traces, audits, ledgers, chat"] --> B["Collect within authorized scope"]
    B --> C["Record provenance: source, time, scope, query, collector"]
    C --> D["Classify sensitivity and check sensitive data"]
    D --> E["Store raw/trusted source in protected repository"]
    E --> F["Create derived views/charts/reports if needed"]
    F --> G["Attach Evidence ID, version, checksum where appropriate"]
    G --> H["Link incident, decisions, conclusions, and action items"]
    H --> I["Check permissions, retention, links, and completeness pre-closure"]
    I --> J["Postmortem, audits, fix acceptance, and learning"]
    J --> K["Retain/delete per retention policy or valid legal hold"]
```

### 8.1. Collect Promptly Without Disrupting Operations

During high-SEV incidents, prioritize **stopping harm and restoring service**; when possible, designate a scribe/evidence owner to capture minimal milestones and traces. Never delay urgent data containment to take screenshots. Still, short log retention, in-memory counters, offline regions, or volatile configs can erase evidence within minutes. Where safe and appropriate, capture **metadata-tagged snapshots** during response.

### 8.2. Raw Evidence vs. Processed Derivatives

If a log contains tokens:

- **Raw copy:** if policy requires keeping it, store in strictly access-controlled storage without duplicating broadly.
- **Redacted copy:** used for broader postmortem; document redaction method and source link.
- **Aggregate summary:** used for announcements or management reports.

Never edit raw evidence directly and still label it raw data. Every derivative should have `derived_from` and a transformation description so authorized readers understand discrepancies.

### 8.3. Purpose-Based Access Control

Not everyone in an incident needs access to transaction ledgers, personal data, or security logs. Baseline rules:

1. Classify data per policy.
2. Restrict read/write permissions by role and business need.
3. Use approved, encrypted repositories with access auditing where policy requires.
4. Share links only with authorized parties; **links are not waivers to bypass authorization**.
5. Strip tokens, cookies, passwords, card data, or personal info from general summaries.
6. With partners/vendors, use approved channels—never send arbitrary dumps of production logs.

## 9. Ensuring Integrity Without Overclaiming

**Checksums/hashes** detect unintended byte changes in stored files, yet **a hash alone does not prove a file came from the true source, wasn't tampered with pre-hashing, or sits in immutable storage**. When evidence serves audits, disputes, or security events, follow specialized chain-of-custody, access, logging, and preservation procedures.

### 9.1. Recording Reasonable Integrity Metadata

| Field | Purpose | Limitation |
|---|---|---|
| `artifact_id` | Stable evidence ID | Do not rely solely on user-chosen filenames |
| `source_system` | Collection origin | Must verify collector actually queried the right system |
| `collected_at` | Snapshot creation time | Not when the incident occurred |
| `content_sha256` | Checks whether file bytes changed | Does not authenticate origin without further controls |
| `storage_uri` | Managed storage location | Paths can move; use stable IDs or redirects |
| `classification` | Sensitivity tier | Does not replace actual ACL enforcement |
| `derived_from` | Links processed artifact to raw source | Also record script/query/version |
| `access_policy` | Who may view/approve | Must be enforced at storage layer |
| `retention_policy` | Keep/delete/review rules | Never guess retention periods |
| `legal_hold` | Mandatory preservation rule when applicable | Never toggle for convenience |

### 9.2. Checksum Verification Pseudocode Example

The Python code below is **illustrative**. Never run on live production data in exercises or export secrets elsewhere:

```python
import hashlib
from pathlib import Path

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_artifact(path: Path, expected_sha256: str) -> bool:
    actual = sha256_file(path)
    return actual.lower() == expected_sha256.lower()


# Use only on policy-authorized artifacts.
# Never infer log authenticity or truthfulness solely from matching hashes.
```

For storage systems offering versioning, object lock, retention, and audit logs, rely on **organizationally approved configurations**; a checksummed file does not automatically meet legal standards. If evidence contains sensitive data, protect manifests/checksum lists too, as filenames, IDs, or metadata can leak details.

## 10. Retention, Deletion, and Exception Policies

### 10.1. No Single Retention Period Fits Every Incident

Depending on record type, internal policy, contracts, data sensitivity, and applicable laws, retention periods vary. This lesson **does not prescribe universal day/month/year numbers**. Instead, define:

- **Data categories:** incident summaries, raw logs, payment ledgers, security artifacts, chats, support records, dashboards.
- **Retention purpose:** learning, operations, proving obligations, disputes, or specialized investigations.
- **Storage locations:** source systems, evidence stores, trackers, backups, and derived copies.
- **Retention owners:** respective system owners, Security/Privacy/Legal where relevant.
- **End-of-life handling:** delete or anonymize per permissions and policy; never hoard sensitive data forever "just in case".
- **Exceptions:** legal holds or valid preservation orders issued by authorized roles.

### 10.2. Retention Matrix by Artifact Type

| Category | What to Retain for Reconstruction | Risk if Missing/Unclassified |
|---|---|---|
| Incident summary/timeline | ID, milestones, sources, versions, decisions, impact | Cannot measure impact/MTTR or trace conclusions |
| Dashboard/query snapshots | Queries, time ranges, labels, approved exports | Dynamic links go blank post-source retention |
| Raw application logs | Scoped essentials within retention, if permitted | Leaks tokens/PII if over-replicated |
| Data/payment evidence | Access-controlled ledgers/reconciliations, aggregates | Wrong conclusions on transactions and obligations |
| Security investigation | Dedicated workflow, chain-of-custody when mandatory | Information leaks or compromised evidence integrity |
| Change/config audits | Revisions, operators, timestamps, decisions | Cannot tell deployed from effective |
| Customer communications | Message versions, timestamps, channels, coverage | Unknown who was actually notified |
| Fix/mitigation/risk tracker | Status history, DRI, approvals, DoD, evidence links | Forgotten workarounds, ungrounded risk acceptances |

**Where mandatory preservation applies, never let "scheduled auto-deletion" override a valid legal hold.** Conversely, legal holds must be scoped and managed by authorized roles; on-call teams must not indefinitely extend sensitive data retention on their own.

### 10.3. Links Can Outlive Underlying Data Retention

A dashboard link does not mean underlying data remains accessible. Before closure, decide **whether an approved snapshot must be exported**; if so, store and link it properly instead of letting charts vanish days later. If policy prohibits raw exports, save **approved query descriptions/aggregates** and document reconstruction limits.

## 11. Designing Links: Incident → Evidence → Decision → Remediation

A strong record system answers not only *"which tickets exist?"*, but **which issue each ticket addresses, based on what evidence, and how acceptance is verified**.

```mermaid
flowchart LR
    I["INC-2406: Incident record"] --> T["Timeline & impact snapshot"]
    I --> E["Evidence manifest"]
    I --> D["Decision log"]
    I --> C["Communication records"]
    E --> E1["EVD-01: edge SLI"]
    E --> E2["EVD-02: routing audit"]
    E --> E3["EVD-03: payment reconciliation"]
    D --> M["MIT-01: rollback & worker limit"]
    I --> R["RISK-01: backlog/duplicate risk"]
    I --> P["PM-01: blameless postmortem"]
    P --> F["FIX-01: retry budget"]
    P --> A["ACT-02: alert completion"]
    P --> B["ACT-03: drill failover"]
    M --> R
    F -. "Validation" .-> E1
    R -. "Evidence & owner" .-> E3
    A -. "Why needed" .-> E1
```

### 11.1. Define Relationships, Not Just Bare URLs

| From | To | Recorded Relationship | Benefit |
|---|---|---|---|
| Incident | Evidence | `supported_by` | Impact conclusions remain sourced |
| Incident | Decision | `had_decision` | Traces why actions were chosen |
| Decision | Change/Mitigation | `executed_as` | Shows which action realized the decision |
| Mitigation | Risk | `controls` or `introduces` | Clarifies whether workaround guards or adds risk |
| Finding | Fix ticket | `addressed_by` | Links fix to specific failure mechanism |
| Fix ticket | Test/deployment evidence | `validated_by` | Ties "Done" to real outcomes |
| Risk | Owner/monitor | `owned_by` / `detected_by` | Prevents abandoned residuals |
| Incident | Postmortem | `reviewed_in` | Connects event to learning |
| Action item | Runbook | `updates` | Confirms operational improvements landed |
| Communication | Incident snapshot | `derived_from` | Prevents contradicting locked facts |

Relationship names are **illustrative**; issue trackers may use `relates to`, `blocks`, `is caused by`, or custom links. What matters is readers understanding **the link's meaning**, not seeing detached URLs.

### 11.2. Maintain Bidirectional Links to Live Trackers

From the incident record, readers can open FIX-01. From FIX-01, engineers can trace back to the incident, evidence, and acceptance criteria. This:

- Prevents tickets from losing context on why they exist.
- Shows QA/reviewers what must be verified.
- Helps the Incident Commander spot unowned risks/MITs.
- Helps the postmortem evaluate action effectiveness.
- Reduces duplicate tickets for the same finding.

If a tool only supports one-way links, add back-links in standard fields or structured descriptions. Never force readers to hunt ticket names via free-text search.

### 11.3. Separate Status at Closure from Live Status

Example:

> "At closure snapshot `2026-11-20T10:15Z`: FIX-01 status was `staging verified, prod rollout pending`. See change ticket for current status."

A week later the fix may be in production. **Never quietly alter the closure record as though the fix had shipped on incident day.** Keep the historical snapshot and update the live tracker; optionally add an amendment noting the new milestone.

## 12. Workarounds, Residual Risks, and Action Items Must Link Cleanly

A common flaw is linking only code fixes while omitting **everything the system still does differently from normal**.

### 12.1. Workaround Register

| MIT | Status at Closure | Evidence & Side Effects | Removal Preconditions | Owner |
|---|---|---|---|---|
| MIT-01: Recommendation flag OFF | Active; calls to recommender stopped | Valid checkout improved; missing recommendations temporarily accepted | Healthy dependency, canary ON, retry/latency guardrails | Product API Owner |
| MIT-02: report concurrency throttled | Active; DB QPS dropped | Checkout protected; report queue accumulating jobs | DB headroom, safe oldest age/TTL, staged resume | Reporting Owner |
| MIT-03: region traffic shift | Standby destination serving traffic | Users recovered; target region has tighter headroom | Data-consistent failback, writer ownership, capacity | Traffic/Data Owner |

Never lift flags or quotas merely because a fix ticket turned Done. Removal preconditions require **production evidence, stop criteria, and authorized operators**.

### 12.2. Residual-Risk Register

Each risk should specify **scenario – trigger – impact – current control – monitor – owner – review/acceptance authority**.

Example:

> **RISK-REPORT-01:** If producers keep generating reports faster than throttled workers process them, oldest message age may breach deadlines/retention, causing missed or delayed promised deliverables. MIT-02 protects the DB; Reporting Owner tracks queue age, DLQ, accepted/completed. Escalate ahead of harm threshold; acceptance/limits must follow policy.

Never mark `risk accepted` simply because an engineer deems it "low risk". Require an authorized person plus **bounds, expiration, and reassessment triggers**. For ongoing duplicate charges, data leaks, broken authorization, or split-brain, active harm **cannot** be legitimized via a follow-up ticket.

### 12.3. Acceptance Criteria for Remediation Items

| Work Type | Measurable Output | Acceptance Evidence |
|---|---|---|
| Fix retry budget | No attempts amplification beyond budget under fault injection | Tests + canary, original operations, downstream SLIs |
| Payment reconciliation | Pending/unknown classified, zero new duplicates | Scoped ledger and vendor reconciliation |
| Drain report backlog | Accepted jobs completed/failed validly or exceptions settled | Job ledger, oldest age, DLQ, deadlines |
| Remove feature flag | Feature restored without harming core flow | Staged enable, business SLIs, data guardrails |
| Update alerts | Early outcome anomaly detection with acceptable false alarms | Rule, firing/routing test, runbook |
| Failover drill | Recovery targets met without breaking data invariants | Exercise log, timelines, rollback, and findings |
| Postmortem | Blameless analysis, improvements with owners and DoD | Review record, action tracker, and follow-ups |

**PR merged, deploy succeeded, or document created does not automatically equal acceptance.** Tie tickets to evidence and authorized reviewers proving outcomes in the defined scope.

## 13. Record Handoff Workflow in Incident Command

```mermaid
flowchart TD
    A["IC verifies core recovery and safety gates"] --> B["Scribe gathers timeline, decisions, and source links"]
    B --> C["Technical/Data owners cross-check SLIs, data, and mitigations"]
    C --> D["Evidence owner classifies, saves snapshots, and sets access"]
    D --> E["Create/link FIX, MIT, RISK, ACT, and postmortem links"]
    E --> F{"Every residual has DRI, DoD, deadline, monitor, escalation?"}
    F -->|No| G["Add owner/plan or keep response active if harm persists"]
    G --> E
    F -->|Yes| H["Re-verify links, versions, retention, permissions"]
    H --> I{"Closure gates and approvals complete?"}
    I -->|No| J["Log blockers, continue verification"]
    J --> C
    I -->|Yes| K["IC locks snapshot and hands off record to standing owners"]
    K --> L["Postmortem, fix validation, and subsequent amendments"]
```

### Roles During Finalization

| Role | Duties | What Not to Assume |
|---|---|---|
| **Incident Commander** | Approve closure snapshot/gates per policy, confirm residuals have handling paths | IC personally checks every ledger/trace |
| **Scribe/Incident Recorder** | Assemble timeline, decision log, IDs, links, versions, and evidence manifest | Scribe decides data correctness independently |
| **Technical Lead/On-call** | Config, deployment, runtime behavior, SLI, and rollback evidence | A succeeded command means users recovered |
| **Data/Domain Owner** | Reconciliation, correctness verification, stateful/writers, and late data | HTTP 200 proves payments are right |
| **Security/Privacy/Legal if relevant** | Classification, permissions, retention/holds, specialized notices | Every incident member can read raw evidence |
| **Communications Lead** | Archive announcements, timestamps, and channel coverage without overclaiming | `Sent` equals `Delivered` |
| **Follow-up DRI** | Accept item, DoD, risks, milestones, evidence access rights | Being named means ownership accepted |
| **Postmortem facilitator** | Use finalized sources, separate hypotheses vs. facts, track actions | Inferring cause solely from deploy time |

In small teams, one person may hold multiple roles, yet it must be **clear who supplies evidence, who reviews, and who approves decisions**.

### Two-Way Handoff

Record/work recipients should confirm:

1. Ability to open the incident record and required evidence within their permissions.
2. Understanding of current state, conclusion bounds, and missing sources.
3. Knowledge of unremoved workarounds, watched alerts, and escalation triggers.
4. Agreed DRI, deadline/review, and acceptance criteria for assigned work.
5. How to append evidence/update tickets while keeping the closure snapshot intact.

Saying "dropped the link in chat" does not prove the on-call engineer has access or accepted the duty.

## 14. End-to-End Scenario: Checkout Timeouts, Rollback, and Uncertain Transactions

**Hypothetical scenario:** Checkout v2 released in region A. When Inventory slowed down, retries spiked and database connections saturated. IC ordered a rollback to v1 and throttled report workers. Core checkout recovered; however, some payment callbacks arrive late, report queues still accumulate jobs, Recommendation flag remains OFF, and the long-term retry fix is not yet in production.

Figures only **illustrate documentation methods**, not production thresholds.

### 14.1. Timeline and Sources

| UTC Milestone | Event | Evidence ID | Confidence |
|---|---|---|---|
| 09:00:20 | v2 rollout completed on control plane | EVD-DEPLOY-01 | Confirmed for deploy command |
| 09:02–09:04 | Checkout errors rise, onset estimated within range | EVD-EDGE-01 | Estimated from buckets and traces |
| 09:06:10 | Completion rate alert fires | EVD-ALERT-01 | Confirmed |
| 09:09:00 | IC declares incident, assigns SEV | EVD-INCLOG-01 | Confirmed |
| 09:12:30 | IC approves v2 rollback and worker throttle | EVD-DEC-01 | Confirmed |
| 09:13:10 | Controller accepts rollback | EVD-CHANGE-01 | Confirmed; not recovery |
| 09:18–09:19 | New requests leave v2 within monitored scope | EVD-ROUTE-01 | Confirmed with old-connection limit |
| 09:24–09:26 | Valid checkout completions meet recovery criteria | EVD-USER-01 | Per SLI window and cohort |
| 10:05 | Payment operations reconciled in defined cohort | EVD-PAY-01 | Per ledger/vendor snapshot |
| 10:20 | IC reviews closure gates and residual risks | EVD-CLOSE-01 | Decision pending final sign-off if blockers remain |

Do not automatically infer "v2 caused the outage" just because the release sat near onset; retry hypotheses need traces, tests, and ruling out alternatives. **Audit evidence confirming deployment** differs from **business evidence confirming impact**.

### 14.2. Preserve Two Outcome Snapshots Without Erasing History

Suppose the cohort identifies 2,400 original deduplicated logical checkout operations. At the 09:24 recovery snapshot:

| Outcome | Logical Operations |
|---|---:|
| Completed correctly | 1,590 |
| Failed definitively | 510 |
| Pending/unknown | 300 |
| **Total cohort** | **2,400** |

At the 10:05 reconciliation snapshot, among the 300 pending: 280 completed, 20 failed:

| Outcome | Logical Operations |
|---|---:|
| Completed correctly | 1,870 |
| Failed definitively | 530 |
| Pending/unknown | 0 |
| **Unchanged cohort total** | **2,400** |

The record must retain both **the 09:24 snapshot** and **the 10:05 snapshot**, with `as_of`, query/ledger, classification logic, view permissions, and reconciler. Never erase the 300 pending items from history as though every operation resolved instantly. Among the 280 late completions, some users suffered **latency impact** against commitments; do not classify them as "unaffected".

Specifically, 2,400 logical operations **are not 2,400 unique customers**, nor do they include operations failing to reach the edge if unmeasured. Store those limits alongside the figures.

### 14.3. Evidence Artifacts to Retain

| ID | Content | Classification and Storage Home | Link |
|---|---|---|---|
| EVD-EDGE-01 | Edge SLI query, buckets/regions, estimated onset | Internal metrics export | Timeline and impact |
| EVD-ROUTE-01 | Live traffic to v1/v2 post-rollback | Ops restricted if internal topology included | Decision MIT-ROLLBACK |
| EVD-USER-01 | Valid completions over original operations | Controlled business SLI | Recovery gate |
| EVD-PAY-01 | Payment ledger/vendor reconciliation by private ID | Data/Payment restricted | RISK-PAY, PAY-01 |
| EVD-QUEUE-01 | Accepted/completed, oldest age, report DLQ | Internal Ops | MIT-WORKER, REP-02 |
| EVD-COMMS-01 | Published status page and Support macros | Public/internal per tier | Communication gate |
| EVD-CHANGE-01 | Revision/flag/worker change audits | Internal Ops | Fix/Mitigation |
| EVD-CLOSE-01 | IC closure decision/exceptions, record version | Access-controlled incident record | All closure gates |

Never copy sensitive transaction details from EVD-PAY-01 into widely shared incident tables. **Store only aggregates and links to access-controlled sources.**

### 14.4. Follow-Ups Linked from the Record

| Ticket | Issue/Deliverable | DRI | DoD/Required Evidence | Relationship Link |
|---|---|---|---|---|
| FIX-RETRY-01 | Production-verified retry budget/deadlines | Checkout Owner | Failure injection, canary, valid SLIs, and data guardrails | Addresses hypothesis/mitigation risk |
| PAY-RECON-02 | Resolve payment exceptions | Payment Owner | Vendor/ledger match, idempotency, and exception handling | Resolves RISK-PAY, EVD-PAY-01 |
| REP-DRAIN-03 | Accepted jobs completed or validly settled | Reporting Owner | Accepted–completed–DLQ, oldest age, and SLA | Removes MIT-WORKER safely |
| OBS-ALERT-04 | Alert detecting retry amplification | Observability Owner | Alert tested to right on-call, query, and runbook link | Prevents late detection |
| RUNBOOK-05 | Rollback and validation procedure with guardrails | SRE Operations Owner | Peer review and documented drill | Updates incident response guide |
| POST-06 | Blameless postmortem | Facilitator | Timeline/evidence, findings, actions with DRIs | Reviews incident |

Never mark `FIX-RETRY-01` Done just because a PR merged without production evidence. Never lift MIT-WORKER all at once without DB headroom. Never mark PAY-RECON-02 safe while uncertain financial side effects remain uncontrolled.

### 14.5. Two Policy-Compliant Endings

- **Policy requiring full restoration:** keep the incident open until mandatory-scope features return and risks/data meet criteria.
- **Policy allowing closure with accepted residuals:** close active response once core flow and correctness are safe, while remaining items have owners, limits, alerts, deadlines, and required approvals.

Either way, **evidence and ownership must never vanish when switching status labels**. The closure record must explicitly note passed gates, unmet gates, exceptions, and authorized approvers.

## 15. Sample Directory Structure and Naming Conventions

This is a **conceptual model**, not a requirement to create literal folders in your learning environment. In real systems, use organizationally approved stores and never copy sensitive evidence casually:

```text
INC-EXAMPLE-2406/
  incident-summary-v1.md
  timeline-and-decisions-v1.md
  evidence-manifest-v1.yml
  communication-index-v1.md
  postmortem-link.txt
  follow-up-index-v1.md
  approved-exports/
    EVD-EDGE-01-summary.csv
    EVD-ROUTE-01-summary.json
  restricted-references/
    EVD-PAY-01-pointer.txt
```

Do not treat file paths as security: **access control is enforced at storage**, and `restricted-references` holds only safe pointers to specialized stores, never raw payment data. If using an issue tracker/wiki/object storage with immutable IDs, folder hierarchies may be unnecessary. The goal is **identification, findability, and lifecycle control**.

### Useful Naming Rules

- Stable Incident ID, independent of renames.
- Unique Evidence ID **within the record**, clearly tied to purpose.
- Export files include versions and data types, avoiding `final-final-2.csv`.
- Query/dashboard links use **absolute time ranges**.
- Record timezone, snapshot `as_of`, and schema/query revisions in metadata.
- Never put customer names, emails, tokens, or transaction IDs in public filenames.
- Keep links stable or assign owners to update them during tool migrations.

## 16. Sample Evidence Manifest and Closure Record

The YAML below is an **illustrative metadata template, not production configuration or an automated runner**. Fields must map to real organizational policies and document systems; URLs are descriptive placeholders, not real paths.

```yaml
incident:
  id: "INC-EXAMPLE-2406"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Incident Closure"
  topic: "Archiving records, evidence, and linking to remediation work"
  service: "checkout-platform"
  environment: "production"
  severity: "Per organization SEV scale"
  record_version: 1
  as_of: "2026-11-20T10:20:00Z"
  timezone: "UTC"
  status: "CLOSURE_REVIEW_PENDING_APPROVAL"
  incident_commander: "On-duty IC"
  scribe: "Incident recorder"
  evidence_owner: "Designated SRE/Observability"
  classification: "INTERNAL"

scope:
  affected_journeys:
    - "Checkout"
    - "Payment status for defined operation cohort"
  affected_regions:
    - "Region A"
  suspected_segments:
    - "Clients holding v2 sessions post-rollback"
    - "Requests failing to reach edge: unmeasured"
  known_limitations:
    - "Do not equate operations with unique users"
    - "Client-side data does not cover all users"

timeline:
  impact_onset:
    estimate_from: "2026-11-20T09:02:00Z"
    estimate_to: "2026-11-20T09:04:00Z"
    evidence: ["EVD-EDGE-01"]
    confidence: "ESTIMATED"
  detected_at: "2026-11-20T09:06:10Z"
  declared_at: "2026-11-20T09:09:00Z"
  mitigation_applied_at: "2026-11-20T09:13:10Z"
  mitigation_effective_window: "2026-11-20T09:18:00Z..09:19:00Z"
  core_recovered_window: "2026-11-20T09:24:00Z..09:26:00Z"
  closure_decision_at: "PENDING"

impact_snapshots:
  - as_of: "2026-11-20T09:24:00Z"
    cohort: "2,400 original logical checkout operations"
    completed_correctly: 1590
    failed_definitively: 510
    pending_unknown: 300
    evidence: ["EVD-USER-01"]
  - as_of: "2026-11-20T10:05:00Z"
    cohort: "Same 2,400 operations set"
    completed_correctly: 1870
    failed_definitively: 530
    pending_unknown: 0
    evidence: ["EVD-PAY-01"]

evidence_manifest:
  - id: "EVD-EDGE-01"
    type: "METRIC_QUERY_AND_SNAPSHOT"
    supports: ["IMPACT_ONSET", "SCOPE"]
    source_system: "Edge gateway / metrics"
    query_reference: "Actual saved query/version when available"
    time_range_utc: "2026-11-20T09:00:00Z..09:35:00Z"
    environment: "production"
    scope: "Region A / Checkout"
    collected_at: "Snapshot capture timestamp"
    classification: "INTERNAL"
    storage_reference: "Artifact link issued by approved repository"
    content_sha256: "Fill checksum only when actually computed"
    limitations:
      - "Does not cover client requests failing to reach edge"

  - id: "EVD-CHANGE-01"
    type: "DEPLOYMENT_AUDIT"
    supports: ["MITIGATION_APPLIED"]
    source_system: "Deployment/Change controller"
    revision: "Actual build digest/config revision"
    observed_at: "2026-11-20T09:13:10Z"
    classification: "RESTRICTED_OPS"
    storage_reference: "Access-controlled audit link"
    limitations:
      - "Controller accepted does not prove route effective"

  - id: "EVD-USER-01"
    type: "BUSINESS_OUTCOME"
    supports: ["CORE_RECOVERY"]
    source_system: "Logical operation ledger + user SLI"
    method: "Deduplicate retries via contractual operation key"
    snapshot_as_of: "2026-11-20T09:24:00Z"
    classification: "RESTRICTED_BUSINESS"
    storage_reference: "Summary in approved repository"
    limitations:
      - "Pending items reconciled in subsequent snapshot"

  - id: "EVD-PAY-01"
    type: "RECONCILIATION"
    supports: ["DATA_SAFETY", "PENDING_RESOLUTION"]
    source_system: "Payment ledger and provider status"
    snapshot_as_of: "2026-11-20T10:05:00Z"
    classification: "RESTRICTED_PAYMENT"
    storage_reference: "Reference to authorized Data/Payment system"
    limitations:
      - "Reconciliation scope bounded to defined cohort"

  - id: "EVD-CLOSE-01"
    type: "INCIDENT_DECISION"
    supports: ["CLOSURE_GATE"]
    source_system: "Incident record"
    status: "PENDING_APPROVAL"
    classification: "INTERNAL"
    storage_reference: "Decision log link"

decision_log:
  - id: "DEC-01"
    decision: "Rollback checkout v2, throttle report concurrency"
    decided_at: "2026-11-20T09:12:30Z"
    authorized_by: "Incident Commander"
    rationale: "Reduce retries and protect DB while investigating"
    evidence_seen: ["EVD-EDGE-01"]
    executed_as: ["MIT-ROLLBACK", "MIT-REPORT"]
    validation_evidence: ["EVD-CHANGE-01", "EVD-USER-01"]

active_mitigations:
  - id: "MIT-REPORT"
    state_at_closure: "ACTIVE"
    impact: "Reports may lag"
    owner: "Reporting Owner must confirm"
    evidence: ["EVD-USER-01"]
    review_at: "Milestone agreed by owner and IC"
    restoration: "Step up worker concurrency when DB headroom safe"
    related_risks: ["RISK-BACKLOG-01"]

residual_risks:
  - id: "RISK-BACKLOG-01"
    scenario: "Report backlog misses deadline/retention"
    impact: "Delayed or missing reports"
    controls: ["MIT-REPORT", "Queue oldest-age alert"]
    monitoring: "Oldest age, DLQ, accepted-completed ledger"
    owner: "Reporting Owner"
    acceptance_status: "PENDING_AUTHORIZED_REVIEW"
    escalation: "If SLA/retention breach threatens"

follow_up_links:
  - ticket_id: "FIX-RETRY-01"
    relationship: "ADDRESSES_FAILURE_MECHANISM"
    accountable_owner: "Checkout Owner"
    expected_outcome: "Retry fix verified in production"
    acceptance: "Fault tests, canary, business SLIs, data guardrails"
    source_evidence: ["EVD-EDGE-01", "EVD-USER-01"]
    status_at_closure: "VALIDATED_PREPROD_ONLY"
    tracker_reference: "Real ticket link"
  - ticket_id: "PAY-RECON-02"
    relationship: "RESOLVES_DATA_EXCEPTIONS"
    accountable_owner: "Payment Owner"
    expected_outcome: "Reconcile transactions within scope"
    acceptance: "Vendor/ledger match, audit, and exception handling"
    source_evidence: ["EVD-PAY-01"]
    tracker_reference: "Real ticket link"
  - ticket_id: "REP-DRAIN-03"
    relationship: "REMOVES_MITIGATION_SAFELY"
    accountable_owner: "Reporting Owner"
    expected_outcome: "Report backlog drained and throttle lifted"
    acceptance: "Accepted-completed, DLQ, DB headroom, and SLIs"
    linked_mitigation: "MIT-REPORT"
    tracker_reference: "Real ticket link"

communications:
  public_status: "Notice link with real timestamp/version"
  support_handoff: "Macro/FAQ link with recipient"
  oncall_handoff: "Runbook link and acknowledgment"
  message_as_of: "Factsheet timestamp"
  delivery_exceptions: "Record exceptions with owner if applicable"

security_and_retention:
  repository: "Organizationally approved evidence store"
  access_rule: "Least privilege, classified by evidence tier"
  retention_reference: "Policy ID confirmed by Data/Security/Legal"
  raw_logs_contain_secrets: "Must inspect and restrict access"
  legal_hold: "Per authorized decision if applicable"
  deletion_or_archive: "Per retention and specialized workflow"

closure:
  required_gates:
    - "Core user recovery and data safety evidenced"
    - "Mitigations/residual risks have owners and guardrails"
    - "Evidence manifest, links, and access rights complete"
    - "Notifications and handoffs per policy"
    - "Follow-up tickets have DRI, DoD, review/escalation"
  decision: "PENDING_AUTHORIZED_APPROVAL"
  decided_by: "IC or authorized delegate"
  decided_at: "Timestamp upon actual approval"
  record_version: 1
  amendment_policy: "New version, delta, source, approver, and time"
  postmortem: "Review link and owner/follow-ups"
```

`PENDING` values and descriptive links in the template are **intentionally unconfirmed**. Never mark a real record approved just from generating YAML. If the organization has a standard schema, use official enums/fields and ensure consistency between the evidence manifest and tracker.

## 17. Checking Record Completeness via Pseudocode

The Python snippet below **does not** modify files or close incidents; it only illustrates catching missing metadata, broken links, or missing ownership. Structural checks never replace specialist review of correctness.

```python
def review_archive(incident, evidence, followups):
    blockers = []
    warnings = []

    if not incident.get("id") or not incident.get("as_of"):
        blockers.append("Missing stable incident ID or as-of snapshot")

    if not incident.get("timeline"):
        blockers.append("Missing incident timeline")

    if not incident.get("user_recovery_evidence"):
        blockers.append("Missing evidence for user recovery")

    if not incident.get("data_safety_verified"):
        blockers.append("Data safety not verified")

    evidence_ids = set()
    for item in evidence:
        evidence_id = item.get("id")
        if not evidence_id or evidence_id in evidence_ids:
            blockers.append(f"Missing/duplicate evidence ID: {evidence_id}")
            continue
        evidence_ids.add(evidence_id)
        for field in ("source_system", "time_range", "classification",
                      "storage_reference", "owner"):
            if not item.get(field):
                warnings.append(f"{evidence_id}: missing {field}")

    for followup in followups:
        ticket = followup.get("ticket_id", "<unknown>")
        if not followup.get("accountable_owner"):
            blockers.append(f"{ticket}: no DRI")
        if not followup.get("owner_acknowledged"):
            blockers.append(f"{ticket}: DRI has not acknowledged handoff")
        if not followup.get("acceptance_criteria"):
            blockers.append(f"{ticket}: no acceptance criteria")
        for linked_id in followup.get("evidence_ids", []):
            if linked_id not in evidence_ids:
                blockers.append(f"{ticket}: broken evidence link {linked_id}")

    return {
        "ready_for_human_closure_review": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
    }
```

**Limitations to understand:**

- A non-empty link string can still be a broken URL, lack permissions, or point to the wrong time range.
- Matching checksums do not prove real content, and exports may hold faulty data before hashing.
- `data_safety_verified=true` can be ticked mistakenly by a human; requires evidence and domain review.
- A named DRI lacking access rights or real acceptance is still an incomplete handoff.
- Code checks structure only; **closure decisions must be confirmed by authorized humans per policy**.

## 18. Pre-Closure Archiving and Linking Checklist

### 18.1. Identity and Timeline

- [ ] Incident ID, service, environment, SEV, finalizer, and `as_of` recorded.
- [ ] Onset, detection, declaration, change applied/effective, recovery, and closure clearly defined.
- [ ] Timestamps normalized with timezones; event-time vs. ingestion-time clarified where relevant to conclusions.
- [ ] Estimated milestones carry uncertainty ranges or confidence; no fabricated precision.
- [ ] Facts, hypotheses, and decisions separated, with sources and authority.
- [ ] New events/symptoms emerging during response preserved in timeline.

### 18.2. Evidence and Data Quality

- [ ] User journey SLIs and impact by region/tenant/client saved with queries, denominators, and windows.
- [ ] Original logical operations distinguished from HTTP retry attempts.
- [ ] Completed/failed/pending/rejected and reconciliation snapshots carry `as_of`.
- [ ] Logs/traces/audits carry evidence IDs, scope, sources, and sampling/telemetry gaps.
- [ ] Post-mitigation consequences captured: downstream, queue oldest age, DLQ, data, and low-traffic cohorts.
- [ ] Dashboard links use absolute time ranges; approved snapshots evaluated if source retention expires soon.
- [ ] Raw and derived data distinguished, with provenance on transformations/redactions.
- [ ] Never concluded "no data loss" solely from seeing no errors in logs.

### 18.3. Security, Retention, and Integrity

- [ ] Sensitive evidence stored in proper access-controlled repos; incident record holds only necessary metadata/links.
- [ ] No secrets/tokens/PII/payment IDs embedded in chat, filenames, or shared documents.
- [ ] Retention bound to policy/owner; neither guessed nor kept indefinitely.
- [ ] If legal hold applies, authorized decision and governance path recorded.
- [ ] Key evidence carries version/integrity metadata where appropriate; hashes not mistaken for origin authentication.
- [ ] Recipient access verified post-handoff, with plans for departures/team changes.

### 18.4. Links to Remediation Work

- [ ] Active mitigations retain rationale, current values, owner, removal preconditions, and guardrails.
- [ ] Residual risks state scenario, impact, monitor, owner, and policy acceptance/deadline.
- [ ] Every finding has a matching FIX/ACT or rationale for omitting, avoiding ownerless items.
- [ ] Fix tickets link back to incident and evidence, with accepted DRI, DoD, and review date.
- [ ] Never marked Done simply for merged code/accepted deploy without verifying outcome.
- [ ] Postmortem links to timeline/evidence and action tracker; runbook/drill findings have owners.
- [ ] Open vendor/support cases have internal DRIs and handoff info.

### 18.5. Handoff, Decisions, and Lifecycle

- [ ] Record includes version, preparer/approver, closure rationale, and gate pass/fail status.
- [ ] Next shift knows how to detect and react on recurrence.
- [ ] Mandatory links open for actual recipients, not only the creator's account.
- [ ] Announcements and status page use the same verified facts.
- [ ] Amendment process exists when late evidence alters timeline, impact, or risk.
- [ ] No ongoing data/security harm quietly pushed into routine tickets.
- [ ] IC or authorized delegate approved closure per policy; archiving alone does not replace that decision.

## 19. When Links Break or Evidence Cannot Stay Forever

### 19.1. Dashboard Link Returns "Access Denied"

**Never** flip a repository to public. Check ACLs with the owner, grant least-privilege access to appropriate reviewers, or store an **approved aggregate** where recipients have access. Log the new link, permission change, and verifier in the incident record; if evidence holds payment/PII, use specialized workflows.

### 19.2. Metrics Expired Past Retention

If no snapshot was saved and metrics were purged per policy, **never reconstruct numbers from memory**. Use surviving independent sources (ledgers, alert logs, support tickets), noting data limitations and certainty. Next time, capture approved aggregates/time ranges while the incident is active and before source retention expires.

### 19.3. Ticket Moved Projects or Repository Renamed

Issue URLs can break during migrations; stable IDs and mapping/redirects are owned by tool admins. When links break, update references **with audit and rationale**, retaining the original ticket info for traceability. Never open a new ticket and abandon the old one unlinked.

### 19.4. A Contextless Screenshot

An image showing "CPU dropped to 20%" omits host, region, timestamp, workload, and user outcome. If the query cannot be reconstructed, mark the image **limited evidence** and never use it alone to prove recovery. Supplement with alert/audit/SLI timestamps where possible.

### 19.5. Shared Logs Containing Tokens

Do not just delete a few lines in the incident record and consider it fixed. Trigger information-protection procedures: assess exposure scope, restrict access, revoke/rotate secrets where appropriate, clean up copies, and audit under the Security owner. Never expose token details or leaked paths in a broad postmortem.

## 20. How Blameless Postmortems Use the Record

Postmortems are **evidence-based interpretation and learning**, not copies of incident chat. Three key questions:

1. **What happened?** Timeline/impact sourced, timestamped, and bounded.
2. **Why did the system allow it to happen and persist?** Architectural conditions, alerting, capacity, retries, processes, dependencies, and decisions made under incomplete information.
3. **What will we change and how will we verify it?** Actions with DRI, deadline, DoD, evidence, and test methods.

### Distinguishing Conclusions from Hypotheses

Example:

- **Fact:** Checkout completion alert fired 09:06; rollback took effect 09:18.
- **Observation:** Multiple traces show Inventory timeouts and Checkout retries.
- **Hypothesis:** Retry amplification contributed to DB saturation.
- **Validation needed:** Failure injection and retry policy comparison on a safe cohort.
- **Action:** FIX-RETRY-01, accepted via user SLIs and data checks.

This is far better than "Developer X deployed a bug that crashed checkout" because it fixes **technical conditions and operational safeguards**, rather than blaming an individual from incomplete information.

### Learning Does Not End at Publication

A postmortem may be approved while FIX or RUNBOOK items remain unverified. Track actions in the tracker linked back to findings and evidence. When a drill reveals the failover runbook lacks a fencing step, open a new owned and verified action item rather than writing "pay closer attention".

## 21. Controlled Amendments When Late Evidence Emerges

Some data arrives **after closure**: payment webhooks, customer feedback, report jobs expiring by TTL, new audits, or reconciliations altering failed operation counts.

### Amendment Workflow

```mermaid
flowchart TD
    A["New evidence emerges"] --> B["Owner checks source, timestamp, permissions, and integrity"]
    B --> C{"Ongoing harm or recurrence?"}
    C -->|Yes| D["Reactivate response or escalate per policy"]
    C -->|No| E["Identify conclusions/scope needing change"]
    D --> F["Update incident state via authority"]
    E --> F
    F --> G["Create new record version: delta, evidence ID, reason"]
    G --> H["Review by Technical/Data/Comms based on impact"]
    H --> I{"Notices or tickets need updating?"}
    I -->|Yes| J["Update relevant channels, keep link to old version"]
    I -->|No| K["Record reason no update needed"]
    J --> L["Archive amendment and notify owners"]
    K --> L
```

**Never silently edit the original** to make it look as if the team knew everything upfront. A `v2` or amendment should capture:

- Who discovered the new evidence, when, and from which source?
- What changed in impact counts, timeline, severity, customer notices, or residual risk?
- What did the prior version conclude, and why was it reasonable given facts available then?
- Who approved the amendment, which channels must update, and which owners must act?
- Should the incident reopen or spawn a linked incident to handle ongoing harm?

Having an amendment does not mean the old record was "untrustworthy"; on the contrary, **transparent history makes decisions and point-in-time certainty auditable**.

## 22. Scenario Exercises

**Scenario A — Saved only a "Last 15m" link.** Three weeks post-outage, the postmortem author opens the linked dashboard and sees today's data. No screenshots/snapshots exist and the query changed.

*Hint:* The record lacked provenance and retention planning. Check surviving policy-retained audits/metrics; never invent numbers from memory. Add practices for absolute time ranges, query revisions, and approved exports in future incidents.

**Scenario B — PR merge marked "remediation complete".** Retry fix merged, yet production still runs the rollback and the feature flag stays OFF. Ticket `FIX-12` reads Done.

*Hint:* Evidence only supports code ready/pre-prod validated, not production verified. Update DoD, link deploy/canary evidence, and keep MITs and owners until removal preconditions pass.

**Scenario C — Logs contain secrets.** On-call pasted raw request headers into a company-wide postmortem to illustrate timeouts.

*Hint:* Handle per Security procedures, restrict distribution, rotate/revoke secrets if appropriate, and create a redacted copy with provenance. Never rely on deleting one message to assume all copies are safe.

**Scenario D — Empty queue with missing reports.** Post-worker resume, queue depth hit 0; Accepted ledger shows 60,000 jobs, completed only 57,500, and DLQ climbed.

*Hint:* Never write "all jobs completed". Attach accepted–completed–DLQ and retention/TTL evidence, locate the 2,500-job gap, and assign reconciliation. Active harmful impact may block closure.

**Scenario E — Two sources show conflicting times.** Rollback audit 09:13 UTC; chat says "rolled back" at 09:11; routing metrics show traffic shifted at 09:18.

*Hint:* Record decision/intent, controller applied, and effective traffic separately; verify timezones and semantics. Never pick one timestamp to answer all questions.

**Scenario F — Pending payments reconciled post-closure.** Closure record listed 100 pending; two days later vendor confirms 97 completed and 3 failed.

*Hint:* Keep the closure snapshot, issue an amendment with `as_of` and vendor/ledger sources; update impact and Support/Customer notices if needed. Never silently overwrite the old table and erase the wait users endured.

**Scenario G — Reviewer cannot open evidence.** Verification ticket points to a departed employee's restricted store; reviewer gets 403.

*Hint:* Check access policy and store owner, grant least-privilege access or create an approved summary; update link, owner, and audit trail. Never make raw logs public to solve a 403.

**Scenario H — Matching hash cited as proof logs are authentic.** An exported log passes SHA-256 against the manifest; the author concludes the contents could never be forged.

*Hint:* Hashes only verify byte invariance since hashing, not origin or truthfulness beforehand. Provenance, trusted sources, access controls, audits, and chain-of-custody (where required) are needed.

**Scenario I — Ownerless residual risk.** Region B acts as writer post-failover; region A is unsynced. Incident record links "DR follow-up", yet the ticket sits on a generic team with no review milestone.

*Hint:* Assign a specific DRI or acknowledged on-call role, writer/fencing criteria, DR readiness, escalation, and clear deadline. Never flip routes just to "close tickets" without verifying data safety.

**Scenario J — Security details copied to wide channels.** A public postmortem prints the auth-bug endpoint details and user ID list to prove scope.

*Hint:* Separate restricted technical records from safe summaries, aggregate impact, and follow Security/Privacy/Legal disclosure rules. Full evidence can live in access-controlled stores without public leaks.

**Scenario K — Two duplicate tickets for one finding.** Postmortem created ACT-11 for retry fixes; next week Checkout filed FIX-22 with identical scope/DoD and no link.

*Hint:* Establish the canonical tracker source, merge or link relationships so two DRIs do not wait on each other; preserve historical IDs and incident references for audit. Track each finding to a verified outcome, not ticket counts.

**Scenario L — Impact count drops after fixing a query.** v1 reported 500 failed requests; the new deduplicated query shows 210 failed logical operations.

*Hint:* Never silently replace 500 with 210. Both numbers measure **different units**; add an amendment detailing methodology, numerator/denominator, query version, and scope, explaining why direct comparison is invalid.

## Takeaways

**Good archiving is not "dumping everything into a folder".** It is building **a trustworthy audit trail** from *what happened → evidence and limits → decisions and impact → recovery and risks → accountable owners → accepted remediation outcomes*. Evidence must carry provenance, timestamps, scope, methodology, access rules, and lifecycle; unsupported conclusions stay marked uncertain rather than promoted to facts.

When concluding Incident Command, verify critical links work for **the right authorized recipients**, save valid snapshots before source retention expires, safeguard sensitive data, preserve timeline/closure versions, and connect every mitigation, residual risk, fix, runbook, and postmortem to **a DRI and acceptance criteria**. Closing response does not erase improvement duties; auditable records let the organization continue work, communicate accurately, and drill safely—turning lessons from every incident into durable operational capability.
