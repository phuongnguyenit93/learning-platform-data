# Integration Testing with Sources, Storage, and Reference Data

A data validation suite can pass every unit test yet still lose records in production: an upstream API returns the same event repeatedly on retries, a database persists half a transaction before a network drop, or a reference table's effective window shifts and invalidates an active merchant code. Therefore, a pipeline reporting `job_status=SUCCESS` is insufficient to conclude that data meets **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

The lesson **"Integration Testing with Sources, Storage, and Reference Data"** belongs to the **Quality Testing** chapter of the **DATA_QUALITY** module. The module emphasizes data profiling, quality rules and metrics, anomaly detection, defective-record handling, pipeline monitoring, and **SQL/Java** controls rather than format checks alone. Here, the focus is proving **components work properly when wired together**, from raw inputs down to the final usable record.

> **Principle:** Integration testing must verify **contracts across boundaries**, data states before and after failures, and reconciliation evidence. **A passing test case may deliberately verify that a record is properly quarantined; that does not mean the batch is READY for every consumer.**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish unit tests, contract tests, integration tests, end-to-end tests, and post-release operational monitoring.
2. Specify boundary contracts across **source adapters**, **storage transactions**, and **reference-data lookups** with grain, versions, timestamps, and owners.
3. Build fixtures featuring **valid duplicate retries**, **payload conflicts**, **missing references**, **expired references**, **NULLs**, and database failures.
4. Reconcile **manifest → raw unique → accepted/quarantine → fact**, avoiding confusing delivery attempts with business events.
5. Verify temporal reference joins over half-open intervals **[valid_from, valid_to)** and snapshots/versions rather than arbitrarily grabbing the latest row.
6. Verify **transaction integrity**, retries/idempotence, concurrent writers, constraints, commits, and rollbacks.
7. Calculate expected counts, matching keys, per-currency totals, coverage, and **PASS/BLOCK/UNKNOWN** states accurately.
8. Write PostgreSQL 15+ SQL to set up test tables, seed fixtures, and run post-pipeline assertions.
9. Write Java 17/JDBC checks to verify integrated outcomes against an isolated test database.
10. Design tests for connection failures, reference drift, migrations, replays, permissions, and consumer readiness.

## 2. Which Boundaries Do We Test?

A data quality flow typically spans three primary boundaries:

```text
     SOURCE                        STORAGE / PROCESSING
  API / broker / file                   PostgreSQL
          │                                  │
          │ source contract                  │ transactions/constraints
          ▼                                  ▼
  [CP1: RECEIPT] ──────► [CP2: VALIDATE & STAGE]
     manifest, retry,                  │
     type, event ID,                   ├────► REFERENCE DATA
     raw hash                          │      merchant, currency,
                                       │      time-effective version
                                       ▼
                              ACCEPTED / QUARANTINE
                                       │
                                       ▼
                               [CP3: PUBLICATION]
                                  fact + outbox
                                       │
                                       ▼
                               CONSUMER READINESS
```

Testing **CP1** answers "did the source send complete, accurate data with verifiable identities?" Testing **CP2** answers "was data validated using the right rules and effective references?" Testing **CP3** answers "were accepted items actually committed and published with exactly-once business effect?"

### 2.1. Different Test Levels Do Not Replace One Another

| Test Level | What It Tests | Example |
|---|---|---|
| **Unit** | Isolated function or rule | `isValidCurrency("VND")` |
| **Contract** | Producer/consumer agreement on schema, meaning, version | API shifts `amount_minor` from integer to string |
| **Component** | One adapter with parser and mocked dependencies | Mock API returns `429` then `200` |
| **Integration** | Real components across a chosen boundary | Real source adapter + real PostgreSQL + reference tables |
| **End-to-end** | Full path across broker, DB, publisher, and consumer | Event hits API and lands properly in fact table |
| **Production monitoring** | Protecting data as environments continuously shift | Missing merchant references, source backlog, late arrivals |

Integration tests do not need to call every live production system; however, they **must use real components across the boundary being tested**. When testing PostgreSQL transactions, swapping Postgres for a `HashMap` leaves transactions untested. When testing source auth and retries, calling a pure parser misses HTTP/broker behavior.

### 2.2. Never Treat "Identical Outputs" as Absolute Proof of Correctness

If both the pipeline and expected outputs call the **same buggy calculation**, tests PASS because both sides share the fault. Build an **independent test oracle**:

- finalized source manifests or locked source control tables;
- expected output fixtures written independently from business requirements;
- authoritative reference snapshots;
- invariants by event key, currency, and amount;
- manually verified ground-truth numbers.

Never copy the output of the code under test to create the expected fixture.

## 3. Running Example: Eight Deliveries, Six Unique Events

Suppose source `ORDER_API` sends batch `B1` for tenant `T1` covering window `[09:00,10:00) UTC` on **2026-12-10**. The source manifest is closed and verified:

```text
batch_id               = B1
tenant_id              = T1
source_system          = ORDER_API
source_snapshot_id     = source-B1-v1
expected_unique_events = 6
manifest_closed        = true
manifest_verified      = true
schema_version         = order-event-v1
rule_version           = dq-order-v3
reference_snapshot_id  = ref-20261210-v1
```

All amounts in the fixture are **integer minor units of the exact currency stated on each event**. Zero-amount events can be valid under promotional order rules in this example; never assume every zero-amount event is valid in production.

### 3.1. Source Data

| Event | Merchant | Currency | Amount Minor | Event Time UTC | Expected Meaning |
|---|---|---|---:|---|---|
| **E101** | M01 | VND | 100,000 | 09:10 | ACCEPTED |
| **E102** | M01 | VND | 200,000 | 09:12 | ACCEPTED |
| **E103** | M99 | VND | 75,000 | 09:14 | QUARANTINED: missing merchant |
| **E104** | M02 | USD | 5,000 | 09:16 | QUARANTINED: USD reference expired |
| **E105** | M02 | VND | 0 | 09:18 | ACCEPTED: zero permitted |
| **E106** | M02 | VND | 50,000 | 09:20 | ACCEPTED |

There are **8 delivery attempts**: E101 and E106 are each resent **once** with identical event IDs and **identical raw payload fingerprints**. Thus:

\[
\text{delivery attempts}=8,\qquad
\text{unique events}=6,\qquad
\text{identical retry deliveries}=2.
\]

No same-event-ID conflicting-payload case occurs in the baseline run.

### 3.2. Reference Data Effective at Event Time

| Reference | Effective UTC | Status | Impact |
|---|---|---|---|
| Merchant **M01** | `[2026-01-01,+∞)` | ENABLED | E101, E102 valid |
| Merchant **M02** | `[2026-01-01,+∞)` | ENABLED | E104–E106 pass merchant check |
| Merchant **M99** | Absent | — | E103 quarantined |
| Currency **VND** | `[2026-01-01,+∞)` | ENABLED | VND events have active reference |
| Currency **USD** | `[2026-01-01,2026-12-01)` | ENABLED within window | E104 on Dec 10 is outside effective range |

This is a **fixture designed to trigger reference errors**, not a reflection of real-world USD or merchant status.

### 3.3. Expected Pipeline Outcomes

```text
receipt:
  delivery_attempts        = 8
  unique_event_ids         = 6
  identical_retry_attempts = 2
  payload_conflict_events  = 0
  manifest_coverage        = 6/6 = 100%

staging:
  accepted_events          = 4  [E101,E102,E105,E106]
  quarantined_events       = 2  [E103,E104]

storage:
  published_fact_events    = 4
  accepted/published_keys  = identical
  accepted VND total       = 350000 minor units
```

**Note:** a valid test suite will **PASS** when E103/E104 are quarantined for the exact expected reasons; yet if Finance requires **all source transactions** prior to settlement, batch `B1` remains **NOT_READY** for Finance. **Test pass ≠ business readiness.**

## 4. Integration Contracts and Required Invariants

Before writing test cases, define **each boundary's contract**:

| Boundary | Input Contract | Output / Evidence Contract |
|---|---|---|
| Source → receipt | Schema version, event ID, source offset, manifest, raw bytes | Unique event identity, payload hash, source snapshot, delivery attempts |
| Receipt → stage | Typed fields, event time, tenant, currency, amount | Single decision per unique event, rule/reference versions |
| Stage → reference | Merchant/currency key, event time, reference snapshot | **0/1/>1** effective matches, ENABLED status, failure reason |
| Stage → fact | ACCEPTED only, exact key/amount/currency | Unique facts; zero quarantined keys in fact table |
| Fact → publisher | Fact commit + outbox/publication version | Committed versioned snapshot, consumers see clean revisions |
| All layers | Matching batch/snapshot/rule/access scope | Audit trail, status, metrics, reproducible evidence |

### 4.1. Core Invariants

Given unique raw source events `R`, accepted decisions `A`, and quarantine decisions `Q`:

\[
|R|=|A|+|Q|+|U|
\]

Where `U` represents **undecided or UNKNOWN** events if any. In the complete fixture, `U=0` and `6=4+2`.

For published facts `F`:

\[
\operatorname{keys}(F)=\operatorname{keys}(A)
\]

only when policy dictates every accepted event in the batch must publish and publication has committed. Beyond **keys**, verify:

\[
F[k].amount=A[k].amount,\quad
F[k].currency=A[k].currency,\quad
F[k].merchant=A[k].merchant.
\]

**Never check `COUNT(A)=COUNT(F)` alone.** One dropped key and one extra key yield equal row counts.

### 4.2. From "1 Event" to Unique Key

In this example, grain is:

```text
(tenant_id, source_system, event_id)
```

If producers reuse event IDs across multiple source systems, **using `event_id` alone as the dedup key is wrong**. In single-source batch `B1`, unique keys simplify to `(batch_id,event_id)`; production requires full source/tenant/operation namespaces.

### 4.3. Temporal and Version Accuracy

A reference row is effective at **event time**, not pipeline runtime:

\[
valid\_from \le event\_at <
valid\_to
\]

where `valid_to=NULL` denotes unbounded validity. Pin:

- source snapshot and manifest version;
- schema/semantic/rule version;
- reference snapshot and effective-time policy;
- published fact version;
- test run ID, code commit, and database migration version.

If references change between lookup and publish, enforce transaction/snapshot isolation and verify versions prior to commit rather than blindly trusting latest state without evidence.

## 5. Designing Independent, Reproducible Test Fixtures

A good fixture explains **why the expected outcome is right**, rather than merely supplying JSON files.

```text
Fixture B1
├── source_manifest.json / source snapshot stub
├── eight delivery attempts with six unique identities
├── approved schema contract order-event-v1
├── merchant reference ref-v1 (M01,M02)
├── currency reference ref-v1 (VND, expired USD)
├── expected decision mapping:
│      E101 ACCEPTED
│      E102 ACCEPTED
│      E103 QUARANTINED REF_MERCHANT_MISSING
│      E104 QUARANTINED REF_CURRENCY_NOT_EFFECTIVE
│      E105 ACCEPTED
│      E106 ACCEPTED
└── expected fact keys and VND total 350000
```

### 5.1. Every Test Case Must Be Independent

- Use a **dedicated database, dedicated schema, or transaction rollback**; never depend on state left by earlier tests.
- Pin clocks: tests use **fixed event timestamps**, never `NOW()`, to determine reference validity.
- Never call a live production API assuming it returns immutable responses.
- Clean up test resources **strictly inside verified test environments**, never accidentally wiping real DBs.
- Fault-injection tests must inspect **post-failure persistent state**, not just expect an exception.
- Parallel test suites need isolated batch/tenant IDs or strict environment isolation.
- Golden expected data should be reviewed independently of transformation code.

### 5.2. Separating Real-Network Tests from Test Doubles

**Hermetic integration tests** can pair real HTTP mock servers, message broker containers, and PostgreSQL containers to test protocols, retries, and transactions **without external dependencies**. Specific contract tests targeting upstream **staging endpoints** should run separately with bounded timeouts, secrets, and rate limits.

Call a test **"storage integration"** only when it executes against real PostgreSQL transactions and constraints. Call it an **"adapter contract test"** when the source is mocked from producer-verified OpenAPI/AsyncAPI schemas. Never claim production verification after running against mocks alone.

## 6. Integration Testing with Data Sources

### 6.1. Risks Beyond JSON Schema

1. **Authentication/authorization:** expired tokens, wrong tenant permissions, missing headers.
2. **Pagination/continuation:** skipped pages, duplicate pages, expired cursors, data shifting mid-pagination.
3. **Broker partitions/offsets:** message retries, consumer rebalancing, offset commits before DB commits.
4. **Timeouts/retries:** lost responses after server completion, triggering client retries.
5. **Rate limits/backoff:** `429` and `Retry-After`; avoiding unbounded retry storms.
6. **Source manifests:** expected counts, closed flags, partition inventories, and checksums.
7. **Schema versions:** upstream shifting types, timestamp formats, timezones, or semantics.
8. **Partial deliveries:** a partition or file arrives incomplete while received row counts look clean.
9. **Clock skew/event-time:** future event timestamps, late arrivals, and effective-time lookups.
10. **Duplicate identity conflicts:** identical event IDs carrying **differing payloads**, which must never default to last-writer-wins.
11. **Compression/encoding:** corrupt gzip streams, malformed UTF-8, changed CSV delimiters/quotes.
12. **Zero-event sources:** valid manifest with count 0 differs from a source that failed to publish a manifest.

### 6.2. Source Test Matrix

| Case | Stimulus | Expected Result |
|---|---|---|
| S01 | 6 unique events, 8 deliveries, matching retry hashes | 6 unique, 2 retries, 0 conflicts |
| S02 | Retry of E101 with altered hash | `BLOCK_PAYLOAD_CONFLICT`, do not overwrite E101 |
| S03 | Missing E106 while manifest expects 6 | Receipt coverage `5/6`, not READY |
| S04 | Manifest not closed | `UNKNOWN_SOURCE_FINALITY`, do not auto-PASS |
| S05 | API cursor repeats a page | Deduplicate and warn repeated page; no duplicate rows |
| S06 | HTTP 429 followed by 200 | Backoff per contract, single business effect |
| S07 | Timeout after source responds yet before ACK | Idempotent retry, neither lost nor doubled facts |
| S08 | Unregistered schema version | Quarantine/UNKNOWN, never guess nearest schema |
| S09 | Blank event ID or invalid timezone | Validate/quarantine prior to reference join |
| S10 | Record belonging to another tenant | Block cross-tenant mixing/access |
| S11 | Partial partition file | Detect via partition inventory/manifest |
| S12 | Raw payload contains duplicate JSON keys | Raw parser reports integrity failure |

**Source checks must never auto-repair data.** Using `COALESCE(NULL,0)` or inventing new event IDs to turn tests green masks root causes.

### 6.3. Source and Storage Commit Points

When consuming brokers, the standard safe order is:

```text
receive message
    │
    ├── verify/deduplicate identity
    ├── validate and persist decision/fact/outbox
    ├── COMMIT durable transaction
    └── acknowledge source offset only after committed effect
```

If offset ACK/commit happens **before** DB writes succeed, crashes lose events. If ACK happens **after** DB commit, crashes trigger broker redelivery; **storage idempotence** must make retries clean no-ops.

Never claim **end-to-end exactly-once** simply because a message broker or DB offers an "exactly-once" flag. Analyze effects across **all boundaries**: transactions, outboxes, consumers, and retries.

## 7. Integration Testing with Storage

### 7.1. Focus on Post-Failure State

| Risk | Test | Assertion |
|---|---|---|
| Partial commit | Throw exception after decision, before fact | Zero half-committed decisions, facts, or publications |
| Duplicate write | Resend E101 with identical payload | One decision + one fact per key |
| Conflicting retry | Identical event ID with differing hash | Conflict recorded and BLOCKed; old record untouched |
| Unique key race | Two workers insert E106 concurrently | Single business effect; losing worker observes state |
| Constraint violation | Out-of-domain amount/currency | Zero invalid rows committed |
| Isolation | Concurrent reference mutation | Decisions share snapshot or fail/retry with versioning |
| Stale update | Old replay executes after newer run | Newer generation/publication is never overwritten |
| Deadlock / serialization failure | Concurrent transactions contend on rows | Bounded retry of the **entire transaction** |
| Publisher failure | Fact commits cleanly, broker publish fails | Outbox stays pending; retries never double effects |
| Storage recovery | DB restarts mid-batch | Resume from checkpoint with zero drops or extras |
| Migration | Add NOT NULL/unique/reference columns | Old/new readers and writers follow compatibility policy |

**Test against real storage** to verify unique/foreign-key/check constraints, isolation levels, rollbacks, and transaction boundaries. In-memory fake repositories test logic yet cannot substitute for PostgreSQL integration tests.

### 7.2. Atomicity and Quarantine

One design persists **accepted decisions, quarantined decisions, facts, and outbox** in **one per-batch transaction**; another uses **one per-event transaction** plus end-of-window reconciliation. Both work when contracts clarify:

- No accepted decision counts as published until its fact/outbox commits.
- Quarantine records are never wiped during pipeline retries.
- Reconciliation distinguishes **in-flight** from **completed**.
- Publication marks FINAL only after source, decision, and fact evidence satisfy policy.

When partial processing is allowed, document **scope, versions, consumer limits, and expiry**; never label a partial batch complete.

## 8. Testing Reference Data: Beyond Foreign Keys

A simple FK checks only that a code **has a row** in a parent table at query time. It does not prove:

- Merchant belongs to the **right tenant**.
- Merchant is **enabled**.
- Code was active at **event time**.
- Currency was supported during that window.
- Zero **overlapping reference rows** exist from SCD errors.
- Data owner approved the **reference snapshot**.
- Reference didn't mutate between validation and publication.

### 8.1. Point-in-Time Lookup

For event `e`, reference record `r` matches when:

\[
e.tenant=r.tenant,\qquad
e.merchant\_id=r.merchant\_id
\]

\[
r.valid\_from\le e.event\_at
\quad\land\quad
(r.valid\_to\ \text{IS NULL}\ \lor\ e.event\_at<r.valid\_to).
\]

Effective windows are **half-open** `[valid_from, valid_to)`. An event landing exactly on `valid_to` **must not match the expired row**.

### 8.2. Distinguish 0, 1, and Multiple Matches

| Effective Reference Rows | Result |
|---:|---|
| **0** | `REF_NOT_FOUND_OR_NOT_EFFECTIVE` |
| **1**, enabled | Eligible to PASS reference gate |
| **1**, disabled | `REF_DISABLED` |
| **≥2** | `REF_AMBIGUOUS_OVERLAP`, never pick via `LIMIT 1` |

Do not use `INNER JOIN` to silently drop unreferenced records. Do not use `LEFT JOIN` against overlapping SCD tables and accidentally **double monetary amounts**. Measure match counts before deciding.

### 8.3. Reference Snapshots vs. Source Event Time

Re-running a batch a month later can find a different "latest" reference row than what applied when events occurred. To preserve reproducibility:

- pin `reference_snapshot_id` or registry release version;
- join on `event_at` or contract business effective date;
- record the matched reference row ID/version;
- verify matching tenant and domain across source and reference;
- never rewrite history by checking validity against `NOW()`.

**Reference snapshot** differs from **test execution date**. Production needs explicit contracts for retroactive reference corrections alongside replay/restatement workflows.

## 9. Test Oracles: Error States Are Valid Test Outcomes

For fixture `B1`, expected decisions are **declared before running the pipeline**:

| Event | Expected Decision | Expected Reason | Expected Fact |
|---|---|---|---|
| E101 | ACCEPTED | — | 100,000 VND |
| E102 | ACCEPTED | — | 200,000 VND |
| E103 | QUARANTINED | REF_MERCHANT_MISSING | Absent |
| E104 | QUARANTINED | REF_CURRENCY_NOT_EFFECTIVE | Absent |
| E105 | ACCEPTED | — | 0 VND |
| E106 | ACCEPTED | — | 50,000 VND |

An integration test **passes** when the actual pipeline produces **exact 6 decisions**, **exact 4 fact keys**, exact amounts/currencies/merchants, and **exact reasons**. An event absent from the fact table **is not a test failure** when properly quarantined per contract.

### 9.1. Oracles Must Never Depend on Code Under Test

Incorrect:

```text
actual = pipeline.run(input)
expected = pipeline.run(input)
assert expected == actual
```

This merely runs the same logic twice. Golden fixtures must derive independently from requirements, with **manually verified totals and explicit handling for zero, missing, and invalid-reference cases**.

### 9.2. Passing Tests While Batches Remain Unready for Use

Suppose Finance requires 100% of source events processed with **zero quarantined rows** prior to settlement. The pipeline correctly quarantines E103/E104, yielding:

```text
INTEGRATION_TEST_RESULT = PASS
DATASET_QUALITY_GATE    = NOT_READY_FOR_FINANCE
reason                  = TWO_QUARANTINED_EVENTS
source_receipt          = COMPLETE
pipeline_correctness    = AS_EXPECTED
```

If an Ops dashboard is approved to consume accepted events only, it may carry `READY_WITH_LIMITATIONS` with disclosures, owner, expiry, and metric scope. Never let a **passing test status** auto-enable Finance publication.

## 10. Preparing a PostgreSQL 15+ Test Environment

The SQL scripts below define an isolated **test fixture** for a test database/schema. **Never run against production**, and never drop schemas or reset data outside an isolated test scope. Seeds stay small enough for manual hand verification.

### 10.1. Manifest and Delivery Attempts

```sql
CREATE TABLE dq_it_batch (
    batch_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    expected_unique_events BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    CHECK (expected_unique_events >= 0)
);

CREATE TABLE dq_it_delivery (
    batch_id TEXT NOT NULL REFERENCES dq_it_batch(batch_id),
    delivery_id TEXT NOT NULL,
    partition_id INT NOT NULL,
    source_offset BIGINT NOT NULL,
    event_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    merchant_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,delivery_id),
    UNIQUE (batch_id,partition_id,source_offset),
    CHECK (partition_id >= 0),
    CHECK (source_offset >= 0),
    CHECK (amount_minor >= 0),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(payload_fingerprint) <> '')
);
```

`dq_it_delivery` stores **delivery retries**. This typed table follows parser/receipt validation rather than replacing **raw bytes, schema versions, event ID namespaces, and real checksums**. In production, identical events can arrive at **new offsets**; the fixture below assigns distinct offsets to retries.

### 10.2. Time-Effective Reference Data

```sql
CREATE TABLE dq_it_merchant_ref (
    reference_snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    enabled BOOLEAN NOT NULL,
    PRIMARY KEY (
        reference_snapshot_id,tenant_id,
        merchant_id,valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

CREATE TABLE dq_it_currency_ref (
    reference_snapshot_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    enabled BOOLEAN NOT NULL,
    minor_unit_scale INT NOT NULL,
    PRIMARY KEY (
        reference_snapshot_id,currency_code,valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    CHECK (minor_unit_scale BETWEEN 0 AND 9)
);
```

These PKs **do not prevent every SCD overlap**, since two rows with the same key can start at different timestamps and overlap. Add overlap checks or exclusion constraints; later sections check match counts and overlap cases.

### 10.3. Decisions, Facts, and Expected Outcomes

```sql
CREATE TABLE dq_it_decision (
    batch_id TEXT NOT NULL REFERENCES dq_it_batch(batch_id),
    event_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    decision TEXT NOT NULL,
    reason_code TEXT,
    reference_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    evaluation_id TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    CHECK (decision IN ('ACCEPTED','QUARANTINED')),
    CHECK (amount_minor >= 0),
    CHECK (
        (decision='ACCEPTED' AND reason_code IS NULL)
        OR
        (decision='QUARANTINED' AND reason_code IS NOT NULL)
    )
);

CREATE TABLE dq_it_fact (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    currency_code TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    publication_version BIGINT NOT NULL,
    PRIMARY KEY (batch_id,event_id),
    FOREIGN KEY (batch_id,event_id)
        REFERENCES dq_it_decision(batch_id,event_id),
    CHECK (amount_minor >= 0),
    CHECK (publication_version > 0)
);

CREATE TABLE dq_it_expected_decision (
    batch_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_decision TEXT NOT NULL,
    expected_reason TEXT,
    expected_amount_minor NUMERIC(20,0) NOT NULL,
    expected_currency TEXT NOT NULL,
    PRIMARY KEY (batch_id,event_id)
);
```

**Important:** the FK `dq_it_fact→dq_it_decision` enforces only that a decision exists, **not** that the decision is `ACCEPTED`. Integration checks must verify **zero facts exist for quarantined decisions**; production should pair transactions/gates preventing bad inserts.

`dq_it_expected_decision` is the **test oracle**, not a production table populated by the job under test.

## 11. SQL: Seeding Source and Reference Fixtures

### 11.1. Manifest and Reference Rows

```sql
INSERT INTO dq_it_batch VALUES (
    'B1','T1','ORDER_API',
    'source-B1-v1',6,TRUE,TRUE
);

INSERT INTO dq_it_merchant_ref VALUES
('ref-20261210-v1','T1','M01',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('ref-20261210-v1','T1','M02',
 '2026-01-01T00:00:00Z',NULL,TRUE);

INSERT INTO dq_it_currency_ref VALUES
('ref-20261210-v1','VND',
 '2026-01-01T00:00:00Z',NULL,TRUE,0),
('ref-20261210-v1','USD',
 '2026-01-01T00:00:00Z',
 '2026-12-01T00:00:00Z',TRUE,2);
```

`minor_unit_scale` illustrates policy metadata for **major→minor decimal scaling**, not a directive to perform automatic FX conversions. Never add VND and USD into a single sum.

### 11.2. Eight Delivery Attempts

```sql
INSERT INTO dq_it_delivery (
    batch_id,delivery_id,partition_id,source_offset,
    event_id,tenant_id,event_at,merchant_id,
    currency_code,amount_minor,payload_fingerprint,
    received_at
)
VALUES
('B1','D01',0,101,'E101','T1',
 '2026-12-10T09:10:00Z','M01','VND',100000,'hash-E101',
 '2026-12-10T09:10:02Z'),
('B1','D02',0,102,'E102','T1',
 '2026-12-10T09:12:00Z','M01','VND',200000,'hash-E102',
 '2026-12-10T09:12:03Z'),
('B1','D03',0,103,'E103','T1',
 '2026-12-10T09:14:00Z','M99','VND',75000,'hash-E103',
 '2026-12-10T09:14:03Z'),
('B1','D04',0,104,'E104','T1',
 '2026-12-10T09:16:00Z','M02','USD',5000,'hash-E104',
 '2026-12-10T09:16:03Z'),
('B1','D05',0,105,'E105','T1',
 '2026-12-10T09:18:00Z','M02','VND',0,'hash-E105',
 '2026-12-10T09:18:02Z'),
('B1','D06',0,106,'E106','T1',
 '2026-12-10T09:20:00Z','M02','VND',50000,'hash-E106',
 '2026-12-10T09:20:02Z'),
-- Two retries sharing event ID and identical fingerprint
('B1','D07',0,107,'E101','T1',
 '2026-12-10T09:10:00Z','M01','VND',100000,'hash-E101',
 '2026-12-10T09:21:00Z'),
('B1','D08',0,108,'E106','T1',
 '2026-12-10T09:20:00Z','M02','VND',50000,'hash-E106',
 '2026-12-10T09:22:00Z');
```

Strings like `hash-E101` are **mock fingerprint labels**, not real SHA-256 hashes of raw bytes. Production must compute trustworthy hashes over **full payloads under explicit canonical policies**, comparing parsed fields against raw payloads. Two distinct payloads sharing a mock label prove nothing about integrity.

### 11.3. Oracle Outcomes

```sql
INSERT INTO dq_it_expected_decision
VALUES
('B1','E101','ACCEPTED',NULL,100000,'VND'),
('B1','E102','ACCEPTED',NULL,200000,'VND'),
('B1','E103','QUARANTINED',
 'REF_MERCHANT_MISSING',75000,'VND'),
('B1','E104','QUARANTINED',
 'REF_CURRENCY_NOT_EFFECTIVE',5000,'USD'),
('B1','E105','ACCEPTED',NULL,0,'VND'),
('B1','E106','ACCEPTED',NULL,50000,'VND');
```

**Never insert expected outcomes into `dq_it_decision` or `dq_it_fact` during real tests.** Those tables must be populated by the **pipeline under test** after reading fixtures. Seeding actual=expected yourself tests nothing about integration.

## 12. SQL: Checking Source, Retries, and Completeness

### 12.1. Profiling Deliveries and Payload Conflicts

```sql
WITH per_event AS (
    SELECT
        batch_id,tenant_id,event_id,
        COUNT(*) AS attempts,
        COUNT(DISTINCT payload_fingerprint) AS distinct_hashes
    FROM dq_it_delivery
    WHERE batch_id='B1'
    GROUP BY batch_id,tenant_id,event_id
),
counts AS (
    SELECT
        COUNT(*)::BIGINT AS unique_events,
        COALESCE(SUM(attempts),0)::BIGINT
            AS delivery_attempts,
        COALESCE(SUM(attempts-1),0)::BIGINT
            AS extra_delivery_attempts,
        COUNT(*) FILTER (
            WHERE distinct_hashes>1
        )::BIGINT AS payload_conflict_event_ids
    FROM per_event
)
SELECT
    b.batch_id,
    b.expected_unique_events,
    b.manifest_closed,
    b.manifest_verified,
    c.unique_events,
    c.delivery_attempts,
    c.extra_delivery_attempts,
    c.payload_conflict_event_ids,
    CASE
      WHEN b.manifest_closed IS DISTINCT FROM TRUE
        OR b.manifest_verified IS DISTINCT FROM TRUE
        THEN 'UNKNOWN_SOURCE_FINALITY'
      WHEN c.payload_conflict_event_ids>0
        THEN 'BLOCK_PAYLOAD_CONFLICT'
      WHEN c.unique_events<>b.expected_unique_events
        THEN 'BLOCK_SOURCE_COVERAGE_MISMATCH'
      ELSE 'PASS_RECEIPT'
    END AS receipt_gate
FROM dq_it_batch AS b
CROSS JOIN counts AS c
WHERE b.batch_id='B1';
```

Expected: `unique=6`, `attempts=8`, `extra=2`, `conflicts=0`, `receipt_gate=PASS_RECEIPT`.

**Limitation:** `COUNT(DISTINCT hash)` alone falls short if raw hashes are computed unreliably or typed metadata shifts while raw fingerprints stay equal. Production compares raw integrity, event namespaces, schema versions, and field-level identity; the fixture assumes fingerprints reliably detect payload changes.

### 12.2. Do Not Let Deduplication Mask Conflicts

Before picking a representative attempt, run `payload_conflict_event_ids`. If > 0, **BLOCK** or quarantine conflicting event IDs. Never run:

```sql
-- Do not do this before checking conflicts:
SELECT DISTINCT ON (event_id) *
FROM dq_it_delivery
ORDER BY event_id,received_at DESC;
```

That arbitrarily picks the "last arrived" row, potentially hiding altered amounts and breaking replay determinism.

### 12.3. Selecting Unique Records Only After the Receipt Gate

```sql
WITH unique_events AS (
    SELECT DISTINCT ON (batch_id,tenant_id,event_id)
        batch_id,tenant_id,event_id,
        event_at,merchant_id,currency_code,
        amount_minor,payload_fingerprint
    FROM dq_it_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,tenant_id,event_id,
             received_at,delivery_id
)
SELECT *
FROM unique_events
ORDER BY event_id;
```

This query **must execute after** conflict checks and manifest verification pass, or inside a pinned transaction/snapshot. Running it ahead of the gate does not prove source completeness.

## 13. SQL: Checking Effective-Time References Without Multiplying Rows

This check is central to the lesson: never use `INNER JOIN` to drop E103 or multiply rows on SCD overlaps.

### 13.1. Counting Effective Matches per Event

```sql
WITH unique_events AS (
    SELECT DISTINCT ON (batch_id,tenant_id,event_id)
        batch_id,tenant_id,event_id,event_at,
        merchant_id,currency_code,amount_minor
    FROM dq_it_delivery
    WHERE batch_id='B1'
    ORDER BY batch_id,tenant_id,event_id,
             received_at,delivery_id
)
SELECT
    e.event_id,e.merchant_id,e.currency_code,
    m.merchant_matches,
    m.enabled_merchant_matches,
    c.currency_matches,
    c.enabled_currency_matches,
    CASE
      WHEN m.merchant_matches=0
        THEN 'REF_MERCHANT_MISSING'
      WHEN m.merchant_matches>1
        THEN 'REF_MERCHANT_AMBIGUOUS'
      WHEN m.enabled_merchant_matches<>1
        THEN 'REF_MERCHANT_DISABLED'
      WHEN c.currency_matches=0
        THEN 'REF_CURRENCY_NOT_EFFECTIVE'
      WHEN c.currency_matches>1
        THEN 'REF_CURRENCY_AMBIGUOUS'
      WHEN c.enabled_currency_matches<>1
        THEN 'REF_CURRENCY_DISABLED'
      ELSE 'ACCEPTED_BY_REFERENCE'
    END AS reference_gate
FROM unique_events AS e
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS merchant_matches,
        COUNT(*) FILTER (
            WHERE enabled
        ) AS enabled_merchant_matches
    FROM dq_it_merchant_ref AS r
    WHERE r.reference_snapshot_id='ref-20261210-v1'
      AND r.tenant_id=e.tenant_id
      AND r.merchant_id=e.merchant_id
      AND e.event_at>=r.valid_from
      AND (
          r.valid_to IS NULL
          OR e.event_at<r.valid_to
      )
) AS m
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS currency_matches,
        COUNT(*) FILTER (
            WHERE enabled
        ) AS enabled_currency_matches
    FROM dq_it_currency_ref AS r
    WHERE r.reference_snapshot_id='ref-20261210-v1'
      AND r.currency_code=e.currency_code
      AND e.event_at>=r.valid_from
      AND (
          r.valid_to IS NULL
          OR e.event_at<r.valid_to
      )
) AS c
ORDER BY e.event_id;
```

Result:

```text
E101  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
E102  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
E103  0 merchant / 1 currency  REF_MERCHANT_MISSING
E104  1 merchant / 0 currency  REF_CURRENCY_NOT_EFFECTIVE
E105  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
E106  1 merchant / 1 currency  ACCEPTED_BY_REFERENCE
```

**This test intentionally causes E103 and E104 to fail for exact reasons.** If a pipeline runs `INNER JOIN`, returns `accepted=4`, yet produces **no quarantine records for E103/E104**, flag it as **`FAIL_DATA_LOSS`** even if the final fact row count matches by luck.

### 13.2. Detecting Reference Overlaps via Half-Open Intervals

Example with two rows sharing merchant and snapshot:

```text
row A: [2026-01-01, 2026-12-20)
row B: [2026-12-01, +∞)
```

On Dec 10, both are effective. Joining directly would **double-count** E101. Query to detect key overlaps:

```sql
SELECT
    a.reference_snapshot_id,
    a.tenant_id,a.merchant_id,
    a.valid_from AS from_a,
    a.valid_to AS to_a,
    b.valid_from AS from_b,
    b.valid_to AS to_b
FROM dq_it_merchant_ref AS a
JOIN dq_it_merchant_ref AS b
  ON b.reference_snapshot_id=a.reference_snapshot_id
 AND b.tenant_id=a.tenant_id
 AND b.merchant_id=a.merchant_id
 AND a.valid_from<b.valid_from
WHERE a.valid_from<
    COALESCE(
        b.valid_to,'infinity'::TIMESTAMPTZ
    )
  AND b.valid_from<
    COALESCE(
        a.valid_to,'infinity'::TIMESTAMPTZ
    );
```

If any rows return, raise `BLOCK_REF_OVERLAP` for affected keys/periods. PostgreSQL range/exclusion constraints can block overlaps at the DB layer in production, provided `valid_to=NULL` and versions are normalized rather than enforcing uniqueness on `valid_from` alone.

### 13.3. Testing Exact `valid_to` Boundaries

With USD reference expiring at `valid_to=2026-12-01T00:00:00Z`:

- Event at `2026-11-30T23:59:59.999Z` matches.
- Event at `2026-12-01T00:00:00Z` does **not** match the expired row.
- Event at `2026-12-10T09:16:00Z` (E104) does **not** match.

Never use `BETWEEN valid_from AND valid_to`, because `BETWEEN` includes both endpoints and admits events landing at expiration.

## 14. SQL: Comparing Actual Decisions Against Independent Oracle

After the source adapter/pipeline under test actually writes `dq_it_decision`, execute:

```sql
WITH expected AS (
    SELECT *
    FROM dq_it_expected_decision
    WHERE batch_id='B1'
),
actual AS (
    SELECT *
    FROM dq_it_decision
    WHERE batch_id='B1'
),
diff AS (
    SELECT
        COALESCE(e.event_id,a.event_id) AS event_id,
        e.expected_decision,
        a.decision AS actual_decision,
        e.expected_reason,
        a.reason_code AS actual_reason,
        e.expected_amount_minor,
        a.amount_minor,
        e.expected_currency,
        a.currency_code,
        CASE
          WHEN e.event_id IS NULL THEN 'EXTRA_DECISION'
          WHEN a.event_id IS NULL THEN 'MISSING_DECISION'
          WHEN e.expected_decision IS DISTINCT FROM a.decision
            OR e.expected_reason IS DISTINCT FROM a.reason_code
            OR e.expected_amount_minor IS DISTINCT FROM a.amount_minor
            OR e.expected_currency IS DISTINCT FROM a.currency_code
            THEN 'DECISION_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM expected AS e
    FULL OUTER JOIN actual AS a
      ON a.batch_id=e.batch_id
     AND a.event_id=e.event_id
)
SELECT
    COUNT(*) AS union_event_ids,
    COUNT(*) FILTER (WHERE result='MATCH')
        AS matched_decisions,
    COUNT(*) FILTER (WHERE result='MISSING_DECISION')
        AS missing_decisions,
    COUNT(*) FILTER (WHERE result='EXTRA_DECISION')
        AS extra_decisions,
    COUNT(*) FILTER (WHERE result='DECISION_MISMATCH')
        AS mismatched_decisions
FROM diff;
```

Expected after a successful pipeline run:

```text
union_event_ids      = 6
matched_decisions    = 6
missing_decisions    = 0
extra_decisions      = 0
mismatched_decisions = 0
```

**Never compare `decision` while ignoring `reason_code`**: E103 and E104 could both end up quarantined for wrong reasons, misdirecting remediation.

### 14.1. Verifying Versions and Evidence on Actual Decisions

```sql
SELECT
    event_id,decision,reason_code,
    reference_snapshot_id,rule_version,evaluation_id
FROM dq_it_decision
WHERE batch_id='B1'
  AND (
       reference_snapshot_id<>'ref-20261210-v1'
       OR rule_version<>'dq-order-v3'
       OR evaluation_id IS NULL
       OR BTRIM(evaluation_id)=''
  );
```

Must return **0 rows**. If the job ran against a different reference version than the oracle, report **`WRONG_EVIDENCE_VERSION`** and check comparability even if outcomes happen to match.

## 15. SQL: Accepted → Fact Reconciliation by Key and Values

**An ACCEPTED decision** is not enough; records must reach facts with exact keys, amounts, and currencies. Use two-way `FULL OUTER JOIN`, since a missing event plus an extra event yield equal counts.

```sql
WITH accepted AS (
    SELECT
        batch_id,event_id,tenant_id,merchant_id,
        currency_code,amount_minor
    FROM dq_it_decision
    WHERE batch_id='B1' AND decision='ACCEPTED'
),
fact AS (
    SELECT
        batch_id,event_id,tenant_id,merchant_id,
        currency_code,amount_minor
    FROM dq_it_fact
    WHERE batch_id='B1'
),
paired AS (
    SELECT
        COALESCE(a.event_id,f.event_id) AS event_id,
        CASE
          WHEN a.event_id IS NULL
            THEN 'FACT_WITHOUT_ACCEPTED'
          WHEN f.event_id IS NULL
            THEN 'ACCEPTED_NOT_PUBLISHED'
          WHEN a.tenant_id IS DISTINCT FROM f.tenant_id
            OR a.merchant_id IS DISTINCT FROM f.merchant_id
            OR a.currency_code IS DISTINCT FROM f.currency_code
            OR a.amount_minor IS DISTINCT FROM f.amount_minor
            THEN 'FACT_VALUE_MISMATCH'
          ELSE 'MATCH'
        END AS result
    FROM accepted AS a
    FULL OUTER JOIN fact AS f
      ON f.batch_id=a.batch_id
     AND f.event_id=a.event_id
)
SELECT
    COUNT(*) FILTER (WHERE result='MATCH')
        AS matched_fact_keys,
    COUNT(*) FILTER (
        WHERE result='FACT_WITHOUT_ACCEPTED'
    ) AS unauthorized_or_extra_facts,
    COUNT(*) FILTER (
        WHERE result='ACCEPTED_NOT_PUBLISHED'
    ) AS missing_facts,
    COUNT(*) FILTER (
        WHERE result='FACT_VALUE_MISMATCH'
    ) AS value_mismatch_facts
FROM paired;
```

Expected: **4 matched**, **0 extra**, **0 missing**, **0 value mismatches**.

### 15.1. Currency-Grouped Totals

```sql
SELECT
    'DECISION' AS layer,
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS total_minor
FROM dq_it_decision
WHERE batch_id='B1'
  AND decision='ACCEPTED'
GROUP BY currency_code

UNION ALL

SELECT
    'FACT' AS layer,
    currency_code,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS total_minor
FROM dq_it_fact
WHERE batch_id='B1'
GROUP BY currency_code
ORDER BY currency_code,layer;
```

Sample output:

```text
DECISION | VND | 4 | 350000
FACT     | VND | 4 | 350000
```

**Do not add E104's 5,000 USD minor units** into VND; that event is quarantined due to expired currency reference. Never execute a single cross-currency `SUM`.

### 15.2. Query Preventing Silent Drops Before Quarantine

```sql
WITH raw_unique AS (
    SELECT DISTINCT batch_id,tenant_id,event_id
    FROM dq_it_delivery
    WHERE batch_id='B1'
),
decisions AS (
    SELECT batch_id,tenant_id,event_id
    FROM dq_it_decision
    WHERE batch_id='B1'
)
SELECT
    r.event_id AS raw_event_without_decision
FROM raw_unique AS r
LEFT JOIN decisions AS d
  ON d.batch_id=r.batch_id
 AND d.tenant_id=r.tenant_id
 AND d.event_id=r.event_id
WHERE d.event_id IS NULL;
```

Expected: **0 rows** after batch completion. If E103/E104 appear here, the pipeline **dropped records** instead of writing quarantine decisions. A report showing `accepted=4` cannot substitute for this check.

## 16. Negative Tests for Database Transactions and Rollbacks

### 16.1. Dangerous Anti-Pattern

Write flow:

```text
INSERT decision(E101, ACCEPTED)
COMMIT
INSERT fact(E101)
network fails
```

Decision reports accepted while the fact does not exist. If the source offset was already ACKed, E101 may never arrive again; if un-ACKed, retries need idempotence.

### 16.2. Safe Transaction Design

A **per-event** pattern:

```text
BEGIN TRANSACTION
  verify source identity and reference snapshot
  write or compare immutable decision by event ID
  if ACCEPTED:
      write/compare fact by event ID
      append publication outbox event
COMMIT
only then ACK source offset
```

If any step fails prior to `COMMIT`, the transaction must **ROLLBACK completely**. With an outbox, asynchronous publishers deliver downstream while audits distinguish committed facts from undelivered outbox rows; never assume consumers received data simply because facts exist in the DB.

### 16.3. How to Execute Fault Injection Properly

1. Spin up a clean test DB from migrations; seed B1 and references.
2. Enable a test hook: **throw immediately after decision insert, before fact insert**.
3. Run the pipeline on an event and assert the transaction fails.
4. From a fresh connection, verify `COUNT(decision)=0`, `COUNT(fact)=0`, `outbox=0` for the uncommitted event.
5. Disable the hook and retry the same source event.
6. Verify **one decision, one fact, one outbox effect**, with exact amount.
7. Retry again; business effects remain invariant while attempt/audit counters may rise.

**Catching the exception alone is not enough.** If the DB left a partial commit behind, the test must FAIL.

### 16.4. Concurrent Writers and Isolation

Two workers can both read `E106` as "not present" and race to insert. Rely on **database unique constraints and transactions** — application-level `SELECT not exists` checks **are not concurrency locks**.

Common protections:

- unique key `(batch_id,event_id)`;
- `INSERT ... ON CONFLICT DO NOTHING` **only after** verifying identical identity/payload/rule version;
- conditional `ON CONFLICT DO UPDATE` verifying generation/hash and rejecting differing payloads as conflicts;
- suitable transaction isolation levels handling serialization failures;
- idempotent outboxes and consumer deduplication.

**Exactly-once effect** is a system-wide property requiring tests across restarts, retries, and publication, never inferred from a bare `UPSERT`.

## 17. Testing Reference Drift, Outages, and Ambiguity

### 17.1. Reference Mutation Mid-Run

Simulation:

```text
T1: pipeline reads merchant M02 from ref snapshot R1
T2: reference service publishes R2, disables M02
T1: pipeline writes decision but logs snapshot "latest"
```

Without pinned versions, decisions become non-reproducible. In integration tests:

1. Fetch reference snapshot/version `R1`.
2. Pause immediately after lookup.
3. Publish reference `R2` in a separate transaction or mock service response.
4. Resume the pipeline.
5. Assert: decision uses the **pinned R1**, or the system detects version drift and **retries the full evaluation**; never log an ambiguous "latest" label.
6. Re-run under R2 as a new run/version and retain both evaluations.

A `REPEATABLE READ` transaction freezes snapshots **inside PostgreSQL**, not across **external reference services**. External services require API version/ETag/snapshot IDs or re-verification checks.

### 17.2. Reference Service Unavailability

When the merchant reference API times out:

- **Never** turn timeouts into `REF_MERCHANT_MISSING`. Classify as **`UNKNOWN_REFERENCE_UNAVAILABLE`**, since non-existence is unproven.
- Apply bounded retries and circuit breakers per contract.
- If fallback caches are permitted, enforce **cache versions/TTLs and business approval**.
- For Finance, never treat "no error returned" as ACCEPTED.
- Log latency, attempts, and dependency health.

### 17.3. Retroactive Reference Changes

If a reference correction activates M99 for Dec 10 in a new snapshot, E103 may be re-evaluated. That constitutes a **new evaluation run/replay**, not proof that R1's quarantine decision was "wrong" under contract R1.

Retain `old_decision, new_decision, old/new reference versions, authorization, reason, publication supersedes` for auditability.

## 18. Java 17: Assertion Suite Reading Live PostgreSQL State

This Java code uses **JDBC**, depending solely on the **PostgreSQL JDBC driver at runtime** and Java 17. Invoke it **after an integration runner launches the pipeline on fixture B1 and commits**. Never pre-populate expected outcomes into actual tables; that is the SUT's job.

Goal: read DB counts, verify **delivery/unique/decision/fact** parity, and assert exact values per **key** using `BigDecimal` for money. Never use `double` for financial reconciliation.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class IntegratedQualityAssertions {
    record Counts(
        long sourceExpected,
        long attempts,
        long rawUnique,
        long accepted,
        long quarantined,
        long factRows,
        BigDecimal acceptedVndMinor,
        BigDecimal factVndMinor
    ) {}

    static long count(
            Connection db, String sql, String batchId)
            throws SQLException {
        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1,batchId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new IllegalStateException(
                    "Count query returned no row"
                );
                return rs.getLong(1);
            }
        }
    }

    static BigDecimal amount(
            Connection db, String tableName,
            boolean acceptedOnly, String batchId)
            throws SQLException {
        // TableName is an internal constant, not user input.
        if (!tableName.equals("dq_it_decision")
                && !tableName.equals("dq_it_fact"))
            throw new IllegalArgumentException(
                "Unexpected tableName"
            );

        String sql =
            "SELECT SUM(amount_minor) FROM " + tableName
            + " WHERE batch_id=? AND currency_code='VND'"
            + (acceptedOnly ? " AND decision='ACCEPTED'" : "");

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1,batchId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new IllegalStateException(
                    "Amount query returned no row"
                );
                BigDecimal value = rs.getBigDecimal(1);
                return value == null ? BigDecimal.ZERO : value;
            }
        }
    }

    static Counts load(Connection db, String batchId)
            throws SQLException {
        String manifestSql =
            "SELECT expected_unique_events FROM dq_it_batch"
            + " WHERE batch_id=?";
        long expected;
        try (PreparedStatement ps =
                 db.prepareStatement(manifestSql)) {
            ps.setString(1,batchId);
            try (ResultSet rs=ps.executeQuery()) {
                if (!rs.next()) throw new IllegalStateException(
                    "Missing manifest"
                );
                expected=rs.getLong(1);
            }
        }

        long attempts=count(db,
            "SELECT COUNT(*) FROM dq_it_delivery"
            + " WHERE batch_id=?",batchId);

        long rawUnique=count(db,
            "SELECT COUNT(*) FROM ("
            + " SELECT tenant_id,event_id FROM dq_it_delivery"
            + " WHERE batch_id=?"
            + " GROUP BY tenant_id,event_id"
            + ") AS grouped",batchId);

        long accepted=count(db,
            "SELECT COUNT(*) FROM dq_it_decision"
            + " WHERE batch_id=? AND decision='ACCEPTED'",
            batchId);

        long quarantined=count(db,
            "SELECT COUNT(*) FROM dq_it_decision"
            + " WHERE batch_id=? AND decision='QUARANTINED'",
            batchId);

        long factRows=count(db,
            "SELECT COUNT(*) FROM dq_it_fact WHERE batch_id=?",
            batchId);

        return new Counts(
            expected,attempts,rawUnique,
            accepted,quarantined,factRows,
            amount(db,"dq_it_decision",true,batchId),
            amount(db,"dq_it_fact",false,batchId)
        );
    }

    static void verify(Counts c) {
        if (c.sourceExpected()!=6)
            throw new AssertionError("Manifest expected != 6");
        if (c.attempts()!=8)
            throw new AssertionError("Delivery attempts != 8");
        if (c.rawUnique()!=6)
            throw new AssertionError("Unique raw != 6");
        if (c.accepted()!=4 || c.quarantined()!=2)
            throw new AssertionError("Decision counts mismatch");
        if (c.factRows()!=4)
            throw new AssertionError("Fact rows mismatch");
        if (c.accepted()+c.quarantined()
                !=c.rawUnique())
            throw new AssertionError("Unclassified raw events");
        if (c.acceptedVndMinor().compareTo(
                new BigDecimal("350000"))!=0)
            throw new AssertionError("Accepted amount mismatch");
        if (c.factVndMinor().compareTo(
                new BigDecimal("350000"))!=0)
            throw new AssertionError("Fact amount mismatch");
    }

    static void verifyOracleAndFact(
            Connection db) throws SQLException {
        String oracleDiff =
            "WITH expected AS (SELECT * FROM"
            + " dq_it_expected_decision WHERE batch_id=?),"
            + " actual AS (SELECT * FROM"
            + " dq_it_decision WHERE batch_id=? )"
            + " SELECT COUNT(*) FROM expected e"
            + " FULL OUTER JOIN actual a"
            + " ON e.batch_id=a.batch_id"
            + " AND e.event_id=a.event_id"
            + " WHERE e.event_id IS NULL"
            + " OR a.event_id IS NULL"
            + " OR e.expected_decision IS DISTINCT FROM a.decision"
            + " OR e.expected_reason IS DISTINCT FROM a.reason_code"
            + " OR e.expected_amount_minor"
            + " IS DISTINCT FROM a.amount_minor"
            + " OR e.expected_currency"
            + " IS DISTINCT FROM a.currency_code";

        try (PreparedStatement ps=db.prepareStatement(oracleDiff)) {
            ps.setString(1,"B1");
            ps.setString(2,"B1");
            try (ResultSet rs=ps.executeQuery()) {
                rs.next();
                if (rs.getLong(1)!=0)
                    throw new AssertionError(
                        "Actual decisions differ from oracle"
                    );
            }
        }

        String factDiff =
            "WITH a AS (SELECT * FROM dq_it_decision"
            + " WHERE batch_id=? AND decision='ACCEPTED'),"
            + " f AS (SELECT * FROM dq_it_fact WHERE batch_id=?)"
            + " SELECT COUNT(*) FROM a"
            + " FULL OUTER JOIN f"
            + " ON a.batch_id=f.batch_id"
            + " AND a.event_id=f.event_id"
            + " WHERE a.event_id IS NULL OR f.event_id IS NULL"
            + " OR a.amount_minor IS DISTINCT FROM f.amount_minor"
            + " OR a.currency_code IS DISTINCT FROM f.currency_code"
            + " OR a.merchant_id IS DISTINCT FROM f.merchant_id"
            + " OR a.tenant_id IS DISTINCT FROM f.tenant_id";

        try (PreparedStatement ps=db.prepareStatement(factDiff)) {
            ps.setString(1,"B1");
            ps.setString(2,"B1");
            try (ResultSet rs=ps.executeQuery()) {
                rs.next();
                if (rs.getLong(1)!=0)
                    throw new AssertionError(
                        "Accepted/fact mismatch"
                    );
            }
        }
    }

    public static void main(String[] args) throws Exception {
        // TEST_DB_URL/USER/PASSWORD must target an isolated test DB.
        String url=System.getenv("TEST_DB_URL");
        String user=System.getenv("TEST_DB_USER");
        String password=System.getenv("TEST_DB_PASSWORD");
        if (url==null || user==null || password==null)
            throw new IllegalStateException(
                "Isolated test DB credentials required"
            );

        try (Connection db=DriverManager.getConnection(
                url,user,password)) {
            db.setReadOnly(true);
            Counts snapshot=load(db,"B1");
            verify(snapshot);
            verifyOracleAndFact(db);
            System.out.println(
                "PASS: B1 source/decisions/fact"
            );
        }
    }
}
```

### 18.1. What Does This Assertion Suite Verify vs. Miss?

Verified:

- 6 unique events across 8 delivery attempts;
- 4 accepted + 2 quarantined;
- 350,000 VND total;
- decisions **matching oracle by event key, reason, and amount**;
- accepted → fact **parity across key, merchant, tenant, currency, and amount**.

Insufficient if Java runs alone:

- Does not start pipelines/source adapters or seed DBs; the runner must do that **first**.
- Does not prove source manifests are **signed/verified** or raw hashes valid.
- Does not check reference snapshots, ambiguity, timeouts, or clock skew — covered in Sections 6–7, 13, 17.
- Does not test transaction rollbacks or concurrency — requires real fault injection.
- Reading facts alone does not prove publishers delivered messages to downstream consumers.
- Never use this outcome to mark **Finance READY**, because E103/E104 remain quarantined.

### 18.2. Where Do Testcontainers and JUnit 5 Fit?

In a Java project, structure a test runner as:

```text
JUnit 5
  @BeforeAll:
    start disposable PostgreSQL container
    apply DDL/migrations
    insert fixture B1 + reference + expected decisions
    start source mock/broker test endpoint
  @Test:
    invoke real ingestion/staging/storage pipeline
    run IntegratedQualityAssertions
  @Test:
    rerun E101/E106 (same hash) and verify idempotency
  @Test:
    inject transaction failure and verify rollback
  @Test:
    inject reference overlap and assert quarantine
  @AfterAll:
    stop isolated containers
```

Declare JUnit/Testcontainers/PostgreSQL JDBC dependencies at **project-approved versions**; this guide does not mandate specific artifact versions. Never point test connection strings at production. In-memory DBs rarely substitute for PostgreSQL when testing `TIMESTAMPTZ`, transaction isolation, unique constraints, and SQL dialect behavior.

## 19. Fault Injection Matrix and Expected Evidence

| ID | Fault Injected into Test Environment | Expected Behavior | What to Check **After** Test |
|---|---|---|---|
| I01 | Two retries with identical hash | Valid deduplication | 8 attempts, 6 unique, facts unchanged |
| I02 | E101 retry with altered hash | BLOCK_CONFLICT | E101 fact untouched |
| I03 | Manifest expects 6, only 5 received | NOT_READY_SOURCE | Missing key clearly reported |
| I04 | API timeout followed by successful retry | Bounded retry | Neither lost nor doubled events |
| I05 | DB failure after decision, before fact | ROLLBACK | Zero partially committed state |
| I06 | Two concurrent writers insert E106 | Idempotent/unique | Single business effect |
| I07 | Merchant M99 absent | QUARANTINED | Exact reason; raw retained |
| I08 | USD reference expired | QUARANTINED | E104 excluded from facts |
| I09 | Overlapping merchant reference rows | BLOCK_REF_AMBIGUOUS | Amounts/events not doubled |
| I10 | Reference service timeout | UNKNOWN_REF | Never turn timeout into "not found" |
| I11 | Reference snapshot changes mid-transaction | Pin or fail/retry | Decision logs exact version |
| I12 | Event lands exactly on `valid_to` | No match on expired row | Half-open boundary upheld |
| I13 | Extra quarantined key written to fact | BLOCK_PUBLISH | Extra fact caught via FULL OUTER JOIN |
| I14 | Fact keeps row count yet swaps event key | BLOCK_PUBLISH | Missing and extra keys both caught |
| I15 | Fact E105 amount 0 turns into NULL | BLOCK_VALUE | NULL differs from 0 |
| I16 | USD amount summed into VND total | BLOCK_SEMANTIC | Totals grouped per currency |
| I17 | Outbox sends same revision twice | Idempotent | Consumer observes single effect |
| I18 | Re-run under new rule version | New evaluation/revision | Old audit history preserved |
| I19 | Reference tenant T2 also defines M01 | Zero cross-tenant leakage | T1 never reads T2 |
| I20 | Reference row is disabled | QUARANTINED | Reason DISABLED, not NOT_FOUND |
| I21 | Raw JSON adds unexpected/mandatory schema break | Contract FAIL | Blocked prior to staging |
| I22 | Source event carries future timestamp | CLOCK_SKEW/UNKNOWN | Avoid wrong SCD lookup |
| I23 | Crash after broker offset commit before DB commit | Recovery test flags lost event | Source manifest catches gap |
| I24 | Publication misses deadline | TIMELINESS_FAIL | Separate logic correctness from SLA |

Each test case should log **fixture version, injected fault, assertion query, expected reason, evidence ID, owner, and cleanup**; avoid "if exception thrown then PASS."

## 20. Multi-Condition Reference Integration Testing

### 20.1. Disabled Reference Differs from Not Found

When merchant M02 has an active reference row yet `enabled=false`, the right reason is **`REF_MERCHANT_DISABLED`**, not **`REF_MERCHANT_MISSING`**. Distinct reasons drive different workflows:

- Missing: sync missing reference/source keys.
- Disabled: verify business authorization; may require blocking settlement.
- Ambiguous: fix SCD overlaps or duplicate references.
- Unavailable: dependency timed out, status UNKNOWN; validity undetermined.

### 20.2. Always Verify Reference Cardinality

A JOIN from one event to two reference rows fans out:

```text
source:
  E101 amount=100000

reference overlaps:
  M01 row A
  M01 row B

wrong INNER JOIN output:
  E101 / row A / 100000
  E101 / row B / 100000
total = 200000   <-- doubled
```

Even if downstream runs `DISTINCT` on event ID to hide fanout, when attributes differ across matching rows there is no sound choice. **Fail closed when cardinality > 1**, fix references or apply an explicitly approved deterministic tie-breaking rule.

### 20.3. Never Declare Tests PASSing Just from Looking Up "Latest"

```sql
-- Risky: can pick the wrong reference at event time
SELECT *
FROM dq_it_merchant_ref
WHERE tenant_id='T1'
  AND merchant_id='M01'
ORDER BY valid_from DESC
LIMIT 1;
```

This query ignores both event time and snapshot pinning. If a newer row took effect **after** event time, lookups fail silently. Test with records **before, on, and after boundaries** to expose this defect.

## 21. Decision Rules on FAIL, BLOCK, or UNKNOWN

| Status | Meaning | Example |
|---|---|---|
| **TEST_PASS** | Actual behaves per expected specification | E103 properly quarantined |
| **TEST_FAIL** | Actual diverges from golden oracle | E103 vanished, E104 got ACCEPTED |
| **BLOCK_DATA_QUALITY** | Confirmed data defect impacting consumers | Fact has wrong key/amount or ambiguous ref |
| **UNKNOWN_EVIDENCE** | Insufficient evidence to verify correctness | Unfinalized source manifest, ref timeout |
| **NOT_COMPARABLE** | Mismatched snapshot/rule/reference versions | Oracle R1 vs. pipeline R2 |
| **READY_WITH_LIMITATIONS** | Consumers permitted limited projection with approval/expiry | Ops reads verified accepted subset |
| **NOT_READY** | Fails formal publication requirements | Finance needs all 6 while 2 are quarantined |

Statuses sit on two separate axes:

```text
TEST_EXECUTION: PASS | FAIL | SKIPPED | INFRA_ERROR
DATA_READINESS:  READY | READY_WITH_LIMITATIONS
                 | BLOCK | UNKNOWN | NOT_READY
```

**Never convert `INFRA_ERROR` to `TEST_PASS`** when DB containers fail to start or reference endpoints fail to reply. Test infra outages mean **unmeasured**, requiring investigation.

### 21.1. One Error Must Never Erase Another Reason

Suppose a batch confirms E103 lacks a reference while a partition manifest remains unverified. The system may return `BLOCK` due to known defects yet must retain `UNKNOWN_PARTITION_COVERAGE`. One global boolean flag cannot replace the **complete list of failures and unknowns** needing action.

## 22. CI/CD: What to Test at Each Stage

| Pipeline Stage | Scope | Action on Failure |
|---|---|---|
| Pull request | Unit + schema/contract tests + small hermetic integration | Block merge |
| Build / release candidate | DB migrations, transactions, source adapter/retries + SCD fixtures | Block release |
| Preproduction | Consumer/provider contract verification, light load/chaos, permissions | Block rollout or require approval |
| Canary | Source/version mix, accepted/quarantine drift, reference coverage | Pause or conditionally rollback |
| Production | Manifest/partition health, key/amount reconciliation, SLAs, queue backlog | Incident / gate per usage |
| Restatement | Replay from immutable sources, old/new diff, versioned publish | Publish revision only when approved |

### 22.1. Pick Sufficiently Diverse Test Samples

- **Happy path:** valid events, permitted zero amounts, mixed merchants/currencies.
- **Negative path:** missing references, expired/disabled/overlapping references, unknown schema versions, payload hash conflicts.
- **Recovery path:** crashes before/mid/after DB commit, broker retries, replays, stale runs.
- **Time boundaries:** `valid_to`, event-time timezones, late events, source watermarks/cutoffs.
- **Security path:** cross-tenant lookups, secrets, raw PII logging, output projections.
- **Performance path:** large batches, reference index plans, SLA timeouts — never confuse benchmark timing with functional correctness.

### 22.2. Keep Tests Independent of Flaky Environment State

Tests flaking because of `NOW()`, mutable staging references, or shared test DBs obscure real bugs. Fix via **frozen clocks, immutable fixtures, pinned versions, isolated schemas/containers, deterministic partition sequences, and scoped cleanups**.

Still, **never eliminate all live-environment checks**: contract verification and staging smoke tests catch mismatches between mocked contracts and real upstream services. Isolate them from hermetic suites to manage stability and blast radius.

## 23. Integration Quality Metrics and Reporting

| Metric | Denominator / Definition | Risk If Missing |
|---|---|---|
| `source_receipt_coverage` | Observed unique / verified expected unique | Confuses retries with complete data |
| `payload_conflict_event_ids` | Unique identities with ≥2 fingerprints | Masks conflicting source payloads |
| `decision_coverage` | Accepted + quarantine + unknown decisions / raw unique | Events lost mid-pipeline |
| `reference_missing_events` | Unique events lacking valid references | Reference gaps |
| `reference_ambiguous_events` | Unique events with >1 matches | Fanout and doubled amounts |
| `reference_unavailable_rate` | Failed lookup attempts / attempted lookups | Validity remains unmeasured |
| `quarantine_rate` | Quarantined unique / raw unique | Unusable records |
| `accepted_fact_key_diff` | Accepted ⊕ published key count | Missing or extra output rows |
| `value_mismatch_keys` | Accepted keys whose amount/currency differs in fact | Accuracy gaps |
| `transaction_rollback_failures` | Failure tests leaving partial commits behind | Atomicity failure |
| `idempotency_violations` | Retries producing extra business effects | Uniqueness breach |
| `replay_version_conflicts` | Older runs overwriting newer decisions/publications | Corrupted history |
| `test_case_coverage` | Fully executed assertions / planned cases | Hides skipped checks |
| `integration_test_flakiness` | Non-deterministic rerun failures | Unstable fixtures/infra |
| `consumer_readiness` | Policy status paired with evidence versions | Mistakes passing tests for ready data |

**Every metric must tag** `batch_id,tenant,source,source_snapshot,reference_snapshot,rule_version,test_run,evaluated_at`. Reports should surface **numerators, denominators, source finalization states, and unmeasured gates**.

### 23.1. B1 Numbers and Interpretation

- Receipt coverage `6/6=100%`.
- Duplicate retry deliveries `2`, not 2 duplicate business events published.
- Decision coverage `(4+2)/6=100%`.
- Quarantine rate `2/6≈33.33%`.
- Accepted fact parity `4/4=100%` and VND total `350,000`.
- Finance readiness remains **`NOT_READY`**, since 2 events failed settlement requirements.

**The 33.33% rate on a tiny test batch is not a production baseline.** Use it purely to verify logic and denominators. Production thresholds depend on risk, volume, and source cohorts.

## 24. Runbook When Integration Testing Surfaces a Failure

1. **Lock scope:** testcase ID, run ID, batch, source snapshot, tenant, reference version, DB migration version.
2. **Classify layer:** source contract, raw integrity, manifest, reference, transaction, outbox, sink, or consumer.
3. **Freeze evidence:** raw payloads/hashes/offsets, rule/reference snapshots, decision/fact states, transaction logs, and trace IDs.
4. **Verify oracle:** are expected outputs independent and aligned with business validity?
5. **Separate data defects from test bugs:** infra timeouts, flaky fixtures, stale caches, unknown sources.
6. **Map blast radius:** impacted event keys, currencies, merchants, partitions, and consumers.
7. **Contain risk:** block Finance releases on missing/doubled/wrong money; never delete raw or quarantine rows.
8. **Fix the right layer:** source adapter, reference registry, parser, transaction boundary, schema migration, or publisher.
9. **Re-run against pinned fixtures**, never altering oracles just to go green without approved spec changes.
10. **Dry-run replay** impacted events under exact source/ref versions; diff old vs. new decisions, keys, and values.
11. **Publish a new version for restatements**, storing `supersedes` links and notifying consumers on stale copies.
12. **Add regression tests** for the failure mode and monitor production to prevent recurrence.

If M99 or USD effective windows need retroactive updates, require **owner approval and effective dates** instead of ad-hoc edits in test or production just to pass.

## 25. Practice Exercises with Answers

### 25.1. Exercise A — Delivery Count Differs from Business Event Count

Source sends 8 delivery attempts, with E101 and E106 each retried once using identical hashes; manifest expects 6 unique events.

**Task:** Compute unique count, retry count, receipt coverage, and gate decision assuming zero payload conflicts.

**Answer A:** `unique=8−2=6`, `retry=2`, `coverage=6/6=100%`. When manifest is closed/verified and identities/hashes hold, receipt can **PASS**. Never publish 8 business events.

### 25.2. Exercise B — Does Quarantine Fail the Test?

Pipeline processes B1: 4 accepted, 2 quarantined with exact expected reasons, producing 4 fact rows with exact amounts.

**Task:** What are the test outcome and Finance status when Finance mandates zero quarantined records?

**Answer B:** **Integration test PASSes** because actual matches the golden oracle. **Finance is NOT_READY** because 2 events remain quarantined. These are separate axes; resolve references/corrections and replay if all 6 are required.

### 25.3. Exercise C — Missing Reference vs. Timeout

E103 looks up M99 and gets zero rows (complete reference snapshot). E104 currency lookup hits an HTTP timeout with no response.

**Task:** Assign the right reason to each.

**Answer C:** E103 takes **`REF_MERCHANT_MISSING`** when the snapshot is authoritative and verified; E104 during timeout takes **`UNKNOWN_REFERENCE_UNAVAILABLE`**. Never emit `REF_CURRENCY_NOT_EFFECTIVE` merely because a dependency timed out. In the baseline fixture, USD expired because the reference responded cleanly — a **distinct situation** from timeouts.

### 25.4. Exercise D — SCD Time Boundaries

USD reference is effective `[2026-01-01,2026-12-01)`. Events occur at:

1. 2026-11-30T23:59:59Z.
2. 2026-12-01T00:00:00Z.
3. 2026-12-10T09:16:00Z.

**Answer D:** Event 1 falls inside the effective window; events 2 and 3 fall **outside** because `valid_to` is **exclusive**. `BETWEEN` breaks right on the boundary; use `event_at >= valid_from AND event_at < valid_to`.

### 25.5. Exercise E — Reference JOIN Multiplies Rows

Event E101 with 100,000 matches two overlapping M01 reference rows. Direct JOIN emits two rows of 100,000 each.

**Task:** What happens when summing amounts post-join, and how do you fix it?

**Answer E:** Fake sum **200,000** instead of 100,000. Check **`reference match count > 1`** and emit `REF_AMBIGUOUS_OVERLAP`. Fix upstream references/constraints/versions or apply an approved unique selection rule; never mask with arbitrary `LIMIT 1` or `DISTINCT`.

### 25.6. Exercise F — Partial Commit

Job commits decision E101=ACCEPTED, crashes before fact insert, yet ACKs the offset.

**Task:** Which invariant breaks, and what must tests verify?

**Answer F:** Breaks accepted→fact correspondence and risks event loss because the offset was ACKed. Tests must inject failure and confirm a full **transaction rollback** across decision/fact/outbox prior to commit, or proper durable recovery/compensation; never ACK sources prior to durable effects. After retry, confirm one effect per event key.

### 25.7. Exercise G — Matching Counts with Divergent Keys

Accepted keys are `{E101,E102,E105,E106}`. Fact keys are `{E101,E102,E105,E999}`.

**Task:** What does `COUNT` report vs. `FULL OUTER JOIN`?

**Answer G:** Both counts equal **4**, yet `E106` is **`ACCEPTED_NOT_PUBLISHED`** and `E999` is **`FACT_WITHOUT_ACCEPTED`**. Two mismatched keys must **BLOCK** publication; never infer parity from counts.

### 25.8. Exercise H — Currencies and Zero Amounts

Accepted facts hold `E101=100000 VND`, `E102=200000 VND`, `E105=0 VND`, and `E106=50000 VND`. E104 is `5000 USD` quarantined.

**Task:** Compute accepted VND total and explain whether USD should be added.

**Answer H:** Accepted VND total is **350,000** minor units. `E105=0` must not be treated as missing; quarantined E104 USD is **excluded**, and distinct currencies cannot be added directly without an FX contract.

### 25.9. Exercise I — Reference Snapshot Mutated Mid-Run

Pipeline looks up merchant under `R1`; mid-transaction the table updates to `R2`, and the pipeline logs `reference_version=latest`.

**Task:** Identify the flaw and two valid fixes.

**Answer I:** **Decision is non-reproducible**; lookup read R1 while audit points to R2. Option 1: pin immutable snapshot R1 and log exact ID/row versions. Option 2: detect version change and **fail/retry the full evaluation** under R2. Never record vague "latest" strings in audits.

### 25.10. Exercise J — Code-Dependent Test Oracle

Devs save old pipeline outputs as expected fixtures; after a code edit changes outputs, they blindly overwrite expectations without checking specs.

**Task:** What is wrong here?

**Answer J:** Tests merely confirm code matches **itself**, cementing bugs. Oracles must rest on contracts, manifests, references, and domain-owner-verified examples. When requirements evolve, update oracles with **rationale, versions, and reviews** rather than chasing green builds.

### 25.11. Exercise K — Designing a Minimum Test Suite

You must test a source → PostgreSQL → reference pipeline for an ordering service. Propose at least ten pre-release test cases.

**Reference Answer K:**

1. Happy path with valid events and exact amounts.
2. Retries with identical event/hash without duplicating facts.
3. Conflicting hash on identical event ID triggering block.
4. Missing source partition failing manifest checks.
5. Unclosed manifest after job completion.
6. Source HTTP 429/timeouts with bounded backoff + retries.
7. Missing merchant reference.
8. Disabled and out-of-window references.
9. Two overlapping reference rows.
10. Exact `valid_to` boundary event.
11. Failure post-decision yielding zero partial commits.
12. Concurrent writers hitting unique constraints cleanly.
13. Accepted→fact missing/extra keys and amount mismatches.
14. Multi-currency + valid zero amount + distinct NULL semantics.
15. Reference snapshot mutation between lookup and commit.
16. Publisher retry / revision conflict.
17. Stale replay failing to overwrite newer versions.
18. Cross-tenant authorization and field-level access controls.

### 25.12. Exercise L — Publication Decision

Fixture B1 runs cleanly: 6 unique, 4 accepted, and 2 quarantined with reasons. Ops dashboards consume accepted events only labeled "provisional"; Finance requires all six events for end-of-period settlement.

**Task:** Issue both readiness decisions and list at least three evidence fields to persist.

**Answer L:** Ops can receive **`READY_WITH_LIMITATIONS`** with owner approval, clean quarantine isolation, disclosures/expiry, and deadlines. Finance stays **`NOT_READY`** until reference issues resolve and replays reconcile all events. Evidence needs `batch/source_snapshot_id`, `reference_snapshot_id`, `rule_version`, `accepted/quarantine keys/reasons`, `publication_version`, `owner/approval`, and `evaluated_at`.

## 26. Mistakes to Avoid

| Mistake | Consequence | Correct Practice |
|---|---|---|
| Testing validators only without calling a real DB | Misses rollback and constraint bugs | Run isolated real integration DBs |
| Running tests against production schemas | Risk of corrupting live data | Disposable DBs / isolated test schemas |
| Generating golden outputs from pipeline under test | Shared bugs pass silently | Independent oracles |
| Treating retry attempts as unique events | Inflates counts and completeness | Identity + hash deduplication |
| Deduplicating identical IDs without checking payloads | Hides conflicting events | Payload integrity gate |
| Using `INNER JOIN` on references | Drops invalid records silently | Count reference matches and quarantine |
| Checking FK existence only | Misses disabled/expired SCD rows | Event-time effective lookups |
| Querying "latest" reference rows | Replays yield shifting results | Pin snapshots/versions |
| Picking one SCD row with `LIMIT 1` | Masks reference overlaps | Explicit cardinality checks |
| Converting reference timeouts to missing errors | Misattributes root cause and remediation | `UNKNOWN_UNAVAILABLE` |
| Committing offsets before storage transactions | Crashes lose events | Commit durable state first, then ACK |
| Blindly using `ON CONFLICT DO NOTHING` on all retries | Masks payload/version conflicts | Verify immutable identity matches |
| Treating PASSing tests as Finance READY | Ignores quarantine and consumer risk | Separate test pass from data readiness |
| Comparing only accepted vs. fact counts | Masks missing/extra keys | `FULL OUTER JOIN` + value checks |
| Summing across multiple currencies | Meaningless totals | Group by currency and minor units |
| Unconditional `COALESCE(NULL,0)` | Hides missing data | Explicit nullability/domain contracts |
| Failing to allow valid zero amounts | False positives | Business-specific zero-amount rules |
| Not verifying DB state after thrown exceptions | Partial writes slip through tests | Query durable storage post-failure |
| Relying on `NOW()` and shared DBs | Flaky, unreproducible tests | Frozen timestamps, immutable fixtures |
| Happy-path-only suites | Misses retries, outages, SCD bugs | Negative cases and fault injection |
| Ignoring outbox/publication checks | Accurate DB facts yet broken consumers | End-to-end publication evidence |
| Deleting audit trails on replay | Loses historical decision traceability | Append-only versioned evaluation logs |
| Counting only passing tests | Unexecuted skipped checks vanish | Track planned coverage and `INFRA_ERROR` |

## 27. Takeaways

**Integration testing with sources, storage, and reference data** verifies whether **cross-component contracts** hold under retries, missing data, outages, expired SCD rows, concurrency, and rollbacks. Start from **source manifests, identities, and hashes**; pin **sources, schemas, rules, and reference snapshots**; measure **0/1/n effective reference matches** at event time; and reconcile **raw unique → accepted/quarantine → fact/outbox** across both **keys and values**, never counts alone. Run against real PostgreSQL in isolated environments, inject faults to verify **durable post-failure state**, and validate against independent expected fixtures. For B1, **8 attempts → 6 unique → 4 accepted + 2 quarantined → 4 facts with 350,000 VND** proves *correct system behavior*, yet does not guarantee the batch is ready for settlement. Even when tests PASS, data is releasable only once **consumer hard gates, version provenance, permissions, timeliness, and replay/audit controls** all pass.