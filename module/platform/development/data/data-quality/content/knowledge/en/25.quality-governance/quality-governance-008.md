# Recording Evaluation Evidence, Decisions, and Change History

## Learning Objectives

In the **Quality Governance** chapter of **DATA_QUALITY**, saying "the data passed" is trustworthy only if you can answer: **passed under which rule, on which data version, evaluated when, using which reference source, decided by whom, and how did outcomes change over time?** A single column storing the latest quality score cannot explain why publication was blocked yesterday yet permitted today.

DATA_QUALITY evaluates **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; learners practice data profiling, defining rules and metrics, anomaly detection, handling defective records, pipeline monitoring, and controls in **SQL and Java**. This lesson turns check outputs into **reproducible governance evidence**, distinguishing source observations, validator verdicts, and release decisions.

After this lesson, learners can:

1. Distinguish **raw observation, metric measurement, evaluation result, evidence artifact, governance decision, exception/waiver, and publication event**.
2. Design identities and versioning for **dataset snapshots, rule versions, reference snapshots, evaluation runs, evidence, decisions, and release actions**.
3. Explain why **FAIL must never be rewritten to PASS via an exemption**, and why unexecuted/ERROR/UNKNOWN checks do not prove good data.
4. Compare **append-only history, immutable snapshots, SCD Type 2, decision superseding**, and current-state projections.
5. Build contracts covering **numerator, denominator, eligible population, threshold, affected IDs, as-of time, lineage, integrity, and approval authority**.
6. Walk through a scenario with **6 orders, two snapshots S1/S2, two evaluations EV1/EV2, three decisions D1/D2/D3, and one waiver W1**.
7. Write PostgreSQL storing snapshots, rules, frozen evidence, approvals, decisions, gates, and reconciliation against an **independent oracle**.
8. Write Java 17 using **BigDecimal/Instant**, checking invariants, exception policies, decisions, and immutable history.
9. Design **retention, access control, tamper evidence, idempotent replay, dual control, and rollback**.
10. Build dashboards that do not conflate **data-quality PASS**, **conditional release decisions**, **under-evidenced checks**, and **published status**.

> **Principle:** **Evidence records what was checked; evaluation outcomes reflect data state; decisions reflect authority and accepted risk; history preserves every change.** A waiver decision **never turns FAIL data into PASS**.

## 1. Six artifacts that must be stored separately

### 1.1. Data observation — observation

~~~text
batch_id         ORDERS-20261120
snapshot_id      S1
order_id         O103
customer_id      NULL
amount_usd       30.00
event_at_utc     2026-11-20T10:02:00Z
received_at_utc  2026-11-20T10:02:40Z
~~~

An **observation** is a fact seen inside a snapshot. It **carries no self-contained verdict**, because `NULL` may be valid or invalid depending on rule applicability. Preserve source, timestamps, schema/snapshot version, and provenance.

### 1.2. Measurement — measurement

~~~text
metric_id          CUSTOMER_PRESENT_RATE
population_grain   logical order
scope              ORDERS-20261120
snapshot_id        S1
eligible_orders    6
present_customers  5
numerator          5
denominator        6
numeric_value      83.333...%
measurement_as_of  2026-11-20T12:05:00Z
~~~

Store **both numerator and denominator**, not merely a rounded percentage: 5/6 and 500/600 share the same ratio while differing drastically in business impact. Zero denominators require `N/A` or `UNKNOWN` per contract—never auto-return 100%.

### 1.3. Evaluation result — evaluation

~~~text
evaluation_id       EV1
rule_id             CUSTOMER_COMPLETENESS
rule_version        v1
comparison          numerator = denominator
measured            5/6
status              FAIL
affected_id_set     [O103]
evaluated_at        2026-11-20T12:05:00Z
validator_build     dq-java17-v1
evidence_ref        evidence://EV1/CUSTOMER_COMPLETENESS
~~~

An evaluation is the **validator's verdict** over specific data and rules. Distinguish **PASS, FAIL, UNKNOWN, ERROR, NOT_RUN**, and never fill 0 violations when checks did not run. A PASS whose numerator fails to meet threshold is **INVALID_EVIDENCE**.

### 1.4. Evidence bundle — evidence

An evidence bundle includes:

- Source manifest, snapshot, watermark/cutoff, and expected IDs.
- Rule/config version: formula, threshold, eligibility, and applicability.
- Eligible population: IDs, count, grain, and justified exclusions.
- Validator provenance: code commit/build, execution trace, start/finish times.
- Metric observations: numerator, denominator, affected IDs, and diagnostic SQL.
- Reference snapshot: ledger/customer registry and FINAL status.
- Integrity data: checksum/digest, signature, immutable object version, and access log.
- Lineage: evaluation ID, source/reference snapshots, rule version, and as-of timestamp.

Expired log links are insufficient for auditing; enforce **evidence retention**. A standalone hash alone does not prove business correctness.

### 1.5. Governance decision — decision

~~~text
decision_id       D1
evaluation_id     EV1
decision_code     BLOCKED
recorded_at       2026-11-20T12:08:00Z
decision_owner    data_product_owner
reason            2 FAIL + 1 UNKNOWN
source_snapshot   S1
waiver_id         NONE
~~~

A decision applies evaluation results, policies, scope, and approvals to **BLOCK, HOLD, RELEASE, or RELEASE_WITH_EXCEPTION**. When new evidence or approvals arrive, append a **new decision linked via `supersedes`**—never UPDATE older decisions.

### 1.6. Publication event — publication

~~~text
publication_id      PUB1
approved_decision   D3
released_snapshot   S2
publication_state   SIMULATED_PUBLISHED
idempotency_key     ORDERS-20261120|S2|D3
published_at        2026-11-20T12:29:00Z
consumer_contract   orders-daily-v1
~~~

This is a **simulation**, not an actual release. A RELEASE decision does not guarantee the publish job succeeded; track publication actions separately to catch **approved-but-failed jobs** or **wrong-snapshot publishes**.

## 2. Timeline and historical immutability

### 2.1. Observation, evaluation, decision, and publication are four distinct states

~~~mermaid
flowchart LR
    A["Source snapshot S1"] --> B["Evaluation EV1"]
    B --> C["Decision D1: BLOCKED"]
    A --> D["Correction + snapshot S2"]
    D --> E["Evaluation EV2"]
    E --> F["Decision D2: BLOCKED"]
    F --> G["Waiver W1 approved"]
    G --> H["Decision D3: RELEASED_WITH_EXCEPTION"]
    H --> I["Publication PUB1 for S2"]
    B -. "Preserved" .-> E
    C -. "Immutable history" .-> H
~~~

**S1/EV1/D1 remain intact after S2/EV2/D3.** D3 can point to the **same EV2** as D2 because waiver W1 was approved afterward. Never alter EV2 to turn FAIL into PASS.

### 2.2. Why not UPDATE current status?

A table storing only the latest status cannot answer:
- At 12:05, did completeness FAIL?
- Did EV1 use S1 or S2? Was ledger L1 FINAL yet?
- How late was O104, and who accepted the risk?
- Was anything released before W1 was approved?
- Was data corrected, waived, or excluded from the denominator?

Persist **append-only facts and decisions** and derive **current projections** from them; projections are not the sole source of historical truth.

### 2.3. Comparing append-only with SCD Type 2

| Storage model | Characteristic | Use case |
|---|---|---|
| **Append-only events** | Writes new facts/decisions; never edits prior versions | Audit events, approvals, check results |
| **Immutable snapshots** | Each snapshot ID locks its payload | Source, ledger, rule definitions |
| **SCD Type 2** | Multiple entity versions via `valid_from`/`valid_to` | Master data and owner mappings |
| **Current-state projection** | Query exposing latest state | Rebuildable dashboards/APIs |
| **Mutable work queue** | Updates retry count / `next_retry_at` | Schedulers—never replaces audit ledger |

Because SCD2 can issue `UPDATE` on `valid_to`, it is **not automatically equivalent to physical append-only storage**. For strong audits, persist change events and materialize SCD2 projections from them.

### 2.4. Valid time vs recorded time

- **Valid/effective time:** when the business fact or rule takes effect.
- **Recorded/system time:** when the system learned of and recorded the fact.

O103 receives a fixed `customer_id` at 12:15 in S2; **S1 at 12:05 still holds NULL**. Bitemporal tracking answers both "which rule applied at event time?" and "when deciding at 12:08, what did the organization know?" Never use wall-clock runtime when replaying historical fixtures.

### 2.5. Categories of change

| Change | How to store |
|---|---|
| O103 NULL -> C03 | Source correction **S2**, retain S1 |
| Ledger L1 pending -> L2 FINAL | New reference snapshot, retain L1 |
| Timeliness SLA 300 -> 600 seconds | New rule version + new evaluation, keep v1 untouched |
| O104 still late yet accepted | **Waiver W1**, quality verdict stays FAIL |
| BLOCK -> RELEASED_WITH_EXCEPTION | **Decision D3**, supersedes D2 |
| Publisher sent S1 instead of S2 | Publication incident, do not edit D3 |
| Checker crashed / skipped | ERROR/NOT_RUN evidence, never auto-PASS |

## 3. Identity, scope, population, and control authority

### 3.1. Grain per artifact

| Artifact | Grain | Logical key |
|---|---|---|
| Expected manifest | One batch and one expected order | `(manifest_id, order_id)` |
| Source snapshot | One order row in a snapshot | `(snapshot_id, source_row_no)` |
| Reference ledger | Expected amount per version | `(ledger_snapshot_id, order_id)` |
| Rule catalog | One rule/version | `(rule_id, rule_version)` |
| Evaluation run | One evaluation over scope/ruleset | `evaluation_id` |
| Check evidence | One outcome per eval × rule | `(evaluation_id, rule_id)` |
| Waiver | Scope/rule/affected IDs/time | `waiver_id` |
| Decision | One governance decision | `decision_id` |
| Publication action | One idempotent release operation | `publication_id` |

Across multiple tenants or sources, namespace `order_id` per contract rather than merging business events that happen to share string IDs.

### 3.2. Requirements for a valid PASS

1. Matching **source snapshot, batch, schema, watermark, and expected ID manifest**.
2. Matching **rule ID/version, threshold, eligible population, and applicability**.
3. Checker **executed successfully**—never reuse historical PASS results for a new run.
4. Valid numerator/denominator; complete affected IDs and evidence pointer.
5. Ledger/reference marked **FINAL** before asserting accuracy.
6. Consistent execution trace, as-of timestamp, checksum, and version/source lineage.
7. Rule inventory covers every dimension and scope required by the consumer.

No execution attempt -> **NOT_RUN**, checker crash -> **ERROR**, unsealed reference -> **UNKNOWN**, mismatched snapshot/version evidence -> **STALE_EVIDENCE**. Absence of PASS proof does not prove data FAILed, yet fails release gates when the rule is mandatory.

### 3.3. Evidence across the six dimensions

| Dimension | Example metric | Evidence |
|---|---|---|
| **Completeness** | present customer / eligible orders | Required-field rule, missing IDs, manifest |
| **Validity** | amount in domain / eligible | Type/range/comparator |
| **Accuracy** | amount equals FINAL ledger / eligible | Independent ledger snapshot |
| **Consistency** | customer mapping aligned | Effective-date references and lineage |
| **Uniqueness** | distinct order IDs / observed rows | Duplicate groups/grain |
| **Timeliness** | `0 <= receive - event <= 300s` / eligible | UTC event/received timestamps and SLA |

You cannot declare all six dimensions passing if only completeness and uniqueness ran; maintain an explicit **coverage matrix and rule inventory**.

### 3.4. Do not leak sensitive data into audit logs indiscriminately

Never copy PII or raw payloads into broad-access incident logs, and never place keys or tokens in evidence. Unkeyed hashes of emails or phone numbers remain dictionary-searchable—a checksum is not anonymization. Store **pseudonymous IDs, protected evidence pointers, digests, and reasons**. Retention, legal holds, and erasure/rectification must obey applicable policies; append-only **never permits keeping PII indefinitely**.

## 4. Governance fixture: one batch, two snapshots, three decisions

### 4.1. Shared contract

~~~text
data_product                 orders_daily
batch_id                     ORDERS-20261120
expected_manifest_id         M1
expected_order_ids           O101 ... O106
expected_logical_orders      6
currency                     USD
rule_set_version             dq-orders-v1
rule_thresholds              100% on four required rules
timeliness_SLA_seconds       300 inclusive
source_snapshot_initial      S1
source_snapshot_corrected    S2
ledger_snapshot_pending      L1
ledger_snapshot_final        L2
evaluation_1                 EV1
evaluation_2                 EV2
decision_1                   D1 BLOCKED
decision_2                   D2 BLOCKED
waiver                       W1 O104 timeliness only
decision_3                   D3 RELEASED_WITH_EXCEPTION
publication_simulation       PUB1 S2/D3
~~~

All times use fixed UTC independent of execution time. The batch holds **6 IDs and 6 source rows in both S1 and S2**; only O103 is corrected. Late order O104 retains its original event and receive timestamps.

### 4.2. Two source versions with immutable timestamps

| order_id | Amount (USD) | customer in S1 | customer in S2 | Event time UTC | Receive time UTC | Lag |
|---|---:|---|---|---|---|---:|
| O101 | 10.00 | C01 | C01 | 10:00:00 | 10:00:30 | 30 s |
| O102 | 20.00 | C02 | C02 | 10:01:00 | 10:01:45 | 45 s |
| **O103** | 30.00 | **NULL** | **C03** | 10:02:00 | 10:02:40 | 40 s |
| **O104** | 40.00 | C04 | C04 | 10:03:00 | **10:09:00** | **360 s** |
| O105 | 50.00 | C05 | C05 | 10:04:00 | 10:04:50 | 50 s |
| O106 | 60.00 | C06 | C06 | 10:05:00 | 10:06:20 | 80 s |

Total source amount is **210.00 USD** in both S1 and S2:

\[
10+20+30+40+50+60=210.00
\]

**210.00 is merely a source diagnostic total**, not yet released revenue. O103 is a completeness defect in S1. O104 arrives 360 seconds late against the 300-second SLA in **both snapshots**. Never alter historical timestamps to erase an actual violation.

### 4.3. Four mandatory rules

| rule_id | Measurement | Threshold | EV1/S1 | EV2/S2 |
|---|---|---|---|---|
| **CUSTOMER_COMPLETENESS** | Nonblank customer_id / 6 expected orders | 6/6 | **FAIL 5/6**, O103 | **PASS 6/6** |
| **ORDER_UNIQUENESS** | Distinct order_id / observed rows | 6/6 | **PASS 6/6** | **PASS 6/6** |
| **EVENT_TIMELINESS** | `0 <= received - event <= 300s` / 6 orders | 6/6 | **FAIL 5/6**, O104 | **FAIL 5/6**, O104 |
| **LEDGER_AMOUNT_ACCURACY** | Equal FINAL independent ledger / 6 orders | 6/6 | **UNKNOWN**, L1 not FINAL | **PASS 6/6**, L2 FINAL |

~~~text
EV1:
 PASS=1 (uniqueness)
 FAIL=2 (completeness, timeliness)
 UNKNOWN=1 (accuracy)
 D1=BLOCKED

EV2:
 PASS=3 (completeness, uniqueness, accuracy)
 FAIL=1 (timeliness)
 UNKNOWN=0
 D2=BLOCKED

D3:
 based_on=EV2
 approved waiver W1 covers EVENT_TIMELINESS / O104 only
 decision=RELEASED_WITH_EXCEPTION
 EV2 timeliness remains FAIL 5/6
~~~

**Do not mark EV2 as 4/4 PASS** once W1 is approved: D3 is conditional risk acceptance, **not a re-measurement making historical data on time**.

### 4.4. Auditable timeline

| UTC time 2026-11-20 | Action | Artifact |
|---|---|---|
| 12:00 | Seal S1; ledger L1 not yet FINAL | S1, L1 |
| 12:05 | Run four checks on S1/L1 | EV1 + four results |
| 12:08 | Two FAILs, one UNKNOWN | **D1 BLOCKED** |
| 12:15 | Source correction O103; ledger L2 FINAL | S2, L2 |
| 12:20 | Re-evaluate S2/L2 | EV2 + four results |
| 12:23 | O104 timeliness still FAIL | **D2 BLOCKED** |
| 12:25 | Approve scoped exception | **W1 APPROVED** |
| 12:28 | New decision based on EV2 and W1 | **D3 RELEASED_WITH_EXCEPTION** |
| 12:29 | Emit simulated publication event for S2 | **PUB1** |

At 12:24, the authoritative state was **BLOCKED**, even though post-12:28 dashboards show D3. Query **as-of decision time** to reconstruct history accurately.

### 4.5. Contents of waiver W1

~~~text
waiver_id                   W1
batch_id                    ORDERS-20261120
evaluation_id               EV2
source_snapshot             S2
rule_id                     EVENT_TIMELINESS
affected_order_ids          [O104]
observed_latency_seconds    360
SLA_seconds                 300
requested_by                operations
approved_by_data_owner      data_owner
approved_by_risk_owner      risk_owner
valid_from                  2026-11-20T12:25:00Z
expires_at                  2026-11-21T12:25:00Z
reason                      consumer accepts 60s excess for O104
compensating_control        late flag + downstream notification
corrective_action_owner     ingestion_platform
state                       APPROVED
~~~

The waiver **does not apply to customer defects, ledger mismatches, other batches, or other events**. It is time-bounded, approved by two distinct people different from the requester, and rejects any blanket "waive all" for arbitrary FAILs.

### 4.6. Governance metrics that must stay separate

| Metric | EV1 | EV2 |
|---|---:|---:|
| Required rule slots | 4 | 4 |
| PASS slots | 1 | 3 |
| FAIL slots | 2 | 1 |
| UNKNOWN slots | 1 | 0 |
| Execution evidence coverage | `4/4=100%` | `4/4=100%` |
| Decisive PASS/FAIL coverage | `3/4=75%` | `4/4=100%` |
| Strict quality pass coverage | `1/4=25%` | `3/4=75%` |
| Verified-only pass rate | `1/3≈33.33%` | `3/4=75%` |
| Full-coverage release without waiver | BLOCKED | BLOCKED |

**D3 allowing an exception release does not lift strict quality pass coverage to 100%.** Nor should `PASS/(PASS+FAIL)` hide EV1's UNKNOWN slot. Coverage across all six dimensions must be evaluated against the product's full rule inventory rather than inferred from these four illustrative rules.

## 5. Evidence bundle, lineage, and integrity

### 5.1. Required fields in evidence records

~~~text
manifest_id / batch_id / expected_ids / source_window
source_snapshot_id / source_schema_version / source_watermark
reference_snapshot_id / reference_finalized_at
rule_set_version / rule_id / rule_version / threshold
evaluation_id / started_at / completed_at / evaluation_as_of
validator_build_id / code_commit / execution_trace_id
metric_numerator / metric_denominator / eligible_population
affected_ids / result_status / reason_code
evidence_object_ref / evidence_digest / digest_algorithm
canonicalization_version / artifact_signature
decision_id / decision_code / policy_version
waiver_id / waiver_scope / approvals / valid_from / expires_at
supersedes_decision_id / decision_recorded_at
publication_id / published_snapshot_id / consumer_contract
release_idempotency_key / access_audit / retention_class
~~~

Do not cram everything into one table; enforce **exact linking keys** so any decision or incident can reconstruct its full evidence bundle.

### 5.2. Relational model

~~~mermaid
erDiagram
    MANIFEST ||--o{ SOURCE_SNAPSHOT : scopes
    SOURCE_SNAPSHOT ||--o{ EVALUATION_RUN : evaluated_by
    REFERENCE_SNAPSHOT ||--o{ EVALUATION_RUN : provides_reference
    RULE_VERSION ||--o{ CHECK_EVIDENCE : evaluated_as
    EVALUATION_RUN ||--o{ CHECK_EVIDENCE : produces
    EVALUATION_RUN ||--o{ GOVERNANCE_DECISION : based_on
    EVALUATION_RUN ||--o{ WAIVER : exception_for
    WAIVER o|--o{ GOVERNANCE_DECISION : authorizes
    GOVERNANCE_DECISION ||--o{ PUBLICATION_ACTION : permits
~~~

One evaluation produces multiple check-evidence rows and can inform **multiple sequential decisions**. A decision references **exactly one frozen evaluation** and optionally a valid waiver—never reference a mutable "latest evidence" pointer whose target can drift later.

### 5.3. Why evidence pointers require integrity controls

If a result stores only `path/to/results.json`, the object could be overwritten. Use:

- Object storage version IDs or immutable/WORM policies where appropriate.
- **SHA-256 over canonical bytes** (or an approved digest algorithm) to detect payload tampering.
- Digital signatures/HMACs with trusted key management to authenticate origin and prevent tampering.
- Signed manifests binding source, rules, reference, runtime, and result IDs.
- Trusted timestamps, append-only decision ledgers, access audits, and write controls.
- Retention/legal holds; emit new revisions for additions or corrections.

**A digest alone does not prove who created a record**, nor does it guarantee immutability if someone with write access to raw data can also rewrite the digest. MD5 may illustrate checksums but must not be relied upon for strong tamper resistance. Canonicalization must be versioned: two JSON payloads differing only in key ordering yield different byte digests despite identical semantics.

### 5.4. Integrity does not replace business checks

A valid signature on S1 only proves who signed those bytes—it **does not make O103's NULL customer valid**. An approval signature does not prove policy compliance either; enforce **separation of duties, rule outcomes, waiver scope, and validity intervals**.

### 5.5. FINAL reference contract

While L1 is pending, **EV1 ledger accuracy is UNKNOWN**, even if draft figures happen to match L2 later. Once L2 becomes FINAL, EV2 measures 6/6 accuracy with evidence pinned explicitly to **L2** and its ledger version. Never backfill EV1 to PASS using L2, because at EV1's execution time the organization lacked FINAL proof.

### 5.6. Rule or threshold changes require a new version

Suppose the owner raises the timeliness SLA from 300 to 600 seconds. O104 at 360s would then PASS under **rule v2** if other rules pass. Required steps:
- Review the business rationale and impacted consumers.
- Publish **EVENT_TIMELINESS v2** with an effective timestamp.
- Run a new v2 evaluation on an approved snapshot.
- Leave v1 evaluations EV1/EV2 and decisions D1/D2/D3 intact.
- Report quality trends scoped by **rule version** rather than blending incompatible thresholds.

**A policy change is not a source-data correction.** Never retroactively classify a record that breached v1 as compliant under v1.

## 6. PostgreSQL: building the fixture and storing evaluation evidence

Examples run sequentially in **PostgreSQL** using **TEMP** tables and views within one session. Never read or write production databases. **Sources and ledgers here are synthetic fixtures**, not evidence from a live system.

### 6.1. Independent manifest and versioned source snapshots

~~~sql
CREATE TEMP TABLE dq_gov_manifest (
    manifest_id text PRIMARY KEY,
    batch_id text NOT NULL,
    expected_rows integer NOT NULL CHECK (expected_rows > 0),
    source_final boolean NOT NULL
);

INSERT INTO dq_gov_manifest VALUES
('M1','ORDERS-20261120',6,true);

CREATE TEMP TABLE dq_gov_expected_ids (
    manifest_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY(manifest_id,order_id)
);

INSERT INTO dq_gov_expected_ids VALUES
('M1','O101'),('M1','O102'),('M1','O103'),
('M1','O104'),('M1','O105'),('M1','O106');

CREATE TEMP TABLE dq_gov_source_snapshots (
    snapshot_id text PRIMARY KEY,
    batch_id text NOT NULL,
    captured_at timestamptz NOT NULL,
    supersedes_snapshot_id text
);

INSERT INTO dq_gov_source_snapshots VALUES
('S1','ORDERS-20261120',
 '2026-11-20 12:00:00+00',NULL),
('S2','ORDERS-20261120',
 '2026-11-20 12:15:00+00','S1');

CREATE TEMP TABLE dq_gov_source_rows (
    snapshot_id text NOT NULL,
    source_row_no integer NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    amount_usd numeric(12,2) NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    PRIMARY KEY(snapshot_id,source_row_no)
);

INSERT INTO dq_gov_source_rows VALUES
('S1',1,'O101','C01',10.00,
 '2026-11-20 10:00:00+00','2026-11-20 10:00:30+00'),
('S1',2,'O102','C02',20.00,
 '2026-11-20 10:01:00+00','2026-11-20 10:01:45+00'),
('S1',3,'O103',NULL,30.00,
 '2026-11-20 10:02:00+00','2026-11-20 10:02:40+00'),
('S1',4,'O104','C04',40.00,
 '2026-11-20 10:03:00+00','2026-11-20 10:09:00+00'),
('S1',5,'O105','C05',50.00,
 '2026-11-20 10:04:00+00','2026-11-20 10:04:50+00'),
('S1',6,'O106','C06',60.00,
 '2026-11-20 10:05:00+00','2026-11-20 10:06:20+00'),

('S2',1,'O101','C01',10.00,
 '2026-11-20 10:00:00+00','2026-11-20 10:00:30+00'),
('S2',2,'O102','C02',20.00,
 '2026-11-20 10:01:00+00','2026-11-20 10:01:45+00'),
('S2',3,'O103','C03',30.00,
 '2026-11-20 10:02:00+00','2026-11-20 10:02:40+00'),
('S2',4,'O104','C04',40.00,
 '2026-11-20 10:03:00+00','2026-11-20 10:09:00+00'),
('S2',5,'O105','C05',50.00,
 '2026-11-20 10:04:00+00','2026-11-20 10:04:50+00'),
('S2',6,'O106','C06',60.00,
 '2026-11-20 10:05:00+00','2026-11-20 10:06:20+00');
~~~

Do not enforce `UNIQUE(order_id)` on raw tables if duplicate deliveries must be observed; the primary key here is **(snapshot_id, source_row_no)** while the uniqueness rule counts distinct logical keys. Never `UPDATE` S1 to produce S2.

### 6.2. Pending ledger L1 and FINAL ledger L2

~~~sql
CREATE TEMP TABLE dq_gov_ledger_snapshots (
    ledger_snapshot_id text PRIMARY KEY,
    finalized boolean NOT NULL,
    finalized_at timestamptz
);

INSERT INTO dq_gov_ledger_snapshots VALUES
('L1',false,NULL),
('L2',true,'2026-11-20 12:15:00+00');

CREATE TEMP TABLE dq_gov_ledger_values (
    ledger_snapshot_id text NOT NULL,
    order_id text NOT NULL,
    expected_amount_usd numeric(12,2) NOT NULL,
    PRIMARY KEY(ledger_snapshot_id,order_id)
);

-- L1 is not FINAL so it cannot serve as ground truth.
INSERT INTO dq_gov_ledger_values VALUES
('L2','O101',10.00),
('L2','O102',20.00),
('L2','O103',30.00),
('L2','O104',40.00),
('L2','O105',50.00),
('L2','O106',60.00);
~~~

**Absent reference rows in L1 do not prove amounts are wrong.** EV1 accuracy is `UNKNOWN_REFERENCE_NOT_FINAL`. EV2 uses finalized `L2` containing all six verified expected amounts.

### 6.3. Rule catalog and evaluation runs

~~~sql
CREATE TEMP TABLE dq_gov_rules (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    required boolean NOT NULL,
    requires_all_match boolean NOT NULL,
    exception_allowed boolean NOT NULL,
    PRIMARY KEY(rule_id,rule_version)
);

INSERT INTO dq_gov_rules VALUES
('CUSTOMER_COMPLETENESS','v1',true,true,false),
('ORDER_UNIQUENESS','v1',true,true,false),
('EVENT_TIMELINESS','v1',true,true,true),
('LEDGER_AMOUNT_ACCURACY','v1',true,true,false);

CREATE TEMP TABLE dq_gov_evaluations (
    evaluation_id text PRIMARY KEY,
    manifest_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    ledger_snapshot_id text NOT NULL,
    rule_set_version text NOT NULL,
    evaluated_at timestamptz NOT NULL,
    validator_build text NOT NULL
);

INSERT INTO dq_gov_evaluations VALUES
('EV1','M1','S1','L1','dq-orders-v1',
 '2026-11-20 12:05:00+00','dq-java17-v1'),
('EV2','M1','S2','L2','dq-orders-v1',
 '2026-11-20 12:20:00+00','dq-java17-v1');
~~~

Rule versions and evaluation IDs are **frozen identities**. Any change to logic or thresholds requires a new version. This lesson simplifies rules to `v1` inside one ruleset; production stores explicit `ruleset -> rule-version` membership.

### 6.4. Profiling two snapshots before persisting results

~~~sql
SELECT
    snapshot_id,
    count(*) AS observed_rows,
    count(DISTINCT order_id) AS distinct_orders,
    count(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND btrim(customer_id) <> ''
    ) AS present_customers,
    count(*) FILTER (
        WHERE extract(epoch FROM
            received_at - event_at) BETWEEN 0 AND 300
    ) AS on_time_orders,
    sum(amount_usd) AS amount_usd
FROM dq_gov_source_rows
GROUP BY snapshot_id
ORDER BY snapshot_id;
~~~

Expected output:

~~~text
snapshot observed distinct customer_present on_time amount
S1          6       6            5          5    210.00
S2          6       6            6          5    210.00
~~~

These are **profiling** figures, not immutable governance evidence records. A real system must persist execution metadata, artifact pointers, and eligible population—never print a `SELECT` to logs and claim auditing is complete.

### 6.5. Checking expected ID sets independently of arrived data

~~~sql
CREATE TEMP VIEW dq_gov_population_integrity AS
SELECT
    e.evaluation_id,
    m.expected_rows,
    (SELECT count(*)
     FROM dq_gov_expected_ids AS x
     WHERE x.manifest_id = e.manifest_id)
        AS manifest_id_count,
    (SELECT count(*)
     FROM dq_gov_source_rows AS s
     WHERE s.snapshot_id = e.source_snapshot_id)
        AS observed_rows,
    (SELECT count(DISTINCT s.order_id)
     FROM dq_gov_source_rows AS s
     WHERE s.snapshot_id = e.source_snapshot_id)
        AS observed_unique_ids,
    (SELECT count(*)
     FROM dq_gov_expected_ids AS x
     WHERE x.manifest_id = e.manifest_id
       AND NOT EXISTS (
          SELECT 1
          FROM dq_gov_source_rows AS s
          WHERE s.snapshot_id = e.source_snapshot_id
            AND s.order_id = x.order_id
       )) AS missing_expected_ids,
    (SELECT count(DISTINCT s.order_id)
     FROM dq_gov_source_rows AS s
     WHERE s.snapshot_id = e.source_snapshot_id
       AND NOT EXISTS (
          SELECT 1
          FROM dq_gov_expected_ids AS x
          WHERE x.manifest_id = e.manifest_id
            AND x.order_id = s.order_id
       )) AS unexpected_ids
FROM dq_gov_evaluations AS e
JOIN dq_gov_manifest AS m
  ON m.manifest_id = e.manifest_id;
~~~

~~~sql
SELECT * FROM dq_gov_population_integrity
ORDER BY evaluation_id;
~~~

Both EV1 and EV2 expect **expected_rows=6, manifest_id_count=6, observed_rows=6, observed_unique_ids=6, missing_expected_ids=0, unexpected_ids=0**. If a source sends 6 rows where one ID repeats in place of a dropped ID, comparing `COUNT(*)` alone produces a false green.

**Manifests must remain independent** of arrived records; never synthesize expected IDs from filtered source rows.

### 6.6. Computing four metrics using pinned snapshots

~~~sql
CREATE TEMP VIEW dq_gov_rule_metrics AS
WITH metrics AS (
    SELECT
        e.evaluation_id,
        e.source_snapshot_id,
        e.ledger_snapshot_id,
        ls.finalized AS reference_final,
        count(*)::integer AS source_rows,
        count(DISTINCT s.order_id)::integer
            AS distinct_orders,
        count(*) FILTER (
            WHERE s.customer_id IS NOT NULL
              AND btrim(s.customer_id) <> ''
        )::integer AS present_customers,
        count(*) FILTER (
            WHERE extract(epoch FROM
                s.received_at - s.event_at) BETWEEN 0 AND 300
        )::integer AS on_time_orders,
        count(*) FILTER (
            WHERE lv.expected_amount_usd IS NOT NULL
              AND lv.expected_amount_usd = s.amount_usd
        )::integer AS matched_ledger_amounts
    FROM dq_gov_evaluations AS e
    JOIN dq_gov_source_rows AS s
      ON s.snapshot_id = e.source_snapshot_id
    JOIN dq_gov_ledger_snapshots AS ls
      ON ls.ledger_snapshot_id = e.ledger_snapshot_id
    LEFT JOIN dq_gov_ledger_values AS lv
      ON lv.ledger_snapshot_id = e.ledger_snapshot_id
     AND lv.order_id = s.order_id
    GROUP BY e.evaluation_id,
        e.source_snapshot_id,
        e.ledger_snapshot_id,
        ls.finalized
),
prepared AS (
    SELECT
        m.evaluation_id,
        r.rule_id,
        CASE r.rule_id
            WHEN 'CUSTOMER_COMPLETENESS'
                THEN m.present_customers
            WHEN 'ORDER_UNIQUENESS'
                THEN m.distinct_orders
            WHEN 'EVENT_TIMELINESS'
                THEN m.on_time_orders
            WHEN 'LEDGER_AMOUNT_ACCURACY'
                THEN CASE WHEN m.reference_final
                    THEN m.matched_ledger_amounts
                    ELSE NULL END
        END AS numerator,
        CASE
            WHEN r.rule_id = 'LEDGER_AMOUNT_ACCURACY'
             AND NOT m.reference_final THEN NULL
            ELSE m.source_rows
        END AS denominator,
        CASE
            WHEN r.rule_id = 'LEDGER_AMOUNT_ACCURACY'
             AND NOT m.reference_final
                THEN 'UNKNOWN_REFERENCE_NOT_FINAL'
            ELSE NULL
        END AS unknown_reason
    FROM metrics AS m
    CROSS JOIN dq_gov_rules AS r
)
SELECT
    evaluation_id,
    rule_id,
    numerator,
    denominator,
    CASE
        WHEN unknown_reason IS NOT NULL THEN 'UNKNOWN'
        WHEN numerator = denominator THEN 'PASS'
        ELSE 'FAIL'
    END AS result_status,
    unknown_reason
FROM prepared;
~~~

~~~sql
SELECT evaluation_id, rule_id,
       numerator, denominator,
       result_status, unknown_reason
FROM dq_gov_rule_metrics
ORDER BY evaluation_id,rule_id;
~~~

Expected **8 rows**: ordered by `rule_id`, EV1 has FAIL/PASS/FAIL/UNKNOWN and EV2 has PASS/PASS/FAIL/PASS. EV1 accuracy retains **SQL NULL for numerator and denominator**, never substituting 0/6 to imply FAIL before the ledger reaches FINAL.

**Limitation:** fixture rules all use a 100% threshold over one frozen source. Rules with custom thresholds require versioned comparators; asserting PASS also requires **population integrity**, FINAL sources, and valid execution evidence.

### 6.7. Materializing frozen check evidence separately from computation views

~~~sql
CREATE TEMP TABLE dq_gov_check_evidence (
    evaluation_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    source_snapshot_id text NOT NULL,
    ledger_snapshot_id text NOT NULL,
    result_status text NOT NULL CHECK (
        result_status IN ('PASS','FAIL','UNKNOWN')
    ),
    numerator integer,
    denominator integer,
    affected_order_ids text[] NOT NULL,
    reason_code text,
    evidence_ref text NOT NULL,
    validator_build text NOT NULL,
    recorded_at timestamptz NOT NULL,
    PRIMARY KEY(evaluation_id,rule_id),
    CHECK (
        (result_status = 'UNKNOWN'
         AND numerator IS NULL
         AND denominator IS NULL)
        OR
        (result_status IN ('PASS','FAIL')
         AND numerator IS NOT NULL
         AND denominator > 0
         AND numerator BETWEEN 0 AND denominator
         AND (
             (result_status = 'PASS' AND numerator = denominator)
             OR
             (result_status = 'FAIL' AND numerator < denominator)
         ))
    )
);

INSERT INTO dq_gov_check_evidence (
    evaluation_id,rule_id,rule_version,
    source_snapshot_id,ledger_snapshot_id,
    result_status,numerator,denominator,
    affected_order_ids,reason_code,
    evidence_ref,validator_build,recorded_at
)
SELECT
    m.evaluation_id,
    m.rule_id,
    'v1',
    e.source_snapshot_id,
    e.ledger_snapshot_id,
    m.result_status,
    m.numerator,
    m.denominator,
    CASE m.rule_id
        WHEN 'CUSTOMER_COMPLETENESS' THEN
            ARRAY(
                SELECT s.order_id
                FROM dq_gov_source_rows AS s
                WHERE s.snapshot_id = e.source_snapshot_id
                  AND (
                     s.customer_id IS NULL
                     OR btrim(s.customer_id) = ''
                  )
                ORDER BY s.order_id
            )
        WHEN 'EVENT_TIMELINESS' THEN
            ARRAY(
                SELECT s.order_id
                FROM dq_gov_source_rows AS s
                WHERE s.snapshot_id = e.source_snapshot_id
                  AND NOT (
                    extract(epoch FROM
                        s.received_at-s.event_at)
                    BETWEEN 0 AND 300
                  )
                ORDER BY s.order_id
            )
        ELSE ARRAY[]::text[]
    END,
    CASE
        WHEN m.unknown_reason IS NOT NULL
            THEN m.unknown_reason
        WHEN m.result_status = 'FAIL'
         AND m.rule_id = 'CUSTOMER_COMPLETENESS'
            THEN 'CUSTOMER_REQUIRED_MISSING'
        WHEN m.result_status = 'FAIL'
         AND m.rule_id = 'EVENT_TIMELINESS'
            THEN 'EVENT_TOO_LATE'
        ELSE NULL
    END,
    'evidence://' || m.evaluation_id
       || '/' || m.rule_id,
    e.validator_build,
    e.evaluated_at
FROM dq_gov_rule_metrics AS m
JOIN dq_gov_evaluations AS e
  ON e.evaluation_id = m.evaluation_id;
~~~

**This materializes results into the evidence table.** Metric views can recompute from snapshots, yet accepted results must persist separately with run identity, source, rule version, affected IDs, and proof pointers. In production, applications must not update signed evidence; enforce controlled INSERT permissions, digests/immutable storage, foreign keys, and audit logs.

In the fixture, **evidence://...** is an intentional placeholder. Real releases must verify referenced artifacts exist with matching fingerprints/versions under authorized custody.

### 6.8. Evidence summary table by evaluation

~~~sql
SELECT
    evaluation_id,
    count(*) AS recorded_rule_results,
    count(*) FILTER (WHERE result_status='PASS') AS passed,
    count(*) FILTER (WHERE result_status='FAIL') AS failed,
    count(*) FILTER (
        WHERE result_status='UNKNOWN'
    ) AS unknowns
FROM dq_gov_check_evidence
GROUP BY evaluation_id
ORDER BY evaluation_id;
~~~

~~~text
evaluation_id  checks  PASS  FAIL  UNKNOWN
EV1               4     1     2      1
EV2               4     3     1      0
~~~

When check execution errors or fails to run, production schemas require **ERROR/NOT_RUN** statuses and separate policies—never insert fake PASS rows or omit missing checks. This example uses the three terminal statuses needed by the fixture.

### 6.9. Rule inventory remains the denominator, not just the evidence table

~~~sql
SELECT
    e.evaluation_id,
    r.rule_id,
    r.rule_version,
    c.result_status,
    CASE
        WHEN c.evaluation_id IS NULL THEN 'NOT_RUN'
        ELSE c.result_status
    END AS effective_status
FROM dq_gov_evaluations AS e
CROSS JOIN dq_gov_rules AS r
LEFT JOIN dq_gov_check_evidence AS c
  ON c.evaluation_id = e.evaluation_id
 AND c.rule_id = r.rule_id
 AND c.rule_version = r.rule_version
ORDER BY e.evaluation_id,r.rule_id;
~~~

If a result disappears, the **inventory `CROSS JOIN` still creates the expected slot**, and the `LEFT JOIN` marks `NOT_RUN` (assuming the run is FINAL). Scheduler/deadline states distinguish **PENDING** from **NOT_RUN** during active runs.

### 6.10. Querying affected IDs without collapsing denominators

~~~sql
SELECT
    evaluation_id,
    rule_id,
    result_status,
    numerator,
    denominator,
    affected_order_ids,
    reason_code,
    evidence_ref
FROM dq_gov_check_evidence
WHERE result_status <> 'PASS'
ORDER BY evaluation_id,rule_id;
~~~

Expected: EV1 lists O103 (completeness), O104 (timeliness), and ledger UNKNOWN; EV2 lists O104 (timeliness) and no longer O103. **The absence of O103 from EV2's affected IDs reflects the S2 correction**, not proof that S1 never failed.

## 7. PostgreSQL: exceptions, decisions, and immutable history

### 7.1. Waivers require explicit scope and separated approvals

~~~sql
CREATE TEMP TABLE dq_gov_waivers (
    waiver_id text PRIMARY KEY,
    evaluation_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    rule_id text NOT NULL,
    affected_order_id text NOT NULL,
    requested_by text NOT NULL,
    approved_by_data_owner text NOT NULL,
    approved_by_risk_owner text NOT NULL,
    state text NOT NULL CHECK (
        state IN ('REQUESTED','APPROVED','REVOKED')
    ),
    valid_from timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    reason text NOT NULL,
    compensating_control text NOT NULL,
    corrective_action_owner text NOT NULL,
    CHECK (expires_at > valid_from),
    CHECK (requested_by <> approved_by_data_owner),
    CHECK (requested_by <> approved_by_risk_owner),
    CHECK (approved_by_data_owner <> approved_by_risk_owner)
);

INSERT INTO dq_gov_waivers VALUES
('W1','EV2','S2','EVENT_TIMELINESS','O104',
 'operations','data_owner','risk_owner',
 'APPROVED',
 '2026-11-20 12:25:00+00',
 '2026-11-21 12:25:00+00',
 '2026-11-20 12:25:00+00',
 'Consumer accepts 60 seconds late arrival for O104',
 'Attach late flag and notify downstream consumer',
 'ingestion_platform');
~~~

In production, approvals cannot be plain strings typed by the requester. Enforce an **identity service, independent signatures/approval events, permission checks at approval time, SoD, and revocation policies**. A row holding an `approved_by` string is only a fixture simulation—it does not prove real authorization.

**Waiver W1 applies strictly to one tuple:** `EV2 + S2 + EVENT_TIMELINESS + O104 + valid window`. If another rule fails or the snapshot changes, W1 must never carry over automatically.

### 7.2. Decision ledger appends new records without editing prior ones

~~~sql
CREATE TEMP TABLE dq_gov_decisions (
    decision_id text PRIMARY KEY,
    evaluation_id text NOT NULL,
    decision_code text NOT NULL CHECK (
        decision_code IN (
            'BLOCKED',
            'RELEASED',
            'RELEASED_WITH_EXCEPTION'
        )
    ),
    recorded_at timestamptz NOT NULL,
    actor text NOT NULL,
    waiver_id text,
    supersedes_decision_id text,
    reason text NOT NULL
);

INSERT INTO dq_gov_decisions VALUES
('D1','EV1','BLOCKED',
 '2026-11-20 12:08:00+00',
 'data_product_owner',NULL,NULL,
 'Two FAILs and ledger reference not final'),
('D2','EV2','BLOCKED',
 '2026-11-20 12:23:00+00',
 'data_product_owner',NULL,NULL,
 'EVENT_TIMELINESS is still 5 of 6'),
('D3','EV2','RELEASED_WITH_EXCEPTION',
 '2026-11-20 12:28:00+00',
 'release_authority','W1','D2',
 'Approved bounded timeliness exception for O104');
~~~

D3 **supersedes D2 under the same evaluation EV2** without modifying EV2 or deleting D2. D1 remains tied to EV1/S1 and stays immutable. Production requires foreign keys, unique decision sequences, optimistic concurrency, authorization, and **append-only enforcement** at the DB/storage layer.

### 7.3. Aggregating evidence against inventory before deciding

~~~sql
CREATE TEMP VIEW dq_gov_evaluation_guard AS
SELECT
    e.evaluation_id,
    e.source_snapshot_id,
    e.ledger_snapshot_id,
    e.evaluated_at,
    count(*)::integer AS required_rules,
    count(c.evaluation_id)::integer AS recorded_results,
    count(*) FILTER (
        WHERE c.result_status = 'PASS'
    )::integer AS passed,
    count(*) FILTER (
        WHERE c.result_status = 'FAIL'
    )::integer AS failed,
    count(*) FILTER (
        WHERE c.result_status = 'UNKNOWN'
    )::integer AS unknowns,
    count(*) FILTER (
        WHERE c.evaluation_id IS NULL
    )::integer AS missing_results,
    count(*) FILTER (
        WHERE c.evaluation_id IS NOT NULL
          AND (
            c.result_status
                IS DISTINCT FROM computed.result_status
            OR c.numerator
                IS DISTINCT FROM computed.numerator
            OR c.denominator
                IS DISTINCT FROM computed.denominator
          )
    )::integer AS recomputed_mismatches,
    count(*) FILTER (
        WHERE c.evaluation_id IS NOT NULL
          AND (
            c.source_snapshot_id
                IS DISTINCT FROM e.source_snapshot_id
            OR c.ledger_snapshot_id
                IS DISTINCT FROM e.ledger_snapshot_id
            OR c.validator_build
                IS DISTINCT FROM e.validator_build
            OR c.recorded_at
                IS DISTINCT FROM e.evaluated_at
          )
    )::integer AS invalid_lineage
FROM dq_gov_evaluations AS e
CROSS JOIN dq_gov_rules AS r
LEFT JOIN dq_gov_check_evidence AS c
  ON c.evaluation_id = e.evaluation_id
 AND c.rule_id = r.rule_id
 AND c.rule_version = r.rule_version
LEFT JOIN dq_gov_rule_metrics AS computed
  ON computed.evaluation_id = e.evaluation_id
 AND computed.rule_id = r.rule_id
WHERE r.required
GROUP BY
    e.evaluation_id,e.source_snapshot_id,
    e.ledger_snapshot_id,e.evaluated_at;
~~~

Expected: EV1 **4 required / 4 recorded / 1 PASS / 2 FAIL / 1 UNKNOWN**, EV2 **4/4 / 3 PASS / 1 FAIL / 0 UNKNOWN**, with zero missing results or invalid lineage.

**Counting from the rule inventory** ensures deleted evidence shows up as **missing_results** rather than shrinking the denominator. For rules with applicability conditions, generate scope-specific inventories and track approved N/As separately.

### 7.4. Verifying decisions against data and policy

~~~sql
CREATE TEMP VIEW dq_gov_decision_verification AS
SELECT
    d.decision_id,
    d.evaluation_id,
    d.decision_code,
    d.recorded_at,
    e.source_snapshot_id,
    g.required_rules,
    g.recorded_results,
    g.passed,
    g.failed,
    g.unknowns,
    w.waiver_id,
    CASE
        WHEN p.manifest_id_count <> p.expected_rows
          OR p.observed_rows <> p.expected_rows
          OR p.observed_unique_ids <> p.expected_rows
          OR p.missing_expected_ids <> 0
          OR p.unexpected_ids <> 0
          OR g.recorded_results <> g.required_rules
          OR g.invalid_lineage > 0
          OR g.recomputed_mismatches > 0
          OR g.missing_results > 0
            THEN 'INVALID_EVIDENCE_OR_POPULATION'

        WHEN d.decision_code = 'BLOCKED'
         AND (g.failed > 0 OR g.unknowns > 0)
            THEN 'CONSISTENT_BLOCK'

        WHEN d.decision_code = 'RELEASED'
         AND g.passed = g.required_rules
         AND g.failed = 0
         AND g.unknowns = 0
         AND d.waiver_id IS NULL
            THEN 'CONSISTENT_STRICT_RELEASE'

        WHEN d.decision_code = 'RELEASED_WITH_EXCEPTION'
         AND g.required_rules = 4
         AND g.passed = 3
         AND g.failed = 1
         AND g.unknowns = 0
         AND w.waiver_id IS NOT NULL
         AND w.evaluation_id = d.evaluation_id
         AND w.source_snapshot_id = e.source_snapshot_id
         AND w.rule_id = 'EVENT_TIMELINESS'
         AND w.affected_order_id = 'O104'
         AND w.state = 'APPROVED'
         AND w.valid_from <= d.recorded_at
         AND d.recorded_at < w.expires_at
         AND w.recorded_at <= d.recorded_at
         AND w.requested_by <> w.approved_by_data_owner
         AND w.requested_by <> w.approved_by_risk_owner
         AND w.approved_by_data_owner
               <> w.approved_by_risk_owner
         AND time_rule.result_status = 'FAIL'
         AND time_rule.affected_order_ids
               = ARRAY['O104']::text[]
         AND time_policy.exception_allowed IS TRUE
         AND d.supersedes_decision_id = 'D2'
         AND previous.evaluation_id = d.evaluation_id
         AND previous.decision_code = 'BLOCKED'
         AND previous.recorded_at < d.recorded_at
            THEN 'CONSISTENT_EXCEPTION_RELEASE'

        ELSE 'INVALID_OR_UNAUTHORIZED_DECISION'
    END AS verification_status
FROM dq_gov_decisions AS d
JOIN dq_gov_evaluations AS e
  ON e.evaluation_id = d.evaluation_id
JOIN dq_gov_evaluation_guard AS g
  ON g.evaluation_id = d.evaluation_id
JOIN dq_gov_population_integrity AS p
  ON p.evaluation_id = d.evaluation_id
LEFT JOIN dq_gov_waivers AS w
  ON w.waiver_id = d.waiver_id
LEFT JOIN dq_gov_check_evidence AS time_rule
  ON time_rule.evaluation_id = d.evaluation_id
 AND time_rule.rule_id = 'EVENT_TIMELINESS'
LEFT JOIN dq_gov_rules AS time_policy
  ON time_policy.rule_id = time_rule.rule_id
 AND time_policy.rule_version = time_rule.rule_version
LEFT JOIN dq_gov_decisions AS previous
  ON previous.decision_id = d.supersedes_decision_id;
~~~

~~~sql
SELECT
    decision_id,
    evaluation_id,
    decision_code,
    verification_status
FROM dq_gov_decision_verification
ORDER BY recorded_at;
~~~

Expected output:

~~~text
D1  EV1  BLOCKED                  CONSISTENT_BLOCK
D2  EV2  BLOCKED                  CONSISTENT_BLOCK
D3  EV2  RELEASED_WITH_EXCEPTION  CONSISTENT_EXCEPTION_RELEASE
~~~

**The conditions above are deliberately pinned to the fixture** to teach the principles. Production must never hardcode D2, O104, or four rules; store **policy version, allowed-exception inventory, exact failed ID set, approver roles, risk limits, expiry, and scope binding**, then evaluate via an independently tested policy engine. If two rules fail, W1 must never cover both; if any rule outside `EVENT_TIMELINESS` fails, block release.

### 7.5. Reading the current decision without losing history

~~~sql
-- Latest state at the fixture's end time:
SELECT decision_id, evaluation_id, decision_code, recorded_at
FROM dq_gov_decisions
ORDER BY recorded_at DESC, decision_id DESC
LIMIT 1;
~~~

Expected: **D3**.

~~~sql
-- Reconstruct what the organization knew at 12:24:
SELECT decision_id, evaluation_id, decision_code, recorded_at
FROM dq_gov_decisions
WHERE recorded_at <= '2026-11-20 12:24:00+00'
ORDER BY recorded_at DESC, decision_id DESC
LIMIT 1;
~~~

Expected: **D2 BLOCKED**, not D3. Across multiple batches, always filter batch/tenant through evaluation and manifest; this illustrative query covers a single batch.

### 7.6. Recording publication actions separately and validating the approved source

~~~sql
CREATE TEMP TABLE dq_gov_publication_actions (
    publication_id text PRIMARY KEY,
    decision_id text NOT NULL,
    published_snapshot_id text NOT NULL,
    published_at timestamptz NOT NULL,
    state text NOT NULL,
    idempotency_key text NOT NULL UNIQUE,
    consumer_contract text NOT NULL
);

INSERT INTO dq_gov_publication_actions VALUES
('PUB1','D3','S2',
 '2026-11-20 12:29:00+00',
 'SIMULATED_PUBLISHED',
 'ORDERS-20261120|S2|D3',
 'orders-daily-v1');

SELECT
    a.publication_id,
    a.state,
    a.published_snapshot_id,
    e.source_snapshot_id AS approved_snapshot,
    v.verification_status,
    CASE
        WHEN a.published_snapshot_id = e.source_snapshot_id
         AND a.published_at >= d.recorded_at
         AND v.verification_status IN (
             'CONSISTENT_STRICT_RELEASE',
             'CONSISTENT_EXCEPTION_RELEASE'
         )
            THEN 'PUBLICATION_LINKAGE_VALID'
        ELSE 'PUBLICATION_LINKAGE_INVALID'
    END AS publication_check
FROM dq_gov_publication_actions AS a
JOIN dq_gov_decisions AS d
  ON d.decision_id = a.decision_id
JOIN dq_gov_evaluations AS e
  ON e.evaluation_id = d.evaluation_id
JOIN dq_gov_decision_verification AS v
  ON v.decision_id = d.decision_id;
~~~

Expected: **PUB1/S2, approved snapshot S2, `PUBLICATION_LINKAGE_VALID`**. This checks **linkage validity on a simulated table**, not proof that consumers actually received the data or that physical delivery succeeded. Production requires publication acknowledgments, versioned destination manifests, and consumer reconciliation.

### 7.7. Audit event timeline without updating prior verdicts

~~~sql
CREATE TEMP TABLE dq_gov_audit_events (
    audit_event_id text PRIMARY KEY,
    artifact_type text NOT NULL,
    artifact_id text NOT NULL,
    action_code text NOT NULL,
    recorded_at timestamptz NOT NULL
);

INSERT INTO dq_gov_audit_events VALUES
('A01','SOURCE_SNAPSHOT','S1','SNAPSHOT_CAPTURED',
 '2026-11-20 12:00:00+00'),
('A02','EVALUATION','EV1','EVALUATION_RECORDED',
 '2026-11-20 12:05:00+00'),
('A03','DECISION','D1','BLOCKED',
 '2026-11-20 12:08:00+00'),
('A04','SOURCE_SNAPSHOT','S2','CORRECTION_SNAPSHOT',
 '2026-11-20 12:15:00+00'),
('A05','EVALUATION','EV2','EVALUATION_RECORDED',
 '2026-11-20 12:20:00+00'),
('A06','DECISION','D2','BLOCKED',
 '2026-11-20 12:23:00+00'),
('A07','WAIVER','W1','APPROVED',
 '2026-11-20 12:25:00+00'),
('A08','DECISION','D3','RELEASED_WITH_EXCEPTION',
 '2026-11-20 12:28:00+00'),
('A09','PUBLICATION','PUB1','SIMULATED_PUBLISHED',
 '2026-11-20 12:29:00+00');

SELECT *
FROM dq_gov_audit_events
ORDER BY recorded_at,audit_event_id;
~~~

Expected: **9 audit events** in chronological order. In production, emit audit events and business state changes atomically via a transactional outbox or event store to eliminate "decision recorded without audit log" states. A plain `INSERT` audit table remains forgeable unless write access is restricted; add immutable retention and provenance checks.

### 7.8. Independent oracle for four rules across two evaluations

A rigorous test suite declares **expected** outcomes before executing logic to build actuals; never use the actual results table as its own oracle.

~~~sql
CREATE TEMP TABLE dq_gov_golden_oracle (
    evaluation_id text NOT NULL,
    rule_id text NOT NULL,
    expected_status text NOT NULL,
    expected_num integer,
    expected_den integer,
    expected_affected_ids text[] NOT NULL,
    PRIMARY KEY(evaluation_id,rule_id)
);

INSERT INTO dq_gov_golden_oracle VALUES
('EV1','CUSTOMER_COMPLETENESS','FAIL',5,6,ARRAY['O103']),
('EV1','ORDER_UNIQUENESS','PASS',6,6,ARRAY[]::text[]),
('EV1','EVENT_TIMELINESS','FAIL',5,6,ARRAY['O104']),
('EV1','LEDGER_AMOUNT_ACCURACY','UNKNOWN',
 NULL,NULL,ARRAY[]::text[]),

('EV2','CUSTOMER_COMPLETENESS','PASS',6,6,ARRAY[]::text[]),
('EV2','ORDER_UNIQUENESS','PASS',6,6,ARRAY[]::text[]),
('EV2','EVENT_TIMELINESS','FAIL',5,6,ARRAY['O104']),
('EV2','LEDGER_AMOUNT_ACCURACY','PASS',6,6,ARRAY[]::text[]);
~~~

~~~sql
CREATE TEMP VIEW dq_gov_oracle_mismatches AS
SELECT
    coalesce(o.evaluation_id,c.evaluation_id)
        AS evaluation_id,
    coalesce(o.rule_id,c.rule_id) AS rule_id,
    o.expected_status,
    c.result_status AS actual_status,
    o.expected_num,
    c.numerator AS actual_num,
    o.expected_den,
    c.denominator AS actual_den,
    o.expected_affected_ids,
    c.affected_order_ids AS actual_affected_ids
FROM dq_gov_golden_oracle AS o
FULL JOIN dq_gov_check_evidence AS c
  ON c.evaluation_id = o.evaluation_id
 AND c.rule_id = o.rule_id
WHERE o.expected_status
          IS DISTINCT FROM c.result_status
   OR o.expected_num
          IS DISTINCT FROM c.numerator
   OR o.expected_den
          IS DISTINCT FROM c.denominator
   OR o.expected_affected_ids
          IS DISTINCT FROM c.affected_order_ids;
~~~

~~~sql
SELECT * FROM dq_gov_oracle_mismatches
ORDER BY evaluation_id,rule_id;
~~~

Expected: **0 rows**, checking element counts and exact affected order IDs. `FULL JOIN` catches both **expected-only** and **actual-only** rows; comparing aggregate PASS/FAIL totals can let offsetting discrepancies slip by.

### 7.9. Decision oracle and run-level assertions

~~~sql
CREATE TEMP TABLE dq_gov_expected_decisions (
    decision_id text PRIMARY KEY,
    expected_code text NOT NULL,
    expected_verification text NOT NULL
);

INSERT INTO dq_gov_expected_decisions VALUES
('D1','BLOCKED','CONSISTENT_BLOCK'),
('D2','BLOCKED','CONSISTENT_BLOCK'),
('D3','RELEASED_WITH_EXCEPTION',
 'CONSISTENT_EXCEPTION_RELEASE');

SELECT
    x.decision_id,
    x.expected_code,
    a.decision_code AS actual_code,
    x.expected_verification,
    a.verification_status AS actual_verification
FROM dq_gov_expected_decisions AS x
FULL JOIN dq_gov_decision_verification AS a
  ON a.decision_id = x.decision_id
WHERE x.expected_code IS DISTINCT FROM a.decision_code
   OR x.expected_verification
        IS DISTINCT FROM a.verification_status;
~~~

Expected: **0 decision mismatches**. Aggregate regression check:

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_gov_golden_oracle) = 8
         AND (SELECT count(*)
              FROM dq_gov_check_evidence) = 8
         AND (SELECT count(*)
              FROM dq_gov_oracle_mismatches) = 0
         AND (SELECT count(*)
              FROM dq_gov_decision_verification
              WHERE verification_status IN (
                  'CONSISTENT_BLOCK',
                  'CONSISTENT_EXCEPTION_RELEASE'
              )) = 3
         AND (SELECT count(*)
              FROM dq_gov_audit_events) = 9
         AND (SELECT count(*)
              FROM dq_gov_publication_actions
              WHERE state = 'SIMULATED_PUBLISHED') = 1
        THEN 'PASS_GOVERNANCE_FIXTURE_TEST'
        ELSE 'FAIL_GOVERNANCE_FIXTURE_TEST'
    END AS test_outcome;
~~~

**`PASS_GOVERNANCE_FIXTURE_TEST`** is the result of the **governance test suite**, not a claim that EV2 passed 4/4 on data. EV2 still has one failing rule; D3 is a verified release with exception.

## 8. Mutation tests: proving evidence and decision gates are sensitive

Execute each mutation inside a transaction followed by **ROLLBACK** so the baseline stays clean. The `UPDATE` statements below apply **strictly to the fixture TEMP tables**; production must emit revisions or compensating events rather than editing historical rows.

### 8.1. Waiver expired prior to the decision

~~~sql
BEGIN;

UPDATE dq_gov_waivers
SET expires_at = '2026-11-20 12:26:00+00'
WHERE waiver_id = 'W1';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id = 'D3';

ROLLBACK;
~~~

Expected: **D3 `INVALID_OR_UNAUTHORIZED_DECISION`** because the decision timestamp 12:28 falls **after** the 12:26 expiry. After rollback, D3 returns to `CONSISTENT_EXCEPTION_RELEASE`.

### 8.2. Waiver targeting the wrong order ID

~~~sql
BEGIN;

UPDATE dq_gov_waivers
SET affected_order_id = 'O103'
WHERE waiver_id = 'W1';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id = 'D3';

ROLLBACK;
~~~

Expected: **`INVALID_OR_UNAUTHORIZED_DECISION`**. An exemption for O103 cannot authorize waiving O104's defect.

### 8.3. Tampered metric while status stays FAIL

~~~sql
BEGIN;

UPDATE dq_gov_check_evidence
SET numerator = 4,
    affected_order_ids = ARRAY['O104','O105']
WHERE evaluation_id = 'EV2'
  AND rule_id = 'EVENT_TIMELINESS';

SELECT evaluation_id, rule_id,
       numerator, denominator, result_status
FROM dq_gov_check_evidence
WHERE evaluation_id = 'EV2'
  AND rule_id = 'EVENT_TIMELINESS';

SELECT evaluation_id,recomputed_mismatches
FROM dq_gov_evaluation_guard
WHERE evaluation_id = 'EV2';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id = 'D3';

ROLLBACK;
~~~

Even though **4/6 FAIL** passes syntactic constraints, it **contradicts snapshot S2** (5/6). Expected: **`recomputed_mismatches=1`** and D3 **`INVALID_EVIDENCE_OR_POPULATION`**. Checking FAIL labels and data types alone is insufficient.

### 8.4. Editing raw S1 while preserving old evidence

~~~sql
BEGIN;

UPDATE dq_gov_source_rows
SET customer_id='C03'
WHERE snapshot_id='S1'
  AND order_id='O103';

SELECT evaluation_id,rule_id,numerator
FROM dq_gov_rule_metrics
WHERE evaluation_id='EV1'
  AND rule_id='CUSTOMER_COMPLETENESS';

SELECT evaluation_id,recomputed_mismatches
FROM dq_gov_evaluation_guard
WHERE evaluation_id='EV1';

ROLLBACK;
~~~

Inside the transaction, **recomputed EV1 becomes 6/6** while frozen evidence EV1 stays **5/6 FAIL**; the mismatch warns that the snapshot may have been rewritten. After rollback, S1 returns to immutable form.

**Independent evidence warning:** Recomputing from mutable raw storage **does not prevent tampering** if an actor can edit both raw rows and evidence. Production needs immutable objects/versions, trusted timestamps, digests/signatures, and strict permission boundaries.

### 8.5. Release decision contradicting check results

~~~sql
BEGIN;

UPDATE dq_gov_decisions
SET decision_code='RELEASED'
WHERE decision_id='D2';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id='D2';

ROLLBACK;
~~~

D2 rests on EV2 with **`EVENT_TIMELINESS` FAIL** and no waiver; a `RELEASED` decision must yield **`INVALID_OR_UNAUTHORIZED_DECISION`**. Never pass a release simply because a majority of rules passed.

### 8.6. Missing historical check evidence

~~~sql
BEGIN;

DELETE FROM dq_gov_check_evidence
WHERE evaluation_id='EV1'
  AND rule_id='LEDGER_AMOUNT_ACCURACY';

SELECT evaluation_id,required_rules,
       recorded_results,missing_results
FROM dq_gov_evaluation_guard
WHERE evaluation_id='EV1';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id='D1';

ROLLBACK;
~~~

Expected: EV1 **`required=4, recorded=3, missing=1`**; D1 becomes **`INVALID_EVIDENCE_OR_POPULATION`** per the fixture's policy verifier. Even though blocking was right in intent, **audit evidence is incomplete**, so verification cannot pass.

### 8.7. Wrong source ID set despite six rows

~~~sql
BEGIN;

UPDATE dq_gov_source_rows
SET order_id='O105'
WHERE snapshot_id='S2'
  AND order_id='O106';

SELECT evaluation_id,expected_rows,observed_rows,
       observed_unique_ids,missing_expected_ids
FROM dq_gov_population_integrity
WHERE evaluation_id='EV2';

SELECT decision_id,verification_status
FROM dq_gov_decision_verification
WHERE decision_id='D3';

ROLLBACK;
~~~

S2 still has **6 rows** yet only **5 distinct business IDs**, dropping O106. **The gate must block release**, even though `COUNT(*)` matches. Had expected IDs been derived from source rows instead of manifest M1, this defect would vanish from both numerator and denominator.

### 8.8. Defect unwaivable by W1

Changing **`CUSTOMER_COMPLETENESS` on EV2** to FAIL (with a valid evidence snapshot on a new run) and attempting to apply timeliness waiver W1 must keep D3 **blocked**, because W1 covers only `O104/EVENT_TIMELINESS`. An exception rule reading "release if any approved waiver exists" is a **critical governance failure**.

### 8.9. Required CI assertions

A regression job passes only when all of the following hold:
- 2 source snapshots, each with 6 rows matching expected ID set M1.
- EV1 has 1 PASS / 2 FAIL / 1 UNKNOWN; EV2 has 3 PASS / 1 FAIL / 0 UNKNOWN.
- EV1 accuracy references L1 `NOT_FINAL`; EV2 accuracy references L2 `FINAL`.
- O103 is corrected only in S2; O104 retains 360s latency.
- Decisions D1/D2/D3 include full identity, scope, timestamps, and `supersedes`.
- Waiver W1 never applies outside `EV2/S2/timeliness/O104` or outside its validity window.
- D3 is never treated as strict quality PASS or strict `RELEASED`.
- Golden expectations match per rule and per decision with 0 oracle mismatches.
- Every invalid mutation above causes the verifier to fail.
- Publication links strictly to **S2/D3**, never S1/D2 or an unapproved snapshot.

**Note that the SQL/Java snippets in this article are study materials not executed here.** Production CI must run them against PostgreSQL and JDK, verifying exit codes, assertions, and permissions.

## 9. Java 17: verifying evidence and exception-backed decisions

The program below uses **Java 17, BigDecimal, Instant, immutable records, and Map/Set** with no external libraries. It reproduces two snapshots, four checks over two evaluations, an independent expected oracle, waiver W1, three decisions, and one simulated publication.

**Scope note:** This is a **fixture/contract demonstration program**. It does not connect to PostgreSQL or verify real cryptographic approval signatures. Production systems read audit artifacts from access-controlled storage, sealed references/ledgers, and policy engines.

### 9.1. Reference program with assertions

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class QualityEvidenceGovernanceInspector {
    enum Status { PASS, FAIL, UNKNOWN }

    enum DecisionCode {
        BLOCKED,
        RELEASED,
        RELEASED_WITH_EXCEPTION
    }

    record Order(
        String orderId,
        String customerId,
        BigDecimal amountUsd,
        Instant eventAt,
        Instant receivedAt
    ) {}

    record Snapshot(
        String id,
        List<Order> rows
    ) {}

    record Ledger(
        String id,
        boolean finalized,
        Map<String, BigDecimal> expectedAmounts
    ) {}

    record Evaluation(
        String id,
        String sourceSnapshotId,
        String ledgerSnapshotId,
        Instant evaluatedAt
    ) {}

    record Evidence(
        String evaluationId,
        String ruleId,
        String sourceSnapshotId,
        String ledgerSnapshotId,
        String ruleVersion,
        Status status,
        Integer numerator,
        Integer denominator,
        Set<String> affectedIds,
        String evidenceRef
    ) {}

    record Expected(
        Status status,
        Integer numerator,
        Integer denominator,
        Set<String> affectedIds
    ) {}

    record Waiver(
        String id,
        String evaluationId,
        String sourceSnapshotId,
        String ruleId,
        String affectedOrderId,
        String requestedBy,
        String dataApprover,
        String riskApprover,
        Instant recordedAt,
        Instant validFrom,
        Instant expiresAt,
        boolean approved
    ) {}

    record Decision(
        String id,
        String evaluationId,
        DecisionCode code,
        Instant recordedAt,
        String waiverId,
        String supersedesId
    ) {}

    record Publication(
        String id,
        String decisionId,
        String sourceSnapshotId,
        Instant publishedAt,
        String idempotencyKey
    ) {}

    static final Set<String> REQUIRED_RULES = Set.of(
        "CUSTOMER_COMPLETENESS",
        "ORDER_UNIQUENESS",
        "EVENT_TIMELINESS",
        "LEDGER_AMOUNT_ACCURACY"
    );

    static final Instant D1_AT =
        Instant.parse("2026-11-20T12:08:00Z");
    static final Instant D2_AT =
        Instant.parse("2026-11-20T12:23:00Z");
    static final Instant W1_AT =
        Instant.parse("2026-11-20T12:25:00Z");
    static final Instant D3_AT =
        Instant.parse("2026-11-20T12:28:00Z");

    static void check(boolean ok, String label) {
        if (!ok) {
            throw new AssertionError(label);
        }
    }

    static Instant instant(String value) {
        return Instant.parse(value);
    }

    static Order row(
            String id,
            String customer,
            String amount,
            String eventTime,
            String receiveTime) {
        return new Order(
            id, customer, new BigDecimal(amount),
            instant(eventTime), instant(receiveTime));
    }

    static Snapshot snapshot(
            String id, List<Order> rows) {
        return new Snapshot(id, List.copyOf(rows));
    }

    static Ledger ledger(
            String id,
            boolean finalized,
            Map<String, BigDecimal> values) {
        return new Ledger(id, finalized, Map.copyOf(values));
    }

    static BigDecimal amount(String value) {
        return new BigDecimal(value);
    }

    static BigDecimal sum(List<Order> rows) {
        BigDecimal total = BigDecimal.ZERO;
        for (Order row : rows) {
            total = total.add(row.amountUsd());
        }
        return total;
    }

    static Evidence evidence(
            Evaluation evaluation,
            String ruleId,
            Status status,
            Integer numerator,
            Integer denominator,
            Set<String> affectedIds) {
        return new Evidence(
            evaluation.id(), ruleId,
            evaluation.sourceSnapshotId(),
            evaluation.ledgerSnapshotId(),
            "v1", status, numerator, denominator,
            Set.copyOf(affectedIds),
            "evidence://" + evaluation.id() + "/" + ruleId);
    }

    static Map<String,Evidence> evaluate(
            Evaluation evaluation,
            Snapshot snapshot,
            Ledger reference,
            Set<String> expectedOrderIds) {

        check(
            snapshot.id().equals(
                evaluation.sourceSnapshotId()),
            "Source snapshot does not match evaluation");
        check(
            reference.id().equals(
                evaluation.ledgerSnapshotId()),
            "Ledger snapshot does not match evaluation");

        int observed = snapshot.rows().size();
        Set<String> observedIds = new HashSet<>();
        Set<String> duplicateIds = new HashSet<>();
        Set<String> missingCustomers = new HashSet<>();
        Set<String> lateIds = new HashSet<>();
        Set<String> incorrectAmounts = new HashSet<>();
        Map<String,Order> byId = new HashMap<>();

        for (Order row : snapshot.rows()) {
            if (!observedIds.add(row.orderId())) {
                duplicateIds.add(row.orderId());
            }
            byId.putIfAbsent(row.orderId(), row);
            if (row.customerId() == null
                    || row.customerId().isBlank()) {
                missingCustomers.add(row.orderId());
            }
            Duration lag = Duration.between(
                row.eventAt(), row.receivedAt());
            if (lag.isNegative()
                    || lag.compareTo(
                        Duration.ofSeconds(300)) > 0) {
                lateIds.add(row.orderId());
            }
            if (reference.finalized()) {
                BigDecimal expectedAmount =
                    reference.expectedAmounts().get(
                        row.orderId());
                if (expectedAmount == null
                        || expectedAmount.compareTo(
                            row.amountUsd()) != 0) {
                    incorrectAmounts.add(row.orderId());
                }
            }
        }

        // Release guard: manifest independent from observed.
        check(observed == 6, "Fixture source row count");
        check(
            observedIds.equals(expectedOrderIds),
            "Source ID set mismatch");
        check(duplicateIds.isEmpty(),
            "Duplicate business order IDs");
        check(
            reference.finalized()
                ? reference.expectedAmounts().keySet()
                    .equals(expectedOrderIds)
                : reference.expectedAmounts().isEmpty(),
            "Reference maturity/manifest mismatch");

        Map<String,Evidence> result = new LinkedHashMap<>();
        result.put(
            "CUSTOMER_COMPLETENESS",
            evidence(evaluation,"CUSTOMER_COMPLETENESS",
                missingCustomers.isEmpty()
                    ? Status.PASS : Status.FAIL,
                observed-missingCustomers.size(),
                observed,missingCustomers));

        result.put(
            "ORDER_UNIQUENESS",
            evidence(evaluation,"ORDER_UNIQUENESS",
                duplicateIds.isEmpty()
                    ? Status.PASS : Status.FAIL,
                observedIds.size(),observed,duplicateIds));

        result.put(
            "EVENT_TIMELINESS",
            evidence(evaluation,"EVENT_TIMELINESS",
                lateIds.isEmpty() ? Status.PASS : Status.FAIL,
                observed-lateIds.size(),observed,lateIds));

        if (!reference.finalized()) {
            result.put(
                "LEDGER_AMOUNT_ACCURACY",
                evidence(evaluation,
                    "LEDGER_AMOUNT_ACCURACY",
                    Status.UNKNOWN,null,null,Set.of()));
        } else {
            result.put(
                "LEDGER_AMOUNT_ACCURACY",
                evidence(evaluation,
                    "LEDGER_AMOUNT_ACCURACY",
                    incorrectAmounts.isEmpty()
                        ? Status.PASS : Status.FAIL,
                    observed-incorrectAmounts.size(),
                    observed,incorrectAmounts));
        }
        return Map.copyOf(result);
    }

    // Expected oracle never invokes evaluate() to generate expected values.
    static Map<String,Expected> golden() {
        return Map.ofEntries(
            Map.entry(
                "EV1|CUSTOMER_COMPLETENESS",
                new Expected(
                    Status.FAIL,5,6,Set.of("O103"))),
            Map.entry(
                "EV1|ORDER_UNIQUENESS",
                new Expected(
                    Status.PASS,6,6,Set.of())),
            Map.entry(
                "EV1|EVENT_TIMELINESS",
                new Expected(
                    Status.FAIL,5,6,Set.of("O104"))),
            Map.entry(
                "EV1|LEDGER_AMOUNT_ACCURACY",
                new Expected(
                    Status.UNKNOWN,null,null,Set.of())),

            Map.entry(
                "EV2|CUSTOMER_COMPLETENESS",
                new Expected(
                    Status.PASS,6,6,Set.of())),
            Map.entry(
                "EV2|ORDER_UNIQUENESS",
                new Expected(
                    Status.PASS,6,6,Set.of())),
            Map.entry(
                "EV2|EVENT_TIMELINESS",
                new Expected(
                    Status.FAIL,5,6,Set.of("O104"))),
            Map.entry(
                "EV2|LEDGER_AMOUNT_ACCURACY",
                new Expected(
                    Status.PASS,6,6,Set.of()))
        );
    }

    static boolean waiverValid(
            Waiver w,
            Decision d,
            Evaluation evaluation,
            Map<String,Evidence> evidence) {
        if (w == null || !w.approved()) {
            return false;
        }

        Evidence time = evidence.get("EVENT_TIMELINESS");
        return w.id().equals(d.waiverId())
            && w.evaluationId().equals(evaluation.id())
            && w.sourceSnapshotId()
                .equals(evaluation.sourceSnapshotId())
            && "EVENT_TIMELINESS".equals(w.ruleId())
            && "O104".equals(w.affectedOrderId())
            && w.recordedAt().compareTo(d.recordedAt()) <= 0
            && w.validFrom().compareTo(d.recordedAt()) <= 0
            && d.recordedAt().isBefore(w.expiresAt())
            && !w.requestedBy().equals(w.dataApprover())
            && !w.requestedBy().equals(w.riskApprover())
            && !w.dataApprover().equals(w.riskApprover())
            && time != null
            && time.status() == Status.FAIL
            && Objects.equals(
                time.numerator(), 5)
            && Objects.equals(
                time.denominator(), 6)
            && time.affectedIds().equals(Set.of("O104"));
    }

    static boolean verifyDecision(
            Decision decision,
            Evaluation evaluation,
            Map<String,Evidence> results,
            Waiver waiver,
            Decision priorDecision) {

        if (!decision.evaluationId().equals(
                evaluation.id())
                || decision.recordedAt().isBefore(
                    evaluation.evaluatedAt())
                || !results.keySet().equals(REQUIRED_RULES)) {
            return false;
        }
        int passed = 0;
        int failed = 0;
        int unknowns = 0;

        for (Evidence result : results.values()) {
            if (!result.evaluationId().equals(
                    evaluation.id())
                    || !result.sourceSnapshotId().equals(
                        evaluation.sourceSnapshotId())
                    || !result.ledgerSnapshotId().equals(
                        evaluation.ledgerSnapshotId())
                    || !"v1".equals(result.ruleVersion())) {
                return false;
            }
            if (result.status() == Status.PASS) {
                passed++;
                if (result.numerator() == null
                        || result.denominator() == null
                        || !result.numerator()
                            .equals(result.denominator())) {
                    return false;
                }
            } else if (result.status() == Status.FAIL) {
                failed++;
                if (result.numerator() == null
                        || result.denominator() == null
                        || result.numerator()
                            >= result.denominator()) {
                    return false;
                }
            } else {
                unknowns++;
                if (result.numerator() != null
                        || result.denominator() != null) {
                    return false;
                }
            }
        }

        return switch (decision.code()) {
            case BLOCKED ->
                (failed > 0 || unknowns > 0)
                && decision.waiverId() == null;

            case RELEASED ->
                passed == REQUIRED_RULES.size()
                && failed == 0 && unknowns == 0
                && decision.waiverId() == null;

            case RELEASED_WITH_EXCEPTION ->
                passed == 3 && failed == 1 && unknowns == 0
                && priorDecision != null
                && priorDecision.id()
                    .equals(decision.supersedesId())
                && priorDecision.evaluationId()
                    .equals(decision.evaluationId())
                && priorDecision.code() == DecisionCode.BLOCKED
                && priorDecision.recordedAt().isBefore(
                    decision.recordedAt())
                && waiverValid(
                    waiver,decision,evaluation,results);
        };
    }
~~~

This snippet defines the models and policy; next comes `main` with the two snapshots and assertions. When combining into a runnable Java file, **place both Java snippets contiguously inside the same class** without duplicating closing braces. The next section resumes directly after `verifyDecision`.

### 9.2. Continuation of Java program: fixture and assertions

~~~java
    public static void main(String[] args) {
        Set<String> expectedOrderIds = Set.of(
            "O101","O102","O103","O104","O105","O106"
        );

        Snapshot s1 = snapshot("S1", List.of(
            row("O101","C01","10.00",
                "2026-11-20T10:00:00Z",
                "2026-11-20T10:00:30Z"),
            row("O102","C02","20.00",
                "2026-11-20T10:01:00Z",
                "2026-11-20T10:01:45Z"),
            row("O103",null,"30.00",
                "2026-11-20T10:02:00Z",
                "2026-11-20T10:02:40Z"),
            row("O104","C04","40.00",
                "2026-11-20T10:03:00Z",
                "2026-11-20T10:09:00Z"),
            row("O105","C05","50.00",
                "2026-11-20T10:04:00Z",
                "2026-11-20T10:04:50Z"),
            row("O106","C06","60.00",
                "2026-11-20T10:05:00Z",
                "2026-11-20T10:06:20Z")
        ));

        Snapshot s2 = snapshot("S2", List.of(
            row("O101","C01","10.00",
                "2026-11-20T10:00:00Z",
                "2026-11-20T10:00:30Z"),
            row("O102","C02","20.00",
                "2026-11-20T10:01:00Z",
                "2026-11-20T10:01:45Z"),
            row("O103","C03","30.00",
                "2026-11-20T10:02:00Z",
                "2026-11-20T10:02:40Z"),
            row("O104","C04","40.00",
                "2026-11-20T10:03:00Z",
                "2026-11-20T10:09:00Z"),
            row("O105","C05","50.00",
                "2026-11-20T10:04:00Z",
                "2026-11-20T10:04:50Z"),
            row("O106","C06","60.00",
                "2026-11-20T10:05:00Z",
                "2026-11-20T10:06:20Z")
        ));

        Ledger l1 = ledger(
            "L1", false, Map.of());

        Ledger l2 = ledger(
            "L2", true,
            Map.of(
                "O101",amount("10.00"),
                "O102",amount("20.00"),
                "O103",amount("30.00"),
                "O104",amount("40.00"),
                "O105",amount("50.00"),
                "O106",amount("60.00")
            ));

        Evaluation ev1 = new Evaluation(
            "EV1","S1","L1",
            instant("2026-11-20T12:05:00Z"));
        Evaluation ev2 = new Evaluation(
            "EV2","S2","L2",
            instant("2026-11-20T12:20:00Z"));

        Map<String,Evidence> results1 =
            evaluate(ev1,s1,l1,expectedOrderIds);
        Map<String,Evidence> results2 =
            evaluate(ev2,s2,l2,expectedOrderIds);

        check(
            sum(s1.rows()).compareTo(amount("210.00")) == 0,
            "S1 amount");
        check(
            sum(s2.rows()).compareTo(amount("210.00")) == 0,
            "S2 amount");
        check(
            s1.rows().get(2).customerId() == null,
            "S1 O103 missing customer is historical fact");
        check(
            "C03".equals(s2.rows().get(2).customerId()),
            "S2 O103 correction");
        check(
            Duration.between(
                s2.rows().get(3).eventAt(),
                s2.rows().get(3).receivedAt())
                .equals(Duration.ofSeconds(360)),
            "O104 still 360 seconds late");

        Map<String,Expected> expected = golden();
        check(expected.size() == 8, "Eight golden slots");

        int oracleMismatches = 0;
        for (Evaluation ev : List.of(ev1,ev2)) {
            Map<String,Evidence> results =
                ev.id().equals("EV1") ? results1 : results2;
            check(
                results.keySet().equals(REQUIRED_RULES),
                "Missing rule result for " + ev.id());

            for (String rule : new TreeSet<>(REQUIRED_RULES)) {
                Evidence actual = results.get(rule);
                Expected goldenResult =
                    expected.get(ev.id() + "|" + rule);

                if (goldenResult == null
                        || actual.status()
                           != goldenResult.status()
                        || !Objects.equals(
                            actual.numerator(),
                            goldenResult.numerator())
                        || !Objects.equals(
                            actual.denominator(),
                            goldenResult.denominator())
                        || !actual.affectedIds().equals(
                            goldenResult.affectedIds())) {
                    oracleMismatches++;
                    System.out.println(
                        "MISMATCH " + ev.id() + "/" + rule);
                }

                System.out.printf(
                    "%s %-24s %-7s %s/%s affected=%s%n",
                    ev.id(),rule,actual.status(),
                    actual.numerator(),actual.denominator(),
                    actual.affectedIds());
            }
        }

        check(oracleMismatches == 0,
            "Oracle evidence mismatch");

        check(
            results1.get("LEDGER_AMOUNT_ACCURACY")
                .status() == Status.UNKNOWN,
            "EV1 reference not final");
        check(
            results2.get("LEDGER_AMOUNT_ACCURACY")
                .status() == Status.PASS,
            "EV2 reference finalized");
        check(
            results2.get("EVENT_TIMELINESS")
                .status() == Status.FAIL,
            "Waiver must not change timeliness evidence");

        Waiver w1 = new Waiver(
            "W1","EV2","S2","EVENT_TIMELINESS","O104",
            "operations","data_owner","risk_owner",
            W1_AT,W1_AT,
            instant("2026-11-21T12:25:00Z"),true
        );

        Decision d1 = new Decision(
            "D1","EV1",DecisionCode.BLOCKED,
            D1_AT,null,null);
        Decision d2 = new Decision(
            "D2","EV2",DecisionCode.BLOCKED,
            D2_AT,null,null);
        Decision d3 = new Decision(
            "D3","EV2",
            DecisionCode.RELEASED_WITH_EXCEPTION,
            D3_AT,"W1","D2");

        check(
            verifyDecision(d1,ev1,results1,null,null),
            "D1 should be blocked");
        check(
            verifyDecision(d2,ev2,results2,null,null),
            "D2 should be blocked");
        check(
            verifyDecision(d3,ev2,results2,w1,d2),
            "D3 waiver release should be valid");

        // Do not label D3 as strict RELEASED.
        Decision falseStrict = new Decision(
            "D3-bad","EV2",DecisionCode.RELEASED,
            D3_AT,null,"D2");
        check(
            !verifyDecision(
                falseStrict,ev2,results2,null,d2),
            "EV2 not eligible for strict release");

        // Waiver expired before the 12:28 decision.
        Waiver expired = new Waiver(
            w1.id(),w1.evaluationId(),
            w1.sourceSnapshotId(),
            w1.ruleId(),w1.affectedOrderId(),
            w1.requestedBy(),w1.dataApprover(),
            w1.riskApprover(),w1.recordedAt(),
            w1.validFrom(),
            instant("2026-11-20T12:26:00Z"),true
        );
        check(
            !verifyDecision(
                d3,ev2,results2,expired,d2),
            "Expired waiver must be rejected");

        // Waiver for O103 cannot authorize O104.
        Waiver wrongScope = new Waiver(
            w1.id(),w1.evaluationId(),
            w1.sourceSnapshotId(),
            w1.ruleId(),"O103",
            w1.requestedBy(),w1.dataApprover(),
            w1.riskApprover(),w1.recordedAt(),
            w1.validFrom(),w1.expiresAt(),true
        );
        check(
            !verifyDecision(
                d3,ev2,results2,wrongScope,d2),
            "Wrong waiver ID scope must be rejected");

        // Valid publication must link the approved decision and snapshot,
        // not merely an arbitrary RELEASE label.
        Publication pub1 = new Publication(
            "PUB1","D3","S2",
            instant("2026-11-20T12:29:00Z"),
            "ORDERS-20261120|S2|D3"
        );
        check(
            pub1.decisionId().equals(d3.id())
            && pub1.sourceSnapshotId().equals(
                ev2.sourceSnapshotId())
            && !pub1.publishedAt().isBefore(
                d3.recordedAt()),
            "Publication lineage mismatch");

        Publication badPub = new Publication(
            "PUB1-wrong","D3","S1",
            instant("2026-11-20T12:29:00Z"),
            "ORDERS-20261120|S1|D3"
        );
        check(
            !badPub.sourceSnapshotId().equals(
                ev2.sourceSnapshotId()),
            "Reject publishing wrong source snapshot");

        // Current-state projection must filter by as-of timestamp.
        List<Decision> history = List.of(d1,d2,d3);
        Instant asOf = instant("2026-11-20T12:24:00Z");
        Decision lastKnown = null;
        for (Decision item : history) {
            if (!item.recordedAt().isAfter(asOf)
                    && (lastKnown == null
                        || item.recordedAt().isAfter(
                            lastKnown.recordedAt()))) {
                lastKnown = item;
            }
        }
        check(
            lastKnown != null
                && lastKnown.id().equals("D2"),
            "As-of 12:24 must be D2 BLOCKED");

        // Never edit, delete, or overwrite historical evidence.
        check(
            results1.get("CUSTOMER_COMPLETENESS")
                .status() == Status.FAIL,
            "EV1 historical result unchanged");
        check(
            results2.get("EVENT_TIMELINESS")
                .affectedIds().equals(Set.of("O104")),
            "EV2 still records late order O104");

        System.out.println("SOURCE_S1_AMOUNT=210.00");
        System.out.println("SOURCE_S2_AMOUNT=210.00");
        System.out.println(
            "EV1=1_PASS_2_FAIL_1_UNKNOWN");
        System.out.println(
            "EV2=3_PASS_1_FAIL_0_UNKNOWN");
        System.out.println("D1=BLOCKED");
        System.out.println("D2=BLOCKED");
        System.out.println(
            "D3=RELEASED_WITH_EXCEPTION");
        System.out.println(
            "D3_WAIVER=W1 O104 TIMELINESS ONLY");
        System.out.println(
            "AS_OF_12_24=D2_BLOCKED");
        System.out.println(
            "PUBLICATION=SIMULATED_PUBLISHED S2 VIA D3");
        System.out.println(
            "ORACLE_MISMATCHES=" + oracleMismatches);
    }
}
~~~

### 9.3. Expected output

~~~text
SOURCE_S1_AMOUNT=210.00
SOURCE_S2_AMOUNT=210.00
EV1=1_PASS_2_FAIL_1_UNKNOWN
EV2=3_PASS_1_FAIL_0_UNKNOWN
D1=BLOCKED
D2=BLOCKED
D3=RELEASED_WITH_EXCEPTION
D3_WAIVER=W1 O104 TIMELINESS ONLY
AS_OF_12_24=D2_BLOCKED
PUBLICATION=SIMULATED_PUBLISHED S2 VIA D3
ORACLE_MISMATCHES=0
~~~

The output also prints all eight evidence results and their affected IDs. When using the two blocks in Section 9, paste Section 9.2 **directly after `verifyDecision`** in Section 9.1 before closing the class, keeping the top imports only once.

### 9.4. Key invariants

- **Never generate expected from actual:** `golden()` declares literals without calling `evaluate()`.
- **No currency rounding:** `BigDecimal` parses decimal strings and compares via `compareTo`.
- **No `Instant.now`:** pinned UTC cutoffs prevent flaky tests.
- **Never erase FAIL history:** S1 O103 stays NULL; EV1 customer FAIL remains unchanged.
- **Never mask latency:** S2 O104 at 360s still FAILs EV2.
- **Never conflate UNKNOWN with FAIL:** unfinalized ledger L1 carries NULL num/den.
- **Never multiply releases:** publications require idempotency keys and decision/source identity.
- **Never trust arbitrary approver strings:** Java demonstrates checks; production must authenticate identities, permissions, and approval signatures.
- **Never treat this simulation as an actual release:** `SIMULATED_PUBLISHED` validates linkage within the fixture only.

### 9.5. Limitations of the Java example

The program does not verify cryptographic signatures, object storage origins, physical immutability, or database transaction isolation. It also **throws on manifest/ID mismatches** rather than recording missing records inside status tables. Production pipelines must represent missing records via monitored statuses and reasons instead of letting an unhandled exception wipe out dashboard visibility.

The Java model **demonstrates only four rules**. Assessing all six `DATA_QUALITY` dimensions requires a rule catalog covering domain validity and cross-system consistency per consumer contract. Never treat four passing checks as proof that every quality requirement is satisfied.

## 10. Governance workflow: who does what and when may a decision be made?

### 10.1. RACI by change type

| Role | Primary responsibility | Must not do unilaterally |
|---|---|---|
| **Producer/source owner** | Verify snapshots, correction events, source contracts | Edit EV1 to hide emitted errors |
| **DQ engineer/platform** | Run checkers, store metrics/evidence/versions, monitor | Self-sign business risk acceptance |
| **Data steward** | Review affected IDs, applicability, and lineage | Edit source truth without owner approval |
| **Data product owner** | Assess consumer impact and acceptance criteria | Sole-approve independent risk if dual control is required |
| **Risk/compliance approver** | Approve exception scope, expiry, and compensating controls | Treat a waiver as turning quality to PASS |
| **Release authority/service** | Enforce gates, publish approved snapshot and decision | Release an unapproved snapshot |
| **Auditor** | Inspect evidence, verify history, audit SoD | Modify raw evidence or override decisions |

RACI is policy-versioned. One individual may hold multiple organizational titles yet **must never exercise incompatible roles on the same decision** where separation of duties applies.

### 10.2. Approval and release flow

1. Producer seals **source snapshot** and **expected population manifest**.
2. Reference owner seals ledger/customer registry; if not yet FINAL, record **UNKNOWN**.
3. DQ checker runs required rules against matching snapshot and rule versions.
4. Persist frozen **per-rule evidence**: numerator, denominator, affected IDs, code version, as-of timestamp.
5. DQ platform verifies **completeness, integrity, and snapshot/version parity**.
6. Data steward inspects material defects, quarantine/corrections, and impact.
7. Data product owner issues **BLOCK, HOLD, or RELEASE**.
8. If failing, keep `BLOCKED` or request a scoped policy-compliant waiver.
9. Risk approvers validate business justification, expiry, compensating control, and SoD.
10. Release authority checks **`decision_verification` and publication linkage**.
11. Publisher emits the approved snapshot using an idempotency key and records destination acknowledgments.
12. Audit appends the timeline and any subsequent corrections or revisions.

**Never release automatically without complete evidence**, even when dashboards show zero errors. Evidence records what was measured; decisions record accepted risk; publications record delivery execution.

### 10.3. Minimum waiver contract

~~~text
waiver_id / batch_id / product_id / source_snapshot_id
evaluation_id / rule_id / rule_version / affected_id_set
observed_value / threshold / deviation / business_impact
business_justification / alternative evidence
requested_by / requested_at / approval_roles / signatures
approved_at / valid_from / expires_at / revocation
compensating_control / monitoring_plan / remediation_owner
consumer_notification / data_contract_impact
linked_decision_id / waiver_usage_count / audit_trace
~~~

Reject waivers with **empty scope**, **no expiry**, or automatic inheritance into new snapshots or rule versions. W1 applies solely when **O104** timeliness is EV2's only violation while all other mandatory rules PASS. A late O105 on a subsequent run cannot reuse W1.

### 10.4. Why a waiver never edits the verdict

| Field | EV2/D3 | Meaning |
|---|---|---|
| **quality_result** | `EVENT_TIMELINESS` FAIL 5/6 | O104 actually arrived 360 seconds late |
| **governance_decision** | `RELEASED_WITH_EXCEPTION` | Authorized actor accepted the risk |
| **publication_action** | `SIMULATED_PUBLISHED` S2 | Simulated release per decision |

If dashboards flipped timeliness to PASS upon approving W1, violation trends would vanish from monitoring. Display **quality FAIL and exception-backed decision** in separate fields.

### 10.5. Never use a quality waiver to bypass a broken checker

If a checker crashes -> **ERROR** (no trusted metric). If skipped -> **NOT_RUN**. An organization may maintain an emergency release policy for monitoring outages, yet that is a **separate process** requiring independent authorization, alternative evidence, very short expiry, post-mortem, and consumer notice—never let timeliness waiver W1 bypass accuracy UNKNOWN.

### 10.6. Access control and audit integrity

- Producers may create correction snapshots only, never edit check-result audits.
- Checker services append runtime-verified evidence only, never self-approve waivers.
- Requesters and approvers must remain distinct under SoD.
- Release services publish only snapshots matching authorized decisions and evaluations.
- Auditors read authorized scopes without altering history.
- Storage needs **immutable retention/WORM where appropriate, access audits, trusted timestamps, digests/signatures, and key management**.
- SQL `CHECK` constraints alone cannot stop a DBA or process able to modify both raw data and audit tables; enforce defense in depth.

### 10.7. Hash chains and their limits

For the $i$-th event in a finalized ordered chain:

\[
H_i=\operatorname{SHA256}
 \left(H_{i-1}\Vert\operatorname{canonical}(event_i)
 \Vert sequence_i\right)
\]

Hash chains detect tampering when **external anchors, trusted timestamps, or final signatures are independently protected**, yet an actor authorized to rewrite the entire chain and recompute hashes can still forge history without an external anchor. Design for **concurrent appends, key rotation, canonicalization versioning, tombstones, and retention**.

A valid hash proves bit-level integrity under a trust model—**not that a PASS result is business-correct**.

### 10.8. Correction record with lineage

~~~text
original_snapshot     S1
order_id              O103
original_customer     NULL
correction_snapshot   S2
corrected_customer    C03
recorded_at           2026-11-20T12:15:00Z
supersedes_snapshot   S1
reason                SOURCE_CUSTOMER_COMPLETED
approved_by           source_owner
revalidation_rule     CUSTOMER_COMPLETENESS v1
~~~

This metadata is illustrative. Production should persist correction events with identity, business effective time, and source provenance—never overwrite old records and claim S1 knew the new value from the beginning.

## 11. Monitoring data quality and evidence trustworthiness

### 11.1. Two health signals

| Situation | Data quality | Evidence/governance | Action |
|---|---|---|---|
| EV1 completeness 5/6 | FAIL | Evidence healthy | Fix source O103 |
| EV1 accuracy UNKNOWN | Unverified | Reference L1 not FINAL | Wait for L2 |
| EV2 timeliness 5/6 | FAIL | Evidence healthy | BLOCK or review waiver |
| Check result missing | Inconclusive | NOT_RUN / inventory gap | Restore checker |
| Result on wrong snapshot/version | Untrusted | STALE_EVIDENCE | Re-evaluate |
| W1 expired | Timeliness still FAIL | Authorization invalid | Halt new releases |
| Publisher emitted S1 | S1 defective | Publication linkage invalid | Incident / rollback |
| Digest mismatch | Insufficient evidence | Integrity incident | Quarantine evidence |

A checker returning FAIL can still be a healthy monitor. Zero FAILs caused by a **dead checker** must fire a monitoring outage alert, not a green dashboard.

### 11.2. Metric contracts with explicit denominators

| Metric | Numerator / denominator | Fixture |
|---|---|---|
| **EVIDENCE_EXECUTION_COVERAGE** | Attempted required slots / expected applicable | EV1 4/4, EV2 4/4 |
| **DECISIVE_EVIDENCE_COVERAGE** | `(PASS + FAIL)` / expected applicable | EV1 3/4, EV2 4/4 |
| **STRICT_QUALITY_PASS_COVERAGE** | PASS / expected applicable | EV1 1/4, EV2 3/4 |
| **VERIFIED_ONLY_PASS_RATE** | PASS / `(PASS + FAIL)` | EV1 1/3, EV2 3/4 |
| **POPULATION_ID_COVERAGE** | Observed expected IDs / manifest IDs | S1 6/6, S2 6/6 |
| **EVIDENCE_LINEAGE_VALID_RATE** | Results matching run/source/ref/rule / results | 8/8 |
| **ORACLE_MATCH_RATE** | Golden per-rule matches / golden slots | 8/8 |
| **DECISION_POLICY_CONFORMANCE** | Verified decisions / total decisions | 3/3 |
| **WAIVER_SCOPE_CONFORMANCE** | Valid waivers / total waivers | 1/1 |
| **RELEASE_WITH_EXCEPTION_COUNT** | Exception-backed release decisions | 1 (D3) |
| **PUBLICATION_LINKAGE_CONFORMANCE** | Actions matching approved source/decision / actions | 1/1 simulated |
| **AUDIT_EVENT_COMPLETENESS** | Logged expected events / expected events | 9/9 fixture |

**100% decision policy conformance does not imply 100% data quality.** A properly enforced `BLOCKED` decision is still governance-conformant.

### 11.3. Denominators that produce false greens

- Reading only existing check results without generating expected inventories.
- Counting only arrived orders while ignoring missing manifest IDs.
- Dropping `UNKNOWN`/`ERROR` from strict pass denominators.
- Counting only `RELEASED` while excluding `BLOCKED`/`HOLD` decisions.
- Retaining active waivers while purging expired/revoked history.
- Merging rule versions with differing thresholds into a single trendline.

Every metric must record **grain, numerator/denominator, version, as-of timestamp, source scope, and inclusion/exclusion policy**.

### 11.4. Three-axis dashboard

~~~text
PRODUCT             orders_daily
BATCH               ORDERS-20261120
MANIFEST            M1 / 6 expected IDs
RULESET             dq-orders-v1

EVALUATION          EV1                   EV2
SOURCE              S1                    S2
REFERENCE           L1 NOT_FINAL          L2 FINAL
PASS                1/4                   3/4
FAIL                2/4                   1/4
UNKNOWN             1/4                   0/4
TIMELINESS          FAIL 5/6 O104         FAIL 5/6 O104

DECISION TIMELINE
12:08 D1 BLOCKED (EV1)
12:23 D2 BLOCKED (EV2)
12:25 W1 APPROVED (TIMELINESS O104)
12:28 D3 RELEASED_WITH_EXCEPTION (EV2; supersedes D2)

PUBLICATION
12:29 PUB1 SIMULATED_PUBLISHED S2 via D3
~~~

When inspected as of 12:24, the dashboard must display **D2 BLOCKED**, never projecting the later decision D3 backward in time. One screen must separate **quality result, governance decision, and publication action**.

### 11.5. Monitoring alerts

- Missing required check evidence past cutoff.
- Stale evidence or mismatched source/reference/rule version.
- `UNKNOWN` persisting beyond reference SLA.
- Missing evidence artifact or digest mismatch.
- Release issued while required checks are FAIL or UNKNOWN without a valid scoped waiver.
- Waiver with invalid approvers, expiry, revocation, or excessive reuse.
- Publication referencing an unapproved snapshot.
- Spikes in waiver count or overdue corrective actions.
- Strict quality coverage dropping while release decisions climb.
- Unusual frequency of source corrections or replays.

Never rely solely on `FAIL_count`; monitor **data quality, checker health, decision health, and publication health**.

## 12. Governance incident runbook

### 12.1. Evidence altered after being recorded

1. Freeze artifact IDs, versions, digests, signatures, and access logs.
2. Compare evidence against trusted snapshots and recomputed metrics.
3. Investigate actors, IAM logs, storage versions, and database audits.
4. Mark affected evidence **UNTRUSTED** and block new publications.
5. Never `UPDATE` historical rows to make them match; emit incident/correction events.
6. Run a fresh evaluation once source/reference integrity is trusted.
7. Audit dependent decisions and releases; revoke or compensate as needed.
8. Reconcile consumer impact and emit versioned backfills or corrections.
9. Document RCA: root mechanism, detection gap, prevention, and audit verification.

### 12.2. Waiver expired or revoked

Preserve W1/D3 in history at the timestamp they were recorded; **never reuse W1 to authorize new releases after expiry or revocation**. If data has already published, follow policy to notify consumers, retract, compensate, or emit a corrected version. Append the revocation event and re-evaluate risk without deleting the original waiver record.

### 12.3. Publisher emitted the wrong snapshot

If D3 approved S2 yet the publisher emitted S1: return **`PUBLICATION_LINKAGE_INVALID`**, halt retries, identify affected consumers and offsets, plan remediation, and republish S2 using an idempotency key and atomic swap. **Never edit D3 retroactively to legitimize S1**, and never substitute a dynamic "latest snapshot" for the explicitly approved source snapshot.

### 12.4. Fixing one defect does not make all rules PASS

S2 fixes O103, yet O104 timeliness remains FAIL. Either rerun all required rules or prove policy-approved safe evidence reuse over version and freshness. If business raises the threshold from 300 to 600s, create **rule version v2 and a new evaluation**—never overwrite EV2/v1.

### 12.5. Retention, privacy, and legal compliance

Separate audit metadata from raw payloads containing PII. Apply encryption, key rotation, redacted projections, and access-controlled retrieval, logging deletion/tombstone audits per policy. Never claim append-only authorizes indefinite retention of personal data. Applicable mandates vary by organization, data class, and jurisdiction.

### 12.6. Replay and idempotency

Retries of the same logical evaluation must not produce conflicting terminal results without attempt/revision lineage. Correction S2 must spawn EV2 rather than copying EV2's PASS into EV1. Publication idempotency keys should bind **`batch + source_snapshot + decision_id`**, paired with downstream effect reconciliation—safe HTTP retries alone do not guarantee a business transaction posted once.

### 12.7. Two-layer RCA for a bad release

Whenever consumers receive bad data, pinpoint:
- **First bad data stage:** did source, transport, or transform introduce the defect?
- **First failed governance control:** missing inventory, dead checker, tampered evidence, abused waiver, or publisher bypassing the decision?

Reports must address both root causes and preventive controls—never stop at "there was a waiver."

## 13. Practice exercises

### Exercise 1 — Six distinct objects

Classify source snapshot S1, metric 5/6, evaluation status FAIL, decision D1 BLOCKED, waiver W1, and publication PUB1. Why must all six not collapse into one status column?

### Exercise 2 — Completeness of S1

S1 holds 6 orders, with O103 having `customer_id=NULL`. Compute numerator, denominator, and verdict under a 100% threshold.

### Exercise 3 — Timeliness of O104

O104 event occurs at 10:03 and arrives at 10:09 UTC against a 300-second threshold. Compute lag, SLA excess, and verdict across S1 and S2.

### Exercise 4 — Accuracy when ledger is not FINAL

EV1 runs the accuracy check while L1 is not FINAL. Can it declare PASS or FAIL based on amounts looking identical to L2 later? How should numerator and denominator be stored?

### Exercise 5 — Two-evaluation matrix

Compute PASS/FAIL/UNKNOWN counts for EV1 and EV2. Why does EV2 remain ineligible for strict release despite higher strict PASS coverage?

### Exercise 6 — Ratio stripped of context

A dashboard displays `83.33%` without numerator or denominator. What details and risks are lost?

### Exercise 7 — Fixing the source without erasing history

O103 has `customer=NULL` in S1 and `C03` in S2. May S1 be `UPDATE`d to `C03` to save storage? What happens to as-of queries?

### Exercise 8 — Editing timestamps to beautify KPIs

An engineer proposes shifting O104's `received_at` from 10:09 to 10:08 to clear the 300s threshold. Why is this invalid if actual delivery time was recorded accurately?

### Exercise 9 — Does D3 turn EV2 into PASS?

W1 is approved for O104. What must EV2's `EVENT_TIMELINESS` result remain, and how should the release decision be displayed?

### Exercise 10 — Strict vs verified-only rates

Compute strict quality pass coverage and verified-only pass rate for EV1 and EV2; explain how UNKNOWN affects denominators.

### Exercise 11 — State at 12:24 vs 12:30

At 12:24 UTC, what was the latest decision? What at 12:30? Why must D3 never be projected back to 12:24?

### Exercise 12 — Superseding

D3 supersedes D2 while referencing the same EV2. Should D2 be deleted or edited to RELEASED?

### Exercise 13 — Expired waiver

Suppose W1's `expires_at` is edited to 12:26 while D3 was recorded at 12:28. What must the verifier output?

### Exercise 14 — Waiver targeting wrong ID

W1 specifies O103 while timeliness failed on O104. Is D3 valid?

### Exercise 15 — Requester and approver collide

Both requester and risk approver are `operations`. Why is this an SoD violation, and what constraints are required?

### Exercise 16 — Waiver for the wrong rule

If accuracy also fails, can timeliness waiver W1 waive accuracy? Why is checking `state = APPROVED` alone insufficient?

### Exercise 17 — Right row count, wrong ID set

A snapshot contains 6 rows where O105 appears twice and O106 vanishes. Which query catches the flaw that `COUNT(*)` misses?

### Exercise 18 — Missing check evidence

EV1 loses its `LEDGER_AMOUNT_ACCURACY` result. Why can querying only the evidence table falsely appear clean? What must an inventory `JOIN` report?

### Exercise 19 — PASS 5/6

A result records PASS with `numerator=5, denominator=6` against a 100% threshold. Is the record valid?

### Exercise 20 — Recompute vs historical tampering

After EV1, someone updates raw S1 O103 to `C03` while frozen evidence still says 5/6. What does comparing recomputed vs frozen metrics prove, and is it enough to resist tampering?

### Exercise 21 — Sound governance despite failing data

D1, D2, and D3 all pass the policy verifier. What is decision conformance, and does it imply 100% data quality?

### Exercise 22 — Publishing the wrong snapshot

D3 approved S2 yet the publisher emitted S1. What are the linkage outcome and required response?

### Exercise 23 — Release approved, publisher failed

D3 is approved, but the publish job failed and consumers have not received data. How should decision and publication states be persisted?

### Exercise 24 — Hashes and PII

A team emails raw customer payloads alongside SHA-256 digests in alerts. Does hashing anonymize the data?

### Exercise 25 — Signatures do not prove business truth

A PASS result carries a valid signature yet the population dropped O106. May it be released? Why?

### Exercise 26 — Append-only vs SCD Type 2

Contrast event ledgers, SCD2, and current-state projections. Why does `UPDATE valid_to` in SCD2 not equal physical audit immutability?

### Exercise 27 — Changing the SLA

If business raises timeliness threshold from 300 to 600 seconds, which versions/artifacts must be created? May EV2/v1 verdicts be `UPDATE`d?

### Exercise 28 — Retention and erasure rights

Audit decisions require long-term retention while PII raw payloads must be purged per policy. Propose a design preserving provenance while protecting personal data.

### Exercise 29 — Emergency release during checker ERROR

The accuracy checker crashes while other rules PASS. Can timeliness waiver W1 bypass the broken checker? If an emergency release exists, what safeguards apply?

### Exercise 30 — Correction vs waiver

S2 fixes O103; W1 accepts risk on O104. How do these two mechanisms differ across snapshots, evidence, decisions, and consumers?

### Exercise 31 — Current vs as-of queries

Sketch SQL retrieving the latest batch decision at 12:24 and 12:30, tenant/batch filtering, and timestamp tie-breaking.

### Exercise 32 — Replay and idempotency

The publisher retries PUB1 three times. How do you prevent duplicate emissions? Why does an idempotent HTTP API alone not guarantee an exactly-once business effect?

### Exercise 33 — Six-dimension coverage

The fixture defines rules for completeness, uniqueness, timeliness, and accuracy. May the team claim validity and cross-source consistency are verified passing?

### Exercise 34 — Revoked waiver

D3 was valid at 12:28 and PUB1 fired at 12:29; W1 is `REVOKED` at 13:00. Should D3 be rewritten to INVALID back at 12:28? Describe the right handling.

### Exercise 35 — Designing an audit bundle

Design evidence, decision, and publication schemas for `shipment_events` covering 10,000 events, three source systems, late events, a customer registry, corrections, and replays. Specify keys, versions, signatures, approvers, retention, and release gates.

### Exercise 36 — Good data quality, broken publication

A batch passes every required check yet the publisher ships the wrong snapshot. Distinguish data-quality health from governance/publication health.

### Exercise 37 — Checker falsely PASSes against pending reference

A checker logs amount accuracy PASS 6/6 against unfinalized ledger L1. Why is this invalid, and which metadata must the verifier check?

### Exercise 38 — Hash chain under a privileged admin

An admin can edit every audit event and recompute all hashes. Is an internal hash chain tamper-proof? What must be added?

### Exercise 39 — Policy-compliant decisions with low quality score

Decision conformance is 100%, strict quality pass is 75%. Is this contradictory? How should both figures be reported?

### Exercise 40 — Partial release prior to D3

If a consumer wants O101, O102, O105, and O106 before D3, may that be labeled full FINAL batch M1? What must a partial-release contract specify?

### Answers and guidance

1. **S1=observation snapshot**, **5/6=metric measurement**, **FAIL=evaluation**, **D1=governance decision**, **W1=exception**, and **PUB1=publication action**. They differ in identity, grain, and accountability and must not collapse into a single lineage-losing status.
2. **5/6**, verdict **FAIL `CUSTOMER_COMPLETENESS`**; affected ID=`O103`. Eligible population 6 must be preserved.
3. Lag **360 seconds**, exceeding SLA by **60 seconds**, **FAIL `EVENT_TIMELINESS`** in both S1 and S2 because recorded receive timestamps stay immutable.
4. **`UNKNOWN_REFERENCE_NOT_FINAL`**, with numerator/denominator stored as `NULL` for EV1 accuracy. Matching later reference figures does not prove EV1 had that knowledge at run time.
5. **EV1 = 1 PASS, 2 FAIL, 1 UNKNOWN; EV2 = 3 PASS, 1 FAIL, 0 UNKNOWN**. S2 fixes customer and L2 is FINAL, yet O104 still breaches SLA so EV2 fails strict release.
6. Strips **original `n` and `d`**, eligible IDs, volume scale, exclusions, rule version, and whether coverage was complete. 5/6 carries very different risk than 500/600.
7. **Do not** update S1; emit S2 with correction lineage. Overwriting S1 corrupts as-of queries at 12:05 and makes EV1 inexplicable.
8. Never falsify real observed event/receive timestamps. **Retain FAIL**, repair pipeline root causes against recurrence, or apply a policy-scoped waiver.
9. EV2 `EVENT_TIMELINESS` remains **FAIL 5/6**. D3 is **`RELEASED_WITH_EXCEPTION`** with waiver W1 scoped strictly to O104. Dashboards separate quality verdict from decision.
10. **EV1 strict = 1/4 = 25%, verified-only = 1/3 ≈ 33.33%**. **EV2 strict = 3/4 = 75%, verified-only = 3/4 = 75%**. Dropping UNKNOWN in EV1 shrinks the denominator without creating more verified passes.
11. **12:24 -> D2 BLOCKED**, **12:30 -> D3 `RELEASED_WITH_EXCEPTION`**. D3 did not exist at 12:24 and cannot apply retroactively.
12. **Never delete or update D2**. D3 appends a new decision setting **supersedes D2**, preserving what was decided at 12:23 and why it changed.
13. **`INVALID_OR_UNAUTHORIZED_DECISION`** because D3 at 12:28 exceeds expiry 12:26. Rolling back restores baseline D3 to **`CONSISTENT_EXCEPTION_RELEASE`**.
14. **No.** W1 must match rule, snapshot, evaluation, affected ID, and time window; O103 cannot authorize O104.
15. Violates **separation of duties**; approvers must differ from requesters and from each other per policy. Enforce real identity/permission checks and signatures rather than plain strings.
16. **No.** A timeliness waiver covers only that exact rule/ID/version/scope/window. Policy must reject any FAIL/UNKNOWN outside waiver scope; `approved=true` alone is insufficient.
17. **`COUNT(DISTINCT order_id) = 5`** and expected-manifest anti-joins detect missing **O106** alongside duplicate group O105 and unexpected IDs. `COUNT(*) = 6` cannot guarantee completeness.
18. Querying only surviving evidence makes absent checks vanish. An inventory `CROSS JOIN` preserves 4 expected slots, 3 recorded, and 1 **`NOT_RUN`/missing result**; verification fails.
19. **Invalid** under `numerator = denominator`. DB constraints or evidence validators must flag **`INVALID_EVIDENCE`**, verifying rule version, threshold, and eligible denominator.
20. Recomputing **6/6** vs frozen **5/6** reveals raw source or evidence alteration/version drift. Recompute alone **is not tamper-proof** if both raw and evidence are editable; use digests/signatures, trusted timestamps, and isolated storage permissions.
21. **3/3 = 100% governance conformance**, not 100% data quality. EV2 still holds one FAIL; compliant `BLOCKED` or properly waived releases both satisfy governance policy.
22. **`PUBLICATION_LINKAGE_INVALID`**. Block/revoke the action, audit consumers, open an incident, and republish S2 under D3—never retroactively update D3 to bless S1.
23. Approved **D3** stays valid; publication action must read **FAILED/PENDING**, not PUBLISHED. Log attempt, retry ID, destination ACK, and consumer reconciliation.
24. **No.** Unsalted hashes do not anonymize raw PII, and included email payloads remain exposed. Use protected object pointers, pseudonymous IDs, RBAC, encrypted storage, retention, and access logs.
25. **No.** Signatures prove payload provenance/integrity, not sufficient population scope. Verify expected manifests/ID sets, FINAL source state, eligible population, and rule coverage.
26. **Append-only** preserves immutable events, **SCD2** tracks effective-time versions (often via `UPDATE valid_to`), and **current projections** expose the latest state. SCD2 alone does not prove physical log immutability.
27. Publish **EVENT_TIMELINESS v2**, policy approval, and a fresh evaluation over pinned snapshots/versions. Keep EV2/v1 FAIL 5/6 untouched.
28. Separate audit metadata/digests/pointers from raw PII; guard raw payloads with encryption, ACLs, and retention, logging redaction/tombstone audits per policy. Never equate keeping hashes with PII compliance.
29. **No.** W1 covers only `EVENT_TIMELINESS/O104`. Emergency release demands its own authorization/policy, risk owner, substitute evidence, brief TTL, consumer notice, remediation, and postmortem.
30. **S2** changes observed customer values, flipping completeness from FAIL to PASS in **EV2**. **W1** leaves observations and timeliness FAIL intact while granting time-bounded authorization for **D3** with notifications.
31. Join decisions -> evaluations -> manifests to filter **batch/tenant**, bound `recorded_at <= as_of`, and `ORDER BY recorded_at DESC, decision_seq DESC`. At 12:24 -> D2; at 12:30 -> D3. Break ties with immutable sequence numbers, not table order.
32. Bind idempotency key **`batch + snapshot + decision`**, durable publication ledger, unique constraints, atomic swaps, and consumer ACKs. End-to-end exactly-once business effects still require consumer deduplication and transactional logic beyond HTTP retries.
33. **No.** You need versioned rules and applicability for **validity** (domain/syntax/states) and **consistency** (cross-source mappings/references), plus full six-dimension coverage and FINAL evidence.
34. **Do not rewrite D3 at 12:28** if valid then. Append a **`REVOKED` event at 13:00**, halt authorization reuse, assess published consumer impact/retraction/correction, and preserve original decision chronology.
35. Require expected-event manifests by source/tenant/window; immutable source/reference snapshots, rule versions, and eligible populations; per-rule evidence with affected IDs and numerator/denominator; signed/immutable artifacts; scoped/time-bounded SoD approvals; decision revisions; publication idempotency; retention/redaction; and full-coverage gates. External/ledger references must be FINAL before concluding accuracy.
36. **Data quality can PASS** on the approved snapshot while **publication governance FAILS** for shipping the wrong snapshot. Handle via incident, compensation, and republishing the approved snapshot without flipping passing quality verdicts to FAIL.
37. **Invalid** because L1 is not FINAL. The verifier must enforce **reference snapshot ID, finalization/watermark/as-of, population coverage, rule version**, and independent authority; true status is `UNKNOWN`.
38. **Not tamper-proof** if an admin can recompute the entire chain. Add external trusted anchors/timestamps, asymmetric signatures or key-isolated HMACs, immutable/WORM storage or replication, and access audits.
39. **Not contradictory.** Governance measures adherence to decision policy, not data pass rates. Report both separately: **100% decision conformance** and **75% strict quality pass**, plus exception counts.
40. **Cannot be called full FINAL batch M1**; partial releases require a dedicated product contract naming exact included/excluded IDs, coverage, `PROVISIONAL` labels, expected late/correction behavior, consumer acceptance, lineage, manifest, and revision/expiry. Clean candidates must still pass all applicable checks.

## 14. Checklist for storing evidence, decisions, and history

- [ ] Define **business purpose, consumers, and risk class** for the data product.
- [ ] Maintain **independent expected manifests**, grain, and logical IDs by source/tenant.
- [ ] Pin every source to an **immutable snapshot ID, schema version, watermark, and source FINAL flag**.
- [ ] Pin **reference snapshots/versions, FINAL status, and as-of timestamps** for accuracy.
- [ ] Maintain a **versioned rule inventory** with applicability, thresholds, and eligible populations.
- [ ] Record **`evaluation_id`, `rule_set_version`, `validator_build`, and start/end/as-of timestamps**.
- [ ] Ensure every required slot has **execution evidence or `NOT_RUN`/`ERROR`/`UNKNOWN`**.
- [ ] Never default **NULL metrics to 0 violations**.
- [ ] Persist **numerator, denominator, affected IDs, reason codes, and evidence pointers**.
- [ ] Store **measurements, evaluations, decisions, and publications** as distinct artifacts.
- [ ] Never label a **`RELEASE_WITH_EXCEPTION` decision** as data PASS.
- [ ] Verify PASS records match metric/threshold, FINAL reference, and source/rule versions.
- [ ] Validate **source ID sets**, not merely `COUNT(*)`.
- [ ] Measure **completeness, validity, accuracy, consistency, uniqueness, and timeliness** per approved rule coverage.
- [ ] Track **versioned source/reference corrections** without overwriting S1/EV1.
- [ ] Store **`decision_id`, actor, policy version, reason, and `supersedes`**.
- [ ] Track **`waiver_id`, exact scope/rule/affected IDs, risk, expiry, and remediation owner**.
- [ ] Enforce **SoD, approval signatures**, and verifiable approver permissions.
- [ ] Prevent waivers from carrying into new rules, IDs, or snapshots without re-approval.
- [ ] Enforce a **decision verifier** blocking releases when checks are missing or evidence is stale/invalid.
- [ ] Maintain an **independent golden oracle** for evaluation outcomes and decisions.
- [ ] Run **mutation tests** for expired waivers, wrong scopes, tampered metrics, missing evidence, duplicate IDs, and wrong publication snapshots.
- [ ] Enforce **append-only events or equivalent immutable audit storage** with integrity checks.
- [ ] Apply **snapshot/object versioning, digests/canonicalization, and signatures/trusted timestamps** as required.
- [ ] Never confuse **hash integrity** with business correctness or PII anonymization.
- [ ] Support **bitemporal/as-of queries** returning historical decisions accurately.
- [ ] Persist **publication actions** verified against approved snapshots/decisions, never defaulting to "latest."
- [ ] Require **idempotency keys and consumer acknowledgments** to prevent duplicate business effects on replay.
- [ ] Enforce **role separation across producer, checker, requester, approver, publisher, and auditor**.
- [ ] Implement **retention, legal hold, PII redaction, and access logging** per policy.
- [ ] Build dashboards showing **quality status, governance decision, and publication state** separately.
- [ ] Report **strict PASS, decisive coverage, evidence completeness, and policy conformance** with explicit numerators/denominators.
- [ ] Maintain **runbooks for tampering, revocation, checker outages, and wrong-snapshot publishes**.
- [ ] Never close incidents solely upon waiver approval; keep corrective and preventive actions tracked.
- [ ] Emit **new rule versions and evaluations** whenever thresholds or rules change, preserving history.
- [ ] Release only the exact product, snapshot, and scope authorized by a compliant decision.

**Conclusion:** `DATA_QUALITY` governance goes far beyond storing a single PASS/FAIL column. Preserve **sources, measurements, evidence, evaluations, decisions, waivers, and publications** under distinct identities and versions queryable as-of any point in time. **S1/EV1/D1** persist intact after **S2/EV2**; **late O104 stays FAIL** even once **D3 `RELEASED_WITH_EXCEPTION`** is approved. Combining independent manifests, frozen metrics, versioned rules, scoped/time-bounded approvals, append-only audits, privacy safeguards, and SQL/Java assertions enables an organization to prove **what was known, who decided, why release occurred, and that history remained intact**.
