# Integrating Quality Checks into CI/CD Pipelines

**Chapter:** Quality Testing  
**Module:** `DATA_QUALITY`  
**Language:** English

A development team modifies a revenue transformation. Unit tests pass, the container builds cleanly, and the application deploys without errors. Yet the published dataset omits a transaction source, the payment table duplicates rows after a `JOIN`, and the quality checker suffers a connection failure while the workflow interprets “zero failed records” as passing. **Deploying software cleanly does not equal publishing trustworthy data.**

Integrating quality checks into **CI/CD** means turning quality requirements into **automated verification rules with explicit outcomes and evidence**, positioned properly across the lifecycle from pull requests to production data serving. One check verifies that *code and data contracts remain intact*, while another verifies that *the newly materialized batch/snapshot actually contains complete data from every expected source*. Both are necessary, and neither substitutes for the other.

This lesson uses the `DATA_QUALITY` context: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; practicing profiling, versioning rules and metrics, anomaly detection, invalid-record handling, pipeline monitoring, and release governance using **SQL, Java 17+, and CI/CD configuration**.

Service names, timestamps, CI paths, table names, thresholds, and sample figures below **are not configurations from an active live project**. They form a self-contained educational case meant to be adapted to your repository, CI/CD platform, and approved business contracts.

## Learning Objectives

After this lesson, learners can:

1. Distinguish checks for **code**, **schema/contract**, **transformation**, **data snapshots**, **data sources**, **security**, and **release readiness**.
2. Design quality gates at PR, merge, build, staging, pre-production, production publish, and post-publish stages.
3. Specify checks by **asset, source, intended usage, grain, business period, snapshot, and policy version**.
4. Properly handle `PASS`, `FAIL`, `PENDING`, `CHECK_ERROR`, `MISSING_RESULT`, `NOT_APPLICABLE`, `SUPPRESSED`, and non-blocking warnings.
5. Write SQL detecting **missing sources, missing keys, duplicate keys, invalid values, orphan references, incorrect monetary totals, and overdue data**.
6. Write Java evaluating mandatory rules and preventing measurement outages from silently flipping into passing states.
7. Construct an illustrative CI workflow backed by Java and a PostgreSQL service, and explain **where that workflow's limits lie**.
8. Select rollout patterns covering **immutable artifacts, staging shadow runs, canaries, atomic snapshot publication, rollback, and restatement**.
9. Design monitoring and incident workflows when validators, sources, registries, or data stores fail.
10. Explain why a **green CI run** never guarantees a production dataset is complete, accurate, or authorized for use.

## 1. How Software CI/CD Differs from the Data Quality Lifecycle

### 1.1. CI: Confidence in Code and Rule Changes

**Continuous Integration (CI)** typically runs on commits, pull requests, or merges. Tests execute against synthetic data, mock schemas, ephemeral test databases, or pinned snapshots:

- Compilation, unit tests, and static analysis.
- SQL syntax/dialect verification, migration compatibility, and schema constraints.
- Golden fixtures with approved inputs and expected outputs.
- Property/metamorphic tests covering retries, row shuffling, pagination, joins, and revision updates.
- Internally consistent DQ rules with explicit policies for thresholds and `NOT_APPLICABLE`.
- Security scans checking hardcoded credentials, least privilege, sensitive data logging, and vulnerable dependencies.
- Verification coverage across **mandatory rules**, not just line-of-code coverage.

CI establishes grounded confidence that **the proposed change passes configured tests on the chosen fixture scope**. It cannot know whether a production upstream source will go silent tomorrow or whether live general-ledger balances reconcile.

### 1.2. CD: Deploying Code vs. Publishing Data Needs an Extra Gate

**Continuous Delivery/Deployment (CD)** promotes tested artifacts through staging, canary, and production environments. For data pipelines, separate four distinct events:

1. **Deploy code/pipeline:** release a code/configuration version into execution.
2. **Materialize dataset:** execute batch/stream jobs producing a **new snapshot/version**.
3. **Verify dataset:** reconcile inputs and outputs within a **specific scope**.
4. **Publish/promote dataset:** expose the gate-approved snapshot to consumers and products.

A pipeline can **deploy code cleanly** while **withholding dataset publication** if an upstream source is incomplete, a checker malfunctions, or a critical violation fires. You need not roll back code solely for a temporary upstream source outage; often the right action is **retaining the last-known-good data version**, pausing promotion, and raising an incident.

### 1.3. Two Kinds of “Green” Are Not Equivalent

| Signal | What it proves | What it does NOT prove |
| --- | --- | --- |
| `BUILD_SUCCESS` | Binary/build artifact was produced. | Data correctness or completeness. |
| `CI_TESTS_PASSED` | Commit/build test suite passed. | Current production sources are complete. |
| `DEPLOY_HEALTHY` | Service/pipeline version runs and health checks respond. | Transformations preserve all business keys. |
| `BATCH_COMPLETED` | Job terminated per scheduler logic. | Quarantine reconciled or zero missing sources. |
| `DQ_VERIFIED` | Expected rules **measured completely and passed** in scope/version. | Automatic permission to publish if privacy/critical gates still block. |
| `DATASET_PUBLISHED` | One version was promoted past release controls. | Every downstream consumer succeeded or external effects are safe unless tested separately. |

Never define `deploy_success=true` as equivalent to `data_quality_pass=true`.

## 2. End-to-End Verification Architecture from Commit to Served Data

~~~mermaid
flowchart TD
    A[Pull request / commit] --> B[Build + unit + static + security checks]
    B --> C[Schema/contract + SQL/Java fixture tests]
    C --> D{CI mandatory checks PASS?}
    D -->|FAIL or CHECK_ERROR| X[Block merge and preserve evidence]
    D -->|PASS| E[Build immutable artifact and manifest]
    E --> F[Deploy staging + migration compatibility]
    F --> G[Shadow run / canary with pinned source snapshot]
    G --> H[Reconcile expected sources and inputs/outputs]
    H --> I[Measure 6 DQ dimensions + rule coverage]
    I --> J{Runtime DQ + privacy gates pass?}
    J -->|FAIL| K[Quarantine / rollback data promotion / incident]
    J -->|PENDING or CHECK_ERROR| L[Keep last-known-good snapshot, retry/alert]
    J -->|PASS| M[Atomic publish / versioned release]
    M --> N[Monitoring, drift, SLA, late corrections]
    N --> O{Incident or regression?}
    O -->|Yes| K
    O -->|No| P[Continue operations and reconciliation]
    K --> Q[Correction or fixed version / revalidation]
    L --> Q
    Q --> H
~~~

This diagram illustrates a **decision model**, not an automatic cross-system atomic transaction spanning CI runners, PostgreSQL, object storage, Kafka, and external APIs. Each boundary needs its own retry, atomicity, authorization, and evidence contracts.

### 2.1. “Shift Left” and “Shift Right” Must Work Together

**Shift left:** catch bugs early in PRs/CI: broken nullability, wrong business keys, identity-breaking normalizations, fanout joins, incompatible migrations.

**Shift right:** verify live sources and data products post-deploy: source manifests, byte/readiness coverage, record-level defects, streaming watermarks, late arrivals, outbox lag, distribution drift, and ledger accuracy.

Early bugs are cheaper to fix; bugs surfacing only on production feeds still demand **runtime verification**. Never pull real PII copies into pull-request test artifacts without formal data-protection governance.

## 3. Classifying Checks and Where Each Belongs

| Check group | PR / CI | Staging / pre-publish | Post-publish | Why? |
| --- | --- | --- | --- | --- |
| Java unit / golden fixtures | **Mandatory** | Repeatable | On regressions | Deterministic, fast logic. |
| SQL transformation invariants | **Mandatory on fixtures** | **Mandatory on snapshots** | Sampling/monitoring | Catches dropped or duplicated rows. |
| Schema / data contracts | **Mandatory** | **Mandatory** | Drift monitoring | Prevents producer/consumer breaks. |
| Referential integrity | Fixtures | Live snapshots | Monitoring | Parent/reference sources may lag. |
| Source manifest / keyset coverage | Simulate missing sources | **Mandatory on live sources** | Per window | CI cannot observe silent live sources. |
| Accuracy / control totals | Fixtures | Authoritative source | Reconciliation | Requires matching-period ledger/snapshot. |
| Duplicates / idempotency | Unit + integration | Staging replay | Business ledger | Side effects may duplicate under retries. |
| Timeliness / watermarks | Clock-injection tests | Window readiness | SLA alerts | Expectations shift across deadlines. |
| Drift / profiling | Baseline tests | Shadow / canary | Monitoring | Needs representative data and history. |
| PII / secret leakage | Static / fixture checks | ACL / trace checks | Security audits | Quarantine/error logs are also sensitive. |
| Cost / performance | Bounded load tests | Capacity tests | Resource alarms | Data shape and volume can grow. |
| Governance / approval | Policy lint | **Release gate** | Audits | Numerically clean data may still lack usage rights. |

### 3.1. Do Not Force Every Heavy Suite into Every PR

CI faces time and compute budgets. Separate tiers cleanly:

- **Fast checks** on every commit: schemas, unit tests, contract lint, 100–1,000-row fixtures.
- **Integration checks** pre-merge or per PR: ephemeral PostgreSQL instances, realistic joins, migrations.
- **Nightly/periodic checks**: historical replays, performance benchmarks, fuzzing, large-sample profiling.
- **Release checks**: mandatory runtime DQ against the **exact target snapshot** being published; never use yesterday's nightly results as a ticket to publish today's data.

Never attach `continue-on-error: true` or `|| true` to **mandatory data-quality tests** just to force green builds. If an expensive check is genuinely optional, publish its policy, coverage, and warnings openly—never disguise it as a mandatory pass.

## 4. Defining a Machine-Evaluated Quality Gate

### 4.1. A Rule Is More Than a Boolean

Each rule requires minimal structured metadata:

~~~text
asset_id / intended_usage / tenant_scope / source_scope
rule_id / rule_version / policy_version
dimension (completeness, validity, accuracy, ...)
measurement_name / units / grain / numerator / denominator
applicability_condition / allows_not_applicable
thresholds / exactness / tolerance / reference_version
mandatory / severity / critical_hard_gate
execution_stage (CI_FIXTURE, STAGING, RUNTIME)
owner / escalation / evidence_requirements
effective_from / approved_by
~~~

In particular, the **expected rule registry** must exist independently of observed execution rows: if a dashboard counts only executed PASS rows, rules that silently fail to run vanish from the denominator.

### 4.2. Measurement Status Differs from Gate Decision

| Measurement state | Outcome | Meaning | Mandatory gate behavior |
| --- | --- | --- | --- |
| `COMPLETE` | `PASS` | Measured completely, within threshold. | May proceed. |
| `COMPLETE` | `FAIL` | Evidence-backed violation observed. | Block per policy level. |
| `COMPLETE` | `NOT_APPLICABLE` | Exempt under a **verified** condition. | Accepted only when rule permits. |
| `PENDING` | `UNKNOWN` | Insufficient source arrivals/pages/window time. | Hold publication. |
| `CHECK_ERROR` | `UNKNOWN` | Checker, DB, parser, or lookup failed. | Hold/block; never mark data FAIL. |
| `MISSING_RESULT` | `UNKNOWN` | Expected rule returned no output row. | Block and flag coverage gap. |
| `PARTIAL_WITH_CONFIRMED_FAIL` | `FAIL` | Confirmed defect seen; profiling incomplete. | Block without fabricating full counts. |
| `SUPPRESSED` | Policy-driven | Usage/consent/erasure denies export. | Block even if all DQ metrics PASS. |

**A malfunctioning checker does not mean invalid data—nor does it mean PASS.** If a parser times out, validity is unknown; conversely, once one duplicate payment capture is confirmed, that failure holds even if other metrics have not finished.

### 4.3. Fail-Closed at Publish Gates; Not Every Failure Requires Code Rollback

At the **release boundary**, unverified mandatory gates must return `HOLD/BLOCK`; never promote an unverified snapshot into serving status.

At the **operational boundary**, orchestration can leave deployed code running, continuing ingestion into staging/quarantine until upstream sources recover. `fail-closed` means **refusing to publish unverified data**, not blindly shutting down every service.

### 4.4. Illustrative Gate Policy

| Rule | Phase | Mandatory | Hard gate? | Condition |
| --- | --- | --- | --- | --- |
| `JAVA_UNIT_TESTS` | CI | Yes | Yes | Zero failing unit tests. |
| `SQL_GOLDEN_RECONCILIATION` | CI | Yes | Yes | Expected keysets, per-key amounts, quarantine. |
| `SCHEMA_COMPATIBILITY` | CI / pre-deploy | Yes | Yes | Producer/consumer match contract. |
| `SOURCE_MANIFEST_COVERAGE` | Runtime | Yes | Yes | Required source manifests `COMPLETE` in scope. |
| `CURRENT_KEYSET_EQUALS_EXPECTED` | Runtime | Yes | Yes | Zero missing/extra IDs per spec. |
| `PAYMENT_AMOUNT_ACCURACY` | Runtime | Yes | Yes | Per-operation currency/amount reconciliation. |
| `CRITICAL_DUPLICATE_EFFECT` | Runtime | Yes | Yes | Zero confirmed duplicate captures. |
| `OPTIONAL_TAG_RATE` | Runtime | No | No | Warn if optional tags are sparse. |
| `PROFILE_DRIFT_P95` | Post-publish | Usage-dependent | Usage-dependent | Alert; never auto-infer data FAIL. |

**Illustrative policy only.** For an exploratory analytics dataset, 0.1% missing optional tags may only `WARN`; for financial settlement, one confirmed double-charge blocks publication despite an otherwise high quality score. Never let weighted scores override a **critical hard gate**.

## 5. Running Example: A Daily Settlement Batch Requiring Two Sources

On business date `2026-12-09`, data product `settlement_daily` for tenant `A` expects two sources:

- `PAYMENT_GATEWAY_A`: expects 1,000 logical payment IDs.
- `BANK_SETTLEMENT`: expects 1,000 confirmed bank operation IDs per authoritative manifest.

An actual batch execution receives:

~~~text
PAYMENT_GATEWAY_A:
  physical receipts                 = 1,020
  exact retries                     =    20
  distinct logical IDs observed     = 1,000
  invalid current events            =     5
  accepted current events           =   995

BANK_SETTLEMENT:
  physical receipts                 =   980
  distinct operation IDs observed   =   980
  manifest COMPLETE expected        = 1,000
  missing expected operation IDs    =    20

DQ runtime measurements:
  schema validity                   = PASS
  payment logical uniqueness        = PASS
  bank keyset                       = FAIL (20 missing)
  cross-source amount reconciliation= CHECK_ERROR (ledger timeout)
  critical duplicate capture        = PASS
~~~

### 5.1. Computing Metrics with Explicit Denominators

\[
\operatorname{GatewayKeyCoverage}=1000/1000=100\%.
\]

\[
\operatorname{GatewayUsableCoverage}=995/1000=99.5\%.
\]

\[
\operatorname{BankKeyCoverage}=980/1000=98\%.
\]

**Never** use the 1,020 physical receipts to claim the gateway exceeded 100% completeness; 20 exact retries **add zero business coverage**.

**Never** add `5 invalid current events` to `20 missing bank IDs` to report 25 “bad payments”: they live at **different sources and grains** and might even reference overlapping operations. Combining them requires explicit business operation linkage and exact deduplicated keys.

### 5.2. Release Decision

Even though the deployed code passed all CI checks, the new candidate snapshot receives:

~~~text
release_state = BLOCKED
reason_1 = BANK_SOURCE_MISSING_20
reason_2 = MANDATORY_RECONCILIATION_CHECK_ERROR
last_known_good_snapshot = retained
new_staging_snapshot = stored, not published
owner = settlement / data platform / source steward
~~~

When the bank backfills the missing 20 IDs and the ledger checker recovers, **re-run every mandatory check on the new candidate snapshot**, preserving audit history of the prior FAIL/CHECK_ERROR run. Never rewrite past deadline reports to pretend data arrived on time.

### 5.3. When an Upstream Source Goes Completely Silent

Suppose the bank sends zero records:

~~~text
observed bank records = 0
manifest = not received
expected source registry = BANK_SETTLEMENT required
~~~

This is **MISSING_MANIFEST/UNKNOWN**, not “0 invalid records ⇒ 100% quality.” Only when an authoritative manifest verifies `COMPLETE` with `expected_count = 0` in that exact scope can it qualify as `COMPLETE_ZERO`; even then, a `0/0` rate renders as **N/A**, never `100%`.

## 6. Test Granularity: Small CI Fixtures vs. Live Release Snapshots

### 6.1. A Fixture Must Deliberately Include Enough “Bad Cases”

CI fixtures should exercise:

~~~text
G100 rev1 payment +10000 VND, valid
G100 rev1 exact redelivery receipt, identical fingerprint
G101 rev1 refund -2000 VND, valid
G102 rev1 capture +5000 VND, valid
G103 rev1 capture 0 VND, invalid
G104 rev1 capture +7000 USD, outdated revision
G104 rev2 capture +7200 USD, valid correction
G105 rev1 capture +3000, missing currency
~~~

Under the example contract:

- `8 physical receipts`, `7 distinct source event versions`, `6 current event IDs`.
- `4 accepted current events`: G100, G101, G102, G104 rev2.
- `2 quarantined current events`: G103 invalid amount; G105 missing currency.
- `VND accepted amountMinor total = 10000 − 2000 + 5000 = 13000`.
- `USD accepted amountMinor total = 7200`.

Checking `COUNT(output) = 4` still passes if G104 disappears and a bogus key sneaks in. Require **expected keysets and per-key equality**. Checking VND sum `= 13000` still passes if G100 drops by 100 while G102 rises by 100; enforce **per-key accuracy**.

### 6.2. Two Indispensable Preconditions

**Pinned snapshot:** freeze source contract, policy/versions, reference snapshot, timezone, and business period. If inputs mutate between queries, tests report spurious errors.

**Fixed grain:** physical receipts, source event versions, current event IDs, operation IDs, post-join rows, and quarantine cases are **distinct counts**; a single `COUNT(*)` cannot validate every layer.

### 6.3. Metamorphic Transformations for CI

| Input mutation | Expected business invariant | When NOT to apply |
| --- | --- | --- |
| Permute receipt arrival order | Accepted/quarantine projections stay identical. | Pipeline explicitly follows first-arrival-wins. |
| Add an exact retry receipt | Physical receipts increase; current output stays unchanged. | Source treats each receipt as a separate operation. |
| Add a valid newer revision | Current value updates to authoritative revision. | Revisions are non-monotonic or governed by valid-time rules. |
| Add same key/revision with different payload | Conflict detected; no arbitrary winner chosen. | Source contract specifies another verified revision resolution. |
| Split batch by partition then merge | Equivalent to whole-batch processing **after global merge**. | Pipeline concatenates per-partition outputs without merging state. |
| Apply normalization twice | `N(N(x)) = N(x)`. | Idempotent syntax does not prove semantic truth. |
| Add valid event for another source/tenant | Unrelated tenant/source projections remain unchanged. | Global top-N, cross-tenant quotas, or global thresholds apply. |
| Late event arrives past deadline | Produces a new restatement/version if valid. | Does not retroactively turn historical on-time SLA into PASS. |

**Metamorphic tests** do not require full golden outputs yet still demand explicit **preconditions** and output-view scoping. They cannot alone prove external payments or emails fired exactly once; back them with an operation ledger / provider stub and integration tests.

## 7. PostgreSQL: Building Fixtures and Simulated Pipeline Outputs

The SQL below targets **PostgreSQL 14+**, using `TEMP TABLE`s inside a single connection session. All rows are synthetic fixtures; never execute test DDL in production with admin credentials. Production setups require dedicated schemas, versioned migrations, isolated test DBs, and scoped permissions.

### 7.1. Source Receipts Table and Test Data

~~~sql
CREATE TEMP TABLE dq_ci_receipts (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL CHECK (
        source_revision >= 1
    ),
    operation_type TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    canonical_fingerprint TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_ci_receipts VALUES
 ('r1','A','PAYMENT_GATEWAY_A','G100',1,
  'CAPTURE',10000,'VND','FP-G100',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r2','A','PAYMENT_GATEWAY_A','G100',1,
  'CAPTURE',10000,'VND','FP-G100',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r3','A','PAYMENT_GATEWAY_A','G101',1,
  'REFUND',-2000,'VND','FP-G101',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r4','A','PAYMENT_GATEWAY_A','G102',1,
  'CAPTURE',5000,'VND','FP-G102',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r5','A','PAYMENT_GATEWAY_A','G103',1,
  'CAPTURE',0,'VND','FP-G103',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r6','A','PAYMENT_GATEWAY_A','G104',1,
  'CAPTURE',7000,'USD','FP-G104-R1',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r7','A','PAYMENT_GATEWAY_A','G104',2,
  'CAPTURE',7200,'USD','FP-G104-R2',
  DATE '2026-12-09','SRC-SNAP-09'),
 ('r8','A','PAYMENT_GATEWAY_A','G105',1,
  'CAPTURE',3000,NULL,'FP-G105',
  DATE '2026-12-09','SRC-SNAP-09');
~~~

### 7.2. Independently Authored Expected Oracle

~~~sql
CREATE TEMP TABLE dq_ci_expected (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_revision INTEGER NOT NULL,
    expected_action TEXT NOT NULL CHECK (
        expected_action IN ('ACCEPT', 'QUARANTINE')
    ),
    expected_amount_minor BIGINT,
    expected_currency TEXT,
    expected_reason TEXT,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

-- Golden fixture derived from the data contract; NEVER
-- populate dynamically by SELECTing from actual output tables.
INSERT INTO dq_ci_expected VALUES
 ('A','PAYMENT_GATEWAY_A','G100',1,
  'ACCEPT',10000,'VND',NULL),
 ('A','PAYMENT_GATEWAY_A','G101',1,
  'ACCEPT',-2000,'VND',NULL),
 ('A','PAYMENT_GATEWAY_A','G102',1,
  'ACCEPT',5000,'VND',NULL),
 ('A','PAYMENT_GATEWAY_A','G103',1,
  'QUARANTINE',0,'VND','NON_POSITIVE_CAPTURE'),
 ('A','PAYMENT_GATEWAY_A','G104',2,
  'ACCEPT',7200,'USD',NULL),
 ('A','PAYMENT_GATEWAY_A','G105',1,
  'QUARANTINE',3000,NULL,'MISSING_CURRENCY');
~~~

### 7.3. Simulated Output Tables of the Implementation Under Test

~~~sql
CREATE TEMP TABLE dq_ci_accepted (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

CREATE TEMP TABLE dq_ci_quarantine (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    reason_code TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

-- In live CI, these two tables must be produced by the
-- pipeline under test, NEVER copied from expected oracle.
-- Rows here simply seed expected clean outputs to exercise
-- reconciliation queries and mutation demos.
INSERT INTO dq_ci_accepted VALUES
 ('A','PAYMENT_GATEWAY_A','G100',1,10000,'VND'),
 ('A','PAYMENT_GATEWAY_A','G101',1,-2000,'VND'),
 ('A','PAYMENT_GATEWAY_A','G102',1,5000,'VND'),
 ('A','PAYMENT_GATEWAY_A','G104',2,7200,'USD');

INSERT INTO dq_ci_quarantine VALUES
 ('A','PAYMENT_GATEWAY_A','G103',1,
  'NON_POSITIVE_CAPTURE','secure-ref:q/G103'),
 ('A','PAYMENT_GATEWAY_A','G105',1,
  'MISSING_CURRENCY','secure-ref:q/G105');
~~~

**Limitation:** seeding valid outputs directly in this example does not test a company's actual ETL implementation. In real CI, **execute the candidate transformation build** to populate `dq_ci_accepted` and `dq_ci_quarantine`, then compare against the independent oracle. A test deriving expected and actual using identical logic creates a **circular oracle**.

## 8. PostgreSQL: Verifying Input Grain, Duplicates, and Revisions

### 8.1. Counting Receipts, Event Versions, and Current Keys

~~~sql
SELECT
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT (
        tenant_id, source_system,
        event_id, source_revision
    )) AS distinct_event_versions,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id
    )) AS distinct_current_event_ids
FROM dq_ci_receipts;
~~~

Expected result: **8 / 7 / 6**. Never assert `COUNT(*) = COUNT(DISTINCT event_id)` to forbid exact retries: whenever a source permits redelivery, 8 receipts collapsing to 6 current IDs is **completely normal**.

### 8.2. Same Event/Revision with Conflicting Canonical Content

~~~sql
SELECT
    tenant_id, source_system, event_id, source_revision,
    COUNT(*) AS receipt_count,
    COUNT(DISTINCT canonical_fingerprint)
        AS content_variant_count
FROM dq_ci_receipts
GROUP BY tenant_id, source_system,
         event_id, source_revision
HAVING COUNT(DISTINCT canonical_fingerprint) > 1;
~~~

Expected: **0 rows**. `r1` and `r2` share a fingerprint and represent exact retries. If a new receipt shares `G100/rev1` with amount `12000` and a different fingerprint, this query catches `KEY_PAYLOAD_CONFLICT`. Never pick an arbitrary winner with `DISTINCT ON`. Production fingerprints must record the **canonicalization version**; never compare digests across different hashing schemes.

### 8.3. Verifying Selected Revisions

~~~sql
WITH authoritative_current AS (
    SELECT tenant_id, source_system, event_id,
           MAX(source_revision) AS expected_revision
    FROM dq_ci_receipts
    GROUP BY tenant_id, source_system, event_id
),
actual_current AS (
    SELECT tenant_id, source_system, event_id,
           selected_revision
    FROM dq_ci_accepted
    UNION ALL
    SELECT tenant_id, source_system, event_id,
           selected_revision
    FROM dq_ci_quarantine
)
SELECT
    s.tenant_id, s.source_system, s.event_id,
    s.expected_revision, o.selected_revision
FROM authoritative_current AS s
JOIN actual_current AS o
  ON o.tenant_id = s.tenant_id
 AND o.source_system = s.source_system
 AND o.event_id = s.event_id
WHERE o.selected_revision
      IS DISTINCT FROM s.expected_revision;
~~~

Expected: **0 rows**, **provided** the authoritative source guarantees monotonically increasing `source_revision` on a complete snapshot. Where valid-time or out-of-order corrections follow other semantics, `MAX(revision)` can fail; replace it with the business-approved selection rule. Because this uses an inner join, it misses missing/extra keys; Section 9 catches both directions.

### 8.4. Turning SQL Violations into Real CI Failures

A plain `SELECT ... WHERE violation` returning 0 or 1 rows **does not cause `psql` to exit non-zero**. Assert violations explicitly, for example:

~~~sql
DO $$
DECLARE
    invalid_count BIGINT;
BEGIN
    SELECT COUNT(*) INTO invalid_count
    FROM (
        SELECT tenant_id, source_system,
               event_id, source_revision
        FROM dq_ci_receipts
        GROUP BY tenant_id, source_system,
                 event_id, source_revision
        HAVING COUNT(DISTINCT canonical_fingerprint) > 1
    ) AS conflicts;

    IF invalid_count <> 0 THEN
        RAISE EXCEPTION
            'DQ KEY_PAYLOAD_CONFLICT: % keys',
            invalid_count;
    END IF;
END
$$;
~~~

When conflict count is zero, the block succeeds cleanly. When non-zero, `RAISE EXCEPTION` aborts the statement and **`psql -v ON_ERROR_STOP=1`** returns a non-zero exit code. Never downgrade hard gates to `RAISE NOTICE`—a NOTICE will not turn the CI job red.

## 9. PostgreSQL: Keyset Equality, Per-Key Correctness, and Quarantine Coverage

### 9.1. Bidirectional Missing/Extra Accepted Keys

~~~sql
WITH expected_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_ci_expected
    WHERE expected_action = 'ACCEPT'
),
observed_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_ci_accepted
),
missing AS (
    SELECT * FROM expected_keys
    EXCEPT SELECT * FROM observed_keys
),
extra AS (
    SELECT * FROM observed_keys
    EXCEPT SELECT * FROM expected_keys
)
SELECT 'MISSING_ACCEPTED' AS discrepancy, *
FROM missing
UNION ALL
SELECT 'EXTRA_ACCEPTED' AS discrepancy, *
FROM extra;
~~~

Expected: **0 rows**. If expected is `{G100,G101,G102,G104}` while observed is `{G100,G101,G102,X999}`, `COUNT=4` still passes, yet this query detects **missing G104** and **extra X999**.

`EXCEPT` performs **set difference**, ignoring bag duplicates. On staging tables lacking a primary key, add `GROUP BY ... HAVING COUNT(*) > 1` or use grain-appropriate `EXCEPT ALL`.

### 9.2. Wrong Per-Key Amounts Even When Aggregates Reconcile

~~~sql
SELECT
    e.tenant_id, e.source_system, e.event_id,
    e.expected_revision, a.selected_revision,
    e.expected_amount_minor, a.amount_minor,
    e.expected_currency, a.currency
FROM dq_ci_expected AS e
JOIN dq_ci_accepted AS a
  ON a.tenant_id = e.tenant_id
 AND a.source_system = e.source_system
 AND a.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND (
     e.expected_revision
        IS DISTINCT FROM a.selected_revision
     OR e.expected_amount_minor
        IS DISTINCT FROM a.amount_minor
     OR e.expected_currency
        IS DISTINCT FROM a.currency
  );
~~~

Expected: **0 rows**. If G100 has amount `9,900` and G102 has `5,100`, the total VND sum remains `13,000`, yet **two per-key mismatches exist**. `IS DISTINCT FROM` handles NULL safely, unlike standard SQL `<>` which evaluates to `UNKNOWN` and drops rows from `WHERE`.

**Always pair with 9.1:** this `INNER JOIN` cannot detect completely missing events.

### 9.3. Quarantine Reasons and Mutually Exclusive Outcomes

~~~sql
WITH observed_actions AS (
    SELECT tenant_id, source_system, event_id,
           selected_revision,
           'ACCEPT'::TEXT AS action,
           NULL::TEXT AS reason
    FROM dq_ci_accepted
    UNION ALL
    SELECT tenant_id, source_system, event_id,
           selected_revision,
           'QUARANTINE'::TEXT AS action,
           reason_code AS reason
    FROM dq_ci_quarantine
),
counts AS (
    SELECT tenant_id, source_system, event_id,
           COUNT(*) AS decisions_per_key
    FROM observed_actions
    GROUP BY tenant_id, source_system, event_id
),
errors AS (
    SELECT
        COALESCE(e.tenant_id, a.tenant_id) AS tenant_id,
        COALESCE(e.source_system, a.source_system) AS source_system,
        COALESCE(e.event_id, a.event_id) AS event_id,
        e.expected_action, a.action,
        e.expected_revision, a.selected_revision,
        e.expected_reason, a.reason,
        COALESCE(c.decisions_per_key, 0) AS decisions_per_key
    FROM dq_ci_expected AS e
    FULL OUTER JOIN observed_actions AS a
      ON a.tenant_id = e.tenant_id
     AND a.source_system = e.source_system
     AND a.event_id = e.event_id
    LEFT JOIN counts AS c
      ON c.tenant_id = a.tenant_id
     AND c.source_system = a.source_system
     AND c.event_id = a.event_id
)
SELECT *
FROM errors
WHERE expected_action IS DISTINCT FROM action
   OR expected_revision IS DISTINCT FROM selected_revision
   OR expected_reason IS DISTINCT FROM reason
   OR decisions_per_key <> 1;
~~~

Expected: **0 rows**. This catches undecided source keys, extra keys, misrouted actions, wrong reasons/revisions, and events landing in both accepted and quarantine simultaneously. In production, extend across `REJECT`, `HOLD/PENDING/CHECK_ERROR`, and multiple evaluation versions—verifying **one current verdict per snapshot/policy**, rather than flattening multi-run history.

### 9.4. Failing via SQL Assertion and Exit Code

~~~sql
DO $$
DECLARE n BIGINT;
BEGIN
    WITH expected_keys AS (
        SELECT tenant_id, source_system, event_id
        FROM dq_ci_expected
        WHERE expected_action = 'ACCEPT'
    ),
    missing AS (
        SELECT * FROM expected_keys
        EXCEPT
        SELECT tenant_id, source_system, event_id
        FROM dq_ci_accepted
    ),
    extra AS (
        SELECT tenant_id, source_system, event_id
        FROM dq_ci_accepted
        EXCEPT
        SELECT * FROM expected_keys
    )
    SELECT COUNT(*) INTO n FROM (
        SELECT * FROM missing
        UNION ALL SELECT * FROM extra
    ) AS discrepancies;

    IF n > 0 THEN
        RAISE EXCEPTION
            'DQ ACCEPTED_KEYSET_MISMATCH: % differences', n;
    END IF;
END
$$;
~~~

A CI job must invoke `psql` with `ON_ERROR_STOP` and verify the **process exit code**, rather than grepping logs for `"ERROR"`. If the test database cannot be reached, the job must **fail or report CHECK_ERROR**—never skip silently and publish a green artifact.

## 10. PostgreSQL: Control Totals and Limits of Aggregate Equality

~~~sql
WITH expected_totals AS (
    SELECT
        tenant_id, source_system, expected_currency AS currency,
        COUNT(*) AS expected_count,
        COUNT(expected_amount_minor) AS known_amounts,
        SUM(expected_amount_minor::NUMERIC) AS total_minor
    FROM dq_ci_expected
    WHERE expected_action = 'ACCEPT'
    GROUP BY tenant_id, source_system, expected_currency
),
observed_totals AS (
    SELECT
        tenant_id, source_system, currency,
        COUNT(*) AS observed_count,
        COUNT(amount_minor) AS known_amounts,
        SUM(amount_minor::NUMERIC) AS total_minor
    FROM dq_ci_accepted
    GROUP BY tenant_id, source_system, currency
)
SELECT
    COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
    COALESCE(e.source_system, o.source_system) AS source_system,
    COALESCE(e.currency, o.currency) AS currency,
    e.expected_count, o.observed_count,
    e.total_minor AS expected_minor_total,
    o.total_minor AS observed_minor_total,
    CASE
        WHEN e.tenant_id IS NULL THEN 'UNEXPECTED_GROUP'
        WHEN o.tenant_id IS NULL THEN 'MISSING_GROUP'
        WHEN e.known_amounts <> e.expected_count
          OR o.known_amounts <> o.observed_count
             THEN 'UNKNOWN_AMOUNT'
        WHEN e.expected_count <> o.observed_count
             THEN 'COUNT_MISMATCH'
        WHEN e.total_minor IS DISTINCT FROM o.total_minor
             THEN 'AMOUNT_MISMATCH'
        ELSE 'RECONCILED'
    END AS state
FROM expected_totals AS e
FULL OUTER JOIN observed_totals AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.currency IS NOT DISTINCT FROM e.currency;
~~~

Expected: **VND: 3 accepted, 13,000 minor units**; **USD: 1 accepted, 7,200 minor units**. Never sum two currencies into one unitless total. When FX conversion applies, pin the FX snapshot, direction, rounding rule, and effective timestamp.

Matching totals **never guarantee every key is right**. If the bank source vanishes completely, an `expected_totals` computed from **actual outputs** vanishes too—a **circular oracle**. Production requires independent manifests/source ledgers, per-key checks, and an expected-source registry.

## 11. Runtime SQL: Expected-Source Registry to Catch Silent Sources

**Observed source tables alone cannot form the completeness denominator.** If a required source delivers zero rows, any `GROUP BY source_system` over inputs ignores that missing source completely.

### 11.1. Required Source Grid and Manifest States

~~~sql
WITH required_sources(
    tenant_id, source_system, business_date, required
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',TRUE),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09',TRUE)
),
source_manifest(
    tenant_id, source_system, business_date,
    manifest_state, expected_key_count
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
         'COMPLETE',1000::BIGINT),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09',
         'COMPLETE',1000::BIGINT)
),
observed_source_keys(
    tenant_id, source_system, business_date,
    observed_distinct_key_count
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09',
         1000::BIGINT),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09',
         980::BIGINT)
)
SELECT
    r.tenant_id, r.source_system, r.business_date,
    m.manifest_state, m.expected_key_count,
    o.observed_distinct_key_count,
    CASE
        WHEN m.source_system IS NULL THEN 'MISSING_MANIFEST'
        WHEN m.manifest_state <> 'COMPLETE'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN m.expected_key_count IS NULL
          OR m.expected_key_count < 0
            THEN 'INVALID_EXPECTED_COUNT'
        WHEN o.observed_distinct_key_count IS NULL
            THEN CASE
                WHEN m.expected_key_count = 0
                  THEN 'NEEDS_ZERO_CONFIRMATION'
                ELSE 'SOURCE_NOT_OBSERVED'
            END
        WHEN o.observed_distinct_key_count
             < m.expected_key_count
            THEN 'KEYSET_INCOMPLETE'
        WHEN o.observed_distinct_key_count
             > m.expected_key_count
            THEN 'COUNT_EXCEEDS_MANIFEST'
        WHEN m.expected_key_count = 0
            THEN 'COMPLETE_ZERO'
        ELSE 'COUNTS_EQUAL_KEYSET_STILL_REQUIRED'
    END AS preliminary_state
FROM required_sources AS r
LEFT JOIN source_manifest AS m
  ON m.tenant_id = r.tenant_id
 AND m.source_system = r.source_system
 AND m.business_date = r.business_date
LEFT JOIN observed_source_keys AS o
  ON o.tenant_id = r.tenant_id
 AND o.source_system = r.source_system
 AND o.business_date = r.business_date
WHERE r.required = TRUE;
~~~

The bank returns `KEYSET_INCOMPLETE` (`980/1,000`). The gateway returns `COUNTS_EQUAL_KEYSET_STILL_REQUIRED`: **matching counts do not prove matching ID sets**. Compare **exact source keysets** against authoritative manifests or ledgers, not just expected counts. When a source goes silent, `LEFT JOIN` retains the expected row and raises an alert.

### 11.2. Missing vs. Confirmed Zero

If an authoritative manifest reports `COMPLETE` with `expected = 0` and zero observed rows, verify that **the manifest is authoritative and no rows were dropped or unreadable**; `NEEDS_ZERO_CONFIRMATION` can advance to `COMPLETE_ZERO` once evidence holds. If the manifest is absent or `PENDING`, never interpret zero observed rows as complete.

Where source contracts provide only **expected counts** rather than key lists, you establish **count-level coverage**, not exact keyset proof. High-criticality gates should require checksum/keyset manifests and completeness watermarks.

### 11.3. Never Compare Sources Across Mismatched Grains

One payment event may correspond to multiple bank ledger entries (fees, reversals, refunds) or vice versa. Never demand identical receipt counts or raw event IDs unless the source contract explicitly guarantees 1:1 grain. Here `PAYMENT_GATEWAY_A` supplies `event_id` whereas `BANK_SETTLEMENT` supplies `operation_id`; map via `(tenant, operation_type, operation_id, effective_period)` and assert business cardinality.

## 12. Runtime SQL: Six Quality Dimensions by Source, Key, and Time

### 12.1. Validity: Required Fields and Value Domains

~~~sql
SELECT
    tenant_id, source_system, event_id,
    source_revision, amount_minor, currency,
    CASE
        WHEN currency IS NULL
            THEN 'MISSING_CURRENCY'
        WHEN currency NOT IN ('VND','USD')
            THEN 'UNSUPPORTED_CURRENCY'
        WHEN amount_minor IS NULL
            THEN 'MISSING_AMOUNT'
        WHEN operation_type = 'CAPTURE'
          AND amount_minor <= 0
            THEN 'INVALID_CAPTURE_AMOUNT'
        WHEN operation_type = 'REFUND'
          AND amount_minor >= 0
            THEN 'INVALID_REFUND_AMOUNT'
        WHEN operation_type NOT IN ('CAPTURE','REFUND')
            THEN 'UNKNOWN_OPERATION'
        ELSE 'PASS'
    END AS preliminary_state
FROM dq_ci_receipts;
~~~

**Note:** this query inspects **receipts**, so G100 yields two rows and G104 yields two revisions. Never compute `current_event_valid_rate` from receipt PASS/FAIL counts; first resolve current logical events per contract and check key conflicts. `preliminary_state` is only a rule-level observation, **never a release decision**.

### 12.2. Uniqueness and Relational Join Consistency

~~~sql
WITH orders(
    tenant_id, order_id, customer_id,
    business_date
) AS (
    VALUES
        ('A','O1','C1',DATE '2026-12-09'),
        ('A','O2','C2',DATE '2026-12-09'),
        ('B','O3','C1',DATE '2026-12-09')
),
customer_dim(
    tenant_id, customer_id,
    valid_from, valid_to, customer_version
) AS (
    VALUES
        ('A','C1',DATE '2026-01-01',
         DATE '2027-01-01',1),
        ('A','C2',DATE '2026-01-01',
         DATE '2027-01-01',1),
        ('B','C1',DATE '2026-01-01',
         DATE '2027-01-01',1)
),
joined AS (
    SELECT o.tenant_id, o.order_id,
           c.customer_version
    FROM orders AS o
    LEFT JOIN customer_dim AS c
      ON c.tenant_id = o.tenant_id
     AND c.customer_id = o.customer_id
     AND o.business_date >= c.valid_from
     AND o.business_date < c.valid_to
)
SELECT tenant_id, order_id,
       COUNT(*) AS result_rows,
       COUNT(customer_version) AS matched_customer_rows
FROM joined
GROUP BY tenant_id, order_id
HAVING COUNT(*) <> 1
    OR COUNT(customer_version) <> 1;
~~~

Expected: **0 rows**. Dropping `tenant_id` from the `JOIN` lets a tenant B order match both tenant A and tenant B customers, causing **fanout and cross-tenant data leakage**. Overlapping customer SCD intervals let one order match multiple parent versions. When a parent is missing, `LEFT JOIN` keeps the order with `matched_customer_rows = 0`; **output row count = 1 alone never proves referential integrity**.

### 12.3. Accuracy: Reconciling Headers and Child Lines

~~~sql
WITH lines(
    invoice_id, line_id, amount_minor, currency
) AS (
    VALUES
        ('INV1','L1',10000::BIGINT,'VND'),
        ('INV1','L2', 5000::BIGINT,'VND'),
        ('INV2','L1', 7200::BIGINT,'USD')
),
headers(
    invoice_id, header_amount_minor, currency
) AS (
    VALUES
        ('INV1',15000::BIGINT,'VND'),
        ('INV2', 7200::BIGINT,'USD')
),
line_totals AS (
    SELECT invoice_id, currency,
           SUM(amount_minor::NUMERIC) AS total_minor,
           COUNT(*) AS line_count
    FROM lines
    GROUP BY invoice_id, currency
)
SELECT h.invoice_id,
       h.header_amount_minor, l.total_minor,
       h.currency
FROM headers AS h
LEFT JOIN line_totals AS l
  ON l.invoice_id = h.invoice_id
 AND l.currency = h.currency
WHERE l.invoice_id IS NULL
   OR h.header_amount_minor
      IS DISTINCT FROM l.total_minor;
~~~

Expected: 0 rows. Supplement with checks for **unexpected currency groups on child lines** and `line_id` uniqueness; this query catches only missing or mismatched totals on existing header currency pairs. If headers and lines share the **same buggy upstream calculation**, sums will still agree; cross-check against an independent ledger when accuracy is critical.

### 12.4. Timeliness: Business Deadlines vs. Actual Readiness Times

~~~sql
WITH readiness(
    tenant_id, source_system, business_date,
    business_deadline, ready_at,
    measurement_state
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',
         DATE '2026-12-09',
         TIMESTAMPTZ '2026-12-10 08:00:00+07',
         TIMESTAMPTZ '2026-12-10 07:55:00+07',
         'COMPLETE'),
        ('A','BANK_SETTLEMENT',
         DATE '2026-12-09',
         TIMESTAMPTZ '2026-12-10 08:00:00+07',
         NULL::TIMESTAMPTZ,
         'PENDING')
)
SELECT tenant_id, source_system,
       business_date, business_deadline,
       ready_at, measurement_state,
       CASE
           WHEN measurement_state <> 'COMPLETE'
               THEN 'NOT_FINAL'
           WHEN ready_at IS NULL
               THEN 'READY_TIME_UNKNOWN'
           WHEN ready_at > business_deadline
               THEN 'LATE'
           ELSE 'ON_TIME'
       END AS timeliness_state
FROM readiness;
~~~

Gateway is `ON_TIME` while bank is `NOT_FINAL`—never report “bank is on time because zero late records were observed.” If the bank recovers the next day, **current completeness improves**, yet `on_time_at_original_deadline` stays false. Never substitute `event_time` for `ready_at` to flatter SLA dashboards.

### 12.5. Distribution and Anomaly Monitoring

Sudden spikes in `NULL` rate, p95 row width, or distinct key counts merit investigation even when hard gates stay green. Keep in mind:

- A **drift alert** does not automatically prove bad data; inspect cohort mix, seasonality, source versions, and workload changes.
- **Hard security/resource limits** must still block payloads exceeding depth, width, or size caps.
- Statistical comparisons must pin `rule version, sample size, denominator, business calendar`, and source readiness.
- A checker outage dropping confirmed invalid counts to 0 can make dashboards look falsely healthy; always graph `mandatory_coverage` alongside defect rates.

## 13. SQL: Expected-Rule Registry to Catch Missing Mandatory Results

### 13.1. Expected Rules Must Exist Before Execution

~~~sql
WITH expected_rules(
    asset_id, policy_version, rule_id,
    stage, mandatory, allows_not_applicable
) AS (
    VALUES
        ('settlement','DQ-v3','SOURCE_MANIFEST',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','KEYSET',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','PER_KEY_AMOUNT',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','DUPLICATE_CAPTURE',
         'RUNTIME',TRUE,FALSE),
        ('settlement','DQ-v3','OPTIONAL_TAGS',
         'RUNTIME',FALSE,TRUE)
),
observed_results(
    asset_id, policy_version, rule_id, stage,
    measurement_state, outcome
) AS (
    VALUES
        ('settlement','DQ-v3','SOURCE_MANIFEST',
         'RUNTIME','COMPLETE','PASS'),
        ('settlement','DQ-v3','KEYSET',
         'RUNTIME','COMPLETE','FAIL'),
        ('settlement','DQ-v3','PER_KEY_AMOUNT',
         'RUNTIME','CHECK_ERROR','UNKNOWN'),
        ('settlement','DQ-v3','OPTIONAL_TAGS',
         'RUNTIME','COMPLETE','PASS')
)
SELECT e.rule_id,
       COALESCE(o.measurement_state,'MISSING_RESULT')
           AS measurement_state,
       COALESCE(o.outcome,'UNKNOWN') AS outcome,
       CASE
           WHEN o.rule_id IS NULL
               THEN 'MISSING_RESULT'
           WHEN o.measurement_state <> 'COMPLETE'
               THEN 'INCOMPLETE_CHECK'
           WHEN o.outcome = 'PASS'
               THEN 'VERIFIED_PASS'
           WHEN o.outcome = 'NOT_APPLICABLE'
            AND e.allows_not_applicable
               THEN 'VERIFIED_NOT_APPLICABLE'
           ELSE 'NON_PASS'
       END AS gate_rule_state
FROM expected_rules AS e
LEFT JOIN observed_results AS o
  ON o.asset_id = e.asset_id
 AND o.policy_version = e.policy_version
 AND o.rule_id = e.rule_id
 AND o.stage = e.stage
WHERE e.mandatory = TRUE
ORDER BY e.rule_id;
~~~

Output: `SOURCE_MANIFEST=PASS`, `KEYSET=NON_PASS`, `PER_KEY_AMOUNT=INCOMPLETE_CHECK`, `DUPLICATE_CAPTURE=MISSING_RESULT`. Those represent **three independent reasons to block release**. Data cannot be labeled an accuracy failure when its checker never completed; nor can a passing `SOURCE_MANIFEST` excuse missing rules.

### 13.2. Guarding Against Duplicate Execution Results and Orphan Results

Production should enforce a unique key across:

~~~text
(asset_id, tenant_id, business_period,
 source_snapshot_id, output_snapshot_id,
 policy_version, stage, evaluation_id, rule_id,
 rule_instance_id)
~~~

When a rule fans out across multiple `rule_instance_id` paths or columns, declare the **expected instance count**, never letting one passing instance speak for the whole set. Also detect **unexpected rule IDs** from mismatched policies, duplicate emissions, incomplete profiles, and mismatched source/output snapshots. Re-running with a new `evaluation_id` preserves history—never overwrite an earlier `FAIL`.

### 13.3. Short-Circuiting on Early Failure

If keyset comparison halts at the very first missing key, report explicitly:

~~~text
outcome = FAIL
evidence = observed missing key
comparison_complete = false
missing_total = UNKNOWN (at least one)
gate = BLOCKED
~~~

Never report `missing_total = 1` as a final total if scanning stopped early. One evidenced `FAIL` suffices to block promotion; full scanning can run asynchronously during triage to size the blast radius.

## 14. Building a Trustworthy SQL Test Runner in CI

### 14.1. Closing Scripts with Assertions and Exit Codes

Example `psql` check over fixture counts:

~~~sql
DO $$
DECLARE
    receipts BIGINT;
    source_versions BIGINT;
    logical_events BIGINT;
    accepted BIGINT;
    quarantined BIGINT;
BEGIN
    SELECT
        COUNT(*),
        COUNT(DISTINCT (
            tenant_id, source_system,
            event_id, source_revision
        )),
        COUNT(DISTINCT (
            tenant_id, source_system, event_id
        ))
    INTO receipts, source_versions, logical_events
    FROM dq_ci_receipts;

    SELECT COUNT(*) INTO accepted
    FROM dq_ci_accepted;
    SELECT COUNT(*) INTO quarantined
    FROM dq_ci_quarantine;

    IF receipts <> 8
       OR source_versions <> 7
       OR logical_events <> 6
       OR accepted <> 4
       OR quarantined <> 2 THEN
        RAISE EXCEPTION
          'DQ fixture mismatch: receipts %, versions %, events %, accepted %, quarantine %',
          receipts, source_versions, logical_events,
          accepted, quarantined;
    END IF;
END
$$;
~~~

**Note:** this is only a **fixture count smoke check**; it never replaces Sections 9.1, 9.2, 9.3, or the mandatory registry. Never write a single `COUNT(*) > 0` production gate and assume the dataset is clean. Maintain audited SQL test definitions, versions, and expected outputs.

### 14.2. Failure Modes of CI Runners

To eliminate “false-green” jobs:

- Invoke `psql -X -v ON_ERROR_STOP=1` so SQL errors abort the CLI non-zero; `-X` prevents local startup files from altering test behavior.
- Never append `|| true` to mandatory checks in shell steps.
- Unreachable DBs or failed migrations are `CHECK_ERROR/INFRA_FAILURE`, **never PASS**; halt the CI job immediately.
- Use transactions or ephemeral test databases so fixtures cannot leak across tests; `TEMP TABLE`s live only within one session.
- If a test runner reports **0 tests executed**, fail as a **configuration error** rather than reporting “0 failures.”
- Log test/rule/policy/build IDs, duration, error codes, and opaque evidence references—never leak credentials in logs.

### 14.3. Effective Suites Include Deliberate Fault Mutations

~~~sql
-- DELIBERATE mutation: decrease G100 amount and
-- increase G102 amount by the same delta.
-- Aggregate sum remains 13,000, yet per-key must FAIL.
WITH mutated_output AS (
    SELECT tenant_id, source_system, event_id,
        CASE
            WHEN event_id = 'G100' THEN amount_minor - 100
            WHEN event_id = 'G102' THEN amount_minor + 100
            ELSE amount_minor
        END AS amount_minor
    FROM dq_ci_accepted
)
SELECT
    e.event_id, e.expected_amount_minor,
    a.amount_minor AS mutated_amount_minor
FROM dq_ci_expected AS e
JOIN mutated_output AS a
  ON a.tenant_id = e.tenant_id
 AND a.source_system = e.source_system
 AND a.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND e.expected_amount_minor
      IS DISTINCT FROM a.amount_minor;
~~~

Expected: **2 mismatched rows: G100, G102**. Run mutations strictly inside **test-only queries**, never mutating real data. If your test suite fails to catch this mutation, it is checking only aggregate totals rather than per-payment accuracy.

## 15. Java 17+: Policy Engine for Evaluating Quality Gates

A CI or release runner must never treat “no exceptions thrown” or “zero FAIL rows” as `PASS`. It must account for **every expected rule**. The class below implements a **pure decision engine**; booleans `sourceReady` and `permissionApproved` must come from trusted verification, manifest, and governance services—**never trust raw flags inside untrusted payloads**.

### 15.1. Immutable Policy and Verdict Model

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class DataQualityGate {
    private DataQualityGate() {}

    public enum MeasureState {
        COMPLETE, PENDING, CHECK_ERROR
    }

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    public enum GateVerdict {
        READY,
        READY_WITH_WARNINGS,
        BLOCKED_PRIVACY,
        BLOCKED_SOURCE_NOT_READY,
        BLOCKED_CONFIRMED_FAIL,
        BLOCKED_MISSING_RESULT,
        BLOCKED_CHECK_ERROR,
        BLOCKED_PENDING,
        BLOCKED_INVALID_APPLICABILITY
    }

    public record ExpectedRule(
            String ruleId,
            boolean mandatory,
            boolean allowsNotApplicable,
            boolean criticalHardGate) {}

    public record RuleResult(
            String ruleId,
            MeasureState measurementState,
            Outcome outcome,
            boolean applicabilityVerified,
            String evidenceRef) {}

    public record GateReport(
            GateVerdict verdict,
            boolean mayPublish,
            List<String> reasons,
            int mandatoryExpected,
            int mandatoryComplete,
            int optionalWarnings) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    public static GateReport evaluate(
            List<ExpectedRule> policy,
            List<RuleResult> results,
            boolean sourceReadyFromVerifiedManifest,
            boolean permissionApprovedByGovernance) {

        if (policy == null || results == null) {
            throw new IllegalArgumentException(
                    "Missing policy or results");
        }

        Map<String, ExpectedRule> expected = new HashMap<>();
        int mandatoryExpected = 0;
        for (ExpectedRule rule : policy) {
            if (rule == null
                    || !filled(rule.ruleId())
                    || expected.putIfAbsent(
                        rule.ruleId(), rule) != null) {
                throw new IllegalArgumentException(
                    "Duplicate/invalid expected rule");
            }
            if (rule.criticalHardGate()
                    && !rule.mandatory()) {
                throw new IllegalArgumentException(
                    "Critical gate must be mandatory");
            }
            if (rule.mandatory()) {
                mandatoryExpected++;
            }
        }
        if (mandatoryExpected == 0) {
            throw new IllegalArgumentException(
                    "No mandatory expected rules");
        }

        Map<String, RuleResult> actual = new HashMap<>();
        for (RuleResult result : results) {
            if (result == null
                    || !filled(result.ruleId())
                    || !expected.containsKey(result.ruleId())
                    || result.measurementState() == null
                    || result.outcome() == null
                    || actual.putIfAbsent(
                        result.ruleId(), result) != null) {
                throw new IllegalArgumentException(
                    "Unknown/duplicate/invalid result");
            }
            boolean complete =
                    result.measurementState()
                        == MeasureState.COMPLETE;
            if (complete && result.outcome() == Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "COMPLETE with UNKNOWN outcome");
            }
            if (!complete
                    && result.outcome() != Outcome.UNKNOWN) {
                throw new IllegalArgumentException(
                    "Incomplete measurement with final outcome");
            }
        }

        List<String> reasons = new ArrayList<>();
        int mandatoryComplete = 0;
        int optionalWarnings = 0;
        boolean confirmedFail = false;
        boolean missing = false;
        boolean checkError = false;
        boolean pending = false;
        boolean invalidApplicability = false;

        for (ExpectedRule rule : policy) {
            RuleResult result = actual.get(rule.ruleId());
            if (result == null) {
                reasons.add(rule.ruleId() + ":MISSING_RESULT");
                if (rule.mandatory()) {
                    missing = true;
                } else {
                    optionalWarnings++;
                }
                continue;
            }

            switch (result.measurementState()) {
                case PENDING -> {
                    reasons.add(rule.ruleId() + ":PENDING");
                    if (rule.mandatory()) {
                        pending = true;
                    } else {
                        optionalWarnings++;
                    }
                    continue;
                }
                case CHECK_ERROR -> {
                    reasons.add(rule.ruleId() + ":CHECK_ERROR");
                    if (rule.mandatory()) {
                        checkError = true;
                    } else {
                        optionalWarnings++;
                    }
                    continue;
                }
                case COMPLETE -> {
                    // Continue handling outcome below.
                }
            }

            if (rule.mandatory()) {
                mandatoryComplete++;
            }

            switch (result.outcome()) {
                case PASS -> {
                    // No finding emitted.
                }
                case FAIL -> {
                    reasons.add(rule.ruleId() + ":CONFIRMED_FAIL");
                    if (rule.mandatory() || rule.criticalHardGate()) {
                        confirmedFail = true;
                    } else {
                        optionalWarnings++;
                    }
                }
                case NOT_APPLICABLE -> {
                    if (!rule.allowsNotApplicable()
                            || !result.applicabilityVerified()) {
                        reasons.add(
                            rule.ruleId() + ":INVALID_NA");
                        if (rule.mandatory()) {
                            invalidApplicability = true;
                        } else {
                            optionalWarnings++;
                        }
                    }
                }
                case UNKNOWN -> throw new IllegalStateException(
                    "Validated UNKNOWN should not reach here");
            }
        }

        if (!sourceReadyFromVerifiedManifest) {
            reasons.add("SOURCE_MANIFEST_NOT_READY");
        }
        if (!permissionApprovedByGovernance) {
            reasons.add("GOVERNANCE_PERMISSION_NOT_APPROVED");
        }

        Collections.sort(reasons);
        GateVerdict verdict;
        if (!permissionApprovedByGovernance) {
            verdict = GateVerdict.BLOCKED_PRIVACY;
        } else if (!sourceReadyFromVerifiedManifest) {
            verdict = GateVerdict.BLOCKED_SOURCE_NOT_READY;
        } else if (confirmedFail) {
            verdict = GateVerdict.BLOCKED_CONFIRMED_FAIL;
        } else if (invalidApplicability) {
            verdict = GateVerdict.BLOCKED_INVALID_APPLICABILITY;
        } else if (missing) {
            verdict = GateVerdict.BLOCKED_MISSING_RESULT;
        } else if (checkError) {
            verdict = GateVerdict.BLOCKED_CHECK_ERROR;
        } else if (pending) {
            verdict = GateVerdict.BLOCKED_PENDING;
        } else if (optionalWarnings > 0) {
            verdict = GateVerdict.READY_WITH_WARNINGS;
        } else {
            verdict = GateVerdict.READY;
        }

        boolean publishable =
                verdict == GateVerdict.READY
                || verdict == GateVerdict.READY_WITH_WARNINGS;
        return new GateReport(
                verdict, publishable,
                List.copyOf(reasons),
                mandatoryExpected, mandatoryComplete,
                optionalWarnings);
    }
}
~~~

### 15.2. Engine Properties

1. **No silent “no missing rule → PASS”:** an expected registry is mandatory; zero mandatory rules fails policy validation.
2. **Duplicate results fail loudly:** two results sharing one `ruleId` without distinct instance keys throw a configuration conflict instead of picking the last entry.
3. **Compatible measurement state and outcome:** `CHECK_ERROR` requires `UNKNOWN`; `COMPLETE/UNKNOWN` is illegal.
4. **Confirmed rule FAIL** stays distinct from `CHECK_ERROR` or `PENDING`.
5. **NOT_APPLICABLE** holds only when the rule allows it and applicability was verified.
6. **Optional FAIL** may yield `READY_WITH_WARNINGS` under policy; never for critical mandatory rules.
7. **Source and permission** act as independent gates: even 100% passing DQ rules cannot publish when source manifests are incomplete or records are suppressed.
8. **Deterministic reasons:** sorted lists keep tests and logs independent of hash iteration order.
9. **Zero raw PII:** reason strings hold rule IDs/codes only, with `evidenceRef` protected at the integration layer.
10. **Does not execute publication:** returns a verdict only; callers still enforce version scoping, idempotent promotion, authorization, and audit logs.

**Intentional limitation:** this model keeps one result per `ruleId`. For `items[*]` or per-tenant/per-partition expansions, add `ruleInstanceId` and an expected instance count/registry rather than letting one passing instance imply full PASS. Likewise, the engine trusts the governance booleans passed by verified upstream services rather than inspecting manifests itself.

### 15.3. Dependency-Free Java Test Execution Demo

~~~java
import java.util.List;

public final class DataQualityGateDemo {
    private DataQualityGateDemo() {}

    private static void require(
            boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        var policy = List.of(
            new DataQualityGate.ExpectedRule(
                "SOURCE_MANIFEST",true,false,true),
            new DataQualityGate.ExpectedRule(
                "KEYSET",true,false,true),
            new DataQualityGate.ExpectedRule(
                "PER_KEY_AMOUNT",true,false,true),
            new DataQualityGate.ExpectedRule(
                "DUPLICATE_CAPTURE",true,false,true),
            new DataQualityGate.ExpectedRule(
                "OPTIONAL_TAGS",false,true,false)
        );

        var results = List.of(
            new DataQualityGate.RuleResult(
                "SOURCE_MANIFEST",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,
                true,"secure-ref:manifest"),
            new DataQualityGate.RuleResult(
                "KEYSET",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.FAIL,
                true,"secure-ref:keyset-diff"),
            new DataQualityGate.RuleResult(
                "PER_KEY_AMOUNT",
                DataQualityGate.MeasureState.CHECK_ERROR,
                DataQualityGate.Outcome.UNKNOWN,
                false,"secure-ref:checker-outage"),
            new DataQualityGate.RuleResult(
                "OPTIONAL_TAGS",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,
                true,"secure-ref:tag-summary")
        );

        var blocked = DataQualityGate.evaluate(
                policy, results, true, true);
        require(!blocked.mayPublish(),
                "Snapshot with missing/failed rules published");
        require(blocked.verdict()
                == DataQualityGate.GateVerdict
                   .BLOCKED_CONFIRMED_FAIL,
                "Confirmed FAIL must block");
        require(blocked.reasons().contains(
                "DUPLICATE_CAPTURE:MISSING_RESULT"),
                "Missing rule was ignored");
        require(blocked.reasons().contains(
                "PER_KEY_AMOUNT:CHECK_ERROR"),
                "Checker outage was hidden");
        require(blocked.mandatoryExpected() == 4,
                "Wrong expected mandatory count");

        var good = List.of(
            new DataQualityGate.RuleResult(
                "SOURCE_MANIFEST",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "KEYSET",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "PER_KEY_AMOUNT",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "DUPLICATE_CAPTURE",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref"),
            new DataQualityGate.RuleResult(
                "OPTIONAL_TAGS",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,true,"ref")
        );

        var noPermission = DataQualityGate.evaluate(
                policy, good, true, false);
        require(!noPermission.mayPublish(),
                "Governance denial was ignored");
        require(noPermission.verdict()
                == DataQualityGate.GateVerdict.BLOCKED_PRIVACY,
                "Wrong privacy gate verdict");

        var ready = DataQualityGate.evaluate(
                policy, good, true, true);
        require(ready.mayPublish(),
                "Fully verified fixture should be ready");

        System.out.println(
                "DQ fixture and policy gate checks PASS");
    }
}
~~~

This illustrates calling two package-local classes directly. In real projects, configure JUnit/TestNG with your build tool, failing builds if **0 tests are discovered** so typos or runner misconfigurations never go unnoticed. This code illustrates logic only and **was not compiled/executed on a learner workstation** while authoring this lesson.

## 16. Java 17+: Property-Based, Metamorphic, and Unmeasurable Cases

### 16.1. Invariance Under Exact Retries

Receiving `G100/rev1` again as receipt `r9` must not increase current payment rows. Anchor oracles on the **business projection**, never raw receipt counts:

~~~text
Base input:
  receipts = 8
  current logical events = 6
  accepted = 4
  quarantine = 2

Mutated input:
  add exact retry receipt r9 of G100/rev1

Expected:
  receipts = 9
  current logical events = 6
  accepted = 4
  quarantine = 2
  financial effects = unchanged
~~~

A property-based generator needs valid source keys/revisions/fingerprints, deterministic seeds, and **shrinking** to minimize counterexamples on failure. Never rely on Java `HashMap` iteration order for business ordering unless the contract ignores order.

### 16.2. Avoid Circular Oracles

Broken test pattern:

~~~java
// COUNTEREXAMPLE: expected and actual derive from the same function.
var actual = transform(input);
var expected = transform(input);
if (!actual.equals(expected)) {
    throw new AssertionError("Impossible comparison");
}
~~~

Both sides share **the exact same bugs**, rendering the assertion useless. Use business-verified golden input/output fixtures or independent reference calculations; metamorphic tests supplement but never replace true source reconciliation.

### 16.3. Propagating Java Test Failures to Process Exit Codes

~~~java
public final class RequireNoDqFailures {
    private RequireNoDqFailures() {}

    public static void requirePublishable(
            DataQualityGate.GateReport report) {
        if (report == null || !report.mayPublish()) {
            throw new IllegalStateException(
                    "DQ_RELEASE_BLOCKED:"
                    + (report == null
                       ? "NO_RESULT"
                       : report.verdict().name()));
        }
    }
}
~~~

In CI tests, test runners must convert failed assertions/exceptions into **non-zero exit codes**. Never catch exceptions, print a line with `System.out.println`, and return 0. Conversely, in production runtime consumers (like Kafka consumers), **never call `System.exit` on every DQ FAIL**; emit typed gate verdicts, persist durable evidence, hold promotion, and route to quarantine per protocol.

### 16.4. Why `CHECK_ERROR` Must Never Retry Infinitely

- Every checker needs **timeouts, bounded retries, backoff, and circuit breakers**.
- Once the retry budget expires, stay in `CHECK_ERROR` and escalate to an owner—never default to `PASS`.
- Checker outages do not inflate confirmed defect rates, yet **they lower mandatory verification coverage**.
- Upon recovery, create a fresh `evaluation_id` while retaining the historical `CHECK_ERROR` record—never overwrite audit trails.
- If a checker reads an authoritative source, pin the **reference snapshot**; retrying after a reference update may require re-evaluating the entire context.

## 17. Illustrative GitHub Actions Workflow for PR/CI

This example assumes your repository already contains a `pom.xml` running Java tests and a SQL test script added by your team such as `src/test/sql/dq-fixture.sql`. **This lesson does not create those files**; adjust paths to match your project. Action tags, image digests, and token permissions must follow your organization's supply-chain policies (production workflows typically pin full commit SHAs rather than major version tags).

### 17.1. CI Template with a PostgreSQL Service Container

~~~yaml
name: data-quality-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  java-unit:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Compile and run Java tests
        run: mvn -B --no-transfer-progress verify

  postgres-dq-integration:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: dq_ci
          POSTGRES_USER: dq_ci
          POSTGRES_PASSWORD: test-only-ephemeral
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U dq_ci -d dq_ci"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    steps:
      - uses: actions/checkout@v4
      - name: Install PostgreSQL client
        run: |
          sudo apt-get update
          sudo apt-get install -y postgresql-client
      - name: Run SQL fixture and assertions
        env:
          PGHOST: 127.0.0.1
          PGPORT: '5432'
          PGDATABASE: dq_ci
          PGUSER: dq_ci
          PGPASSWORD: test-only-ephemeral
        run: |
          psql -X -v ON_ERROR_STOP=1 \
            --single-transaction \
            -f src/test/sql/dq-fixture.sql

  ci-quality-gate:
    needs: [java-unit, postgres-dq-integration]
    if: ${{ always() }}
    runs-on: ubuntu-latest
    steps:
      - name: Fail when a mandatory job failed or skipped
        env:
          JAVA_RESULT: ${{ needs.java-unit.result }}
          SQL_RESULT: ${{ needs.postgres-dq-integration.result }}
        run: |
          test "$JAVA_RESULT" = success
          test "$SQL_RESULT" = success
~~~

**Conditions for this template to actually provide value:**

1. `mvn verify` must configure a **JUnit/TestNG runner** that detects failures and **fails when 0 tests run**; real test classes must exist beyond an uninvoked `main`.
2. `dq-fixture.sql` must run **fixture setup, the transformation under test, and SQL assertions**; merely inserting matching expected and actual tables never verifies real logic.
3. `PGPASSWORD` here is **solely an ephemeral password for an isolated CI PostgreSQL container**; never use static credentials like this for production DBs.
4. `psql -v ON_ERROR_STOP=1` catches SQL statement failures; assertions must use `RAISE EXCEPTION` on violations rather than bare `SELECT`s.
5. Isolate CI runners from production networks and secrets; never grant forked PRs read access to live PII.
6. `ci-quality-gate` requires **explicit `success` from every mandatory job**, catching skipped or cancelled jobs too; enforce via branch protection.
7. Timeouts/outages fail the job; in DQ semantics, classify them as `CHECK_ERROR/INCOMPLETE`, never “zero defects.”
8. Production CI adds dependency/supply-chain scanning, signed artifacts, cache integrity, and least-privilege IAM per org standards.

**The template above is CI-only.** It does not publish production data and must never treat `push main` as auto-publishing runtime snapshots lacking runtime DQ verification.

### 17.2. Translating to GitLab / Jenkins / Azure DevOps

Equivalent architecture:

~~~text
stages:
  compile_unit
  schema_contract
  sql_integration
  security_policy
  immutable_build
  staging_shadow
  runtime_snapshot_dq
  governed_release
  postpublish_monitor

must_have:
  mandatory job failure propagates to pipeline failure
  skipped mandatory job is not a PASS
  expected rule manifest is versioned
  release job consumes only signed DQ attestation
  release authorization and environment permissions enforced
~~~

Regardless of platform: **every release gate must prove tests actually ran with sufficient scope on the exact artifact, snapshot, and policy—with zero bypasses**.

### 17.3. JUnit 5 Makes `mvn verify` Catch Gate Regressions

The `main` method in Section 15.3 **is not executed automatically by JUnit** unless tests are annotated and wired into the build. Below is a `DataQualityGateTest.java` template following standard Maven Surefire conventions:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

public final class DataQualityGateTest {
    private static final DataQualityGate.ExpectedRule
            MANDATORY_KEYSET =
                new DataQualityGate.ExpectedRule(
                    "KEYSET",true,false,true);

    @Test
    void missingMandatoryRuleMustBlock() {
        var report = DataQualityGate.evaluate(
                List.of(MANDATORY_KEYSET),
                List.of(), true, true);
        assertFalse(report.mayPublish());
        assertEquals(
                DataQualityGate.GateVerdict
                    .BLOCKED_MISSING_RESULT,
                report.verdict());
        assertTrue(report.reasons().contains(
                "KEYSET:MISSING_RESULT"));
    }

    @Test
    void checkErrorMustNotBecomePass() {
        var report = DataQualityGate.evaluate(
                List.of(MANDATORY_KEYSET),
                List.of(new DataQualityGate.RuleResult(
                    "KEYSET",
                    DataQualityGate.MeasureState.CHECK_ERROR,
                    DataQualityGate.Outcome.UNKNOWN,
                    false, "secure-ref:checker-outage")),
                true, true);
        assertFalse(report.mayPublish());
        assertEquals(
                DataQualityGate.GateVerdict
                    .BLOCKED_CHECK_ERROR,
                report.verdict());
    }

    @Test
    void allPassStillNeedsPrivacyPermission() {
        var report = DataQualityGate.evaluate(
                List.of(MANDATORY_KEYSET),
                List.of(new DataQualityGate.RuleResult(
                    "KEYSET",
                    DataQualityGate.MeasureState.COMPLETE,
                    DataQualityGate.Outcome.PASS,
                    true, "secure-ref:verified-keys")),
                true, false);
        assertFalse(report.mayPublish());
        assertEquals(
                DataQualityGate.GateVerdict.BLOCKED_PRIVACY,
                report.verdict());
    }

    @Test
    void duplicateResultsAreInvalidConfiguration() {
        var pass = new DataQualityGate.RuleResult(
                "KEYSET",
                DataQualityGate.MeasureState.COMPLETE,
                DataQualityGate.Outcome.PASS,
                true,"secure-ref:keys");
        assertThrows(IllegalArgumentException.class, () ->
                DataQualityGate.evaluate(
                    List.of(MANDATORY_KEYSET),
                    List.of(pass, pass), true, true));
    }
}
~~~

Place `DataQualityGate` and `DataQualityGateTest` in compatible packages. Configure `pom.xml` with **JUnit Jupiter and a compatible Maven Surefire plugin**; illustrative plugin snippet:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.2.5</version>
  <configuration>
    <failIfNoTests>true</failIfNoTests>
  </configuration>
</plugin>
~~~

**Add JUnit Jupiter test dependencies** and lock dependency versions appropriately; this plugin version is illustrative, not a claim about the latest release. In multi-module Maven builds, verify test names, include filters, and module execution—never assume `mvn verify` runs tests merely because test files exist. Assert `testsRun > 0` and verify mandatory suites appear in CI reports. This snippet **will not compile or run out of the box** without configuring dependencies.

## 18. CD Must Never Rely on Stale “Quality Green” Signals

### 18.1. Immutable Artifacts Bound to Versioned Evidence

A dataset release must bind together:

~~~text
code_commit_sha
build_artifact_digest
container_image_digest
schema_version
transformation_version
rule_registry_digest / policy_version
source_manifest_id / input_snapshot_id
reference_snapshot_id
output_snapshot_id
evaluation_id / verification_as_of
test_suite_digest / completed_mandatory_rule_count
governance_authorization_id
dataset_release_id / published_at
~~~

**Never** deploy Build B under test evidence from Build A. Equally, never promote `output_snapshot=S2` using DQ attestation from `S1` merely because they share a table name and business date. Quality attestations must pin the **exact code artifact, data snapshots, policy, source/reference scopes, and evaluation window**.

### 18.2. Per-Environment Promotion Gates

| Milestone | Mandatory controls | On failure |
| --- | --- | --- |
| PR | Build, unit tests, policy lint, schema/SQL fixtures. | Block merge. |
| Main merge/build | Artifact digest, dependency/security provenance. | Refuse release candidate. |
| Dev/staging deploy | Migrations, compatibility, pipeline health. | Do not enter canary. |
| Shadow run | Compare expected business projections, keysets/amounts, fanout checks. | Block promotion. |
| Runtime data DQ | Source manifests, mandatory evaluations, hard gates. | Hold candidate in staging. |
| Governance approval | Permissions/privacy, change approvals, critical-incident check. | Block publication. |
| Atomic data publish | Advance `active_snapshot` pointer via preconditions. | Keep last-known-good pointer. |
| Post-publish | Monitors, lineage, SLAs, late corrections/retractions. | Incident / rollback / restatement. |

### 18.3. Atomic Publishing via Versioned Pointer

Instead of mutating serving tables in place while consumers read them:

1. Materialize outputs into an **immutable candidate snapshot** keyed by `candidate_id`.
2. Pin source manifests and reference versions; complete all mandatory rules.
3. Persist a **release attestation** recording full evidence and approvals (not just an arbitrary job status string).
4. Execute a conditional DB transaction / CAS updating `active_snapshot_id` from previous to candidate.
5. If CAS fails because another release superseded first, **re-verify or retry safely**; never overwrite newer active pointers with older candidates.

In PostgreSQL (illustrative DDL; production requires dedicated migrations and scoped roles):

~~~sql
CREATE TABLE IF NOT EXISTS dq_active_snapshots (
    asset_id TEXT PRIMARY KEY,
    active_snapshot_id TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

-- Called only by an authorized release service after
-- independently verifying the candidate attestation.
BEGIN;

UPDATE dq_active_snapshots
SET active_snapshot_id = 'candidate-S2',
    updated_at = clock_timestamp()
WHERE asset_id = 'settlement_daily'
  AND active_snapshot_id = 'last-good-S1';

-- Caller MUST verify affected row count = 1;
-- if 0, ROLLBACK and recheck—never assume publish succeeded.
COMMIT;
~~~

**This CAS snippet is an illustrative primitive, not a complete release procedure.** SQL alone cannot verify signed attestations, snapshot freshness, or governance permissions; the calling service must verify those inside a secured protocol with version fencing and strict affected-row assertions. Beyond PostgreSQL, object stores and table formats have their own atomic commit mechanisms—never promise cross-system atomicity without an explicit protocol.

### 18.4. A Quality Attestation Cannot Self-Sign

Example verification record:

~~~json
{
  "assetId": "settlement_daily",
  "candidateSnapshotId": "candidate-S2",
  "artifactDigest": "sha256:example-build-digest",
  "policyVersion": "DQ-v3",
  "sourceManifestIds": [
    "gateway-manifest-09",
    "bank-manifest-09"
  ],
  "mandatoryExpected": 8,
  "mandatoryComplete": 8,
  "mandatoryPassed": 8,
  "hardGateFailures": 0,
  "sourceReady": true,
  "permissionApproved": true,
  "verifiedAt": "2026-12-10T03:00:00Z",
  "evidenceRef": "secure-ref:dq/verification/S2"
}
~~~

**Illustrative assumption:** boolean `true` flags carry trust only when generated by a **trusted verifier service** authenticating each input, signing identity, freshness, and replay protection. Never let a static JSON file committed in a repository or an unapproved `pull_request` authorize production release.

### 18.5. Why Not Simply “Copy a `green.json` File” to Production?

Risks include:

- **TOCTOU:** sources, references, or snapshots changed between verification and promotion.
- **Stale policy:** verification used `DQ-v2` while release enforces `DQ-v3`.
- **Wrong artifact:** mutable tag `latest` shifted to another build.
- **Skipped rules:** `mandatoryExpected` was lowered without governance approval.
- **Spoofed attestation:** an unprivileged job wrote `status=PASS` without checking data.
- **Cross-tenant scope mismatch:** tested on tenant A, promoted onto tenant B.
- **Privilege bypass:** developers or CI tokens can mutate `active_snapshot_id` directly.

Mitigation: **immutable digests, verified evaluation manifests, controlled release identities, read-only verification inputs, scoped IAM, and atomic promotion**. Any policy exception needs scoped approval, expiry, and audit logs—never overwrite historical evidence.

## 19. Schema Migrations and Data Contracts in CD

### 19.1. A Passing DDL Migration Does Not Guarantee Consumer Safety

Consider a schema migration:

~~~text
BEFORE:
  payments.amount_minor BIGINT NOT NULL
  payments.currency CHAR(3) NOT NULL

AFTER:
  payments.amount_decimal NUMERIC(18,2)
  payments.currency nullable
~~~

DDL execution may succeed, yet legacy consumers reading `amount_minor` break, and a new validator checking only `amount_decimal IS NOT NULL` misses unit-conversion bugs. Validate **contract compatibility and semantic migration** independently.

Minimum migration checks:

- **Backward compatibility:** can new code read legacy rows?
- **Forward compatibility:** can legacy readers tolerate new schemas during rolling rollouts?
- **Nullability/domain:** did a column become nullable contrary to business contracts?
- **Semantics:** moving from minor units to major decimals **changes units**, even while remaining numeric.
- **Keys:** did business IDs, tenant/source namespaces, or revision semantics change?
- **Temporal correctness:** did event-time, business-date, or timezone conversions shift?
- **Reference snapshots:** did currency, status, or category mappings bump versions?
- **Lineage & downstream contracts:** which views, APIs, dashboards, and models break?

### 19.2. Expand–Migrate–Contract Pattern

For rolling deployments:

1. **Expand:** add new compatible columns/tables/fields while keeping existing fields intact.
2. **Controlled dual-read/dual-write** if needed; avoid assuming two uncoordinated writers remain atomic without a protocol.
3. **Versioned backfill** bound to source snapshots, checking missing/extra keys, volume migrated, and per-key equivalence.
4. **Shadow comparison:** new and old consumers on the same scope match business outputs or show explicitly approved diffs.
5. **Canary:** inspect metrics and performance before widening rollout.
6. **Contract:** drop old fields only after every consumer upgrades and retention rules allow it.

Never treat `SELECT COUNT(*)` parity between old and new tables as sufficient: an off-by-100x monetary unit bug still preserves row count.

### 19.3. Checking Unit Conversions: Minor Units vs. Decimals

Suppose a VND source feeds `amount_minor` and targets `amount_decimal` under a new contract. Dividing by `100` works only if source “minor units” actually mean `1/100 VND`—which **varies across currencies and payment processors**. Derive scale strictly from the approved **currency exponent and source contract**, never hardcoding `/100` across VND and USD.

Verification check:

~~~text
source_key = A/PAYMENT_GATEWAY_A/G100
source_amount_minor = 10000
source_currency = VND
source_minor_unit_policy = currency-source-contract-v3
target_amount = convert(source, versioned-unit-policy)

assert target_amount == independent_expected_amount
assert target_currency == VND
assert target_units and rounding mode match policy
~~~

Valid SQL `CAST` or `ROUND` syntax does not prove financial accuracy. Wrong units must **FAIL/QUARANTINE**—never hide them behind wide numerical tolerances.

### 19.4. What Database Constraints Do and Do Not Protect

Constraints like `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` block many transactional faults, yet they cannot guarantee:

- Upstream sources delivered **every expected row**.
- Which external business revision is currently authoritative.
- That a matching customer FK is also **valid-time accurate** at transaction time.
- Tenant isolation if a `UNIQUE (event_id)` key omits `tenant_id`.
- Detection of valid rows silently filtered/dropped before insertion.

Therefore combine **database constraints + key/value reconciliation + source manifests + release gates**.

## 20. Shadow Runs, Canaries, and Safe Rollouts

### 20.1. Shadow-Running Two Versions on Identical Scope

Suppose `transform-v1` serves production while `transform-v2` runs in shadow:

~~~text
input_snapshot = S1
reference_snapshot = R1
policy_version = DQ-v3

active_v1 = T_v1(S1, R1)
shadow_v2 = T_v2(S1, R1)

compare:
  logical event keyset
  selected revisions
  per-key values and currency
  accepted/quarantine decision partition
  aggregate totals by business period
  timeliness as-of
  performance/resource metrics
~~~

When `v2` intentionally alters behavior (e.g., catching newly enforced faults), expected diffs must be documented and approved rather than demanding bitwise equality. Always compare against an **independent oracle** so shared bugs across `v1` and `v2` do not go unnoticed.

### 20.2. Cohort/Tenant/Source Canaries

A cautious rollout progresses across approved low-risk slices:

| Stage | Illustrative scope | Gate before expanding |
| --- | --- | --- |
| Shadow | No publication, pinned snapshot. | Keysets, amounts, quarantine diffs, performance. |
| Canary 1 | 1% eligible low-risk sources. | Mandatory coverage, zero critical faults, service health. |
| Canary 2 | 10% eligible sources. | Per-group reconciliation, zero hotspots/backpressure. |
| Wider rollout | 50% scope. | DQ/performance/late-event gates, incident-free window. |
| Full release | Approved target scope. | All gating checks plus governance sign-off. |

**Percentages 1/10/50 are strictly illustrative.** Never treat a 1% canary `PASS` as proof that untested cohorts are clean; evaluate gates as each tenant, source, and asset enters scope. In financial flows, prevent v1 and v2 from firing duplicate external side effects simultaneously.

### 20.3. Shadow Runs Must Never Invoke Live External Business APIs

When pipelines trigger payment captures, refunds, or emails:

- Point shadow outputs to a **stub/no-op sink** or isolated test namespace.
- Never share production provider idempotency tokens in ways that mutate live provider state.
- Reconcile against the **effect ledger** after real canaries rather than inferring effects from read-only tables.
- If a provider times out mid-effect, record `UNKNOWN_EFFECT` and reconcile—**never mint a fresh token** just to “retry.”
- Require explicit reviewer/owner approval before enabling live-effect canaries.

### 20.4. Simultaneous Changes Cause Misattributed Regressions

If `v2` code runs on input snapshot `S2` while `v1` ran on `S1`, diffs may stem from **new data**, not code. If policy changed from `DQ-v2` to `DQ-v3` at the same time, invalid rates shift due to thresholds.

Isolate factors one by one:

~~~text
code effect:
  compare T_v1(S1, P1) vs T_v2(S1, P1)

source/data effect:
  compare T_v2(S1, P1) vs T_v2(S2, P1)

policy effect:
  compare T_v2(S2, P1) vs T_v2(S2, P2)
~~~

Never blame a single delta on a “code deploy regression” when three dimensions changed simultaneously.

### 20.5. Canary Gates Must Verify Measurement Coverage

If a validator crash drops confirmed invalid records from 100 to 0, naïve dashboards turn falsely green. Every canary view should expose:

~~~text
expected_rules
completed_rule_evaluations
check_errors / missing_results / pending
observed_invalid_events
eligible_current_events
source_manifest_coverage
critical_incidents
data_usable_by_deadline
~~~

**Never expand rollout while mandatory verification coverage is incomplete**, even if reported defect rates look near zero.

## 21. Rollback, Forward-Fix, and Restatement

### 21.1. At Least Three Distinct Things Can Be “Rolled Back”

| Rollback type | What changes | Caveats |
| --- | --- | --- |
| **Code rollback** | Revert application build. | Legacy code may reject newer schemas or data. |
| **Data snapshot rollback** | Point `active_snapshot` back to last-known-good dataset. | Cannot undo external side effects already dispatched. |
| **Business correction / restatement** | Publish a new snapshot amending historical figures. | Must preserve as-of provenance and original deadline history. |

Never rely on `DELETE FROM curated WHERE bad` as an automated band-aid: it strips serving rows without traceability and fakes cleaner defect metrics.

### 21.2. When a Checker Fails While Code Is Healthy

Consider a ledger checker returning `CHECK_ERROR`:

~~~text
CI build           = PASS
deployed service   = HEALTHY
staging snapshot   = READY_FOR_CHECKS
ledger validation  = CHECK_ERROR
publish gate       = HOLD
active snapshot    = previous known-good
runbook            = retry bounded, alert owner
~~~

**Code rollback is usually unnecessary.** Reverting the application will not fix an upstream ledger outage and can even introduce schema mismatches. Recover the checker, pin source/reference versions, re-validate the candidate snapshot, and promote only once all gates pass.

### 21.3. When New Code Causes Widespread Corruption

Suppose `transform-v2` drops the tenant join key and creates massive fanout:

1. **Halt promotion and freeze the candidate snapshot** for forensics.
2. Check whether consumers read the candidate; if unpublished, follow retention policy only after preserving evidence.
3. If already published, **freeze publication**, declare an incident, and size the blast radius.
4. Roll the active pointer back to last-known-good or emit a **corrected `v3`**, per downstream compatibility.
5. Re-run **keyset, duplicate, per-key total, referential, and privacy suites** on the fixed build.
6. Remember snapshot rollbacks do not reverse sent emails or payment captures—reconcile with business ledgers and providers.
7. Document incident ID, affected snapshots, time windows, owners, change diffs, approvals, and timeline.

### 21.4. Backfilling Does Not Erase Historical Timeliness Breaches

Suppose a bank feed completes at `10:00` for an `08:00` deadline:

~~~text
business_deadline       = 2026-12-10T08:00+07:00
ready_at_original       = UNKNOWN/NOT_READY
backfill_ready_at       = 2026-12-10T10:00+07:00
current_keyset_complete = true after backfill
on_time_at_deadline     = false
~~~

**Current completeness** hits 100%, while **timeliness at original deadline** remains `FAIL`. Data products should expose both “now complete” and “delivered late,” never falsifying `ready_at` to mask SLA misses.

### 21.5. Migration Rollbacks Must Be Rehearsed

Schema changes are not trivially reversible once columns truncate data, writers populate new tables, or CDC replication slots advance. Before merge, verify:

- Forward migration on both legacy and new fixtures.
- Rollback feasibility (or a documented **forward-fix plan** when destructive).
- Backward/forward read compatibility.
- Version/state fencing during rolling upgrades.
- Recovery time objectives, replay windows, retention, and IAM.
- Zero lost or duplicated business operations across recovery.

## 22. Streaming vs. Batch Quality Gates

### 22.1. Batch: Close Scope, Then Reconcile

Batches carry `business_date`, file manifests, expected sources, deadlines, and snapshots. Final gates run after:

~~~text
all mandatory source manifests COMPLETE
all expected files/shards accounted for
checksum/record counts verified
transform output candidate materialized
all required DQ rules evaluated
quarantine/reject/hold accounted for
atomic release authorization approved
~~~

Never assume zero volume solely because a landing folder is currently empty. Until a manifest arrives, state stays **PENDING/MISSING_MANIFEST**, never `COMPLETE_ZERO`.

### 22.2. Streaming: Watermarks and Window Finality

Streaming DQ tracks:

~~~text
event_time vs processing_time
watermark / allowed lateness
source partition offsets / checkpoints
event identity/revision vs physical broker coordinates
late parent/reference joins
window finality / restatement policy
expected source heartbeats
~~~

A 10-minute window still within allowed lateness may be `PENDING` missing parents rather than broken. Even if a watermark advances while a source manifest remains incomplete, verify against the **source contract** before concluding orphan/late failures. Consumer `lag=0` or committed Kafka offsets **never prove business completeness**.

### 22.3. “Exactly Once” Must State Its Exact Boundary

Kafka transactions provide atomic writes across **Kafka output topics and consumer offsets** inside properly configured Kafka boundaries. They do **not automatically cover**:

- PostgreSQL or quarantine case databases.
- Object storage.
- Third-party payment providers.
- Email, webhook, or CRM side effects.

For databases, rely on inbox/outbox tables, unique constraints, durable receipt logs, idempotent consumers, and reconciliation. For external business effects, rely on **stable operation IDs** and provider idempotency/reconciliation. CI chaos tests must inject crashes **after DB commit before offset commit** and **after outbox publish before ACK**—not just clean runs.

### 22.4. Event Times Depend on Business Calendars

Reporting cutoffs and `business_date` may follow `Asia/Ho_Chi_Minh`, requiring deterministic conversion of UTC streams per approved rules/calendars. Holidays, weekends, shifts, and bank cutoffs change normal arrival schedules.

**Never impose a single “24h = late” threshold on every feed.** Event time, publication time, and source readiness carry distinct meanings; historical snapshots preserve original deadline-as-of facts even when late corrections arrive.

## 23. Security, Privacy, and Access Governance in CI/CD

### 23.1. CI Trust Boundaries

Forked PRs or untrusted contributors can edit CI test scripts. If a PR workflow injects production credentials, modified scripts can exfiltrate live data or corrupt state.

Guardrails:

- Run PR suites exclusively on **synthetic/anonymized fixtures** inside isolated runners.
- Enforce minimal workflow permissions; never expose production DB or service secrets to untrusted PRs.
- Protect deployments behind protected environments, manual approvers, and short-lived credentials (OIDC where supported).
- Never allow a PR-triggered workflow to promote production datasets with elevated privileges.
- Enforce branch protection barring mandatory-check bypasses; audit all exceptions.
- Pin dependencies, CI actions, and container digests under organizational supply-chain security policy.

### 23.2. Protecting Evidence and Quarantined Records

Quarantined payloads often contain **higher concentrations of PII/secrets than clean tables** because they bypassed sanitization rules. Store only safe metadata in CI artifacts:

~~~text
test_case_id / rule_version / outcome
expected/observed counts with unit/scope
safe reason codes
opaque evidence reference (restricted access)
artifact/snapshot/policy digests
timing / owner / incident reference
~~~

Never dump raw payment payloads, emails, card numbers, or bearer tokens into CI logs, Slack channels, or public PR summaries. Remember deterministic identifiers can be brute-forced if hashed unsalted—enforce least-privilege ACLs and minimal retention.

### 23.3. Privacy Gates Override Data-Quality Scores

A dataset can be **100% complete and accurate** yet remain `SUPPRESSED` when consent or erasure laws revoke usage rights. On every reprocess or backfill:

1. Check active privacy, consent, and erasure scopes.
2. Block suppressed subjects from curated and serving zones.
3. Propagate deletions across raw, quarantine, backups, and sinks per retention/erasure mandates.
4. Keep minimal audit records without hoarding raw PII indefinitely under the excuse of “QA evidence.”

A green `CI PASS` never replaces runtime privacy authorization prior to publish.

### 23.4. Exceptions and Waivers Must Be Time-Bound and Accountable

For non-critical optional rules, structured waivers may specify:

~~~text
exception_id
rule_id / scope / intended_usage
reason_and_business_impact
approver / approval_time
expiry_time
mitigations
evidence_ref / policy_version
~~~

Never allow permanent waivers or unapproved hard-gate overrides on payment integrity to rush a deploy. Exceptions are valid only under formal governance policy; **privacy, legal, and critical security gates** are often non-waivable.

## 24. Observability Without Gaming Quality Metrics

### 24.1. Two Crucial Denominators

**Expected source scopes:** every `(tenant, source, business_period)` required by registry, **even when a source sends zero records**.

**Expected rule instances:** every `(scope, snapshot, policy, rule, instance)` scheduled to run, **even when a checker crashes**.

Counting **only observed inputs or finished checkers** shrinks denominators during outages and fakes 100% pass rates.

### 24.2. Minimum CI and Runtime Metrics

| Metric | Unit / denominator | Meaning and risk |
| --- | --- | --- |
| `ci_mandatory_jobs_expected` | Required jobs per policy/commit. | Never infer from jobs that ran. |
| `ci_mandatory_jobs_succeeded` | Passing jobs / expected jobs. | Skipped jobs are not PASS. |
| `unit_tests_executed` | Discovered and executed tests. | 0 tests executed ≠ all pass. |
| `schema_contract_regressions` | Breaking schema/contract violations. | Does not catch missing live data. |
| `sql_fixture_assertion_failures` | Assertion failures / run. | Plain SQL `SELECT` never fails exit codes. |
| `source_manifest_coverage` | Verified `COMPLETE` scopes / expected scopes. | Silent sources stay in denominator. |
| `source_keyset_coverage` | Distinct observed required keys / expected keys. | Retries never inflate distinct keysets. |
| `physical_receipts` | Raw broker/file records received. | Never substitute for logical event count. |
| `logical_events_current` | Active business event IDs in scope. | May be fewer than event versions. |
| `invalid_current_events` | Distinct current keys with confirmed `FAIL`. | Avoid inflating by per-rule failures. |
| `technical_check_errors` | Rule evaluations hitting `CHECK_ERROR`. | Never classify as bad data. |
| `pending_evaluations` | Rules waiting on sources/windows. | Never assume PASS. |
| `missing_rule_results` | Expected rules lacking any result. | Always marks coverage incomplete. |
| `critical_quality_violations` | Confirmed critical defects/operations. | One case can block despite 99.99% cleanliness. |
| `duplicate_business_effects` | Operations causing repeated external effects. | Verify via operation/provider ledger. |
| `per_key_amount_mismatches` | Joined keys with amount/currency diffs. | Aggregate sums hide offsetting errors. |
| `control_total_delta` | Minor units per currency/scope. | Never combine USD and VND. |
| `output_snapshot_skew` | Misaligned as-of across sources/refs/outputs. | Generates false regressions. |
| `publish_gate_blocked` | Candidate snapshots held or blocked. | Distinguish `FAIL` vs `CHECK_ERROR`. |
| `last_known_good_age` | Age of currently served fallback snapshot. | Serving stale data indefinitely carries risk. |
| `data_ready_lag` | `ready_at − business_deadline` (same timezone). | Late backfills do not erase missed SLAs. |
| `quarantine_backlog_age_p95` | Age of unresolved quarantined cases. | Retry counts ≠ case counts. |
| `outbox_delivery_lag` | Outbox creation to confirmed ACK. | Missing ACKs risk redeliveries. |
| `release_attestation_freshness` | Attestation age at publish time. | Stale PASS on old snapshots is invalid. |

### 24.3. Example: Source Retries Mask Missing IDs

~~~text
expected logical IDs           = 10,000
observed logical IDs           =  9,900
extra physical retry receipts  =    100
total physical receipts        = 10,000

WRONG:
  physical_receipts / expected = 100%

CORRECT:
  keyset_coverage = 9900 / 10000 = 99%
  missing_keys = 100
  physical_retry_rate separately reported
~~~

Similarly, if 20 mandatory checkers miss results, dividing `passed / completed` overlooks 20 gaps. Always use **expected mandatory instances** as the denominator for verification coverage.

### 24.4. Actionable Alerting Matrix

| Signal | Target owner / recipient | Action |
| --- | --- | --- |
| CI SQL assertion FAIL | Developer, reviewer. | Block merge. |
| Dependency / schema scanner FAIL | Security / owner. | Block artifact promotion per policy. |
| Source manifest missing past deadline | Source steward / on-call. | Hold snapshot, investigate upstream. |
| `CHECK_ERROR` spike post-deploy | Data platform / validator owner. | Hold promotion, bounded retry, never flip to PASS. |
| New canary per-key mismatches | Release owner. | Halt rollout and roll back or fix forward. |
| Single confirmed duplicate capture | Finance / security incident owner. | Critical block + ledger reconciliation. |
| Last-known-good snapshot aging out | Product / data owner. | Escalate SLA breach; never publish corrupt candidate. |
| Backfill arrives past deadline | Timeliness owner. | Record historical breach; evaluate restatement. |
| Rising outbox lag | Kafka / DB on-call. | Recover publisher and reconcile deliveries. |
| Erasure suppression violated | Privacy / security owner. | Block usage immediately and trigger incident. |

An alert helps only when backed by a **runbook, owner, severity, retry budget, and escalation path**. Avoid paging every warning as a security incident—yet never downgrade a confirmed financial defect simply because averages look good.

## 25. Runbook When a CI/CD Data Quality Gate Fails

### 25.1. Initial Triage Questions

When a gate turns red, ask in order:

1. **Which versions?** Commit SHA, artifact digest, input/output snapshots, policy/reference versions, as-of time.
2. **Did checkers run?** Expected vs observed mandatory outputs; `CHECK_ERROR`, `PENDING`, `MISSING_RESULT`, or `COMPLETE/FAIL`?
3. **Were sources complete?** Expected registries, manifests, heartbeats, keysets, watermarks, deadlines.
4. **Which grain failed?** Receipts, current events, operations, lines, or aggregates?
5. **Any security or live side-effect impact?** Tenant leak, double capture, consent/erasure exposure?
6. **Was the candidate already published?** If no, hold last-known-good; if yes, declare incident, freeze/roll back, or restate.
7. **Who holds approval authority?** Product owner, steward, security, release manager.

### 25.2. Root-Cause Remediation Matrix

| Root cause | What NOT to do | Proper handling |
| --- | --- | --- |
| CI unit test FAIL | Disable the test. | Fix code or reviewed spec; check golden oracle. |
| SQL test DB down | Label data invalid. | Report `CHECK_ERROR`, restore CI infra, rerun. |
| Missing source manifest | Lower expected source counts. | Wait/escalate per SLA, verify upstream contract. |
| `PER_KEY_AMOUNT` confirmed FAIL | Widen numerical tolerances blindly. | Reconcile ledger, fix root cause, rerun. |
| Reference snapshot skew | Compare two timestamps and cry bug. | Pin identical as-of and re-evaluate. |
| Duplicate logical ID / payload conflict | `ON CONFLICT DO NOTHING`. | Keep both pieces of evidence; resolve authority. |
| Growing quarantine backlog | Auto-drop aged cases at TTL. | Assign owner, bounded retries, approved remediation. |
| Privacy suppression active | Bypass because numbers match. | Halt publication/replay; follow privacy workflow. |
| Canary fired duplicate side effects | Retry with fresh operation IDs. | Reconcile provider, enforce idempotency, log incident. |
| Late correction arrives | Edit historical `ready_at`. | Emit versioned restatement preserving deadline-as-of. |

### 25.3. Incident Evidence Template

~~~json
{
  "incidentId": "DQ-INC-20261210-001",
  "assetId": "settlement_daily",
  "intendedUsage": "financial_settlement",
  "businessDate": "2026-12-09",
  "candidateSnapshotId": "candidate-S2",
  "codeArtifactDigest": "sha256:illustrative",
  "policyVersion": "DQ-v3",
  "sourceManifestRef": "secure-ref:manifest/bank-09",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "reasonCode": "BANK_KEYSET_INCOMPLETE",
  "expectedKeys": 1000,
  "observedKeys": 980,
  "missingKeys": 20,
  "evidenceRef": "secure-ref:reconciliation/S2",
  "releaseState": "BLOCKED",
  "ownerTeam": "settlement-data",
  "historicalDeadline": "2026-12-10T08:00:00+07:00"
}
~~~

Never put account numbers, emails, bearer tokens, or raw PII into public incident channels. `missingKeys=20` is valid only when backed by an authoritative expected keyset/manifest; when manifests are absent, report `UNKNOWN` rather than inventing counts.

### 25.4. Closing an Incident Safely

Close an incident only after:

- Root cause is verified or unverified unknowns are explicitly documented.
- Fix/repair evidence exists and a clean rerun completed on a new candidate.
- **All mandatory rules completed** with zero confirmed hard-gate failures.
- Source manifests, keysets, references, and privacy permissions pass re-checks.
- Product owner/approver formally signs off publish, rollback, or restatement.
- External side effects and retries reconcile cleanly with zero double charges.
- Historical SLA breaches and audit records remain intact and truthful.

Marking an engineering ticket “Fixed” does not verify data quality; **publishing requires fresh verified attestation**, not clearing old findings.

## 26. Common CI/CD Data Quality Design Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Treating `mvn verify` PASS as production DQ PASS | Silent upstream omissions go unnoticed. | Separate code CI from runtime snapshot DQ. |
| Checking only post-ETL row counts | Filters/dedups shift counts; missing & extra cancel out. | Test contracts, keysets, per-key values, bags, totals. |
| Using CI fixtures as proof of live source completeness | Real feeds can still go dark. | Independent per-period expected source manifests. |
| Counting only rules that returned rows | Dead/skipped rules vanish; fake 100% PASS. | Maintain mandatory rule registry and `MISSING_RESULT`. |
| Turning checker timeouts into 0 violations | False green quality metrics. | Classify `CHECK_ERROR/UNKNOWN` and hold release. |
| Setting `continue-on-error` on mandatory jobs | CI stays green despite failing DQ gates. | Propagate non-zero exits and require status checks. |
| SQL scripts running bare `SELECT violations` | Violations exist yet `psql` exits 0. | Use `RAISE EXCEPTION` assertions and `ON_ERROR_STOP`. |
| Missing SQL script skipped silently | 0 tests run while job succeeds. | Fail on missing scripts and 0-test runs. |
| Generating expected outputs via code under test | Circular oracle hides bugs. | Independent reference specs and fixtures. |
| Measuring current events via physical receipts | Retries inflate logical event counts. | Separate physical grain from logical revision grain. |
| Applying `DISTINCT` everywhere blindly | Hides same-key payload conflicts and duplicates. | Detect conflicts before collapsing exact retries. |
| Selecting current rows by `MAX(ingested_at)` | Late replays overwrite newer state. | Use authoritative source revisions / valid-time rules. |
| Summing money across currencies | Unitless meaningless totals. | Reconcile per currency/minor unit under FX policy. |
| Checking aggregate sums only | Offsetting row errors pass unnoticed. | Assert per-key amount and currency equality. |
| `INNER JOIN`ing expected vs actual only | Missing keys vanish from diff output. | Bidirectional anti-joins (`FULL OUTER JOIN` / `EXCEPT`). |
| Omitting `tenant_id` in dimension joins | Fanout and cross-tenant data leaks. | Join full namespace + valid-time interval. |
| Using `NOT IN` over nullable keys | SQL `UNKNOWN` hides missing rows. | Validate non-null keys; use `NOT EXISTS` / `IS DISTINCT FROM`. |
| Coalescing NULL amounts to `0` | Fabricates valid-looking numbers from unknowns. | Map missing to `UNKNOWN/FAIL` per contract. |
| Skipping contract checks after DDL passes | Legacy code/consumers break on new schemas. | Expand–contract + backward/forward tests. |
| Deploying mutable `latest` container tags | Verify Build A, deploy Build B. | Immutable SHA digests and signatures. |
| Using `snapshot-S1` PASS to publish `S2` | Stale/TOCTOU release attestation. | Bind attestation to exact snapshot, policy, build, eval IDs. |
| Letting one job self-write `green.json` and publish | Bypasses verification and authorization. | Trusted verifier attestations + restricted release role. |
| Letting both canary and live capture payments | Duplicate financial side effects. | No-op/stub shadow sinks and effect ledgers. |
| Promoting all cohorts after a 1% canary PASS | Unseen tenants/sources still fail. | Gate each expanded scope and version cohort. |
| Rolling back code during a ledger checker outage | Fails to fix root cause; risks schema break. | Hold data promotion, retry bounded, fix checker. |
| Rolling back snapshot pointer assuming emails undo | Live side effects already occurred. | Provider reconciliation and approved compensation. |
| Editing historical `ready_at` after late backfill | Falsifies SLA history. | Record versioned as-of and original deadline breach. |
| Source sends zero rows → query finds 0 FAILs | Fake 100% DQ quality score. | Required source registry and verified `COMPLETE_ZERO`. |
| Leaving quarantine without owners or SLAs | Backlogs rot unresolved. | Case ownership, escalation, and lifecycle tracking. |
| Infinite checker retries | Resource exhaustion and masked incidents. | Timeouts, backoff, bounded retries, alerting. |
| Giving forked PRs production DB secrets | Data theft or environment corruption. | Ephemeral test secrets and isolated environments. |
| Logging raw failing payloads | Leaks PII/secrets into CI logs and metrics. | Redact logs; use opaque refs and strict ACLs. |
| Ignoring erasure laws during backfill | Re-publishes prohibited personal data. | Enforce live privacy/consent gates pre-publish. |
| Granting indefinite hard-gate waivers | Erodes safety boundaries. | Scoped, approved, time-bounded exceptions only. |
| Omitting rule policy versions from evidence | Results irreproducible after threshold edits. | Pin policy registry versions and immutable snapshots. |
| Judging quality trends across shifting cohorts | Simpson's paradox / illusory improvements. | Stratify by cohort, snapshot, and source coverage. |
| Emitting alerts saying merely “failed” | Lacks owner, impact, and remediation steps. | Include reason code, evidence ref, runbook, escalation. |

## 27. Boundary Test Suite for CI/CD `DATA_QUALITY`

### 27.1. Group A: Code, Contract, and CI Runner Faults

| Case | Fault / variant | Expected outcome |
| --- | --- | --- |
| **T01** | Java unit/golden test FAILs. | CI mandatory gate fails; merge blocked. |
| **T02** | Maven runs with 0 tests discovered. | CI test-configuration failure; never “all pass.” |
| **T03** | SQL runs bare `SELECT` returning 3 violations. | Harness must assert/`RAISE EXCEPTION`; never auto-PASS. |
| **T04** | PostgreSQL service unreachable. | Infrastructure `CHECK_ERROR`; CI fails/holds. |
| **T05** | SQL fixture script file missing. | File-not-found fails job; never skipped. |
| **T06** | SQL assertion throws yet script appends `\|\| true`. | Policy check catches bypass; merge blocked. |
| **T07** | `java-unit` passes, `postgres-dq-integration` cancelled. | Required gate non-SUCCESS; merge blocked. |
| **T08** | Author edits expected oracle to match buggy output. | Golden fixture independence review blocks change. |
| **T09** | Schema adds non-defaulted required field for legacy producer. | Compatibility test fails / blocks rollout. |
| **T10** | Amount changes from minor to major units using raw SQL `CAST`. | Semantic/monetary equivalence tests FAIL. |
| **T11** | Revision selection switched to `MAX(ingested_at)`. | Metamorphic shuffle/late-replay test fails. |
| **T12** | Policy registry contains duplicate rule IDs. | Config validation FAILS. |
| **T13** | Policy registry declares zero mandatory rules. | Gate config invalid; never returns `READY`. |
| **T14** | Mandatory rule claims `NOT_APPLICABLE` without verified condition. | `BLOCKED_INVALID_APPLICABILITY`. |
| **T15** | Critical hard gate downgraded to optional in PR. | Policy review/approval check FAILS. |

### 27.2. Group B: Record and Transformation Invariants

| Case | Fault / variant | Expected outcome |
| --- | --- | --- |
| **T16** | 8 receipts, 1 retry, 1 correction. | 7 event versions, 6 current IDs, 4 accepted, 2 quarantined. |
| **T17** | Inject 100 exact retries of G100. | Physical receipts increase; current business rows stay flat. |
| **T18** | Same G100/rev1 arrives with two fingerprints. | `KEY_PAYLOAD_CONFLICT`; no arbitrary winner chosen. |
| **T19** | G104 revision 1 redelivered after revision 2. | Current revision 2 not overwritten. |
| **T20** | Authoritative G104 revision 3 updates USD amount to 7,500. | Current amount/revision updates with full audit history. |
| **T21** | Expected 4 accepted keys, observed 4 yet G104 replaced by X999. | Bidirectional keyset check FAILS despite equal count. |
| **T22** | G100 −100, G102 +100. | Per-key amount check FAILS despite unchanged VND aggregate. |
| **T23** | G105 with missing currency lands in `ACCEPT`. | Validity/routing check FAILS. |
| **T24** | G103 with `amount=0` dropped without quarantining. | Decision coverage FAILS. |
| **T25** | G100 appears in both curated and quarantine. | Mutual-exclusivity check FAILS. |
| **T26** | Curated output has two rows with same logical key. | Uniqueness FAILS despite normal upstream retries. |
| **T27** | Customer join omits tenant namespace. | Cross-tenant / fanout check FAILS. |
| **T28** | Missing parent in `LEFT JOIN`. | Row kept yet matched-parent count = 0; referential check FAILS. |
| **T29** | SCD dimension has overlapping valid intervals at as-of. | Fanout check FAILS; never pick arbitrary parent row. |
| **T30** | Input multiset `{A,A,B}` yields `{A,B}` in bag-preserving step. | Bag multiplicity check FAILS; plain `EXCEPT` insufficient. |

### 27.3. Group C: Sources, Checkers, and Temporal Data

| Case | Fault / variant | Expected outcome |
| --- | --- | --- |
| **T31** | Gateway expects 1,000 IDs, observes 1,000 IDs + 20 retries. | Keyset coverage 100%, physical count 1,020—not 102%. |
| **T32** | Bank expects 1,000, observes 980. | 20 missing, `KEYSET` FAILS, release blocked. |
| **T33** | Bank sends 0 records and no manifest. | `MISSING_MANIFEST/UNKNOWN`, never `COMPLETE_ZERO`. |
| **T34** | Authoritative bank manifest `COMPLETE` with expected 0. | Evidenced `COMPLETE_ZERO`; `0/0` rate reported as `N/A`. |
| **T35** | `SOURCE_MANIFEST` result missing from output table. | `MISSING_RESULT`; never assumes PASS. |
| **T36** | Ledger checker times out before comparing amounts. | `CHECK_ERROR/UNKNOWN`; never marked confirmed data defect. |
| **T37** | Confirmed critical duplicate capture while other rules PASS. | `BLOCKED_CONFIRMED_FAIL`. |
| **T38** | Optional tags rule fails under WARN policy. | `READY_WITH_WARNINGS` if all mandatory/privacy/source gates PASS. |
| **T39** | Mandatory rule fails while optional rule passes. | Overall `FAIL`; optional PASS never compensates. |
| **T40** | Source manifest non-FINAL or watermark insufficient. | `PENDING/NOT_READY`; promotion blocked. |
| **T41** | Late parent arrives inside grace window. | Re-verify matching source snapshot and rules. |
| **T42** | Backfill completes keyset at 10:00 vs 08:00 deadline. | Current completeness PASSES; historical on-time SLA FAILS. |
| **T43** | Rule policy upgrades from v2 to v3. | Re-score / pin baseline; do not claim automatic data improvement. |
| **T44** | Reference snapshot changes between two queries. | Snapshot context mismatch flagged rather than jumping to value bugs. |
| **T45** | P95 drift rises post-deploy yet stays below hard cap. | Investigate cohort baselines without baseless hard failure. |

### 27.4. Group D: CD, Reliability, Security, and Incidents

| Case | Fault / variant | Expected outcome |
| --- | --- | --- |
| **T46** | CI verifies artifact A; deploy pulls image digest B. | Attestation mismatch blocks deployment. |
| **T47** | DQ PASS recorded on `S1`; attempt to publish `S2`. | Stale attestation blocks; re-verify `S2`. |
| **T48** | Forked PR attempts to read production DB secrets. | Zero prod secrets/permissions exposed to PR runners. |
| **T49** | Release job triggered after mandatory CI job was skipped. | `ci-quality-gate` non-success blocks release. |
| **T50** | Both shadow v1 and v2 call live payment capture APIs. | Integration/security test FAILS; require mock/no-op sinks. |
| **T51** | Canary 1% cohort PASSES; 99% unverified. | Never declare full scope verified. |
| **T52** | Verified candidate `S2` CAS updates 0 active-pointer rows. | Never claim published; recheck superseded active version. |
| **T53** | DB/outbox commits, source offset commit crashes. | Redelivery is idempotent with zero duplicate logical effects. |
| **T54** | Outbox publishes to Kafka, crashes before marking delivered. | Stable IDs + consumer dedup/reconciliation prevent double charge. |
| **T55** | Provider times out after potentially capturing funds. | `UNKNOWN_EFFECT`; never generate a fresh payment token. |
| **T56** | Privacy suppression arrives prior to replay. | Blocks suppressed records from republishing. |
| **T57** | Quarantine error logs leak payment tokens / PII. | Security gate FAILS; redact logs and purge artifacts. |
| **T58** | Hard-gate waiver lacks approver or has expired. | Waiver rejected; `BLOCK` remains active. |
| **T59** | Code rollback attempted after destructive schema migration. | Blocked as incompatible; execute forward-fix or restore plan. |
| **T60** | Canary invalid count drops because checker stopped running. | Mandatory coverage reports `CHECK_ERROR`; halt rollout expansion. |

In **T51**, tests must explicitly record the **canary cohort**, tenant/source identities, and verified slice; `1%` describes only the tested sample, never release readiness for the remaining `99%`.

### 27.5. Four Mandatory Chaos / Crash Drills

**Scenario A — Complete Source Outage**

~~~text
required_sources = gateway + bank
gateway manifest COMPLETE
bank no receipts, no manifest

EXPECTED:
  CI unit may PASS (code is fine)
  runtime SOURCE_NOT_READY
  no publication of candidate
  alert bank source owner
  previous active snapshot retained
~~~

**Scenario B — Checker Malfunction**

~~~text
keyset complete but per-key amount checker timeout
other mandatory checks PASS

EXPECTED:
  PER_KEY_AMOUNT CHECK_ERROR/UNKNOWN
  mandatory coverage < 100%
  no data FAIL invented
  release blocked until reliable revalidation
~~~

**Scenario C — Publisher Crash After Dispatch**

~~~text
outbox event key = stable operation/evaluation ID
Kafka publish succeeded
publisher crashes before delivered flag update
publisher restarts and retries same logical message

EXPECTED:
  downstream inbox dedupes routing message
  business operation effect ledger prevents duplicates
  reconciliation handles unknown provider status
~~~

**Scenario D — Concurrent Release Race**

~~~text
active snapshot = S1
release A wants S2, release B wants S3
both verified against expected predecessor S1
release A CAS succeeds, active -> S2
release B CAS affects 0 rows

EXPECTED:
  release B does not claim success
  revalidate/fence against new active version
  preserve both release attempts and audit
~~~

### 27.6. Relational Invariants Beyond Exit Codes

Every end-to-end verification should enforce at least:

\[
\operatorname{ExpectedSourceKeyset}
=\operatorname{ObservedEligibleKeyset}
\]

across the **manifest-verified scope** whenever 100% completeness is required.

\[
\operatorname{AcceptedKeys}\cap\operatorname{QuarantineKeys}
=\varnothing
\]

paired with explicit `HOLD`/`REJECT` coverage under the agreed state model.

\[
\operatorname{ActualAmountMinor}(k)
=\operatorname{ExpectedAmountMinor}(k)
\]

for every accepted key with identical currency when no conversion applies.

\[
\#\operatorname{BusinessEffects}(\text{operationId})
\le 1
\]

for once-only operations, evidenced against the **business/provider ledger** rather than Kafka output row counts alone.

Apply invariants at the **matching grain and preconditions**. If the contract supports multiple partial captures per order, define the granular operation/action identity before asserting `≤ 1` rather than blindly grouping by payment ID.

## 28. Hands-On Exercises

### Exercise A — Building CI and Runtime Gates

The `settlement_daily` team operates a Java 17+ and PostgreSQL pipeline. Release candidate `build-digest-A1` completes PR CI and staging runs:

~~~text
JAVA_UNIT_TESTS           COMPLETE PASS
SQL_GOLDEN_FIXTURE        COMPLETE PASS
SCHEMA_COMPATIBILITY      COMPLETE PASS
SECURITY_DEPENDENCIES     COMPLETE PASS

SOURCE_MANIFEST_GATEWAY   COMPLETE PASS
SOURCE_MANIFEST_BANK      PENDING UNKNOWN
KEYSET_BANK               NOT_EXECUTED (missing result)
PER_KEY_AMOUNT            CHECK_ERROR UNKNOWN
CRITICAL_DOUBLE_CAPTURE   COMPLETE PASS
OPTIONAL_TAGS             COMPLETE FAIL

staging candidate         S2
active serving snapshot   S1
permissionApproved        true
~~~

**Questions:**

1. Can code CI be marked PASS? What does that prove—and fail to prove?
2. Can runtime DQ return `READY_WITH_WARNINGS`? Why or why not?
3. List every measurement state and outcome preventing release.
4. How does `OPTIONAL_TAGS FAIL` behave if policy treats optional rules as `WARN`?
5. When the bank manifest arrives later and the checker recovers, which snapshot must be re-evaluated?
6. Must `build-digest-A1` code be rolled back solely because the bank feed lagged?
7. Write a concise evidence payload of at least 12 fields for the `BLOCKED` decision.
8. Clarify the distinct authorities of the CI job, runtime validator, and release approver.

### Exercise B — SQL Fixtures, Duplicates, and Sums

Incoming fixture:

~~~text
r1 G100 rev1 CAPTURE +10000 VND, FP100
r2 G100 rev1 CAPTURE +10000 VND, FP100 (retry)
r3 G101 rev1 REFUND  -2000 VND, FP101
r4 G102 rev1 CAPTURE +5000 VND, FP102
r5 G103 rev1 CAPTURE     0 VND, FP103
r6 G104 rev1 CAPTURE +7000 USD, FP104-R1
r7 G104 rev2 CAPTURE +7200 USD, FP104-R2
r8 G105 rev1 CAPTURE +3000 NULL, FP105
~~~

Per contract, G103 and G105 are quarantined; `G104 rev2` is the authoritative revision.

**Questions:**

1. Compute physical receipts, distinct event versions, current logical IDs, accepted IDs, and quarantined IDs.
2. Compute accepted totals by VND/USD. May the two currencies be summed together?
3. If G104 is missing from output while bogus G999 appears, why does count-only CI still pass?
4. Write a SQL skeleton detecting missing and extra expected accepted keys.
5. If G100 decreases by 100 and G102 increases by 100, which test fails despite identical control totals?
6. If `r9` arrives for `G100/rev1` with amount `12,000` and a new fingerprint, state the required outcome.
7. Explain why `COUNT(DISTINCT event_id)` and `MAX(ingested_at)` fail to prove correct revision handling.
8. Write a SQL assertion causing `psql -v ON_ERROR_STOP=1` to exit non-zero on duplicate keys.

### Exercise C — Designing Real CI/CD Quality Gates

Examine this draft workflow:

~~~yaml
jobs:
  unit:
    steps:
      - run: mvn test
  sql-test:
    continue-on-error: true
    steps:
      - run: psql -f fixture.sql
  deploy:
    needs: [unit]
    steps:
      - run: deploy-to-production
~~~

**Questions:**

1. Identify at least **six risks** in this workflow.
2. Add `needs` and an aggregate gate blocking deploys whenever SQL checks fail.
3. Why is adding `needs: [unit, sql-test]` still unsafe while `continue-on-error: true` remains?
4. In PostgreSQL, how do query-returned violation rows force a CI job failure?
5. Contrast where test fixtures run, where runtime source manifests run, and where versioned dataset publication occurs.
6. Separate PR-safe runners from jobs holding production secrets.
7. Explain how to prevent stale build or snapshot attestations.
8. Why can `0 tests executed` never count as “all tests passed”?

### Exercise D — Runtime Source Coverage and Timeliness

On Dec 09, expected-source registry requires gateway and bank:

~~~text
gateway:
  expected current payment IDs = 1,000
  observed current payment IDs = 1,000
  physical receipts = 1,020 (20 retries)
  accepted IDs = 995
  quarantined IDs = 5
  manifest COMPLETE

bank:
  expected operation IDs = 1,000
  observed operation IDs = 980
  manifest COMPLETE
  checker amount reconciliation = CHECK_ERROR

deadline for both = 2026-12-10 08:00 +07:00
bank backfill reaches 1,000 IDs at 10:00 +07:00
~~~

**Questions:**

1. Compute gateway keyset coverage, usable coverage, and pre-backfill bank keyset coverage.
2. Why are 1,020 gateway receipts not “102% completeness”?
3. Why must bank missing IDs and ledger `CHECK_ERROR` never merge into one “data-invalid” metric?
4. Once bank backfill reaches 1,000 IDs, may the source immediately be declared fully verified?
5. State both current completeness and historical on-time SLA at the `08:00` deadline.
6. If the bank delivers zero receipts and zero manifests, what registry detects the silence?
7. If a bank manifest says `COMPLETE` with `expected=0` and 0 receipts, name the status and `0/0` rate.
8. Propose monitoring/alerts covering both source and validator failures.

### Exercise E — Canaries, Migrations, and Rollback

`transform-v1` serves production. `transform-v2` adds decimal amounts and updates the customer join to a new SCD dimension. A 1% canary matches `v1` total row counts yet shows multiple customer matches on some orders, while source snapshot `S2` replaced `S1`.

**Questions:**

1. Why is `count_equal` insufficient to promote the canary?
2. Write a check catching SCD interval overlaps and join fanouts.
3. How do you isolate **code `v1/v2` effects** from **source `S1/S2` shifts**?
4. Which semantic unit checks apply when moving minor units to decimal amounts?
5. If `transform-v2` fails, should you roll back code or hold data promotion? Under what conditions?
6. When a schema migration breaks backward compatibility, what path applies?
7. If `S2` already published and consumers read it, does rolling back the active pointer reverse external payments/emails?
8. Name three prerequisites before expanding the canary from 1% to 10%.

### Exercise F — Reliability, Side Effects, and Privacy

An outbox publisher picks up payment operation `OP-1001`, publishes a Kafka message, and crashes before writing `published_at`. Upon restart, the event retries. Meanwhile the provider's payment API may have captured funds before timing out, and a privacy suppression order for that customer just took effect.

**Questions:**

1. What does `published_at = NULL` prove, and what does it NOT prove?
2. Should you mint a fresh operation ID to avoid duplicate Kafka records?
3. Contrast Kafka transactions with PostgreSQL / external-API atomicity.
4. Design idempotency keys across inbox, outbox, and business operation ledgers.
5. What status covers the provider timeout, and what must happen before retrying?
6. Where must privacy suppression enforce blocks before reprocessing/release?
7. May yesterday's passing DQ attestation authorize today's snapshot release?
8. Write five assertions for a chaos integration test.

### Exercise G — Scoring Suite Coverage and Handling `UNKNOWN`

A data platform enforces 12 mandatory rules. One run yields:

~~~text
8 rules COMPLETE/PASS
1 rule COMPLETE/FAIL (critical)
1 rule PENDING/UNKNOWN
1 rule CHECK_ERROR/UNKNOWN
1 rule MISSING_RESULT
2 optional rules COMPLETE/PASS
~~~

Another team proposes displaying `PASS_RATE = 10/10 = 100%` by counting only `PASS` rules after filtering out `FAIL` and `UNKNOWN`.

**Questions:**

1. Compute mandatory expected, mandatory complete, mandatory PASS, and incomplete counts.
2. Why is `8/12` not an overall release-ready score?
3. State the gate verdict when one confirmed critical `FAIL` exists despite passing optional checks.
4. Even after fixing the critical `FAIL`, if `CHECK_ERROR` and `MISSING_RESULT` persist, may the dataset release?
5. Distinguish confirmed invalid-data counts from checker failure counts.
6. Propose two mutation tests exposing a test suite that checks only row counts.
7. If one wildcard rule spawns 10,000 instances yet records only 9,900 results, at what grain must coverage be measured?
8. Design metrics preventing `0% invalid` illusions when both sources and validators go down together.

## 29. Worked Solutions and Verification Guide

### Solution A — CI Passes Yet Runtime Blocks

1. **Code CI can pass** because unit tests, SQL fixtures, contract checks, and security scans ran cleanly. That verifies build/fixture behavior—**not** live bank completeness or production ledger reconciliation.
2. **No.** `READY_WITH_WARNINGS` requires **all mandatory rules complete and passing**, verified source readiness, and governance approval; here `SOURCE_MANIFEST_BANK` is `PENDING`, `KEYSET_BANK` is `MISSING_RESULT`, and `PER_KEY_AMOUNT` is `CHECK_ERROR`.
3. Blocking states: `SOURCE_MANIFEST_BANK = PENDING/UNKNOWN`, `KEYSET_BANK = MISSING_RESULT/UNKNOWN`, `PER_KEY_AMOUNT = CHECK_ERROR/UNKNOWN`. All three block release without counting as confirmed data defects; passing `CRITICAL_DOUBLE_CAPTURE` cannot compensate.
4. `OPTIONAL_TAGS = COMPLETE/FAIL` with `WARN` raises an optional warning and attaches evidence without blocking *provided* all mandatory gates pass; here mandatory gates fail so overall status remains `BLOCKED`.
5. Lock the completed bank manifest and keyset, then re-run source/ledger reconciliation against the **new candidate snapshot** with matching reference and policy versions; never reuse an earlier attestation if underlying data changed. If `S2` mutated in place, assign an **immutable `S3` revision** and fresh evaluation.
6. **Do not automatically roll back code** when the root cause is an upstream bank delay or validator outage and code itself is healthy; hold last-known-good `S1`, keep staging candidate, and retry/escalate. Roll back code only if the deployment caused the checker malfunction.
7. Sample evidence fields: `asset_id, tenant, source, business_period, input_snapshot_id, output_snapshot_id, build_digest, policy_version, manifest_ref, rule_id, measurement_state, outcome, reason_code, owner, attempt_id, evaluated_at, release_state`.
8. **CI job** gates code merges against fixture/contract tests. **Runtime validator** verifies live source snapshots and issues signed attestations. **Release approver/service** validates attestations, permissions, and atomic promotion—never altering verdicts manually to push a release.

### Solution B — Grain and Assertions

1. `physical = 8`, `distinct source versions = 7`, `current IDs = 6`, `accepted = 4`, `quarantine = 2`. Retry `r2` creates zero new business events; `G104/r2` supersedes `G104/r1`.
2. `accepted VND = 10,000 − 2,000 + 5,000 = 13,000 minor units`; `accepted USD = 7,200 minor units`. USD and VND cannot be summed without a pinned FX snapshot, rate, and rounding contract.
3. `COUNT(accepted) = 4` holds; bidirectional **keyset equality** is needed to spot missing G104 and extra G999.
4. Example:

   ~~~sql
   WITH expected_keys AS (
       SELECT tenant_id, source_system, event_id
       FROM dq_ci_expected
       WHERE expected_action = 'ACCEPT'
   ),
   missing AS (
       SELECT * FROM expected_keys
       EXCEPT
       SELECT tenant_id, source_system, event_id
       FROM dq_ci_accepted
   ),
   extra AS (
       SELECT tenant_id, source_system, event_id
       FROM dq_ci_accepted
       EXCEPT
       SELECT * FROM expected_keys
   )
   SELECT 'MISSING' AS state, * FROM missing
   UNION ALL
   SELECT 'EXTRA' AS state, * FROM extra;
   ~~~

5. **Per-key amount accuracy FAILS** on G100 and G102 despite the unchanged 13,000 VND aggregate. Use `INNER JOIN` comparing `IS DISTINCT FROM` alongside bidirectional keyset checks (since `INNER JOIN` misses missing keys).
6. `KEY_PAYLOAD_CONFLICT` when `r9` shares `(G100, rev1)` with a diverging canonical payload. Treat it as neither a benign retry nor latest-arrival-wins; retain both raw/canonical proofs for authoritative resolution.
7. `COUNT(DISTINCT event_id)` collapses revisions and risks mixing tenants; `MAX(ingested_at)` confuses network arrival order with source authority (retries/late arrivals can trail newer revisions). Scope by `(tenant, source, event_id)` and use authoritative source revisions or valid-time policy.
8. Duplicate assertion for **unconstrained staging sinks**:

   ~~~sql
   DO $$
   BEGIN
     IF EXISTS (
         SELECT 1
         FROM dq_ci_accepted
         GROUP BY tenant_id, source_system, event_id
         HAVING COUNT(*) > 1
     ) THEN
       RAISE EXCEPTION
         'DQ_DUPLICATE_CURRENT_EVENT';
     END IF;
   END
   $$;
   ~~~

   Because the demo table defines a PK, duplicates fail at insert time; assertions like this guard **unconstrained staging tables**. Run with `psql -v ON_ERROR_STOP=1` and never swallow exceptions—plain `SELECT` violation queries still exit `0`.

### Solution C — Hardening the Workflow

1. Risks: `sql-test continue-on-error`; `psql` omits `ON_ERROR_STOP`; missing SQL `RAISE EXCEPTION` assertions; `deploy` depends solely on `unit`; skips undetected if mandatory jobs cancel; zero runtime source verification; unpinned artifact/snapshot digests; unseparated PR vs deploy credentials; missing protected environment approvals; zero check for `tests > 0`.
2. Add `ci-quality-gate` with `needs: [unit, sql-test]` asserting `success` on both; promote code past CI only after that gate, and promote **data** only past runtime DQ attestation and governance approval.
3. Depending on platform rules, `continue-on-error: true` can mark a failing step's job as `success` anyway; remove it for mandatory checks and enforce non-zero exit codes.
4. Use `DO $$ ... RAISE EXCEPTION ... $$;` on violations with `psql -X -v ON_ERROR_STOP=1 -f ...`, plus `failIfNoTests` / `tests_executed > 0` assertions.
5. **PR CI** exercises synthetic fixtures, schemas, and SQL integration. **Staging/pre-publish** checks live source manifests, keysets, and pinned reference snapshots. **Publish** runs via an authorized release service verifying signed attestations before CAS pointer updates.
6. Keep PR runners isolated with zero production secrets; restrict deployments behind protected environments, manual reviewers, and short-lived OIDC credentials—never let forked PRs invoke privileged deploy workflows.
7. Pin `commit SHA, image/artifact digest, policy digest, input/reference/output snapshot IDs, evaluation ID`; the release verifier asserts version consistency and freshness.
8. **0 tests** usually signals a misconfigured filter or skipped suite rather than verified code; mandatory CI gates must fail whenever zero tests run.

### Solution D — Sources and Timeliness

1. Gateway keyset coverage = `1000/1000 = 100%`; usable coverage = `995/1000 = 99.5%`; pre-backfill bank keyset coverage = `980/1000 = 98%`. Ratios measure **logical IDs**, not receipts.
2. 20 exact retries add 20 physical receipts without adding new logical business IDs. `1020/1000` is a unit mismatch (`receipts / expected keys`), not 102% completeness.
3. `20 missing bank IDs` is a **confirmed completeness failure** against a complete manifest; `CHECK_ERROR` is **unverified accuracy**, not proof of wrong amounts. Never add them into “21 bad events.”
4. **No.** Re-evaluate the updated input snapshot, full bank keyset, per-key amounts, mandatory rule coverage, privacy permissions, and candidate release. Backfills changing input versions require a new evaluation and restatement if already published.
5. Current bank keyset coverage reaches **100%** at `10:00`, yet **on-time at 08:00** stays `FAIL` because data arrived after the cutoff. Preserve both `ready_at` and historical SLA status.
6. Expected-source registries/manifests, source heartbeats, partition watermarks, and business calendars—never `GROUP BY` over observed raw receipts alone.
7. `COMPLETE_ZERO` in scope when backed by an authoritative `COMPLETE` manifest expecting `0`; report `0/0` rate as `N/A`, never `100%`.
8. Monitor required-source coverage, expected vs observed keysets, physical retry ratios, completed/expected mandatory rules, `CHECK_ERROR`/`PENDING` counts, per-key amount diffs, readiness lag, and routed owner alerts.

### Solution E — Canary, Migration, and Rollback

1. Equal row counts conceal **per-key wrong amounts**, 2× fanout offset by drops elsewhere, or cross-tenant misjoins. Verify keysets, row multiplicity, and exact valid-time customer matching.
2. Assert `COUNT(valid customer matches) = 1` per order as-of via `HAVING COUNT(*) <> 1 OR COUNT(customer_key) <> 1` after `LEFT JOIN`, alongside expected/actual order keyset checks and SCD non-overlap constraints per effective date.
3. Compare `T_v1(S1, P1, R1)` vs `T_v2(S1, P1, R1)` to isolate code; then `T_v2(S1, P1, R1)` vs `T_v2(S2, P1, R1)` for data shifts; keep policy/reference constant per comparison pair.
4. Verify currency exponent / source minor-unit definitions, decimal precision, rounding modes, sign preservation, nullability, tax/discount semantics, and per-key equivalence—never divide indiscriminately by 100 across currencies.
5. If `v2` never published and failure stems from source/reference outages, keep code and **hold data promotion**. If `v2` code causes corruption/instability, roll back code or fix forward cleanly; if corrupt data was already published, execute snapshot rollback or restatement.
6. Follow **expand–migrate–contract**, forward-fix, or backup/restore—never execute blind destructive down-migrations over modified columns or active consumers.
7. No. Rolling back the serving pointer alters read views only; already-sent payments or emails require provider reconciliation and authorized compensating operations.
8. Verify expanded canary cohort/tenant/source definitions, 100% mandatory verification coverage, zero critical findings, keyset/per-key contract accuracy, acceptable latency/backpressure, and safe side-effect/permission isolation.

### Solution F — Idempotency and Privacy

1. `published_at = NULL` proves only that the publisher lacks a **durable commit record of completion**; it does **not** prove Kafka, consumers, or providers never received the message.
2. No. Minting a new operation ID causes providers to treat the retry as a **brand-new order**, causing double-charges. Preserve stable operation identity and idempotency keys across retries.
3. Kafka transactions atomically cover Kafka topic writes and offsets; PostgreSQL outboxes and external payment APIs sit outside Kafka transaction bounds and require inbox/outbox patterns plus reconciliation.
4. Key broker/receipts on physical coordinates, outbox routing events on deterministic `(case/eval/type)`, consumer inboxes on routing event ID, and **business effect ledgers** on `(tenant, operation_type, business_operation_id)`—never conflating stream event IDs with payment operation IDs.
5. Classify as `UNKNOWN_EFFECT`; reconcile provider state, local ledgers, idempotency tokens, and operation history before attempting any retry. Never swap idempotency tokens after HTTP timeouts.
6. Enforce privacy/suppression gates before reading raw archives, before reprocessing, before candidate release, and before downstream propagation, honoring retention/erasure workflows.
7. No. Attestations bind exact `(snapshot, build, policy, sources, reference, permissions)` and evaluation timestamps; today's snapshot or consent scope may have changed.
8. Five assertions: (a) at most one logical projection per event/version; (b) stable outbox delivery ID across retries; (c) provider stub effect count stays `≤ 1` per operation policy; (d) `CHECK_ERROR`/`UNKNOWN_EFFECT` never default to PASS; (e) active privacy suppression blocks publication; plus crash drills confirming zero dropped events or duplicate effects across DB/offset boundaries.

### Solution G — Coverage and Critical Hard Gates

1. Mandatory expected = **12**; mandatory `COMPLETE` = **9** (8 PASS + 1 FAIL); mandatory `PASS` = **8**; incomplete mandatory = **3** (`PENDING`, `CHECK_ERROR`, `MISSING_RESULT`). Two optional `PASS`es **do not increase mandatory PASS**.
2. `8/12 ≈ 66.67%` measures only **the share of expected mandatory rules passing**, not overall dataset fitness or permission to ship. Even `11/12` cannot override one confirmed critical `FAIL`; hard gates never average away.
3. Verdict: `BLOCKED_CONFIRMED_FAIL`, retaining `PENDING`/`CHECK_ERROR`/`MISSING_RESULT` inside `reasons`; never conceal coverage gaps simply because a confirmed `FAIL` already appeared.
4. No. Even once the critical defect is repaired, lingering `CHECK_ERROR` and `MISSING_RESULT` states still block release until verified re-execution covers all mandatory rules and governance checks.
5. Confirmed invalid-data counts tally **distinct business keys** with evidenced domain/relational violations; checker failures tally **rule executions/instances** that failed to measure. Their grains differ—never add them into “bad records.”
6. Mutation 1: swap expected key `G104` for `X999` while keeping output row count equal. Mutation 2: tweak `G100` by `−100` and `G102` by `+100` while preserving aggregate sums. Keyset and per-key suites must catch both.
7. Measure at `(scope, snapshot, policy, rule, instance_key)`: `9,900 / 10,000 = 99%` coverage, never treating a summary `PASS` on `rule_id` as 100% coverage over 100 missing instances.
8. Anchor denominators on expected source registries and expected rule instances; surface `source_manifest_coverage`, `mandatory_evaluation_coverage`, `CHECK_ERROR`, and `missing_rules` explicitly so outages appear as `UNKNOWN/INCOMPLETE` instead of `0% invalid`.

## 30. Checklist for Implementing DQ Gates in CI/CD

### 30.1. Data, Rule Contracts, and Identities

- [ ] Clearly assign `SERVICE/asset`, `intended_usage`, business owner, source owner, and policy owner.
- [ ] Define checks across all **six quality dimensions** and map each failure mode's business impact.
- [ ] Maintain a rule registry with `rule_id/version`, expected instances, grain, thresholds, units, applicability, severity, and `mandatory/hard gate` flags.
- [ ] Maintain an independent manifest / expected-source registry covering **silent sources that send zero rows**.
- [ ] Distinguish `physical receipt`, `source event version`, `current logical event`, `business operation`, `curated row`, and `quarantine case`.
- [ ] Include full tenant/source namespaces in business keys; never use broker offsets or run IDs as operation IDs.
- [ ] Ensure reproducibility via pinned source snapshots, reference snapshots, event-time windows, timezones, and policy versions.
- [ ] Distinguish `MISSING_PROPERTY / NULL / EMPTY / UNKNOWN` across fields and arrays.
- [ ] Never conflate units: VND vs USD, minor vs major currency units, events vs physical receipts, bytes vs rows.

### 30.2. Pull Requests and Build CI

- [ ] Ensure builds compile cleanly and Java unit tests are actually **discovered and run by the test runner**.
- [ ] Fail CI whenever mandatory tests are absent or `tests executed = 0`.
- [ ] Enforce schema compatibility, contract linting, and dependency/security scanning as required checks.
- [ ] Maintain golden fixtures independent of the transformation code under test.
- [ ] Execute SQL fixtures and migration tests against a matching PostgreSQL version and dialect.
- [ ] Fail SQL violations with **non-zero exit codes** (`RAISE EXCEPTION` + `psql -v ON_ERROR_STOP=1`).
- [ ] Never attach `continue-on-error` or `\|\| true` to mandatory quality tests.
- [ ] Test bidirectional keysets, uniqueness/multiplicity, and per-key amounts alongside aggregate totals.
- [ ] Maintain precondition-backed metamorphic tests: exact retries, shuffling, revision updates, partition merges.
- [ ] Run mutation tests verifying detection of dropped rows, duplicates, wrong amounts, missing tenant join keys, and skipped mandatory rules.
- [ ] Restrict untrusted PRs to synthetic fixtures and ephemeral credentials with zero production access.
- [ ] Ensure skipped or cancelled required jobs never count as success.

### 30.3. Artifact Builds and Schema Migrations

- [ ] Tag and track builds by **immutable commit SHA/digest**, never mutable `latest` tags.
- [ ] Lock dependencies, plugins, and CI actions under supply-chain policy.
- [ ] Test forward, backward, and read migration compatibility across both valid and malformed fixtures.
- [ ] Separate schema validity from **semantic accuracy**, especially units, rounding, and currencies.
- [ ] Document **expand–migrate–contract** or forward-fix paths whenever migrations are non-reversible.
- [ ] Restrict CI/migration accounts from altering production data outside authorized scopes.

### 30.4. Pre-Publish Runtime Data Verification

- [ ] Materialize candidates in staging/shadow zones, **never overwriting active serving tables in place**.
- [ ] Verify `COMPLETE` required source manifests, keyset/expected counts, and timeliness-as-of evidence.
- [ ] Verify execution coverage across every expected mandatory rule and rule instance.
- [ ] Preserve distinct semantics for `PASS / FAIL / PENDING / CHECK_ERROR / MISSING_RESULT / NOT_APPLICABLE / SUPPRESSED`.
- [ ] Never convert SQL/Java validator outages into PASS or confirmed invalid-data counts.
- [ ] Verify zero missing/extra keys, zero duplicate current events, exact per-key amounts/currencies, and referential integrity.
- [ ] Maintain decision coverage and opaque raw/evidence refs for filtered, rejected, quarantined, and held rows.
- [ ] Enforce critical hard gates so warnings or quality scores never override confirmed violations.
- [ ] Hold **input, reference, and policy scopes identical** when comparing shadow/canary code versions.
- [ ] Ensure shadow runs never trigger live external business side effects.
- [ ] Expand canaries conditionally by cohort/tenant/source—never infer global safety from a 1% pass.

### 30.5. Release, Governance, and Reliability

- [ ] Bind quality attestations to `build, source, reference, candidate snapshot, policy, evaluation_id, as-of`.
- [ ] Issue attestations from trusted verifiers, never trusting PR-submitted `green.json` files.
- [ ] Verify authorization, privacy permissions, suppression flags, and active approved exceptions in the release service.
- [ ] Publish atomically via manifest/pointer/CAS, rolling back safely when affected rows `= 0`.
- [ ] Keep **code deployment and data publication separate**.
- [ ] Retain the last-known-good snapshot whenever upstream sources lag or checkers hit `CHECK_ERROR`.
- [ ] Enforce idempotent inbox/outbox tables, stable business operation keys, and external provider reconciliation.
- [ ] Enforce bounded retries, backoff, dead-letter/quarantine ownership, and incident escalation.
- [ ] Preserve historical timeliness breaches and audit evidence across backfills and reprocessing.
- [ ] Maintain tested runbooks for code rollback, snapshot rollback, and restatement/forward-fix.
- [ ] Strip PII, credentials, and raw sensitive payloads from CI logs, metrics, and shared error topics.

### 30.6. Monitoring and Continuous Improvement

- [ ] Display **expected sources, observed source scopes, logical keys, retries, and missing IDs** on dashboards.
- [ ] Display **mandatory verification coverage**, `CHECK_ERROR`, `PENDING`, and `MISSING_RESULT`.
- [ ] Track per-currency control totals, per-key mismatches, duplicate business effects, and quarantine backlog/SLAs.
- [ ] Track canary/shadow deltas alongside policy/code/source drift attributions and snapshot skew.
- [ ] Monitor last-known-good age and attestation freshness.
- [ ] Wire actionable alerts and owners for critical violations, source outages, checker outages, and privacy incidents.
- [ ] Execute pre-rollout **chaos/crash drills**: DB-commit vs offset failures, outbox redelivery, provider `UNKNOWN_EFFECT`, concurrent promotion races.
- [ ] Retain audit proof of `CI test count > 0`, mutation sensitivity, and reviewed uncovered risks.
- [ ] Rehearse runbooks, run postmortems, and add regression fixtures after every major incident.

## 31. Three-Stage Maturity Roadmap

| Stage | Scope | Minimum gate criteria | Next step |
| --- | --- | --- | --- |
| **Foundational** | Java/SQL unit + schema fixtures in PRs. | CI fails loudly on SQL assertion errors; `tests discovered > 0`. | Add independent oracles and missing-source tests. |
| **Controlled** | Mandatory rule registry + runtime source/snapshot reconciliation. | Block release on `PENDING/CHECK_ERROR/MISSING_RESULT` or hard `FAIL`. | Add versioned attestations and shadow/canary stages. |
| **Production-reliable** | Immutable artifacts, governed atomic publication, rollback/restatement, security/side-effect guards. | Zero stale/wrong artifact/snapshot promotes; full lineage, audit, proactive monitors. | Continuous improvement via incidents, drift, mutation/chaos tests. |

Do not try to deploy a massive DQ platform before nailing down **grain, expected sources, mandatory rules, and process exit codes**. One focused rule measured at the right scope with clear ownership and hard release enforcement beats ten dashboards shouting “100% PASS” while checkers sit broken.

### 31.1. Suggested Learner Mini-Project

Build in an isolated test repository with zero production data:

1. Build a `payment fixture` with at least 8 receipts, one exact retry, one revision correction, and two invalid events.
2. Write a Java or SQL reference transformation outputting curated and quarantine targets with stable business keys.
3. Build an **independent** expected oracle and SQL assertions catching missing/extra keys, per-key amounts, and routing coverage.
4. Build a Java quality gate driven by an expected-rule registry; add tests for `MISSING_RESULT` and `CHECK_ERROR`.
5. Configure CI jobs with Java and a PostgreSQL service container; verify mutating one amount turns the workflow **red**.
6. Simulate a missing bank source at runtime: code CI **may remain green**, while data publication stays **blocked**.
7. Simulate upstream backfill and rerun: create a new candidate snapshot, preserve the historical SLA miss, and promote only past verified attestation.
8. Write a summary report capturing code digest, policy version, input/output snapshots, rule verdicts, business impact, and release decision.

**Completion criteria:** the system blocks both a buggy transformation **and** a missing live source, distinguishes checker outages from confirmed data errors, leaks zero PII, and produces zero duplicate side effects on replay.

## Key Takeaways

- **A green CI build never guarantees production data quality.** CI verifies code, schemas, and contracts on fixtures; runtime DQ verifies live sources and snapshots.
- **Deploying code, materializing candidates, and publishing datasets are three separate events.** Only promotion past verified gates exposes data to serving consumers.
- **Expected-source and expected-mandatory-rule registries define denominators**; counting only observed sources/rules produces fake 100% pass rates.
- **`CHECK_ERROR`, `PENDING`, and `MISSING_RESULT` are not confirmed data failures—nor are they PASS.** Release gates must hold/block while preserving evidence.
- **A bare SQL `SELECT` returning defects will not fail CI.** Use `RAISE EXCEPTION` assertions, propagate exit codes, and never waive mandatory jobs.
- **Compare at matching grain and revision.** 1,020 physical receipts may represent just 1,000 logical IDs; accurate aggregate sums never prove per-key accuracy.
- **Atomic snapshot promotion, signed attestations, and scoped IAM** guard against shipping wrong artifacts, snapshots, or policies while holding last-known-good snapshots safely.
- **Shadow/canary rollouts, rollbacks, restatements, and replays must guard side-effect idempotency.** Kafka transactions alone do not span external payment APIs.
- **Never rewrite historical SLA status** when late backfills arrive; active privacy/erasure gates override all passing technical DQ scores.
- Within `DATA_QUALITY`, trustworthy CI/CD connects **build → verification → conditional promotion → observability → incident recovery** grounded in **completeness, validity, accuracy, consistency, uniqueness, and timeliness** with auditable proof.