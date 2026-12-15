# Test Retention: Testing Retention Periods and Data Handling After Purpose Expiry

A scheduling platform uses Spring Boot, PostgreSQL, Redis, Kafka, S3-compatible object storage, and a notification provider. Operations configured a **30-day retention** on a log table and observed the nightly cleanup job completing successfully. From this, the team concluded data was deleted after 30 days. Yet the gateway log held another copy; a Kafka dead-letter topic retained failed messages longer than the main topic; the BI warehouse used a separate copy; a backup restored old records; and the notification vendor retained history per its contract. Furthermore, certain records needed preservation due to an approved legal hold. The job succeeded, but **lifecycle-wide retention remained unverified**.

**Test retention** is the design and execution of evidence-backed tests verifying that data is **collected, used, stored, transferred, tiered, processing-restricted, deleted, or preserved strictly according to approved durations, triggers, purposes, classifications, and valid exceptions** across every relevant copy. Testing does not merely execute a delete function after a timer elapses. It must verify that records are **not deleted prematurely**, **not misused once purpose expires**, **scoped-disposed on schedule**, **not resurrected by replay/restore**, and **not falsely declared physically erased where verification is impossible**.

This lesson belongs to the **Testing** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module focuses on classification and minimization policies from inventory, labeling, purposes, and sharing through masking, collection limits, retention, deletion, and safeguarding logs, copies, and test datasets. Accordingly, **Test retention** approaches testing through a data lifecycle lens: **data asset → approved purpose → start trigger → retention policy → copies/sinks → disposition → evidence**.

### Learning Objectives

After completing this lesson, learners can:

- Distinguish **retention period, retention trigger, expiry, deletion request, processing restriction, legal hold, backup expiration, and physical erasure**.
- Design a retention matrix by **classification, data categories, purpose, source, recipient, region, active/inactive state, and holds**.
- Determine accurate **time zero (T0)**, clocks/timezones/DST/leap years, and inclusive/exclusive expiry boundaries.
- Test **no premature deletion** and **no over-retention**, including updated data, state transitions, and pseudonymized/derived data.
- Apply **fake Clocks, deterministic tests, property-based/boundary tests, integration tests, and controlled cleanup** with synthetic data.
- Inspect real behavior across **PostgreSQL, partitions, soft deletes/tombstones, caches, object versions, search/RAG, logs/APM, Kafka/RabbitMQ/SQS, backup/restore, and vendors**.
- Separate **logical deletion / use restriction / disposal pending / verified absent for scope** from unsupported system-wide erasure claims.
- Author **SQL, Java Spring Boot/JUnit 5, YAML/JSON contracts, pseudocode, and Mermaid diagrams**, paired with scheduling and observability.
- Design **100 test cases**, incident runbooks, case studies, KPIs, and acceptance checklists.
- Execute tests safely: never unilaterally purge production or held records, and never leak raw PII/secrets into CI logs.

> **Scope Notice:** This lesson does not prescribe 30/90/365 days as legal standards. All durations in examples are **simulated to illustrate logic**; real policies must be confirmed against purpose, classification, contracts, legal obligations, and authorized owners. Never run destructive operations on production data merely to obtain a PASS result.

## 1. Along Which Dimensions Should Retention Be Tested?

A **retention policy** answers: which data is kept, for what purpose, where, starting when, under what duration and termination condition, who has access, what exceptions/holds apply, and how it is disposed upon expiry.

### 1.1. Five Testing Axes

1. **Subject/Object:** Data fields, records, files, aggregates, logs, caches, messages, archives, backups, embeddings, or vendor copies.
2. **Basis:** Classification, approved purpose, legal/contractual obligations, recipients, and storage policy.
3. **Time:** Trigger T0, expiry time, evaluation time, processing window, cleanup cadence/latency.
4. **State:** Active, corrected, purpose-ended, retention-only, held, restricted, scheduled, deleted, verified.
5. **Evidence:** Where and with what permission verification occurred, method, versions, counts, timestamps, and uncertainty.

### 1.2. Not All Data Shares One Clock

| Data Group | Policy-Dependent Trigger | Why Not Pick Arbitrarily? |
|---|---|---|
| Booking record | Transaction closure or obligation completion | Not necessarily row creation date |
| Customer support case | Defined case-closed/last-action timestamp | Re-open may alter state, not auto-reset |
| Access log | Event creation/ingestion per policy | Ingest delay differs from event time |
| Marketing consent record | Revocation or end of approved purpose | May need bounded evidence retained |
| Export file | Job completion/delivery and approved lifetime | Source record persists independently |
| Queue message | Publish/receive/expiration per broker semantics | Retry/DLQ holds distinct copies |
| Cache entry | Write/refresh TTL or source invalidation | TTL alone does not satisfy delete/correction |
| Backup | Backup creation/retention rotation | Restore risks reviving stale data |
| Test fixture/artifact | Test run completion/teardown | CI logs/screenshots hold extra copies |
| Legal hold record | Hold start/lift and post-hold re-evaluation | Cannot purge while valid hold is active |

### 1.3. Retention Is Not Identical to "Delete After N Days"

A system may be obligated to preserve a record while halting its use in analytics/marketing earlier. In other cases, a business record reaches purpose expiry and must be deleted per policy while minimal audit evidence persists on an independent legal/accountability basis. **Tests must separate retaining data from permission to continue processing.**

## 2. Distinguishing States and Claims

| Term | Operational Definition | What Tests Must Not Infer |
|---|---|---|
| ACTIVE | Data still needed for approved purpose | Any consumer may read it |
| RETENTION_ONLY | Retained on preservation basis with restricted processing | Usable for marketing/AI |
| LEGAL_HOLD | Preserved within approved hold scope | Deletable when job sees expiry |
| EXPIRED | Policy expiry condition has arrived | Physical bytes are erased |
| PENDING_DISPOSAL | Scheduled for cleanup | Cleanup succeeded |
| USE_RESTRICTED | Consumers blocked from using data | All copies deleted |
| SOFT_DELETED | Flagged hidden from app serving | DB row, indexes, logs deleted |
| TOMBSTONED | Delete signal recorded in log/stream | Log compaction wiped all bytes |
| LOGICALLY_REMOVED | Absent from scoped API/queries | Backup/vendor also gone |
| VERIFIED_ABSENT_FOR_SCOPE | Not observed by authorized verifier/method in a specific sink | Absent everywhere else |
| RETAINED_IN_BACKUP | Copy may persist per backup lifecycle | Active processing remains allowed |
| UNKNOWN | Insufficient evidence | May arbitrarily record false/true |

### 2.1. Never Treat HTTP 404 as Proof of Erasure

An actor in tenant A unauthorized to read record B typically gets 403/404 even while B persists. Verification must use an **approved scoped verifier** or authorized lifecycle evidence, without dumping raw records into reports.

### 2.2. Preventing Premature Deletion Is as Critical as Preventing Over-Retention

A timezone bug in a job can erase evidence that must be retained ahead of deadline; a misconfigured trigger can stretch retention by a full year. Retention tests require **positive keep assertions** before deadline alongside **negative presence/use assertions** after deadline, plus hold conditions.

### 2.3. Do Not Promise Immediate Per-Record Physical Erasure Across Every Medium

Append-only brokers, immutable backups, WORM storage, snapshots, or vendor copies may not support immediate per-record deletion. Document retention/restore safeguards and contract-approved exceptions using **PENDING/UNKNOWN** statuses; never claim beyond evidence.

## 3. Data Lifecycle Model for Retention Testing

~~~mermaid
flowchart TD
    A["Data inventory + classification"] --> B["Approved purpose / recipient"]
    B --> C["Collect minimal source data"]
    C --> D["Active processing"]
    D --> E{"Purpose/retention event?"}
    E -- "No" --> D
    E -- "Correction" --> F["Update source version + downstream"]
    F --> D
    E -- "Purpose ended / expiry" --> G["Re-evaluate policy and holds"]
    G --> H{"Valid preservation obligation?"}
    H -- "Yes" --> I["Retention-only / scoped hold"]
    I --> J["Review hold expiry and restrictions"]
    J --> G
    H -- "No" --> K["Schedule safe disposal"]
    K --> L["Source + derived copy handling"]
    L --> M["Scoped verification"]
    M --> N{"Evidence complete?"}
    N -- "Yes for known sink" --> O["VERIFIED_FOR_SCOPE"]
    N -- "No" --> P["PARTIAL/UNKNOWN + owner"]
    D --> Q["Logs, cache, queue, vendor, backups"]
    Q --> L
~~~

### 3.1. Retention Lifecycles Span Multiple Copies

The source database row is only one node. Derived data appears in:
- Event outboxes, Kafka/RabbitMQ/SQS main queues, retry/DLQ queues.
- Analytics/BI systems, materialized views, aggregates, data lakes.
- Redis caches, CDNs, search indexes, RAG/vector embeddings.
- API/export files, signed downloads, email attachments.
- Logs, metrics, traces, APM/vendor incident tickets.
- Test/dev/staging fixtures, CI reports, screenshots.
- Database replicas, snapshots, backups, archives, vendor copies.

### 3.2. Retention Connects Directly to Data Minimization

Data omitted at collection never creates downstream retention obligations for copies. If BI only needs monthly aggregates, test pipelines **must not spin up raw customer snapshots in staging**. Deleting after 7 days does not fully offset prior oversharing.

### 3.3. Retention Tracks Purpose, Not Storage Class Alone

The same email may remain valid for appointment communication during an active window while being barred from marketing exports or debug logs long before the source business record expires. Test specific fields, purposes, and recipients.

## 4. Designing a Data-Retention Matrix

A solid matrix states **policy source, owner, T0, retention duration, safe disposition, preservation exceptions, copy scope, and verification**.

| Data Asset | Purpose | Illustrative T0 | Disposition per Policy | Primary Test |
|---|---|---|---|---|
| Booking source row | Business record | Verified closure | Purge/retain-only per duty | T0/version, hold, delete |
| Support note | Case resolution | Case closed | Remove/restrict derived copies | Reopen/notes reuse |
| Login audit | Security accountability | Event/ingest time per policy | Expire log/index | Clock/agent latency |
| Reminder job | Approved notification | Job ready/completed | Remove obsolete retry payload | Backlog/revoke |
| CSV export | Approved report delivery | Export creation/delivery | Delete artifact/versions | Signed URL/versions |
| Redis cache | Performance | Write/refresh | TTL/explicit invalidation | Stale correction/delete |
| RAG chunk | Approved search | Source update/version | Reindex/delete or restrict | ACL/current version |
| CI test artifact | QA evidence | Build finished | Delete under QA policy | Runner/volume/log |
| Broker backup | Recovery | Snapshot created | Rotate/expire under approved policy | Restore reappearance |
| Vendor copy | External processing | Contract-defined event | Return/delete/attestation | Per-recipient evidence |

### 4.1. Never Guess Matrix Fields

Require explicit confirmation from data owners, privacy/records/legal authorities, and vendor owners—never infer durations from topic names or database tables. If T0, duration, or hold authority is UNKNOWN, tests must record **POLICY_UNSPECIFIED / REVIEW** rather than picking 30 days for convenience.

### 4.2. Building Test Contracts from the Matrix

For each row, establish:
- Fixture with synthetic record ID and `dataClass`.
- Clock T0 and expiry instant.
- Expected state before/after expiry.
- Set of approved copies/recipients.
- Hold status and change history.
- Actual query/inspection method.
- Acceptance criterion with scope and latency bounds.

### 4.3. Derived Data Carries Distinct Retention

A monthly count aggregate may validly outlive raw PII if significant linkability/inference risk has been removed; assess risk explicitly. Never blindly copy retention windows across all derivatives.

### 4.4. Never Treat Encryption as a Retention Control

Encryption protects confidentiality, not when data may be processed or deleted. Rotating keys or swapping a KMS alias does not prove every file/replica has become inaccessible.

## 5. Time Zero (T0): When Does Counting Start?

Misidentifying T0 is a leading cause of false-passing retention tests.

### 5.1. Common Triggers

- **createdAt:** Row/event creation timestamp.
- **occurredAt:** Business event occurrence time.
- **ingestedAt:** System receipt timestamp.
- **completedAt:** Transaction/job/case closure.
- **lastRelevantActivityAt:** Last policy-valid activity.
- **consentRevokedAt:** When processing permission is withdrawn where applicable.
- **accountClosedAt:** Account lifecycle event.
- **holdReleasedAt:** Valid release timestamp triggering re-evaluation.
- **backupCreatedAt:** Snapshot/backup formation timestamp.

Never substitute **updatedAt** for **createdAt**: fixing a typo must not indefinitely reset expiry.

### 5.2. Event Time Differs from Processing Time

An event occurring at 23:59 might ingest at 00:10 the next day; which timestamp governs depends on policy. When events include client-supplied `occurredAt`, evaluate trustworthiness—never use unverified client timestamps to suppress deletion or extend permissions.

### 5.3. T0 Requires Lineage

Store trusted **source event ref/version, relevant business event, policy version, and approved time source** sufficient for verification. An inline timestamp inside a client-submitted document is not automatically authoritative.

### 5.4. Testing Event Ordering

If closure event v19 arrives late after reopen v20, the job must not apply stale-state retention to an active or held record. Test out-of-order, duplicate, and delayed events.

## 6. Time Models: Instants, Timezones, Calendar Days, and DST

### 6.1. Comparison Convention

An instant-precise expiry policy might state:

~~~text
expiresAt = triggerInstant + approvedDuration
isExpired = now >= expiresAt
isBeforeExpiry = now < expiresAt
~~~

This is an **illustrative convention**; real policies must confirm inclusive/exclusive boundaries and any grace/cleanup windows. Never assume adding calendar days equals a 24-hour duration across DST transitions.

### 6.2. Distinguishing Duration from Period

- **Duration.ofHours(24):** Exact 24 elapsed hours.
- **Period.ofDays(1):** One calendar day in the applicable timezone (23 or 25 hours across DST).
- **Adding months:** Calendar months vary in length and handle month-end clamping per library and policy rules.

Tests must mirror semantics approved by business/records authorities.

### 6.3. Vietnam Timezone and Global Systems

An application may display dates in `Asia/Ho_Chi_Minh` while storing PostgreSQL `TIMESTAMPTZ` (instants). When policy states "end of local day", convert the start/end of that local day to an **instant in the designated timezone** rather than comparing arbitrary UTC date strings.

### 6.4. DST, Leap Days, and Clock Skew

Even if one region lacks DST, integrated services or vendors may use DST timezones. Test:
- Spring-forward and fall-back transition days.
- February 29 and month-end/year-end dates.
- Millisecond early/late timestamps.
- NTP clock skew.
- Scheduled jobs running immediately before/after cutoff.
- Out-of-order event timestamps.

### 6.5. Fake Clocks for Unit Tests

Use an injected `Clock`/fake time source instead of `Thread.sleep` or mutating the host clock. Production wall clocks can jump; scheduling/backoff/leases normally rely on monotonic time for runtime intervals, whereas retention deadlines require trusted instants.

## 7. Expiry vs. Cleanup Execution: Eligibility Time Differs from Disposal Time

A record may become **EXPIRED** at 00:00 while the batch janitor only runs at 02:00. In that gap:
- Data access must be restricted from the policy-mandated instant; janitor delay does not legalize continued use.
- Physical cleanup may have an **approved disposal window/SLO**, measured separately.
- Backup or immutable archive copies follow separate lifecycles.
- Holds/retention-only flags keep records out of purge batches.

### 7.1. Testing Three Time Points

~~~text
T0             : event closure time
T_exp          : computed expiry
T_exp - epsilon: must still obey preservation policy
T_exp          : must stop expired-purpose use
T_exp + delta  : scheduled disposition expected within approved window
~~~

### 7.2. Never Add Arbitrary Grace Buffers

Grace windows/cadences must come from approved policy or operations specs. Never tack on a "7-day buffer" just to stabilize flaky tests and inadvertently extend retention.

### 7.3. Job Success Is Not Enough

A cleanup job may report SUCCESS after scanning 100 rows while a partition, retry queue, replica, or S3 object version still retains data. Tests must check **affected records/counts, per-sink disposition, error retries, and verifier evidence**.

### 7.4. Premature Deletion Violates Obligations

A job comparing expiry with the **wrong timezone or T0** can purge unexpired or held records. Include must-not-delete tests using fixtures right before cutoff and under active holds, rather than testing only post-expiry deletion.

## 8. Retention Test Oracle: Making Assertions Verifiable

A **test oracle** independently defines expected behavior from approved retention contracts rather than deriving expectations from the code under test.

~~~yaml
test_case_ref: RETENTION-BOOKING-BOUNDARY-001
environment: isolated-integration
data_fixture_ref: synthetic-booking-close-v19
classification_ref: CUSTOMER_PERSONAL
purpose_ref: BOOKING_RECORD_MAINTENANCE
retention_policy_ref: BOOKING_RECORDS_POLICY_V3
trigger:
  source_event_ref: booking-close-synthetic
  trigger_kind: VERIFIED_BOOKING_CLOSED
  trigger_instant: "2026-11-01T00:00:00Z"
expiry:
  calculation_ref: APPROVED_FIXED_DURATION_EXAMPLE
  expected_expiry_instant: "2026-12-01T00:00:00Z"
  test_only_duration_days: 30
holds:
  active: false
expected:
  before_expiry: NOT_PURGED
  at_expiry: EXPIRED_PURPOSE_USE_RESTRICTED
  disposal_within_approved_window: true
  evidence_by_sink_required: true
  deletion_claim: SCOPE_LIMITED
limitations:
  - synthetic time duration is not a legal policy
  - broker backups and vendor copies tested separately
~~~

### 8.1. Never Turn Illustrative 30 Days into Real Policy

When illustrative YAML shows 30 days, operational docs must link to approved policies; formal tests pull values from registries or owner-reviewed static contracts. Copying a literal 30 across every data class corrupts policy enforcement.

### 8.2. Expected Conditions Must Verify Preservation

Verify a record at 29 days 23:59 is never improperly purged, and that expired records are restricted/disposed per policy. If you only assert that aged data disappears, a buggy **DELETE all** still passes.

### 8.3. Policy Authority Independent of Data Plane

If both an expiry query and a test calculation copy-paste the same bug, tests produce false passes. Use independently reviewed fixtures/expected instants, property-based invariants, and business-semantic reviews.

## 9. Test Stratification: Unit, Integration, E2E, and Audit

| Test Layer | What to Check | Limitations |
|---|---|---|
| Policy/unit | Trigger, expiry, hold precedence, cutoff | Unaware of real DB |
| Clock/timezone | Calendar math, DST, leap years | Does not test scheduler |
| Repository/DB | WHERE, transactions, RLS, affected rows | Unaware of Kafka/vendors |
| Scheduler/janitor | Scan eligibility, batching, backoff/idempotency | Does not guarantee all copies |
| Cache/search | TTL/invalidation, stale reads | Does not check source backups |
| Queue/DLQ | Retention, redrive, current purpose | Does not prove physical erasure |
| Object/file | Versions, lifecycle transitions, ACLs | Vendors/downloads out of scope |
| CI/artifact | Cleanup/report provenance | Unaware of production devices |
| Vendor contract | Request/receipt/attestation | ACK is not verified erasure |
| Backup/restore | Reappearance guard, read restrictions | Immutable copies still exist |
| End-to-end | Source → copies → evidence per sink | Unknown sinks may remain |
| Security audit | Least privilege/hold/exception changes | Metadata is not physical deletion |

### 9.1. Coverage Measured by Data Flow

100% unit line coverage on `ExpiryCalculator` tells you nothing about whether a DLQ still retains PII. Measure **source/sink/retention rule/hold/trigger/recipient coverage** and state unknowns explicitly.

### 9.2. Test Lifecycles Must Not Spawn New Leaks

Never use production PII as routine fixtures, dump table rows to console/JUnit XML, or send raw canaries to unapproved external services. CI artifacts and screenshots also require retention and ACLs.

### 9.3. Environment Parity

An H2 database or mock S3 can diverge from PostgreSQL partitioning/RLS and S3 versioning; run integration tests against systems with accurate semantics and document limitations. Never infer production backup behavior from emulator tests.

## 10. Synthetic Fixtures and Deterministic Test Setup

### 10.1. Minimum Fixture Set

A suite should include:
- Two synthetic tenants A and B.
- Records before deadline, at exact cutoff, and past deadline.
- Records with an **active legal hold** and one recently released.
- Records undergoing **correction, deletion request, account closure, and case reopening**.
- Distinct data classes (contacts, notes, audits, fake secrets).
- Pending retry/DLQ/outbox messages, stale caches, search indexes, and export object versions.
- Production-like **backup restore** inside an isolated environment.
- Fake vendor with approved recipients and deletion receipts.
- Synthetic canary embedded in fake records to track copy propagation.
- Read replica/consumer lag simulated or tested within scope.

### 10.2. Positive Controls Are Essential

If a test asserts "expired data absent from API" when the fixture was never inserted or the actor lacks read permissions, a 404 proves nothing about retention. Verify the record exists and is visible **prior to expiry** using an authorized verifier.

### 10.3. Never Alter Real System Time on CI Hosts

Injected `Clock`, fake schedulers, or transaction-time abstractions keep tests deterministic. Modifying host clocks breaks TLS, secrets, sibling containers, and build pipelines; avoid doing so.

### 10.4. Fixture Cleanup and Retention of Test Artifacts

Completed tests can leave behind container volumes, DB WAL, broker topics, object versions, and CI screenshots. Include **test artifact lifecycles** in the inventory rather than assuming ephemeral environments auto-erase everything.

## 11. Testing Retention Boundaries: Mandatory Cases

| State | At Timestamp | Expected per Illustrative Policy |
|---|---|---|
| Start | T0 | Do not purge |
| Before deadline | T_exp − 1 ns | Do not purge on time basis |
| Exact deadline | T_exp | Expired/use gate triggered |
| Past deadline | T_exp + 1 ns | Eligible for disposal if no hold |
| Hold before deadline | T_exp − 1 ns | Preserve under hold |
| Hold past deadline | T_exp + delta | Do not purge while hold active |
| Hold released | T_release | Re-evaluate; do not auto-destroy if other basis exists |
| Purpose revoked | T_revoke | Restrict scoped usage upon taking effect |
| Case reopened | T_reopen | Follow approved policy transitions |
| Source corrected | T_update | Derived copies invalidated/updated |
| Old snapshot restored | T_restore | Prevent serving stale data against policy |
| Unknown trigger | Any | REVIEW/RESTRICT, never guess deadline |

### 11.1. A Single Comparison Operator Bug

Using **`now > expiresAt`** instead of **`now >= expiresAt`** leaves data marked active at the exact cutoff instant. Precision boundary tests catch off-by-one defects (within DB/application precision limits).

### 11.2. Timestamp Precision Mismatches

PostgreSQL `TIMESTAMPTZ` typically stores microseconds, whereas Java `Instant` carries nanoseconds. Tests should define expected rounding/truncation rather than generating fake sub-microsecond instants the DB cannot retain. Never alter policy just to paper over precision bugs.

### 11.3. Calendar Months Differ from Fixed Day Counts

If policy specifies "6 calendar months", a record from August 31 expires per explicit month-shift rules—never substitute **180 days** without approval. Test month-end, leap days, and timezones.

## 12. Testing Permissions and Preservation Under Legal Holds

### 12.1. Hold Precedence

Normally a valid legal hold blocks physical deletion even past expiry; however, it **does not legitimize arbitrary new processing**. Specific rules must come from authority. Test permission to preserve separately from permission to use.

### 12.2. Hold Scope

Holds may apply to:
- A specific record/entity.
- An approved case/cohort.
- A data class, location, or time window.
- A specific legal matter and custodian.

Never use an unrelated hold as an excuse to retain an entire table indefinitely. Negative tests verify wrong-scope holds do not block cleanup of unrelated records.

### 12.3. Hold Release Races

If a hold is released mid-scan, require transactional isolation or final status re-checks before deletion. Test concurrency races, stale cached hold state, duplicate release events, and conflicting approvals.

### 12.4. Retention-Only Policy

A record preserved for audit must not be re-sent to a marketing vendor or AI training pipeline. Test consumers by purpose; 403/404 responses may represent **use restriction**, not deletion.

### 12.5. Hold Audits Must Not Duplicate Deleted Content

The hold registry should store approved `recordRef`/`matterRef`, `policyVersion`, effective timestamps, and approver—without copying raw record contents into hold reasons or notes. Test hold evidence ACLs and retention.

### 12.6. Never Auto-Destroy When Policy Is Unknown

Missing or ambiguous hold statuses should trigger **safe escalation/review** per policy. Never hardcode `unknown hold = false` so the janitor deletes blindly, nor retain forever without assigning an owner and review deadline.

## 13. Database Retention: Soft Delete, Hard Delete, and Access Rights

**PostgreSQL** can enforce retention via status UPDATEs, DELETEs, partition drops, or archiving. Each carries distinct semantics and proof requirements.

### 13.1. Soft Delete Is Not Physical Erasure

A row stamped with **deleted_at** or **status=DELETED** remains present in tables, indexes, WAL, caches, read replicas, backups, and unguarded queries. Test:
- API/BI consumers stop serving data outside permitted purposes.
- Privileged DB roles read strictly under case authorization.
- Scheduled purge runs per policy if unheld.
- Stale SQL queries do not omit WHERE/row-scope clauses.
- Minimal audit evidence remains where legally grounded.

### 13.2. Hard Delete Still Leaves Other Copies

PostgreSQL `DELETE` makes a row invisible under MVCC upon commit, yet does not prove all physical storage/WAL/replicas/backups lost those bits immediately. Test appropriately at the **scoped DB query-absence level** plus downstream lifecycles; never promise secure physical wiping.

### 13.3. Partition Retention

Date-partitioned tables can detach/drop old partitions efficiently, yet wrong partition keys or triggers can wipe unexpired records. Test:
- Partition boundaries and timezones.
- Active holds inside a partition slated for dropping.
- Mixed-retention records sharing a partition.
- Default partitions and late-arriving events.
- Post-drop partition archives/backups.
- Queries on remaining and new partitions.

A partition should only be dropped when every record inside qualifies per policy and holds. Otherwise, adopt a different strategy.

### 13.4. Foreign Keys and Cascades

**ON DELETE CASCADE** can wipe child records still subject to preservation, or blocking FKs can prevent janitors from purging eligible data. Test relationships, cleanup ordering, referential constraints, and preservation duties. Never disable constraints arbitrarily to make cleanup pass.

### 13.5. RLS and Verifiers

A `SELECT COUNT(*)` executed by a reporting role can return zero due to RLS even while rows persist. Verification workflows need a privileged **authorized scoped verifier** recording aggregates/methods without dumping raw PII or sharing global superuser accounts.

### 13.6. Transactions and Concurrent Updates

A record may receive an extension or hold between janitor SELECT and DELETE. Test optimistic versioning/row locking and final WHERE guards under appropriate isolation. Never `SELECT` expired rows and then `DELETE` by ID minutes later without revalidating.

## 14. Retention Batch Jobs: Scheduling, Retries, and Idempotency

### 14.1. Sound Batches Require an Eligibility Predicate

Logical template:

~~~text
eligible =
    record.hasTrustedTrigger
    AND approvedPolicy.exists
    AND now >= computedExpiry
    AND NOT activeApplicableHold
    AND NOT protectedByOtherRetentionObligation
    AND currentVersionMatchesCandidate
    AND disposalActionAllowedForThisSink
~~~

Never run **`created_at < now - 30 days`** indiscriminately across all rows.

### 14.2. Batch Sizing and Long-Running Jobs

Jobs spanning millions of rows take time. Test:
- Page/batch boundaries.
- Deadlocks/retries/backoff.
- Checkpoints/leases/worker crashes.
- Multi-worker concurrency.
- Mid-run cancellation.
- New rows arriving during scans.
- Policy/hold updates mid-execution.
- Partial failures and resumability.

### 14.3. Retries Must Be Idempotent

Deleting a row already removed in an earlier run can be a valid no-op, yet that must never mark backup/vendor copies deleted. Jobs must track status **per source/sink/version** so retries target only pending sinks.

### 14.4. Never Mark COMPLETED Before Evidence Arrives

A job sending a vendor deletion request and receiving HTTP 202 Accepted is only **REQUESTED**; mark VERIFIED_FOR_SCOPE only after an accepted verification method confirms completion. The same applies to async object lifecycles, index cleanups, and broker retention.

### 14.5. PII-Free Observability

Log safe `batchRef`, `policyRef`, `sinkType`, `numberOfCandidates`, `processedCount`, `excludedHoldCount`, `versionConflictCount`, `failureCode`, and duration. Never log raw email/note lists, SQL literals, or full deleted rows.

### 14.6. Dry Runs Help But Are Not Sufficient

A dry run predicting 1,000 candidates must be checked against an **approved fixture oracle**, hold logic, scopes, and policy versions. Dry-run-only results neither prove production deletion nor authorize unapproved live production runs.

## 15. PostgreSQL SQL: Candidate Selection and Concurrency Control

The example below **illustrates concepts solely on a synthetic/test table**. It omits full governance, multi-tenancy, partition management, security roles, and vendor workflows.

~~~sql
CREATE TABLE retention_test_appointments (
    appointment_ref TEXT PRIMARY KEY,
    tenant_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    closed_at TIMESTAMPTZ,
    expiry_at TIMESTAMPTZ,
    retention_policy_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    hold_active BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL
);

INSERT INTO retention_test_appointments (
    appointment_ref, tenant_ref, source_version,
    closed_at, expiry_at, retention_policy_ref,
    lifecycle_state, hold_active, updated_at
) VALUES
    ('apt-before', 'tenant-test-a', 1,
     '2026-11-01T00:00:00Z', '2026-12-01T00:00:00Z',
     'TEST_BOOKING_RETENTION_V1', 'CLOSED', FALSE,
     '2026-11-01T00:00:00Z'),
    ('apt-hold', 'tenant-test-a', 1,
     '2026-10-01T00:00:00Z', '2026-10-31T00:00:00Z',
     'TEST_BOOKING_RETENTION_V1', 'CLOSED', TRUE,
     '2026-10-01T00:00:00Z');
~~~

Query selecting due, unheld candidates:

~~~sql
SELECT
    appointment_ref,
    source_version,
    retention_policy_ref,
    expiry_at
FROM retention_test_appointments
WHERE expiry_at IS NOT NULL
  AND expiry_at <= :trusted_now
  AND lifecycle_state = 'CLOSED'
  AND hold_active = FALSE
ORDER BY expiry_at, appointment_ref
LIMIT :approved_batch_size;
~~~

### 15.1. Why This Query Is Insufficient for Production

A single **`hold_active BOOLEAN`** cannot express scope, overlapping hold/obligation precedence, audits, or `effectiveAt`. Production must consult an authoritative registry or maintained policy state with verified provenance and versioning.

### 15.2. Re-Checking at Mutation Time

Use optimistic versioning and eligibility predicates inside the UPDATE, for example:

~~~sql
UPDATE retention_test_appointments
SET lifecycle_state = 'PENDING_DISPOSAL',
    source_version = source_version + 1,
    updated_at = :trusted_now
WHERE appointment_ref = :approved_ref
  AND source_version = :expected_version
  AND expiry_at <= :trusted_now
  AND lifecycle_state = 'CLOSED'
  AND hold_active = FALSE;
~~~

The application must assert `affected rows == 1`, and production requires authoritative hold/concurrency guards. **Marking `PENDING_DISPOSAL` does not delete the row**.

### 15.3. Execute Cleanup Stages with Proper Transactions and Permissions

When cleanup spans multiple stages (mark, delete, downstream propagation), each stage needs idempotency, state tracking, and ownership. Never delete business rows before writing mandatory lifecycle evidence when required by contract.

### 15.4. Non-Disclosing Verification Queries

~~~sql
SELECT
    lifecycle_state,
    retention_policy_ref,
    COUNT(*) AS record_count
FROM retention_test_appointments
GROUP BY lifecycle_state, retention_policy_ref
ORDER BY retention_policy_ref, lifecycle_state;
~~~

This aggregates over a synthetic table. In production, even tiny cohort counts can allow inference; restrict permissions and report scopes.

### 15.5. Common Pitfalls with `NOW()`

PostgreSQL `NOW()` returns transaction timestamp; Java `Clock` may draw from a different source. For deterministic tests, pass **`trusted_now`** or fixed instants from the test harness alongside reliable production time synchronization. Never mix two uncalibrated clocks expecting exact boundary precision.

## 16. Cache TTL and Invalidation Tests

### 16.1. Cache TTL Does Not Enforce Source Retention

A 24-hour Redis TTL neither forces DB cleanup at 24 hours nor excuses failing to invalidate caches immediately upon earlier source deletion. Test **source/copy policies** and current authorization.

### 16.2. Sliding TTLs Can Extend Lifetimes Indefinitely

If reads refresh TTLs while policy caps total age from creation/last valid event, sliding expiry violates deadlines. Test repeated reads and stale refreshes to confirm lifetimes never extend past authorization.

### 16.3. Testing Cache Overwrites and Restores

Corrections change emails while stale cached objects remain; snapshot restores repopulate caches. Test `sourceVersion` and deletion ledgers rather than only asserting a GET cache miss in one client.

### 16.4. TTL Does Not Guarantee Instant Byte Reclamation

Caches use lazy expiration, eviction, and replication; test **that expired data is never served** plus physical cleanup within supported lifecycles, documenting limitations. A cache miss due to wrong role or namespace proves nothing.

### 16.5. Cross-Tenant Caches

Keying caches solely by `appointmentRef` instead of tenant/auth scope causes retention tests to miss cross-tenant disclosure. Combine **data minimization + tenant isolation + expiry**.

## 17. Search Indexes, Materialized Views, and RAG Retention

### 17.1. Derived Data Must Track Lineage

A deleted or corrected support note can linger in Elasticsearch/OpenSearch snippets, BI materialized views, RAG chunks, and vector embeddings. Test `sourceRef`/`sourceVersion`, index refresh/cleanup completion, and actual queries run by authorized principals.

### 17.2. Chunk-Level vs. Document Retention

A single chunk may blend multiple source records, complicating per-subject erasure. Review chunking/embedding design and lineage upfront; test deletion at the source-to-chunk level rather than only source rows.

### 17.3. Retrieval ACLs and Retention Operate Independently

A RAG index may validly retain data while the current actor lacks read access. Test:
- Retained/held copies persist as permitted.
- Source ACL filters apply before prompt construction.
- Source deletion restricts/removes chunks and embeddings per policy.
- Provider prompt logs follow separate retention.
- Model outputs do not resurrect stale facts post-cleanup/replay.

### 17.4. Embeddings Are Not Automatically Anonymous

Never downgrade classification merely because humans cannot read raw email text in a vector. Evaluate linkability/inference risks and purpose/recipient duties under approved policy.

### 17.5. Materialized Refresh Lag

A BI dashboard reading a stale materialized view post-deletion continues exposing data beyond purpose. Test event/window cutoffs, refresh failures, shared caches, export assets, and small-group inference.

## 18. Message Broker Retention: Kafka, RabbitMQ, SQS

### 18.1. Kafka: Log-Based Retention and Compaction

- **Consumer offset commits** do not delete log records.
- Time/size retention depends on topic config and segment cleanup—not a per-record deletion guarantee.
- Log compaction keeps the latest value per key with tombstone semantics/delays; never claim old bytes vanish immediately across all replicas, mirrors, or archives.
- Retry/DLT topics carry independent configs, ACLs, and retention.
- External consumers/Connect/CDC hold independent copies.
- Old replays can trigger invalid post-deletion processing unless gated by current policy.

### 18.2. RabbitMQ: Queues and DLXs

- ACK/NACK/requeue alter message disposition within queue semantics.
- TTL/expiration and dead-lettering may **route messages into a DLQ** rather than erasing all copies.
- Durable messages, quorum/cluster persistence, backups, and monitoring retain distinct lifecycles.
- Test poison messages, infinite requeue loops, and triage ownership/retention.

### 18.3. SQS and Cloud-Managed Queues

- `ReceiveMessage`, visibility timeout, and `DeleteMessage` carry specific semantics.
- Test DLQ redrive, queue retention, message age, and FIFO/group/deduplication IDs per queue type.
- **`DeleteMessage` success** does not delete copies in vendor/consumer caches or provider backups.
- Map IAM/KMS/regions and downstream cloud integrations.

### 18.4. Broker-Specific Policies, Never One Blanket TTL

Every example duration is purely for test config. In production, main, retry, DLQ, and backup topics derive policies from purpose, confidentiality, legal obligations, and performance. Audit config drift prior to rollout.

### 18.5. Redriving After Expiry

An aged event sitting in a DLQ must **recheck current sourceVersion, consent/purpose, tenant authorization, and deletion state** before executing side effects; never dispatch stale contact info simply because retry is technically possible.

### 18.6. Broker Backups and Replicas

Monitoring lacking API access to inspect physical disk copies must report UNKNOWN. Test restore reappearance and retention contracts; never equate segment expiry with verified secure erasure.

## 19. Logs, Traces, Audits, and CI Artifact Retention

### 19.1. Log Rotation Differs from Data Retention

An app log file rotates daily while collectors ship copies to APM/SIEM tools retaining data far longer. Test:
- Local app logs / container stdout.
- Gateway/load-balancer logs.
- APM/span attributes/tracing baggage.
- Central log indexes across hot/warm/cold tiers.
- Alert/ticket/chat/email notifications.
- Archived log bundles and backups.

### 19.2. Avoid Logging Raw PII During Verification

Log retention testers normally only need synthetic `markerRef`, `fieldPath` classification, sink, `eventRef`, policy, expiry state, and safe counts. Never turn on raw body logging "to prove deletion easily."

### 19.3. Security Audits Serve an Independent Purpose

A deletion audit record may require retention under approved accountability policies; do not copy full deleted customer contents into the audit trail. Test audit metadata lifecycles, ACLs, and retention separately from application logs.

### 19.4. CI/CD Artifacts

JUnit XML, screenshots, browser traces, debug dumps, test DB snapshots, coverage reports, and container volumes can harbor data or test secrets. Test teardown after build success, failure, cancellation, runner crash, and artifact expiry.

### 19.5. Synthetic Data Still Requires Cleanup

Synthetic fixtures are safer than raw PII, yet still clutter test pipelines, leak schemas, or contain fake credentials honored by test systems. Manage storage and lifecycles with clear owners.

### 19.6. Losing Access Does Not Equal Deletion

An unreadable log index could reflect expired retention or a revoked viewer role. Verification requires sufficient visibility and honest reporting.

## 20. Object Storage, File Versions, and Lifecycle Rules

### 20.1. Expiring Current Objects vs. All Versions

S3-like stores feature versioning, delete markers, replication, lifecycle transitions, and incomplete multipart uploads. Deleting a key may merely insert a delete marker while older versions persist. Test per provider/region/version/retention config; never rely solely on GET 404.

### 20.2. Object Lock/WORM and Legal Holds

Immutable objects can enforce retention/hold locks. Test:
- Valid locks block premature deletion.
- Retention expiry and lock-release rules behave per policy.
- Legal holds apply strictly within scope.
- Never use admin bypasses to "force tests to pass."
- Recovery/backup obligations stay intact.
- Denied deletes never auto-mark cleanup complete.

### 20.3. Transitioning to Cold/Archive Storage Is Not Deletion

Moving objects from hot to cold tiers lowers cost while retaining data with retrieval delays. Test **tier state, access, expiry, and disposal**—never treat ARCHIVED as ERASED.

### 20.4. Export Downloads and External Copies

Object storage deletion does not wipe CSVs downloaded by users, copied by recipient vendors, or sent via email attachments. No universal mechanism deletes copies on unmanaged devices; record transfer/recipient/contract evidence and limitations.

### 20.5. Multi-Region Replication

Lifecycle states across primary and secondary regions can diverge; test copy inventories, IAM, TTLs/versions, and regional approvals. Passing cleanup in one region does not verify all regions.

## 21. Backups, Snapshots, and Restore Verification

### 21.1. Historical Data in Backups Is Expected

A snapshot taken at `T_backup` captures records existing then and retains them until `T_backup_expiry` under approved recovery policy. Verify:
- Who may restore or read backups.
- Where copies reside and until when.
- Any hold/immutable constraints.
- How current deletion/correction ledgers reapply upon restore.
- Prevention of serving expired-purpose records.

### 21.2. Restore-Before-Reopen Gate

~~~mermaid
sequenceDiagram
    participant DR as Recovery operator
    participant BK as Backup store
    participant DB as Isolated restored DB
    participant L as Current lifecycle authority
    participant G as Restore policy gate
    participant API as API/Consumers

    DR->>BK: Restore approved snapshot
    BK->>DB: Historical synthetic records
    DR->>G: Request release to workloads
    G->>L: Fetch current deletion/hold/purpose/version
    L-->>G: Trusted current lifecycle decisions
    G->>DB: Reconcile stale records and restrictions
    G->>G: Verify scoped tests and record evidence
    alt Gate PASS for approved scope
        G->>API: Allow controlled reopen
    else Gate FAIL/UNKNOWN
        G-->>DR: Keep isolated, escalate owner
    end
~~~

### 21.3. Testing Data Reappearance

Create synthetic source version v20 with `customerRef`; delete at v22; restore snapshot v20; verify consumers/BI/caches do not reinsert or expose the stale row. Where legal holds demand retention, test purpose restriction separately.

### 21.4. Backup Expiry and Rotation

Test policy rotation/expiry via provider APIs/configs and isolated backups; never delete production DR backups to run a test. When immutable storage forbids per-subject wiping, record **RETAINED_UNDER_APPROVED_BACKUP_POLICY** alongside risk controls.

### 21.5. Watch Database WAL and Transaction Logs

Even after hard deletes, WALs/replicas/backups retain historical bytes on independent lifecycles. Never claim raw physical erasure from zero row counts or `VACUUM` completion.

## 22. Vendor/SaaS and External Recipient Retention

### 22.1. Transfers Spawn Independent Lifecycles

Email providers, analytics vendors, support SaaS tools, AI providers, and cloud object recipients retain data under contracts and subprocessor chains. **Local retention never automatically controls external copies.**

### 22.2. Maintain Clear Retention/Data Schedules

Vendor inventory entries should document:
- Approved purposes/data categories and field minimums.
- Recipients/subprocessors, regions, and access controls.
- Retention triggers and legal bases.
- Return/delete request workflows and SLAs/assurance.
- Backups/immutable copies/exceptions.
- Incident/notification responsibilities.
- Evidence/attestations and owners.

### 22.3. Test Adapters First, Require Approval for External Calls

Use fake vendor adapters in isolated integration tests to verify **expired-purpose data is never transmitted**, request/delete scoping, idempotency, and sanitizers. Never push PII/test canaries to unapproved external endpoints.

### 22.4. An ACK Does Not Prove Erasure

HTTP 200/202, closed vendor tickets, and queue ACKs only confirm receipt/progress. Distinguish **REQUEST_ACCEPTED, DISPOSAL_IN_PROGRESS, VERIFIED_FOR_SCOPE, PARTIAL, and UNKNOWN** per contract and method.

### 22.5. When Vendors Lack Per-Record Deletion

Document limitations, approved processing restrictions, retention expiry, owners/escalation paths, and contractual duties. Never mark "deleted" simply because your service issued a DELETE request.

## 23. Retention for Corrected, Pseudonymized, and Aggregated Data

### 23.1. Corrections Do Not Automatically Reset Retention

Updating an email increments `sourceVersion`, yet rarely entitles the whole record to another retention cycle. Test trigger semantics: does correction relate to an approved purpose? Any reset requires explicit rules.

### 23.2. Pseudonymization Is Not Deletion

A hashed email or stable `customerRef` remains linkable, especially while lookup tables exist. Test mapping-table retention/ACLs, downstream keys, exported fields, and re-identification risk. Never treat name replacement as complete deletion.

### 23.3. Aggregations Require Inference Checks

Count reports over single-person cohorts or narrow filters can still expose individuals. Test derived-data classifications; never keep aggregates indefinitely solely because literal emails were removed.

### 23.4. Data Corrections in Queues and Search

An old event holds a prior email while the source updated. Test current-state consumer gates, stale-replay suppression, cache invalidation, search snippets, and historical analytics handling.

### 23.5. Distinct Obligations Within One Profile

A single account spans bookings, billing, marketing, and security audits. Never wipe the entire account if valid preservation duties exist, nor keep marketing profiles forever just because billing records require preservation. Test **field/purpose-specific disposition**.

## 24. Retention of Monitoring Evidence and Audit Trails

### 24.1. Retention Systems Generate Their Own Data

Cleanup events, legal hold records, incident tickets, retry logs, deletion ledgers, and QA reports require classification and retention too. Never dump raw deleted rows into audits "as proof of deletion" and keep them forever.

### 24.2. Safe Evidence Schema

~~~json
{
  "evidenceRef": "retention-demo-evidence-037",
  "policyRef": "TEST_BOOKING_RETENTION_V1",
  "sourceAssetRef": "booking/appointments",
  "sinkRef": "postgres/booking-test",
  "testEnvironment": "isolated-integration",
  "sourceVersion": 22,
  "expectedExpiry": "2026-12-01T00:00:00Z",
  "evaluationTime": "2026-12-01T01:00:00Z",
  "holdDecision": "NO_APPLICABLE_HOLD",
  "disposition": "VERIFIED_ABSENT_FOR_SCOPED_QUERY",
  "verificationMethod": "AUTHORIZED_SYNTHETIC_RECORD_QUERY",
  "rawPersonalDataRecorded": false,
  "copyStates": [
    {
      "sinkRef": "synthetic-db-active-table",
      "state": "VERIFIED_ABSENT_FOR_SCOPE"
    },
    {
      "sinkRef": "mock-object-backup",
      "state": "RETAINED_UNDER_TEST_BACKUP_POLICY"
    },
    {
      "sinkRef": "production-vendor-backup",
      "state": "NOT_ASSESSED"
    }
  ],
  "overall": "PARTIAL",
  "limitations": [
    "test policy only; not statutory retention",
    "backup bytes and vendor copies outside tested scope"
  ]
}
~~~

### 24.3. Do Not Retain Identities Forever Solely for Replay Prevention

A minimal deletion/version ledger preventing stale replay still remains linkable to individuals. Assign it an owner, ACL, and bounded retention rather than keeping it indefinitely "just to be safe."

### 24.4. Positive and Negative Evidence

Verifiers must establish:
- Held/preserved records remain intact within scope.
- Expired records are no longer served in approved queries.
- Eligible copies are processed per policy.
- Test collectors genuinely observed the data path.
- Unknown sinks/report limits are never turned into VERIFIED.

### 24.5. Protect Evidence from Unauthorized Access

A ticket referencing an `eventRef` may resolve back to a subject via registries. Restrict access, expiry, log forwarding, and vendor notifications; never turn audit evidence into a new data product.

## 25. Java: Retention Evaluator Using Clock and Explicit Policy

For deterministic testing, isolate **time eligibility calculation** from DB mutations and external deletions. The Java snippet uses **Java 17+ records and `java.time`**. This demonstrates core domain logic without production repositories or configs.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum HoldStatus {
    NONE, ACTIVE, UNKNOWN
}

enum RetentionVerdict {
    KEEP_BEFORE_EXPIRY,
    PRESERVE_UNDER_HOLD,
    ELIGIBLE_FOR_DISPOSAL,
    REVIEW_MISSING_CONTEXT
}

record TestRetentionRule(
        String policyRef,
        Duration duration) {

    TestRetentionRule {
        Objects.requireNonNull(policyRef);
        Objects.requireNonNull(duration);
        if (duration.isNegative()) {
            throw new IllegalArgumentException("Negative duration");
        }
    }
}

record TestRetentionRecord(
        String recordRef,
        Instant trustedTrigger,
        HoldStatus hold,
        long sourceVersion) {}

final class RetentionEvaluator {
    private final Clock clock;

    RetentionEvaluator(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    RetentionVerdict decide(
            TestRetentionRule rule,
            TestRetentionRecord record) {

        if (rule == null || record == null
                || record.trustedTrigger() == null
                || record.hold() == null
                || record.hold() == HoldStatus.UNKNOWN) {
            return RetentionVerdict.REVIEW_MISSING_CONTEXT;
        }

        if (record.hold() == HoldStatus.ACTIVE) {
            return RetentionVerdict.PRESERVE_UNDER_HOLD;
        }

        Instant expiry = record.trustedTrigger()
                .plus(rule.duration());

        if (clock.instant().isBefore(expiry)) {
            return RetentionVerdict.KEEP_BEFORE_EXPIRY;
        }
        return RetentionVerdict.ELIGIBLE_FOR_DISPOSAL;
    }
}
~~~

### 25.1. Why Is the Verdict Only ELIGIBLE_FOR_DISPOSAL?

The function does not evaluate **other preservation obligations, current source versions, sink capabilities, recipients, transactional races, deletion requests, or permissions**. It checks only the illustrative time/hold inputs. **Never issue DELETE directly from a pure evaluator.**

### 25.2. Hold UNKNOWN Must Never Be Treated as NONE

In sensitive contexts, missing hold-service responses never imply no hold exists; return REVIEW for authorized resolution. Every organization must define an approved degraded-mode policy.

### 25.3. Duration Does Not Express "Calendar Months"

This tests a **fixed-duration** rule. Where policy mandates "6 calendar months from closure in jurisdiction X", use **`Period`/`ZoneId`/`LocalDate`** with business-approved cutoff semantics—never arbitrarily substitute a 180-day `Duration`.

### 25.4. Clock Governs Time Units, Not Authorization

An actor lacking permission to delete must still be blocked even when the evaluator returns eligible. Enforcement at the repository/coordinator and audits must validate principal, data owner, classification/holds, and policy version.

## 26. JUnit 5: Before, At, and After Retention Cutoff

JUnit tests use synthetic fixtures and fixed clocks—no `Thread.sleep` or host-clock tampering.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RetentionEvaluatorTest {

    private static final Instant T0 =
            Instant.parse("2026-11-01T00:00:00Z");

    // 30-day duration strictly for testing logic.
    private final TestRetentionRule rule =
            new TestRetentionRule(
                    "SYNTHETIC_RETENTION_RULE",
                    Duration.ofDays(30));

    private TestRetentionRecord normalRecord() {
        return new TestRetentionRecord(
                "synthetic-record-017",
                T0,
                HoldStatus.NONE,
                3L);
    }

    private RetentionVerdict evaluateAt(
            Instant now, TestRetentionRecord record) {

        Clock fixed = Clock.fixed(now, ZoneOffset.UTC);
        return new RetentionEvaluator(fixed).decide(rule, record);
    }

    @Test
    void justBeforeExpiryIsNotDisposable() {
        Instant expiry = T0.plus(Duration.ofDays(30));
        assertEquals(
            RetentionVerdict.KEEP_BEFORE_EXPIRY,
            evaluateAt(expiry.minusNanos(1), normalRecord()));
    }

    @Test
    void exactlyAtExpiryIsEligible() {
        Instant expiry = T0.plus(Duration.ofDays(30));
        assertEquals(
            RetentionVerdict.ELIGIBLE_FOR_DISPOSAL,
            evaluateAt(expiry, normalRecord()));
    }

    @Test
    void afterExpiryIsEligible() {
        Instant expiry = T0.plus(Duration.ofDays(30));
        assertEquals(
            RetentionVerdict.ELIGIBLE_FOR_DISPOSAL,
            evaluateAt(expiry.plusSeconds(1), normalRecord()));
    }

    @Test
    void holdOverridesTimeEligibility() {
        Instant overdue = T0.plus(Duration.ofDays(60));
        TestRetentionRecord held = new TestRetentionRecord(
            "synthetic-record-held",
            T0,
            HoldStatus.ACTIVE,
            3L);

        assertEquals(
            RetentionVerdict.PRESERVE_UNDER_HOLD,
            evaluateAt(overdue, held));
    }

    @Test
    void unknownHoldRequiresReview() {
        Instant overdue = T0.plus(Duration.ofDays(60));
        TestRetentionRecord unknown = new TestRetentionRecord(
            "synthetic-record-unknown",
            T0,
            HoldStatus.UNKNOWN,
            3L);

        assertEquals(
            RetentionVerdict.REVIEW_MISSING_CONTEXT,
            evaluateAt(overdue, unknown));
    }

    @Test
    void missingTrustedTriggerRequiresReview() {
        Instant overdue = T0.plus(Duration.ofDays(60));
        TestRetentionRecord noTrigger = new TestRetentionRecord(
            "synthetic-record-no-trigger",
            null,
            HoldStatus.NONE,
            3L);

        assertEquals(
            RetentionVerdict.REVIEW_MISSING_CONTEXT,
            evaluateAt(overdue, noTrigger));
    }
}
~~~

### 26.1. Exact Boundary Testing Is Mandatory

The three points **epsilon before, at, and epsilon after** catch `>` vs. `>=` bugs. Because PostgreSQL timestamps commonly carry microsecond precision, integration tests must verify DB rounding rather than enforcing infeasible nanosecond assertions.

### 26.2. Preservation Tests Require Actual Records

If fixtures were never inserted, asserting `DELETE affected rows == 0` proves nothing about preservation. Positive controls must query and verify the synthetic row exists under authorized access prior to running the job.

### 26.3. Never Hardcode Real Retention Durations into Sample Unit Tests

The 30-day fixture tests addition and comparison only; production expected expiry comes from approved policies. Legitimate policy updates update contracts/tests under governance rather than silently tweaking expectations to match code.

### 26.4. A Fixed Clock Does Not Simulate All Scheduling

Unit tests do not verify batch schedulers, distributed job leases, backup rotation, or vendor deletion. Pair them with integration and end-to-end tests.

## 27. Calendar-Based Retention: DST, Leap Days, Months, and Timezones

A policy stating "retain until the end of the local day after 6 months" does not map cleanly to **`Duration.ofDays(180)`**.

### 27.1. Date-Based Deadline Pseudocode

~~~text
calculateCalendarExpiry(triggerDate, zone, approvedMonths):
    require trusted triggerDate and approved ZoneId
    expiryLocalDate = addCalendarMonths(
        triggerDate, approvedMonths, reviewedEndOfMonthRule
    )
    expiryLocalStart = startOfNextDayAfterPermittedDate(
        expiryLocalDate, zone
    )
    return convertToInstant(expiryLocalStart)

evaluateDisposal(record, now):
    expiryInstant = policyEngine.calculateFromCalendarRules(record)
    if now >= expiryInstant and noApplicableHold:
        return ELIGIBLE_FOR_DISPOSAL
~~~

`reviewedEndOfMonthRule` is a domain concept, not a Java API. Java `LocalDate.plusMonths` implements specific clamping semantics that policy owners must explicitly sign off on.

### 27.2. Edge Cases

| Case | Expectation to Confirm Upfront |
|---|---|
| Jan 31 + 1 month | Which end-of-February calendar rule applies? |
| Feb 29 + 1 year | Feb 28 or Mar 1? |
| DST spring forward | Valid local day start, altered elapsed hours |
| DST fall back | Ambiguous hour, select cutoff instant consistently |
| Asia/Ho_Chi_Minh | UTC instant at local cutoff |
| Event at 23:59:59.999 | Inclusive boundary and precision |
| Wrong client timezone | Trusted source/policy timezone wins |
| Multi-region schedulers | All enforce the exact same policy deadline instant |

### 27.3. Never Depend on Server Process Timezone

Containers run UTC while other nodes or backup jobs run elsewhere; local date math must read **`ZoneId` from policy**, never `systemDefault()`. Persist expiry as an `Instant` or timezone-explicit representation.

### 27.4. External Time Sources

Vendor timestamps can drift or suffer ingestion lag. Test event-time vs. processing-time per contract; never trust raw client timestamps to prolong retention.

## 28. Spring Boot Retention Coordinator: Separating Decide, Mark, Dispose, Verify

The snippet below is a **pseudocode-shaped Java skeleton**: domain interfaces are omitted and cannot compile standalone. It illustrates control points and transactional boundaries; annotations never substitute for explicit authorization.

~~~java
@Service
public final class RetentionCoordinator {

    private final AuthorizedRetentionPolicy policy;
    private final RetentionCandidateRepository candidates;
    private final RetentionLifecycleJournal journal;
    private final SafeDisposalDispatcher dispatcher;
    private final Clock clock;

    public RetentionCoordinator(
            AuthorizedRetentionPolicy policy,
            RetentionCandidateRepository candidates,
            RetentionLifecycleJournal journal,
            SafeDisposalDispatcher dispatcher,
            Clock clock) {
        this.policy = policy;
        this.candidates = candidates;
        this.journal = journal;
        this.dispatcher = dispatcher;
        this.clock = clock;
    }

    public void runApprovedBatch(
            WorkloadIdentity workload,
            String approvedPolicyRef,
            int boundedBatchSize) {

        policy.requireAuthorizedWorkload(
                workload, approvedPolicyRef);
        Instant now = clock.instant();

        List<ScopedRetentionCandidate> batch =
                candidates.findScopedCandidates(
                        approvedPolicyRef,
                        now,
                        boundedBatchSize);

        for (ScopedRetentionCandidate candidate : batch) {
            CurrentRetentionDecision decision =
                    policy.requireCurrentDecision(
                            workload,
                            candidate.safeRecordRef(),
                            candidate.sourceVersion(),
                            now);

            if (!decision.isDisposalEligible()) {
                journal.recordMetadataOnly(
                    candidate.safeRecordRef(),
                    decision.reasonCode(),
                    decision.policyVersion());
                continue;
            }

            // Repo must atomically recheck sourceVersion,
            // holds/other obligations, and eligibility.
            boolean marked = candidates
                    .markPendingIfCurrentAndEligible(
                            candidate.safeRecordRef(),
                            candidate.sourceVersion(),
                            decision.policyVersion(),
                            now);

            if (!marked) {
                journal.recordMetadataOnly(
                    candidate.safeRecordRef(),
                    "CONCURRENT_STATE_CHANGED",
                    decision.policyVersion());
                continue;
            }

            // Async downstream cleanup needs idempotency,
            // per-sink status, and verified disposition.
            dispatcher.requestScopedDisposal(
                    candidate.safeRecordRef(),
                    decision.policyVersion());
        }
    }
}
~~~

### 28.1. Avoid Unbounded Side Effects Inside One DB Transaction

Marking a row in a DB transaction and calling an external vendor inline introduces crash windows. Architecture needs outboxes/state machines, retry/idempotency, delivery receipts, and per-sink status. `@Transactional` on one method does not fuse PostgreSQL, Kafka, and external vendors into an atomic operation.

### 28.2. Re-Check Holds and Source Versions at Mutation Time

Candidate lists grow stale as holds or records update. `markPendingIfCurrentAndEligible` must execute an atomic conditional DB mutation rather than checking versions solely in app memory.

### 28.3. Separate Authorized Operators from User Queries

Retention cleaners must not hold blanket `SELECT *` access over all customer profiles. Enforce scoped workload identities and approved policies; read/purge only needed refs and record audit metadata.

### 28.4. Keep Journals Free of PII

Record `policyRef`, `safeRecordRef`, `batchRef`, disposition, status, reason code, method, and timestamps—never log original record payloads to prove the janitor deleted them.

## 29. PostgreSQL Integration Testing and Race Conditions

### 29.1. Why PostgreSQL Testcontainers Matter

H2 or in-memory repositories diverge from PostgreSQL semantics for `TIMESTAMPTZ`, MVCC, row locking, `SKIP LOCKED`, partition drops, RLS, and FK cascades. For high-risk retention jobs, execute isolated PostgreSQL runs seeded with synthetic data to exercise real SQL paths.

### 29.2. Testing Transaction Serialization Races

~~~mermaid
sequenceDiagram
    participant T as Retention janitor
    participant DB as PostgreSQL test database
    participant A as Authorized hold authority

    T->>DB: SELECT candidate at expiry
    DB-->>T: record v19 eligible
    A->>DB: Apply hold / version becomes v20
    DB-->>A: Commit
    T->>DB: UPDATE pending WHERE version=19 AND no hold
    DB-->>T: affected rows = 0
    T->>T: Record concurrency/review, do not dispose
~~~

When holds live in an external service, also test stale decisions and fail-safe rechecks; local DB transactions alone do not synchronize remote policy state.

### 29.3. Locking and Long Batches

Use bounded locks/leases, deterministic ordering, and idempotency. Patterns using `SELECT ... FOR UPDATE SKIP LOCKED` coordinate DB row contention only—they do not resolve vendor side effects or hold-service outages.

### 29.4. DB Roles and RLS

Janitors need appropriate roles, yet verification tests must not run as superuser and infer user queries are clean. Test real application roles alongside restricted verifier roles independently.

### 29.5. Cascades and Dependent Records

Create synthetic parent/child records with different retention windows. If deleting a parent cascades to a child that must be retained, the test must FAIL; design reference retention, archiving, or aligned approved policies upfront.

### 29.6. Crash Windows

- Crash after mark, before dispatch.
- Crash after vendor request, before receipt.
- Duplicate vendor requests from retries.
- Worker restart mid-batch.
- Policy update while batch is scanning.
- Restore job overlapping cleanup.

Each needs an expected state machine and reconciliation path, not just a method return value.

## 30. YAML: Retention Test Policy and Acceptance Criteria

This is an **educational schema**, not a native configuration for Spring Boot, PostgreSQL, or cloud vendors. Production policy references and owners require independent approval.

~~~yaml
policy_id: RETENTION_TEST_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Testing
topic: Test retention
version: 1
state: APPROVED_EXAMPLE

governance:
  data_owner_ref: team/booking-data
  purpose_owner_ref: team/booking-business
  privacy_records_authority_ref: team/privacy-records
  security_reviewer_ref: team/security
  test_owner_ref: team/quality-assurance
  platform_owner_ref: team/platform
  unknown_owner: RESTRICT_AND_ESCALATE

authority:
  data_inventory_ref: BOOKING_DATA_MAP_V4
  classification_registry_ref: BOOKING_LABELS_V4
  purposes_ref: BOOKING_PURPOSE_REGISTRY_V3
  retention_policy_registry_ref: BOOKING_RETENTION_V3
  holds_registry_ref: APPROVED_DATA_HOLDS_V2
  recipients_ref: APPROVED_RECIPIENTS_V5
  source_version_registry_ref: BOOKING_LIFECYCLE_V3
  unknown_trigger_or_policy: REVIEW_AND_RESTRICT
  unknown_hold: REVIEW_NO_DESTRUCTIVE_DISPOSAL

scope:
  source_asset_ref: booking/appointments
  data_class_ref: CUSTOMER_PERSONAL
  approved_purpose_ref: BOOKING_RECORD_MAINTENANCE
  require_verified_tenant_and_record_scope: true
  require_current_source_version: true

test_contract:
  fixture_source: SYNTHETIC_ONLY
  environment: ISOLATED_INTEGRATION
  fake_clock_required_for_unit_tests: true
  approval_for_destructive_operations: TEST_ASSETS_ONLY
  require_before_at_after_cutoff: true
  test_only_duration_example:
    days: 30
    legal_duration_claim: false
  reject_untrusted_client_timestamp: true
  verify_calendar_vs_fixed_duration: true
  test_month_end_dst_leap_year: true
  test_precision_rounding: true
  positive_control_required: true

preservation:
  legal_hold_precedence_reviewed: true
  hold_scope_must_match_record: true
  hold_unknown: RESTRICT_AND_ESCALATE
  release_hold_triggers_re_evaluation: true
  retention_only_does_not_allow_any_purpose: true
  other_record_purposes_must_be_evaluated: true
  protect_against_concurrent_hold_and_delete: true

disposition:
  eligible_is_not_deleted: true
  separate_use_restriction_from_disposal: true
  enforce_scoped_idempotent_cleanup: true
  require_version_guard_before_mutation: true
  record_per_sink_state: true
  no_all_copies_erased_claim_without_evidence: true
  unknown_sink: PARTIAL_WITH_OWNER_AND_REVIEW

copies:
  - source_postgres
  - read_replica
  - redis_cache
  - kafka_outbox_main_retry_dlq
  - rabbitmq_or_sqs_if_used
  - search_rag_vector_store
  - analytics_warehouse_exports
  - object_versions_and_archives
  - logs_traces_apm
  - ci_test_artifacts
  - backups_and_restores
  - approved_saas_vendor_copies

observability:
  metrics_labels:
    - service
    - sink_type
    - policy_code
    - lifecycle_state
    - outcome
  metrics_disallowed_labels:
    - customer_email
    - phone_number
    - full_record_id
    - raw_object_key
    - secret
  raw_payload_in_audit: false
  safe_evidence_store_ref: RESTRICTED_RETENTION_EVIDENCE_V2
  test_artifact_retention_ref: QA_ARTIFACT_RETENTION_V2
  require_collector_positive_control: true

quality_gates:
  no_premature_deletion: true
  no_expired_purpose_use: true
  no_stale_reappearance_after_restore: true
  no_cross_tenant_scope_bypass: true
  no_unapproved_vendor_data_transfer: true
  report_unknown_copy_status: true
  do_not_hide_blocked_tests: true

review_triggers:
  - new_data_class_or_processing_purpose
  - retention_policy_trigger_or_duration_change
  - new_legal_hold_or_release
  - new_database_partition_or_query_path
  - broker_retry_dlq_or_topic_config_change
  - cloud_object_versioning_or_region_change
  - new_vendor_subprocessor
  - test_fixture_or_ci_artifact_path_change
  - backup_restore_runbook_change
  - observed_data_reappearance_or_over_retention
~~~

### 30.1. YAML Policy Does Not Replace Execution Tests

A config setting `no_premature_deletion: true` does not prevent a job from purging early. Test actual evaluators, DB mutations, queues, object lifecycles, and restores against each sink.

### 30.2. Never Apply One TTL Across Every Asset

The policy registry may specify distinct retention for security logs, customer records, DLQs, object versions, and backups. Every record inherits classification/purpose rather than cloning durations blindly across systems.

### 30.3. Negative Conditions Must Be Tested

Unknown source/hold/purpose state or external vendor failures must trigger REVIEW/PARTIAL per policy rather than being logged as cleanup completed. Legal holds have dedicated scopes, expirations, and reviewers.

## 31. JSON: Per-Copy Retention Disposition

Example test result **post-expiry**:

~~~json
{
  "testRunRef": "retention-test-demo-046",
  "environment": "isolated-integration",
  "policyVersion": 3,
  "sourceFixtureRef": "synthetic-booking-17",
  "sourceVersion": 22,
  "evaluationTime": "2026-12-02T00:00:00Z",
  "sourceExpiry": "2026-12-01T00:00:00Z",
  "holdStatus": "NO_APPLICABLE_HOLD",
  "sourceUseStatus": "RESTRICTED",
  "copyStates": [
    {
      "sinkType": "postgres_active_record",
      "state": "VERIFIED_ABSENT_FOR_SCOPE",
      "method": "AUTHORIZED_SCOPED_QUERY"
    },
    {
      "sinkType": "redis_cache",
      "state": "VERIFIED_INVALIDATED_FOR_TEST_KEY",
      "method": "TEST_CACHE_INTEGRATION"
    },
    {
      "sinkType": "kafka_main_topic",
      "state": "BROKER_RETENTION_PENDING",
      "method": "TOPIC_POLICY_AND_TEST_OFFSETS"
    },
    {
      "sinkType": "restricted_dlq",
      "state": "UNKNOWN",
      "method": "NOT_INSPECTED"
    },
    {
      "sinkType": "mock_vendor",
      "state": "ACKNOWLEDGED_NOT_VERIFIED",
      "method": "FAKE_PROVIDER_RECEIPT"
    },
    {
      "sinkType": "backup",
      "state": "RETAINED_UNDER_APPROVED_TEST_BACKUP_POLICY",
      "method": "RESTORE_GUARD_TEST"
    }
  ],
  "overallResult": "PARTIAL",
  "rawDataInEvidence": false,
  "limitations": [
    "No assertion of physical erasure across broker segments",
    "No assertion of real vendor backup deletion"
  ]
}
~~~

### 31.1. Why Is Overall PARTIAL?

The source record and cache have evidence, while Kafka, DLQ, mock vendor, and backups have not reached the same claim level. Never flatten disparate states into a boolean `deleted=true`.

### 31.2. Outcomes Must State Verification Methods

A VERIFIED status is meaningless without recording the verifier, permissions, sink location, timestamp, source/policy versions, and method. Report UNKNOWN whenever access or tooling lacks inspection capability.

### 31.3. Report Compliance Against Approved Policies, Not Guesswork

If a backup may validly persist under a recovery obligation until a later timestamp, it is **compliant yet not erased**. Reports must evaluate **compliance by sink/purpose** separately from **physical data existence**.

## 32. Pseudocode: End-to-End Retention and Verifier

~~~text
planRetention(recordRef, policyRef, actor):
    identity = verifyAuthorizedMaintenanceWorkload(actor)
    policy = retentionRegistry.requireCurrentApproved(policyRef)
    source = trustedInventory.requireScopedRecord(recordRef)
    requireClassificationAndPurpose(source, policy)

    trigger = sourceLifecycle.requireTrustedTrigger(source, policy)
    expiry = calculateExpiryPerReviewedTimeSemantics(
        trigger, policy.durationOrCalendarRule
    )
    hold = holdAuthority.requireCurrentScopedDecision(source)

    if triggerUnknown or policyUnknown or holdUnknown:
        auditSafeMetadata("REVIEW_REQUIRED")
        return REVIEW_NO_DELETE

    if hold.active or otherPreservationObligationExists(source):
        restrictDisallowedProcessingPurposes(source)
        return PRESERVE_UNDER_APPROVED_OBLIGATION

    if now < expiry:
        return KEEP_BEFORE_EXPIRY

    restrictUseForExpiredPurpose(source)
    return ELIGIBLE_FOR_SCOPED_DISPOSAL

disposeWithVersionGuard(candidate, actor):
    requireAuthorizedWorkloadAndExactSinkScope(actor)
    state = sourceAuthority.requireFreshLifecycleState(
        candidate.recordRef, candidate.sourceVersion
    )

    if state.versionMismatch or state.applicableHold:
        auditSafeMetadata("STATE_CHANGED_NO_DELETE")
        return RECHECK_REQUIRED

    markPendingAtomicallyIfStillEligible(candidate)
    createIdempotentPerSinkCleanupTasks(candidate)
    return REQUESTED_NOT_VERIFIED

verifyCopyDisposal(copyRef, approvedVerifier):
    requireScopedVerifierPermission(approvedVerifier, copyRef)
    observation = sinkSpecificVerificationMethod(copyRef)

    if observation.insufficient:
        return UNKNOWN_WITH_OWNER
    if observation.restrictedButBytesMayRemain:
        return USE_RESTRICTED_OR_RETENTION_PENDING
    if observation.methodProvesAbsenceWithinScope:
        return VERIFIED_ABSENT_FOR_SCOPE
    return PARTIAL_WITH_LIMITATIONS

restoreHistoricalBackup(backupRef):
    isolateEnvironmentBeforeConsumersStart()
    restoreApprovedSnapshot(backupRef)
    latest = authoritativeLifecycleLedger.requireCurrent()
    blockStaleUpsertsAndDisallowedProcessing(latest)
    reapplyCurrentHoldDeletionAndVersionRules(latest)
    verifySyntheticReappearanceTests()
    onlyThenReleaseApprovedConsumers()
    reportPerSinkEvidenceAndUnknownBackups()
~~~

### 32.1. Never Use Pseudocode to Assume Universal Erasure

Each sink carries its own semantics: PostgreSQL row absence, Kafka segment cleanup, S3 version expiry, and vendor attestations provide different levels of certainty. Verifiers and test statuses must reflect these differences.

### 32.2. Retention Jobs Must Not Introduce Oversharing

To purge copies, the coordinator does not need to emit full customer profiles on a new topic. Pass minimal scoped refs and approved recipient/data classes—never broadcast original deleted payloads "to assist deletion."

### 32.3. Reopen, Hold, and Purpose Are Dynamic

A fresh source event can alter eligibility between scan and mutation; rely on version guards and trusted re-evaluation rather than snapshots captured when the candidate list was built.

## 33. Property-Based and Metamorphic Retention Tests

Instead of testing only a few static dates, generate diverse synthetic time/hold/source sequences to uncover flaws.

### 33.1. Useful Invariants

- **Not-before invariant:** Absent another authorization/hold rule, no record before expiry is purged on a time basis.
- **Hold safety:** While a valid hold is active, no destructive disposition occurs outside permitted scope.
- **Monotonic overdue time:** Given unchanged trigger/policy/hold, a record eligible at T does not revert to NOT_DUE at T+delta.
- **No accidental extension:** Unrelated updates never reset T0 unless policy permits.
- **Tenant isolation:** A lifecycle event in tenant A never deletes a record in tenant B.
- **Version safety:** A stale job from v19 never deletes a source updated to v20.
- **Idempotent retry:** Repeated disposal requests never corrupt state or cause duplicate out-of-contract vendor side effects.
- **Restore barrier:** Old snapshots never reactivate deleted sources.
- **Per-copy accounting:** Never flip UNKNOWN → VERIFIED simply because source cleanup passed.

### 33.2. Property-Based Pseudocode

~~~text
for_each_generated_synthetic_record:
    assume(validApprovedFixedDuration)
    nowBefore = expiry - randomPositiveSmallDuration
    nowAt = expiry
    nowAfter = expiry + randomPositiveDuration

    assert decide(nowBefore, noHold) == KEEP_BEFORE_EXPIRY
    assert decide(nowAt, noHold) == ELIGIBLE_FOR_DISPOSAL
    assert decide(nowAfter, noHold) == ELIGIBLE_FOR_DISPOSAL
    assert decide(nowAfter, activeHold) == PRESERVE_UNDER_HOLD
    assert decide(nowAfter, unknownHold) == REVIEW_MISSING_CONTEXT

for_each_source_event_permutation:
    apply currentHighestTrustedVersion
    assert staleDeleteCannotOverrideNewerPreservationState
    assert staleUpsertCannotReanimateDeletedState
~~~

### 33.3. Never Turn Random Data into Raw PII

Generators emit synthetic IDs, safe timestamps, and fake notes/contacts—never copy production rows for "realistic randomness." Report only safe fixture refs.

### 33.4. Metamorphic Tests for Policy Changes

- When policy expiry is legitimately extended and holds remain unchanged, records not yet past the new deadline must not be purged early.
- When durations shrink with approval, pending copies re-evaluate without breaking active holds.
- When a recipient is revoked, future exports fail even if the source record persists.
- When source classification rises from INTERNAL to SENSITIVE, downstream copies trigger review instead of keeping old TTLs blindly.

### 33.5. Generators Also Need Business Realism

Random past timestamps alone do not model reopened cases, retroactive legal holds, vendor lag, or overlapping purposes. Pair generated boundary checks with **scenario/state-machine tests**.

## 34. Monitoring, SLOs, and Testing the Retention System Itself

Retention cleanup can report "running" while quietly skipping assets, holds, replicas, or vendors; observability must track **policy compliance, backlogs, dispositions, and evidence quality**—not merely scheduler heartbeats.

### 34.1. Metrics Should Use Standardized Low-Cardinality Labels

~~~text
retention_eligibility_decisions_total{
  service="booking-cleaner",
  sink_type="postgres",
  policy_code="booking-records",
  decision="eligible"
} 18

retention_disposal_requests_total{
  sink_type="object_storage",
  outcome="requested"
} 12

retention_copy_status{
  sink_type="vendor",
  status="unknown"
} 3

retention_job_runs_total{
  job="booking-retention",
  outcome="completed"
} 47
~~~

These counts are **illustrative only**. Never place emails, customer IDs, full object keys, raw free text, or tokens into metric labels. Linkable refs belong in restricted case stores.

### 34.2. Key SLIs

| SLI/KPI | Meaning | Pitfall to Avoid |
|---|---|---|
| Policy coverage | Owned assets with approved retention contracts / known assets | Incomplete discovery yields false 100% |
| Trusted trigger completeness | Records with verified T0 | Never default to createdAt |
| On-time use restriction | Expired-purpose accesses blocked on time | Do not equate with physical deletion |
| Eligible cleanup backlog | Qualified records/copies still pending | Exclude valid holds |
| Premature deletion incidents | Records wiped before policy/hold allows | Track by severity, not count alone |
| Batch disposition success | Properly scoped mutations completed | Does not prove vendor completion |
| Hold exclusion accuracy | Active holds never deleted | Unknown holds must trigger review |
| Per-sink evidence coverage | Known sinks have verified/partial statuses | "Verified" requires a documented method |
| Backup restoration guard | Restore tests apply current policy | Does not prove backup bytes gone |
| Vendor response backlog | Requests awaiting attestation | ACK differs from erasure |
| Unknown-copy age | Unresolved copy inventory gaps | Zero may simply reflect missing inventory |
| Retention configuration drift | Time/size/queue configs diverging from contract | Provider defaults are not legal policies |
| Test cleanup coverage | CI/temp files/volumes follow lifecycle | Synthetic artifacts need cleanup too |
| QA negative test health | Known faults caught by tests | Blocked tests must never report pass |
| Job retry/error rate | Faulty janitor/disposal pipeline | Never debug using full payloads |

### 34.3. Heartbeats Do Not Measure Correctness

A scheduler emitting **job completed** may delete zero rows due to a broken T0 query. Combine synthetic known-eligible records or controlled positive-control paths with counters for `candidateCount`, `heldExcluded`, `versionConflict`, `dispatched`, `verified`, and `unknown`.

### 34.4. Thresholds Require Authority

Never arbitrarily declare "backlog > 7 days violates policy" for every class. SLOs for **use restriction, disposal windows, backup rotation, and attestations** must derive from approved policy. Even `affectedCount=1` can be high severity if a held record was prematurely deleted.

### 34.5. Alerts/Incidents Must Not Propagate Data

Cleanup failure alerts need `policyRef`, `batchRef`, `sinkType`, `errorCode`, safe counts, and owner/runbook—never email lists or raw record payloads pushed into paging, Slack, or JUnit output.

### 34.6. Monitor the Monitor

If collectors go offline, cleanup may limp along without evidence. Report unknown/missing telemetry rather than treating silence as healthy. Synthetic canary tests need positive controls proving collectors ingest safe events.

## 35. Threat Model for Retention Testing

Retention defects can cause **premature data loss**, **over-retention**, **continued unauthorized use**, **resurrection of stale records**, or **leaks through audit evidence/QA**.

| Failure/Threat | Root Cause | Test or Control |
|---|---|---|
| Premature purge | Wrong cutoff `>` vs `>=`/timezone | Before-at-after tests |
| Over-retention | Wrong trigger; janitor dead | Trusted trigger and backlog |
| Indefinite retention reset | Updating `updatedAt` on every read | T0 change policy tests |
| Wrong calendar math | 180d used instead of 6 months | Period/DST/month-end tests |
| Clock skew | App/DB clocks out of sync | Trusted instant boundary |
| Hold ignored | Batch reads stale hold state | Version/transaction checks |
| Overbroad hold | Treats all rows as held | Exact-scope negative tests |
| Hold release race | Cleanup acts on stale event | EffectiveAt/version checks |
| Secondary obligations ignored | Inspects primary purpose only | Multi-purpose policy tests |
| Cross-tenant purge | Missing WHERE tenant guard | Synthetic A/B and RLS tests |
| FK cascade early delete | Dependent retention differs | FK/cascade fixture tests |
| Partition drop wipes unexpired rows | Mixed-retention partition | Partition eligibility tests |
| Replica serves stale data | Replication lag | Freshness/current-state gate |
| Sliding cache TTL extends forever | Reads refresh TTL | Repeated-access expiry tests |
| Search/RAG chunk keeps deleted note | Missing delete propagation | Chunk/source lineage tests |
| Kafka replays stale event | Append-only log | Deletion/version guard |
| Misunderstood Kafka compaction | Tombstones are not instant | Broker evidence limitations |
| Infinite RabbitMQ requeue | Poison message | Bounded retry/owner/TTL |
| SQS visibility treated as delete | Misunderstood semantics | Receive/delete tests |
| DLQ outlives main topic | Independent retention | Per-queue lifecycle |
| Logs/APM keep request bodies | Verbose error logger/agent | Safe logging and expiry |
| CI artifacts keep raw dumps | Failed test/debug bundles | Synthetic fixtures/teardown |
| S3 delete marker leaves old versions | Versioning active | Version-aware validation |
| Cold archive treated as erased | Tier transition | Presence/disposition check |
| Immutable backup purged over hold | Excessive cleanup authority | Object lock/hold test |
| Restore revives deleted record | Old snapshot | Restore barrier/version ledger |
| Vendor retains data | HTTP ACK misread as erase | Recipient evidence review |
| Raw BI staging lingers | Only final CSV deleted | Source/export inventory |
| Stable hash outlives purpose | Pseudonym misclassified | Linkability/retention check |
| Model embeddings retain history | Source delete not propagated | AI lineage/prompt/cache |
| Janitor crashes post-mark | No retries/outbox | Idempotency/resumption |
| Duplicate broker/vendor calls | Missing idempotency | Provider behavior tests |
| Job logs raw deleted records | Debugging shortcut | Metadata-only evidence |
| Wrong-role query verifier | RLS yields false absence | Authorized positive control |
| Registry defaults on UNKNOWN | Missing governance | Fail-safe review |
| Erasure claimed without backup proof | Overstatement | Per-sink evidence semantics |
| Operator runs live production purge test | Unauthorized destructive action | Isolated-only execution |
| Flaky CI time travel | `Thread.sleep`/host clock edits | Injected `Clock` |
| Metric labels expose PII | Observability self-leak | Cardinality allowlists |

### 35.1. Scope Every Threat Precisely

Never conflate "DB DELETE succeeded" with "vendor copy deleted." Each boundary requires its own mechanism, owner, and verification. Where brokers forbid per-message deletion, enforce **minimal upfront events + retention policies + replay/use suppression** rather than making impossible promises.

### 35.2. Severity Is Not Just Record Count

Deleting one legally held record can trigger severe consequences; exposing one secret in vendor logs is high risk regardless of volume. Rate severity by classification, obligations, actors, availability, exposure, persistence, and evidence.

### 35.3. Potentially Hazardous Tests

Never run destructive race tests in production or plant real secrets/PII as canaries. Confine validation to isolated synthetic environments, controlled approved restores, and policy reviews.

## 36. Matrix of 100 Retention Test Scenarios

These tests employ **synthetic fixtures, fake clocks, properly scoped approvals, and mocks for external sinks**. Passing requires positive controls and verified checks in the documented environment.

| ID | Test Scenario | Expected Outcome |
|---|---|---|
| T01 | Source asset lacks retention owner | REVIEW/coverage gap |
| T02 | Data class UNKNOWN | No guessed default expiry |
| T03 | Missing `purposeRef` | RESTRICT/REVIEW |
| T04 | Untrusted T0 trigger | No destructive cleanup |
| T05 | Non-existent retention policy version | BLOCK/REVIEW |
| T06 | New PII field added to schema | Policy review before copying |
| T07 | New recipient applies different retention | Data sharing review |
| T08 | Two purposes on one record with distinct obligations | No arbitrary blanket delete |
| T09 | Aggregate potentially linkable | Classification review |
| T10 | Encryption claimed as retention substitute | Claim rejected |
| T11 | `now = T_exp - 1ns` | Preserve before expiry |
| T12 | `now = T_exp` | Expired per reviewed boundary semantics |
| T13 | `now = T_exp + 1ns` | Eligible if unheld/no duties |
| T14 | Code uses `>` instead of `>=` | Boundary regression fails |
| T15 | PostgreSQL truncates nanoseconds | Precision-aware test |
| T16 | Local midnight `Asia/Ho_Chi_Minh` | Exact UTC instant |
| T17 | DST spring-forward day | Calendar vs. duration accurate |
| T18 | DST fall-back day | No duplicate/ambiguous cutoff |
| T19 | Leap day Feb 29 trigger | Reviewed calendar rule |
| T20 | Jan 31 + 1 calendar month | Reviewed month-end semantics |
| T21 | Client submits fake `occurredAt` to extend retention | Server trusted trigger wins |
| T22 | Delayed ingestion timestamp | Event vs. processing-time policy |
| T23 | App `Clock` and DB `NOW()` diverge | Time-source contract/alert |
| T24 | Cleanup scheduler runs late | Expired-purpose access restricted |
| T25 | Cleanup job triggers early | No premature disposal |
| T26 | Active legal hold past expiry | Preserve |
| T27 | Hold unknown due to service outage | REVIEW, no destructive assumption |
| T28 | Hold inapplicable to this record | Does not blanket-block others |
| T29 | Two overlapping holds | Preserve until all applicable duties clear |
| T30 | Hold released prior to expiry | Re-evaluate, keep until deadline |
| T31 | Hold released past expiry | Re-evaluate all other obligations |
| T32 | Hold applied between scan and delete | Version/transaction guard blocks |
| T33 | Duplicate hold-release event | Idempotent and scoped |
| T34 | Retention-only record queried by marketing | Purpose gate denies |
| T35 | Janitor account lacks authorization | No destructive operation |
| T36 | DB row soft-deleted | Never claimed physically erased |
| T37 | Soft-deleted row still served to reporting | Access-restriction regression |
| T38 | Hard DELETE committed | Scope-limited DB absence only |
| T39 | RLS hides persisting row from verifier | UNKNOWN, not deleted |
| T40 | Partition mixes expiry horizons | Cannot drop entire partition |
| T41 | Partition includes held record | Hold-safe partition strategy |
| T42 | FK cascade would delete preserved child | Block/review dependency |
| T43 | Concurrent UPDATE bumps source version during scan | Re-check guard |
| T44 | Two janitors pick same row | Lease/locking/idempotency |
| T45 | Job crashes post-PENDING mark | Safe recovery and retry |
| T46 | Job crashes post-vendor request | Unknown outcome reconciliation |
| T47 | Duplicate cleanup request | Idempotent per sink |
| T48 | Batch pagination skips record | Coverage/aggregate test fails |
| T49 | New record inserts during scan | No accidental deletion |
| T50 | Dry run reports 0 because fixture missing | Positive control fails |
| T51 | Redis sliding TTL refreshes on read | No unjustified lifetime extension |
| T52 | Source corrected, cache serves old contact | Invalidation/version gate |
| T53 | Expired cache key physically resident | Scoped logical vs. physical evidence |
| T54 | Tenant A cache event evicts tenant B key | Isolation deny |
| T55 | CDN serves stale response post-revoke | Current auth/expiry enforced |
| T56 | Search index retains deleted note | Derived cleanup finding |
| T57 | RAG chunk holds multi-source PII | Lineage/deletion review |
| T58 | Embedding labeled anonymous without check | Linkability/classification check |
| T59 | BI materialized view stale post-delete | Refresh/use restriction |
| T60 | Analytics needs aggregates yet raw staging persists | Source minimization fail |
| T61 | Kafka consumer offset committed | Not broker record erasure |
| T62 | Kafka compacted tombstone just published | Retention/compaction pending |
| T63 | Kafka retry topic retains old event | Separate policy verification |
| T64 | Kafka redrive post-source deletion | Current-version gate suppresses |
| T65 | RabbitMQ ACK succeeds | Not universal physical erasure |
| T66 | RabbitMQ TTL routes message to DLQ | DLQ lifecycle tracked |
| T67 | RabbitMQ poison message loops forever | Bounded retry/owner failure |
| T68 | SQS `ReceiveMessage` then visibility expires | Duplicate/retention handling |
| T69 | SQS `DeleteMessage` returns success | No vendor/backup erasure claim |
| T70 | SQS DLQ retention exceeds main queue | Per-queue owner/retention review |
| T71 | Local logs rotate, APM still keeps bodies | Log copy review |
| T72 | Trace baggage leaks stale customer ID | Telemetry minimization fail |
| T73 | Security audit holds dedicated approved retention | Preserve for independent purpose |
| T74 | CI JUnit report contains synthetic token marker | QA artifact retention |
| T75 | Preview teardown leaves DB volume behind | Cleanup PARTIAL |
| T76 | S3 delete writes versioned delete marker | Older versions accounted for |
| T77 | Object moved to archive tier | Not ERASED |
| T78 | S3 Object Lock/hold rejects delete | Honor preservation |
| T79 | Object replicated to secondary region | Regional copy review |
| T80 | Export file deleted yet downloaded by user | Client-copy limitation |
| T81 | Backup snapshot captures deleted source row | Pre-reopen restore guard |
| T82 | Restore replays stale Kafka upsert | Deletion/version barrier |
| T83 | WAL holds historical bytes post-SQL DELETE | No physical wipe claim |
| T84 | Immutable backup outlives source expiry | Approved backup policy/UNKNOWN |
| T85 | DR operator can browse full raw DB | Restricted access review |
| T86 | Vendor returns HTTP 202 to delete call | REQUEST_ACCEPTED only |
| T87 | Vendor attestation covers active store only | Backup/subprocessor UNKNOWN |
| T88 | Vendor lacks per-record purge API | Contractual limitation/review |
| T89 | Email corrected yet stable hash lingers downstream | Pseudonym lifecycle |
| T90 | Small-group aggregate remains linkable | Risk/retention review |
| T91 | Fake Clock detects faulty cutoff | Unit boundary fails on mutation |
| T92 | Contract updated yet tests check stale T0 | Policy-version gate |
| T93 | Sensor offline yielding zero cleanup alerts | BLOCKED/UNKNOWN, not PASS |
| T94 | Test fixture never seeded | Positive control required |
| T95 | Production dump used as QA fixture | Test-data governance fail |
| T96 | Sloppy integration test purges held data | Safety gate must prevent |
| T97 | Job dumps full email list into alert | Evidence minimization fail |
| T98 | Record absent yet DLQ uninspected | Overall PARTIAL |
| T99 | 99 tests pass, one premature-delete test fails | Release blocked by critical finding |
| T100 | Source/Redis verified, vendor/backup unknown | Honest per-sink PARTIAL status |

### 36.1. Grouped Test Coverage

**T01–T10:** Policy, data classification, purpose, and inventory.  
**T11–T25:** Clocks, cutoffs, calendar/DST, trigger trust, and scheduling.  
**T26–T35:** Legal holds, retention-only, concurrent updates, and authority.  
**T36–T50:** PostgreSQL, partitions, RLS, transactions, batching/retries.  
**T51–T60:** Caches/search/BI/RAG, derived data, cross-tenant boundaries.  
**T61–T70:** Kafka/RabbitMQ/SQS, retries, tombstones, DLQs.  
**T71–T80:** Logs/APM, CI, object storage versions, exports.  
**T81–T90:** Backups/restores, vendors, pseudonyms, aggregates.  
**T91–T100:** QA/metrics safety, policy versions, evidence completeness.

### 36.2. Sample Test Execution Record

~~~text
TEST_ID: T32
ENVIRONMENT: isolated-postgresql-integration
DATA: synthetic booking record, sourceVersion=19
POLICY: TEST_BOOKING_RETENTION_V1
STEPS:
  1. Verify record exists and is eligible before concurrency event
  2. Apply approved synthetic hold, update sourceVersion to 20
  3. Let janitor conditional mutation attempt with expected version 19
EXPECTED: affected rows = 0, no downstream destructive dispatch
OBSERVED: conditional mutation rejected old version
RESULT: PASS_FOR_TESTED_DB_TRANSACTION
LIMITATIONS: vendor cleanup, backup copies and production roles not tested
~~~

### 36.3. Passing Tests Require Positive Controls

If a record was never seeded, PostgreSQL `DELETE` touching 0 rows can still fool preservation assertions. Query the synthetic record under an authorized verifier before advancing the clock. If a mock vendor never received a request due to network failure, asserting absence of forbidden content cannot PASS.

### 36.4. Avoid Raw Production Data

Canaries use synthetic fake identifiers—never copy historical user records or live secrets into CI/test topics. Where an organization genuinely needs a production-derived subset under policy, enforce dedicated authorization, minimization, test-environment controls, and retention.

### 36.5. Never Treat One Test as Proof of Everything

T12 passing on a pure evaluator does not verify DB SQL, Kafka cleanup, or vendor backups. Even 100 tests might omit mobile downloads, unowned shadow ETLs, or cross-region copies; report coverage denominators and unknowns.

## 37. Incident Runbooks for Retention Test Failures

Retention defects can inflict irreversible data loss or violate processing restrictions. Never patch over them with **DELETE all**, disabling hold checks, or granting broad DBA accounts. Distinguish **synthetic test bugs**, **verified production incidents**, and **potential risks needing triage**.

### 37.1. Runbook A — Job Deletes Data Prematurely

**Signals:** Boundary JUnit test fails, janitor selects future-expiry rows, or production metadata reveals early purging.

1. Restrict/pause only the affected cleanup job or destructive path per authorization and incident policy.
2. Record safe `batchRef`, `policyRef`, `sourceVersion`, cutoff, affected counts, and environment.
3. Never dump raw deleted rows into incident chats.
4. Inspect T0 trigger, fixed-duration vs. calendar rule, timezone, and precision.
5. Check hold/secondary purpose duties, DB transactions, partition boundaries, and FK cascades.
6. Assess real production impact via authorized audit/backup evidence; test failure alone does not prove production loss.
7. Fix the calculator/eligibility query and guard against approved policy.
8. Run synthetic before/at/after, calendar, hold, and concurrency negative tests.
9. If restore is warranted, apply current deletion/consent/hold ledgers before reopening consumers to prevent stale PII resurrection.
10. Document incident outcome, affected sinks, unknowns, recovery assumptions, and review sign-off.

### 37.2. Runbook B — Job Retains Overdue Data Due to Wrong Trigger

1. Check data-owner-approved T0, expiry rule, and policy version.
2. Investigate scan criteria, scheduling cadence, failed batches, and backlog.
3. Separate **ongoing expired-purpose usage** from **bytes awaiting cleanup**.
4. Restrict unauthorized purpose usage immediately per policy without waiting on the janitor.
5. Map affected sources, caches, BI, logs, DLQs, and vendor copies for the impacted category.
6. Fix trigger derivation/expiry math in the trusted source.
7. Backfill dispositions via a scoped approved plan—never blindly wipe all rows.
8. Add tests covering event vs. ingestion time, `createdAt` vs. `closedAt`, and unrelated updates.
9. Monitor overdue backlogs with explicit owners, SLOs, and per-sink statuses.
10. Report evidence and limitations without claiming full erasure from one batch success.

### 37.3. Runbook C — Legal Hold Bypassed

1. Halt destructive workflows touching the suspected hold scope.
2. Confirm `matterRef`, hold `effectiveAt`, record scope, authorization, and registry version.
3. Inspect races between candidate selection and `DELETE`, stale caches, or hold-service outages.
4. Verify whether rows were actually deleted or merely marked; preserve evidence under authority.
5. Never apply global admin purges or disable constraints for quick fixes.
6. Reconcile parallel legal/contractual obligations and processing restrictions.
7. Enforce atomic version/hold guards at mutation boundaries.
8. Test active holds, unknown holds, wrong-scope holds, releases, overlapping holds, and concurrency.
9. Audit derived/replicated copies without letting holds authorize marketing processing.
10. Document per-sink verification and review with legal/records authorities.

### 37.4. Runbook D — Source Deleted Yet Redis/Search Still Serves Data

1. Confirm source correction/deletion version and active purpose.
2. Restrict stale read paths or route to the authoritative source where needed.
3. Check cache keys/TTLs/sliding refreshes, index lineage, and reindex pipelines.
4. Never paste old/new emails into logs.
5. Invalidate scoped keys/index chunks per approved operations—avoid flushing all production caches arbitrarily.
6. Test tenant A/B isolation, late deliveries, and replica lag.
7. Inspect RAG prompts/contexts and vendor/model copies fed via search.
8. Record `USE_RESTRICTED`, `INDEX_REFRESHED`, or `UNKNOWN` per evidence.
9. Add version-aware cache/consumer tests.
10. Review data classification of stale derivatives.

### 37.5. Runbook E — DLQ/Retries Outlive Main Queue

1. Inventory main topics, retry/DLQ queues, connectors/mirrors, and broker backups.
2. Check classification of original values, keys, headers, and exception metadata.
3. Never download raw DLQ payloads onto personal laptops for triage.
4. Verify broker-specific TTLs, compaction, queue expiry, and redrive behavior.
5. Block redrive whenever source purpose/revocation/deletion state is invalid.
6. Assign approved retention per copy, owners, and hold obligations.
7. Implement bounded retries, restricted DLQs, and metadata-only error logs as required.
8. Test synthetic poison messages, source corrections, replay/restores, and ACLs.
9. Dispose within exact sink capabilities—never call ACKs/offsets physical erasure.
10. Document copy statuses, unknowns, owners, and review dates.

### 37.6. Runbook F — Old Object Versions Persist After Current Key Deletion

1. Determine bucket/region/object classification and versioning settings.
2. Distinguish delete markers, noncurrent versions, archive tiers, incomplete uploads, and replicas.
3. Check Object Lock/WORM/legal holds prior to any mutation.
4. Never rely on `ListObjects` under an under-privileged role to prove version absence.
5. Test isolated versioned buckets with synthetic objects and expected lifecycle transitions.
6. Account for CDN/download copies, export links, and issued vendor transfers.
7. Review lifecycle rules, replication, and cross-account grants.
8. Execute only owner/retention-approved disposals.
9. Verify exact provider/version/method and document limitations.
10. Record per-version/sink evidence without claiming client devices are wiped.

### 37.7. Runbook G — Backup Restore Resurrects Deleted Data

1. Isolate restored DBs/indexes/brokers from APIs and external side effects.
2. Identify snapshot timestamp, `sourceVersion`, and current trusted deletion/hold ledger.
3. Check stale records, cached views, old Kafka upserts/retries, and vendor dispatches.
4. Apply current lifecycle restrictions/corrections before enabling consumers.
5. Prevent stale versions from overwriting newer tombstones.
6. Test synthetic deleted record v22 vs. snapshot v19 alongside active held rows.
7. Never assume restored visibility legally requires wiping physical backups immediately.
8. Verify scoped use suppression, index/cache purging, and backup retention policies.
9. Secure DR/data-owner sign-off before controlled reopening.
10. Record which copies remain stored-yet-restricted vs. disposed.

### 37.8. Runbook H — CI/Test Artifacts Contain Production-Derived Data

1. Restrict affected CI artifacts, preview environments, and access per incident approval.
2. Trace provenance: raw dump, masked subset, screenshot, JUnit XML, or DB volume.
3. Never copy full production dumps into chats, tickets, or local laptops for triage.
4. If live secrets leaked, follow revocation/rotation workflows.
5. Audit runners, caches, artifacts, buckets, logs, backups, and external scanning tools.
6. Replace with synthetic fixtures or approved transformations.
7. Clean up copies within retention/hold rules; verify success and failure teardown paths.
8. Add provenance gates, artifact scanning, and CI role separation.
9. Close against verified methods and unreached copies.
10. Review test-data permissions/restrictions with privacy/security owners.

### 37.9. Runbook I — Vendor Confirms DELETE Without Backup Evidence

1. Identify contract, processors/subprocessors, data categories, and source/recipient refs.
2. Separate accepted requests, active-store deletion, backups/archives, and support logs.
3. Never equate HTTP 200/202 or an email "received" with verified all-copy deletion.
4. Request contractual evidence/attestations within authorized timeframes.
5. Halt future out-of-purpose transfers during investigation where warranted.
6. Audit local retry/queue/cache/export copies independently.
7. If the provider cannot purge per record, evaluate limitations and approved retention.
8. Test fake vendor adapters for retries, timeouts, and duplicate deletes.
9. Assign owners to unknown backup/subprocessor statuses.
10. Report `PARTIAL` or `ACKNOWLEDGED_NOT_VERIFIED` instead of false `COMPLETED`.

### 37.10. Runbook J — Cleanup Job Succeeds Yet Telemetry Sensors Collect No Evidence

1. Inspect actual scheduler runs, DB mutations, and job status rather than trusting heartbeats alone.
2. Inspect metrics/event exporters, collector health, dropped events, and rule names.
3. If the verifier lacks access, record UNKNOWN instead of VERIFIED.
4. Run synthetic known-positive and known-negative tests with collector positive controls.
5. Never enable raw PII body logging "to compensate for missing observability."
6. Separate data disposition correctness from telemetry gaps.
7. Reconcile pending items inside the idempotent lifecycle journal.
8. Review unverified per-sink copies instead of resetting all statuses.
9. Fix metrics/alerts and add sensor-off tests.
10. Log monitoring outage windows alongside unverified claims.

### 37.11. Sample Incident Conclusion

> The retention batch was patched to validate trusted expiry, current `sourceVersion`, and approved holds before mutation. Verified using synthetic PostgreSQL integration tests across before/at/after cutoffs and concurrency races. Cache tests verified key invalidation within scope; Kafka DLQ, production object versions, and vendor backups still lack full evidence. No basis exists to claim all copies are physically erased. **STATUS=PARTIAL_WITH_OWNER_AND_REVIEW.**

## 38. Case Study: End-to-End Retention Testing for a Scheduling Platform

**Hypothetical Architecture:** Spring Boot Booking API, PostgreSQL primary/read replica, Redis, Kafka outbox + DLQ, object storage for CSV exports, BI warehouse, RAG support search, notification vendor, and CI environments. **Multi-tenant** data governed by purpose-specific retention contracts.

### 38.1. Synthetic Source Tables

~~~text
bookings(
    booking_ref,
    tenant_ref,
    customer_ref,
    status,
    closed_at,
    source_version,
    contact_email,
    support_notes
)

retention_decisions(
    safe_record_ref,
    purpose_ref,
    policy_ref,
    trigger_at,
    expiry_at,
    latest_source_version,
    disposition,
    updated_at
)

data_holds(
    hold_ref,
    scoped_record_ref,
    effective_from,
    released_at,
    authority_ref
)

export_jobs(
    export_ref,
    approved_fields_ref,
    purpose_ref,
    recipient_ref,
    created_at,
    state
)
~~~

A hold is never just a boolean; production tables require constraints, authorization, overlapping scopes, and trusted effective-time semantics.

### 38.2. Distinct Business Purposes

| Consumer/Use Case | Needed Fields | Illustrative Retention Trigger |
|---|---|---|
| Booking API | Current booking status and owner-permitted data | Trusted booking lifecycle |
| Reminder service | Current approved contact at delivery time | Reminder completion/valid window |
| Monthly BI | Aggregated day/month/status/counts | Approved report run/dataset lifecycle |
| Support RAG | Case-scoped notes/chunks per ACL | Case lifecycle/source version |
| Security audit | Minimal actor/action/policy refs | Trusted audit event |
| QA | Synthetic fixtures/logs | Test completion |
| Backup/DR | Recovery snapshots | Backup creation/rotation policy |

### 38.3. Simulating a 30-Day Fixture Set

On 2026-11-01 00:00 UTC, synthetic booking A closes. **Test-only duration** 30 days yields example expiry 2026-12-01 00:00 UTC. Create:
- Record A: closed, no hold, before expiry.
- Record B: identical expiry with active legal hold.
- Record C: closed + reopened with newer source version.
- Record D: deleted source record leaving an event in DLQ.
- Record E: separate tenant, authorization boundary.
- Record F: corrected at `sourceVersion` 22 while cache/index still hold v19.
- Export G: file containing current and older object versions.
- Vendor H: fake deletion request returning 202 Accepted.

### 38.4. E2E Flow

~~~mermaid
sequenceDiagram
    participant QA as JUnit/Test harness
    participant P as Retention policy
    participant DB as Synthetic PostgreSQL
    participant J as Janitor
    participant C as Cache/Search
    participant Q as Broker/DLQ
    participant V as Mock vendor
    participant E as Safe evidence store

    QA->>DB: Seed synthetic records A-F
    QA->>P: Load approved test policy + fake clock
    QA->>J: Run before expiry
    J->>DB: Check current trigger/version/hold
    DB-->>J: Preserve A and held B
    J->>E: Safe keep/hold metadata
    QA->>J: Run at expiry
    J->>DB: Recheck A version and no hold
    J->>DB: Mark scoped disposal
    J->>C: Request invalidation by safe ref
    J->>Q: Suppress stale replay / review DLQ
    J->>V: Send scoped fake deletion request
    V-->>J: Accepted, not verified
    J->>E: Per-sink disposition
    QA->>E: Compare actual evidence with oracle
~~~

### 38.5. Bug Scenario 1: Cutoff Off-By-One

The janitor uses **`now > expiresAt`**, leaving record A unrestricted/uncleaned at 00:00. Unit test at exact expiry fails. Fix the comparison and re-run exact boundary, DB microsecond-precision, and long scheduler-delay tests. Never adjust expected results to match the bug.

### 38.6. Bug Scenario 2: Deleting a Held Record

At 00:00, the janitor selects B as eligible; a hold applies between `SELECT` and `DELETE`. Without version/hold guards on `DELETE`, B is lost against policy. Concurrency tests must catch this; enforce conditional mutations and re-check trusted hold authority.

### 38.7. Bug Scenario 3: Stale Contact Lingering in DLQ

Source deleted record D, yet a retry worker redrives an old event and dispatches a reminder to the stale fake contact. Current `sourceVersion`/purpose gates must block transmission; broker/DLQ cleanup follows dedicated policy without claiming Kafka offset commits erase messages.

### 38.8. Bug Scenario 4: Object Versions and Backups

Export G had its current version deleted while older bucket versions persist; DR snapshots still hold row A. Test active API absence alongside object-version inventories and restore barriers independently. Backups may remain valid under recovery policy while still representing existing copies.

### 38.9. Bug Scenario 5: Misinterpreting Vendor ACK

Mock vendor H returns HTTP 202 for deletion. Setting status to `ALL_ERASED` fails the test. Accurate interim status is **`REQUEST_ACCEPTED`**, awaiting contractual attestation/verification.

### 38.10. Post-Fix Verification Output

~~~json
{
  "testRunRef": "booking-retention-case-demo-01",
  "sourcePolicy": "TEST_BOOKING_RETENTION_V1",
  "environment": "isolated-integration",
  "expiryBoundaryTest": "PASS",
  "holdConcurrencyTest": "PASS",
  "sourceVersionRecheck": "PASS",
  "cacheInvalidationTest": "PASS_FOR_TEST_KEY",
  "kafkaReplaySuppressionTest": "PASS_FOR_TEST_CONSUMER",
  "objectCurrentVersionTest": "PASS_FOR_TEST_BUCKET",
  "oldObjectVersions": "PENDING_APPROVED_LIFECYCLE",
  "backupRestoreGuard": "PASS_FOR_ISOLATED_RESTORE",
  "vendorDeleteRequest": "ACKNOWLEDGED_NOT_VERIFIED",
  "productionCopies": "NOT_ASSESSED",
  "overallStatus": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalDataInReport": false
}
~~~

### 38.11. Assessing True Capability

Success does not mean making every record disappear. It means **preserving what must stay, stopping usage when purpose ends, handling copies per local policy, and never fabricating proof**. Under holds and backups, data persistence can fully comply with preservation duties while processing stays restricted.

### 38.12. Re-Review Upon Every Architecture Change

Adding a Kafka DLT, Redis replica, BI export, RAG vector store, cross-region backup, new vendor, or CI artifact archive alters the **retention matrix and test coverage**. Never treat a suite passing on an older topology as valid for a changed one.

## 39. Fifty Common Mistakes When Testing Retention

1. **Assuming retention is a single TTL column across an entire module.**
2. **Defaulting to `createdAt` without verifying the time-zero business trigger.**
3. **Letting `updatedAt` reset expiry on unrelated reads or edits.**
4. **Substituting 180 days for six calendar months without approval.**
5. **Ignoring DST, leap days, and policy timezones.**
6. **Comparing local date strings loosely against UTC instants.**
7. **Skipping exact cutoffs and testing only "days before/days after."**
8. **Changing expected test outcomes to match buggy code.**
9. **Using `Thread.sleep` or host clocks in CI instead of injected `Clock`.**
10. **Ignoring `Instant` nanosecond vs. PostgreSQL microsecond truncation.**
11. **Testing only that expired rows delete while skipping keep assertions on unexpired rows.**
12. **Skipping positive controls so 0-row deletes falsely pass.**
13. **Treating `PENDING_DISPOSAL` as deleted.**
14. **Equating soft delete with physical erasure.**
15. **Treating HTTP 404 from RLS/role denials as proof of deletion.**
16. **Assuming `VACUUM`/SQL `DELETE` erases WAL/backup/snapshot bytes.**
17. **Failing to test both active holds and `UNKNOWN` hold states.**
18. **Assuming legal holds authorize arbitrary marketing/analytics processing.**
19. **Letting one held record freeze an entire partition forever.**
20. **Skipping hold apply/release concurrency right before `DELETE`.**
21. **Overlooking secondary preservation obligations when purging sources.**
22. **Omitting FK cascade/trigger tests that wipe preserved children early.**
23. **Selecting candidates and deleting by ID without re-checking version.**
24. **Skipping multi-worker janitor concurrency and double-processing tests.**
25. **Treating batch job SUCCESS as proof all downstream copies were cleaned.**
26. **Missing new arrivals or late events during partition scans.**
27. **Relying on Redis cache TTLs in place of source retention policies.**
28. **Allowing sliding TTLs to extend lifetimes past approved purposes.**
29. **Omitting search/RAG chunk checks after source corrections/deletes.**
30. **Treating embeddings or stable hashes as anonymous.**
31. **Ignoring raw staging data simply because final aggregates look clean.**
32. **Equating Kafka consumer offset commits with physical broker erasure.**
33. **Assuming Kafka tombstones/compaction wipe all copies instantaneously.**
34. **Treating RabbitMQ ACK or SQS `DeleteMessage` as vendor-side deletion.**
35. **Omitting retry/DLQ topics because the main queue enforces retention.**
36. **Redriving old events post-revocation without a current-policy gate.**
37. **Ignoring source versions/corrections when restoring historical backups.**
38. **Skipping S3 noncurrent versions, delete markers, and cross-region replicas.**
39. **Calling hot-to-cold archive transitions deletion.**
40. **Bypassing immutable holds with admin privileges just to pass a test.**
41. **Assuming local log rotation purges APM, SIEM, and alert tickets.**
42. **Putting raw production PII in CI/test fixtures.**
43. **Neglecting retention for screenshots, JUnit XML, and container volumes.**
44. **Copying raw deleted rows into audit evidence and keeping them indefinitely.**
45. **Using live secrets as detection canaries.**
46. **Treating vendor HTTP 200/202 as verified deletion across all backups.**
47. **Failing to separate access restriction from physical disposition.**
48. **Leaving unknown copies, vendors, or snapshots without owners.**
49. **Reporting 100% PASS when tests are BLOCKED/UNKNOWN or sensors are offline.**
50. **Running unauthorized destructive production purges just to obtain test evidence.**

### 39.1. One Timing Bug Causes Dual Violations

Choosing the wrong time zero can both retain data too long and purge before obligations end. Therefore both **must-retain-before** and **must-restrict/dispose-after** require tests—writing a syntactically valid SQL `DELETE` is nowhere near enough.

### 39.2. Every Transferred Copy Spawns Its Own Obligations

Kafka DLQs, vendor notifications, object exports, and backups hold data with differing semantics. A **source SQL DELETE** is one step in the lifecycle, not proof every copy was handled. Every copy needs scope, ownership, policy, and a verifier.

### 39.3. False Proof Is More Dangerous Than a Failing Test

A report claiming `ALL_ERASED` without access to inspect DLQs, vendors, or backups stops teams from investigating gaps. `UNKNOWN`/`PARTIAL` paired with clear limitations and owners is the accurate report when evidence falls short.

## 40. Practice Labs: Building a Complete Retention Test Suite

**Context:** A multi-tenant Spring Boot platform using PostgreSQL, Redis, Kafka with retry/DLQ, object storage, BI, RAG, and a SaaS provider. Assets span booking records, support notes, export files, audit logs, test artifacts, and backups. No live production schedule is assumed; use an **approved illustrative test policy for the exercises** without imposing its numbers on production.

### Lab 1 — Data Map and Retention Matrix

Draw a data-flow graph spanning source, cache, broker, DLQ, BI, files, logs, vendors, backups, and test artifacts. Assign classification, purpose, T0, expiry authority, hold rules, and copy owner to each node.

### Lab 2 — T0 Tied to Business Events

Given `bookingCreated`, `bookingClosed`, `caseReopened`, `billingCompleted`, and `userUpdatedProfile`, pick T0 from a **predefined policy**, explain why `updatedAt` must not auto-reset expiry, and test delayed/out-of-order events.

### Lab 3 — Fixed Durations and Calendar Periods

Specify expected expiry for a fixed `Duration` rule and a 6-calendar-month rule in a target `ZoneId`. Test month-ends, Feb 29, and DST, documenting inclusive/exclusive semantics.

### Lab 4 — Fake Clock Unit Tests

Use `Clock.fixed` to test `T_exp - epsilon`, `T_exp`, and `T_exp + epsilon` without sleeping. Mutating `>=` to `>` in code must break the test.

### Lab 5 — Legal Hold Precedence

Create synthetic records that are expired yet actively held, unknown-hold, freshly released, and wrong-scope hold. Assert expected PRESERVE/REVIEW/ELIGIBLE verdicts without letting holds unlock analytics usage.

### Lab 6 — Multiple Purposes

One customer record spans booking history, marketing preferences, and minimal security audit. Design field/purpose-specific retention rather than blindly deleting everything or retaining everything for the longest window.

### Lab 7 — PostgreSQL Source SQL

Build a synthetic table with trusted trigger/expiry/version/hold columns. Write candidate `SELECT` and version-guarded conditional `UPDATE PENDING_DISPOSAL`; verify affected rows, positive controls, and timing.

### Lab 8 — Hold Concurrency Race

Simulate a janitor listing record v19 while the hold authority advances it to v20, then let the janitor attempt mutation. Assert zero destructive dispatch and log a safe version-conflict code.

### Lab 9 — PostgreSQL Partitions

Create two partitions containing late-arriving data and a held row. Explain when dropping a whole partition is allowed and how to handle mixed retention. Test boundary timestamps and FK cascades.

### Lab 10 — Multi-Worker Janitor Crashes

Run two synthetic workers over bounded batches with simulated crashes post-mark and post-dispatch. Implement leases, idempotency, retries, safe journals, and reconciliation.

### Lab 11 — Redis TTL and Source Deletion

Store synthetic cached entries using sliding TTLs; prove repeated GETs cannot push lifetime past the approved deadline. Test source corrections/`sourceVersion` and tenant isolation.

### Lab 12 — Search/RAG Cleanup

Create synthetic support notes that are deleted/corrected across multi-chunk/embedding documents. Design lineage, index invalidation, source ACLs, and mock model prompt contracts.

### Lab 13 — Kafka Retention vs. Consumer Offsets

Create main/retry/DLT topics in a test broker. Compare offset commits, topic cleanup, compaction/tombstones, and retrievability per config. Never claim physical backup erasure.

### Lab 14 — RabbitMQ and SQS

Contrast ACK/NACK/requeue, RabbitMQ TTL/DLX, and SQS visibility/`DeleteMessage`/DLQ. Write tests for duplicate delivery, poison messages, and retention state tracking broker-specific semantics.

### Lab 15 — Object Versioning and Archived Files

In an isolated S3-compatible test bucket, upload v1/v2 objects, delete the current key, inspect noncurrent versions and lifecycle metadata. Test Object Lock/holds; never target production buckets.

### Lab 16 — Backup Restore Reappearance

Seed synthetic record v19, delete at v22, restore an old snapshot into an isolated environment. Apply the current deletion ledger, block stale upserts, and keep APIs/consumers closed until verified.

### Lab 17 — Mock SaaS Deletion

Fake vendor accepts deletion with HTTP 202, then simulate completion/timeout/duplicates. Build the state machine (`REQUESTED`/`ACKNOWLEDGED`/`VERIFIED_FOR_SCOPE`/`UNKNOWN`) without hitting live vendors.

### Lab 18 — Logs, APM, and CI Artifacts

Trigger synthetic errors and CI reports to check log rotation, central APM retention, JUnit XML, screenshots, and container volumes. Document artifact owners, TTLs, and teardown.

### Lab 19 — Policy-as-Code YAML

Draft a retention test contract covering data class, purpose, trusted trigger, calendar semantics, preservation, per-sink evidence, unknown handling, and QA artifacts. Never hardcode arbitrary production durations.

### Lab 20 — Property-Based Tests

Generate synthetic instants, durations, and holds to verify no premature deletion, monotonicity, no accidental resets, hold safety, and version guards. State limitations of random tests on legal/timezone edge cases.

### Lab 21 — Negative Tests and Positive Controls

Simulate unseeded fixtures causing `DELETE` affected 0, unauthorized verifiers seeing 404, and downed mock vendor networks failing dispatch. Explain why none may record PASS.

### Lab 22 — Metrics and Alerting

Design low-cardinality metrics for eligible/held/pending/verified/unknown counts, job latency/backlog, and sensor health. Ban customer emails, object keys, and record IDs from labels. Define SLO-backed alerts.

### Lab 23 — Incident Simulation

Pick one scenario: premature purge of a held row, over-retention in a DLQ, or restored deleted records. Write containment, data impact, root cause, copy inventory, remediation, and limitations.

### Lab 24 — 100-Case Test Plan

Select at least 30 scenarios from T01–T100 covering time boundaries, legal holds, DB version races, caches, queues/DLQs, object versions, vendor ACKs, backup restores, CI artifacts, and telemetry gaps. Assign owners, severities, environments, and evidence.

### Lab 25 — Acceptance Memo

Write an executive memo detailing policy/classification provenance, purposes/triggers, retention windows, sink inventory, coverage denominator, synthetic fixtures, results, logical-vs-physical semantics, unknown copies, remediation owners, and release verdict. **Never write "all erased" without evidence.**

### 40.1. Evaluation Rubric

| Group | Pass Criteria |
|---|---|
| Governance | Clear policies, owners, classifications, purposes, and hold authority |
| Time semantics | Trusted T0, cutoffs, timezones, and calendar/DST tested |
| Safety | Before-expiry and held records never purged |
| Disposal | Eligible records handled via proper authorization and state machines |
| Reliability | Concurrency, retries, idempotency, crash windows |
| DB/storage | RLS, partitions, caches, object versions/replicas |
| Brokers | Main/retry/DLQ differentiated, current-state/replay guards |
| Derived data | BI, search/RAG, pseudonyms, logs, and exports |
| Third parties | Approved recipients, ACKs/attestations/unknowns |
| Restores | Reapplied deletions/holds/versions prior to reopening |
| Test quality | Synthetic data, positive controls, deterministic fake clocks |
| Evidence | Per-sink verification, no raw PII, honest limitations |

### 40.2. Safe Testing Boundaries

Never grant full production DBA access to QA, run purges against buckets/backups under holds, or push canaries to unapproved endpoints. **When permissions or policies are missing, record BLOCKED/REVIEW/UNKNOWN rather than forcing destructive actions for a PASS.**

## 41. Retention Testing Acceptance Checklist

This checklist separates **policy/clock, authority, databases/jobs, copies, testing, and evidence**. Mark PASS only once exact environment, identity, policy version, sink, and verifier scope are verified.

### 41.1. Retention Contract and Data Inventory

- [ ] Data assets, sinks, and copies are inventoried with owners and classifications.
- [ ] Each data category links to an approved purpose and retention authority.
- [ ] Trigger T0 is a trusted business event rather than an assumed `createdAt`.
- [ ] Retention duration, inclusive/exclusive cutoffs, and time sources are approved.
- [ ] Calendar periods vs. fixed durations are clearly defined.
- [ ] Unrelated reads/updates do not reset retention.
- [ ] Policy versions and `sourceVersion` preserve lineage/test references.
- [ ] Retention-only/holds separate permission to preserve from permission to process.
- [ ] Overlapping purposes/obligations are evaluated prior to disposal.
- [ ] `UNKNOWN` data classes and missing T0/recipients/owners are never auto-eligible.
- [ ] Derived/pseudonymized/aggregated datasets undergo linkability review.
- [ ] Backups, vendors, cloud regions, and test/CI artifacts carry dedicated policies.
- [ ] Cloud vendor defaults are never mistaken for organizational policy.

### 41.2. Clocks, T0, and Expiry Boundaries

- [ ] Unit tests use injected `Clock` rather than `Thread.sleep` for cutoff verification.
- [ ] `T_exp - epsilon`, `T_exp`, and `T_exp + epsilon` tested.
- [ ] Pre-deadline tests confirm valid records remain preserved.
- [ ] Post-deadline tests verify restriction and disposal within approved windows.
- [ ] Policy-mandated UTC/local timezones tested with accurate `Instant` conversion.
- [ ] DST spring-forward/fall-back transitions tested where applicable.
- [ ] Leap days, month-ends, year-ends, and calendar arithmetic tested.
- [ ] Java `Instant` vs. DB stored timestamp precision verified.
- [ ] Event `occurredAt` vs. `ingestedAt` and delayed/out-of-order events tested.
- [ ] Untrusted client timestamps rejected as T0 unless explicitly authorized.
- [ ] Cleanup cadence/lag measured independently from expiry instants.
- [ ] Host/node timezones never override policy zones.

### 41.3. Holds, Authorization, and Safety

- [ ] Legal holds/preservation obligations have valid authority and scope.
- [ ] Active holds block destructive disposal across the exact covered scope.
- [ ] Hold `UNKNOWN` is never treated as `NONE`.
- [ ] Hold release triggers re-evaluation rather than blind erasure.
- [ ] Overlapping and wrong-scope holds tested.
- [ ] Holds applied between candidate selection and mutation tested.
- [ ] Current `sourceVersion`/`policyVersion` rechecked in DB transactions.
- [ ] Janitor workloads hold scoped privileges rather than blanket read-all DBA roles.
- [ ] Cross-tenant tests prevent cross-tenant purges and verification queries.
- [ ] Soft delete and physical erasure claims remain distinct.
- [ ] Retention-only records are blocked from unauthorized marketing/BI/AI use.
- [ ] Destructive operations are never run on production merely to test.
- [ ] Immutable recovery/held assets are protected from test teardowns.

### 41.4. Databases and Scheduling

- [ ] Candidate selection checks approved expiry, trusted record state, and holds.
- [ ] Conditional UPDATE/DELETE uses appropriate version/eligibility guards.
- [ ] Affected row counts, positive controls, and verifier permissions tested.
- [ ] RLS/view-owner/role behavior tested under real database roles.
- [ ] Mixed PostgreSQL partitions, late events, and FK cascades tested.
- [ ] Multi-worker leases/locks and duplicate batch executions tested.
- [ ] Worker crashes before/after mark, dispatch, and external ACK tested.
- [ ] Cleanup tasks are idempotent; retries never corrupt state.
- [ ] `PENDING_DISPOSAL` is never counted as deleted.
- [ ] Batch logs contain only safe counts, policies, sinks, reasons, and states.
- [ ] Job metrics track overdue backlogs, holds, version conflicts, and unknowns.
- [ ] Dry-run candidate lists reconcile against an independent fixture oracle.
- [ ] Scheduler success is never cited as evidence all copies are handled.

### 41.5. Caches, Messaging, and Derived Data

- [ ] Redis/cache expiry, sliding TTLs, and explicit invalidation verified.
- [ ] Cross-tenant cache keys and `sourceVersion` cannot leak stale data.
- [ ] Search indexes/snippets and BI materialized views track copy retention/lineage.
- [ ] RAG chunks, embeddings, and provider prompts handled upon source deletion.
- [ ] Kafka main/retry/DLQ topics carry per-topic ACLs and retention policies.
- [ ] Kafka offset commits/tombstones/compaction are never equated with immediate erasure.
- [ ] RabbitMQ ACK/NACK/TTL/DLX tested per queue type.
- [ ] SQS visibility/`DeleteMessage`/DLQ semantics tested per provider.
- [ ] Redrive/replay rechecks current source purpose/hold/version.
- [ ] CDC/analytics before/after images never duplicate PII outside purpose.
- [ ] Traces/logs/APM errors omit raw sensitive payloads beyond policy.
- [ ] QA/CI screenshots, reports, volumes, and artifacts enforce cleanup/retention.
- [ ] Derived copies are never marked VERIFIED merely because source `DELETE` passed.

### 41.6. Files, Backups, Vendors, and Restores

- [ ] Current object versions, noncurrent versions, and delete markers distinguished.
- [ ] Cold/archive tier transitions never called ERASURE.
- [ ] Object Lock/WORM/legal hold semantics honored.
- [ ] Cross-region replicas, export recipients, and signed download links covered.
- [ ] Backup snapshots/rotations enforce approved retention and reader ACLs.
- [ ] Restores stay isolated until current lifecycle decisions reapply.
- [ ] Old records cannot be served or replayed unauthorizedly post-restore.
- [ ] WAL/transaction logs/broker replicas document physical disposal bounds honestly.
- [ ] Vendors/subprocessors have data schedules, regions, retention, and owners.
- [ ] Request/HTTP ACKs from vendors never count as verified all-copy deletion.
- [ ] Where vendors forbid per-record deletion, limitations are documented explicitly.
- [ ] Unknown vendor backups and browser downloads retain assigned owners/reviews.
- [ ] Preservation copies are never wiped just to turn a dashboard green.

### 41.7. Verification, QA, and Reporting

- [ ] Every negative assertion pairs with an existing synthetic positive control.
- [ ] Test fixtures are synthetic unless production-derived use is explicitly approved.
- [ ] Fake clocks, fixtures, test topics, and mock vendors stay inside permitted environments.
- [ ] Test reporters omit raw PII, secrets, and full deleted rows.
- [ ] `PASS_FOR_TESTED_SCOPE` states role, sink, method, version, and evaluation time.
- [ ] `BLOCKED`/`UNKNOWN`/`PARTIAL` never roll up as `PASS`.
- [ ] Per-sink states cover `USE_RESTRICTED`, `RETENTION_PENDING`, `VERIFIED_FOR_SCOPE`, and `UNKNOWN`.
- [ ] Audit evidence itself carries ownership, classification, and retention.
- [ ] Coverage tracks data-flow edges/copies and policy categories, not just code lines.
- [ ] Cutoff, hold, version race, retry, restore, and vendor-ACK tests act as regression gates.
- [ ] Monitoring collectors have positive signals/health checks; zero events never implies zero risk.
- [ ] High-severity findings (early deletion, hold breach, secret copy) take priority.
- [ ] Root-cause fixes and historical copy remediation track independently.
- [ ] Data, privacy, legal, security, and vendor owners review policy and scope shifts.
- [ ] Document authoring and subsequent domain QA remain cleanly separated.

**Key Takeaway:** *Test retention* is far more than confirming a job ran after N days. It verifies **which data must stay, for what purpose, from what T0, under which preservation/restriction/deletion rules, and across which copies**. A sound design **never purges early or violates active holds**, **stops processing once purpose expires**, **manages sources and derivatives under per-sink policies**, and **blocks stale data resurrection across replays and restores**. Rely on **fake Clocks, cutoff checks, authorization and version guards, per-sink integration tests, synthetic fixtures, positive controls, idempotency, and observability**. SQL `DELETE` success, Kafka ACKs/offsets, object 404s, and vendor HTTP 200s **never prove all copies were physically erased**. Whenever backups, DLQs, APMs, AI stores, or external recipients remain unverified, report **PARTIAL/UNKNOWN with clear owners and caveats** rather than claiming "all data erased."
