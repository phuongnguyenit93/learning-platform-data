# Regression Testing with Verified Data Snapshots

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain **data quality regression testing** and the role of a **verified/golden snapshot** when updating parsers, rules, SQL, Java, schemas, or pipelines.
2. Separate **immutable input data**, **independently verified expected results**, **new execution outputs**, **discrepancy evidence**, and **change acceptance decisions**.
3. Design a **versioned manifest** for snapshots covering source identity, scope, grain, cutoff, schema/parser/reference versions, record inventory, checksums, approvers, coverage, and replay limits.
4. Test **true PASS, true FAIL, false negative, false positive, unexecuted rules, duplicated results, out-of-scope outputs, missing evidence, and version-induced semantic shifts**.
5. Use **PostgreSQL** to reconcile **expected record–rule pairs** against new results using `LEFT JOIN`, `GROUP BY`, duplicate detection, state comparison, denominator checks, and discrepancy logging.
6. Use **Java 17+** to implement an immutable-identity comparator that preserves individual emissions rather than overwriting them, detecting missing, duplicate, and erroneous outcomes.
7. Choose **exact comparison** vs. **rule-governed semantic comparison** for decimals, timestamps, array order, JSON null, Unicode, and backward-compatible schema changes.
8. Build **CI/release gates**, mutation tests, boundary suites, intentional-regression workflows, approval-based baseline updates, and point-in-time reproducibility.
9. Protect sensitive data in golden snapshots and define retention, access controls, isolated environments, and audits for test decisions.

**Context:** This lesson belongs to the **Quality Testing** chapter of the **DATA_QUALITY** module. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, practicing profiling, rules/metrics, anomaly detection, defective-record handling, and pipeline monitoring via **SQL/Java**. Specifically, this lesson focuses on using **verified data snapshots** to detect when a software change alters prior quality outcomes.

> **Core Idea:** "Golden" means **expectations and sources verified under a specific scope and method**, **not** that all data is clean. A good snapshot intentionally contains known defective records and labeled ambiguous cases; regression must expose **dropped rules, altered verdicts, or shifted denominators** even when the job reports SUCCESS.

## 1. Scenario: Same 18 Result Rows, Yet Three Hidden Regressions

Operations validates six order records `O-001` through `O-006` using three mandatory rules:

- `CUSTOMER_REQUIRED` — customer code is present and non-empty.
- `AMOUNT_NONNEGATIVE` — monetary amount in minor units is a non-negative integer.
- `CURRENCY_ALLOWED` — currency belongs to `VND` or `USD` per sample policy.

In the approved **golden snapshot**, the system expects **6 × 3 = 18 record–rule pairs**, with 15 known PASS and 3 known FAIL outcomes:

| Record | Customer | Amount (minor units) | Currency | Expected Conclusion |
| --- | --- | ---: | --- | --- |
| O-001 | C-01 | 1,000 | VND | 3 PASS |
| O-002 | SQL NULL | 1,200 | VND | CUSTOMER_REQUIRED FAIL |
| O-003 | C-03 | -50 | VND | AMOUNT_NONNEGATIVE FAIL |
| O-004 | C-04 | 200 | XYZ | CURRENCY_ALLOWED FAIL |
| O-005 | C-05 | 700 | USD | 3 PASS |
| O-006 | C-06 | 900 | VND | 3 PASS |

After optimizing the Java validator, a candidate build emits **18 rows** — matching the golden count. However:

1. `O-002/CUSTOMER_REQUIRED` flipped from **FAIL to PASS** (**false negative**).
2. `O-005/CURRENCY_ALLOWED` **produced no result** because an executor branch was skipped.
3. `O-001/CUSTOMER_REQUIRED` was **emitted twice** due to a non-idempotent retry, offsetting the exact missing row count.

```text
Expected record-rule pairs = 18
Candidate emitted rows     = 18
Candidate distinct pairs   = 17
Missing pairs              = 1
Duplicate pair keys        = 1
Outcome mismatches         = 1
```

Superficial checks may report green:

```text
candidate process exit code = 0
expected row count          = 18
actual row count            = 18
parser errors               = 0
```

Yet **the regression gate must FAIL**. A bare `COUNT(*)` cannot catch **one missing + one duplicate canceling out**, and an aggregate quality score cannot pinpoint which specific record/rule changed.

### 1.1. Why Do Golden Snapshots Need Defective Records?

If a snapshot holds only six valid records, a completely disabled validator returning PASS for everything still passes naive checks. A strong regression suite requires:

- **Positive cases:** valid records are properly accepted.
- **Negative cases:** known defects remain reliably caught.
- **Boundary cases:** exact threshold, near threshold, null, empty, overflow, Unicode, timezone, duplicate keys.
- **Unknown/unready cases:** unfinalized references, missing sources, parser errors; never coerced into PASS or FAIL without evidence.

A golden snapshot **does not prove by itself that business policy is universally right**. It serves as a **sourced, versioned, scoped expectation baseline** that must undergo controlled review and updates whenever the contract genuinely evolves.

## 2. What Exactly Is a "Verified Data Snapshot"?

In this lesson, a **verified snapshot** is a traceable testing unit containing:

1. **Input snapshot:** source documents/rows/files frozen at a specific point in time/cutoff, with clear identifiers and versions.
2. **Source manifest:** authoritative inventory of required partitions/files/record identities, expected scope/grain, counts, and evidence.
3. **Expected rule manifest:** catalog of mandatory/optional rules, versions, applicability, verification methods, comparators, thresholds, and data/reference versions.
4. **Reviewed oracle:** expected results **verified independently** of the candidate under test; may include PASS, FAIL, evidenced NOT_APPLICABLE, and REVIEW_REQUIRED.
5. **Integrity/approval metadata:** digest and representation version, reviewer/approval workflow, timestamp, retention rules, and permissions.
6. **Replay contract:** instructions to rerun parsers, SQL/Java, reference lookups, clocks, timezones, seeds, and environments consistently for meaningful comparison.

### 2.1. Snapshot Is Not Backup

| Concept | Primary Purpose | Insufficient for Regression Without |
| --- | --- | --- |
| Raw backup | Restore bytes after outages | Expected outputs/oracle, policy, scope |
| Database dump | Point-in-time table copy | Source versions, reference state, exact semantic contract |
| Golden input snapshot | Freeze test inputs | Expected rule outcomes |
| Golden output snapshot | Freeze expected results | Independent sourcing, review, correctness proof |
| Verified regression package | Input + expected manifest/oracle + evidence/approval | May still require environment/resources to replay |
| Production monitoring baseline | Track live trends/drift | Does not replace exact record–rule fixture reconciliation |

**Never call a fresh output "golden" merely because it ran cleanly.** Generating baselines from the same buggy code and comparing against itself merely proves both runs share identical bugs.

### 2.2. What Does "Verified" Mean?

A golden package requires a **scoped attestation**:

```text
Golden package G1:
  Source rows/versions: reviewed against producer manifest
  Required rules: approved policy v3
  Expected results: reviewed by steward + independent check
  Reference data: ref-currency-v2, ref-customer-v5
  Transform/parser build: known and archived
  As-of: 2026-12-09T23:00:00Z
  Evidence integrity: verified against trusted manifest
  Coverage: 6/6 source records, 18/18 required pairs
  Approval: REVIEWED / APPROVED_FOR_REGRESSION
```

A snapshot sitting on a local disk **without a trusted checksum or human-reviewed expected outcomes** is a **useful fixture**, not a formal **attestation**. In the SQL demo below, integrity is labeled **`DEMO_NOT_CRYPTO_VERIFIED`** so a string reference never masquerades as cryptographic proof of raw bytes.

### 2.3. "Golden" Can Contain Defective Source Data

Our golden set includes O-002 missing customer, O-003 negative amount, and O-004 currency XYZ. These faults remain **intentionally** to verify that the engine **never misses them**. Calling it "verified" means **expected conclusions for those defects were confirmed**, not that errors were scrubbed from inputs.

## 3. Objects and Boundaries of a Regression Run

```mermaid
flowchart TD
    A["Frozen input + source manifest G1"] --> B["Expected applicable rules R-v3"]
    B --> C["Independent reviewed oracle"]
    A --> D["Candidate parser + SQL/Java DQ engine"]
    B --> D
    C --> E["Canonical expectation ledger"]
    D --> F["Actual result emissions + artifacts"]
    E --> G["Expected-to-actual reconciliation"]
    F --> G
    G --> H{"Missing, duplicate, mismatch, version/evidence gap?"}
    H -->|"Yes"| I["REGRESSION_FAIL + diffs/owner"]
    H -->|"No"| J["Review scope/coverage/security gates"]
    J --> K{"All required gates verified?"}
    K -->|"No"| I
    K -->|"Yes"| L["REGRESSION_PASS_PENDING_RELEASE_APPROVAL"]
```

Objects to separate:

| Object | Suggested Identity | Nature |
| --- | --- | --- |
| Golden package | `golden_id+golden_version` | Approved input/oracle bundle; never silently mutated |
| Source record version | `source_namespace+record_id+record_version` | Unit of data being evaluated |
| Rule expectation | `golden_id+rule_id+scope_key` | Required rule/version and expected outcome |
| Candidate build | `commit_sha+build_digest+rule_bundle_version` | Artifact under evaluation |
| Regression run | `test_run_id` | Single evaluation of candidate on golden |
| Execution attempt | `test_run_id+attempt_id` | Retry/crash/timeout unit, not a source record |
| Actual emission | `test_run+source_key+rule_key+attempt` | May repeat on replay; retained to catch duplicates |
| Reconciliation diff | `test_run+source_key+rule_key+diff_type` | Missing, extra, or mismatched outcome/metric/evidence |
| Release decision | `candidate+golden-set+policy+approval` | Deployment gate; does not auto-publish |

**A passing regression test** only proves compatibility between the candidate and **the selected golden suite and contract**. It does not guarantee future production traffic stays clean or bug-free outside test coverage.

## 4. Locking Grain and Expected Catalog Before Comparing Results

### 4.1. Never Use `COUNT(*)` in Place of Source Identity

Here, each record belongs to an explicit source version:

```text
(golden_id, source_system, source_record_id, source_version)
```

Each required rule outcome per record keys on:

```text
(test_run_id, source_record_id, source_version,
 rule_id, rule_scope_key)
```

When events contain multiple line items or rules evaluate whole windows, embed the **exact grain** in `scope_key`, e.g., `items/0`, `partition/day`, `group_key`, or `window_id`. **Never force window-level rules into one row per record** when business logic evaluates sets.

### 4.2. "All Records Present" Differs from "All Rules Executed"

A pipeline might read all 6 orders yet run only 2 of 3 required rules:

```text
source_record_coverage = 6 / 6
expected_rule_pair_coverage = 12 / 18
```

If a rule is dropped from code, the actual table contains zero rows for it; a test querying only actual outputs with `GROUP BY rule_id` **cannot detect which rule vanished**. Always start from the **approved expected-rule manifest** and `LEFT JOIN` actuals.

### 4.3. Never Default Unrun Evaluators to `NOT_APPLICABLE`

`NOT_APPLICABLE` is valid only with **scope/applicability evidence** (e.g., a country-specific rule restricted to country A). Timed-out, disabled, unreferenced, or skipped rules are **not** N/A:

```text
NOT_EVALUATED       -> no result emitted
EVALUATION_ERROR    -> technical failure during checking
REFERENCE_NOT_READY -> incomplete dependency
REVIEW_REQUIRED     -> requires manual verification
NOT_APPLICABLE      -> proven out-of-scope per policy
PASS                -> measured and satisfied
FAIL                -> measured and violated
```

In regression, if golden expects `PASS` while candidate emits `EVALUATION_ERROR`, conclude **equivalence unproven**, never "provisional PASS." If golden expects technical errors to test fault handling, assert the **exact error class** rather than mislabeling infra faults as data errors.

## 5. What Must Be Pinned for Semantically Identical Replays

| Factor | Why Results Could Shift | Control |
| --- | --- | --- |
| Raw source bytes / object versions | Bytes/values alter after backfills | Immutable refs/digests |
| Source manifest | Missing partitions/records shift denominators | Signed/approved expected scope |
| Schema / decoder version | Null, default, duplicate-key meanings change | Parser build + contract |
| Rule ID / version / parameters | Logic and thresholds evolve | Rule manifest, fingerprints |
| Reference dataset version | Customer/currency lookups change | Pinned reference snapshot, as-of |
| Evaluation clock | Freshness and cutoffs move | Frozen clock / injected time |
| Timezone / calendar | Date partitions, DST, business days shift | Explicit timezone and calendar version |
| Normalization / canonicalization | Unicode, whitespace, currency scales shift | Canonicalization version |
| Sampling seed / frame | Random subsets shift per run | Seed, frame, weights, or full census |
| Sorting and iteration | Output row order is unstable | Key-based comparison, not row order |
| Concurrency / retries | Duplicate or missing emissions | Idempotent keys and attempt ledgers |
| Tolerances | ±0.01 differs from ±0.1 | Exact comparator policy version |
| Infrastructure / runtime | Collation/library semantics vary | Build, DB engine version, and locale |
| Sensitive-data masking | Tokenization changes values | Versioned privacy/masking policy |

### 5.1. Never Use `CURRENT_DATE` as a Fixed Baseline

A rule like:

```sql
-- Anti-pattern in regression fixtures:
WHERE received_at >= CURRENT_DATE - INTERVAL '7 days'
```

will scan **a different window** on any different day. Pass explicit `evaluation_as_of` or a **frozen reference clock**, logging the exact timestamp in test evidence.

### 5.2. Never Query "Latest" Reference

If golden pinned `customer-reference-v5` while candidate queries v6, diffs can arise from **reference changes** rather than code regressions. For **compatibility checks**, pin identical snapshots. To test **reference upgrades**, write a **dedicated migration test** with approved expected outcome shifts.

### 5.3. Never Mistake Checksums for Business Validation

SHA-256 proves raw bytes match an expected digest **from a trusted authority**, not that customer IDs or amounts are valid. A snapshot with a matching digest can still contain deliberate errors. Combine **integrity assurance** with **semantic oracles**.

## 6. Workflow for Building and Approving Golden Snapshots

Never run a new build and blindly dump all outputs as expectations. Separate **data sourcing**, **expectation definition**, and **formal approval**.

### 6.1. Choosing Sources and Coverage Scope

List target risks upfront:

| Risk | Cases Needed in Golden |
| --- | --- |
| Missing / NULL | Missing field, explicit NULL, blank string, empty array |
| Invalid type / domain | Negatives, numeric strings, unsupported currencies, bad timestamps |
| Inaccuracy | Multiplied join quantities, wrong unit prices, missing reference IDs |
| Inconsistency | Header total ≠ line sums, cross-field contradictions |
| Duplicates | Duplicate source records/versions, duplicate business keys, retry emissions |
| Timeliness | Late events, missing periods, future timestamps, expired references |
| Parser / structure | Unicode normalization, nested arrays/maps, duplicate JSON keys |
| Operational | Worker timeouts, reference outages, failed evidence uploads, partial retries |
| Security | PII payloads, oversized/malicious strings, access controls, retention |

**Never include only "happy path" records.** Curate **historical regression bugs**, extreme values, and purposeful negative cases. Use controlled synthetic/anonymized records for rare boundaries without holding production PII indefinitely.

### 6.2. Capturing Authoritative Snapshots

1. Lock `source_snapshot_id`, cutoff, partitions/files, expected record identities, and versions.
2. Verify **source completeness** against independent manifests/delivery ledgers, not just `COUNT(*)` on ingested tables.
3. Persist source refs and exact byte digests alongside parser/decoder versions and raw representations.
4. Classify sensitive fields, ACLs, retention periods, and replay constraints.
5. With CDC/PATCH streams, materialize **full snapshots** honoring operation semantics prior to whole-record rules.

### 6.3. Building Independent Oracles

Verified expectations can come from:

- Business / data stewards reviewing sampled cases and recording rationale.
- An **independent calculation** via an alternate SQL or Java implementation with diff reviews.
- Versioned authoritative reference snapshots.
- Specification-derived boundary designs with pre-computed expectations.
- Proven mathematical invariants per grain.

**Avoid circular oracles:** running Implementation A to produce outputs and grading Implementation B against A **without validating A**. Both can share the same parser bug, stale reference, or counting flaw. Pair **human-reviewed exceptions, alternate-path cross-checks, and mutation tests**.

### 6.4. Recording Who and How Expectations Were Verified

A record-level oracle should include:

```json
{
  "golden_id": "G1",
  "source_record_id": "O-002",
  "source_version_id": "V1",
  "rule_id": "CUSTOMER_REQUIRED",
  "rule_version": "3.0.0",
  "expected_outcome": "FAIL",
  "expected_reason_code": "MISSING_CUSTOMER",
  "review_method": "SOURCE_FIELD_REVIEW",
  "reviewer_ref": "restricted:review/team-data-steward",
  "approval_ref": "restricted:approval/G1-v1",
  "source_evidence_ref": "restricted:raw/G1/O-002/V1"
}
```

**Never fabricate reviewer signatures or digests.** The SQL fixture ahead uses `approval_state='DEMO_ONLY'` to demonstrate reconciliation while clearly distinguishing it from a **production attestation pipeline**.

### 6.5. Locking Golden Packages Post-Approval

Approved golden packages must be **immutable or append-only versioned**. When an oracle defect surfaces later:

```text
G1 v1 -> approved, later found wrong expectation
G1 v2 -> corrected expectation, reviewed, with supersedes
G1 v1 -> retained as historical evidence under retention policy
```

Never edit `golden.csv` in place so today's CI compares against a silently altered baseline from yesterday without ID/version bumps and approvals.

## 7. Comparison Modes to Support

### 7.1. Exact Comparison by Key and Outcome

For deterministic rules over frozen inputs/references, assert:

```text
expected source-record key set == observed key set
expected required rule key set == actual distinct rule key set
exactly one settled result per logical key
expected outcome == actual outcome
expected reason code == actual reason code
expected metric unit and comparator == actual
evidence exists and corresponds to same source/rule/version
```

**Never enforce physical row order** when results carry set grain. When outputs represent an **ordered sequence**, ordering itself is part of the grain; persist ordinals and compare them explicitly.

### 7.2. Multiset/Bag Comparison Without Dropping Duplicates

SQL tables follow **bag semantics**. Applying `DISTINCT` upfront hides errors:

```text
golden:   [A, B, C]
actual:   [A, A, C]
COUNT:    3 vs 3
DISTINCT: 3 vs 2
```

At record–rule grain, duplicates vanish if loaded straight into `Map<RuleKey, Result>` because later keys **overwrite** earlier entries. Check emission **multiplicity** before reducing to maps.

### 7.3. Canonicalize Before Comparing — Under Explicit Versions

| Attribute | Exact Byte Comparison? | Canonical / Semantic Comparison? |
| --- | --- | --- |
| Source raw file | Yes when goal is byte fidelity | Cannot replace raw integrity checks |
| JSON object key order | May vary for identical object | Sort keys per canonicalization version |
| JSON array order | Usually meaningful | Preserve ordinal when contract is ordered |
| SQL NULL vs. JSON null | Different parse semantics | Distinguish presence/type; never collapse blindly |
| Unicode strings | NFC/NFD bytes differ | Normalize strictly per field contract |
| Whitespace | Can be significant in names/IDs | Trim/collapse **only when rules authorize** |
| Decimals 1.0 vs. 1.00 | Differ in bytes | Compare numerically if scale is irrelevant |
| Currency | 100 USD and 100 VND are unequal | Compare within identical currency/minor unit/version |
| Timestamp | Same instant in different offsets | Compare instant or local calendar per contract |
| Volatile metadata fields | May vary across serializer runs | Ignore **explicitly allowlisted** fields only |
| Generated run ID | Changes on every execution | Map to test context without erasing lineage |

**Avoid over-normalization.** For instance, `"A B"` and `"AB"` may be distinct business keys; stripping spaces solely to reduce diffs turns real data errors into false PASSes.

### 7.4. Tolerated Numeric Comparisons Require Explicit Budgets

For **monetary minor units**, prefer **exact integer comparisons**. For statistical/floating-point algorithms with bounded approximations, specify:

\[
|a-e| \le \max(\varepsilon_{\mathrm{abs}},
   \varepsilon_{\mathrm{rel}}\cdot |e|).
\]

Here `a` is actual and `e` is expected. Tolerances require **approval by unit and purpose**; never slap `±1%` across monetary amounts. Wide tolerances mask serious bugs, while zero tolerance on non-associative parallel floating-point sums induces flaky tests.

### 7.5. Distinguishing Compatible Changes from True Regressions

Some shifts are **intentional**:

```text
Rule CUSTOMER_REQUIRED v3 -> v4:
  country-specific exemption added
  expected outcome for selected records changes
```

Do not treat every diff as a bug, yet **never auto-approve diffs** either. Maintain:

- **Compatibility runs:** fixed rules/references/cutoffs verifying candidates do not alter outcomes unexpectedly.
- **Migration runs:** testing updated rules against **new versioned** golden expectations with an approved change allowlist.
- **Shadow runs:** executing both implementations side by side on identical sources and reviewing metric/record diffs ahead of rollout.

**Passing tests** on a new golden package do not prove the new golden package is right. Audit every expected change, especially whenever FAIL counts drop.

## 8. Designing Coverage and Limits for Regression Snapshots

### 8.1. Coverage Uses Multiple Denominators

Never conflate these metrics:

\[
\mathrm{SourceCoverage}
=\frac{\#\mathrm{captured\ expected\ source\ versions}}
{\#\mathrm{expected\ source\ versions}},
\]

\[
\mathrm{RulePairCoverage}
=\frac{\#\mathrm{expected\ pairs\ with\ conclusive\ actual}}
{\#\mathrm{expected\ applicable\ record-rule\ pairs}},
\]

\[
\mathrm{GoldenCaseCoverage}
=\frac{\#\mathrm{approved\ test\ cases\ executed}}
{\#\mathrm{approved\ applicable\ test\ cases}}.
\]

If 18 rows emit across only 17 distinct pairs, **pair coverage must never report 100%**. If a source record is missing, computing `RulePairCoverage` over **actual source rows** corrupts the denominator; anchor it on the **expected source frame**.

### 8.2. Risk-Based Suites vs. Statistical Population Estimates

A 6-record or few-thousand-row edge fixture is **not a random sample representing production traffic**. It excels at catching **known regressions and contract breaches**, yet **cannot support claims** like "production defect probability < 0.1%" simply because golden tests pass.

Estimating population error rates requires a dedicated **sampling frame, selection design, sample size, weights, uncertainty bounds, and source completeness**, pairing regression suites with profiling, production monitoring, and statistical drift controls.

### 8.3. Mutation Testing the Regression Suite Itself

Before trusting your suite, **deliberately inject faults**:

- Delete one required rule result.
- Flip one expected FAIL to PASS.
- Duplicate an emission via retry.
- Nudge an amount right across a threshold.
- Swap reference versions.
- Drop a source partition.
- Permute array order in an order-sensitive rule.
- Emit `NOT_APPLICABLE` lacking applicability proof.

A solid suite must **FAIL and pinpoint exact source/rule/paths**, not merely nudge a summary ratio.

## 9. PostgreSQL: Storing Golden Packages, Sources, and Required Rule Manifests

Queries below target **PostgreSQL**. Fixtures use golden package `G1` and regression run `T1`. Strings prefixed `restricted:...` are **illustrative pointers**, not live object storage paths with verified digests. Never mark a package `APPROVED` solely because SQL ran cleanly; production byte verification and approvals belong to separate governance workflows.

### 9.1. Manifest and Run Metadata Tables

```sql
CREATE TABLE dq_reg_golden_packages (
    golden_id                 TEXT PRIMARY KEY,
    source_snapshot_ref       TEXT NOT NULL,
    source_manifest_ref       TEXT NOT NULL,
    source_schema_version     TEXT NOT NULL,
    rule_manifest_version     TEXT NOT NULL,
    reference_snapshot_ref    TEXT NOT NULL,
    parser_contract_version   TEXT NOT NULL,
    canonicalization_version  TEXT NOT NULL,
    evaluation_as_of          TIMESTAMPTZ NOT NULL,
    expected_source_record_n  INTEGER NOT NULL
        CHECK (expected_source_record_n > 0),
    approved_state            TEXT NOT NULL
        CHECK (approved_state IN (
            'DEMO_ONLY','REVIEWED','APPROVED','REVOKED'
        )),
    integrity_state           TEXT NOT NULL
        CHECK (integrity_state IN (
            'DEMO_NOT_CRYPTO_VERIFIED',
            'VERIFIED','FAILED','EXPIRED'
        )),
    approval_ref              TEXT,
    created_at                TIMESTAMPTZ NOT NULL,
    CHECK (
        approved_state <> 'APPROVED'
        OR approval_ref IS NOT NULL
    )
);

CREATE TABLE dq_reg_test_runs (
    test_run_id             TEXT PRIMARY KEY,
    golden_id               TEXT NOT NULL
        REFERENCES dq_reg_golden_packages(golden_id),
    candidate_build         TEXT NOT NULL,
    candidate_rule_bundle   TEXT NOT NULL,
    test_mode               TEXT NOT NULL
        CHECK (test_mode IN (
            'COMPATIBILITY','MIGRATION','SHADOW'
        )),
    test_started_at         TIMESTAMPTZ NOT NULL,
    test_finished_at        TIMESTAMPTZ,
    execution_state         TEXT NOT NULL
        CHECK (execution_state IN (
            'CREATED','RUNNING','FINISHED',
            'FAILED_EXECUTION'
        ))
);
```

**Separate `execution_state` from regression decisions:** `FINISHED` means only that the evaluator completed; it never implies outputs match golden. In our fixture, `T1` reaches `FINISHED` while yielding **`REGRESSION_FAIL`**.

### 9.2. Expected Source Records Table

```sql
CREATE TABLE dq_reg_expected_sources (
    golden_id           TEXT NOT NULL
        REFERENCES dq_reg_golden_packages(golden_id),
    source_record_id    TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    raw_payload         JSONB NOT NULL
        CHECK (jsonb_typeof(raw_payload) = 'object'),
    raw_evidence_ref    TEXT NOT NULL,
    PRIMARY KEY (
        golden_id, source_record_id, source_version_id
    )
);
```

This models **one source record version = one JSON object**, verified against the source manifest. Batch partitions/files require an **expected files/partitions** table verified prior to record checks. Here `O-001` is the stable golden source ID; `raw_payload->>'order_id'` must still be verified against envelope ID/version rather than letting payloads override envelopes silently on conflict.

### 9.3. Required Rules Stored Separately from Actual Outputs

```sql
CREATE TABLE dq_reg_expected_rules (
    golden_id            TEXT NOT NULL
        REFERENCES dq_reg_golden_packages(golden_id),
    rule_id              TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    required             BOOLEAN NOT NULL DEFAULT TRUE,
    applies_to           TEXT NOT NULL,
    evaluation_mode      TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS','SAMPLE','WINDOW'
        )),
    expected_metric_unit TEXT,
    PRIMARY KEY (golden_id, rule_id)
);
```

Here all three rules use **FULL_CENSUS / ALL_RECORDS**. Rules whose `applies_to` targets specific countries, payment types, or windows require **expected applicability records**; never omit a rule from the matrix simply because a candidate didn't emit it.

### 9.4. Expected Outcomes Independent of Candidate

```sql
CREATE TABLE dq_reg_expected_outcomes (
    golden_id          TEXT NOT NULL,
    source_record_id   TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    rule_id            TEXT NOT NULL,
    rule_version       TEXT NOT NULL,
    expected_outcome   TEXT NOT NULL
        CHECK (expected_outcome IN (
            'PASS','FAIL','NOT_APPLICABLE',
            'REVIEW_REQUIRED'
        )),
    expected_reason_code TEXT,
    oracle_evidence_ref  TEXT NOT NULL,
    review_method        TEXT NOT NULL,
    PRIMARY KEY (
        golden_id, source_record_id,
        source_version_id, rule_id
    ),
    FOREIGN KEY (
        golden_id, source_record_id, source_version_id
    ) REFERENCES dq_reg_expected_sources(
        golden_id, source_record_id, source_version_id
    ),
    FOREIGN KEY (golden_id, rule_id)
        REFERENCES dq_reg_expected_rules(golden_id, rule_id),
    CHECK (
        expected_outcome <> 'FAIL'
        OR NULLIF(BTRIM(expected_reason_code),'') IS NOT NULL
    )
);
```

**Oracle evidence ref** links to reviews/approvals, though sample SQL doesn't validate signatures. Production enforces matching `rule_version` against the expected rule manifest and complete `expected_outcomes` across required pairs using reconciliation finalizers beyond basic CHECKs.

### 9.5. Actual Emissions Preserve Duplicates Intact

```sql
CREATE TABLE dq_reg_actual_emissions (
    test_run_id        TEXT NOT NULL
        REFERENCES dq_reg_test_runs(test_run_id),
    emission_id        TEXT NOT NULL,
    source_record_id   TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    rule_id            TEXT NOT NULL,
    rule_version       TEXT NOT NULL,
    actual_outcome     TEXT NOT NULL
        CHECK (actual_outcome IN (
            'PASS','FAIL','NOT_APPLICABLE',
            'EVALUATION_ERROR','REFERENCE_NOT_READY',
            'REVIEW_REQUIRED'
        )),
    actual_reason_code TEXT,
    attempt_id         TEXT NOT NULL,
    evidence_ref       TEXT,
    evaluated_at       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (test_run_id, emission_id),
    CHECK (
        actual_outcome NOT IN ('PASS','FAIL')
        OR NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    )
);
```

**Why omit an FK pointing directly at expected outcomes?** We deliberately want to capture **unrecognized source IDs, unexpected rule IDs, version mismatches, and extra rows** rather than blocking them before audit. Final settled tables can enforce unique keys with idempotent compare-on-conflict, whereas the **emission/attempt ledger must reveal everything the worker emitted**.

## 10. PostgreSQL: Building the Six-Record Golden Fixture

### 10.1. Golden Package and Test Run

```sql
INSERT INTO dq_reg_golden_packages (
    golden_id, source_snapshot_ref, source_manifest_ref,
    source_schema_version, rule_manifest_version,
    reference_snapshot_ref, parser_contract_version,
    canonicalization_version, evaluation_as_of,
    expected_source_record_n, approved_state,
    integrity_state, approval_ref, created_at
) VALUES (
    'G1','restricted:raw-snapshot/G1-v1',
    'restricted:source-manifest/G1-v1',
    'orders-schema-v2','rules-v3',
    'restricted:references/G1-ref-v2',
    'parser-v4','canonical-v2',
    TIMESTAMPTZ '2026-12-09 23:00:00+00',
    6,'DEMO_ONLY','DEMO_NOT_CRYPTO_VERIFIED',NULL,
    TIMESTAMPTZ '2026-12-09 23:05:00+00'
);

INSERT INTO dq_reg_test_runs (
    test_run_id, golden_id, candidate_build,
    candidate_rule_bundle, test_mode,
    test_started_at, test_finished_at, execution_state
) VALUES (
    'T1','G1','candidate-build-042',
    'rules-v3','COMPATIBILITY',
    TIMESTAMPTZ '2026-12-10 00:10:00+00',
    TIMESTAMPTZ '2026-12-10 00:10:10+00',
    'FINISHED'
);
```

In production, release-grade assertions require **promoting packages to APPROVED and integrity VERIFIED through proper workflows**, never releasing based on `DEMO_ONLY` fixtures.

### 10.2. Six Source Record Versions

```sql
INSERT INTO dq_reg_expected_sources (
    golden_id, source_record_id, source_version_id,
    raw_payload, raw_evidence_ref
) VALUES
('G1','O-001','V1',
 '{"order_id":"O-001","customer_id":"C-01",
   "amount_minor":1000,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-001/V1'),
('G1','O-002','V1',
 '{"order_id":"O-002","customer_id":null,
   "amount_minor":1200,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-002/V1'),
('G1','O-003','V1',
 '{"order_id":"O-003","customer_id":"C-03",
   "amount_minor":-50,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-003/V1'),
('G1','O-004','V1',
 '{"order_id":"O-004","customer_id":"C-04",
   "amount_minor":200,"currency":"XYZ"}'::jsonb,
 'restricted:raw/G1/O-004/V1'),
('G1','O-005','V1',
 '{"order_id":"O-005","customer_id":"C-05",
   "amount_minor":700,"currency":"USD"}'::jsonb,
 'restricted:raw/G1/O-005/V1'),
('G1','O-006','V1',
 '{"order_id":"O-006","customer_id":"C-06",
   "amount_minor":900,"currency":"VND"}'::jsonb,
 'restricted:raw/G1/O-006/V1');

INSERT INTO dq_reg_expected_rules (
    golden_id, rule_id, rule_version,
    required, applies_to, evaluation_mode,
    expected_metric_unit
) VALUES
('G1','CUSTOMER_REQUIRED','3.0.0',TRUE,
 'ALL_RECORDS','FULL_CENSUS','BOOLEAN'),
('G1','AMOUNT_NONNEGATIVE','2.1.0',TRUE,
 'ALL_RECORDS','FULL_CENSUS','BOOLEAN'),
('G1','CURRENCY_ALLOWED','2.0.0',TRUE,
 'ALL_RECORDS','FULL_CENSUS','BOOLEAN');
```

**To harden schemas further:** capture country/tenant, source partition/version, and stable record grain; bind `rule_version`/`reference_snapshot` to expected outcomes. Storing only `rule_id` and state in a flat CSV loses context once rules evolve.

### 10.3. Golden Expected Outcomes Are a Reviewed List

The entries below are **authored manually** as fixtures rather than **computed by the candidate validator**.

```sql
INSERT INTO dq_reg_expected_outcomes (
    golden_id, source_record_id, source_version_id,
    rule_id, rule_version,
    expected_outcome, expected_reason_code,
    oracle_evidence_ref, review_method
)
SELECT
    'G1', v.source_id, 'V1',
    v.rule_id,
    CASE v.rule_id
        WHEN 'CUSTOMER_REQUIRED' THEN '3.0.0'
        WHEN 'AMOUNT_NONNEGATIVE' THEN '2.1.0'
        ELSE '2.0.0'
    END AS rule_version,
    v.outcome, v.reason,
    'restricted:oracle/G1/'
        || v.source_id || '/' || v.rule_id,
    'INDEPENDENT_REVIEWED_FIXTURE'
FROM (VALUES
    ('O-001','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-001','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-001','CURRENCY_ALLOWED','PASS',NULL),

    ('O-002','CUSTOMER_REQUIRED','FAIL','MISSING_CUSTOMER'),
    ('O-002','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-002','CURRENCY_ALLOWED','PASS',NULL),

    ('O-003','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-003','AMOUNT_NONNEGATIVE','FAIL','NEGATIVE_AMOUNT'),
    ('O-003','CURRENCY_ALLOWED','PASS',NULL),

    ('O-004','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-004','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-004','CURRENCY_ALLOWED','FAIL','CURRENCY_NOT_ALLOWED'),

    ('O-005','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-005','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-005','CURRENCY_ALLOWED','PASS',NULL),

    ('O-006','CUSTOMER_REQUIRED','PASS',NULL),
    ('O-006','AMOUNT_NONNEGATIVE','PASS',NULL),
    ('O-006','CURRENCY_ALLOWED','PASS',NULL)
) AS v(source_id, rule_id, outcome, reason);
```

**Expected:** 18 rows, 15 PASS, 3 FAIL. `oracle_evidence_ref` in the fixture is a demo string, **not claiming** an actual human review or signed evidence file occurred; production must never stamp a review method without real workflow artifacts.

### 10.4. Verifying Golden Completeness Beyond Total Count 18

```sql
WITH expected_pairs AS (
    SELECT
        s.golden_id, s.source_record_id, s.source_version_id,
        r.rule_id, r.rule_version
    FROM dq_reg_expected_sources AS s
    JOIN dq_reg_expected_rules AS r
      ON r.golden_id = s.golden_id
     AND r.required
     AND r.applies_to = 'ALL_RECORDS'
     AND r.evaluation_mode = 'FULL_CENSUS'
    WHERE s.golden_id = 'G1'
)
SELECT
    p.source_record_id,
    p.rule_id,
    p.rule_version,
    e.expected_outcome
FROM expected_pairs AS p
LEFT JOIN dq_reg_expected_outcomes AS e
  ON e.golden_id = p.golden_id
 AND e.source_record_id = p.source_record_id
 AND e.source_version_id = p.source_version_id
 AND e.rule_id = p.rule_id
WHERE e.rule_id IS NULL
   OR e.rule_version IS DISTINCT FROM p.rule_version
ORDER BY p.source_record_id, p.rule_id;
```

**Expected:** zero rows. If the golden oracle misses a rule or holds a stale version, **never force the candidate to match an incomplete baseline**; fix via a reviewed new golden version rather than turning missing expectations into PASS.

## 11. PostgreSQL: Generating Candidate Output with Three Regressions

To simulate a buggy build, this section reads expected outcomes **strictly as a test-fixture generator** to inject faults; in real systems, `dq_reg_actual_emissions` is written by an **independent candidate validator running over raw snapshots**, never copied from the oracle. Selecting from the oracle below is strictly an **intentional fault-injection harness technique**, illegal in real golden-vs-candidate pipelines.

### 11.1. Candidate Emits 17 Logical Keys, Dropping One Required Result

```sql
INSERT INTO dq_reg_actual_emissions (
    test_run_id, emission_id, source_record_id,
    source_version_id, rule_id, rule_version,
    actual_outcome, actual_reason_code, attempt_id,
    evidence_ref, evaluated_at
)
SELECT
    'T1',
    'E-' || e.source_record_id || '-' || e.rule_id,
    e.source_record_id,
    e.source_version_id,
    e.rule_id,
    e.rule_version,
    CASE
        WHEN e.source_record_id = 'O-002'
         AND e.rule_id = 'CUSTOMER_REQUIRED'
            THEN 'PASS' -- Intentional regression: false negative.
        ELSE e.expected_outcome
    END,
    CASE
        WHEN e.source_record_id = 'O-002'
         AND e.rule_id = 'CUSTOMER_REQUIRED'
            THEN NULL
        ELSE e.expected_reason_code
    END,
    'A1',
    'restricted:actual/T1/'
        || e.source_record_id || '/' || e.rule_id,
    TIMESTAMPTZ '2026-12-10 00:10:04+00'
FROM dq_reg_expected_outcomes AS e
WHERE e.golden_id = 'G1'
  AND NOT (
      e.source_record_id = 'O-005'
      AND e.rule_id = 'CURRENCY_ALLOWED'
  );
```

**Expected:** 17 rows. Drops `O-005/CURRENCY_ALLOWED` and flips `O-002/CUSTOMER_REQUIRED` to PASS. Production systems also log **attempt diagnostics** when rules are skipped, yet even **without an attempt row**, reconciliation catches **missing expected pairs** against the manifest.

### 11.2. Candidate Re-Emits a Result Masking Total Row Count

```sql
INSERT INTO dq_reg_actual_emissions (
    test_run_id, emission_id, source_record_id,
    source_version_id, rule_id, rule_version,
    actual_outcome, actual_reason_code, attempt_id,
    evidence_ref, evaluated_at
) VALUES (
    'T1','E-RETRY-O-001-CUSTOMER_REQUIRED',
    'O-001','V1','CUSTOMER_REQUIRED','3.0.0',
    'PASS',NULL,'A2',
    'restricted:actual/T1/O-001/CUSTOMER_REQUIRED/retry',
    TIMESTAMPTZ '2026-12-10 00:10:05+00'
);
```

**Expected:** 18 total emission rows across only 17 distinct logical keys. **Emissions** capture raw candidate outputs; idempotent settled tables may merge content-identical retries into one logical row, yet tests must **still inspect raw attempts/multiplicity** where contracts forbid duplicate side effects.

### 11.3. Deceptive Row-Count-Only Check

```sql
SELECT
    (SELECT COUNT(*)
     FROM dq_reg_expected_outcomes
     WHERE golden_id = 'G1') AS expected_rows,
    (SELECT COUNT(*)
     FROM dq_reg_actual_emissions
     WHERE test_run_id = 'T1') AS actual_emissions,
    (SELECT COUNT(*)
     FROM (
         SELECT DISTINCT source_record_id,
                         source_version_id, rule_id
         FROM dq_reg_actual_emissions
         WHERE test_run_id = 'T1'
     ) AS x) AS actual_distinct_pairs;
```

**Expected:** `expected_rows=18`, `actual_emissions=18`, `actual_distinct_pairs=17`. A test checking only `expected_rows=actual_emissions` **falsely PASSes**.

## 12. PostgreSQL: Full Expected–Actual Audit per Rule Key

### 12.1. Preserving Multiplicity Before Selecting a Single Actual Outcome

Never filter with `ROW_NUMBER() ... WHERE rn=1` first and erase duplicates. Group actual emissions by logical key upfront:

```sql
CREATE VIEW dq_reg_actual_key_rollup AS
SELECT
    test_run_id,
    source_record_id,
    source_version_id,
    rule_id,
    COUNT(*) AS emission_n,
    COUNT(DISTINCT rule_version) AS distinct_rule_version_n,
    COUNT(DISTINCT actual_outcome) AS distinct_outcome_n,
    MIN(rule_version) AS min_rule_version,
    MAX(rule_version) AS max_rule_version,
    MIN(actual_outcome) AS min_actual_outcome,
    MAX(actual_outcome) AS max_actual_outcome,
    MIN(actual_reason_code) AS min_reason_code,
    MAX(actual_reason_code) AS max_reason_code,
    BOOL_AND(
        NULLIF(BTRIM(evidence_ref),'') IS NOT NULL
    ) AS all_have_evidence_ref,
    ARRAY_AGG(
        emission_id ORDER BY emission_id
    ) AS emission_ids
FROM dq_reg_actual_emissions
GROUP BY
    test_run_id, source_record_id,
    source_version_id, rule_id;
```

`MIN/MAX` here strictly detect variance within the same key. **When `emission_n > 1`, never treat MIN actual outcome as a "winning result" and mark it right**; duplicate/conflicting emissions require dedicated resolution.

### 12.2. View Comparing Every Expected Pair Against Actual Emissions

```sql
CREATE VIEW dq_reg_expected_actual_audit AS
WITH expected_pairs AS (
    SELECT
        t.test_run_id,
        t.golden_id,
        s.source_record_id,
        s.source_version_id,
        r.rule_id,
        r.rule_version AS required_rule_version
    FROM dq_reg_test_runs AS t
    JOIN dq_reg_expected_sources AS s
      ON s.golden_id = t.golden_id
    JOIN dq_reg_expected_rules AS r
      ON r.golden_id = t.golden_id
     AND r.required
     AND r.applies_to = 'ALL_RECORDS'
     AND r.evaluation_mode = 'FULL_CENSUS'
),
comparisons AS (
    SELECT
        p.*,
        e.expected_outcome,
        e.expected_reason_code,
        e.rule_version AS oracle_rule_version,
        a.emission_n,
        a.distinct_rule_version_n,
        a.distinct_outcome_n,
        a.min_rule_version,
        a.max_rule_version,
        a.min_actual_outcome,
        a.max_actual_outcome,
        a.min_reason_code,
        a.max_reason_code,
        a.all_have_evidence_ref,
        a.emission_ids,
        CASE
            WHEN e.rule_id IS NULL
                THEN 'GOLDEN_EXPECTATION_MISSING'
            WHEN e.rule_version IS DISTINCT FROM
                 p.required_rule_version
                THEN 'GOLDEN_RULE_VERSION_MISMATCH'
            WHEN a.rule_id IS NULL
                THEN 'MISSING_REQUIRED_RESULT'
            WHEN a.emission_n <> 1
                THEN 'DUPLICATE_OR_CONFLICTING_EMISSIONS'
            WHEN a.min_rule_version IS DISTINCT FROM
                 p.required_rule_version
                THEN 'CANDIDATE_RULE_VERSION_MISMATCH'
            WHEN a.min_actual_outcome IS DISTINCT FROM
                 e.expected_outcome
                THEN 'OUTCOME_MISMATCH'
            WHEN a.min_reason_code IS DISTINCT FROM
                 e.expected_reason_code
                THEN 'REASON_CODE_MISMATCH'
            WHEN NOT COALESCE(
                a.all_have_evidence_ref, FALSE
            )
                THEN 'MISSING_EVIDENCE_REF'
            ELSE 'MATCH_METADATA_ONLY'
        END AS audit_state
    FROM expected_pairs AS p
    LEFT JOIN dq_reg_expected_outcomes AS e
      ON e.golden_id = p.golden_id
     AND e.source_record_id = p.source_record_id
     AND e.source_version_id = p.source_version_id
     AND e.rule_id = p.rule_id
    LEFT JOIN dq_reg_actual_key_rollup AS a
      ON a.test_run_id = p.test_run_id
     AND a.source_record_id = p.source_record_id
     AND a.source_version_id = p.source_version_id
     AND a.rule_id = p.rule_id
)
SELECT *
FROM comparisons;
```

**Why label `MATCH_METADATA_ONLY` instead of `PASS_VERIFIED`?** The view checked outcomes, reason codes, and **metadata presence** of `evidence_ref`, without reading/verifying artifact bytes and digests. Moreover, golden is `DEMO_ONLY`. Production release gates demand artifact verification, trusted source manifests, and approvals for a release-grade regression PASS.

### 12.3. Listing the Three Discrepancies

```sql
SELECT
    source_record_id,
    rule_id,
    expected_outcome,
    min_actual_outcome AS actual_outcome,
    emission_n,
    audit_state,
    emission_ids
FROM dq_reg_expected_actual_audit
WHERE test_run_id = 'T1'
  AND audit_state <> 'MATCH_METADATA_ONLY'
ORDER BY source_record_id, rule_id;
```

**Expected:**

| Record | Rule | Expected | Actual | Audit State |
| --- | --- | --- | --- | --- |
| O-001 | CUSTOMER_REQUIRED | PASS | PASS ×2 | DUPLICATE_OR_CONFLICTING_EMISSIONS |
| O-002 | CUSTOMER_REQUIRED | FAIL | PASS | OUTCOME_MISMATCH |
| O-005 | CURRENCY_ALLOWED | PASS | Absent | MISSING_REQUIRED_RESULT |

Out of 18 expected pairs, 3 mismatch and **the remaining 15 are `MATCH_METADATA_ONLY`**. That does not mean 15 business records are valid; rows are at **record–rule** grain.

### 12.4. Summarizing States Without Masking Faults

```sql
SELECT
    test_run_id,
    COUNT(*) AS expected_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'MATCH_METADATA_ONLY'
    ) AS metadata_matching_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'MISSING_REQUIRED_RESULT'
    ) AS missing_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'DUPLICATE_OR_CONFLICTING_EMISSIONS'
    ) AS duplicate_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'OUTCOME_MISMATCH'
    ) AS outcome_mismatch_pair_n,
    COUNT(*) FILTER (
        WHERE audit_state NOT IN (
            'MATCH_METADATA_ONLY',
            'MISSING_REQUIRED_RESULT',
            'DUPLICATE_OR_CONFLICTING_EMISSIONS',
            'OUTCOME_MISMATCH'
        )
    ) AS other_problem_pair_n
FROM dq_reg_expected_actual_audit
WHERE test_run_id = 'T1'
GROUP BY test_run_id;
```

**Expected T1:** `expected_pair_n=18`, `metadata_matching_pair_n=15`, `missing_pair_n=1`, `duplicate_pair_n=1`, `outcome_mismatch_pair_n=1`, `other_problem_pair_n=0`.

### 12.5. Detecting Outputs Outside the Expected Universe

A candidate may emit an out-of-golden rule or an out-of-snapshot source record. Those rows **never appear** in views anchored on the expected matrix; run a **reverse anti-join**:

```sql
SELECT
    a.source_record_id,
    a.source_version_id,
    a.rule_id,
    a.emission_n,
    a.emission_ids
FROM dq_reg_actual_key_rollup AS a
LEFT JOIN dq_reg_expected_actual_audit AS e
  ON e.test_run_id = a.test_run_id
 AND e.source_record_id = a.source_record_id
 AND e.source_version_id = a.source_version_id
 AND e.rule_id = a.rule_id
WHERE a.test_run_id = 'T1'
  AND e.rule_id IS NULL
ORDER BY a.source_record_id, a.rule_id;
```

**Expected T1:** 0 rows. An optional rule emitting extra diagnostics may be valid per product contract, provided it carries an explicit **namespace, rule manifest, and allowlist**. Never silently filter out unexpected rows and declare zero regressions.

### 12.6. Comparing False Negatives and False Positives per Rule

```sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE expected_outcome = 'FAIL'
          AND min_actual_outcome = 'PASS'
          AND emission_n = 1
    ) AS false_negative_n,
    COUNT(*) FILTER (
        WHERE expected_outcome = 'PASS'
          AND min_actual_outcome = 'FAIL'
          AND emission_n = 1
    ) AS false_positive_n,
    COUNT(*) FILTER (
        WHERE audit_state = 'MISSING_REQUIRED_RESULT'
    ) AS missing_result_n
FROM dq_reg_expected_actual_audit
WHERE test_run_id = 'T1'
GROUP BY rule_id
ORDER BY rule_id;
```

**Expected:** `CUSTOMER_REQUIRED` has **1 false negative**; `CURRENCY_ALLOWED` has **1 missing result**; zero false positives in the fixture. **Never lump a missing rule into false negatives as a classification outcome**, since the candidate produced no classification; it is a distinct **coverage failure** sufficient to block release on its own.

### 12.7. Never Deduplicate with `DISTINCT` Before Auditing

```sql
-- Anti-pattern in regression verification:
SELECT DISTINCT
    source_record_id, source_version_id,
    rule_id, actual_outcome
FROM dq_reg_actual_emissions
WHERE test_run_id='T1';
```

This shrinks results to 17 rows and **hides both attempts** on O-001. Preserve the emission ledger for consistency and idempotence checks; if production maintains a separate settled logical-result table, verify **both raw emissions and settled state**.

## 13. PostgreSQL: Proving Candidates Actually Read the Exact Source

Matching golden outcomes does not prove the candidate read the **exact raw bytes**. A buggy engine could return hardcoded outputs or stale caches; outputs still match while ignoring input changes. Maintain an **input receipt/ingest trace** and content-integrity checks alongside rule outputs.

### 13.1. Input Receipts by Source Version and Attempt

```sql
CREATE TABLE dq_reg_candidate_input_receipts (
    test_run_id          TEXT NOT NULL
        REFERENCES dq_reg_test_runs(test_run_id),
    receipt_id           TEXT NOT NULL,
    source_record_id     TEXT NOT NULL,
    source_version_id    TEXT NOT NULL,
    parser_build         TEXT NOT NULL,
    parse_state          TEXT NOT NULL
        CHECK (parse_state IN (
            'PARSED','PARSE_ERROR','NOT_AVAILABLE'
        )),
    observed_raw_ref     TEXT NOT NULL,
    observed_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (test_run_id, receipt_id)
);

INSERT INTO dq_reg_candidate_input_receipts (
    test_run_id, receipt_id, source_record_id,
    source_version_id, parser_build,
    parse_state, observed_raw_ref, observed_at
)
SELECT
    'T1',
    'REC-' || s.source_record_id,
    s.source_record_id,
    s.source_version_id,
    'parser-v4',
    'PARSED',
    s.raw_evidence_ref,
    TIMESTAMPTZ '2026-12-10 00:10:01+00'
FROM dq_reg_expected_sources AS s
WHERE s.golden_id='G1';
```

**Fixture limitation:** SQL copies refs from expected solely to illustrate schema and counting; in production, receipts must be written independently by **candidate ingestion**. Matching `observed_raw_ref` strings alone cannot guarantee bytes didn't change; track **object versions, authority-verified expected digests, actual read-byte digests**, and parser canonicalization policies.

### 13.2. Finding Expected Source Versions Without Receipts

```sql
SELECT
    s.source_record_id, s.source_version_id,
    s.raw_evidence_ref
FROM dq_reg_expected_sources AS s
JOIN dq_reg_test_runs AS t
  ON t.golden_id=s.golden_id
LEFT JOIN dq_reg_candidate_input_receipts AS r
  ON r.test_run_id=t.test_run_id
 AND r.source_record_id=s.source_record_id
 AND r.source_version_id=s.source_version_id
WHERE t.test_run_id='T1'
GROUP BY
    s.source_record_id, s.source_version_id,
    s.raw_evidence_ref
HAVING COUNT(r.receipt_id)=0
ORDER BY s.source_record_id;
```

**Expected:** 0 rows. `GROUP BY ... HAVING COUNT=0` detects missing receipts; check **duplicates** separately so two receipts for one version never mask a missing version.

### 13.3. Detecting Out-of-Golden Receipts and Duplicate Reads

```sql
-- Did the candidate read a source key outside the approved set?
SELECT
    r.source_record_id, r.source_version_id,
    COUNT(*) AS receipts_n
FROM dq_reg_candidate_input_receipts AS r
JOIN dq_reg_test_runs AS t
  ON t.test_run_id=r.test_run_id
LEFT JOIN dq_reg_expected_sources AS s
  ON s.golden_id=t.golden_id
 AND s.source_record_id=r.source_record_id
 AND s.source_version_id=r.source_version_id
WHERE r.test_run_id='T1'
  AND s.source_record_id IS NULL
GROUP BY r.source_record_id, r.source_version_id;

-- Multiple receipts for the same logical source version?
SELECT
    source_record_id, source_version_id,
    COUNT(*) AS receipt_attempts
FROM dq_reg_candidate_input_receipts
WHERE test_run_id='T1'
GROUP BY source_record_id, source_version_id
HAVING COUNT(*) > 1;
```

In the fixture, both return 0 rows. In production, **multiple attempts** reading the same record can be legitimate retries requiring **durable handoffs and idempotent outputs**, rather than treating duplicate receipts as source defects. Distinguish **duplicate delivery attempts** from **duplicate logical sources**.

### 13.4. Comparing Manifest Declared Counts with Enumerated Sources

```sql
SELECT
    p.golden_id,
    p.expected_source_record_n AS manifest_expected,
    COUNT(s.source_record_id) AS enumerated_expected
FROM dq_reg_golden_packages AS p
LEFT JOIN dq_reg_expected_sources AS s
  ON s.golden_id=p.golden_id
WHERE p.golden_id='G1'
GROUP BY p.golden_id,p.expected_source_record_n
HAVING p.expected_source_record_n
    <> COUNT(s.source_record_id);
```

**Expected:** 0 rows. Both `manifest_expected` and `enumerated_expected` can **still be wrong together** if generated by the same buggy script. Production must **verify authoritative producer/registry manifests** and reconcile exact file/partition identities, never counts alone.

## 14. PostgreSQL: Regression Gate and Reading Results

### 14.1. Summarizing Technical Conditions Checked

```sql
WITH pair_audit AS (
    SELECT *
    FROM dq_reg_expected_actual_audit
    WHERE test_run_id='T1'
),
pair_counts AS (
    SELECT
        COUNT(*) AS expected_pair_n,
        COUNT(*) FILTER (
            WHERE audit_state='MATCH_METADATA_ONLY'
        ) AS metadata_match_n,
        COUNT(*) FILTER (
            WHERE audit_state<>'MATCH_METADATA_ONLY'
        ) AS pair_problem_n
    FROM pair_audit
),
extra_actual AS (
    SELECT COUNT(*) AS extra_actual_key_n
    FROM dq_reg_actual_key_rollup AS a
    LEFT JOIN pair_audit AS p
      ON p.test_run_id=a.test_run_id
     AND p.source_record_id=a.source_record_id
     AND p.source_version_id=a.source_version_id
     AND p.rule_id=a.rule_id
    WHERE a.test_run_id='T1'
      AND p.rule_id IS NULL
),
source_counts AS (
    SELECT
        COUNT(*) AS expected_source_n
    FROM dq_reg_expected_sources
    WHERE golden_id='G1'
)
SELECT
    t.test_run_id,
    t.execution_state,
    g.approved_state,
    g.integrity_state,
    p.expected_pair_n,
    p.metadata_match_n,
    p.pair_problem_n,
    x.extra_actual_key_n,
    s.expected_source_n,
    CASE
        WHEN p.pair_problem_n > 0
          OR x.extra_actual_key_n > 0
            THEN 'REGRESSION_FAIL'
        WHEN p.expected_pair_n=0
          OR t.execution_state<>'FINISHED'
          OR g.approved_state<>'APPROVED'
          OR g.integrity_state<>'VERIFIED'
            THEN 'INDETERMINATE_NOT_RELEASE_GRADE'
        ELSE 'METADATA_CHECKS_PASSED_REQUIRE_MORE_GATES'
    END AS technical_decision
FROM dq_reg_test_runs AS t
JOIN dq_reg_golden_packages AS g
  ON g.golden_id=t.golden_id
CROSS JOIN pair_counts AS p
CROSS JOIN extra_actual AS x
CROSS JOIN source_counts AS s
WHERE t.test_run_id='T1';
```

**Expected T1: `REGRESSION_FAIL`** because `pair_problem_n=3`. Even if all three faults were fixed, this query can at best report **`INDETERMINATE_NOT_RELEASE_GRADE`** because `DEMO_ONLY` golden lacks authenticated integrity and approval. **Even when metadata passes**, source receipts/digests, rule coverage, dataset-level gates, and approvals outside this query remain required.

### 14.2. Do Not Confuse Regression Pass with Data Quality Pass

If the candidate emits:

```text
O-002 CUSTOMER_REQUIRED = FAIL
O-003 AMOUNT_NONNEGATIVE = FAIL
O-004 CURRENCY_ALLOWED = FAIL
all other pairs = PASS
```

then **regression PASSes completely** because outputs match golden, **even though the source data contains three defects**. These are two separate questions:

- **Regression correctness:** Did the new engine detect exactly what the oracle expects?
- **Business data quality:** Does the golden dataset itself qualify for publication?

A test suite **should contain intentionally defective data** whose regression test **PASSes** when the engine catches every defect. Conversely, a candidate returning all PASS might display "quality score=100%" while **severely failing regression**.

### 14.3. Separating Conclusions Across Layers

```text
execution_state       = FINISHED
source_integrity      = DEMO_NOT_CRYPTO_VERIFIED
oracle_approval       = DEMO_ONLY
required_pair_diff    = 3
regression_decision   = REGRESSION_FAIL
quality_of_G1_source  = KNOWN_INVALID_RECORDS_EXIST
deployment_decision   = BLOCKED_PENDING_REVIEW
```

Never collapse all this into `success=true`. A release candidate typically requires **multiple golden packages** (historical bugs, business-critical sets, schema versions, lateness, nested objects), with policy defining **which suites are mandatory, which are optional, waiver rules, and approval scope**.

### 14.4. Never Auto-Accept New Snapshots When Tests Fail

Anti-pattern:

```text
if regression_failed:
    overwrite_golden_with_candidate_output()
    retry_test()
    publish_if_green()
```

Proper workflow:

1. Diagnose the **exact diffs** alongside source/rule versions.
2. Classify as **candidate bug**, **bad oracle**, **intentional contract change**, **reference mismatch**, or **non-deterministic environment**.
3. If candidate bug: fix code and keep the current golden intact.
4. If bad golden or intentional contract shift: author a **new golden version** and review **expected changes** with data stewards/policy owners.
5. Execute compatibility/migration suites and record `supersedes` links plus approvals prior to release.

## 15. Evidence Across Six Data Quality Dimensions and Varying Grains

Regression is not limited to three field rules. For a full data product, build snapshots across all six dimensions at exact grains:

| Dimension | What a Good Oracle Knows | Typical Regression |
| --- | --- | --- |
| **Completeness** | Expected source partitions, required fields, expected children | A partition vanishes while validator still reports complete |
| **Validity** | Allowed types/domains/formats by version, null semantics | Parser silently coerces wrong types to empty strings |
| **Accuracy** | Finalized source/references, units, mappings | Amounts scaled 100x from currency mismatch, lookups grabbing latest |
| **Consistency** | Cross-field/cross-table invariants, exact grains | Header totals break after join fanout |
| **Uniqueness** | Entity/business keys vs. source positions, scopes/windows | Deduplicating by SKU erases two legitimate items |
| **Timeliness** | Event/received times, cutoffs, SLAs/calendars, late policies | Wall-clock time silently shifts freshness verdicts |

### 15.1. Record-Level and Dataset-Level Expectations Are Distinct

`CUSTOMER_REQUIRED` per record stores outcomes by `(source_record,rule)`. Yet `DUPLICATE_ACTIVE_ORDER_ID` may evaluate across **an entire snapshot**:

```text
scope_key = dataset:orders-paid:asof-2026-12-09
expected_duplicate_group_count = 2
expected_affected_distinct_records = 5
```

Never conflate a duplicate-group count with 5 defective records and corrupt denominators. Dataset-level expectations need a dedicated schema `(golden_id,rule_id,scope_key,metric_name,metric_unit,expected_value)` plus evidence group keys/record refs.

### 15.2. Stateful Event-Time Windows

A uniqueness rule over an event-time window must specify:

```text
window_start/window_end
watermark/allowed_lateness policy
source partitions finalized as of cutoff
state-store version
late event correction/retraction semantics
```

If a candidate closes windows early due to watermark changes, it can miss duplicates and falsely PASS. Golden needs snapshots of **both sources and state/watermarks**, not just CSVs of consumer-visible rows.

### 15.3. Sampling Regressions Must Preserve Sampling Methodology

For sampled accuracy rules, golden must retain:

```text
population/frame version
selection method + deterministic seed
sampled source record identities
strata/weights if any
sample n and observed failures
uncertainty/decision policy
```

Never compare `0 errors / sample of 100` against `0 errors / full 1M records` as identical measurements, nor treat 0 errors in 100 samples as proof 1M records are spotless.

## 16. Java 17+: Logical-Key Regression Comparator Preserving Retries

The pure-JDK Java 17 code below models the `G1/T1` fixture. It **does not connect to PostgreSQL** and **does not claim to verify golden packages cryptographically**; it demonstrates application-layer comparison semantics:

- `Expected` holds **approved golden outcomes** by record/rule/version.
- `Emission` retains **every emission** from the candidate rather than dumping into `Map<RuleKey,Emission>` where duplicates overwrite earlier rows.
- `compare` verifies expected source–rule keys, multiplicity, rule versions, outcomes, reason codes, and evidence references.
- Out-of-golden actual keys report **`UNEXPECTED_RESULT`** separately.
- **Any** missing, duplicate, mismatch, or unexpected entry yields **`REGRESSION_FAIL`**.
- **Known defective records** stay in expected rather than turning everything `PASS`.

### 16.1. Complete Java 17 Code

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class GoldenSnapshotRegressionDemo {
    enum Outcome {
        PASS, FAIL, NOT_APPLICABLE,
        EVALUATION_ERROR, REFERENCE_NOT_READY,
        REVIEW_REQUIRED
    }

    enum DifferenceType {
        MATCH_METADATA_ONLY,
        MISSING_REQUIRED_RESULT,
        DUPLICATE_EMISSIONS,
        RULE_VERSION_MISMATCH,
        OUTCOME_MISMATCH,
        REASON_CODE_MISMATCH,
        MISSING_EVIDENCE_REF,
        UNEXPECTED_RESULT
    }

    record RuleKey(
        String sourceRecordId,
        String sourceVersionId,
        String ruleId
    ) {}

    record Expected(
        RuleKey key,
        String ruleVersion,
        Outcome expectedOutcome,
        String expectedReasonCode
    ) {}

    record Emission(
        String emissionId,
        RuleKey key,
        String ruleVersion,
        Outcome actualOutcome,
        String actualReasonCode,
        String attemptId,
        String evidenceRef
    ) {}

    record Difference(
        RuleKey key,
        DifferenceType type,
        String detail,
        int emissionCount
    ) {}

    record Report(
        int expectedPairCount,
        int emissionRowCount,
        int distinctActualPairCount,
        List<Difference> differences
    ) {
        Report {
            differences = List.copyOf(differences);
        }

        long nonMatchingPairCount() {
            return differences.stream()
                .filter(d ->
                    d.type() != DifferenceType.MATCH_METADATA_ONLY
                )
                .count();
        }

        boolean metadataMatchPass() {
            return !differences.isEmpty()
                && nonMatchingPairCount() == 0
                && expectedPairCount > 0;
        }
    }

    static String ruleVersion(String ruleId) {
        return switch (ruleId) {
            case "CUSTOMER_REQUIRED" -> "3.0.0";
            case "AMOUNT_NONNEGATIVE" -> "2.1.0";
            case "CURRENCY_ALLOWED" -> "2.0.0";
            default -> throw new IllegalArgumentException(
                "Unknown rule: " + ruleId
            );
        };
    }

    static Expected ex(
        String sourceId,
        String ruleId,
        Outcome outcome,
        String reason
    ) {
        return new Expected(
            new RuleKey(sourceId, "V1", ruleId),
            ruleVersion(ruleId), outcome, reason
        );
    }

    static List<Expected> reviewedGoldenFixture() {
        // Hand-authored oracle fixture. In production:
        // load from golden package with approval and digest.
        return List.of(
            ex("O-001","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-001","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-001","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-002","CUSTOMER_REQUIRED",
                Outcome.FAIL,"MISSING_CUSTOMER"),
            ex("O-002","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-002","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-003","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-003","AMOUNT_NONNEGATIVE",
                Outcome.FAIL,"NEGATIVE_AMOUNT"),
            ex("O-003","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-004","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-004","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-004","CURRENCY_ALLOWED",
                Outcome.FAIL,"CURRENCY_NOT_ALLOWED"),

            ex("O-005","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-005","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-005","CURRENCY_ALLOWED",
                Outcome.PASS,null),

            ex("O-006","CUSTOMER_REQUIRED",
                Outcome.PASS,null),
            ex("O-006","AMOUNT_NONNEGATIVE",
                Outcome.PASS,null),
            ex("O-006","CURRENCY_ALLOWED",
                Outcome.PASS,null)
        );
    }

    static void assertGoldenMatrix(
        List<Expected> expected
    ) {
        Set<String> sources = Set.of(
            "O-001","O-002","O-003",
            "O-004","O-005","O-006"
        );
        Set<String> rules = Set.of(
            "CUSTOMER_REQUIRED",
            "AMOUNT_NONNEGATIVE",
            "CURRENCY_ALLOWED"
        );
        Set<RuleKey> keys = new HashSet<>();
        for (Expected e : expected) {
            if (e == null || e.key() == null
                    || !sources.contains(
                        e.key().sourceRecordId()
                    )
                    || !rules.contains(e.key().ruleId())
                    || !"V1".equals(
                        e.key().sourceVersionId()
                    )
                    || !ruleVersion(e.key().ruleId())
                        .equals(e.ruleVersion())
                    || e.expectedOutcome() == null
                    || !keys.add(e.key())) {
                throw new IllegalStateException(
                    "Invalid/duplicate golden expectation"
                );
            }
        }
        if (keys.size() != sources.size() * rules.size()) {
            throw new IllegalStateException(
                "Golden required-rule coverage incomplete"
            );
        }
    }

    static List<Emission> faultyCandidateFixture(
        List<Expected> expected
    ) {
        // FIXTURE ONLY: injects deliberate faults from oracle
        // to test comparator detection capability.
        // Production candidates must run independently on raw.
        List<Emission> result = new ArrayList<>();
        for (Expected e : expected) {
            RuleKey k = e.key();
            if (k.sourceRecordId().equals("O-005")
                    && k.ruleId().equals("CURRENCY_ALLOWED")) {
                continue; // Missing rule result.
            }
            boolean falseNegative =
                k.sourceRecordId().equals("O-002")
                && k.ruleId().equals("CUSTOMER_REQUIRED");
            result.add(new Emission(
                "E-" + k.sourceRecordId() + "-" + k.ruleId(),
                k,
                e.ruleVersion(),
                falseNegative ? Outcome.PASS
                              : e.expectedOutcome(),
                falseNegative ? null : e.expectedReasonCode(),
                "A1",
                "restricted:actual/T1/"
                    + k.sourceRecordId() + "/" + k.ruleId()
            ));
        }
        // Retry duplicate exactly offsets one missing row.
        result.add(new Emission(
            "E-RETRY-O-001-CUSTOMER_REQUIRED",
            new RuleKey(
                "O-001","V1","CUSTOMER_REQUIRED"
            ),
            "3.0.0", Outcome.PASS, null,
            "A2",
            "restricted:actual/T1/O-001/CUSTOMER_REQUIRED/retry"
        ));
        return List.copyOf(result);
    }

    static boolean nonBlank(String text) {
        return text != null && !text.isBlank();
    }

    static Difference difference(
        RuleKey key,
        DifferenceType type,
        int count,
        String detail
    ) {
        return new Difference(key, type, detail, count);
    }

    static Report compare(
        List<Expected> expected,
        List<Emission> emitted
    ) {
        Objects.requireNonNull(expected);
        Objects.requireNonNull(emitted);

        Map<RuleKey, Expected> oracle = new HashMap<>();
        for (Expected e : expected) {
            if (e == null || e.key() == null
                    || oracle.putIfAbsent(e.key(), e) != null) {
                throw new IllegalStateException(
                    "Duplicate or invalid expected key"
                );
            }
        }

        Map<RuleKey, List<Emission>> byKey =
            new HashMap<>();
        Set<String> emissionIds = new HashSet<>();
        for (Emission e : emitted) {
            if (e == null || e.key() == null
                    || !nonBlank(e.emissionId())
                    || !emissionIds.add(e.emissionId())) {
                throw new IllegalStateException(
                    "Invalid/duplicate emission ID"
                );
            }
            byKey.computeIfAbsent(
                e.key(), ignored -> new ArrayList<>()
            ).add(e);
        }

        List<Expected> ordered = expected.stream()
            .sorted(
                Comparator.comparing(
                    (Expected e) ->
                        e.key().sourceRecordId()
                ).thenComparing(
                    e -> e.key().sourceVersionId()
                ).thenComparing(
                    e -> e.key().ruleId()
                )
            )
            .toList();

        List<Difference> output = new ArrayList<>();
        for (Expected e : ordered) {
            List<Emission> sameKey = byKey.get(e.key());
            if (sameKey == null || sameKey.isEmpty()) {
                output.add(difference(
                    e.key(),
                    DifferenceType.MISSING_REQUIRED_RESULT,
                    0, "No candidate result"
                ));
                continue;
            }
            if (sameKey.size() != 1) {
                output.add(difference(
                    e.key(),
                    DifferenceType.DUPLICATE_EMISSIONS,
                    sameKey.size(),
                    "Multiple emissions for logical key"
                ));
                continue;
            }
            Emission a = sameKey.get(0);
            if (!Objects.equals(
                    a.ruleVersion(), e.ruleVersion()
                )) {
                output.add(difference(
                    e.key(),
                    DifferenceType.RULE_VERSION_MISMATCH,
                    1, "Different rule versions"
                ));
            } else if (a.actualOutcome()
                    != e.expectedOutcome()) {
                output.add(difference(
                    e.key(),
                    DifferenceType.OUTCOME_MISMATCH,
                    1, "Expected " + e.expectedOutcome()
                        + ", got " + a.actualOutcome()
                ));
            } else if (!Objects.equals(
                    a.actualReasonCode(),
                    e.expectedReasonCode()
                )) {
                output.add(difference(
                    e.key(),
                    DifferenceType.REASON_CODE_MISMATCH,
                    1, "Reason code changed"
                ));
            } else if (!nonBlank(a.evidenceRef())) {
                output.add(difference(
                    e.key(),
                    DifferenceType.MISSING_EVIDENCE_REF,
                    1, "No evidence reference"
                ));
            } else {
                output.add(difference(
                    e.key(),
                    DifferenceType.MATCH_METADATA_ONLY,
                    1, "Outcome metadata matched"
                ));
            }
        }

        for (Map.Entry<RuleKey, List<Emission>> entry
                : byKey.entrySet()) {
            if (!oracle.containsKey(entry.getKey())) {
                output.add(difference(
                    entry.getKey(),
                    DifferenceType.UNEXPECTED_RESULT,
                    entry.getValue().size(),
                    "Not in golden expected matrix"
                ));
            }
        }
        output.sort(
            Comparator.comparing(
                (Difference d) -> d.key().sourceRecordId()
            ).thenComparing(d -> d.key().ruleId())
        );
        return new Report(
            expected.size(),
            emitted.size(),
            byKey.size(),
            output
        );
    }

    // Primitive integrity helper comparing actual bytes against an
    // authoritative expected digest; never use self-hash as producer proof.
    static boolean matchesApprovedDigest(
        byte[] actualBytes,
        String digestHexFromTrustedManifest
    ) {
        if (actualBytes == null
                || digestHexFromTrustedManifest == null
                || !digestHexFromTrustedManifest.matches(
                    "[0-9a-fA-F]{64}"
                )) {
            return false;
        }
        try {
            byte[] digest =
                MessageDigest.getInstance("SHA-256")
                    .digest(actualBytes);
            return HexFormat.of()
                .formatHex(digest)
                .equalsIgnoreCase(
                    digestHexFromTrustedManifest
                );
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 not available", exception
            );
        }
    }

    public static void main(String[] args) {
        List<Expected> golden =
            reviewedGoldenFixture();
        assertGoldenMatrix(golden);

        List<Emission> candidate =
            faultyCandidateFixture(golden);
        Report report = compare(golden, candidate);
        System.out.println(
            "expected_pairs=" + report.expectedPairCount()
        ); // 18
        System.out.println(
            "emission_rows=" + report.emissionRowCount()
        ); // 18
        System.out.println(
            "distinct_actual_pairs="
                + report.distinctActualPairCount()
        ); // 17
        System.out.println(
            "non_matching_pairs="
                + report.nonMatchingPairCount()
        ); // 3
        System.out.println(
            "technical_decision="
                + (report.metadataMatchPass()
                   ? "MATCH_METADATA_ONLY"
                   : "REGRESSION_FAIL")
        ); // REGRESSION_FAIL

        report.differences().stream()
            .filter(d ->
                d.type() != DifferenceType.MATCH_METADATA_ONLY
            )
            .forEach(System.out::println);
        // O-001/CUSTOMER_REQUIRED duplicate
        // O-002/CUSTOMER_REQUIRED false negative
        // O-005/CURRENCY_ALLOWED missing
    }
}
```

### 16.2. Interpreting Java Output

```text
expected_pairs=18
emission_rows=18
distinct_actual_pairs=17
non_matching_pairs=3
technical_decision=REGRESSION_FAIL
```

The final three `Difference` lines include record–rule keys, diff type, and emission count. **Output ordering** is deterministic via the source/rule comparator so diffs stay stable, independent of `HashMap` iteration order.

### 16.3. Invariants Enforced by the Java Comparator

1. **Never overwrite duplicate emissions:** `Map<RuleKey,List<Emission>>` preserves all attempts.
2. **Never derive expected from actual:** the oracle passes separately; tests initialize the 6×3 matrix via an explicit reviewed fixture.
3. **Never substitute source row count for rule coverage:** all 18 expected pairs are verified key by key.
4. **Never treat missing results as PASS:** `sameKey==null` produces `MISSING_REQUIRED_RESULT`.
5. **Never ignore rule version mismatches:** compares expected and actual rule versions.
6. **Never pick arbitrary FAIL/PASS on duplicates:** ≥2 emissions ⇒ `DUPLICATE_EMISSIONS` for that key.
7. **Never drop reason codes:** identical FAILs with shifted reasons still signal regressions.
8. **Never accept blank evidence refs:** missing ref metadata fails validation.
9. **Never swallow unexpected results:** actual keys outside golden are explicitly flagged.
10. **Never equate digests with approvals:** the SHA-256 helper matters only when expected digests come from trusted authorities over matching byte representations.

### 16.4. Demo Boundaries

- **No database, artifact store, or real digital signatures.** Code validates in-memory metadata only; `MATCH_METADATA_ONLY` is **not production attestation**.
- **Hand-authored oracle fixture:** production requires formal review/authorization and immutable snapshots; code does not verify G1 creation processes.
- **No live raw-source byte checks:** `matchesApprovedDigest` is supplied as a helper without running against mock digests. Production requires verified manifests, byte representations, checksum provenance, and immutable versions.
- **No end-to-end data/reference/schema compatibility checks:** Java compares pre-supplied outcomes/versions; live services must enforce source/reference context checks.
- **No dataset/window rules:** only three record-grain rules appear here; uniqueness, consistency, and timeliness require group/window metrics.
- **Identical retries may be acceptable in settled tables:** code flags duplicate emissions for detection/review. When contracts permit at-least-once delivery, pair an **attempt ledger + idempotent settled keys** separating **allowed delivery attempts** from **duplicate final side effects**.
- **Does not speak for all production:** catches defects strictly within fixture coverage; complement with source integrity, privacy, and negative suites.

## 17. CI/CD Gates for Quality Regression Testing

A release pipeline must treat golden regression as an **evidence-backed gate**, rather than running a test command and ignoring exit status:

```mermaid
flowchart TD
    A["Candidate commit/build"] --> B["Resolve approved golden package versions"]
    B --> C{"Trust, retention, permission verified?"}
    C -->|"No"| Z["INDETERMINATE / BLOCK"]
    C -->|"Yes"| D["Freeze parser/rules/references/clock"]
    D --> E["Replay input into isolated test environment"]
    E --> F["Capture source receipts + candidate outcomes"]
    F --> G["Verify coverage and artifact durability"]
    G --> H["Bidirectional expected-actual reconciliation"]
    H --> I{"Any missing, duplicate, false result or context drift?"}
    I -->|"Yes"| J["REGRESSION_FAIL + diff artifact"]
    I -->|"No"| K["Run other DQ, security and performance gates"]
    K --> L{"All required suites meet policy?"}
    L -->|"No"| Z
    L -->|"Yes"| M["ELIGIBLE_FOR_REVIEW"]
    M --> N["Authorized deployment approval"]
```

### 17.1. Phased Pipeline Structure

| Phase | Input | Outcome & Fail Condition |
| --- | --- | --- |
| Resolve | Candidate build + golden-set manifest | Missing package/version/approval ⇒ BLOCK |
| Preflight integrity | Approved digest, object version, schema/reference refs | Mismatch/expired/no access ⇒ INDETERMINATE/BLOCK |
| Replay | Immutable raw + frozen clock + config | Source receipts diverge from manifest ⇒ FAIL |
| Evaluate | Candidate SQL/Java DQ | Execution errors/unknown rules ⇒ never PASS |
| Persist | Outcomes/findings/artifacts | Lost artifacts or partial writes ⇒ FAIL |
| Reconcile | Expected vs. actual by grain | Missing/duplicate/outcome/metric diffs ⇒ FAIL |
| Security | Masking/ACL/retention checks | Raw PII leak ⇒ BLOCK |
| Performance | Latency, memory, batch limits | Severe SLO breach ⇒ FAIL or policy review |
| Approval | Suite report + golden/candidate versions | Missing authority ⇒ halt deploy |

**A failed stage must never quietly downgrade to "skipped optional"** when rules belong to a required suite. If test environments cannot reach raw or reference storage temporarily, mark **`NOT_EVALUATED/INDETERMINATE`**, never green for "zero FAILs."

### 17.2. Defining Gates by Severity Rather Than Aggregate Scores

Example:

```text
RELEASE_POLICY:
  critical_false_negatives_allowed = 0
  required_rule_missing_results_allowed = 0
  conflicting_final_results_allowed = 0
  source_manifest_missing_records_allowed = 0
  mandatory_golden_suite_failures_allowed = 0
  optional_performance_warnings_reviewable = true
```

One false negative on a payment-blocking rule outweighs hundreds of profiling warnings. **Never average across hard gates** and ship merely because "98% of tests passed."

### 17.3. Sharding and Parallel Execution Must Preserve Grain

If 100,000 records split across 10 shards:

- Each record/version maps deterministically to one shard, or cross-shard writes carry **explicit idempotency keys**.
- Group/global/window rules evaluate across the **whole scope**, never treating each shard as an isolated population.
- Merged expected pairs must match the approved matrix; a dropped shard must never be masked by another shard doubling outputs.
- When gathering artifacts, record `shard_id,run_id,build,digest,source_scope`; partial shard failures yield **`INDETERMINATE/FAIL`** per policy.

### 17.4. Organizing Multiple Golden Suites

A release may require:

```text
G-core-v4:       Required fields, types, nulls
G-finance-v3:    Currency amounts and reconciliation
G-nested-v2:     Arrays, flattening cardinality
G-identity-v5:   Duplicates and entity matching
G-stream-v2:     Late events, windows, retries
G-security-v1:   PII masking, evidence permissions
```

Catalogs must be **versioned and signed/approved**. Dropping a suite from CI constitutes a **policy change** requiring review, never explained away as "all remaining tests are green."

## 18. Governing Changes to Expected Outcomes and Golden Baselines

### 18.1. Three Scenarios Producing the Same Diff Yet Requiring Different Actions

Suppose O-002 expects `CUSTOMER_REQUIRED FAIL`, yet candidate outputs PASS:

1. **Candidate bug:** Parser treats SQL NULL as string `"null"`. Keep golden G1 intact; fix candidate.
2. **Intentional rule change:** For country X, customer ID becomes optional. Create rule V4, reviewed applicability, and a new golden version; run migration suites.
3. **Faulty golden oracle:** Raw data from another source version actually held a customer ID and expected was mislabeled. Inspect source snapshots/versions and issue a corrected, approved golden package.

**Never let one diff justify both modifying code and casually altering golden simultaneously.** Classify strictly from independent evidence.

### 18.2. Golden Update Proposal Record

```json
{
  "proposal_id": "G1-CHANGE-003",
  "old_golden_ref": "G1-v1",
  "proposed_golden_ref": "G1-v2",
  "reason_code": "APPROVED_RULE_SEMANTICS_CHANGE",
  "source_snapshot_changed": false,
  "rule_changes": [
    {
      "rule_id": "CUSTOMER_REQUIRED",
      "old_version": "3.0.0",
      "new_version": "4.0.0",
      "approved_scope": "COUNTRY_X_ONLY"
    }
  ],
  "review_required": true,
  "expected_diff_manifest_ref": "restricted:golden-diff/G1-v2",
  "approval_state": "PENDING"
}
```

A **`PENDING`** proposal has zero authority to change production baselines. Production tracks identity/approval trails, sensitive-data reviews, package signatures, and retention-compliant histories.

### 18.3. Shadow Evaluation for Semantic Shifts

Execute rules V3 and V4 against the **exact same source snapshot**:

```text
V3 outcomes -> compatibility reference
V4 outcomes -> candidate migration
per-record diff -> expected-change allowlist
unreviewed diff -> REVIEW_REQUIRED
```

If V4 flips many FAILs to PASS, never assume data improved; rules may have weakened outside approved bounds. Track **approved source segments** and diff counts by group/tenant/field path to catch collateral drift.

### 18.4. When Golden Data Must Be Deleted Under Privacy Policy

Never retain raw PII indefinitely solely for test reproducibility. Sound approaches:

- Switch to independently verified **synthetic/redacted fixtures** preserving target semantics.
- Store authorized, access-controlled hashes and aggregate evidence within legal retention periods.
- Mark suites **`REPLAY_LIMITED`** once raw/references expire.
- When deletions prevent a suite from executing, **stop reporting PASS** on the stale suite; replace it with an approved fixture and update assurance scope.

## 19. Determinism, Canonicalization, and Numeric Traps

### 19.1. Byte Comparison Differs from Semantic Comparison

Two JSON payloads:

```json
{"order_id":"O-001","amount_minor":1000}
```

```json
{"amount_minor":1000,"order_id":"O-001"}
```

differ in **raw bytes**, yet are **semantically equivalent JSON objects** where contracts ignore key order. Golden suites must state exact goals:

- **Byte regression:** tests raw parse/serialization fidelity and exact file digests.
- **Semantic regression:** compares defined fields post-canonicalization.

Never reuse a single SHA-256 across both modes without naming the canonical representation.

### 19.2. Timestamps and Business Time

```text
2026-12-09T23:00:00Z
2026-12-10T06:00:00+07:00
```

Both represent the **exact same instant**, yet can map to **different business dates** when calendars apply local timezones. Decide whether rules compare **instants** or **local business dates** per contract timezone; never inherit random server timezones.

### 19.3. Numeric Scale and Rounding

Compare:

```text
BigDecimal("1.00") vs BigDecimal("1.0")
  compareTo -> 0 (numeric equivalence)
  equals    -> false (scale matters)
```

For monetary minor units, store **exact integers**. For decimal FX rates, preserve contract scales and rounding modes. When comparing calculated quotients, never apply broad tolerances that hide faulty currency conversions.

### 19.4. Never Strip Fields Simply Because Outputs Look "Noisy"

Fields such as `evaluated_at` and `run_id` legitimately shift across executions. Exclude them from **semantic outcome comparisons** via an explicit allowlist while keeping them in **audit metadata**. Stripping all timestamps hides freshness regressions.

### 19.5. Non-Deterministic Output Ordering

Distributed pipelines can emit rows in shifting sequences:

```text
golden order: O-001, O-002, O-003
actual order: O-003, O-001, O-002
```

When grain is a **set of records**, join on stable keys instead of line numbers 1/2/3. When grain is an **ordered event stream**, preserve `partition,offset,sequence` and assert order. **Never sort order-sensitive arrays** merely to make tests green.

## 20. Common Mistakes When Using Golden Snapshots

| Mistake | Why It Creates False PASS / Flaky Tests | Fix |
| --- | --- | --- |
| Overwriting golden with new output right on failure | Baseline gets updated to match bugs | Change proposal + independent approval |
| Golden contains PASS cases only | Always-PASS validator breezes through | Include negative/boundary cases expecting FAIL |
| Comparing `COUNT(*)` of expected vs. actual | One missing + one duplicate cancel | Exact keysets + multiplicity |
| `SELECT DISTINCT` before auditing | Hides retries and duplicate emissions | Raw emission ledger + separate settled view |
| Deriving expected rules list from actual rows | Disabled rules vanish from denominator | Approved required-rule manifest |
| Dropping raw sources after saving golden outputs | Cannot prove candidates read real inputs | Keep source snapshots, receipts, digests |
| Joining against `latest` reference | Outputs drift from reference edits, not code | Pin reference snapshots / as-of |
| Using `NOW()` / `CURRENT_DATE` | Next-day replays shift rule windows | Frozen clocks |
| Omitting timezone/collation metadata | Results shift across runner hosts | Versioned runtime/locale |
| Treating shifted JSON key order as data bugs | False positives under semantic comparison | Contract-driven canonicalization |
| Ignoring meaningful array order | Masks ordering defects | Include ordinals in keys |
| Conflating SQL NULL, missing, and JSON null | Hides source completeness regressions | Presence/type-aware comparisons |
| Overly wide tolerances | Masks numeric regressions | Versioned per-metric thresholds |
| Zero tolerance on floating-point reductions | Order-dependent float noise flakes tests | Reproducible numerics or bounded tolerance |
| Using `Double` for money | Precision/rounding corruption | Integer minor units / `BigDecimal` |
| Comparing outcomes without reason codes | Same FAIL masks wrong root cause | Assert reason, version, and path evidence |
| Ignoring rule versions | V2 logic treated equal to V3 | Immutable version references |
| Overwriting duplicate keys on retry | Loses duplicate/conflict evidence | Compare-on-conflict + attempt ledger |
| Reference timeout ⇒ PASS | Dependency outages masquerade as clean data | `REFERENCE_NOT_READY` / `EVALUATION_ERROR` |
| Golden pass ⇒ clean production | Over-extrapolates fixture scope | Separate live metrics, sampling, drift monitors |
| Storing unredacted PII indefinitely in golden | Privacy/security breach | Synthetic/redacted controlled fixtures |
| Self-hashing payloads and calling it "trusted" | Breaks chain-of-custody checks | Match expected digests from authorized manifests |
| Generating expected and actual via one code path | Circular oracle | Independent reviews/implementations |
| Failing to verify expected manifest completeness | Incomplete baselines pass silently | Validate full source×rule expected matrices |
| Forcing dataset-level rules into per-record rows | Corrupts grain and denominators | Scope-specific expected result schemas |
| Job finished ⇒ regression passed | Exit codes ignore semantic diffs | Separate execution state from decision |
| Auto-waiving flaky failures permanently | Punches permanent holes in gates | Time-bound waivers with owners and expiry |
| Failing to block unexpected extra keys | Candidates emit phantom records | Reverse anti-joins |
| Checking total source count only | Dropped partitions cancel duplicates | Identity/partition reconciliation |
| Deleting historical golden versions on update | Destroys auditability of older rollouts | Versioned golden packages |
| Calling every diff a bug | Contracts evolve legitimately | Separate compatibility vs. migration suites |
| Calling every diff "intentional" | Normalizes real bugs | Change manifests and formal approvals |

## 21. Observability and Quality of the Test System Itself

A golden regression suite requires its own data quality monitoring: a suite **missing test cases** runs fast and reports 100% PASS while failing to vet new builds.

### 21.1. Metrics at Exact Grain

| Metric | Definition | Must Never Be Mistaken For |
| --- | --- | --- |
| `golden_package_available_n` | Traceable approved packages available | Executed test runs |
| `source_manifest_integrity_pass_n` | Manifest/source bytes verified for digest & authority | Clean business data |
| `expected_source_record_n` | Source records required in snapshot | Actual parser row count |
| `received_distinct_source_record_n` | Distinct source keys/versions ingested by candidate | All rules evaluated |
| `expected_required_rule_pair_n` | Sources × applicable required rules | Actual emission rows |
| `candidate_distinct_rule_pair_n` | Distinct logical actual result keys | Emission count including retries |
| `candidate_emission_row_n` | Output rows across all attempts | Distinct source records |
| `missing_required_rule_pair_n` | Expected pairs lacking actual results | Source defect count |
| `duplicated_actual_rule_key_n` | Logical keys with multiple emissions | Extra duplicate row count |
| `extra_duplicate_emission_row_n` | Sum of `count - 1` across duplicated keys | Duplicated key count |
| `unexpected_actual_key_n` | Actual logical keys outside expected | Allowlisted optional diagnostics |
| `outcome_mismatch_pair_n` | Expected/actual pairs with differing states | Defective business records |
| `false_negative_pair_n` | Expected FAIL → actual PASS | Missing results |
| `false_positive_pair_n` | Expected PASS → actual FAIL | Evaluator errors |
| `reference_unready_pair_n` | Pairs lacking finalized references | Defective upstream records |
| `evidence_verification_failure_n` | Unverified artifacts/digests | Rule logic defects |
| `candidate_runtime_p95` | Execution duration by suite/scope | Rule accuracy |
| `golden_baseline_change_n` | Golden versions updated with rationale | Production regressions |
| `golden_suite_disabled_n` | Suites disabled or waived per policy | Eliminated risk |
| `regression_failures_by_rule` | Diffs grouped by rule/version | Production data error rates |

### 21.2. Sample Dashboard for T1

```text
Golden G1:
  input source records expected:  6
  expected record-rule pairs:    18
  expected PASS pairs:           15
  expected FAIL pairs:            3

Candidate T1:
  execution state:            FINISHED
  input receipts (fixture):   6
  output emissions:          18
  distinct actual pairs:     17
  metadata-matching pairs:   15
  missing required pairs:     1
  duplicated pair keys:       1
  outcome mismatches:         1
  false negatives:            1
  decision:             REGRESSION_FAIL
  golden integrity:     DEMO_NOT_CRYPTO_VERIFIED
```

**Never report "100% coverage" just because 18 actual emissions / 18 expected pairs = 100%.** Exact logical pair coverage is `17/18≈94.44%` **before verifying outcomes**, while metadata match is `15/18≈83.33%`. These exact denominators expose "one missing + one duplicate" bugs.

### 21.3. Actionable Alert Triggers

| Signal | Owner / Next Step |
| --- | --- |
| Approved golden bytes/version altered | Security / CI platform incident |
| Golden manifest holds fewer expected rules than prior release | Data governance review |
| Candidate misses required rule pairs | Evaluator / orchestration owner; halt deploy |
| Candidate emits duplicate output keys | Idempotency / checkpoint owner |
| False negative hits a critical rule | Data steward + product owner; BLOCK |
| Reference version mismatch | Reference data owner; rerun with pinned snapshot |
| Spike in false positives post-Unicode parser update | Parser/schema owner; verify contract |
| Unexecuted suites yet CI turns green | CI/release controls incident |
| Runtime exceeds budget | Performance owner; check sinks/CPU/locks |
| Golden approaching retention expiry | Fixture/governance owner; swap with approved replacement |
| Reviewers auto-accept outcome shifts blindly | Golden governance/audit review |
| Suite shows 100% PASS with zero negative cases | Test-design coverage gap |

### 21.4. Summary Alerts Must Link to Detailed Diffs

Example alert:

```json
{
  "candidate_build": "candidate-build-042",
  "test_run_id": "T1",
  "golden_id": "G1",
  "regression_state": "FAIL",
  "missing_required_pair_n": 1,
  "duplicate_pair_key_n": 1,
  "outcome_mismatch_pair_n": 1,
  "blocking_diff_ref": "restricted:regression/T1/diffs-v1",
  "owner": "data-quality-platform"
}
```

Keep alerts restricted to **properly grained counts** and access-controlled pointers; detail payloads store `source version,rule ID/version,diff type,expected/actual reason,evidence refs`. Never send raw PII, card numbers, or tokens to broad alert channels.

## 22. Runbook When Golden Regression Fails

### Step 1 — Isolate and Capture Run Metadata

Log exact details:

```text
test_run_id
candidate commit/build digest
golden package version / source manifest
rule and reference versions
parser and canonicalization versions
evaluation_as_of / timezone
expected/actual source scopes
execution state and diff artifacts
```

**Never** retry casually against `latest` raw data or references, erasing reproducibility. If fixtures hold PII, investigate strictly inside **authorized environments**.

### Step 2 — Validate Context Before Blaming the Candidate

1. Is the golden package still approved, integrity-verified, and within retention?
2. Did the candidate read exact raw/source versions and all expected partitions?
3. Does the oracle carry complete rule expectations at exact versions/cutoffs?
4. Do reference snapshots, clocks, parsers, and normalizers match the compatibility contract?
5. Did runner environments, locales, or DB versions alter comparison semantics?
6. Did source bytes differ despite identical IDs?

If context fails verification, report **`INDETERMINATE_ENVIRONMENT`**. Never blame candidates for input mismatches, nor report PASS with unverified context.

### Step 3 — Classify Diffs, Prioritizing False Negatives

```text
MISSING_REQUIRED_RESULT
  -> skipped rule, executor timeout, missing source, wrong applicability

DUPLICATE_OR_CONFLICTING_EMISSIONS
  -> retries, join fanout, non-idempotent sink, wrong logical key

OUTCOME_MISMATCH (FAIL -> PASS)
  -> false negative, policy/code/parser/reference bug, or approved change

OUTCOME_MISMATCH (PASS -> FAIL)
  -> false positive or intentionally stricter rule; needs review

REASON_CODE_MISMATCH
  -> identical outcome, divergent root cause/diagnostics

RULE_VERSION_MISMATCH
  -> bad deploy/config or mixed migration versions

UNEXPECTED_RESULT
  -> input leak, unapproved rule, duplicate namespace, key mutation

EVIDENCE_REF_MISSING
  -> validator ran while artifact/checkpoint sink failed
```

In T1, prioritize **`O-002 CUSTOMER_REQUIRED FAIL→PASS`** because missing customers risk leaking past hard gates, while also resolving missing and duplicate items. **Never halt reconciliation on the first diff** when remaining diffs affect release scope.

### Step 4 — Trace Each Diff Back to Raw Inputs and Rule Code

Example O-002:

```text
golden source:
  raw record O-002/V1
  customer_id explicit JSON null

approved oracle:
  CUSTOMER_REQUIRED V3 = FAIL
  reason = MISSING_CUSTOMER

candidate:
  CUSTOMER_REQUIRED V3 = PASS
  evidence_ref = restricted:actual/T1/O-002/CUSTOMER_REQUIRED
```

Inspect **parser field presence**, JSON-null-to-SQL/Java mapping, references, and test cases. If candidates read string `"null"` instead of null, a conversion bug exists; verify via sanitized logs or field-type evidence.

For missing O-005, examine **attempt ledgers** to confirm whether the rule scheduled, timed out, skipped, or missed raw receipts. For duplicate O-001, check source keys, retry attempts, and sink idempotency keys; never blame "duplicate source customer" when input carries a single record version.

### Step 5 — Remediate One of Three Causes

- **Candidate bug:** fix parser/SQL/Java, keep G1 untouched, and rerun with a new candidate build/version.
- **Faulty golden oracle:** draft a change proposal, review raw/sources/rules, publish G1-v2; never overwrite G1-v1.
- **Intentional rule/business shift:** create a new migration golden, version rules/policies, and approve an expected-diff allowlist.

Until root cause is proven, maintain **`REGRESSION_FAIL/INDETERMINATE`** and block release; never default to whichever path takes less work.

### Step 6 — Rerun and Reconcile

1. Start a **new** regression run pinning the updated candidate build and golden IDs.
2. Verify source read receipts and approved expected rules.
3. Capture complete actual emissions and attempts.
4. Check missing, duplicate, unexpected keys, rule versions, outcomes, reasons, and evidence.
5. Check dataset/window metrics and relevant mutation tests.
6. Execute release-scoped security and performance gates.
7. Record the decision artifact and approval **separately** from execution state.

**Never mutate `T1` from FAIL to PASS once fixed.** Create `T2`, link remediation commits, and retain `T1` per retention policy to explain earlier release blocks.

## 23. Security, Cost, and Golden Snapshot Lifecycle

### 23.1. Production-Derived Golden Snapshots Can Be Highly Sensitive

Golden snapshots often retain **confirmed defective records** — bad emails, leaked tokens, customer identifiers, street addresses, or hostile free-text strings. Never copy raw payloads into public repos or CI logs merely because they are test fixtures.

| Concern | Control |
| --- | --- |
| PII/secrets in raw | Synthetic/redacted fixtures, restricted storage, classification |
| Overprivileged CI workers | Least privilege, isolated test envs, short-lived scoped creds |
| Failing assertion logs | Log source refs/reason codes only, never dump raw payloads |
| URL-accessed golden objects | Signed/expiring access + audits, never hardcode secrets |
| Manifest checksums | Expected digests from trusted authorities, key rotation |
| Retention & privacy deletion | Purging plans across raw, backups, DLQs, and derived lineage |
| Untrusted candidate builds | Sandboxed execution, network/egress blocks |
| Field-based SQL injection | Parameterized queries, never concatenate raw payloads |
| Audit / approval | Separate oracle-update permissions from deploy approval |

### 23.2. Never Hash PII and Claim Anonymization

A SHA-256 hash of an email or phone number is vulnerable to dictionary attacks against candidate lists. To link runs safely, use **permissioned source references** or policy-governed tokenization; **never** expose deterministic hashes of sensitive IDs on broad dashboards.

### 23.3. Retention Directly Governs Replayability

| Artifact Type | Permissible Storage | Upon Valid Expiry |
| --- | --- | --- |
| Raw golden bytes | Enables exact replay | Purge/mask per policy; stop promising exact replay |
| Synthetic/approved sanitized data | PII-free edge cases | Governed under separate retention |
| Golden expected outcomes | Rule-level oracle | Retain or redact per governance |
| Test emissions / findings | Regression diffs & incidents | TTL, archive metadata per policy |
| Reference snapshots | Exact lookup/replay | Report reference unavailable once expired |
| Approval / audit metadata | Rationale for baseline changes | Retain per permissions and audit rules |
| Backups / DLQ | Recovery within allowed windows | Synchronize deletion obligations |

**An EXPIRED golden must never auto-PASS** simply because raw bytes vanished. When only aggregates survive, audit capability is **`LIMITED`**; replace with a freshly approved golden or narrow regression assurance claims.

### 23.4. Scaling Suites Without Exhausting Resources

- **Small deterministic core:** fast, runs every commit, targeting critical positive/negative/boundary cases.
- **Medium realistic snapshots:** multi-source/multi-schema cases, runs per PR or release.
- **Large volume/performance:** checks memory, spills, cardinality, latency, and statistical invariants within budgets.
- **Production shadow monitor:** cannot replace golden approvals, yet catches quality drift under evolving traffic.

**Never trim critical tests to speed up slow CI without logging the risk.** Optimize using cached immutable artifacts, deterministic sharding, pre-staged references, and parallel execution while keeping full coverage and exact once-per-shard accounting.

## 24. Sample Test Matrix for Verified-Snapshot Regression

The tests below vet **both the comparison harness and the DQ engine**, because a faulty comparator lets suites turn green despite new regressions.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Golden G1 holds 6 expected source versions, 3 required rules | Golden expected matrix = 18 pairs |
| T02 | Golden holds 15 PASS and 3 known FAILs | Regression PASSes when candidate hits exact 15/3 per key |
| T03 | Candidate flips O-002/customer FAIL→PASS | `OUTCOME_MISMATCH`, critical false negative |
| T04 | Candidate drops O-005/currency result | `MISSING_REQUIRED_RESULT` |
| T05 | Candidate emits O-001/customer twice | `DUPLICATE_EMISSIONS`, even with both PASS |
| T06 | One missing + one duplicate keep total rows = 18 | Row count check must not report PASS |
| T07 | Candidate emits 17 distinct keys / 18 expected | Pair coverage deficit logged accurately |
| T08 | Candidate emits extra O-007 outside manifest | Reverse anti-join flags `UNEXPECTED_RESULT` |
| T09 | Candidate emits unapproved rule outside catalog | Unexpected rule flagged or gated by explicit allowlist |
| T10 | Candidate outputs matching rule_id with stale rule_version | `RULE_VERSION_MISMATCH` |
| T11 | Identical FAIL outcome with divergent reason | `REASON_CODE_MISMATCH` per contract |
| T12 | PASS outcome with blank evidence ref | `MISSING_EVIDENCE_REF` |
| T13 | Evidence ref populated yet storage object missing | Artifact verification fails; no release-grade PASS |
| T14 | Artifact byte digest disagrees with trusted manifest | Integrity incident and BLOCK |
| T15 | Self-computed digest compared against itself | Provenance/authenticity not `VERIFIED` |
| T16 | Golden package unapproved | `INDETERMINATE_NOT_RELEASE_GRADE` |
| T17 | Golden raw expired | Cannot promise exact replay; suite unavailable/limited |
| T18 | Approved golden modified in place | CI/audit integrity violation |
| T19 | Source manifest expects 6 while golden expected holds 5 | Preflight count/identity mismatch |
| T20 | Candidate ingests one source record short | Receipt/source coverage check FAILs |
| T21 | Candidate reads extra record outside manifest | Unexpected source receipt flagged |
| T22 | Candidate reads right key yet altered bytes | Raw digest/object version verification fails |
| T23 | Candidate reads identical record twice on retry | Attempt ledger tracks multiplicity; settled result idempotent |
| T24 | Single logical key yields two distinct outcomes | `CONFLICT`, never pick MIN/MAX as truth |
| T25 | Single key yields two identical emissions | Multiplicity caught; policy governs allowable attempts |
| T26 | Running `SELECT DISTINCT` pre-audit hides duplicate | Comparator test itself FAILs |
| T27 | Expected rules derived from actual emissions | Mutation dropping one rule must still get caught |
| T28 | `NOT_APPLICABLE` without applicability proof | Not accepted as passing |
| T29 | Candidate reference lookup times out | `EVALUATION_ERROR`, never turn into source invalid |
| T30 | Unfinalized reference | `REFERENCE_NOT_READY`; never fake PASS |
| T31 | `NOW()` used instead of frozen clock | Regression catches non-determinism |
| T32 | Candidate uses `ref-currency-v3` against golden v2 | Context mismatch; dedicated migration test needed |
| T33 | JSON object reorders keys | Semantic compare can MATCH per canonicalization |
| T34 | Order-sensitive JSON array swaps element positions | Ordinal/path comparator reports mismatch |
| T35 | Absent field flips to JSON null | Distinguish presence semantics per schema |
| T36 | Unicode NFC vs. NFD text field | Normalize only if contract allows |
| T37 | String `" A "` trimmed where key preserves spaces | Catch semantic regression; avoid over-normalizing |
| T38 | Decimal 1.0 vs. 1.00 | Compare numerically or by scale per contract |
| T39 | Minor units 100 vs. 100.01 | Exact-money assertion FAILs; reject loose tolerances |
| T40 | Two timestamps in different offsets at identical instant | Instant comparator PASSes when contract specifies instants |
| T41 | Business date computed under wrong timezone | Timeliness regression FAILs |
| T42 | Parser coerces SQL NULL to text `"null"` | Negative case O-002 catches false negative |
| T43 | Compatible new field added with valid default | Schema-migration suite runs; expected delta reviewed |
| T44 | Rule V4 exempts customer for country X | Migration golden carries applicability evidence |
| T45 | Rule alters semantics while retaining version V3 | Governance/version audit FAILs |
| T46 | Candidate output shifts from source V2 vs. V1 | Source snapshot mismatch, not candidate bug |
| T47 | Golden oracle later found mis-reviewed | Change proposal/new golden version preserving audit |
| T48 | Candidate build auto-overwrites golden on failure | CI policy blocks it |
| T49 | Golden contains valid data only; always-PASS validator | Negative-case coverage test catches gap |
| T50 | Mutation deletes one candidate result | Suite pinpoints missing source–rule pair |
| T51 | Mutation duplicates retry emission | Suite catches duplicate logical key |
| T52 | Mutation scrambles item/discount flattening | Dataset/grain-specific golden catches mismatch |
| T53 | Dataset uniqueness checked per shard independently | Global scope check catches cross-shard duplicate |
| T54 | Late event past watermark shifts outcome | Versioned window snapshot / retraction test |
| T55 | Sampling fallback alters seed or frame | Reproducibility/uncertainty context mismatch |
| T56 | CI runs only 9/10 mandatory golden suites | Coverage gate FAILs instead of reporting 9/9 PASS |
| T57 | One shard drops while another doubles output | Identity-level union reconciliation catches both |
| T58 | P95 runtime spikes 10x while outcomes stay right | Performance gate / risk review per policy |
| T59 | Both oracle and actual share the same parser bug | Independent reviews, mutations, and properties catch it |
| T60 | Run FINISHED, regression FAIL, 3 invalid golden records | Track three separate states rather than collapsing to SUCCESS |
| T61 | CI logger prints raw customer payload in diff | Privacy/security gate BLOCKs |
| T62 | Candidate attempts external network call inside fixture | Sandbox/egress policy blocks it |
| T63 | Reviewer flips expected FAIL→PASS lacking diff manifest | Golden approval gate BLOCKs |
| T64 | Waived suite's expiry lapses while CI stays green | Waiver expiry/owner gate FAILs |

### 24.1. Verifying the Reconciliation Harness with Mutation Tests

A comparator can share flaws with candidates — for example, checking `COUNT(*)` only. A mutation test:

```text
Input fixture:
  golden = 18 distinct required pairs
  candidate = 17 distinct pairs + 1 duplicate

Expected behavior:
  audit finds 1 missing and 1 duplicated key

Broken comparator behavior:
  PASS because total rows match
```

This mutation must **FAIL comparator tests**. Likewise, if flipping O-002 FAIL→PASS produces zero alarms, the suite **lacks assurance** despite high case counts or line coverage.

### 24.2. Test Matrix Across All Six Quality Dimensions

| Dimension | Positive Case | Negative / Mutation Case |
| --- | --- | --- |
| Completeness | 6/6 sources, all 18 results | Dropped source/rule masked by unchanged total rows |
| Validity | Valid VND/USD | `XYZ` reported PASS |
| Accuracy | 1,000 minor units conserved | Scaled to 100,000 by currency multiplier bug |
| Consistency | Header matches item sums at right grain | Sibling join multiplies rows and inflates sum |
| Uniqueness | One logical result per source/rule | Retries emit two final side effects |
| Timeliness | Frozen cutoffs and source versions | `NOW()` or late corrections silently shift baseline |

**One rule can span multiple dimensions**, yet metrics and grains must stay explicit. For instance, duplicate emissions violate pipeline output uniqueness and distort sums, without meaning source business defects rose.

## 25. Practice Exercises

### 25.1. Scenario A — Understanding Golden G1

Using fixture `G1/T1`:

1. How many source records, required rules, and expected record–rule pairs exist?
2. How many PASS and FAIL outcomes exist in golden? Which records/rules FAIL?
3. Why are defective O-002/O-003/O-004 retained inside golden?
4. What limitations do `approved_state=DEMO_ONLY` and `integrity_state=DEMO_NOT_CRYPTO_VERIFIED` indicate?
5. If a candidate outputs exact 15 PASS + 3 FAIL on matching keys, can regression PASS even while sources carry defects?
6. If a candidate emits 18 PASS, which discrepancy categories will regression report?
7. Why is a raw backup insufficient as a golden regression package?
8. If the customer reference version changes between runs, should outcome diffs immediately blame candidate code?

### 25.2. Scenario B — Finding the Three Regressions in T1

9. How many expected pairs, candidate emission rows, and candidate distinct pairs exist?
10. Which record/rule pair is missing? Why does total row count stay 18?
11. Which pair is duplicated? Could that imply a duplicate customer record upstream?
12. Which pair is a false negative? Why is it worse than the engine simply running slowly?
13. For T1, how many pairs are metadata-matching vs. problematic?
14. What distinct types of coverage/compatibility do `17/18` and `15/18` measure?
15. Write SQL finding expected rule pairs lacking candidate emissions.
16. Write SQL finding logical keys with multiple emissions, listing attempt IDs.
17. Write SQL finding actual keys outside the expected universe.
18. Why isn't `SELECT DISTINCT` safe before running checks?

### 25.3. Scenario C — Designing Regression Gates

19. List at least 12 manifest fields needed for contextual reproducibility.
20. Propose identity keys for source records, logical rule results, and execution attempts.
21. When an expected rule fails to run due to timeout, what is the right outcome? Can it mark PASS?
22. If golden raw expired past retention while expected metadata survives, what caveats apply to replay conclusions?
23. Why can't SHA-256 prove business accuracy?
24. Design a mandatory gate against false negatives, missing rules, and extra outputs.
25. If a source snapshot holds 10,000 records yet a candidate reads only 9,999, which check catches it independently of outcomes?
26. If source receipts show all IDs yet payload bytes differ from approved raw, what must happen?

### 25.4. Scenario D — Semantic Comparison

27. Two JSON objects share keys/values in different key orders. When is this MATCH vs. FAIL?
28. Two JSON arrays share elements in swapped order. When is sorting permitted?
29. What does `BigDecimal("1.0").compareTo(BigDecimal("1.00"))` return, and why does `equals` differ?
30. A money field stores minor units; compare exactly or allow a 1% tolerance?
31. Do matching instants in `Z` and `+07:00` always share the same business date across all reports?
32. Are absent fields and explicit JSON null always equivalent?
33. Is a rule randomly sampling 100 records per run suitable for deterministic per-record golden comparisons?
34. When business rule V4 intentionally flips expected outcomes for 10 records, how should golden be updated?

### 25.5. Scenario E — Operations, QA, and Security

35. A comparator compares expected vs. actual counts and marks T1 PASS. Which mutation exposes this broken comparator?
36. A suite scores 100% PASS yet contains only positive cases. What does it prove, and what is missing?
37. A pipeline defines 10 mandatory golden suites while CI runs only 9; can we report 9/9 PASS and deploy?
38. A diff alert includes raw emails/card numbers. How should you fix the pipeline while preserving traceability?
39. A golden containing sensitive data must be purged per policy. How do you maintain testing without unlawful retention?
40. Propose a minimal run report for T1 allowing data stewards/engineers to separate source, rule, execution, and evidence failures.

## 26. Answers and Explanations

### 26.1. Questions 1–8: Golden G1

1. **6 source record versions**, **3 required rules** applying to all records, yielding **18 expected record–rule pairs**. These are expected pair **logical keys**, not worker execution counts.
2. Golden has **15 PASS, 3 FAIL**: O-002/CUSTOMER_REQUIRED (`MISSING_CUSTOMER`), O-003/AMOUNT_NONNEGATIVE (`NEGATIVE_AMOUNT`), O-004/CURRENCY_ALLOWED (`CURRENCY_NOT_ALLOWED`).
3. Because "golden" means **expectations known accurately** per scope and policy, not defect-free sources. Negative cases detect disabled validators or parsers turning nulls into fake valid strings.
4. `DEMO_ONLY` means no official release-grade approval; `DEMO_NOT_CRYPTO_VERIFIED` means byte integrity against trusted manifests isn't verified. Lesson SQL runs for study, **never authorizing production deployment**.
5. **Regression metadata can MATCH** across all 18 pairs and versions; release-grade regression still demands source integrity, approvals, and dataset-level gates. **Source data still holds 3 defects**; these are distinct decisions.
6. With 18 distinct keys all PASS, at least **3 `OUTCOME_MISMATCH`** errors hit the three expected FAILs. If `18 PASS` includes duplicates/drops, additional diffs surface; never rely on total PASS counts alone.
7. Raw backups **lack reviewed oracles, rule/applicability catalogs, cutoff/reference versions, approvals, and comparison contracts**. Replaying inputs without knowing right outputs is not evidenced regression testing.
8. No. Compare source, reference, rule, clock, and parser versions first. When references shift, run dedicated migration/shadow suites or pin the original golden reference version.

### 26.2. Questions 9–18: Candidate T1

9. `expected=18`, `actual emissions=18`, `distinct actual pairs=17`.
10. **`O-005/CURRENCY_ALLOWED`** has no result. A duplicate O-001/customer offsets the count so total rows stay 18.
11. **`O-001/CUSTOMER_REQUIRED`** emitted twice from attempts A1 and A2. That is a **duplicate logical-key emission**, not evidence of duplicate upstream customer rows.
12. **`O-002/CUSTOMER_REQUIRED`**: expected FAIL, actual PASS. This is a **false negative**, risking letting missing customers slip past hard gates; typically worse than slow execution because the system projects false safety.
13. **15 metadata-matching expected pairs**, **3 problem pairs**: 1 missing, 1 duplicate, 1 mismatch.
14. `17/18≈94.44%` measures coverage of **distinct logical result keys** prior to checking accuracy; `15/18≈83.33%` measures **metadata match rate across the expected matrix**. Neither proves artifact byte integrity.
15. Use expected→actual anti-join via the view:

```sql
SELECT
    source_record_id, source_version_id, rule_id
FROM dq_reg_expected_actual_audit
WHERE test_run_id='T1'
  AND audit_state='MISSING_REQUIRED_RESULT';
```

**Expected:** O-005/V1/CURRENCY_ALLOWED. If golden itself misses expectations, handle `GOLDEN_EXPECTATION_MISSING` prior to trusting results.

16. Group raw emissions by logical key:

```sql
SELECT
    source_record_id, source_version_id, rule_id,
    COUNT(*) AS emission_n,
    ARRAY_AGG(
        attempt_id ORDER BY emission_id
    ) AS attempts
FROM dq_reg_actual_emissions
WHERE test_run_id='T1'
GROUP BY source_record_id, source_version_id, rule_id
HAVING COUNT(*) > 1;
```

**Expected:** O-001/V1/CUSTOMER_REQUIRED has 2 emissions, attempts `{A1,A2}`.

17. Reverse anti-join on actual keys:

```sql
SELECT a.source_record_id,
       a.source_version_id,a.rule_id
FROM dq_reg_actual_key_rollup AS a
LEFT JOIN dq_reg_expected_actual_audit AS e
  ON e.test_run_id=a.test_run_id
 AND e.source_record_id=a.source_record_id
 AND e.source_version_id=a.source_version_id
 AND e.rule_id=a.rule_id
WHERE a.test_run_id='T1'
  AND e.rule_id IS NULL;
```

**Expected:** 0 rows in T1; injecting O-007 into actual serves as a mutation test caught here.

18. `DISTINCT` collapses duplicates **before proving whether retries, fanouts, or conflicts occurred**, erasing attempt traces. For idempotent settled results, use dedicated keys/transactions while retaining emission ledgers and duplicate audits.

### 26.3. Questions 19–26: Gate Design

19. Manifest fields: `golden_id/version, source_manifest_ref, source_snapshot_ref, source schema version, parser build, rule set/version, reference snapshot IDs, evaluation_as_of, time zone, canonicalization version, expected source record count/grain, expected rules count, approved expectation refs, digest algorithm+representation, verified digest/attestation, approval state+reviewer, retention/sensitivity, replay capability` (at least 12 clearly scoped fields).
20. Source: `(source_namespace,source_record_id,source_version_id)`. Logical result: `(test_run_id,source_key,rule_id,scope_key)`. Execution attempt: `(test_run_id,attempt_id)` linked via lineage without replacing business identity.
21. Unexecuted rule: **`NOT_EVALUATED/MISSING_REQUIRED_RESULT`**. Failed attempt: **`EVALUATION_ERROR`**. Neither is PASS, nor proves source data failed.
22. Report **`REPLAY_LIMITED/UNAVAILABLE`** without promising exact byte replays; never recover expired bytes illicitly from backups/DLQs. Constrain claims strictly to surviving valid metadata/aggregates.
23. SHA-256 verifies raw bytes match an authoritative digest; it does not prove rules/thresholds are right, amounts accurate, or sources trustworthy semantically.
24. Gates must **BLOCK if `false_negative_n > 0`, `missing_required_pair_n > 0`, `duplicate/conflict final keys > 0`, `unexpected non-allowlisted keys > 0`, or source/approval/integrity fails** within matching golden versions; optional warnings never override hard gates.
25. Reconcile **expected source manifest IDs/versions** against **actual input receipts** bidirectionally across partitions/files. Never infer complete reads from output emission counts.
26. Check **raw byte/object version SHA-256** against trusted manifest digests; mismatches emit `SOURCE_INTEGRITY_MISMATCH` and block or isolate runs without declaring golden comparisons valid.

### 26.4. Questions 27–34: Semantics

27. If verifying **JSON object semantics** under a key-order-agnostic canonicalization version, MATCH. If verifying **raw byte fidelity/signatures**, byte differences ⇒ FAIL. Always declare comparison modes and representations.
28. Normalize array order only when **schemas specify unordered sets** with stable element identities. Ordered line items require preserving ordinals; sorting hides ordering bugs.
29. `compareTo` returns **0** for numeric equality; `equals` returns false due to differing `BigDecimal` scales. Match comparison method to field contract.
30. Minor-unit monetary fields warrant **exact integer comparison**. Reject 1% tolerances that hide lost/inflated money; restrict policy-backed tolerances strictly to truly approximate metrics.
31. Identical instants can map to different **business dates** across calendars, timezones, or cutoffs. Compare UTC instants for instant rules; compare calendar/timezone business dates for date-partition rules.
32. No. **Absent fields**, **explicit JSON null**, and **SQL NULL** carry distinct parser/schema/contract semantics requiring presence/type-aware evidence.
33. Unsuitable for exact per-record comparison if samples re-roll per run. Pin **frames, seeds, sampled IDs, strata/weights, and reference versions** or apply uncertainty-aware statistical checks rather than comparing differing random draws.
34. Author **rule V4** and a **new golden version** carrying reviewed expected-diff manifests, applicability scopes, approvals, and migration/shadow runs. Never overwrite V3 or auto-accept diffs.

### 26.5. Questions 35–40: Operations & Security

35. **One missing + one duplicate** yields `COUNT(actual)=COUNT(expected)=18`. Count-only comparators falsely PASS; require tests catching missing O-005/currency, duplicate O-001/customer, and O-002 FAIL→PASS mutations.
36. Proves positive cases pass yet fails to prove defects are caught. Add negative (known FAIL), boundary, null, invalid-type, reference, and infra-failure cases.
37. No. **10 mandatory suites expected, 9 executed** is a missing required suite. Report 9/10 coverage and BLOCK/INDETERMINATE rather than shrinking the denominator to 9/9 PASS.
38. Replace raw payloads with **permissioned source version/refs, rule/paths, reason codes, diff types, and evidence pointers**; sanitize aggregate logs/alerts and gate raw views via audited RBAC/ABAC evidence services.
39. Migrate to reviewed synthetic/redacted fixtures preserving target boundaries, bumping golden versions and approvals. Purge expired raw copies/backups per retention and declare limits on retired baselines.
40. Sample run report:

```json
{
  "test_run_id": "T1",
  "candidate_build": "candidate-build-042",
  "golden_id": "G1",
  "golden_approval": "DEMO_ONLY",
  "golden_integrity": "DEMO_NOT_CRYPTO_VERIFIED",
  "evaluation_as_of": "2026-12-09T23:00:00Z",
  "rule_manifest_version": "rules-v3",
  "reference_snapshot_ref": "restricted:references/G1-ref-v2",
  "execution_state": "FINISHED",
  "expected_source_n": 6,
  "candidate_source_receipt_n": 6,
  "expected_rule_pair_n": 18,
  "actual_emission_n": 18,
  "distinct_actual_pair_n": 17,
  "metadata_match_pair_n": 15,
  "missing_required_pair_n": 1,
  "duplicated_pair_key_n": 1,
  "outcome_mismatch_pair_n": 1,
  "confirmed_false_negative_pair_n": 1,
  "regression_decision": "REGRESSION_FAIL",
  "release_allowed": false,
  "diff_artifact_ref": "restricted:regression/T1/diffs-v1",
  "owner": "data-quality-platform"
}
```

This is a **report fixture**. Live deployments add authoritative raw source digests, object versions, candidate execution evidence, permissions/retention, reviewers/approvers, and per-diff reason codes without mistaking `DEMO_ONLY` metadata for real approvals.

## 27. Implementation Checklist for Golden-Snapshot Regression

- [ ] Define **testing purpose**: compatibility, migration, shadow, performance, or production drift; never mix incompatible expectations.
- [ ] Assign **immutable golden package IDs and versions**; never overwrite baselines in place on failure.
- [ ] Store **immutable input/source snapshots** with namespaces, files/partitions/record IDs, and versions.
- [ ] Maintain **authoritative source manifests** capturing full expected identity frames rather than taking `COUNT(actual)` as expected.
- [ ] Preserve parser/schema/normalizer versions, duplicate object-key rules, and JSON null vs. absent semantics.
- [ ] Pin **reference data versions**, policy/rule bundles, and all thresholds/parameters.
- [ ] Include **evaluation_as_of / frozen clocks**, timezone/calendar versions, and windows/watermarks where applicable.
- [ ] Log sampling frames, seeds, weights, and `n` for sampled rules instead of claiming full censuses.
- [ ] Separate **golden inputs**, **approved expected oracles**, and **candidate actual outputs** into distinct objects.
- [ ] Derive oracles from independent reviews or verified computations, never candidate runs.
- [ ] Populate golden suites with known PASS, known FAIL, boundaries, missing/null/wrong-type, and reference-unready cases per risk.
- [ ] Build an **independent expected required-rule manifest** so disabled/unexecuted rules surface as missing.
- [ ] Verify completeness of the expected `source × applicable required-rule` matrix **before** trusting oracles.
- [ ] Match exact source/record/scope grains; maintain separate manifests and metrics for dataset/window/group rules.
- [ ] Bind rule ID/version, expected outcome/reason/metric unit, and required evidence/refs to every expectation.
- [ ] Execute candidates **independently** over matching raw source and reference snapshots, never copying oracles to actuals.
- [ ] Capture candidate build digests, parser/build configs, run IDs, attempt IDs, and execution diagnostics.
- [ ] Record **candidate source receipts** to confirm source identity coverage beyond output counts.
- [ ] Verify raw/object versions, bytes, and digests against **trusted manifests** rather than self-hashing actuals.
- [ ] Block metadata-only matches from auto-passing as release-grade when integrity or approvals are missing.
- [ ] Retain raw **emissions/attempts** prior to deduplication so retries risking duplicate effects remain visible.
- [ ] Reconcile **expected → actual** for missing pairs, duplicate keys, and version/outcome/reason mismatches.
- [ ] Reconcile **actual → expected** for unexpected source/rule/scope keys.
- [ ] Check multiplicity per logical key rather than trusting `COUNT(*)` or `DISTINCT`.
- [ ] Flag conflicting fingerprints on identical keys rather than hiding them with `ON CONFLICT DO NOTHING`.
- [ ] Distinguish **`execution_state=FINISHED`** from **`regression_decision=PASS/FAIL/INDETERMINATE`**.
- [ ] Distinguish **regression correctness** from **source business quality**.
- [ ] Never coerce `NOT_EVALUATED, EVALUATION_ERROR, REFERENCE_NOT_READY` to PASS or N/A.
- [ ] Enforce scope/applicability evidence and policy versions on `NOT_APPLICABLE`.
- [ ] Compare money minor units with exact integer/`BigDecimal` semantics and units rather than loose tolerances.
- [ ] Guard float/statistical tolerances with explicit units, abs/relative budgets, and approved comparator versions.
- [ ] Use versioned canonicalization for JSON objects while keeping ordinals on ordered arrays.
- [ ] Limit Unicode/whitespace/collation/timezone normalization to contract-approved rules without erasing meaningful diffs.
- [ ] Retain excluded generated run metadata inside audit/run evidence.
- [ ] Run pre-deploy **mutation tests** deleting results, duplicating emissions, flipping FAIL→PASS, and shifting references.
- [ ] Track source coverage, required-pair coverage, metadata matches, FNs/FPs, missing, duplicates, extras, and integrity failures separately.
- [ ] Enforce release blocks on critical FNs, missing required gates, and source integrity mismatches per policy.
- [ ] Never renormalize PASS rates over filtered actuals and claim full coverage.
- [ ] Execute all **mandatory golden suites**; require owners, reasons, expiries, and approvals for any waivers/disables.
- [ ] Use **new golden versions + reviewed diff allowlists** on intentional semantic updates instead of auto-updating baselines.
- [ ] Maintain separate compatibility and migration suites for schema/reference/policy upgrades.
- [ ] Issue new run IDs linked to remediations after fixes rather than overwriting failed historical runs.
- [ ] Persist diff artifacts with source record/version, rule ID/version, expected vs. actual, and reason codes.
- [ ] Protect raw/PII, tokens/secrets, and findings in CI logs via restricted evidence refs and least privilege.
- [ ] Enforce retention/deletion policies across golden raw data, oracles, candidate outputs, backups, and DLQs.
- [ ] Report `REPLAY_LIMITED/UNAVAILABLE` upon raw expiry instead of retaining sensitive data past policy.
- [ ] Prefer reviewed synthetic/redacted golden data wherever possible to minimize sensitive production dependencies.
- [ ] Verify object integrity, authority, and matching candidate/golden versions at CI and release-approval stages.
- [ ] Never declare production clean solely from golden passes; combine monitoring, profiling, sampling, and drift checks.
- [ ] Before marking `WRITTEN` in lesson workflows, review full Markdown and preserve YAML metadata untouched; deep academic QA runs as a separate step.

## 28. Key Takeaways

**Regression testing with verified data snapshots is not comparing two totals or blindly approving fresh outputs.** It reconciles **sources, scopes, rules, versions, and evidence**: frozen records paired with authoritative expected manifests → independently reviewed oracles → candidates run in matching contexts → all emissions and artifacts captured → bidirectional reconciliation → controlled regression and release decisions.

In the **DATA_QUALITY** module, golden snapshots must include **valid records, known defects, and unverified states** to ensure systems preserve **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. PostgreSQL catches **one dropped rule masked by one duplicate emission despite unchanged `COUNT(*)`**, while Java 17 enforces independent checks on logical keys, multiplicity, and reason codes. **Trustworthy test outcomes remain traceable down to exact source versions, rule versions, and evidence — and a baseline is only truly "golden" when verified, approved, and governed under strict change control.**









