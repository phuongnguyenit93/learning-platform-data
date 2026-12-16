# Designing Result Writes Synchronized With Quality Check Status

A pipeline receives an order batch at 02:00. Data is written into the output table; by 02:02, the validator detects **one negative amount and one missing amount**, flipping the batch status to `FAILED`. During those two minutes, reports already queried unvetted rows. When a validation run times out, a second worker may record `PASSED` for an old version while the first worker writes `FAILED` for the same batch. As a result, **the data table, quality status, and what users actually see fall out of sync**.

This is the core problem addressed in **"Designing Result Writes Synchronized With Quality Check Status"**, part of the **Batch Controls** chapter in the **DATA_QUALITY** module. The goal is a system contract where **a quality verdict always binds to the exact snapshot evaluated**, and **only a qualifying snapshot can become published serving data**. The system must remain safe under **retries, mid-run crashes, concurrent workers, late batches, and re-evaluations**.

Learners will practice a design pattern in **PostgreSQL and Java 17**: staged batch data, versioned manifests, evaluation summaries with rule-level details, decoupled publication states, an **active publication pointer**, atomic transactions, and a **transactional outbox**. The sample dataset spans three sources—WEB, STORE, and PARTNER—where one batch **PASSES**, one **FAILS**, and one is **UNKNOWN because the source is not yet closed**. Once complete PARTNER data arrives, a new snapshot **PASSES** and publishes without mutating historical snapshot records.

In **DATA_QUALITY**, check status represents more than valid formatting. It summarizes **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, with explicit evidence boundaries. **Successfully writing data does not mean the batch passed quality; passing quality checks does not mean the batch has been published.**

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish a batch's **ingestion/processing state**, **quality evaluation state**, and **publication state**.
2. Define exact batch **grain**: source, tenant, business partition, time window, batch ID, snapshot version, evaluation version, and policy version.
3. Design an **immutable staging → evidence-backed evaluation → atomic publish → downstream acknowledgment** pipeline that prevents readers from seeing unqualified data.
4. Apply `PASS`, `WARN`, `FAIL`, and `UNKNOWN` alongside `NOT_EVALUATED` for dependent rules without promoting incomplete data to PASS.
5. Persist **evaluation summary and rule-level check details in the same transaction** so PASS never exists without supporting evidence.
6. Persist **publication pointer, publication state, and outbox event in the same transaction**, while recognizing atomicity limits once outputs leave a single database.
7. Prevent **stale workers from publishing outdated snapshots** using version/epoch fencing, optimistic locking, scoped locks, and pre-commit checks.
8. Build **idempotency** for re-evaluating or re-publishing, distinguishing identical retries from changed-payload requests.
9. Write PostgreSQL queries to stage data, compute metrics, save verdicts, block FAIL/UNKNOWN batches, and serve readers strictly through an approved pointer.
10. Write Java 17 code simulating the state machine, snapshot/version fencing, and gating policy without mistaking in-memory locks for real DB transactions.
11. Measure KPIs including **quality gate effectiveness, unknown rate, audit/result coverage, stale-write rejection, outbox lag, publish latency**, and downstream consistency.
12. Handle **late arrivals, partial batches, post-publication corrections, re-evaluations, quarantine, restatements, and rollback/retraction**.

## 2. Three State Axes That Must Remain Separate

A single `status` column holding `RECEIVED/RUNNING/PASS/FAILED/PUBLISHED` looks simple, yet it conflates **execution progress**, **quality verdict**, and **data visibility**.

| Axis | Example States | Question Answered |
|---|---|---|
| **Ingestion/processing** | RECEIVED, STAGING, SEALED, EVALUATING, RETRYING, INTERRUPTED | Where are the data and job in execution? |
| **Quality evaluation** | PASS, WARN, FAIL, UNKNOWN, plus rule-level NOT_EVALUATED | What does current evidence conclude about the snapshot? |
| **Publication/delivery** | NOT_PUBLISHED, PUBLISHED, SUPERSEDED, RETRACTED, DELIVERY_PENDING | Is this snapshot currently authoritative for users/downstream? |

A batch can be:

- **SEALED + PASS + NOT_PUBLISHED**: checks passed, yet the publish step has not run.
- **SEALED + FAIL + NOT_PUBLISHED**: defective; ineligible for publication.
- **STAGING + UNKNOWN + NOT_PUBLISHED**: insufficient source data to conclude.
- **SEALED + PASS + PUBLISHED**: this snapshot is the active approved data for its scope.
- **SEALED + PASS + SUPERSEDED**: passed snapshot replaced by a newer version.
- **SEALED + PASS + RETRACTED**: previously published, later revoked from serving.
- **SEALED + PASS + PUBLISHED with unsent outbox**: committed in DB, external delivery still pending.

**PASS is not PUBLISHED**, and **PUBLISHED does not mean every downstream consumer has processed the event**. Track delivery/acknowledgment separately if end-to-end guarantees are required.

### 2.1. Designs That Cause Desynchronization

| Unsafe Design | Why It Fails | Remediation |
|---|---|---|
| `INSERT result` first, validate later | Readers observe unvetted rows | Keep staging hidden; switch pointer only after gate |
| Data in DB A, status in DB B | No automatic cross-DB atomicity | Outbox/saga + explicit delivery status |
| Write `quality_status=PASS` before check details | Crash leaves PASS without evidence | Commit summary and rule details together |
| Default exceptions to `PASS` | Turns UNKNOWN into green status | Fail closed: UNKNOWN / NOT_PUBLISHED |
| Count `PUBLISHED` batches from API logs | Emitted logs do not prove commit | Query committed pointer/release state |
| Retrying worker overwrites status without version check | Old result overwrites newer run | CAS/expected version + immutable evaluations |
| Evaluate staging v1, publish v2 | No guarantee published data was checked | Bind snapshot ID/hash + strict version locks |
| Query all staging rows directly | Exposes FAIL/UNKNOWN and double-counts snapshots | Serving view reads solely via active pointer |

## 3. Grain of Batch, Snapshot, and Evaluation

At minimum, distinguish these identifiers:

| Key | Example | Meaning |
|---|---|---|
| `source_system` | WEB, STORE, PARTNER | Data origin |
| `business_date` | 2026-12-09 | Business partition/date in locked timezone |
| `batch_id` | B-A, B-B, B-C | Processing batch identifier |
| `snapshot_version` | B-C v1, B-C v2 | Specific input image, **immutable once sealed** |
| `snapshot_id/digest` | snap-C-v2 | Proves version refers to exact bytes/manifest |
| `evaluation_version` | 1, 2, ... | Evaluation attempt on that snapshot |
| `policy_version` | DQ-BATCH-V1 | Rule set and thresholds used |
| `publish_scope` | (PARTNER, 2026-12-09) | Scope within which one snapshot is currently served |
| `publish_generation/epoch` | 1, 2, ... | Publication sequence fencing stale workers |
| `run_id/request_id` | evaluate-... / publish-... | Idempotency and tracing |

**`snapshot_version` does not always equal `publish_generation`.** When multiple distinct `batch_id`s land on the same day or re-runs use new policies, each batch's snapshot version may be 1. Production therefore usually needs a **monotonically increasing generation per publish scope** or **compare-and-swap on the pointer**. The SQL example uses `snapshot_version` assuming **one batch per source/day**; that narrow scope is noted explicitly.

### 3.1. Timestamps That Must Never Be Swapped

- **Event time / business date**: when the transaction occurred and which partition owns it.
- **Ingestion time**: when rows arrived at the platform.
- **Sealed at**: when the snapshot was verified complete per manifest/watermark.
- **Evaluated at**: when checks ran and committed results.
- **Published at**: when the serving pointer committed.
- **Delivered at**: when downstream consumers acknowledged receipt/processing.

If a Dec 09 event arrives at 02:30 on Dec 10, never push it into the Dec 10 business partition because of late ingestion. Never label a snapshot `FINAL` solely because a job finished while the source manifest remains open.

## 4. Core Invariant: Readers Only See Approved Snapshots

Notation:

- \(S_{b,v}\): staged snapshot v of batch b.
- \(E_{b,v,e}\): evaluation e of that exact snapshot.
- \(P_{s,d}\): active pointer for `(source s, business date d)`.

A serving contract states:

\[
P_{s,d}=(b,v,e)
\quad\Longrightarrow\quad
E_{b,v,e}.\mathrm{quality\_status}
\in\mathrm{AllowedStatuses}
\]

and:

\[
\mathrm{snapshot\_id}(E_{b,v,e})
=\mathrm{snapshot\_id}(S_{b,v}).
\]

In this lesson, **AllowedStatuses = {PASS}**. `WARN` may publish only under a **risk acceptance policy with explicit owner and approval**. **FAIL and UNKNOWN are always blocked.**

Additional constraints:

1. A snapshot is **immutable** once assigned an ID/version for evaluation.
2. The pointer must never reference a **missing or incomplete** evaluation.
3. Publication state and pointer must remain **mutually consistent after COMMIT**.
4. Consumers read exclusively through the **serving view/pointer**, never raw staging.
5. When source data or policies change, create a **new evaluation/publish version** rather than silently mutating published outcomes.
6. Rule details and summary metrics must agree on the **exact sample denominator and scope**.
7. Under hard-gate policies, **one critical FAIL blocks release**; high average scores never override hard failures.

### 4.1. Atomic Visibility vs Cross-System Atomic Publication

When staging, evaluation, publication pointer, and outbox reside inside the **same PostgreSQL database**, one transaction guarantees:

> Either the pointer and every required publication record commit, or everything rolls back.

Readers querying under an appropriate **MVCC snapshot** see either the pre-commit or post-commit state—never half a transaction.

However, when publishing out to Kafka, another warehouse, object storage, or external APIs, **a local DB transaction does not span those external systems**. You need outbox relays, consumer idempotency, replayability, event ordering, and separate delivery tracking. Never claim "global end-to-end exactly-once" when atomicity holds only inside one database.

## 5. Recommended Batch Control Lifecycle

~~~mermaid
flowchart TD
    A["Receive raw + source manifest"] --> B["STAGING snapshot version"]
    B --> C{"Source closed/sealed?"}
    C -- "No" --> U["Quality UNKNOWN / provisional; do not publish"]
    C -- "Yes" --> D["Run rules on immutable snapshot"]
    D --> E["Atomic write: metrics + check details + quality summary"]
    E --> F{"Quality status"}
    F -- "FAIL" --> G["Quarantine / remediation + new snapshot"]
    F -- "UNKNOWN" --> U
    F -- "WARN" --> H{"Approved risk acceptance?"}
    H -- "No" --> G
    H -- "Yes" --> I["Publish gate"]
    F -- "PASS" --> I
    I --> J["Atomic pointer + publication state + outbox"]
    J --> K["Serving readers see approved snapshot"]
    J --> L["Relay delivers versioned event"]
    L --> M["Consumer inbox/idempotency + ack"]
    G --> N["Backfill / re-evaluate new version"]
    U --> N
    N --> B
~~~

The architectural principle is clear: **staging is intake**, while **serving is approved output**. They do not need separate databases; what matters is **preventing readers from having permissions or query paths that bypass the gate**.

### 5.1. State Transition Conditions

| From | To | Condition |
|---|---|---|
| RECEIVED | STAGING | Known source, batch identity, expected scope |
| STAGING | SEALED | Manifest/watermark/coverage met; snapshot version locked |
| STAGING | UNKNOWN | Source incomplete or closing info missing |
| SEALED | EVALUATING | Snapshot locked, policy explicit |
| EVALUATING | PASS | All hard gates pass, full rule coverage, summary/details committed |
| EVALUATING | FAIL | Confirmed violation of a hard gate |
| EVALUATING | WARN | Zero hard fails; findings allowed as warnings under policy |
| EVALUATING | UNKNOWN | Execution error, missing reference, insufficient sample; never PASS |
| PASS | PUBLISHED | Publication transaction committed; pointer matches evaluation |
| PUBLISHED | SUPERSEDED | Another valid snapshot published for the same scope |
| PUBLISHED | RETRACTED | Post-publication incident triggers formal revocation |

In practice, **quality axis and publication axis** belong in separate columns or tables rather than one overloaded status column; the table above illustrates **workflow progression**.

## 6. Core Example: Three Batches, Four Snapshots

The business date is **2026-12-09** in the agreed timezone. Three sources report:

- **B-A/WEB**: snapshot v1 has 6 rows; source closed.
- **B-B/STORE**: snapshot v1 has 6 rows; source closed, yet amounts contain errors.
- **B-C/PARTNER**: snapshot v1 arrives with only 4/5 rows while source is still open; later, snapshot v2 delivers all 5/5 rows and source closes.

### 6.1. Source Manifest

| Batch | Source | Snapshot | Expected rows | Expected valid sum (VND) | Source closed? |
|---|---|---|---:|---:|---|
| **B-A** | WEB | **v1** | **6** | **1,100,000** | **Yes** |
| **B-B** | STORE | **v1** | **6** | **1,600,000** | **Yes** |
| **B-C** | PARTNER | **v1** | **5** | **800,000** | **No** |
| **B-C** | PARTNER | **v2** | **5** | **800,000** | **Yes** |

**Expected sum** is useful for reconciliation only if produced by an authoritative source or an independent control. If both manifest and stage rows come from the same buggy calculation, they can match while **accuracy is still wrong**. In this lesson, expected rows and sums are assumed verified for batch-control demonstration.

### 6.2. Sample Rows

| Batch/snapshot | Orders | `amount_vnd` |
|---|---|---:|
| B-A/v1 | A101, A102, A103 | 120,000; 180,000; 240,000 |
| B-A/v1 | A104, A105, A106 | 160,000; 300,000; 100,000 |
| B-B/v1 | B201, B202, B203 | 300,000; 400,000; **NULL** |
| B-B/v1 | B204, B205, B206 | 500,000; **−50,000**; 250,000 |
| B-C/v1 | C301, C302, C303, C304 | 200,000; 120,000; 180,000; 160,000 |
| B-C/v2 | C301, C302, C303, C304, C305 | 200,000; 120,000; 180,000; 160,000; 140,000 |

B-C/v1 and B-C/v2 **share four identical orders** because they are **two historical snapshots of the same batch**, not two additive batches. Summing all staging rows across both snapshots would double-count PARTNER.

### 6.3. Rule Suite

Applying policy `DQ-BATCH-V1`:

1. **SOURCE_SEALED**: source is closed / manifest finalized.
2. **ROW_COUNT**: snapshot row count equals expected count.
3. **AMOUNT_REQUIRED**: amount is non-NULL for in-scope records.
4. **AMOUNT_POSITIVE**: amount > 0.
5. **CONTROL_SUM**: once source is closed and all amounts are valid, sum equals expected sum.
6. **KEY_UNIQUE**: business key has no duplicates within defined scope.
7. **FRESHNESS**: snapshot completed within SLA when verified seal/ingest timestamps exist.

To keep the executable SQL concise, the demo enforces the four core rules plus `SOURCE_SEALED` explicitly via statements, while **`KEY_UNIQUE` is enforced via the staging PRIMARY KEY**. In production, **capture duplicates in raw landing** so rows rejected by a PK do not disappear silently from quality logs. **FRESHNESS** is covered in monitoring using verified timestamps rather than inventing an uncontracted SLA here.

### 6.4. Pre-Computed Outcomes

| Batch | Snapshot | Rows | NULL | Amount <= 0 | Positive sum | Verdict |
|---|---|---:|---:|---:|---:|---|
| **B-A** | v1 | **6/6** | 0 | 0 | **1,100,000** | **PASS** |
| **B-B** | v1 | **6/6** | **1** | **1** | **1,450,000** | **FAIL** |
| **B-C** | v1 | **4/5** | 0 | 0 | **660,000** | **UNKNOWN** (source still open) |
| **B-C** | v2 | **5/5** | 0 | 0 | **800,000** | **PASS** |

Note on B-B:

\[
\mathrm{sum\_positive}=300000+400000+500000+250000
=\boxed{1450000\text{ VND}}.
\]

Computing `SUM(amount_vnd)` across all non-NULL values yields **1,400,000** because it includes **−50,000**. Here a valid **control sum** sums **validated positive amounts**; yet because missing and negative values exist, **never score `CONTROL_SUM = PASS` from a sum alone**. Dependent rules record `NOT_EVALUATED` or `FAIL` per contract so sums never mask defects.

For B-C/v1, **4/5** reflects current observation, **not a permanent missing-record failure**: the source is still open. Quality stays **UNKNOWN** and unpublished. When C305 arrives, **immutable v2** is created and evaluated.

## 7. Principles for Handling FAIL, WARN, and UNKNOWN

### 7.1. FAIL Requires Recorded Evidence

B-B is closed and contains one NULL amount and one negative amount; hard gates clearly fail. B-B/v1 must be **FAIL**, capturing `record_id/rule_id/reason`, routed to quarantine/remediation, and **never exposed in serving**.

### 7.2. Preserve UNKNOWN as UNKNOWN

B-C/v1 is not closed, so overall batch quality is **UNKNOWN**, even though all four present rows are positive. Never mark the 4 rows PASS or publish "80% of the batch" if the contract requires the **full batch**. Similarly, if an external invoice reference is unreachable, accuracy cannot be determined and cannot default to PASS.

### 7.3. WARN Publishes Only by Explicit Policy

If ingestion was slightly delayed yet financial totals are complete and reconciled, policy might permit **WARN** and publication after approval. Still, **no universal rule allows every WARN to publish**; payment or compliance feeds may forbid it.

The SQL demo allows **PASS only** to avoid ambiguity. If you add WARN, store `accepted_by`, `acceptance_reason`, `expires_at`, `risk_scope`, and `policy_version`, and enforce expiration and revocation.

## 8. Two Distinct Atomic Transactions

Separate two commit boundaries:

1. **Commit evaluation results:** write `evaluation summary` and **all check details/evidence** for that exact snapshot with policy, version, and sample counts. If part fails, **no complete PASS summary can exist**.
2. **Commit publication:** evaluate the quality gate, update the **active pointer**, update **publication state**, and insert the **outbox event** in one transaction. Afterward, readers see **either the old pointer or the new pointer**, never a partial transition.

External streaming delivery is a **subsequent asynchronous step**. A passing evaluation may sit for minutes before publication; that is **`PASS + NOT_PUBLISHED`**, not an error.

### 8.1. Why Not Merge Everything Into One Long Transaction?

Avoid holding an open DB transaction **while reading millions of rows, calling source APIs, and evaluating hours of rules**. Long transactions hold locks and MVCC snapshots far too long.

Better architecture:

1. Write and seal an **immutable staging snapshot**.
2. Evaluate rules on the sealed snapshot; **atomically commit summary + details**.
3. Run a **short publish transaction** reading the committed evaluation, verifying snapshot/policy, and updating pointer + outbox.
4. Downstream consumers query strictly through the pointer or consume versioned events.

Between steps 2 and 3, guarantee snapshot and evaluation **cannot be silently altered**, and have the publish gate **re-read current state**. If a newer policy invalidates old evaluations, publication must block or require re-evaluation.

### 8.2. When Is One Single Transaction Appropriate?

For small datasets processed entirely inside one database, computing rules, writing target rows, storing check details, and flipping the pointer **in one transaction** can work—provided lock duration, isolation, volume, and rollback impact stay small. This lesson demonstrates **two short commits** anchored on immutable snapshots with a **final-transaction gate**.

## 9. Preventing Stale Workers From Publishing Over Newer Work

Suppose:

1. Worker W1 reads B-C v1 while the source is open to compute quality.
2. Worker W2 receives C305, seals B-C v2, and publishes PASS.
3. W1 wakes up and tries to write `PUBLISHED` for B-C v1.

A naive `UPDATE batch SET status = 'PUBLISHED'` with no guard lets W1 **regress serving back to an incomplete snapshot**.

Defenses include:

- **Quality gate**: v1 is UNKNOWN → strictly forbidden from publishing.
- **Monotonic publication generation** or `expected pointer version`.
- **Transaction-scoped lock** keyed by `(source, business_date)`.
- **Compare-and-swap (CAS)** on updating the active pointer.
- **Unique request keys** and immutable evaluations so retries never emit duplicate events.
- **Pre-commit rechecks** on snapshot digest and policy version.
- **Consumer fencing**: events carry generation; consumers ignore stale events whose generation is below already-applied state.

In the demo SQL, there is **one `batch_id` per `(source, day)`**, so `snapshot_version` increases monotonically. When multiple batches coexist per source/day, use an **independent publish epoch** and admission policy rather than comparing snapshot versions across distinct batches.

## 10. Readers and Downstream Consumers Must Share One "Source of Truth"

A common broken design:

~~~text
Job writes stage_rows in transaction 1.
Job sets status=PASS in transaction 2.
BI runs SELECT * FROM stage_rows directly.
Kafka consumer receives "batch completed" before publish commits.
~~~

Users see unvetted rows and lose reproducibility.

This lesson's architecture:

~~~text
Immutable stage_snapshot (b,v)
              │
              ▼
Versioned quality evaluation (b,v,e; policy)
              │
          PASS gate
              │
              ▼
Publication transaction:
  active_pointer(source,day) = (b,v,e)
  publication_state(b,v,e) = PUBLISHED
  outbox event = READY
              │
              ├── Serving view JOIN active_pointer
              │      → strictly rows of approved snapshot
              │
              └── Outbox relay + consumer inbox
                     → idempotent delivery with generation
~~~

**Ensuring multi-query read consistency:** if a dashboard runs multiple separate queries across time, a publish happening mid-refresh can show **different generations** across charts; to keep a multi-query report consistent, **pin `publish_generation`/snapshot** or run inside a **read-only transaction with repeatable snapshot isolation**.

**Never assume "one consistent query = all charts are mutually consistent"** across independent database connections.

## 11. PostgreSQL: Setting Up Batch Manifest and Staging

All statements execute sequentially in **one PostgreSQL session** using `TEMP TABLE`s without modifying production tables. Flow: create manifest/stage → evaluate → commit summary/details → initialize release state/pointer/outbox → publish PASS snapshots → query serving.

### 11.1. Versioned Manifest

~~~sql
CREATE TEMP TABLE dq_demo_batch_manifest (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL
        CHECK (snapshot_version >= 1),
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    expected_rows INTEGER NOT NULL
        CHECK (expected_rows >= 0),
    expected_positive_sum_vnd NUMERIC(20,0) NOT NULL
        CHECK (expected_positive_sum_vnd >= 0),
    source_closed BOOLEAN NOT NULL,
    snapshot_id TEXT NOT NULL UNIQUE,
    PRIMARY KEY (batch_id, snapshot_version)
);

INSERT INTO dq_demo_batch_manifest
    (batch_id, snapshot_version, source_system, business_date,
     expected_rows, expected_positive_sum_vnd,
     source_closed, snapshot_id)
VALUES
('B-A',1,'WEB',DATE '2026-12-09',
 6,1100000,TRUE,'snap-A-v1'),
('B-B',1,'STORE',DATE '2026-12-09',
 6,1600000,TRUE,'snap-B-v1'),
('B-C',1,'PARTNER',DATE '2026-12-09',
 5,800000,FALSE,'snap-C-v1'),
('B-C',2,'PARTNER',DATE '2026-12-09',
 5,800000,TRUE,'snap-C-v2');
~~~

Here `snapshot_id` is an **illustrative version identifier**, not a cryptographic hash. Production requires sourced snapshot digests/manifests, sealing mechanisms, immutable object references, and commit-time integrity checks. Naming something `snap-C-v2` alone does not guarantee immutability.

### 11.2. Staging Data

~~~sql
CREATE TEMP TABLE dq_demo_batch_stage (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    order_id TEXT NOT NULL,
    amount_vnd BIGINT,
    customer_id TEXT NOT NULL,
    PRIMARY KEY (batch_id, snapshot_version, order_id),
    FOREIGN KEY (batch_id, snapshot_version)
        REFERENCES dq_demo_batch_manifest
            (batch_id, snapshot_version)
);

INSERT INTO dq_demo_batch_stage
    (batch_id,snapshot_version,order_id,
     amount_vnd,customer_id)
VALUES
-- B-A/WEB: six valid values totaling 1,100,000.
('B-A',1,'A101',120000,'CA'),
('B-A',1,'A102',180000,'CB'),
('B-A',1,'A103',240000,'CC'),
('B-A',1,'A104',160000,'CD'),
('B-A',1,'A105',300000,'CE'),
('B-A',1,'A106',100000,'CF'),

-- B-B/STORE: one NULL amount and one negative amount.
('B-B',1,'B201',300000,'CG'),
('B-B',1,'B202',400000,'CH'),
('B-B',1,'B203',NULL,'CI'),
('B-B',1,'B204',500000,'CJ'),
('B-B',1,'B205',-50000,'CK'),
('B-B',1,'B206',250000,'CL'),

-- B-C/PARTNER v1: only four records received so far.
('B-C',1,'C301',200000,'CM'),
('B-C',1,'C302',120000,'CN'),
('B-C',1,'C303',180000,'CO'),
('B-C',1,'C304',160000,'CP'),

-- B-C/PARTNER v2: new snapshot with C305 added.
-- v1 stays preserved in history.
('B-C',2,'C301',200000,'CM'),
('B-C',2,'C302',120000,'CN'),
('B-C',2,'C303',180000,'CO'),
('B-C',2,'C304',160000,'CP'),
('B-C',2,'C305',140000,'CQ');
~~~

There are **21 staged rows across four snapshots**: 6 + 6 + 4 + 5. This does not mean 21 distinct orders arrived; the two PARTNER versions share **four historical duplicate IDs**. Serving selects only one active version for PARTNER.

**PRIMARY KEY prevents duplicate `order_id` within one staged snapshot.** However, if raw landing received two identical IDs and SQL rejected one, you still must record `duplicate_attempt` / quarantine raw rows. A PK alone does not cover **end-to-end uniqueness** if rejected duplicates leave no audit trace.

### 11.3. Immutability of Sealed Snapshots

This lesson **never updates** manifest or staging rows once evaluated. When complete PARTNER data arrives, create **v2** instead of appending to v1 under the name v1.

In production, enforce this via permissions, immutable object versions, transactional seal markers, checksums/row counts, or restrictive triggers; a "do not UPDATE" policy documented only in a wiki is **insufficient** to protect atomic publishing.

## 12. PostgreSQL: Profiling at Exact Snapshot Grain

Compute `received_rows`, `missing`, `nonpositive`, and positive sums. Use `COUNT(s.order_id)` inside `LEFT JOIN` rather than `COUNT(*)` so an empty snapshot does not produce **a bogus count of 1**.

~~~sql
SELECT
    m.batch_id,
    m.snapshot_version,
    m.source_system,
    m.source_closed,
    m.expected_rows,
    COUNT(s.order_id) AS received_rows,
    COUNT(s.order_id) FILTER (
        WHERE s.amount_vnd IS NULL
    ) AS missing_rows,
    COUNT(s.order_id) FILTER (
        WHERE s.amount_vnd <= 0
    ) AS nonpositive_rows,
    COALESCE(
        SUM(s.amount_vnd) FILTER (
            WHERE s.amount_vnd > 0
        ),0
    ) AS positive_sum_vnd,
    m.expected_positive_sum_vnd
FROM dq_demo_batch_manifest AS m
LEFT JOIN dq_demo_batch_stage AS s
  ON s.batch_id = m.batch_id
 AND s.snapshot_version = m.snapshot_version
GROUP BY
    m.batch_id,m.snapshot_version,m.source_system,
    m.source_closed,m.expected_rows,
    m.expected_positive_sum_vnd
ORDER BY m.batch_id,m.snapshot_version;
~~~

Result:

| Batch | v | Closed | Expected/actual | NULL | Nonpositive | Positive sum / expected |
|---|---:|---|---|---:|---:|---|
| B-A | 1 | TRUE | 6 / 6 | 0 | 0 | 1,100,000 / 1,100,000 |
| B-B | 1 | TRUE | 6 / 6 | **1** | **1** | 1,450,000 / 1,600,000 |
| B-C | 1 | FALSE | 5 / 4 | 0 | 0 | 660,000 / 800,000 |
| B-C | 2 | TRUE | 5 / 5 | 0 | 0 | 800,000 / 800,000 |

At batch level, `missing_rows = 0` **does not prove completeness**: C/v1 has zero NULL amounts on its four present rows, yet **one expected record is missing**. Monitor **record coverage** and **field completeness** together.

### 12.1. Why Skip Control Sum Comparison When Inputs Are Invalid?

B-B contains a NULL and a negative amount. Summing valid rows gives **1,450,000** vs expected **1,600,000**. That serves as supporting diagnostic context, yet under policy, **CONTROL_SUM** runs only after prerequisites pass: closed source, full row count, and valid amounts. When prerequisites fail, mark `NOT_EVALUATED` with reason; `AMOUNT_REQUIRED` and `AMOUNT_POSITIVE` still **FAIL**. This avoids inflating failure counts by counting one bad input as multiple "independent failures."

Do not downgrade B-B to UNKNOWN just because `CONTROL_SUM = NOT_EVALUATED`; **two hard gates clearly FAILED** on a closed source, so **overall = FAIL**.

## 13. PostgreSQL: Atomically Persisting Quality Summary and Check Details

Bind evaluations to exact snapshot and policy; never overwrite prior evaluation verdicts when policies change.

### 13.1. Result Tables

~~~sql
CREATE TEMP TABLE dq_demo_quality_evaluation (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL
        CHECK (evaluation_version >= 1),
    evaluated_snapshot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL
        CHECK (evaluation_state IN ('FINAL','PROVISIONAL')),
    quality_status TEXT NOT NULL
        CHECK (quality_status IN ('PASS','WARN','FAIL','UNKNOWN')),
    expected_rows INTEGER NOT NULL,
    received_rows INTEGER NOT NULL,
    missing_rows INTEGER NOT NULL,
    nonpositive_rows INTEGER NOT NULL,
    positive_sum_vnd NUMERIC(20,0) NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    PRIMARY KEY (batch_id,snapshot_version,evaluation_version),
    FOREIGN KEY (batch_id,snapshot_version)
        REFERENCES dq_demo_batch_manifest
            (batch_id,snapshot_version),
    CHECK (
        (evaluation_state = 'PROVISIONAL'
         AND quality_status = 'UNKNOWN')
        OR
        (evaluation_state = 'FINAL'
         AND quality_status IN ('PASS','WARN','FAIL'))
    )
);

CREATE TEMP TABLE dq_demo_quality_check (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    rule_id TEXT NOT NULL,
    outcome TEXT NOT NULL
        CHECK (outcome IN (
            'PASS','FAIL','UNKNOWN','NOT_EVALUATED'
        )),
    reason_code TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,snapshot_version,evaluation_version,rule_id
    ),
    FOREIGN KEY (
        batch_id,snapshot_version,evaluation_version
    ) REFERENCES dq_demo_quality_evaluation (
        batch_id,snapshot_version,evaluation_version
    )
);
~~~

**Do not treat these sample CHECK constraints as sufficient for production:** they neither enforce the *required number of rules* nor reconcile summary quality from every detail row. Production requires an **evaluation manifest**, `rule_catalog_version`, commit-time checks, and publish-time rule-coverage verification. This example evaluates five rules per snapshot for clarity.

### 13.2. Single Transaction for Summary and Details

~~~sql
BEGIN;

-- 1. Compute profile and insert quality summary.
WITH prof AS (
    SELECT
        m.batch_id,m.snapshot_version,
        m.snapshot_id,m.source_closed,
        m.expected_rows,m.expected_positive_sum_vnd,
        COUNT(s.order_id)::INTEGER
            AS received_rows,
        COUNT(s.order_id) FILTER (
            WHERE s.amount_vnd IS NULL
        )::INTEGER AS missing_rows,
        COUNT(s.order_id) FILTER (
            WHERE s.amount_vnd <= 0
        )::INTEGER AS nonpositive_rows,
        COALESCE(
            SUM(s.amount_vnd) FILTER (
                WHERE s.amount_vnd > 0
            ),0
        ) AS positive_sum_vnd
    FROM dq_demo_batch_manifest AS m
    LEFT JOIN dq_demo_batch_stage AS s
      ON s.batch_id = m.batch_id
     AND s.snapshot_version = m.snapshot_version
    GROUP BY
        m.batch_id,m.snapshot_version,m.snapshot_id,
        m.source_closed,m.expected_rows,
        m.expected_positive_sum_vnd
)
INSERT INTO dq_demo_quality_evaluation (
    batch_id,snapshot_version,evaluation_version,
    evaluated_snapshot_id,policy_version,
    evaluation_state,quality_status,
    expected_rows,received_rows,missing_rows,
    nonpositive_rows,positive_sum_vnd
)
SELECT
    batch_id,snapshot_version,1,
    snapshot_id,'DQ-BATCH-V1',
    CASE
        WHEN source_closed THEN 'FINAL'
        ELSE 'PROVISIONAL'
    END,
    CASE
        WHEN NOT source_closed THEN 'UNKNOWN'
        WHEN received_rows <> expected_rows
          OR missing_rows > 0
          OR nonpositive_rows > 0
          OR positive_sum_vnd <> expected_positive_sum_vnd
            THEN 'FAIL'
        ELSE 'PASS'
    END,
    expected_rows,received_rows,missing_rows,
    nonpositive_rows,positive_sum_vnd
FROM prof;

-- 2. Within the same transaction, persist per-rule rows.
INSERT INTO dq_demo_quality_check (
    batch_id,snapshot_version,evaluation_version,
    rule_id,outcome,reason_code
)
SELECT
    e.batch_id,e.snapshot_version,e.evaluation_version,
    r.rule_id,r.outcome,r.reason_code
FROM dq_demo_quality_evaluation AS e
JOIN dq_demo_batch_manifest AS m
  ON m.batch_id=e.batch_id
 AND m.snapshot_version=e.snapshot_version
CROSS JOIN LATERAL (
    VALUES
    (
        'SOURCE_SEALED',
        CASE WHEN m.source_closed
             THEN 'PASS' ELSE 'UNKNOWN' END,
        CASE WHEN m.source_closed
             THEN 'MANIFEST_CLOSED'
             ELSE 'SOURCE_STILL_OPEN' END
    ),
    (
        'ROW_COUNT',
        CASE
            WHEN NOT m.source_closed
                THEN 'NOT_EVALUATED'
            WHEN e.received_rows = e.expected_rows
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'EXPECTED_VS_RECEIVED'
    ),
    (
        'AMOUNT_REQUIRED',
        CASE
            WHEN e.received_rows = 0
                THEN 'NOT_EVALUATED'
            WHEN e.missing_rows = 0
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'NULL_AMOUNT_COUNT'
    ),
    (
        'AMOUNT_POSITIVE',
        CASE
            WHEN e.received_rows = 0
                THEN 'NOT_EVALUATED'
            WHEN e.nonpositive_rows = 0
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'NONPOSITIVE_AMOUNT_COUNT'
    ),
    (
        'CONTROL_SUM',
        CASE
            WHEN NOT m.source_closed
              OR e.received_rows <> e.expected_rows
              OR e.missing_rows > 0
              OR e.nonpositive_rows > 0
                THEN 'NOT_EVALUATED'
            WHEN e.positive_sum_vnd =
                 m.expected_positive_sum_vnd
                THEN 'PASS'
            ELSE 'FAIL'
        END,
        'VALID_AMOUNT_SUM_VS_MANIFEST'
    )
) AS r(rule_id,outcome,reason_code);

COMMIT;
~~~

**Summary and detail rows commit together.** If inserting into `dq_demo_quality_check` fails, the transaction rolls back so no `quality_status = PASS` exists without rule details. Production must also verify **all mandatory rules are present** before COMMIT, especially when an external service fails or skips a step.

**On retry** with the same snapshot and `evaluation_version = 1`, the PK blocks duplicate evaluations. A production API returns the **already-committed result** when request ID and payload match, or creates an audited new evaluation version; never use `ON CONFLICT DO NOTHING` and publish PASS after input content changed.

### 13.3. Inspect Committed Results

~~~sql
SELECT
    batch_id,snapshot_version,
    evaluated_snapshot_id,policy_version,
    evaluation_state,quality_status,
    expected_rows,received_rows,
    missing_rows,nonpositive_rows,
    positive_sum_vnd
FROM dq_demo_quality_evaluation
ORDER BY batch_id,snapshot_version;
~~~

| Batch | v | Eval state | Quality | Received | Missing | Nonpositive | Positive sum |
|---|---:|---|---|---:|---:|---:|---:|
| B-A | 1 | FINAL | **PASS** | 6 | 0 | 0 | **1,100,000** |
| B-B | 1 | FINAL | **FAIL** | 6 | 1 | 1 | **1,450,000** |
| B-C | 1 | PROVISIONAL | **UNKNOWN** | 4 | 0 | 0 | **660,000** |
| B-C | 2 | FINAL | **PASS** | 5 | 0 | 0 | **800,000** |

Verdicts differ **because input versions differ**, not due to arbitrary time-based overrides.

### 13.4. Check Details for B-B and B-C/v1

~~~sql
SELECT batch_id,snapshot_version,
       rule_id,outcome,reason_code
FROM dq_demo_quality_check
WHERE batch_id IN ('B-B','B-C')
ORDER BY batch_id,snapshot_version,rule_id;
~~~

Interpretation:

- **B-B/v1**: `SOURCE_SEALED` PASS, `ROW_COUNT` PASS, `AMOUNT_REQUIRED` **FAIL**, `AMOUNT_POSITIVE` **FAIL**, `CONTROL_SUM` **`NOT_EVALUATED`** because prerequisites failed.
- **B-C/v1**: `SOURCE_SEALED` **UNKNOWN**, `ROW_COUNT` **`NOT_EVALUATED`** (source open), `AMOUNT_REQUIRED` PASS and `AMOUNT_POSITIVE` PASS on the 4 seen rows, `CONTROL_SUM` **`NOT_EVALUATED`**.
- **B-C/v2**: all five rules **PASS**.

This demonstrates why **"PASS on one rule" does not mean "PASS for the batch"**. Inspect overall verdicts alongside rule coverage and dependencies.

## 14. Verifying Evaluation Detail Completeness Before Publish

If the catalog requires 5 rules per snapshot, each evaluation needs **all 5 check details**, with zero `UNKNOWN`/`NOT_EVALUATED` outcomes before publishing PASS under this policy.

~~~sql
SELECT
    e.batch_id,e.snapshot_version,
    e.quality_status,
    COUNT(c.rule_id) AS detail_count,
    COUNT(c.rule_id) FILTER (
        WHERE c.outcome = 'FAIL'
    ) AS failed_checks,
    COUNT(c.rule_id) FILTER (
        WHERE c.outcome IN (
            'UNKNOWN','NOT_EVALUATED'
        )
    ) AS unresolved_checks,
    CASE
        WHEN e.quality_status = 'PASS'
         AND e.evaluation_state = 'FINAL'
         AND COUNT(c.rule_id) = 5
         AND COUNT(c.rule_id) FILTER (
             WHERE c.outcome <> 'PASS'
         ) = 0
            THEN TRUE
        ELSE FALSE
    END AS quality_gate_complete
FROM dq_demo_quality_evaluation AS e
LEFT JOIN dq_demo_quality_check AS c
  ON c.batch_id=e.batch_id
 AND c.snapshot_version=e.snapshot_version
 AND c.evaluation_version=e.evaluation_version
GROUP BY
    e.batch_id,e.snapshot_version,e.quality_status,
    e.evaluation_state
ORDER BY e.batch_id,e.snapshot_version;
~~~

`quality_gate_complete` is TRUE only for **B-A/v1** and **B-C/v2**.

**Explicit limitation:** `COUNT = 5` alone does not prove the **exact five required rules** ran if catalog rules were swapped; the demo relies on a fixed catalog and PK `rule_id`. Production should anti-join `expected_rule_manifest` to reveal missing rules and confirm `policy_version` remains approved.

## 15. PostgreSQL: Publication State, Active Pointer, and Outbox

Once evaluations commit, initialize **`NOT_PUBLISHED`** per evaluation, plus the per-scope active pointer table and outbox event table.

### 15.1. Publication State Table

~~~sql
CREATE TEMP TABLE dq_demo_release_state (
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    publication_status TEXT NOT NULL
        CHECK (publication_status IN (
            'NOT_PUBLISHED','PUBLISHED',
            'SUPERSEDED','RETRACTED'
        )),
    PRIMARY KEY (
        batch_id,snapshot_version,evaluation_version
    ),
    FOREIGN KEY (
        batch_id,snapshot_version,evaluation_version
    ) REFERENCES dq_demo_quality_evaluation (
        batch_id,snapshot_version,evaluation_version
    )
);

INSERT INTO dq_demo_release_state (
    batch_id,snapshot_version,evaluation_version,
    publication_status
)
SELECT
    batch_id,snapshot_version,evaluation_version,
    'NOT_PUBLISHED'
FROM dq_demo_quality_evaluation;
~~~

Quality results are committed yet still **`NOT_PUBLISHED`**. That is an expected valid state, not an error.

### 15.2. Active Publication Pointer

~~~sql
CREATE TEMP TABLE dq_demo_active_pointer (
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    publish_generation INTEGER NOT NULL
        CHECK (publish_generation >= 1),
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_system,business_date),
    FOREIGN KEY (
        batch_id,snapshot_version,evaluation_version
    ) REFERENCES dq_demo_quality_evaluation (
        batch_id,snapshot_version,evaluation_version
    )
);
~~~

**One `(source_system, business_date)` holds at most one active pointer**. This table holds no business rows; it defines **which snapshot readers may see**. While the FK guarantees the evaluation exists, an FK alone does not ensure it PASSED: the publish function below enforces the quality gate and version guards.

### 15.3. Transactional Outbox

~~~sql
CREATE TEMP TABLE dq_demo_publish_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_key TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL
        CHECK (event_type IN (
            'BATCH_PUBLISHED','BATCH_RETRACTED'
        )),
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    batch_id TEXT NOT NULL,
    snapshot_version INTEGER NOT NULL,
    evaluation_version INTEGER NOT NULL,
    publish_generation INTEGER NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    delivered_at TIMESTAMPTZ,
    UNIQUE (
        source_system,business_date,publish_generation
    )
);
~~~

This **outbox commits inside the exact same PostgreSQL transaction as the pointer**. Relays and brokers sit outside the transaction; consumers deduplicate using `event_key` and enforce ordering via `publish_generation`.

## 16. PostgreSQL: Publishing With a Quality Gate and Idempotency

To test B-A and B-C cleanly, define a helper function in session schema `pg_temp`. It performs:

1. Reads evaluation and manifest for the **exact batch, snapshot, and eval**.
2. Requires `FINAL + PASS + source_closed + matching snapshot_id + policy_version`.
3. Confirms all 5 rule details are `PASS` rather than trusting a summary string alone.
4. Acquires a logical lock on `(source_system, business_date)` across cooperating writers.
5. If the pointer already targets the exact version, returns `ALREADY_PUBLISHED` **without emitting another event**.
6. Rejects older versions trying to overwrite newer ones (within the demo's **one batch per source/day** scope).
7. Updates pointer, release state, and outbox **in the same transaction**.

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.publish_approved_batch(
    p_batch_id TEXT,
    p_snapshot_version INTEGER,
    p_evaluation_version INTEGER
)
RETURNS TEXT
LANGUAGE plpgsql
AS $function$
DECLARE
    v_target RECORD;
    v_previous RECORD;
    v_existing BOOLEAN;
    v_generation INTEGER;
    v_rows INTEGER;
BEGIN
    SELECT
        e.batch_id,e.snapshot_version,e.evaluation_version,
        e.quality_status,e.evaluation_state,
        e.policy_version,e.evaluated_snapshot_id,
        m.source_system,m.business_date,
        m.source_closed,m.snapshot_id
    INTO v_target
    FROM dq_demo_quality_evaluation AS e
    JOIN dq_demo_batch_manifest AS m
      ON m.batch_id=e.batch_id
     AND m.snapshot_version=e.snapshot_version
    WHERE e.batch_id = p_batch_id
      AND e.snapshot_version = p_snapshot_version
      AND e.evaluation_version = p_evaluation_version;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Evaluation not found for batch % version % eval %',
            p_batch_id,p_snapshot_version,p_evaluation_version;
    END IF;

    IF v_target.quality_status <> 'PASS'
       OR v_target.evaluation_state <> 'FINAL'
       OR NOT v_target.source_closed
       OR v_target.snapshot_id <>
          v_target.evaluated_snapshot_id
       OR v_target.policy_version <> 'DQ-BATCH-V1'
    THEN
        RAISE EXCEPTION
            'Quality gate rejects batch % snapshot %',
            p_batch_id,p_snapshot_version;
    END IF;

    IF (
        SELECT COUNT(*)
        FROM dq_demo_quality_check AS c
        WHERE c.batch_id=p_batch_id
          AND c.snapshot_version=p_snapshot_version
          AND c.evaluation_version=p_evaluation_version
    ) <> 5
    OR EXISTS (
        SELECT 1
        FROM dq_demo_quality_check AS c
        WHERE c.batch_id=p_batch_id
          AND c.snapshot_version=p_snapshot_version
          AND c.evaluation_version=p_evaluation_version
          AND c.outcome <> 'PASS'
    )
    THEN
        RAISE EXCEPTION
            'Evaluation detail coverage is incomplete';
    END IF;

    -- Writers must share the same lock protocol.
    -- Production can use a control-scope row lock
    -- and publication_epoch instead of a hash lock.
    PERFORM pg_advisory_xact_lock(
        hashtextextended(
            v_target.source_system || '|' ||
            v_target.business_date::TEXT, 0
        )
    );

    SELECT *
    INTO v_previous
    FROM dq_demo_active_pointer
    WHERE source_system = v_target.source_system
      AND business_date = v_target.business_date
    FOR UPDATE;

    v_existing := FOUND;

    IF v_existing THEN
        IF v_previous.batch_id=p_batch_id
           AND v_previous.snapshot_version=p_snapshot_version
           AND v_previous.evaluation_version=p_evaluation_version
        THEN
            RETURN 'ALREADY_PUBLISHED';
        END IF;

        -- DEMO LIMITATION: one batch_id per source/day,
        -- strictly increasing snapshot_version.
        IF v_previous.batch_id <> p_batch_id
           OR v_previous.snapshot_version >= p_snapshot_version
        THEN
            RAISE EXCEPTION
                'Stale or different-batch publication conflict';
        END IF;

        v_generation := v_previous.publish_generation+1;

        UPDATE dq_demo_release_state
        SET publication_status='SUPERSEDED'
        WHERE batch_id=v_previous.batch_id
          AND snapshot_version=v_previous.snapshot_version
          AND evaluation_version=v_previous.evaluation_version
          AND publication_status='PUBLISHED';
    ELSE
        v_generation := 1;
    END IF;

    INSERT INTO dq_demo_active_pointer (
        source_system,business_date,batch_id,
        snapshot_version,evaluation_version,
        publish_generation,published_at
    )
    VALUES (
        v_target.source_system,v_target.business_date,
        p_batch_id,p_snapshot_version,p_evaluation_version,
        v_generation,clock_timestamp()
    )
    ON CONFLICT (source_system,business_date)
    DO UPDATE SET
        batch_id=EXCLUDED.batch_id,
        snapshot_version=EXCLUDED.snapshot_version,
        evaluation_version=EXCLUDED.evaluation_version,
        publish_generation=EXCLUDED.publish_generation,
        published_at=EXCLUDED.published_at
    WHERE dq_demo_active_pointer.publish_generation
        = EXCLUDED.publish_generation-1;

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION
            'Pointer CAS failed: concurrent publication';
    END IF;

    UPDATE dq_demo_release_state
    SET publication_status='PUBLISHED'
    WHERE batch_id=p_batch_id
      AND snapshot_version=p_snapshot_version
      AND evaluation_version=p_evaluation_version
      AND publication_status='NOT_PUBLISHED';

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION
            'Release state transition rejected';
    END IF;

    INSERT INTO dq_demo_publish_outbox (
        event_key,event_type,
        source_system,business_date,
        batch_id,snapshot_version,evaluation_version,
        publish_generation,payload
    )
    VALUES (
        v_target.source_system || '|' ||
          v_target.business_date::TEXT || '|' ||
          p_batch_id || '|' ||
          p_snapshot_version::TEXT || '|' ||
          p_evaluation_version::TEXT || '|' ||
          v_generation::TEXT,
        'BATCH_PUBLISHED',
        v_target.source_system,v_target.business_date,
        p_batch_id,p_snapshot_version,p_evaluation_version,
        v_generation,
        jsonb_build_object(
            'batch_id',p_batch_id,
            'snapshot_version',p_snapshot_version,
            'evaluation_version',p_evaluation_version,
            'quality_status','PASS',
            'publish_generation',v_generation
        )
    );

    RETURN 'PUBLISHED';
END;
$function$;
~~~

**Concurrency limitation:** advisory locks use hashed keys and only coordinate writers that **follow the same protocol**; they do not enforce permissions or block direct table writes. Production needs **role-based access control**, forcing publication exclusively through approved procedures/transactions and avoiding hash-collision lock contention. Unique/foreign keys and CAS predicates add data-layer protection.

**Policy freshness limitation:** the function hard-codes `DQ-BATCH-V1` for simplicity; production must query the active `active_policy_version` effective for that scope and time before allowing release. An evaluation passing under a revoked policy must not publish solely because it says PASS.

### 16.1. Publish B-A and B-C/v2

Run two short transactions:

~~~sql
BEGIN;
SELECT pg_temp.publish_approved_batch(
    'B-A',1,1
) AS result;
COMMIT;

BEGIN;
SELECT pg_temp.publish_approved_batch(
    'B-C',2,1
) AS result;
COMMIT;
~~~

Each returns `PUBLISHED`. Neither B-B nor B-C/v1 is published because both fail the gate.

**Safely verify FAIL/UNKNOWN rejection:** inspect `can_publish_precheck` rather than intentionally throwing an unhandled exception mid-script:

~~~sql
SELECT
    batch_id,snapshot_version,quality_status,
    evaluation_state,
    (
        quality_status='PASS'
        AND evaluation_state='FINAL'
    ) AS can_publish_precheck
FROM dq_demo_quality_evaluation
ORDER BY batch_id,snapshot_version;
~~~

B-A/v1 and B-C/v2 return TRUE; B-B/v1 and B-C/v1 return FALSE. This query is only a **UI precheck**; the publish transaction still verifies manifest, policy, rule details, pointer, and state.

### 16.2. Retrying After Commit

Suppose the client misses the response for B-A due to a timeout and retries:

~~~sql
BEGIN;
SELECT pg_temp.publish_approved_batch(
    'B-A',1,1
) AS retry_result;
COMMIT;
~~~

Result: **`ALREADY_PUBLISHED`**. No second event hits the outbox and the pointer generation does not increment, because that exact target is already active.

If a newer snapshot were already published, retrying the older target would be **rejected**, preventing silent regression to stale data. This is **version fencing**, as opposed to unconditionally accepting retries.

## 17. Serving View: Reading Strictly Approved Snapshots

Create a view reading through the **active pointer**, guarding `PASS` evaluation and `PUBLISHED` release state to protect against partial misconfiguration.

~~~sql
CREATE TEMP VIEW dq_demo_batch_serving AS
SELECT
    p.source_system,p.business_date,
    p.batch_id,p.snapshot_version,
    p.evaluation_version,p.publish_generation,
    s.order_id,s.customer_id,s.amount_vnd
FROM dq_demo_active_pointer AS p
JOIN dq_demo_quality_evaluation AS e
  ON e.batch_id=p.batch_id
 AND e.snapshot_version=p.snapshot_version
 AND e.evaluation_version=p.evaluation_version
JOIN dq_demo_release_state AS r
  ON r.batch_id=e.batch_id
 AND r.snapshot_version=e.snapshot_version
 AND r.evaluation_version=e.evaluation_version
JOIN dq_demo_batch_stage AS s
  ON s.batch_id=p.batch_id
 AND s.snapshot_version=p.snapshot_version
WHERE e.quality_status = 'PASS'
  AND e.evaluation_state = 'FINAL'
  AND r.publication_status = 'PUBLISHED';

SELECT
    source_system,business_date,
    COUNT(*) AS published_rows,
    SUM(amount_vnd) AS published_amount_vnd
FROM dq_demo_batch_serving
GROUP BY source_system,business_date
ORDER BY source_system;
~~~

Result after publishing B-A and B-C/v2:

| Source | Business date | Published rows | Published amount (VND) |
|---|---|---:|---:|
| **PARTNER** | 2026-12-09 | **5** | **800,000** |
| **WEB** | 2026-12-09 | **6** | **1,100,000** |
| **Total** | | **11** | **1,900,000** |

STORE is absent. B-B remains in staging/evaluation for remediation and audit, **unpurged**. B-C/v1 remains preserved in history, **never double-counted**.

### 17.1. Inspect Pointer, Release State, and Outbox

~~~sql
SELECT
    source_system,business_date,batch_id,
    snapshot_version,evaluation_version,
    publish_generation
FROM dq_demo_active_pointer
ORDER BY source_system;

SELECT
    batch_id,snapshot_version,
    publication_status
FROM dq_demo_release_state
ORDER BY batch_id,snapshot_version;

SELECT
    event_type,source_system,batch_id,
    snapshot_version,publish_generation,
    delivered_at
FROM dq_demo_publish_outbox
ORDER BY outbox_id;
~~~

Output:

- `active_pointer`: **2 rows** — WEB/B-A/v1/generation 1 and PARTNER/B-C/v2/generation 1.
- `release_state`: **2 PUBLISHED**, **2 NOT_PUBLISHED** (B-B/v1 and B-C/v1).
- `outbox`: **2 BATCH_PUBLISHED events**, `delivered_at = NULL` because no external relay has run yet.

**`delivered_at = NULL` does not mean DB publication failed.** It means external delivery has not yet been acknowledged. Downstream readers querying the same-DB serving view already see approved data.

### 17.2. Count Batches vs Snapshots Properly

- **3 business batches**: B-A, B-B, B-C.
- **4 staged snapshots**: A/v1, B/v1, C/v1, C/v2.
- **4 evaluations**: one `evaluation_version = 1` per snapshot in the demo.
- **2 published scopes**: WEB/day and PARTNER/day.
- **11 serving rows**: 6 WEB + 5 PARTNER.
- **2 outbox publication events**.
- **0 STORE serving rows**, because B-B quality FAILED.

Never call `2/4 = 50%` the "batch publish rate" when your intended grain is **business batch**: 4 is snapshot evaluations, while business batches total 3. Define whether the denominator is **batch**, **snapshot**, **scope**, or **publication attempt** before computing KPIs.

## 18. Why Not Derive Status Directly from Rows in the Destination Table?

Anti-pattern:

~~~sql
-- Anti-pattern: write straight to serving table
-- before passing quality checks.
INSERT INTO production_orders (...)
SELECT ... FROM staging_orders;

-- Run quality checks afterward.
UPDATE batch_status
SET quality_status = 'FAIL'
WHERE batch_id = 'B-B';
~~~

Once the insert commits, readers observe B-B in the interim window. When checks FAIL, deleting those rows can **erase evidence** or break downstream reports that already read them.

Another anti-pattern:

~~~sql
-- No protection on version or current state:
UPDATE batch_status
SET quality_status='PASS'
WHERE batch_id='B-C';
~~~

If W1 checked v1 while W2 published v2, an unversioned `UPDATE` keyed only by `batch_id` can **stamp PASS on the wrong snapshot**.

**Design fix:**

1. Write to **immutable staging** (blocked from production readers).
2. Bind **evaluations to snapshot key + policy**.
3. Publish via **a versioned pointer guarded by the quality gate**.
4. Readers always join through the pointer or read **atomically swapped** materializations.
5. Never delete FAIL/UNKNOWN evidence just to make reports look "clean."

### 18.1. Materializing Serving Data Instead of Using a View

For large datasets, physical serving tables or files may be needed:

- Write output into an **inactive new materialized version** (e.g., versioned partition, table, or object prefix).
- Verify **row counts, checksums, schema, manifest, and quality PASS** on the **exact physical artifact** to be served.
- Perform an **atomic pointer/manifest swap** or short transaction switching readers to the new version.
- Retain prior versions for rollback/restatement per retention policy.
- On object storage lacking multi-object atomic renames/transactions, publish via **immutable objects + a single atomically updated manifest/pointer** so readers never scan partially written files.
- Across multi-table datasets, all related pointers must share a **publication generation/transaction boundary** or a single catalog snapshot.

**Never call "`INSERT` chunks then `UPDATE status` at the end" atomic** if readers can access chunks before the status changes. What decides safety is whether **production read paths are gated by a committed reference**.

## 19. Mid-Run Failures: What May Exist After a Crash?

No real pipeline avoids all timeouts, process crashes, or network drops. Safe design defines **recovery guarantees** at each failure point.

| Failure Point | Possible Committed State | Recovery Behavior |
|---|---|---|
| Receiving source chunks | **Unsealed** staging/manifest, no quality PASS | Stay UNKNOWN/IN_PROGRESS; do not publish |
| Computing rules on snapshot | No evaluation committed | Retry evaluation on exact snapshot/version or open new attempt |
| Between summary INSERT and details INSERT in **same transaction** | Zero **partial committed results** | ROLLBACK, retry idempotently |
| After evaluation commit, before publish | Valid **`PASS + NOT_PUBLISHED`** | Retry publish after gate re-check |
| Between pointer update and outbox insert in **same transaction** | Zero "half-committed" pointers | Transaction rolls back both; retry |
| After publish commit, client times out | Pointer and outbox **already exist** | Retry returns `ALREADY_PUBLISHED`, no duplicate event |
| After outbox commit, before relay sends | Pointer active, event pending | Relay retries; monitor outbox lag |
| Relay publishes, crashes before marking delivered | Potential duplicate message | Consumer inbox deduplicates by `event_key` |
| Consumer processes then ACK fails | Consumer may receive event again | Idempotent apply per event key |
| Post-publish defect found in good snapshot | Already PUBLISHED, needs revocation | Emit RETRACT/SUPERSEDE event, backfill/restate |
| Stale worker wakes after newer snapshot active | Pointer/generation already advanced | Gate/CAS/epoch blocks stale write |

**Never assign PASS to an evaluation whose rule execution did not complete.** Missing evidence requires `UNKNOWN`, `FAILED_TO_EXECUTE`, `PROVISIONAL`, or an appropriate pipeline error state per contract—never treat inconclusive data as `quality FAIL` either if data itself was not evaluated.

### 19.1. Post-Publication Data Corrections

Suppose B-A is PUBLISHED and later an unaligned invoice is found:

1. **Freeze evidence**: active pointer, evaluation, snapshot, references, and consuming reports.
2. Assess severity and blast radius.
3. If high risk, **retract serving visibility** via transaction updating pointer/release state and emitting `BATCH_RETRACTED`; never erase old evaluation audits.
4. Build a **new versioned snapshot** from raw + correction; re-run rules under active policy.
5. Once PASS and approved, publish the new version and supersede the prior one.
6. Emit backfill/compensation events so downstream refreshes; verify downstream alignment.
7. If reports already shipped, issue a **restatement** referencing `supersedes_report_id`.

**Never mutate a published quality verdict from PASS to FAIL in place without versioning.** The earlier verdict reflected evidence and policy **at that time**; record the **new finding, invalidation event, review decision, and new publication state** to keep the timeline auditable.

### 19.2. When Quality Policies Change

The same snapshot B-A v1 might be evaluated under `DQ-BATCH-V1`, then re-evaluated under `DQ-BATCH-V2` after adding a rule. Create:

~~~text
(B-A, snapshot v1, evaluation v1, policy DQ-BATCH-V1) → PASS
(B-A, snapshot v1, evaluation v2, policy DQ-BATCH-V2) → FAIL
~~~

Updating the **active evaluation pointer** requires separate governance: when does V2 take effect, is it retroactive, and must V1-published data be retracted? The demo publish function in Section 16 only advances `snapshot_version` for **one batch per source/day**; it **does not support switching evaluations on the same snapshot**. Production requires **`publication_generation` + expected current pointer token** to manage that case rather than hacking the function to "allow any higher `evaluation_version`" without policy checks and approval.

## 20. Java 17: Simulating Quality Gates and Publication State

This self-contained **Java 17** program requires no libraries outside the JDK. It registers the same four snapshots, computes row counts, NULLs, nonpositive counts, and positive sums, evaluates PASS/FAIL/UNKNOWN, and simulates publication.

The model separates:

- `Snapshot`: immutable input per batch/version.
- `Evaluation`: quality verdict bound to that exact snapshot.
- `ReleaseStatus`: `NOT_PUBLISHED`, `PUBLISHED`, `SUPERSEDED`.
- `Pointer`: active batch/version and generation per source/day.
- `OutboxEvent`: generation-tagged publication notification.

**Important:** the demo uses `synchronized` and in-memory `Map`s within one JVM solely to illustrate logic. It **lacks crash durability and ACID atomicity** compared to PostgreSQL; if the process dies between `Map.put` calls, state can drop or diverge. In production, persist publication state, pointer, and outbox in a **database transaction** as shown in Section 16.

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.HashSet;

public final class SynchronizedBatchReleaseDemo {
    enum Quality { PASS, FAIL, UNKNOWN }
    enum Release {
        NOT_PUBLISHED, PUBLISHED, SUPERSEDED
    }

    record BatchKey(String batchId, int version) {}

    record Order(String orderId, Long amountVnd) {}

    record Snapshot(
        BatchKey key,
        String sourceSystem,
        LocalDate businessDate,
        int expectedRows,
        long expectedPositiveSumVnd,
        boolean sourceClosed,
        List<Order> orders
    ) {
        Snapshot {
            orders = List.copyOf(orders);
        }
    }

    record Profile(
        int receivedRows,
        int missingRows,
        int nonpositiveRows,
        long positiveSumVnd
    ) {}

    record Evaluation(
        BatchKey key,
        int evaluationVersion,
        Quality quality,
        Profile profile
    ) {}

    record Pointer(
        BatchKey key,
        int evaluationVersion,
        int publishGeneration
    ) {}

    record OutboxEvent(
        String eventKey,
        String sourceSystem,
        LocalDate businessDate,
        BatchKey key,
        int publishGeneration
    ) {}

    static List<Order> orders(
            String prefix, int firstNumber, Long... amounts) {
        List<Order> list = new ArrayList<>();
        for (int i = 0; i < amounts.length; i++) {
            list.add(new Order(
                prefix + (firstNumber + i),
                amounts[i]));
        }
        return list;
    }

    static Profile profile(Snapshot snapshot) {
        int missing = 0;
        int nonpositive = 0;
        long positiveSum = 0;
        Set<String> seen = new HashSet<>();

        for (Order row : snapshot.orders()) {
            if (!seen.add(row.orderId())) {
                throw new IllegalStateException(
                    "Duplicate business key in snapshot");
            }

            Long amount = row.amountVnd();
            if (amount == null) {
                missing++;
            } else if (amount <= 0) {
                nonpositive++;
            } else {
                positiveSum = Math.addExact(
                    positiveSum, amount);
            }
        }

        return new Profile(
            snapshot.orders().size(),
            missing, nonpositive, positiveSum);
    }

    static final class Engine {
        private final Map<BatchKey, Snapshot> snapshots =
            new LinkedHashMap<>();
        private final Map<BatchKey, Evaluation> evaluations =
            new LinkedHashMap<>();
        private final Map<BatchKey, Release> releases =
            new LinkedHashMap<>();
        private final Map<String, Pointer> active =
            new LinkedHashMap<>();
        private final List<OutboxEvent> outbox =
            new ArrayList<>();

        synchronized void register(Snapshot snapshot) {
            if (snapshots.putIfAbsent(
                snapshot.key(), snapshot) != null) {
                throw new IllegalStateException(
                    "Snapshot already exists");
            }
        }

        synchronized Evaluation evaluate(BatchKey key) {
            Evaluation existing = evaluations.get(key);
            if (existing != null) return existing;

            Snapshot snapshot = snapshots.get(key);
            if (snapshot == null) {
                throw new IllegalArgumentException(
                    "Unknown snapshot");
            }

            Profile p = profile(snapshot);
            Quality quality;

            if (!snapshot.sourceClosed()) {
                quality = Quality.UNKNOWN;
            } else if (
                p.receivedRows() != snapshot.expectedRows()
                || p.missingRows() > 0
                || p.nonpositiveRows() > 0
                || p.positiveSumVnd()
                    != snapshot.expectedPositiveSumVnd()
            ) {
                quality = Quality.FAIL;
            } else {
                quality = Quality.PASS;
            }

            Evaluation result = new Evaluation(
                key, 1, quality, p);
            evaluations.put(key, result);
            releases.put(key, Release.NOT_PUBLISHED);
            return result;
        }

        private static String scope(Snapshot s) {
            return s.sourceSystem() + "|"
                + s.businessDate();
        }

        synchronized String publish(BatchKey key) {
            Snapshot snapshot = snapshots.get(key);
            Evaluation evaluation = evaluations.get(key);
            if (snapshot == null || evaluation == null) {
                throw new IllegalStateException(
                    "MISSING_EVALUATION");
            }
            if (evaluation.quality() != Quality.PASS
                || !snapshot.sourceClosed()) {
                throw new IllegalStateException(
                    "QUALITY_" + evaluation.quality());
            }

            String scopeKey = scope(snapshot);
            Pointer old = active.get(scopeKey);

            if (old != null && old.key().equals(key)) {
                return "ALREADY_PUBLISHED";
            }

            // DEMO LIMITATION: one batch per source/day,
            // monotonically increasing batch version.
            if (old != null
                && (!old.key().batchId().equals(
                        key.batchId())
                    || old.key().version() >=
                       key.version())) {
                throw new IllegalStateException(
                    "STALE_OR_DIFFERENT_BATCH");
            }

            int nextGeneration = old == null
                ? 1 : old.publishGeneration()+1;

            if (releases.get(key)
                    != Release.NOT_PUBLISHED) {
                throw new IllegalStateException(
                    "INVALID_RELEASE_TRANSITION");
            }

            if (old != null) {
                releases.put(
                    old.key(), Release.SUPERSEDED);
            }
            active.put(scopeKey, new Pointer(
                key, evaluation.evaluationVersion(),
                nextGeneration));
            releases.put(key, Release.PUBLISHED);

            String eventKey = scopeKey + "|" +
                key.batchId() + "|" + key.version()
                + "|" + nextGeneration;

            outbox.add(new OutboxEvent(
                eventKey, snapshot.sourceSystem(),
                snapshot.businessDate(),
                key, nextGeneration));

            return "PUBLISHED";
        }

        synchronized void showEvaluations() {
            for (Evaluation e : evaluations.values()) {
                Snapshot s = snapshots.get(e.key());
                Profile p = e.profile();
                System.out.printf(Locale.ROOT,
                    "%s/v%d rows=%d/%d missing=%d "
                    + "nonpositive=%d positive_sum=%d quality=%s%n",
                    e.key().batchId(),
                    e.key().version(),
                    p.receivedRows(), s.expectedRows(),
                    p.missingRows(), p.nonpositiveRows(),
                    p.positiveSumVnd(), e.quality());
            }
        }

        synchronized void showServing() {
            long sum = 0;
            int rows = 0;

            for (Pointer pointer : active.values()) {
                BatchKey key = pointer.key();
                Evaluation e = evaluations.get(key);
                if (e.quality() != Quality.PASS
                    || releases.get(key) !=
                        Release.PUBLISHED) {
                    throw new IllegalStateException(
                        "Published state is inconsistent");
                }
                for (Order row : snapshots.get(key).orders()) {
                    if (row.amountVnd() == null
                        || row.amountVnd() <= 0) {
                        throw new IllegalStateException(
                            "Invalid amount in serving");
                    }
                    rows++;
                    sum = Math.addExact(sum, row.amountVnd());
                }
            }
            System.out.printf(Locale.ROOT,
                "published_scopes=%d serving_rows=%d "
                + "serving_sum=%d outbox_events=%d%n",
                active.size(),rows,sum,outbox.size());
        }
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026,12,9);
        Engine engine = new Engine();

        BatchKey a = new BatchKey("B-A",1);
        BatchKey b = new BatchKey("B-B",1);
        BatchKey c1 = new BatchKey("B-C",1);
        BatchKey c2 = new BatchKey("B-C",2);

        engine.register(new Snapshot(
            a,"WEB",day,6,1100000,true,
            orders("A",101,
                120000L,180000L,240000L,
                160000L,300000L,100000L)));

        engine.register(new Snapshot(
            b,"STORE",day,6,1600000,true,
            orders("B",201,
                300000L,400000L,null,
                500000L,-50000L,250000L)));

        engine.register(new Snapshot(
            c1,"PARTNER",day,5,800000,false,
            orders("C",301,
                200000L,120000L,180000L,160000L)));

        engine.register(new Snapshot(
            c2,"PARTNER",day,5,800000,true,
            orders("C",301,
                200000L,120000L,180000L,
                160000L,140000L)));

        for (BatchKey key : List.of(a,b,c1,c2)) {
            engine.evaluate(key);
        }
        engine.showEvaluations();

        System.out.println("publish_A="
            + engine.publish(a));

        try {
            engine.publish(b);
        } catch (IllegalStateException e) {
            System.out.println("publish_B_rejected="
                + e.getMessage());
        }

        try {
            engine.publish(c1);
        } catch (IllegalStateException e) {
            System.out.println("publish_C1_rejected="
                + e.getMessage());
        }

        System.out.println("publish_C2="
            + engine.publish(c2));

        // Retry same target: no duplicate outbox event created.
        System.out.println("retry_A="
            + engine.publish(a));

        engine.showServing();
    }
}
~~~

Expected output:

~~~text
B-A/v1 rows=6/6 missing=0 nonpositive=0 positive_sum=1100000 quality=PASS
B-B/v1 rows=6/6 missing=1 nonpositive=1 positive_sum=1450000 quality=FAIL
B-C/v1 rows=4/5 missing=0 nonpositive=0 positive_sum=660000 quality=UNKNOWN
B-C/v2 rows=5/5 missing=0 nonpositive=0 positive_sum=800000 quality=PASS
publish_A=PUBLISHED
publish_B_rejected=QUALITY_FAIL
publish_C1_rejected=QUALITY_UNKNOWN
publish_C2=PUBLISHED
retry_A=ALREADY_PUBLISHED
published_scopes=2 serving_rows=11 serving_sum=1900000 outbox_events=2
~~~

### 20.1. Key Limitations of the Java Code

- `synchronized` serializes threads only **within the same Engine instance**, not workers in other processes or hosts.
- In-memory `Map` and `List` state disappears on crash with **no durable audit**.
- Multiple sequential `put` calls are not an atomic transaction; production requires PostgreSQL or another transactional store.
- `positive_sum` uses `long` and `Math.addExact` to fail loudly on overflow; high-scale monetary math requires `NUMERIC/BigDecimal` with approved units and rounding.
- The demo omits message relays and consumer ACKs; `outbox_events = 2` means **two events were staged in memory**, not delivered.
- `evaluate()` idempotency returns the existing object on key collision; production must verify **snapshot digest, policy, and request payload** to detect same-key conflicts.
- The code assumes one batch per source/day; multi-batch systems need **scope-level publication generation + CAS**, ordering rules, and late-arrival resolution.
- `Snapshot` wraps an in-memory `List.copyOf` of immutable records; production needs **immutable input snapshots backed by digests and manifests**, not Java records alone.

### 20.2. Translating Logic to Production JDBC

In Java JDBC, replace the `Map.put` sequence with one DB transaction:

~~~java
// Illustrative skeleton: not a complete JDBC program.
// conn is an authenticated, authorized java.sql.Connection.
conn.setAutoCommit(false);
try {
    // 1. Lock / CAS publication scope.
    // 2. Read evaluation + snapshot ID + policy/version.
    // 3. Verify PASS, FINAL, and full detail completeness.
    // 4. Compare expected pointer generation.
    // 5. UPDATE old release state to SUPERSEDED.
    // 6. UPSERT active pointer.
    // 7. UPDATE new release state to PUBLISHED.
    // 8. INSERT unique event into outbox.
    // 9. Verify affected row counts.
    conn.commit();
} catch (Exception ex) {
    conn.rollback();
    throw ex;
} finally {
    conn.setAutoCommit(true);
}
~~~

Real applications require `PreparedStatement`, proper transaction isolation, `SQLException` handling, idempotency, audits, driver configuration, and error classification. This skeleton cannot run standalone because `conn` is uninitialized; **`SynchronizedBatchReleaseDemo`** above is the self-contained runnable Java 17 program.

## 21. Idempotent Delivery and Consumer Fencing

Even when pointer and outbox commit atomically, the relay can deliver a message **twice**. Consumers handle:

~~~text
BATCH_PUBLISHED
  event_key=PARTNER|2026-12-09|B-C|2|1
  source=PARTNER
  business_date=2026-12-09
  batch_id=B-C
  snapshot_version=2
  evaluation_version=1
  publish_generation=1
  snapshot_id=snap-C-v2
~~~

In a consumer database, maintain an **inbox table**:

~~~sql
-- Outline for consumer-side database.
CREATE TABLE consumer_inbox (
    consumer_id TEXT NOT NULL,
    event_key TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    PRIMARY KEY (consumer_id,event_key)
);
~~~

To ensure DB-side idempotency, the consumer inserts into **inbox and applies business effects inside the same transaction**. Inserting into inbox and then calling an external API invites partial failure ("marked processed, external effect lost"). External side effects require their own idempotency protocol or saga.

### 21.1. Fencing by Generation

Suppose PARTNER publishes generation 1 (`C/v2`), then generation 2 (`C/v3`). A broker might deliver generation 2 before generation 1.

Consumers maintain:

~~~text
consumer_current_pointer(
  source_system, business_date,
  latest_applied_generation,
  batch_id, snapshot_version
)
~~~

Upon seeing a generation **less than or equal to** `latest_applied_generation`, the consumer **refuses to overwrite newer state with older state**. If a gap appears (receiving generation 3 before 2), consumer behavior depends on contract: apply the latest full snapshot immediately or wait/replay sequentially. A **current-snapshot consumer** can skip obsolete versions; a **delta or ledger consumer** must process in strict sequence. Never apply one heuristic blindly across every downstream consumer.

**Generation alone does not prove authenticity.** Events still require trusted origin, schema/version validation, authorization, and linkage to an approved publication manifest.

## 22. Handling Post-Publication Defects: Retract, Supersede, and Restatement

Never delete B-A or C/v2 from history just because a newer problem surfaces.

### 22.1. Supersede: A Valid Replacement Exists

Once C/v3 passes quality:

1. Construct C/v3 from a new input snapshot.
2. Evaluate C/v3 against active policy and persist full check details.
3. Publish transaction points PARTNER/day to C/v3.
4. Update C/v2 state to `SUPERSEDED` and C/v3 to `PUBLISHED`.
5. Emit `BATCH_PUBLISHED` with generation incremented to 2.
6. Downstream refreshes to the new generation; reports pinned to old versions either preserve history or restate per policy.

### 22.2. Retract: No Valid Replacement Exists Yet

If a currently `PUBLISHED` snapshot has a confirmed critical defect and no PASS replacement is ready:

- Never point serving to a FAIL or UNKNOWN snapshot merely to "fill the gap."
- Execute a transaction **withdrawing or invalidating the pointer**, marking release state `RETRACTED`, emitting `BATCH_RETRACTED` to outbox, and preserving audit records.
- The serving view exposes **no published snapshot** for that source/day; downstream handles the gap explicitly.
- Choosing between serving **last-known-good** vs surfacing **`DATA_UNAVAILABLE`** depends on business SLAs and timeliness—never auto-restore an older version that might share the same flaw.
- Once a clean replacement passes, publish under policy and backfill/reconcile.

**The Section 16 sample implements `BATCH_PUBLISHED` only, not `RETRACT`.** Production needs an authorized retract transaction with scope lock/CAS, audit reason, incremented generation, and outbox event. Never treat a bare `DELETE` on the pointer table as full downstream recovery.

### 22.3. Incident Closure Template

~~~text
incident_id: INC-20261210-007
source: PARTNER
business_date: 2026-12-09
published_snapshot: B-C/v2, generation=1
finding: reference reconciliation changed after publish
detected_at: 2026-12-10T10:00+07
decision: RETRACT_PENDING_REPAIR
approved_by: data-steward
new_snapshot: B-C/v3 (proposed)
quality_gate: awaiting evaluation
downstream_impact: BI-mart-daily, risk-report
recovery_status: PENDING_RETEST
~~~

An incident is resolved only once **evidence confirms downstream consumers stopped relying on bad data**, never simply when a ticket status says `CLOSED`.

## 23. Monitoring and Auditing Synchronization

Dashboards should measure both **quality outcomes** and **state/publication consistency**.

| KPI | Definition | Risk Detected When Broken |
|---|---|---|
| **Snapshot coverage** | Evaluated snapshots / expected snapshots | Batches arrived without quality checks |
| **Evaluation detail completeness** | Evaluations with full required rules / total evaluations | PASS lacking evidence |
| **Quality PASS/FAIL/UNKNOWN by scope** | Counts by source, day, and policy | Misclassified missing data vs errors |
| **Source close coverage** | Source/days with sealed manifest / expected source/days | Premature UNKNOWN → PASS promotions |
| **Row-count reconciliation** | `actual_rows vs expected_rows` per snapshot | Lost partition or partial batch |
| **Field NULL/invalid rate** | Missing/nonpositive per snapshot | Hard-rule violations |
| **Control-sum reconciliation** | Valid sum vs reference source | Monetary/unit discrepancies |
| **Illegal publication count** | Pointers referencing non-PASS/non-FINAL evaluations | **P0 invariant breach** |
| **Pointer-state mismatch** | Active pointer where release state is not PUBLISHED | Broken serving consistency |
| **Stale publish blocked** | Rejected CAS/version conflicts | Late-worker / retry races |
| **Idempotent retry count** | Retries returning existing state without new events | Double-publication prevention |
| **Outbox pending age** | Age of undelivered/unacked outbox events | Downstream lagging behind DB |
| **Generation gap** | Consumers observing missing generation numbers | Ordering/replay breakage |
| **Publish latency** | `published_at − quality_evaluated_at` | Batch PASSED yet delayed in release |
| **End-to-end freshness** | `consumer_ack_at − business event / seal time` | Consumer SLA adherence |
| **Retracted/superseded count** | Frequency of revoking/replacing published snapshots | Source and rule stability |
| **Backfill/retest coverage** | Impacted downstream consumers verified / expected | Lingering bad external state |

**Never treat "job exit code = 0" as PASS.** Zero exit code means the process terminated normally; quality comes strictly from **evaluation manifests/check results**, and publication must clear the gate.

### 23.1. SQL Diagnostic for Pointer-State Inconsistency

~~~sql
SELECT
    p.source_system,p.business_date,
    p.batch_id,p.snapshot_version,
    p.publish_generation,
    e.quality_status,e.evaluation_state,
    r.publication_status,
    CASE
        WHEN e.quality_status='PASS'
         AND e.evaluation_state='FINAL'
         AND r.publication_status='PUBLISHED'
            THEN 'SYNC_OK'
        ELSE 'SYNC_BROKEN'
    END AS sync_check
FROM dq_demo_active_pointer AS p
JOIN dq_demo_quality_evaluation AS e
  ON e.batch_id=p.batch_id
 AND e.snapshot_version=p.snapshot_version
 AND e.evaluation_version=p.evaluation_version
JOIN dq_demo_release_state AS r
  ON r.batch_id=p.batch_id
 AND r.snapshot_version=p.snapshot_version
 AND r.evaluation_version=p.evaluation_version
ORDER BY p.source_system;
~~~

Against demo data, this returns **2 rows of `SYNC_OK`**. In production, to catch pointers dangling to **deleted evaluations or missing release states**, use **`LEFT JOIN + CASE`** instead of `INNER JOIN` so broken references do not vanish from monitoring output. Foreign keys and restricted deletes reduce—but never eliminate—all schema/migration risks.

### 23.2. Inspecting Pending Outbox Events

~~~sql
SELECT
    event_type,source_system,batch_id,
    snapshot_version,publish_generation,
    EXTRACT(
        EPOCH FROM (clock_timestamp()-created_at)
    ) AS pending_seconds
FROM dq_demo_publish_outbox
WHERE delivered_at IS NULL
ORDER BY created_at;
~~~

Exact seconds depend on query execution time, so there is no fixed expected number here. **Outbox pending does not downgrade quality PASS to FAIL**; it measures **delivery lag** tracked independently.

## 24. Mandatory Test Matrix

| Scenario | Input / Action | Expected Outcome |
|---|---|---|
| Valid closed snapshot | A/v1 has 6/6, valid sums | Quality PASS, publishable |
| NULL amount | B/v1 has one NULL | Quality FAIL, blocked from publish |
| Negative amount | B/v1 has `-50000` | Quality FAIL, finding recorded |
| Open source | C/v1 has only 4/5 | Quality UNKNOWN, not auto-FAIL/PASS |
| Late row arrives | C/v2 has complete 5/5 | PASS on new snapshot, v1 stays in history |
| Summary insert succeeds, detail fails | Same DB transaction | Both roll back, no PASS lacking details |
| Quality PASS, publish unexecuted | Complete eval details | `PASS + NOT_PUBLISHED` valid state |
| Pointer updates, outbox insert fails | Same publish transaction | Both roll back, pointer unchanged |
| Client timeout after publish COMMIT | Exact retry request | `ALREADY_PUBLISHED`, no extra outbox row |
| Concurrent publishers | Stale/lower generation arrives late | CAS/fencing blocks stale writer |
| Unapproved new category/source | Incompatible manifest/policy | `UNKNOWN/NOT_COMPARABLE`, no auto-PASS |
| Critical rule skipped | Detail missing or UNKNOWN | Publish blocked |
| Only 4/5 rows yet all positive | C/v1 | Positive-only check does not pass completeness |
| Duplicate raw order ID | Staging PK rejects row | Capture duplicate rejection without hiding defect |
| Consumer receives event twice | Same `event_key` | Inbox deduplicates to single side effect |
| Consumer receives gen 2 then gen 1 | Network reordering | Refuses to overwrite newer generation |
| PASS snapshot under revoked policy | Publish on later day | Check active policy; block if revoked |
| Post-publish reference error found | Invalidation/review | RETRACT/SUPERSEDE with event and restatement |
| External storage writes partial batch | Writes chunks before manifest | Readers never see chunks prior to atomic swap |
| BI runs multi-query dashboard mid-publish | Pointer flips between queries | Pin generation/snapshot |

**State-synchronization tests must verify failure paths**, not merely happy paths. In particular, run **fault injection** before and after DB COMMIT, after publishing messages, and before consumer ACK.

### 24.1. Invariants Easily Automated as Tests

~~~text
I1. active_pointer ⇒ matching evaluation exists.
I2. active_pointer ⇒ evaluation=FINAL and quality=PASS
    under currently accepted policy.
I3. active_pointer ⇒ matching publication_state=PUBLISHED.
I4. publication_state=PUBLISHED ⇒ exactly one active
    pointer to that evaluation for its publication scope.
I5. one evaluation version ⇒ immutable snapshot ID/hash.
I6. evaluation PASS ⇒ every required hard-rule detail exists
    with acceptable outcome and sample/denominator.
I7. retry same target ⇒ no new pointer generation/outbox event.
I8. stale worker ⇒ cannot reduce publication generation.
I9. downstream applied generation never goes backward.
I10. stage FAIL/UNKNOWN ⇒ no row accessible via serving view.
~~~

In production, not every invariant translates cleanly to **CHECK** or **FK** constraints; you may combine unique partial indexes, triggers, transactional procedures, read permissions, monitoring queries, and property-based tests. What matters is that **every invariant is verifiable, owned, and alerted when violated**.

## 25. Practice Exercises

A data team has source **APP**, business date **2026-12-10**, batch `B-D`. The manifest expects **5 records** and a positive amount sum of exactly **1,000,000 VND**. First closed snapshot v1 holds:

| Order | Amount v1 (VND) |
|---|---:|
| D401 | 100,000 |
| D402 | 200,000 |
| D403 | 150,000 |
| **D404** | **NULL** |
| D405 | 250,000 |

After retrieving authoritative invoices, D404's amount is confirmed as **300,000 VND**. The team builds snapshot **v2**, still 5 records, replacing D404 with 300,000. Both versions get `evaluation_version = 1` under the same `DQ-BATCH-V1` policy with the same hard gates as the main example.

**Questions**

1. Calculate `received_rows`, `missing_rows`, `invalid_rows`, and `sum_positive` for B-D/v1.
2. Should B-D/v1 receive `PASS`, `FAIL`, or `UNKNOWN` if the source is closed and amount is required?
3. If the source was actually **still open**, which status applies and what must be forbidden?
4. Calculate total amount and status for B-D/v2.
5. If v1 quality is FAIL yet a client requests publishing v1, how should the server respond? Can the APP/day pointer be updated?
6. If v2 quality summary says PASS yet **all rule details** were not stored, can it publish?
7. If v2 fully passed evaluation yet no APP/day pointer exists, which quality and publication states apply?
8. If publishing v2 committed cleanly yet the HTTP response dropped, what should an identical retry return and does the outbox get another event?
9. If the outbox committed yet the relay crashed, does the in-DB serving view see v2? Have external consumers definitely received it?
10. If B-D/v3 is published and W1 tries to publish B-D/v2, what guards block version regression?
11. Explain why you must not UPDATE v1 to fill D404 and keep calling it v1.
12. Count total `staged rows` across v1 and v2; how many **distinct orders** exist in the actual batch?
13. If both APP and WEB use order ID `D401`, which keys must form the staging key?
14. Give a scenario where quality PASSED yet later requires `RETRACTED`; should the old evaluation record be deleted?
15. Sketch the serving SQL query joining active pointer and evaluation gates.
16. Contrast **quality status**, **publication status**, and **outbox delivery status**.
17. List at least **12 metadata fields** required to reconstruct a published record.
18. When a dashboard executes three queries at different moments and a publish occurs in between, how do you ensure all three reflect the same snapshot?
19. If policy V2 adds a critical rule causing snapshot B-D/v2 to FAIL, can you keep V1's PASS record? How do you reflect the updated publication stance?
20. Propose five failure-injection tests and their expected results.

### 25.1. Suggested Answers

**Question 1.** B-D/v1 has **5/5 records**, `missing_rows = 1`, `invalid_rows = 0` defining invalid as `amount <= 0` among non-null values. Positive sum:

\[
100000+200000+150000+250000
=\boxed{700000\text{ VND}}.
\]

Record-level missing rate is **1/5 = 20%**.

**Question 2.** **FAIL**, because the source is closed and a required amount is missing. Control sum should not independently report PASS/FAIL when missing values prevent complete reconciliation; mark the dependent rule `NOT_EVALUATED` and fail `AMOUNT_REQUIRED`.

**Question 3.** If the source is still open, overall verdict is **UNKNOWN/PROVISIONAL** awaiting complete data despite the NULL. Do not publish unverified snapshots, and do not mark PASS just because received count equals expected count.

**Question 4.** v2 has 5 positive amounts:

\[
700000+300000=\boxed{1000000\text{ VND}}.
\]

Assuming source closed, snapshot sealed, manifest matched, and hard gates cleared, **PASS**.

**Question 5.** Reject publication at the quality gate; leave the pointer untouched. Return a clear error **`QUALITY_GATE_REJECTED`** with `batch_id`, `snapshot_version`, and `evaluation_version` for investigation.

**Question 6.** No. A summary PASS missing rule details is an **incomplete evaluation**, ineligible for publication. Single-transaction writes prevent this primarily; publish-time rule-manifest validation acts as the second line of defense.

**Question 7.** **Quality = PASS; publication = NOT_PUBLISHED**. This is a valid pending-publish state—neither FAIL nor "published."

**Question 8.** If the pointer already targets B-D/v2 and payload/request match, return **`ALREADY_PUBLISHED`** (or replay the committed response per API contract), **without incrementing generation or duplicating outbox events**.

**Question 9.** **Yes**, same-DB readers via the serving pointer already see v2 after COMMIT. **No guarantee** exists that external consumers received it; outbox stays pending until relay and consumer ACK complete.

**Question 10.** Enforce `expected_pointer_generation`, scope locks, CAS, and monotonic versions/epochs. While v3 is active, retrying v2 fails with **`STALE_PUBLICATION_REJECTED`**.

**Question 11.** Updating v1 post-evaluation breaks the binding between the stored PASS/FAIL verdict and the snapshot bytes; reproducibility, consistency, and lineage collapse. Create v2 with a fresh manifest and hash.

**Question 12.** v1 has 5 rows and v2 has 5 rows, totaling **10 historical snapshot rows**. Yet only **5 distinct orders** exist in batch B-D; serving exposes **only one version**.

**Question 13.** At minimum `(tenant_id, source_system, batch_id, snapshot_version, business_key)` per approved grain. If IDs share a global namespace or allow multiple records per key, state that explicitly in the contract. Never key solely on global `order_id` when multiple sources can collide.

**Question 14.** Example: post-publication discovery of a verified invoice reference change or broken schema mapping. Apply `RETRACTED` or `SUPERSEDE` with version/decision metadata and downstream correction; **never delete the old evaluation**, as auditing requires reconstructing what happened.

**Question 15.** Sketch:

~~~sql
SELECT s.*
FROM active_pointer AS p
JOIN quality_evaluation AS e
  ON e.batch_id=p.batch_id
 AND e.snapshot_version=p.snapshot_version
 AND e.evaluation_version=p.evaluation_version
JOIN stage_snapshot AS s
  ON s.batch_id=p.batch_id
 AND s.snapshot_version=p.snapshot_version
WHERE e.quality_status='PASS'
  AND e.evaluation_state='FINAL';
~~~

Production must additionally enforce `publication_state = PUBLISHED`, approved policy, scope/tenant, read authorization, and snapshot hash. Full runnable SQL against demo tables is in Section 17.

**Question 16.** Quality indicates **whether the snapshot passed rules**; publication indicates **whether serving exposes that snapshot to readers**; outbox delivery indicates **whether external systems received/processed the announcement**. All three progress independently over time.

**Question 17.** Examples: `batch_id`, `tenant_id`, `source_system`, `business_date`, `snapshot_version`, `snapshot_id/hash`, `expected_rows`, `received_rows`, `expected_control_sum`, `observed_control_sum`, `evaluation_version`, `policy_version`, `quality_status`, `rule_result_manifest`, `publication_status`, `publish_generation`, `published_at`, `outbox_event_key`, `source_watermark`, `source_closed`, `evaluated_at`, `owner/approval`, `result_version`, `supersedes_id`.

**Question 18.** Pin `publish_generation` or `snapshot_id` at dashboard load and pass it into all three queries, or wrap the queries in a **read-only repeatable-read/snapshot transaction**. Never fire three independent `SELECT current pointer` queries assuming they observe the same version.

**Question 19.** Keep the immutable V1 PASS evaluation as **historical truth under policy V1**; add a V2 FAIL evaluation under policy V2 and govern retroactive impact. If policy V2 applies to already-published data, trigger a review for **RETRACT/SUPERSEDE** or formal risk acceptance—never overwrite V1's status or ignore the new violation.

**Question 20.** Examples: crash between summary/detail inserts → full rollback; crash after eval commit before publish → `PASS + NOT_PUBLISHED`; crash between pointer/outbox writes → both roll back; client timeout post-COMMIT → idempotent replay; relay crash post-publish before ACK → idempotent retry; stale worker → CAS rejection; verify downstream holds latest generation across duplicate/reordered deliveries.

## 26. Implementation Checklist

- [ ] Defined **batch, snapshot, evaluation, and publish scope** at exact grain without conflating versions with job runs.
- [ ] Separated **processing, quality, publication, and delivery states**.
- [ ] Defined **quality PASS/FAIL/WARN/UNKNOWN** and rule-level `NOT_EVALUATED`.
- [ ] Locked **source watermark/manifest, business timezone, expected counts/sums, and completeness**.
- [ ] Protected **immutable staging**, verifiable snapshot ID/hash, and new versions for late arrivals.
- [ ] Maintained **rule manifest/version**, hard gates, and complete check-detail verification.
- [ ] Persisted **evaluation summary + details/evidence atomically**.
- [ ] Blocked **FAIL, UNKNOWN, missing references, and policy mismatches** from publishing.
- [ ] Served consumers exclusively via **active pointer** or atomic materialized-manifest swap.
- [ ] Updated **pointer, publication state, and outbox atomically** inside the DB.
- [ ] Guarded against **stale workers and races using CAS and publication generations**.
- [ ] Enforced **idempotency keys/payload verification** and safe timeout retries.
- [ ] Handled **partial sources, `source_closed`, late arrivals, re-evaluations, and policy upgrades**.
- [ ] Blocked **staging bypass** via permissions, views, and API contracts.
- [ ] Implemented **consumer inbox deduplication + generation fencing** for external delivery.
- [ ] Tracked **event ordering, replay, delivery lag, DLQ, and ACK state**.
- [ ] Prepared **retract/supersede, lineage, backfill, and restatement** workflows after incidents.
- [ ] Monitored KPIs for **detail coverage, quality-publication sync, completeness, latency, and stale conflicts**.
- [ ] Executed **failure-injection tests** across transaction and external delivery boundaries.
- [ ] Verified **serving row counts and sums reflect only the active snapshot**, never double-counting staging history.

## 27. Key Takeaways

- **Quality checks and publication are distinct decisions.** A PASS snapshot can legitimately sit `NOT_PUBLISHED`; an UNKNOWN or FAIL snapshot must never enter serving when policy forbids it.
- **Evaluate only immutable snapshots.** Bind evaluations to `batch_id`, `snapshot_version`, `evaluation_version`, `policy_version`, and snapshot ID/hash.
- **Never allow a PASS verdict to commit without its check details**: commit in one transaction and verify rule-manifest coverage.
- **Never write directly to serving and validate afterward** if readers can observe unvetted rows.
- A **publication pointer** or **atomic manifest swap** makes active state unambiguous and shields readers from defective staging snapshots.
- **Updating pointer, publication state, and outbox in one transaction** eliminates half-published states inside a single PostgreSQL database.
- **Leaving the database makes delivery an asynchronous problem**, requiring outbox/inbox tables, idempotency, acknowledgments, and generation fencing rather than claiming cross-system exactly-once.
- In the running example, B-A PASSES, B-B FAILS, B-C/v1 is UNKNOWN, and B-C/v2 PASSES; serving contains **11 rows** totaling **1,900,000 VND**, excluding STORE and PARTNER v1.
- **`snapshot_version`, `evaluation_version`, and `publish_generation`** serve distinct purposes; multi-batch production systems need scope-level generation plus CAS.
- **Rollback/retraction after publish never erases history**: emit corrective events, preserve audits, and retest/backfill downstream.
- **Pick the right denominator** when reporting snapshot coverage, business-batch publish rates, impacted records, and outbox events.

In **DATA_QUALITY**, synchronizing result writes with quality check status preserves one concrete promise to data consumers: **every published record traces back to an evaluated, immutable snapshot validated under known rules at a verifiable point in time**. When staging stays isolated, evaluations commit complete evidence, publication flips atomically, retries stay idempotent, and stale workers are fenced out, teams can uphold **completeness, validity, accuracy, consistency, uniqueness, and timeliness** without trading trust for speed.
