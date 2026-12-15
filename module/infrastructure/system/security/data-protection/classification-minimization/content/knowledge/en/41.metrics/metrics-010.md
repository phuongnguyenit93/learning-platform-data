# Deletion completion rate

## Learning objectives

After this lesson, learners can:

- Define **Deletion completion rate** (the ratio of deletion requests completed) with explicit **counting units, eligible request sets, target scopes, verification criteria, and time boundaries**; avoid confusing requests, jobs, and copies.
- Distinguish **request received, validated, eligible, scheduled, dispatched, acknowledged, executed, verified, partially completed, legally held, exception, unknown, failed, and closed-with-scope**.
- Build metric contracts covering **end-to-end verified deletion rate**, **on-time completion**, **active-serving suppression**, **per-target verification**, **backup pending**, **processor acknowledgment**, and **coverage**.
- Establish **stable cohort denominators** and timestamp cutoffs; separate due requests, newly received requests, properly governed legal holds, validly denied requests, and duplicates.
- Map a **lineage/copy graph** spanning databases, object versions, logs, caches, CDNs, search/analytics, RAG/AI artifacts, queues/DLQ/CDC, snapshots, backups/DR, dev/test, and processors/subprocessors.
- Define **completion criteria and evidence methods** per target without claiming physical overwrite or model unlearning without proof.
- Compute rates, completion times, latencies, p50/p95, backlogs, failure/reopen rates, and **UNKNOWN/PENDING** alongside denominators, coverage, and clear caveats.
- Design **event/state models, YAML contracts, JSON Schemas, SQL/PostgreSQL queries, and Python aggregation/tests**, handling deduplication, time-valid joins, out-of-order events, retries, tombstones, and restore gates.
- Govern **retention, purpose, legal holds, statutory obligations, processor contracts, data-subject rights, and recoverability** under applicable policy and law.
- Implement dashboards, metadata-only audits, alerting, synthetic canaries, fault injection, test matrices, and a numerically consistent case study.
- Separate **verified results within scope** from **copies/recipients beyond direct inspection**, avoiding treating lack of visibility as “deleted”.

This lesson belongs to the **Metrics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, whose scope covers designing data classification and minimization policies across inventorying, sensitivity labeling, purpose/sharing boundaries, masking, collection limitation, retention, deletion, and protecting logs/copies/test data throughout the lifecycle. Deletion completion rate is not just an operational chart: it reflects how reliably an organization **enforces lifecycle decisions everywhere data has propagated**, within valid retention obligations and verifiability boundaries.

> **Core thesis:** `DELETE job success`, `HTTP 202 Accepted`, `source row deleted`, `processor ACK`, and `all copies verified erased` are five different conclusions. A sound report must state **which conclusion it is measuring**.

## 1. What is deletion completion rate?

**Deletion completion rate (DCR)** is the proportion of deletion obligation units that have satisfied **the required completion definition and evidence** within a specified eligible population. A proper metric must answer:

1. **Delete what?** One record, document, subject, tenant, workflow, or multi-target request?
2. **Why?** Purpose ended, retention expired, substantiated erasure request, offboarding, correction, or incident response?
3. **Where?** Active DBs, files, derived data, caches, logs, queues, backups, processors/subprocessors?
4. **When?** Received, due, executed, verified, snapshot/as-of, and cohort boundaries.
5. **Under what completion criteria?** No longer serving, active target removed, crypto-erasure, deletion attestation, or physical erasure within verified scope?
6. **Who confirms?** Source owner, target owner, vendor, independent verifier?
7. **What remains unknown?** Immutable backups, lower-tier subprocessors, stale receipts, missing IAM/monitoring, unknown copies.

A recommended operational definition: **the proportion of eligible deletion requests within the same cohort that have satisfied all mandatory target obligations, carry valid evidence, and recorded policy-scoped completion by the evaluation timestamp**.

No single DCR fits every organization. Publish a **versioned definition** (metric contract) alongside supporting metrics so incomplete targets are never masked.

## 2. Why counting `DELETE API` calls is wrong

Consider how a single profile deletion request flows:

```text
Client requests delete
  -> API returns 202 Accepted
  -> DB row marked tombstone
  -> Object current version gets delete marker
  -> Search index removal queued
  -> AI/RAG vectors still serving
  -> Kafka DLQ retains old event
  -> External OCR processor has file + temporary logs
  -> Backup snapshot remains under finite retention
```

Counting only `2xx responses` lets a dashboard report 100% even while data stays in search results, retries, or vendor systems. Counting only `DELETE FROM table` ignores MVCC/WAL, replicas, object versions, and historical copies. **DCR units must bind to request obligations and target-specific verification**, not a single command.

### Never equate “cannot see” with “deleted”

When lacking inspection rights over backups/vendor storage, use **UNKNOWN/PENDING** with an owner and attestation method or expiry tracking. Never auto-pass merely because records cannot be queried.

## 3. Unit of count: request, subject, asset, target, or copy?

| Unit | Appropriate for | Common pitfall |
| --- | --- | --- |
| **Deletion request** | End-to-end DCR per business obligation | One request spans many targets |
| **Subject** | Measuring fulfillment of data subject rights | One subject has multiple requests/purposes |
| **Asset/record** | Measuring data asset lifecycle | One asset has versions/replicas |
| **Target** | Per-system/recipient completion level | Easy targets mask hard targets |
| **Copy/version** | Object versions, caches, backups, indexes | Lacks complete identity/copy inventory |
| **Deletion operation/job** | Engineering, retry throughput | Retries are not new requests |
| **Processor acknowledgment** | External recipient follow-up | ACK does not verify actual targets |
| **Case/incident** | Governance coordination | One case can span multiple requests |
| **Subject-right outcome** | Compliance review under legal terms | Not all requests require deletion |

Example: One request has 8 targets, 7 verified and 1 pending. The **per-target rate** is \(7/8=87.5\%\), yet **end-to-end request completion = 0/1** when policy requires all 8. If the last target is a validly retained backup, an **active-data completion** metric might read 1/1 under approved scope while **all-copies-erased** still cannot be claimed.

## 4. Separating deletion decisions from deletion execution

A request may conclude cleanly in workflow terms **without deleting data** if:

- The requester lacks authority or identity verification failed.
- Subject, record, or exact purpose cannot be identified.
- The request duplicates an identical scope already processed.
- A valid retention obligation or legal hold restricts immediate deletion.
- The data is no longer processed by the organization / no target copy exists, verified.
- An alternate refusal/fulfillment basis was evaluated by privacy/legal under applicable law.
- The request covers only one category/purpose, not all records of that person.
- The request asks for **correction/restriction** rather than deletion.

**Request outcome does not always mean data deletion success.** If measuring data subject response duties, use a separate metric such as **DSR outcome resolution rate**; never feed `DENIED_VALIDLY` into a “data deleted” numerator.

### Separate policy records

```text
Request adjudication:
  RECEIVED → VERIFIED → ELIGIBILITY_DECIDED

Eligible deletion:
  ELIGIBLE → TARGETED → DISPATCHED → VERIFYING → COMPLETE_WITH_SCOPE

Legitimate hold/exception:
  HOLD_REVIEW → RESTRICTED_PENDING_EXPIRY
  or DECISION_NOT_TO_DELETE_WITH_BASIS

Request response:
  RESPONDED/COMMUNICATED (separate)
```

Both tracks can run concurrently with distinct statutory/policy clocks.

## 5. Metric contracts must be locked down before computing

A metric contract should include:

- `metric_id`, version, owner/approver.
- Business question and unit (distinct `requestRef`).
- Cohort selection rule, deadline/maturity semantics.
- Eligible denominator predicate and exclusion/exception policy.
- Scope of mandatory targets, snapshot/copy classifications, processor/subprocessor rules.
- Decision/evidence definition of `VERIFIED_COMPLETE`.
- Semantics for partial, pending, failed, unknown, and hold states.
- Retry/idempotency and dedup keys.
- Created/received/eligible/due/completed/verified timestamps.
- Permitted evidence sources and freshness.
- Metadata refs for source assets, subjects/tenants, purposes, retention, and holds.
- Policy version bindings over time windows.
- Data source coverage, expected system inventory, and reconciliation rules.
- Aggregation windows/timezone/as-of cutoffs.
- Correction/reopen/backfill procedures.
- SLOs, alert thresholds, and owner escalations.
- Data minimization/PII protection for the metrics themselves.
- Reporting caveats and **unobserved targets**.

### Short illustrative definition

```text
Metric: deletion_completion_rate_due_cohort_v1
Unit: unique eligible deletion request
Population: requests with due_at in reporting month
Clock: due_at determined by approved applicable policy
Numerator: verified completed by due_at for all required targets
Denominator: all eligible requests due within month, including overdue
Hold: separate, excluded only if documented policy suspends eligibility
Unknown: remains in denominator as incomplete
Version: current metric contract v1, history immutable
```

This models **on-time verified completion rate**; an overall completion metric has different time semantics—never give them the same name and compare blindly.

## 6. Cohorts: stabilizing the denominator by request group

A cohort can select by:

1. **Received cohort:** requests received in a week/month.
2. **Eligibility-decided cohort:** requests determined eligible in the period.
3. **Due-date cohort:** requests with `due_at` inside the period.
4. **Matured cohort:** requests old enough against SLA to evaluate.
5. **Incident/offboarding cohort:** requests tied to a specific deletion program.
6. **Target cohort:** targets falling due in the period, distinct from request-level cohorts.

### Why use a due-date cohort for on-time rates?

Using all requests received today in the denominator includes mostly un-matured items, yielding an artificially low percentage. Using only finished requests yields ~100% and hides backlogs. **Due-date cohorts** compare obligations maturing due within the same window cleanly.

One request may carry multiple target due dates; end-to-end request deadlines must come from policy/law/contract rather than taking `max(target deadlines)` automatically when an earlier obligation governs.

## 7. Eligible vs excluded conditions must stay separate

| Decision state | In eligible deletion denominator? | Notes |
| --- | --- | --- |
| `ELIGIBLE` | Yes, per cohort | Must delete within scope |
| `ELIGIBLE_OVERDUE` | Yes | Never drop because overdue |
| `PENDING_EXECUTION` | Yes once eligible | Not yet complete |
| `PARTIALLY_VERIFIED` | Yes | Not complete at request level |
| `VERIFICATION_UNKNOWN` | Yes if eligible | Remains incomplete |
| `IDENTITY_NOT_VERIFIED` | Undecided | Track intake/adjudication separately |
| `DUPLICATE_SAME_OBLIGATION` | Does not mint a new request | Link to canonical request |
| `LEGITIMATE_HOLD` | Depends on policy/legal clock; separate bucket | Never say data erased |
| `VALIDLY_DENIED` | Excluded from deletion rate | Still track response handling |
| `OUT_OF_SCOPE` | Excluded if evidence/decision valid | Never auto-mark success |
| `NOT_FOUND_WITH_EVIDENCE` | Separate decision | Requires source/scope proof; do not count “bytes deleted” |
| `UNCLASSIFIED_REQUEST` | Not yet in primary rate | Report queue/age separately |

**Exclusions are the easiest place to “game” metrics.** Any excluded request requires a `reasonCode`, decision authority, version/date, and separate volume reporting. Never hide incomplete requests by re-labeling them as exceptions.

## 8. Formula: request-level completion rate

Let \(C\) be a cohort of deletion requests **determined eligible** under contract, \(T\) be the snapshot time, and \(V(r,T)\) hold true when request \(r\) satisfies **all mandatory completion criteria** in scope with valid evidence no later than \(T\).

\[
\operatorname{DCR}_{\mathrm{verified}}(C,T)
=
\frac{\sum_{r\in C}\mathbf{1}[V(r,T)]}
{|C|}.
\]

For the cohort of requests **due during the month**:

\[
\operatorname{DCR}_{\mathrm{on\mbox{-}time}}(C)
=
\frac{\sum_{r\in C}\mathbf{1}[V(r,t_r^{\mathrm{due}})]}
{|C|}.
\]

### Interpretation

- Verified DCR at \(T\): among the selected cohort, how many requests are verified complete **as of T**, including late completions.
- On-time DCR: how many requests completed **no later than `due_at`** under policy.
- A late completion raises overall eventual completion without altering historical **on-time outcomes**, unless `due_at` was modified under authorized rules.
- Per-target DCR uses \(Q\) as the set of valid target obligations with verified targets in the numerator; it serves a **different unit and purpose**.
- Never divide by 0 and report 100%; when the cohort is empty, report `N/A / NO_ELIGIBLE_REQUESTS`.

### Report numbers alongside coverage

A 95% DCR can mislead if only 50% of processors are mapped. Report **target inventory completeness, verified method coverage, and unresolved recipients** alongside the rate.

## 9. All-target completion vs active-data completion

For a given request, categorize target groups explicitly:

- `ACTIVE_SERVING_TARGETS`: current DB rows, active object versions, search/indexes, caches, API-visible content.
- `DOWNSTREAM_ACTIVE`: analytics, event consumers, derived OCR/RAG/AI artifacts.
- `EXTERNAL_PROCESSORS`: vendors, partners, subprocessors under approved data flows.
- `LOGS_AND_DIAGNOSTICS`: restricted logs and historical traces under retention/exceptions.
- `BACKUP_AND_DR`: snapshots, immutable backups, disaster recovery replicas.
- `RETRY_AND_REPLAY`: queues, DLQs, CDC/outbox, and delayed jobs.
- `TEST_AND_EXPORT`: dev/test/BI/manual exports/copies.
- `EVIDENCE_HOLD`: legitimately preserved forensic/audit materials.

**Active-serving suppression rate** may reach 100% once every API/search/cache read path blocks access, while **request-level deletion completion** across all required targets remains incomplete. Policy may also treat a backup incapable of selective deletion as **controlled pending expiry** with restricted serving, finite retention, and restore gates: closing a **policy-scoped target** when permitted by legal/privacy/owners, yet **never calling it physical deletion completed on the backup**.

### Name metrics unmistakably

- `active_data_deletion_verified_rate`
- `all_required_targets_completion_rate`
- `backup_expiry_reconciliation_rate`
- `processor_ack_completion_rate`
- `verified_physical_erasure_rate` (only with real supporting evidence)
- `deletion_request_on_time_rate`

Never name them all `deletion_completion_rate` and let each team interpret it differently.

## 10. What qualifies as a mandatory target?

A deletion obligation target must carry at minimum:

- Authorized `requestRef` / `sourceAssetRef` / `subjectScopeRef` / `tenantRef`.
- `targetRef` and `copyType`.
- `processor/service/account/region` if external.
- `operation` (`DELETE`/`RESTRICT`/`RETURN`/`CRYPTO_ERASE`/`EXPIRE`/`QUARANTINE`).
- `policyRef` / `purposeRef` / `holdRef`.
- `requiredForScope` and exact completion criteria.
- `ownerRef` / `nextAction` / `dueAt`.
- `sourceRevision`/tombstone sequence.
- Separate `executionState` and `verificationState`.
- `evidenceMethod`, `evidenceRef`, `verifiedAt`.
- `visibilityLimitations`/`retentionExpiry` where applicable.
- `copyDiscoveryProvenance` showing where the target originated.

**A target lacking an ID must not be treated as nonexistent.** When lineage indicates “vendor backups may exist” without a concrete target ID, create an **`UNKNOWN_TARGET_SCOPE`** with an owner and keep it open.

## 11. State sequence: request, execution, and verification

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> IDENTITY_AND_SCOPE_CHECK
  IDENTITY_AND_SCOPE_CHECK --> REJECTED_WITH_BASIS: Invalid or out of scope
  IDENTITY_AND_SCOPE_CHECK --> HOLD_REVIEW: Obligation conflict
  HOLD_REVIEW --> RESTRICTED_ON_HOLD: Legitimate hold
  HOLD_REVIEW --> ELIGIBLE: Hold not applicable
  IDENTITY_AND_SCOPE_CHECK --> ELIGIBLE
  ELIGIBLE --> TARGET_DISCOVERY
  TARGET_DISCOVERY --> DISPATCHED
  DISPATCHED --> ACKNOWLEDGED
  ACKNOWLEDGED --> EXECUTION_IN_PROGRESS
  EXECUTION_IN_PROGRESS --> VERIFYING
  VERIFYING --> VERIFIED_COMPLETE: Required target criteria met
  VERIFYING --> PARTIAL: Some targets pending or unknown
  PARTIAL --> DISPATCHED: Retry or reconcile
  VERIFYING --> FAILED: Verified failure
  FAILED --> DISPATCHED: Remediation
  VERIFIED_COMPLETE --> REOPENED: Stale replay or newly discovered copy
  REOPENED --> TARGET_DISCOVERY
  RESTRICTED_ON_HOLD --> ELIGIBLE: Hold released
  REJECTED_WITH_BASIS --> [*]
  VERIFIED_COMPLETE --> [*]
```

**This diagram illustrates primary states**, not one universal legal workflow. Notices/responses, retention/holds, and audits may run concurrently. Reopening after completion requires **versioned correction/reconciliation**, never overwriting history to erase a prior PASS.

### State-to-metric mapping

| State | Counts in completion numerator? | Action |
| --- | --- | --- |
| `RECEIVED` | No | Verify scope/identity |
| `ELIGIBLE` | No | Resolve mandatory targets |
| `DISPATCHED` | No | Track delivery/retries |
| `ACKNOWLEDGED` | No | Check processing semantics |
| `VERIFYING` | No | Verify all required targets |
| `PARTIAL` | No | Assign owners for unfinished targets |
| `FAILED` | No | Retry/escalate |
| `VERIFIED_COMPLETE` | Yes, if evidence/scope still valid | Record completion timestamp |
| `REOPENED` | No in current snapshot if completion invalidated | Preserve prior history |
| `RESTRICTED_ON_HOLD` | Not counted as deleted | Separate hold policy bucket |
| `REJECTED_WITH_BASIS` | No | Track resolution separately |

## 12. HTTP ACKs, processor attestations, and verification

| Event/evidence | What it proves | What it does NOT prove |
| --- | --- | --- |
| `POST /delete 202` | Request accepted per API contract | Everything deleted |
| Queue message delivered | Worker received message | Worker succeeded |
| Job status `SUCCESS` | Operation succeeded per service | Target absent on all read paths |
| DB row not found | Query/source scope sees no row | WAL/backups/other versions gone |
| Object delete marker | Current read semantics changed | Old object versions purged |
| Cache invalidate requested | Invalidation command sent | Edge caches synchronized |
| Search reindex completed | Index job ran | All shards/query paths clear |
| Vendor `ACK_RECEIVED` | Vendor received request | Vendor/subprocessor completed |
| Vendor completion attestation | Vendor confirms scoped target | Direct physical check in internal backups |
| Cryptographic erasure evidence | Key destroyed per method/scope | Independent plaintext copies vanished |
| Verified read denial | Tested serving path blocked | Historical copies physically erased |
| Backup expiry evidence | Snapshot past retention on checked target | All other backups gone |

**Evidence is selected per target and approved assurance level.** Organizations may accept contractual processor attestations to satisfy a scoped obligation; record **source, conditions, and limits** without “upgrading” them to direct physical verification.

## 13. Data maps and copy lineage govern completeness

```mermaid
flowchart TD
  R["Deletion request / subject asset scope"] --> DEC["Authorization, purpose and hold decision"]
  DEC --> SRC["Source DB / object versions"]
  SRC --> A["Active API, cache and search"]
  SRC --> B["Outbox / CDC / queues / DLQ"]
  SRC --> C["BI, exports, analytics features"]
  SRC --> D["OCR / AI / RAG / vector index"]
  SRC --> E["Logs, traces, support tickets"]
  SRC --> F["External processor and subprocessors"]
  SRC --> G["Backup, replica and DR snapshots"]
  SRC --> H["Dev/test and temporary copies"]
  A --> VER["Target verification and evidence"]
  B --> VER
  C --> VER
  D --> VER
  E --> VER
  F --> VER
  G --> VER
  H --> VER
  VER --> RATE["Cohort completion and unknown coverage"]
```

Every edge should carry **processing activity, purpose, category/classification, source revision, recipient, and retention**. Absence of a mapped edge does not guarantee no copy exists; shadow SaaS, manual exports, and internal vendor backups leave blind spots. Always pair completion rates with **copy inventory coverage**.

## 14. Legal holds, retention, and exceptions

A deletion request may cover data partially retained under valid obligations. Evaluate:

- Hold source/ref, authority, and exact applicable assets/records.
- Exact fields/categories held—do not freeze the entire profile by default.
- Rationale, valid start/end/review dates.
- Access permissions during holds and purpose limits.
- Allowed only in forensic/compliance storage vs ordinary serving/business processing?
- Statutory log/financial retention obligations (where applicable).
- Immutable backup expiry and restore restrictions.
- Retry/deletion workflow once holds release.
- Requester communication per regulation/contract.
- Denominator exclusion **only when explicitly defined in the metric contract**.

### Two distinct reporting views

1. **Strict deletion completion:** hold retains data → undeleted, not counted complete; track the hold cohort separately.
2. **Obligation disposition rate:** requests with valid “restricted-on-hold” decisions count as a **resolved outcome**, yet this is not a data-erased rate.

Never collapse `RESTRICTED_ON_HOLD` into `VERIFIED_DELETED` to polish KPIs.

## 15. Backups, immutable snapshots, and restores

Backups often do not support immediate selective deletion. An approved approach may combine:

- Finite backup retention/expiry and strict access controls.
- Controlled backup keys and encryption.
- Blocking ordinary restores/uses outside disaster recovery.
- **Restore gates** enforcing current deletion ledgers, classification, retention, and holds prior to serving.
- Reconciliation of old snapshots, replicas, and object versions.
- Incident/DSR evidence detailing copy scope, reviews, and expiry timestamps.
- Distinct criteria separating **active serving suppressed** from **backup physical expiry**.

### Never say “all bytes erased” while backups remain

```text
Request DEL-104:
  active_database: VERIFIED_DELETED
  object_current: VERIFIED_READ_DENIED
  search_index: VERIFIED_NO_RESULT
  processor_active: ATTESTED_DELETED
  backup_immutable: CONTROLLED_PENDING_EXPIRY

Possible policy-scoped result:
  active-data-complete = true
  backup-physical-erasure = false
  all-copies-erased = false
  overall policy-completion = depends on approved contract
```

**“Depends on policy” does not mean arbitrary.** It demands an approved contract, legal/retention basis, restricted access, restore guards, expiry dates, and evidence. If policy mandates immediate physical expiry, the request stays incomplete.

## 16. Reintroduction and “deleted then reappeared”

Data can resurface via:

- Delayed CDC events carrying stale records.
- Queue retries or dead-letter replays.
- Backup restores into production.
- Cache warmups from stale snapshots.
- Search/analytics reindexing from un-updated sources.
- Processor replays or inbound webhooks returning data.
- Offboarding exports re-imported inadvertently.
- Old client sync conflicts.
- Missing dedup/idempotency in delete jobs.
- Catalogs/inventories failing to track source revisions.

### Protective invariant

**Newer delete tombstones/source revisions must beat older events.** For example:

```text
Revision 11: CREATE DOC-104
Revision 12: DELETE DOC-104
Replay of revision 11 after 12:
  expected = DO_NOT_RESURRECT
  log = STALE_EVENT_REJECTED
  deletion status = remains subject to target verification
```

If data reappears after reporting completion, log **REOPENED / REGRESSION** and adjust current metrics; preserve previously reported completion history and correction rationale rather than quietly erasing evidence.

## 17. Request count does not equal subjects or copies

One data subject may submit three requests for the same record. One request may delete 50 assets; one backup holds millions of records; one vendor retains multiple derived artifacts.

### Distinct counts

- `requests_received`: all inbound request messages.
- `canonical_requests`: deduplicated obligations.
- `eligible_requests_due`: due-date cohort denominator.
- `requests_verified_complete`: scoped numerator.
- `targets_total_required`: target obligation count.
- `targets_verified`: targets meeting evidence rules.
- `subject_scope_count`: individual count under a dedicated methodology.
- `assets_deleted`: asset count, potentially many per request.
- `copies_known_remaining`: tracked residual copies.
- `unknown_target_reach`: visibility gaps.

**Never multiply requests by targets to estimate subjects**, nor divide target successes by request counts.

## 18. Timing: received, due, executed, verified, and closed

Illustrative timeline:

```text
T0 = request received
T1 = identity/scope validated
T2 = eligibility and hold decision
T3 = deletion workflow dispatched
T4 = active DB operation executed
T5 = vendor deletion request ACK received
T6 = search/index/processor target verification
T7 = all required target criteria verified (per scope)
T8 = response/notice sent, if required
T9 = backup expiry/reconciliation event, if applicable
T10 = case administrative closure and future review
```

The **completion timestamp** used in the numerator must be **T7 (all criteria met)** under contract, not T3/T4/T5. **Response timeliness** carries its own obligation; never assume T8 equals T7. For controlled backup pending expiry, T9 may occur after scoped active completion or before strict full completion depending on obligations.

### Clocks to record

- `received_at`: receipt timestamp.
- `eligible_at`: eligibility determination.
- `due_at`: policy/statutory/contractual deadline.
- `dispatched_at`.
- `last_target_execution_at`.
- `verified_complete_at`.
- `response_sent_at`.
- `reopened_at` and `reverified_at`.
- `hold_started_at`, `hold_ended_at`.
- `last_evidence_refresh_at`.

Every timestamp requires timezone, source, and provenance. Never default database row update times into legal/contract deadlines.

## 19. On-time rate differs from overall completion rate

Consider a cohort of **10 eligible requests due during the month**:

- 6 requests verified complete **before or at `due_at`**.
- 2 requests verified complete **after `due_at`**, prior to report snapshot.
- 1 request still pending.
- 1 request with unknown target verification.

Then:

\[
\operatorname{OnTimeDCR} = \frac{6}{10} = 60\%.
\]

\[
\operatorname{VerifiedDCR}_{\mathrm{as\ of\ snapshot}} =
\frac{6+2}{10} = 80\%.
\]

**Both figures are accurate**, yet they answer different questions. Reporting “80% met SLA on time” is wrong; reporting “60% completed” without noting snapshot cutoff and late completions misleads.

### Report alongside

- `late_verified_requests = 2`.
- `pending_requests = 1`.
- `unknown_verification_requests = 1`.
- `cohort_size = 10`.
- `on_time_completed = 6`.
- `verified_as_of_snapshot = 8`.
- `late_completion_minutes/hours` per rule.
- `scope/target_count` and data coverage.

If one pending request actually finished earlier with delayed telemetry, issue a **provenanced audit correction** rather than fabricating timestamps or shifting deadlines arbitrarily.

## 20. SLAs, deadlines, and changing eligibility

Deadlines originate from:

- Applicable privacy/data-subject-right statutory timelines.
- Internal retention/deletion service policies.
- Processor/contractual deletion clauses.
- Incident containment/remediation mandates.
- Offboarding or migration plans.
- Backup retention/immutable expiry schedules.
- Classification/purpose-specific rules.

**There is no universal deletion deadline for all data, jurisdictions, and services.** Contracts must cite `deadline_policy_ref` and approved clock/cutoff rules.

### Pausing clocks is a governed decision

Valid holds may pause or alter deletion obligations under policy/law. Systems must never automatically:

- Pause clocks merely because workers are backed up.
- Shift `due_at` when a deadline approaches.
- Exclude requests because vendors reply slowly.
- Apply `LEGAL_HOLD` without legal basis/authority.
- Cite immutable backups to keep serving active data freely.
- Treat long default retention as overriding valid deletion requests.

Preserve **original due date, revised due date, reason, authority, effective timestamp, and audit trail**. On-time reporting may separate **original-deadline SLA views** from **legally adjusted-deadline views** so operational delays never hide.

## 21. Rolling target states up to request-level outcomes

A request's targets might look like:

| Target | Operation | Verification | Required? |
| --- | --- | --- | --- |
| Primary database | Executed | Verified absent at authoritative read paths | Yes |
| Object storage current | Delete marker | Current read denial verified; versions separate | Yes |
| Search index | Remove job complete | Negative query across relevant shards | Yes |
| Cache/CDN | Invalidate requested | One edge still serving | Yes |
| Kafka DLQ | Tombstone emitted | Old replay still possible | Yes |
| Processor active storage | API 202 accepted | Vendor completion ACK pending | Yes |
| Processor subprocessor | Unknown | No attestation | Yes or unknown obligation |
| Backup immutable | Controlled until expiry | Restore gate tested, expiry pending | Scope-dependent |
| Audit evidence | Restricted held | Retention/hold review | Policy obligation |

### Aggregation rules

An **end-to-end verified** request is complete only if:

1. Eligibility and required targets are established via authoritative inventory/lineage.
2. Every mandatory target holds final outcomes meeting policy contract, with zero PENDING/FAILED/UNKNOWN.
3. Evidence satisfies target type/method/freshness/identity/version rules.
4. No active serving/replay path violates policy.
5. Exceptions/holds are reviewed separately rather than marked generically “deleted”.
6. Completion is confirmed by authority with preserved event history.
7. Subsequent copy discoveries trigger reconciliation/reopen semantics.

If target completeness is uncertain, assign `COPY_SCOPE_UNKNOWN` and **withhold verified completion** under strict metrics.

## 22. Metric hierarchy: avoid one KPI masking multiple layers

Suggested metric tree:

```text
Deletion Lifecycle Metrics
  ├── Intake/eligibility
  │   ├── requests_received_total
  │   ├── canonical_requests_total
  │   ├── eligibility_review_pending
  │   ├── valid_hold_requests
  │   └── validly_denied_or_out_of_scope
  ├── Execution
  │   ├── targets_dispatched
  │   ├── target_operations_executed
  │   ├── target_operation_failures
  │   └── retry_and_dlq_backlog
  ├── Verification
  │   ├── targets_verified_with_scope
  │   ├── processor_ack_pending
  │   ├── backup_expiry_pending
  │   ├── unknown_copy_targets
  │   └── verification_coverage
  ├── Outcomes
  │   ├── request_verified_completion_rate
  │   ├── request_on_time_completion_rate
  │   ├── active_serving_suppression_rate
  │   ├── all_copies_erased_verified_rate
  │   └── reopened_after_completion_rate
  └── Operational
      ├── p50/p95 time_to_verified_complete
      ├── request_age_backlog
      ├── overdue_by_owner
      ├── stale_evidence_count
      ├── targets_not_in_inventory
      └── notification_or_response_pending
```

Metrics carry **different units and denominators**. High per-target completion never proves high request completion if every request has one unresolved backup/processor target.

## 23. Data sources feeding denominators and numerators

| Source | Facts provided | Limitation |
| --- | --- | --- |
| DSR/request intake | Canonical requests, received time, identity status | Does not verify target data |
| Policy/legal registry | Eligibility, purpose, retention, hold, deadline | Does not prove execution |
| Data asset catalog | Source asset/category, owner/classification | May miss shadow copies |
| Data flow/copy lineage | Downstream target mappings | May lag/miss vendor internals |
| Orchestrator/outbox | Commands dispatched, retries | ACK does not verify target |
| DB audit/change feed | Tombstones/source revisions | WAL/backups remain unpurged |
| Object/version inventory | Generations, delete markers, retention | CDN edges and replicas differ |
| Search/cache checks | Negative serving probes | Covers only tested queries/edges |
| Broker/DLQ monitoring | Replay/retention states | Hidden retry queues |
| Processor APIs/contracts | Receipts/completion attestations | External visibility limits |
| Backup/DR platform | Snapshot expiries, restore constraints | Selective deletes often unsupported |
| Incident/forensic records | Exposures, holds, corrections | Strictly restricted access |
| Verification service | Methods/results/timestamps/evidence | Coverage and trust critical |
| Metrics warehouse | Cohorts, snapshots, trends | Can lag, duplicate, go stale |

**Never use a job-status table as the sole source of truth for verified completion.** Target-layer evidence and policy-decision provenance are mandatory.

## 24. PostgreSQL: metadata schema for requests, targets, and evidence

The schema below is illustrative; production requires access controls, versioned relations, immutable auditing, and lifecycle management.

```sql
CREATE TABLE deletion_requests (
    request_ref          TEXT PRIMARY KEY,
    canonical_request_ref TEXT NOT NULL,
    tenant_scope_ref     TEXT NOT NULL,
    subject_scope_ref    TEXT NOT NULL,
    request_type         TEXT NOT NULL,
    eligibility_state    TEXT NOT NULL,
    policy_ref           TEXT NOT NULL,
    deadline_policy_ref  TEXT,
    original_due_at      TIMESTAMPTZ,
    effective_due_at     TIMESTAMPTZ,
    received_at          TIMESTAMPTZ NOT NULL,
    eligible_at          TIMESTAMPTZ,
    hold_decision_ref    TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE deletion_target_obligations (
    request_ref          TEXT NOT NULL
        REFERENCES deletion_requests(request_ref),
    target_ref           TEXT NOT NULL,
    source_asset_ref     TEXT NOT NULL,
    source_revision_ref  TEXT NOT NULL,
    processor_ref        TEXT,
    copy_type            TEXT NOT NULL,
    operation_required   TEXT NOT NULL,
    required_for_scope   BOOLEAN NOT NULL,
    completion_rule_ref  TEXT NOT NULL,
    target_owner_ref     TEXT NOT NULL,
    target_state         TEXT NOT NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY(request_ref, target_ref)
);

CREATE TABLE deletion_target_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    request_ref         TEXT NOT NULL,
    target_ref          TEXT NOT NULL,
    evidence_method     TEXT NOT NULL,
    evidence_state      TEXT NOT NULL,
    source_ref          TEXT NOT NULL,
    verified_by_ref     TEXT NOT NULL,
    verified_at         TIMESTAMPTZ NOT NULL,
    policy_version      INTEGER NOT NULL CHECK(policy_version >= 1),
    FOREIGN KEY(request_ref, target_ref)
      REFERENCES deletion_target_obligations(request_ref, target_ref)
);

CREATE TABLE deletion_request_completion_events (
    completion_event_ref TEXT PRIMARY KEY,
    request_ref          TEXT NOT NULL
        REFERENCES deletion_requests(request_ref),
    event_state          TEXT NOT NULL,
    effective_at         TIMESTAMPTZ NOT NULL,
    recorded_at          TIMESTAMPTZ NOT NULL,
    decision_ref         TEXT NOT NULL,
    metric_contract_ref  TEXT NOT NULL,
    evidence_bundle_ref  TEXT NOT NULL
);

CREATE TABLE deletion_request_hold_history (
    hold_event_ref       TEXT PRIMARY KEY,
    request_ref          TEXT NOT NULL
        REFERENCES deletion_requests(request_ref),
    hold_decision_ref    TEXT NOT NULL,
    event_type           TEXT NOT NULL,
    effective_at         TIMESTAMPTZ NOT NULL,
    recorded_at          TIMESTAMPTZ NOT NULL,
    authority_ref        TEXT NOT NULL
);
```

### Design limitations

- `canonical_request_ref` requires an authoritative dedup registry and cannot prevent duplicates alone.
- Completion events are intended **append-only**; DB permissions/triggers must enforce this.
- Hold history must bind to legal/contract decisions rather than arbitrary worker updates.
- Target identity/version/tenant/processor/copy lineage must be protected.
- `required_for_scope` must never be client-modifiable.
- Mutable `target_state` loses history; retain event logs/versions.
- Foreign keys do not guarantee complete target discovery.
- One target can accumulate multiple evidence rows over time; select authoritative latest.
- Enforce data retention/access guards on the metric tables themselves.
- Add partitioning, indexes, latency controls, and audit integrity at scale.

## 25. SQL: computing on-time rates from authoritative completion facts

Assume a derived effective-facts table built from validated events, identity, policy, and evidence:

```sql
CREATE TABLE deletion_request_effective_facts (
    canonical_request_ref TEXT PRIMARY KEY,
    metric_contract_ref   TEXT NOT NULL,
    eligibility_state     TEXT NOT NULL,
    cohort_due_at         TIMESTAMPTZ,
    verified_complete_at  TIMESTAMPTZ,
    required_targets_complete BOOLEAN NOT NULL,
    completion_evidence_ref TEXT,
    facts_as_of           TIMESTAMPTZ NOT NULL
);
```

Querying a **November 2026 due-date cohort** at a post-period report snapshot over properly reconstructed eligible facts:

```sql
WITH cohort AS (
    SELECT
        canonical_request_ref,
        cohort_due_at,
        verified_complete_at,
        required_targets_complete
    FROM deletion_request_effective_facts
    WHERE metric_contract_ref = 'DELETION-DUE-COHORT-V1'
      AND eligibility_state = 'ELIGIBLE'
      AND cohort_due_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
      AND cohort_due_at <  TIMESTAMPTZ '2026-12-01T00:00:00Z'
      AND facts_as_of <= TIMESTAMPTZ '2026-12-05T00:00:00Z'
)
SELECT
    COUNT(*) AS eligible_due_requests,
    COUNT(*) FILTER (
        WHERE required_targets_complete
          AND verified_complete_at IS NOT NULL
    ) AS verified_by_report_snapshot,
    COUNT(*) FILTER (
        WHERE required_targets_complete
          AND verified_complete_at <= cohort_due_at
    ) AS verified_on_time
FROM cohort;
```

### Query correctness caveats

1. Filtering `facts_as_of <= cutoff` on a mutable current table **cannot reconstruct exact as-of snapshots** if later updates overwrite rows; production requires **temporal facts/history** or immutable snapshots.
2. `required_targets_complete` is trustworthy only when set by **authorized verification workflows**, never `job_status`.
3. `verified_complete_at` requires provenance rather than arbitrary backdated timestamps.
4. Held requests follow **reviewed cohort policy** for eligibility; never drop them retroactively.
5. This query does not measure DSR response timeliness; use a separate metric.
6. Newly received requests not yet due are excluded; track intake/backlogs separately.
7. Missing target rows never imply completion; validate copy inventory coverage upstream.
8. Divide both on-time and verified-as-of counts by `eligible_due_requests`, returning `N/A` on zero.
9. `completion_evidence_ref` validity/freshness must be checked by the upstream ETL.
10. Data subject scoping still demands tenant-level authorization and restricted access.

### Why avoid `COUNT(*) WHERE status='DELETED'`?

A request can transition `VERIFIED_COMPLETE → REOPENED` upon discovering a stale RAG copy. Reading mutable current status destroys on-time history and masks corrections. Derive DCR from **versioned decisions**, preserving snapshot history and logging reopens/corrections separately.

## 26. Python: calculating canonical request metrics

This pure Python function computes **on-time DCR** and **verified-by-snapshot DCR** over pre-verified metadata without I/O or guessing legal eligibility.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

@dataclass(frozen=True)
class DeletionFact:
    canonical_ref: str
    eligible: bool
    due_at: datetime | None
    verified_complete_at: datetime | None
    required_targets_complete: bool
    reopened_at: datetime | None = None

@dataclass(frozen=True)
class DcrResult:
    eligible_due: int
    verified_by_snapshot: int
    verified_on_time: int
    pending_or_unknown: int
    eventual_rate: float | None
    on_time_rate: float | None

def calculate_dcr(
    facts: Iterable[DeletionFact],
    cohort_start: datetime,
    cohort_end: datetime,
    snapshot_at: datetime
) -> DcrResult:
    for dt in (cohort_start, cohort_end, snapshot_at):
        if dt.tzinfo is None:
            raise ValueError("TIMEZONE_REQUIRED")
    if not cohort_start < cohort_end <= snapshot_at:
        raise ValueError("INVALID_COHORT_WINDOW")

    selected: dict[str, DeletionFact] = {}
    for fact in facts:
        if not fact.eligible or fact.due_at is None:
            continue
        if not cohort_start <= fact.due_at < cohort_end:
            continue
        if fact.canonical_ref in selected:
            raise ValueError("DUPLICATE_CANONICAL_FACT")
        selected[fact.canonical_ref] = fact

    n = len(selected)
    verified = 0
    on_time = 0
    for fact in selected.values():
        done_at = fact.verified_complete_at
        if done_at is None or done_at > snapshot_at:
            continue
        if not fact.required_targets_complete:
            continue
        # This simple model treats a reopening before the snapshot
        # as invalidating current verified completion.
        if (fact.reopened_at is not None
                and fact.reopened_at <= snapshot_at):
            continue
        verified += 1
        if done_at <= fact.due_at:
            on_time += 1

    return DcrResult(
        eligible_due=n,
        verified_by_snapshot=verified,
        verified_on_time=on_time,
        pending_or_unknown=n - verified,
        eventual_rate=(verified / n if n else None),
        on_time_rate=(on_time / n if n else None)
    )

utc = timezone.utc
start = datetime(2026, 11, 1, tzinfo=utc)
end = datetime(2026, 12, 1, tzinfo=utc)
cutoff = datetime(2026, 12, 5, tzinfo=utc)
due = datetime(2026, 11, 20, tzinfo=utc)
early = datetime(2026, 11, 19, tzinfo=utc)
late = datetime(2026, 11, 21, tzinfo=utc)

fixtures = [
    DeletionFact("DEL-A", True, due, early, True),
    DeletionFact("DEL-B", True, due, late, True),
    DeletionFact("DEL-C", True, due, None, False),
    DeletionFact("DEL-D", False, due, None, False)
]
result = calculate_dcr(fixtures, start, end, cutoff)
assert result.eligible_due == 3
assert result.verified_by_snapshot == 2
assert result.verified_on_time == 1
assert result.eventual_rate == 2 / 3
assert result.on_time_rate == 1 / 3
```

### Critical limitations

- Input `eligible` must come from a **decision authority** under contract; caller-supplied `True` alone is untrusted.
- A `reopened_at` after snapshot does not affect historical snapshots; this sample omits full re-verification history and **is insufficient for arbitrary historical backfills**.
- Requests reopened and re-verified require versioned completion episodes, not single booleans/timestamps.
- `pending_or_unknown` merges both states here for brevity; production dashboards must separate them.
- Target inventory completeness and evidence validity are assumed upstream; callers must pass **trusted effective facts**.
- Legal hold pauses are absent here and must be handled during cohort selection.
- Timezone-aware Python comparison still requires upstream time/source provenance.
- Never use this sample directly for deletion authority or final compliance assertions.
- Never convert zero denominators to 100%; return `None / N/A`.

## 27. Python unit tests for cohorts, deadlines, and deduplication

Continuing from the definitions above:

```python
def fact(ref, done=None, eligible=True, complete=True,
         due_at=due, reopened=None):
    return DeletionFact(ref, eligible, due_at, done, complete, reopened)

def test_late_completion_counts_eventual_not_on_time():
    data = [fact("DEL-TEST-1", late)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.verified_by_snapshot == 1
    assert result.verified_on_time == 0

def test_pending_target_keeps_request_in_denominator():
    data = [fact("DEL-TEST-2", early, complete=False)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.eligible_due == 1
    assert result.verified_by_snapshot == 0

def test_unresolved_request_does_not_disappear():
    data = [fact("DEL-TEST-3", done=None)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.eligible_due == 1
    assert result.pending_or_unknown == 1

def test_hold_not_automatically_counted_deleted():
    data = [fact("HOLD-TEST-4", eligible=False, done=None)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.eligible_due == 0
    assert result.eventual_rate is None

def test_duplicate_canonical_request_is_rejected():
    data = [
        fact("DEL-TEST-5", early),
        fact("DEL-TEST-5", early)
    ]
    try:
        calculate_dcr(data, start, end, cutoff)
    except ValueError as err:
        assert str(err) == "DUPLICATE_CANONICAL_FACT"
    else:
        raise AssertionError("Expected duplicate to be rejected")

def test_reopened_before_snapshot_is_not_current_verified():
    data = [fact("DEL-TEST-6", early, reopened=late)]
    result = calculate_dcr(data, start, end, cutoff)
    assert result.verified_by_snapshot == 0

for test in (
    test_late_completion_counts_eventual_not_on_time,
    test_pending_target_keeps_request_in_denominator,
    test_unresolved_request_does_not_disappear,
    test_hold_not_automatically_counted_deleted,
    test_duplicate_canonical_request_is_rejected,
    test_reopened_before_snapshot_is_not_current_verified
):
    test()
```

### Lessons from these tests

- Late job completions must never inflate **on-time rates**.
- One incomplete mandatory target withholds completion.
- Pending/unknown eligible requests **remain in the denominator**.
- Holds drop out **only when eligibility definitions permit and decisions are verified**; tests do not establish legal basis.
- Duplicates sharing `canonicalRef` must resolve at intake/ETL without inflating numerator or denominator.
- Reopens reduce current verified counts while history keeps audit corrections.

Never read production records to run these tests; use synthetic facts.

## 28. JSON Schema for deletion target verification events

A metadata-only payload supporting event validation:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DeletionTargetVerificationV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "eventRef",
    "requestRef",
    "targetRef",
    "sourceRevisionRef",
    "operationState",
    "verificationState",
    "policyRef",
    "observedAt"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "maxLength": 100},
    "requestRef": {"type": "string", "maxLength": 100},
    "targetRef": {"type": "string", "maxLength": 100},
    "sourceRevisionRef": {"type": "string", "maxLength": 100},
    "operationState": {
      "enum": [
        "REQUESTED", "DISPATCHED", "ACK_RECEIVED",
        "EXECUTED", "FAILED", "RETRYING",
        "CONTROLLED_PENDING_EXPIRY"
      ]
    },
    "verificationState": {
      "enum": [
        "PENDING", "VERIFIED_WITH_SCOPE", "ATTESTED_WITH_SCOPE",
        "FAILED", "UNKNOWN", "NOT_APPLICABLE_WITH_EVIDENCE"
      ]
    },
    "copyType": {"type": "string", "maxLength": 80},
    "processorRef": {"type": "string", "maxLength": 100},
    "policyRef": {"type": "string", "maxLength": 100},
    "evidenceMethodRef": {"type": "string", "maxLength": 100},
    "evidenceRef": {"type": "string", "maxLength": 100},
    "observedAt": {"type": "string", "format": "date-time"},
    "verifiedAt": {"type": "string", "format": "date-time"},
    "scopeLimitationsRef": {"type": "string", "maxLength": 100}
  }
}
```

### What JSON Schema checks vs misses

- Validates structure, enums, and required fields if validation runs.
- Does not prove vendor attestations are authentic or signed validly.
- Does not verify `VERIFIED_WITH_SCOPE` used an approved method.
- Does not establish `sourceRevision` obsolescence or active tombstones.
- Does not verify actor authority to alter verification states.
- Does not check target completeness or legal holds.
- Does not verify `verifiedAt` accuracy (clients could spoof timestamps).
- Does not conditionally enforce `evidenceRef` when verified; add rules in production.
- `format: date-time` validation varies by validator.
- Omitting raw payloads lowers exposure, yet refs remain sensitive.
- All inbound events require **authentication, authorization, idempotency, and provenance validation** prior to aggregation.

## 29. Proposed YAML metric policy

This example is a **reviewable specification**, not a self-enforcing engine:

```yaml
deletion_completion_metric:
  metric_id: DELETION-DUE-COHORT-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-lifecycle-metrics-owner

  definition:
    unit: DISTINCT_CANONICAL_DELETION_REQUEST
    primary_measure: VERIFIED_ON_TIME_REQUEST_COMPLETION
    secondary_measure: VERIFIED_BY_SNAPSHOT_REQUEST_COMPLETION
    cohort_rule: ELIGIBLE_REQUEST_DUE_DURING_REPORTING_PERIOD
    time_zone: UTC
    denominator_zero: NOT_APPLICABLE
    pending_and_unknown_in_eligible_denominator: true
    approved_hold_eligibility_policy_ref: HOLD-ELIGIBILITY-V1
    duplicate_request_dedup_required: true
    external_request_outcome_not_equivalent_to_deletion: true

  completion:
    policy_required_target_manifest: required
    active_data_and_derived_targets: required
    external_processors_and_subprocessors: required_or_unknown
    backups_and_immutable_copies: policy_scoped_reconciliation
    per_target_evidence: required
    ACK_not_equivalent_to_verification: true
    physical_erasure_claim_requires_specific_evidence: true
    request_verified_only_when_all_mandatory_criteria_pass: true
    unobserved_copy_targets: NOT_AUTO_COMPLETE
    reintroduced_data_reopens_verification: true

  lineage:
    source_asset_and_revision: required
    tenant_and_subject_scope: required
    processing_purpose_ref: required
    classification_category_refs: required
    copy_targets_and_recipients: required
    source_tombstone_and_replay_gate: required

  evidence:
    allowed_methods_ref: DELETION-VERIFICATION-METHODS-V1
    provider_contract_scope: required_where_applicable
    timestamps_with_sources: required
    method_and_target_freshness: required
    raw_PII_in_metrics: prohibited
    audit_version_history: required

  data_quality:
    compare_source_inventory_to_target_manifest: required
    report_missing_or_unverifiable_targets: required
    preserve_late_events_and_reopened_state: required
    cohort_snapshots_immutable_or_versioned: required
    report_hold_denied_not_found_separately: true
    report_coverage_and_unknowns: true

  operations:
    owner_and_next_action_for_pending: required
    SLA_policy_ref: RISK-OWNED-DELETION-SLO
    notify_on_overdue_and_missing_evidence: true
    negative_and_restore_regression_tests: required
    synthetic_canary_tests: required
    processor_ack_age_alert: required

  governance:
    approval_ref: null
    reviewer_roles:
      - data-lifecycle-owner
      - privacy-and-legal
      - security-operations
      - service-owner
```

Explanation:

- `state: DRAFT_FOR_REVIEW` and `approval_ref: null`: **not yet approved**.
- `required_or_unknown` never means “optional”; track **UNKNOWN, owner, and next action**.
- `policy_scoped_reconciliation` does not silently waive backups across all metrics; disclose scope/expiry/holds.
- `SLA_policy_ref` points to approved deadline/clock policies rather than hardcoding universal limits.
- `external_request_outcome_not_equivalent_to_deletion` prevents counting denials/duplicates as completed deletions.

## 30. YAML manifest for a synthetic request

```yaml
deletion_request_manifest:
  schema_version: 1
  request_ref: DEL-TEST-104
  canonical_request_ref: DEL-TEST-104
  tenant_scope_ref: TENANT-TEST-A
  source_asset_ref: DOC-TEST-104
  source_revision_ref: REV-12-DELETED
  subject_scope_ref: SUBJECT-TEST-104
  purpose_ref: CASE_VERIFICATION
  classification_ref: RESTRICTED_IDENTITY
  policy_ref: DELETION-SCOPE-V3

  eligibility:
    state: ELIGIBLE
    decision_ref: DECISION-ELIGIBLE-TEST-104
    hold_check_ref: HOLD-CHECK-TEST-104
    due_at: "2026-12-01T00:00:00Z"

  required_targets:
    - target_ref: active_database
      operation_state: EXECUTED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: DB-READBACK-TEST-104
    - target_ref: object_all_relevant_versions
      operation_state: EXECUTED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: OBJECT-VERSIONS-TEST-104
    - target_ref: search_and_rag
      operation_state: EXECUTED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: SEARCH-TEST-104
    - target_ref: kafka_retry_dlq
      operation_state: DISPATCHED
      verification_state: PENDING
      evidence_ref: null
    - target_ref: processor_active_file
      operation_state: ACK_RECEIVED
      verification_state: UNKNOWN
      evidence_ref: VENDOR-RECEIPT-TEST-104

  conditional_copy_targets:
    - target_ref: immutable_backup
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: PENDING
      expiry_policy_ref: BACKUP-EXPIRY-TEST-V1
      restore_gate_ref: RESTORE-GATE-TEST-104

  outcome:
    active_serving_suppression: PENDING
    all_mandatory_targets_complete: false
    physical_all_copies_erased: false
    deletion_completion_rate_numerator: 0
    owner_role: data-lifecycle-owner
    next_action_ref: RETRY-DLQ-AND-PROCESSOR-VERIFY
```

**These are synthetic educational values**, not real request proof. Specifically, a `vendor receipt` does not upgrade the target to `VERIFIED_WITH_SCOPE`; while DLQ and processor remain unfinished, the request numerator stays 0 despite the first three targets passing.

## 31. Processors, subprocessors, and deletion SLAs

Once data transfers to a third party, distinguish:

1. **Processor notice sent**: request transmitted per channel/contract.
2. **Request received/accepted**: processor confirms receipt.
3. **Processor completed declared scope**: processor asserts specified targets are handled.
4. **Subprocessor cascade**: downstream recipients and their statuses.
5. **Vendor backups/logs**: retention schedules and selective erasure support.
6. **Contractual attestation**: wording, target, timestamp, and scope.
7. **Customer-side verification**: what the organization directly observes.
8. **Limitations**: areas lacking inspection rights, legal holds, backup expiry.
9. **Post-deletion prevention**: routing/retries/replays cannot recreate data.
10. **Offboarding**: credential revocation and deletion/return evidence.

### Separate metrics

```text
processor_request_ack_rate
  = acknowledged processor deletion tasks / tasks sent

processor_declared_completion_rate
  = processor tasks reported complete / tasks eligible

processor_verified_scope_rate
  = processor targets meeting accepted evidence criteria /
    processor targets required for metric scope
```

These three rates differ. Never use `processor_request_ack_rate` to claim “100% of vendor data is erased”.

### Avoid imposing a single universal processor deadline

Deadlines depend on contracts, service types, purposes, regulations, and storage architectures. A vendor portal saying “job complete in 30 days” may omit backups/subprocessors. Record **product/tier/account/contract version** at request time.

## 32. Logs, auditing, and retention of deletion evidence itself

Deleting operational data does not mean **erasing all proof that deletion was requested and executed**. Equally, evidence should not persist forever without purpose.

### What to retain

- Opaque `requestRef`, `sourceAssetRef`, `targetRef`, and `sourceRevision`.
- Policy/eligibility/hold decision refs.
- Operation/verification states and reasons.
- Verification timestamp, actor/service identity, `evidenceMethod`.
- Processor attestation refs and scope limitations.
- Case owner, due date, and next action.
- Aggregate counts and metric versions.

### Keep out of general metrics

- Raw records/document images, addresses, emails, phone numbers.
- Access tokens, signed URLs/cookies.
- Full OCR text, prompts, SQL bind parameters.
- Incident forensic dumps.
- Arbitrary serialized entities/debug messages.
- Sensitive backup keys or vendor credentials.

### Caution with pseudonymization

Hashed subject IDs remain linkable over small inputs or shared salts. Use managed opaque refs with separate access-controlled lookups and purpose-bound retention. Metric warehouses do not need to identify deleted individuals to compute numerators/denominators.

## 33. Target verification methods and reliability

| Target | Example method | Limitation |
| --- | --- | --- |
| Database active | Authorized readback + tombstone/revision check | WAL/MVCC/backups outside scope |
| Object storage | Version-aware inventory/list+get denial | Replication/CDN/external downloads |
| Cache/CDN | Expiry/invalidation + scoped negative reads | Edge/location coverage |
| Search index | Negative queries + shard/alias checks | Snapshots/rebuilds/retries |
| Kafka/DLQ | Topic retention/replay guard + tombstone checks | Consumer local copies |
| Analytics export | Asset copy inventory + access/expiry checks | Manually downloaded files |
| AI/RAG embeddings | Source lineage/index removal + retrieval tests | Provider eval/log/model artifacts |
| Processor active | Authenticated completion attestation + available checks | Internal provider visibility |
| Subprocessor | Cascaded evidence/contractual attestation | Lower-tier unknowns |
| Backup immutable | Expiry/restore gate/restricted-use evidence | Physical erasure pending |
| Crypto-erasure | Key-destruction evidence + isolation assumptions | Other plaintext/key backups |
| Dev/test | Sanitized synthetic environment + copy purge verification | Shadow copies/backups |

### Assurance is heterogeneous

A `readback not found` does not prove every storage block was overwritten. A vendor `attested` event is not direct disk inspection. A `key destroyed` claim depends on architectural isolation: any independent plaintext or alternate-key copies must be accounted for. Document **scope, method, signer, confidence, and caveats**.

## 34. Coverage and unverified targets

A high DCR may stem from an incomplete target manifest. Track quality metrics:

- `request_discovery_coverage`: are requests ingested from every channel?
- `canonical_dedup_accuracy`: are duplicates mapped accurately?
- `eligible_cohort_coverage`: are eligibility determinations complete?
- `mandatory_target_manifest_coverage`: are all paths/recipients mapped?
- `processor_subprocessor_coverage`: is the downstream cascade complete?
- `backup_snapshot_coverage`: are versions/regions/retention accounted for?
- `verification_method_coverage`: do targets hold real evidence?
- `unknown_target_count`: targets lacking inspection sources.
- `stale_evidence_count`: outdated evidence inapplicable to current state.
- `unregistered_copy_target_count`: copies discovered post-calculation.
- `reopen_after_complete_count`: instances where data resurfaced.
- `metric_snapshot_revision_count`: corrections/backfills.

### Illustrative interpretation

Cohort DCR = **100% (6/6 eligible requests)** while tracking only 3 of 5 downstream processors and omitting backup inventories. That shows **100% within currently inspected scope**, **not 100% all copies deleted**. Under strict target-coverage contracts, withhold completion confirmation or flag the metric invalid/incomplete until gaps close.

### Distortion from missing data

If ETL drops target rows on a given day, **never let requests auto-complete just because a JOIN returned 0 targets**. Enforce **no validated target manifest → no verified request completion**.

## 35. Data freshness, event time, and backfills

An event can arrive late:

```text
09:00  Request DEL-A becomes eligible
09:20  DB deletion executes
09:45  Processor confirms deletion effective at 09:40
10:10  Verification service receives processor event
10:20  Warehouse ingests fact
11:00  Dashboard recomputes metric
```

If `verified_at` reflects evidence time under compliant rules, report **observed_at vs effective_at vs recorded_at**, explain which governs on-time evaluation, and state retroactive correction rules. Never let vendors backdate timestamps to evade SLAs.

### Ingestion invariants

- Stable event IDs/idempotency keys; retries never mint new requests.
- State transitions validated by trusted workflows.
- Source revisions/tombstone sequences reject stale events.
- Late events never delete audit history.
- Metric snapshots remain immutable/versioned; corrections carry reasons.
- Every completion/evidence timestamp records source and timezone.
- Deadline adjustments require authority and historical views.
- Unknown/missing sources and ETL failures remain surfaced.
- Reopened events update current completion per scope.
- Never mix cumulative event counts with cohort outcome rates.

### Temporal correctness

Joining `latest_current_state` filtered by a past reporting month can **reconstruct history wrongly**. Maintain effective-dated facts/decision histories and freeze snapshots with watermarks/cutoffs.

## 36. Dashboards: completion numbers paired with backlog

Minimum operational dashboard panels:

| Panel | Unit | Read alongside |
| --- | --- | --- |
| `on_time_verified_completion_rate` | % canonical requests | Due cohort, numerator/denominator |
| `verified_completion_as_of_snapshot` | % canonical requests | Snapshot cutoff and policy scope |
| `eligible_requests_due` | Requests | Cohort basis, exclusions/holds |
| `late_verified_count` | Requests | Verified past deadline |
| `pending_request_count` | Requests | Age/owner/next action |
| `unknown_verification_count` | Requests | Evidence/source gaps |
| `partial_completion_count` | Requests | Missing mandatory targets |
| `hold_and_valid_denial_count` | Requests | Kept distinct from “deleted” |
| `active_serving_suppression_rate` | % targets/requests | Not equal to all-copies erased |
| `processor_target_attestation_coverage` | % processor targets | Evidence methods/contracts |
| `backup_pending_expiry_count` | Targets/copies | Expiry/restricted restore |
| `verified_target_completion_rate` | % mandatory targets | Does not replace request DCR |
| `reopened_after_completion` | Requests/episodes | Regressions, late discoveries |
| `p50_p95_time_to_verify` | Duration | Completed-only population bias |
| `overdue_by_priority_and_owner` | Counts | Sensitivity/risk tiers |
| `manifest_coverage` | % requests/assets | Unknown copy targets |
| `evidence_freshness_gap` | Counts | Last checked timestamp |
| `dedup_or_cohort_corrections` | Events | Metric version/source errors |
| `notification_response_pending` | Requests | Separate legal/customer ops |
| `backup_restore_regression_findings` | Cases | Current ledger gate checks |

### Sample reporting statement

> The **eligible November due-date cohort** contains 10 requests. By the Dec 5 snapshot, 7 requests met policy-scoped verification criteria; 4 of those finished on time. Three lack complete evidence, and 1 valid hold request is reported separately rather than included under “deleted”.

This statement is far more honest than a single **“Deletion success 70%”** tile obscuring deadlines, holds, and target coverage.

## 37. Alerting and SLOs: prioritize risk over pretty numbers

Trigger alerts when:

- Eligible requests approach or pass `due_at`.
- `UNKNOWN` targets lack owners or exceed triage thresholds.
- Processor ACK arrives without completion evidence.
- Backup expiry/restore gates remain unreconciled.
- A target hits `FAILED` after multiple retries or builds DLQ backlogs.
- A request is marked `VERIFIED_COMPLETE` despite missing mandatory targets.
- Legal holds lack decision authority or pass review dates.
- RESTRICTED data continues active serving post-deletion instruction.
- Stale object versions/caches/search indexes serve tombstoned records.
- Reclassification/retention updates invalidate request target maps.
- Vendor changes/subprocessors expand data flow boundaries.
- Metric ETL loses sources or drops rows.
- DCR jumps suspiciously right after exclusions rise.
- Reopens/corrections rise following a backup restore.
- Copying production data into dev/test creates unmanifested copies.
- Incident containment demands immediate revocation without waiting for cohort reports.

### Separate response vs deletion SLOs

**Time to respond to a request** and **time until every backup physically expires** can follow distinct obligations. Bind SLAs to exact activities, copies, purposes, and contracts rather than hardcoding a blanket “delete within 30 days” across all data.

### Avoid perverse incentives

Rewarding teams purely for exceeding 99% DCR encourages:

- Marking ACKs as verified.
- Excluding hard cases via exceptions.
- Auto-closing Unknowns.
- Skipping downstream vendor copy discovery.
- Extending due dates post-deadline.
- Stripping overdue requests from cohorts.

Monitor **quality/coverage, exclusion rationales, pending ages, and reopens** so KPIs never incentivize concealment.

## 38. Prioritize by classification, not request age alone

Sensitive data deletion failures may demand immediate containment:

| Situation | Investigation priority | Notes |
| --- | --- | --- |
| Live credential remains in logs post-delete | High; needs secret containment | Delete + revoke without waiting for batches |
| Identity image remains on public CDN | High; security incident review | Ties to public exposure count |
| Contact inside email/SMS processor | Per sensitivity, purpose, contract | Processor ACK is not deletion |
| Synthetic temporary test file | Per test/security policy | Not automatically a personal data breach |
| RAG embedding from restricted source | Needs lineage/serving checks | Not automatically “anonymous” |
| Validly retained immutable backup | Access controls, restore/expiry | Track physical pending separately |
| Log evidence under legal hold | Restrict, review authority | Never delete in breach of preservation |
| Unlinkable aggregated metrics | Review semantics/re-identification | Do not delete unconditionally |

**Classification alone does not determine deletion eligibility.** Eligibility depends on purpose, retention, rights, and contracts; classification guides protection, priority, and verification rigor. A `RESTRICTED` asset under legal hold must not be purged improperly; conversely, an `INTERNAL` asset past its purpose may still require deletion.

## 39. Fault injection for the deletion pipeline

Never stop at happy-path unit tests. Inject faults known to corrupt DCR:

| Fault | Expected behavior |
| --- | --- |
| Duplicate queue event | Single canonical obligation, idempotent |
| Worker timeout after DB delete | Retry-safe, no false completion |
| DB transaction rollback | No spurious completion event |
| Object delete marker leaving old versions | Separate target states tracked |
| Search reindex returns 200 while query finds doc | Verification FAIL/PENDING |
| Redis cache unavailable | UNKNOWN/retry, never auto-verified |
| CDN edge in one region serves stale copy | Mandatory path remains open if in scope |
| Kafka DLQ replay recreates record | Reopened/reconcile |
| Vendor API returns 202 then stays silent | `ACK_PENDING`/UNKNOWN |
| Vendor response mismatches contract/account | Reject mismatched evidence |
| Subprocessor added post-manifest | Re-discover, update mandatory targets |
| Backup restore uses pre-tombstone snapshot | Restore gate denies serving |
| Legal hold arrives mid-workflow | Re-evaluate eligibility/permissions |
| Legal hold released | Requeue eligible deletion with audit |
| Timestamp missing timezone | Reject/fix at source, never guess |
| Policy upgrade expands target set | Version-aware re-evaluation |
| Metric job ingests half of targets | Coverage gap, no false completion |
| Completion event arrives before execution event | Causal check / out-of-order queue |
| Late verification arrives post-snapshot | Audited correction / time semantics |
| Unauthorized reviewer sets VERIFIED | Authorization denied |
| Client pushes `due_at` into future | Reject mass assignment |
| Processor receipt lacks `requestRef` | Reconcile/UNKNOWN |
| Evidence vault loses read access | UNKNOWN evidence, not deleted |
| Retry writes payload into temp log | Incident/remediation |
| Test pipeline pulls production PII | Reject; enforce synthetic data |

### Testing mindset

A pipeline only “succeeds” when it **reaches the right target data states**, **spawns zero new unauthorized copies**, and **reports accurate metrics** across fault and edge branches.

## 40. Comprehensive test matrix for Deletion completion rate

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| DCR-001 | Request received, unverified | Not in numerator |
| DCR-002 | API 202 Accepted | Not in numerator |
| DCR-003 | Operation job SUCCESS, target unverified | Not in numerator |
| DCR-004 | Verified 4/5 mandatory targets | Request incomplete |
| DCR-005 | 5/5 mandatory targets verified | Complete if scope/evidence valid |
| DCR-006 | One target UNKNOWN | Incomplete |
| DCR-007 | One target FAILED | Incomplete and escalate |
| DCR-008 | Zero target rows due to inventory error | No auto-complete |
| DCR-009 | Duplicate identical request | Canonical dedup, no denominator inflation |
| DCR-010 | Two independent requests for same subject | Per distinct obligations |
| DCR-011 | Request received today, due next month | Excluded from this month's due cohort |
| DCR-012 | Eligible overdue request | Retained in denominator |
| DCR-013 | Late verified completion | Eventual yes, on-time no |
| DCR-014 | Zero eligible cohort | DCR N/A, not 100% |
| DCR-015 | Validly denied request | Response metric, not deletion numerator |
| DCR-016 | Valid legal hold, eligibility paused | Separate hold cohort per policy |
| DCR-017 | Worker self-assigns legal hold | Reject unauthorized transition |
| DCR-018 | Hold expired/released | Resume review/workflow |
| DCR-019 | Unapproved backdated due date | Preserve original; review |
| DCR-020 | Differing legal/contractual deadlines | Rule-specific clock, no global constant |
| DCR-021 | Primary DB row absent | DB-scoped evidence only |
| DCR-022 | MVCC/WAL retains old pages | Do not claim physical erasure |
| DCR-023 | Object current delete marker | Version-aware checks pending |
| DCR-024 | Object v2 still readable | Required target unresolved |
| DCR-025 | CDN invalidation requested | Not verified |
| DCR-026 | CDN verified denied across tested edges | Scope-specific pass |
| DCR-027 | Search index still returns chunk | Incomplete if mandatory |
| DCR-028 | RAG vector from deleted source still retrieves | Reclassification/deletion failure |
| DCR-029 | Analytics export cached externally | Copy target pending |
| DCR-030 | Old event lingers in Kafka DLQ | Replay prevention needed |
| DCR-031 | CDC v11 arrives post-tombstone v12 | No resurrection |
| DCR-032 | Duplicate deletion event | Idempotent target handling |
| DCR-033 | Processor accepts request via 202 | Accepted only |
| DCR-034 | Processor `ACK_COMPLETE` without scope | Verification/evidence review |
| DCR-035 | Processor attestation covers exact active target | Accepted within defined assurance |
| DCR-036 | Subprocessor absent from manifest | Inventory coverage fail |
| DCR-037 | Vendor backups unknown | Separate pending/unknown |
| DCR-038 | Immutable backup controlled pending expiry | Not physical erasure |
| DCR-039 | Restored backup predates deletion ledger | Block serving |
| DCR-040 | Restored record reappears post-completion | Reopen/correct metric |
| DCR-041 | Forensic evidence under authorized hold | Restrict and review, never auto-delete |
| DCR-042 | Production data copied to QA for tests | Security finding/copy cleanup |
| DCR-043 | Metrics log raw emails/identities | No-raw data governance failure |
| DCR-044 | User email hash used as metric label | Linkability assessment |
| DCR-045 | Same processor target in two systems | Scope-aware dedup, avoid blind collapse |
| DCR-046 | Vendor reply for wrong tenant | Reject evidence |
| DCR-047 | Target evidence expired | Reverify/review |
| DCR-048 | Verification timestamp post-deadline | Not on-time |
| DCR-049 | Event ingested late though source timely | Apply approved correction clock semantics |
| DCR-050 | Mutable current state overwrites historical snapshot | Temporal correctness failure |
| DCR-051 | Scanner loses IAM privileges | UNKNOWN/coverage gap, not zero backlog |
| DCR-052 | Unregistered archive uncovered | Scope remediation/reopen |
| DCR-053 | Partial target success 90%, request 70% | Report units separately |
| DCR-054 | Completion report filters only successful jobs | Denominator selection bias |
| DCR-055 | Request CLOSED while notification pending | Separate DSR response metric |
| DCR-056 | Tenant scope shifted mid-request | Reauthorize/re-evaluate targets |
| DCR-057 | Policy update raises classification | Review impact on restrictions/copies |
| DCR-058 | Source asset absent from catalog | Verify zero data/copies, no blind pass |
| DCR-059 | Processor contract expires mid-execution | Escalate/reconcile access & obligations |
| DCR-060 | SLA raised retroactively to hide lateness | History & authority check fail |
| DCR-061 | Synthetic canary absent only in primary DB | Insufficient all-target evidence |
| DCR-062 | Synthetic canary absent across approved test sinks | Scoped verification only |
| DCR-063 | Key destroyed while independent plaintext copy exists | All-copies claim invalid |
| DCR-064 | Canceled/unverified request quietly purged | Intake/eligibility integrity failure |
| DCR-065 | Unreviewed exception auto-closed | Exclusion governance failure |
| DCR-066 | Reopen after reported completion | Preserve history, adjust current metric |
| DCR-067 | Counting completed jobs instead of canonical requests | Unit mismatch fail |
| DCR-068 | Due-date cohort includes future un-matured requests | Cohort membership test fail |
| DCR-069 | On-time and eventual rates accidentally match | Audit timestamps/definitions |
| DCR-070 | 100% DCR with 30% copy inventory coverage | No all-copies claim |

### Selecting risk-based test coverage

Practical test suites need not exercise every Cartesian product of `data category × copy type × region × vendor × time`. Focus on **high-consequence paths**, verify core invariants (no resurrection, no false completion, no unauthorized purge), expose coverage gaps, and prioritize negative tests around commonly confused states like ACKs, backups, and holds.

## 41. Synthetic canaries: testing deletion without real people's data

Create synthetic assets:

```json
{
  "requestRef": "DEL-CANARY-TEST-104",
  "subjectRef": "SUBJECT-SYNTHETIC-104",
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-SYNTH-104",
  "sourceRevision": 11,
  "classificationRef": "RESTRICTED_TEST",
  "marker": "SYNTHETIC_DELETION_CANARY_3N8",
  "fakeContact": "deletion-canary@example.test",
  "fakeSecret": "FAKE_DELETION_SECRET_3N8",
  "environment": "ISOLATED_SYNTHETIC_TEST"
}
```

### Test flow

```text
GIVEN a synthetic document at source revision 11
 AND derived copies in approved test DB, cache, search and queue
WHEN a valid deletion request is accepted
THEN the request is ELIGIBLE but not yet VERIFIED_COMPLETE

GIVEN a delete command was accepted by a test worker
WHEN database operation completes but cache still serves document
THEN request remains PARTIAL
 AND active-data completion is not claimed

GIVEN the source has tombstone revision 12
WHEN old revision 11 CDC event is replayed from synthetic queue
THEN service denies resurrection and records stale-event evidence

GIVEN processor test API returns HTTP 202
WHEN no processor completion evidence exists
THEN processor target verification remains PENDING

GIVEN all mandatory test targets pass approved verification
WHEN authoritative completion decision is recorded
THEN request counts once in verified numerator
 AND the evidence references exact target/method/time

GIVEN a synthetic backup is restored in quarantine
WHEN restore ledger indicates deleted source revision 12
THEN the old source cannot be served
 AND restore evidence shows policy/current classification applied

GIVEN a new synthetic derived copy is discovered after completion
WHEN copy obligation is confirmed required
THEN case moves REOPENED/RECONCILING
 AND current DCR and copy coverage are updated without deleting history
```

### Limitations to document

- Canaries probe only observable sinks; they never prove real vendor backups were wiped.
- Exact-marker searches can miss encoded/hashed/derived copies.
- Synthetic paths may be simpler than production; state the coverage boundary.
- Keep raw production data and live secrets out of testing.
- Isolate backup restore tests in quarantine without opening public APIs.
- Invoke external processors solely via authorized test accounts/contracts/flows.
- Purge synthetic test copies post-test per policy, including logs/DLQs.

## 42. Testing metric integrity under incomplete observations

Suppose the pipeline receives 9 out of 10 expected target receipts; operators cannot compute **9/9 = 100%** and proclaim “all deletions finished”.

### Principles

- **Expected target population** derives from approved inventories/lineage, never “whichever targets returned receipts”.
- Distinguish `DISCOVERED`, `EXPECTED`, `REQUIRED`, `NOT_APPLICABLE_WITH_BASIS`.
- Log missing records with owners.
- Enforce source freshness and target evidence validity rules.
- Never use inner joins that drop unresolved requests.
- Set error budgets and detection SLOs for scanners/ETLs.
- Reconcile across request ledgers, copy inventories, processor registries, backup catalogs, and active APIs.
- Missing evidence is never implicit deletion.
- Missing classifications/subject scopes trigger `REVIEW/UNKNOWN`, never default safe.
- Report count adjustments whenever new targets emerge.

### SQL anti-pattern

```sql
-- WRONG: counts only targets already holding VERIFIED evidence;
-- missing target records disappear silently from the denominator.
SELECT COUNT(*)
FROM deletion_target_evidence
WHERE evidence_state = 'VERIFIED_WITH_SCOPE';
```

That query returns a **verified evidence event count**, not a deletion completion rate. Count unique eligible requests from the authoritative registry and require **NOT EXISTS unresolved mandatory target** only after **target manifest completeness is verified**; if the manifest is empty or missing, the request cannot complete.

## 43. Incident response when deletion fails to finish

An incomplete deletion becomes a security/privacy incident if data continues serving or leaking beyond its authorized purpose.

### Runbook

1. Identify request/target refs alongside classification and purpose.
2. Check whether active/public/processor read paths remain live.
3. Contain unsafe serving and uncontrolled egress using authorized controls.
4. Check source revision and delete tombstone.
5. Locate missing derived copies across search, AI/RAG, analytics, logs, and exports.
6. Check queues/DLQs/CDNs/backups, old versions, and cross-region replicas.
7. Engage processors/subprocessors per contract without putting raw PII in tickets.
8. Evaluate legal holds, retention, and forensic preservation obligations.
9. If unauthorized exposure or processing continued, escalate to privacy/legal for statutory review/notifications.
10. Re-run deletion targets and restore reconciliations idempotently.
11. Gather scoped evidence and mark `CONFIRMED`/`PENDING`/`UNKNOWN`.
12. Adjust current DCR/metrics via versioned corrections.
13. Pass positive/negative synthetic tests prior to reopening normal flows.
14. Hold post-incident review and update inventories/ownership.

**Fixing a job does not erase historical recipient copies.** Incident closure must separate current serving suppression from downstream data reconciliation.

## 44. Java/Spring Boot: verifying authorization before accepting completion events

In a Spring Boot system, a processor may send a “completed” callback. Callbacks are **inbound claims**, not authority to increment numerators directly.

```java
package example.deletionmetrics;

import java.time.OffsetDateTime;

public record TargetCompletionCallback(
    String requestRef,
    String targetRef,
    String sourceRevisionRef,
    String evidenceRef,
    OffsetDateTime reportedAt
) {}

public record VerifiedProcessorIdentity(
    String processorRef,
    String serviceAccountRef
) {}

public record CompletionReviewResult(
    String caseRef,
    String reviewState
) {}
```

Illustrative service boundary:

```java
package example.deletionmetrics;

public final class DeletionCallbackIntake {
    private final TargetRegistry targets;
    private final ProcessorAuthorizer authorizer;
    private final CompletionEvidenceStore evidenceStore;
    private final DeletionAudit audit;

    public DeletionCallbackIntake(
        TargetRegistry targets,
        ProcessorAuthorizer authorizer,
        CompletionEvidenceStore evidenceStore,
        DeletionAudit audit
    ) {
        this.targets = targets;
        this.authorizer = authorizer;
        this.evidenceStore = evidenceStore;
        this.audit = audit;
    }

    public CompletionReviewResult acceptCallback(
        VerifiedProcessorIdentity actor,
        TargetCompletionCallback callback
    ) {
        var target = targets.requireExpectedTarget(
            callback.requestRef(),
            callback.targetRef()
        );

        authorizer.requireProcessorForTarget(actor, target);
        target.requireMatchingRevision(
            callback.sourceRevisionRef()
        );

        var review = evidenceStore.recordPendingVerification(
            target,
            actor.processorRef(),
            callback.evidenceRef(),
            callback.reportedAt()
        );

        audit.recordProcessorReceipt(
            target.requestRef(),
            target.targetRef(),
            review.reviewState()
        );

        return new CompletionReviewResult(
            review.caseRef(),
            "EVIDENCE_REVIEW_REQUIRED"
        );
    }
}
```

### Limitations

These interfaces and classes are **illustrative and not standalone-compilable**. Production requires:

- Authenticated/mTLS/signed webhook identities and anti-replay protection.
- Binding `processorRef` to exact relationship/service/account scope.
- Rejecting arbitrary target IDs and cross-tenant source revisions.
- Idempotency for duplicate callbacks, late revisions, and concurrency.
- Verification of evidence integrity, provenance, content, and expiration.
- Blocking client mass assignment of `VERIFIED_COMPLETE`, `due_at`, or holds.
- Durable non-blocking queues, outbox/transaction handling.
- Restricted audit metadata containing zero raw data/credentials.
- Authorized reviewer/verification workflows with test coverage.
- Ensuring failure paths never increment the numerator.

**Receiving a callback ACK cleanly does not prove data deletion was verified.**

## 45. Postmortems and improving DCR

When rates fall short, classify root causes instead of just telling workers to run faster:

| Root cause | Actionable improvement |
| --- | --- |
| Incomplete target inventory | Discover copy paths via data maps/egress/backups |
| Slow processor ACKs | Contract contacts/cadences/alerts |
| Unclear retention/hold rules | Authorized policy decision registry |
| Object versioning | Version-aware deletion and verification |
| Queue replays resurrecting data | Tombstone/source-revision guards |
| Search/RAG index not purged | Source lineage + negative retrieval tests |
| Backup restores resurrecting data | Quarantine + current ledger gates |
| Overprivileged tokens/roles | Least privilege, expiry, offboarding |
| Metrics pipeline lost sources | Coverage/freshness/ETL alerts |
| Artificially inflated DCR | Audit denominators/exclusions/evidence |
| Overloaded review queues | Risk-based routing, staffing, bounded SLAs |
| PII inside logs | No-raw telemetry architecture |
| Production copies in dev/test | Synthetic-only QA and copy cleanup |
| Model/processor changes | Change reviews + target manifest updates |
| Premature incident closures | Per-target verification and residual tracking |

Every PIR action requires an owner, deadline, acceptance test/criterion, status, and `evidenceRef`. **Never settle for “reminded operations team”** when root causes stem from missing IAM controls, inventories, schemas, or replay guards.

## 46. Calculation exercise: simulated deletion request cohort

### Context

A platform processing identity verification, customer contacts, OCR, notifications, RAG, and analytics comprises:

- **A — Request intake:** canonicalization and identity checks.
- **B — Policy/retention/legal holds:** eligibility and due dates.
- **C — Source database and object store:** rows, versions, source revisions.
- **D — Cache/search/RAG:** derived serving copies.
- **E — Kafka/CDC/DLQ:** delayed/replayed messages.
- **F — OCR processor/subprocessor:** external files and temporary logs.
- **G — Email/SMS processor:** contact data for notifications.
- **H — Analytics warehouse:** exports and derived features.
- **I — Backup/DR:** snapshots and restore gates.
- **J — Dev/test:** synthetic fixtures only.
- **K — Evidence/verification ledger:** evidence, state versions, owners.
- **L — Metrics dashboard:** cohort and target coverage.

All refs and timestamps below **are hypothetical**, not real system data.

### Target cohort to evaluate

Select **canonical eligible deletion requests with effective due dates in November 2026 (UTC)** at a report snapshot of December 5, 2026 00:00 UTC. Valid holds in this model render requests ineligible under the contract and belong in a separate hold cohort.

| Input | Eligibility / `due_at` (UTC) | `verified_complete_at` (UTC) | Result |
| --- | --- | --- | --- |
| **R01** | Eligible, 10/11 | 09/11 | Verified on time |
| **R02** | Eligible, 11/11 | 12/11 | Verified late |
| **R03** | Eligible, 12/11 | Not yet; search still serving | Partial |
| **R04** | Eligible, 13/11 | 13/11 | Verified on time |
| **R05** | Authorized hold, 14/11 prospective | None | Separate hold; not deleted |
| **R06** | Eligible, 15/11 | Not yet; processor unknown | Unknown |
| **R07** | Duplicate of R01 | None | Deduplicated to canonical R01 |
| **R08** | Validly denied, outside scope | None | Request disposition, not deleted |
| **R09** | Eligible, 16/11 | 16/11 | Verified on time |
| **R10** | Eligible, 17/11 | 20/11 | Verified late |
| **R11** | Eligible, 18/11 | Not yet; mandatory backup pending | Partial |
| **R12** | Eligible, 19/11 | 18/11 | Verified on time |
| **R13** | Eligible, due 15/12 | Not yet due | Outside November cohort |
| **R14** | Eligible, 25/11 | 01/12 | Verified late |

Assume `verified_complete_at` records when all mandatory targets met policy criteria, not job completion. All `DD/MM` dates refer to 2026 UTC. Backup targets vary across scope policies, yet R11's backup is **designated mandatory**, so R11 remains incomplete.

### Problem 1 — Determine denominator

Eligible due cohort:

```text
R01, R02, R03, R04, R06,
R09, R10, R11, R12, R14
= 10 canonical requests.
```

Exclude R05 (approved hold satisfying exclusion criteria in this model), R07 (duplicate), R08 (valid denial), and R13 (due December). None are counted as deleted; report their counts separately.

### Problem 2 — Numerator verified as-of snapshot

Verified complete prior to snapshot:

```text
R01, R02, R04, R09, R10, R12, R14 = 7.
```

\[
\operatorname{DCR}_{\mathrm{verified,\ snapshot}}
=\frac{7}{10}=70\%.
\]

### Problem 3 — On-time numerator

Verified no later than `due_at`:

```text
R01, R04, R09, R12 = 4.
```

\[
\operatorname{DCR}_{\mathrm{on\mbox{-}time}}
=\frac{4}{10}=40\%.
\]

Three completed late: R02, R10, R14. Three remain incomplete: R03, R06, R11.

### Problem 4 — Request-level vs target-level rate

Suppose each of the 10 eligible requests carries **exactly 3 mandatory target obligations**. All 7 verified requests hold 3/3 verified targets. All 3 incomplete requests hold 2/3 verified targets.

Then:

\[
\operatorname{TargetVerifiedRate}
=\frac{7\cdot3+3\cdot2}{10\cdot3}
=\frac{27}{30}=90\%.
\]

Yet end-to-end DCR as-of snapshot **remains 70%**; never substitute `90% target success` for `70% request completion`.

### Problem 5 — Post-snapshot reopen

Suppose on Dec 6 an omitted mandatory RAG index belonging to R04 is discovered: because that target is **unverified**, at the new snapshot R04 transitions to **REOPENED/RECONCILING**. Since metric rules require that target, current verified count drops from 7 to 6:

\[
\frac{6}{10}=60\%.
\]

**This change stems from new scope/evidence**, not pretending no completion decision existed on Nov 13. Preserve the prior report version, correction reason, event timestamps, and separate original on-time view. When recomputing historical strict completeness, annotate that the earlier R04 outcome lacked full evidence rather than overwriting timestamps or deleting audit trails.

## 47. Practice workshop: designing end-to-end DCR measurement

From section 46's context, learners design:

1. Write **metric contracts** for on-time and verified-as-of DCR.
2. Design metadata tables for canonical requests and eligibility/hold decisions.
3. Draw the copy graph A→C/D/E/F/G/H/I/J.
4. Select mandatory targets for identity documents and contact data by purpose.
5. Track source classifications, `sourceRevision`, and tombstones.
6. Separate active-serving suppression from backup physical expiry.
7. Define processor ACKs vs accepted attestation methods.
8. Write SQL event schemas and due-date cohort queries.
9. Run aggregation logic over synthetic fixtures (design only; no production data).
10. Verify request-level vs per-target metrics.
11. Design hold reviews and legitimate refusal workflows.
12. Sketch dashboards presenting numerator, denominator, backlog, exclusions, and unknowns.
13. Add negative tests for duplicates, out-of-order events, and missing targets.
14. Design isolated restore-gate tests.
15. Write a runbook for RAG reintroducing old data.
16. Inspect processor subprocessor/backup coverage.
17. Design audit refs, privacy-safe metrics, and evidence access controls.
18. Draft the R04 reopen report preserving event/version semantics.
19. Define 5 alerts keyed by severity, overdue deadlines, and evidence gaps.
20. Outline a change-management/CI regression plan.

### Concise reference solutions

| Requirement | Solution |
| --- | --- |
| Unit | Canonical eligible deletion request |
| Cohort | Due during Nov 2026 UTC |
| On-time numerator | 4 |
| Denominator | 10 |
| On-time rate | 40% |
| Verified as-of numerator | 7 |
| Verified as-of rate | 70% |
| Outstanding | 3 (2 partial, 1 unknown) |
| Late completed | 3 |
| Authorized hold | 1 separate |
| Duplicate | 1 alias of R01, not a new obligation |
| Validly denied | 1 separate outcome |
| Future due | R13, separate backlog |
| Per-target rate | 27/30 = 90% under stated assumptions |
| Backups | Policy-scoped, never auto-claimed physically erased |
| Vendors | ACK ≠ complete; scope/attestation/visibility |
| R04 discovery | Reopen and preserve versioned metric history |
| Auditing | No raw PII, versioned evidence, actor and timestamps |

### Simulated report

```text
Metric: DELETION-DUE-COHORT-V1
Cohort: Eligible requests due 2026-11-01 .. 2026-11-30 UTC
Snapshot: 2026-12-05T00:00:00Z
Unit: distinct canonical deletion request
Denominator: 10

Verified complete as-of snapshot: 7 / 10 = 70%
Verified complete on-time:      4 / 10 = 40%
Late verified:                 3
Incomplete:                    3
  - PARTIAL:                 R03, R11
  - UNKNOWN:                 R06

Outside due cohort:
  - Authorized hold:         R05
  - Duplicate of R01:        R07
  - Validly denied:          R08
  - Future due:              R13

Target-level illustration:
  - 27 / 30 mandatory targets = 90% verified
  - NOT equivalent to 90% request-level completion

After newly discovered R04 RAG copy (2026-12-06):
  - current verified as-of revised snapshot = 6 / 10 = 60%
  - preserve earlier report and correction history

No claim that:
  - all backups/processor copies are physically erased
  - all subjects received responses on time
  - source/target inventory has complete coverage
```

This is a **simulated synthetic report**, not operational results from a real organization.

## 48. Pre-publication audit checklist for deletion rates

Before presenting KPIs to leadership, ask:

- Is the unit a canonical request?
- Is the cohort defined by due date or received date?
- Does the denominator retain overdue, pending, and unknown requests?
- Are duplicates deduplicated by authority?
- Do legal holds/exclusions carry reasons, owners, and approvals?
- Are validly denied requests tracked in a separate metric?
- Is completion verified per mandatory target?
- Does the target set match current data lineage?
- Are source revisions and tombstone/replay guards active?
- Are backup/immutable semantics explicitly scoped?
- Do processor/subprocessor attestations match exact products, contracts, and accounts?
- Are unknown targets or shadow SaaS/test exports surfaced?
- Do missing target rows fail verification instead of auto-passing?
- Are evidence methods, signers, and timestamps complete?
- Are timestamps normalized and deadlines approved?
- Is on-time DCR separated from eventual/late completion?
- Are versioned snapshots, backfill corrections, and reopens supported?
- Are tenant/subject permissions partitioned properly?
- Are metric warehouses/logs free of accidental raw PII?
- Do dashboards include quality and coverage panels?
- Do overdue/unknown items have assigned actions and owners?
- Are target test coverage and negative test results retained?
- Have business continuity and restore gates been tested?
- Are metric version updates annotated?
- Does the metric avoid incentivizing lowered completion standards?

If core prerequisites fail, publish explicit **limitations** or withhold full-scope compliance claims rather than presenting unverified numbers.

## 49. Common Deletion completion rate design mistakes

1. **Treating HTTP 202 as deleted**, confusing acceptance with completion.
2. **Treating job `SUCCESS` as all copies verified**, skipping target checks.
3. **Treating `DELETE FROM DB` as physical erasure**, ignoring WAL/backups.
4. **Treating object delete markers as purging all versions**, misunderstanding semantics.
5. **Treating requested cache invalidation as empty caches**, skipping edge verification.
6. **Treating finished search jobs as purged output**, omitting negative queries.
7. **Emitting Kafka tombstones without DLQ replay guards**, letting data resurrect.
8. **Letting old source revisions overwrite newer tombstones**, lacking ordering guards.
9. **Treating vendor ACK received as full processor/subprocessor erasure**, overclaiming.
10. **Letting one vendor `completed` flag cover every product tier**, mis-scoping.
11. **Leaving shadow processors uninventoried**, creating artificially high rates.
12. **Ignoring AI/RAG derived artifacts**, losing lineage.
13. **Ignoring exports/test copies**, leaving copies outside production.
14. **Ignoring logs/telemetry retention**, leaving hidden copies.
15. **Treating immutable backups as physically purged**, misrepresenting evidence.
16. **Lacking restore gates**, resurrecting deleted data.
17. **Counting a request with 7/8 targets done as complete**, breaking unit rules.
18. **Counting jobs/retries instead of canonical requests**, inflating populations.
19. **Calling per-target success rates request DCR**, flattering metrics.
20. **Including only closed requests in the denominator**, pinning rates near 100%.
21. **Excluding pending requests still mid-flight**, hiding backlogs.
22. **Conflating received vs due cohorts**, skewing time comparisons.
23. **Measuring on-time from job dispatch**, wrong milestone.
24. **Dropping original due dates**, concealing lateness.
25. **Pushing deadlines back when vendors lag**, manipulating metrics.
26. **Excluding unapproved legal holds from rates**, invalid gating.
27. **Counting valid denials as data deleted**, falsifying outcomes.
28. **Counting un-evidenced not-found checks as erased**, unwarranted optimism.
29. **Dropping unknown targets from denominators**, hiding incompleteness.
30. **Using `NOT EXISTS` over an empty target manifest**, vacuous truth.
31. **Letting missing ETL rows shrink counts**, fake improvement.
32. **Letting current mutable status overwrite history**, erasing on-time accuracy.
33. **Letting late events trigger false reopens**, confusing event vs ingest time.
34. **Backdating verification to meet deadlines**, violating integrity.
35. **Treating expired evidence as verified forever**, lacking freshness.
36. **Failing to test verification service permissions**, creating false negatives.
37. **Using real people's data for test canaries**, sparking privacy incidents.
38. **Storing emails/document IDs in metric dashboards**, creating new data lakes.
39. **Treating hashed subject IDs as anonymous**, ignoring linkability.
40. **Omitting denominators/cohorts from reports**, leaving percentages unverifiable.
41. **Omitting exclusions and holds**, hiding governance context.
42. **Omitting SLA/late counts**, hiding delays inside eventual totals.
43. **Omitting target/copy coverage**, projecting fake 100% metrics.
44. **Leaving PENDING/UNKNOWN ownerless**, stalling requests indefinitely.
45. **Omitting processor contract revisions**, mis-scoping attestations.
46. **Hardcoding one global deletion deadline**, ignoring jurisdictions/purposes.
47. **Equating restore success with privacy-safe restores**, overlooking ledgers.
48. **Failing to separate active suppression from physical erasure**, overclaiming.
49. **Lacking reopen/correction workflows**, burying regressions.
50. **Optimizing jobs/second alone**, neglecting target completeness.
51. **Writing PIRs that only “remind teams” without fixing policy/guardrails**, inviting recurrence.
52. **Treating Markdown readback as full domain QA/publication sign-off**, confusing stages.

## 50. Self-check questions

1. Can deletion completion rate be defined over distinct canonical requests?
2. Can a request with 7/8 targets verified be called 100% end-to-end complete?
3. Does HTTP 202 Accepted prove backends/processors erased every copy?
4. Can eventual completion rate and on-time completion rate differ?
5. Does a due-date cohort compare maturing obligations more clearly than an all-received snapshot?
6. Should an overdue request vanish from the denominator?
7. Does a valid legal hold automatically equal physical deletion?
8. Does a legal hold require authority, scope, and a review date?
9. Is treating a validly denied request as “deleted” accurate?
10. Can per-target success rates exceed request-level DCR?
11. Does a SQL query returning no row prove zero copies remain elsewhere?
12. Does an object delete marker always purge noncurrent versions?
13. Does a search index returning zero hits in testing prove backups are physically erased?
14. Does vendor `ACK_RECEIVED` equal target verified complete?
15. Can a processor attestation be accepted within a bounded assurance scope?
16. Can an immutable backup remain valid under retention/holds even after active data is restricted?
17. Must restores from old backups enforce current deletion ledgers/tombstones?
18. Can stale CDC replays resurrect deleted data?
19. Does a reopened case require preserved history and correction events?
20. Does a high DCR automatically prove copy inventory completeness?
21. Should missing processor evidence be marked complete simply because nothing is visible?
22. Must due dates and verified timestamps come from authoritative sources?
23. Does a request received today and due next month belong in this month's due cohort?
24. Should an empty eligible cohort report 100% deletion compliance?
25. Can logs/telemetry, AI/RAG, DLQs, and dev/test act as deletion targets?
26. Should raw production documents be used as synthetic canaries?
27. Does testing deletion solely on the primary store establish end-to-end verification?
28. Should backlogs, unknowns, holds, target coverage, and SLAs appear alongside DCR?
29. Are 40% on-time DCR and 70% eventual verified contradictory within the same cohort?
30. Does writing and reading back a Markdown lesson equal formal academic QA/publication approval?

**Answers:** Questions **1, 4, 5, 8, 10, 15–19, 22, 25, 28, and 29** are **yes**. Questions **2, 3, 6, 7, 9, 11–14, 20, 21, 23, 24, 26, 27, and 30** are **no**.

In question 13, a negative search probe is evidence **only along the tested search serving path**, never proof of physical backup erasure. In question 16, pending backups cannot be tapped freely for ordinary processing. In question 29, the two rates apply **different numerator conditions**.

## Quick glossary

| Term | Meaning in this lesson |
| --- | --- |
| **Deletion completion rate (DCR)** | Proportion of eligible request units meeting completion criteria |
| **Canonical request** | Single unique deletion obligation post-deduplication |
| **Cohort** | Set of requests selected by defined rules and time windows |
| **Due-date cohort** | Requests carrying deadlines inside the reporting period |
| **Eligible** | Qualified for deletion following valid adjudication |
| **Denominator** | Eligible canonical obligations inside the cohort |
| **Numerator** | Obligations satisfying contractual completion evidence |
| **On-time DCR** | Completion verified no later than `due_at` |
| **Verified as-of DCR** | Completion verified as of the report snapshot |
| **Target obligation** | Individual copy/path mandated for remediation |
| **Partial completion** | Subset of targets finished while request stays incomplete |
| **Processor ACK** | External receipt confirmation, not target verification |
| **Scoped attestation** | Confirmation bounded by explicit scope, method, and limits |
| **Copy inventory/lineage** | Graph spanning active, derived, backup, and recipient copies |
| **Legal hold** | Governed data preservation backed by scoped authority |
| **Controlled pending expiry** | Retained backup/copy guarded strictly until expiration |
| **Restore gate** | Enforcing current deletion/classification/hold rules prior to serving |
| **Tombstone** | Source revision deletion marker defeating replays |
| **Reopened** | Case requiring re-verification after new copies/regressions |
| **Unknown** | Missing evidence/visibility; never auto-marked PASS |
| **Metric contract** | Specification locking unit, cohort, criteria, version, and scope |
| **Evidence freshness** | Currency and validity of verification proof |
| **Late event/backfill** | Delayed telemetry requiring explicit time semantics |
| **Synthetic canary** | Fake identifiable data validating deletion paths safely |

## Key takeaways

**Deletion completion rate is not the rate of successful `DELETE` API responses.** A meaningful metric locks down **canonical requests, cohorts and cutoffs, eligibility/hold criteria, mandatory target sets, evidence methods, and scope**. Keep **all eligible due obligations** in the denominator—retaining pending, unknown, and overdue items—while reporting valid denials, duplicates, and approved holds separately; **never use exclusions to flatter KPIs**. Separate **on-time DCR** from **verified-by-snapshot DCR**, and **per-target success** from **end-to-end request completion**. Records purged from a primary DB can linger in **object versions, search/caches/CDNs, queues/DLQs/CDC, logs, AI/RAG, analytics, dev/test, processors/subprocessors, and backups**. ACKs, job successes, delete markers, and isolated readbacks do not prove all copies are physically gone. For valid backups/holds, track **controlled pending expiry and restore gates** rather than asserting all-copies-erased without proof. Protect evidence using opaque refs and minimal metadata, validate policies/versions/source revisions, handle late events and reopens without wiping history, and test with **synthetic canaries** instead of production data. Strong dashboards expose **numerators, denominators, due cohorts, late/pending/unknown counts, owners, copy coverage, processor acknowledgments, and elapsed durations**. The aim is not inflating percentages, but **proving where deletion obligations succeeded and what copies or conditions remain under governance**.
