# Reconciling Code, Configuration, Schema, and Reference Data Changes

## Lesson Objectives

In **DATA_QUALITY**, a jump in error rates right after a system deployment **does not by itself prove the new commit is the cause**. Simultaneously, changes may occur in **processing code**, **configuration**, **source schema/payloads**, and **reference data tables**. Worse, a bug might trigger only when **two changes interact**: old code does not support a new field, or a reference snapshot is joined at the wrong business time.

This lesson belongs to the **Root Cause Analysis** chapter on the topic **"Reconciling Code, Configuration, Schema, and Reference Data Changes"**. Learners move from **detecting signals** to **reconciling facts, formulating and falsifying hypotheses, controlled reproduction, impact quantification, remediation, and preventing recurrence**.

The lesson stays grounded in **DATA_QUALITY** scope: assessing **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; practicing data profiling, rules and metrics, anomaly detection, defective record handling, pipeline monitoring, and quality gates in **SQL and Java**. Never reduce RCA to "whether schema is valid"; a JSON-schema-valid record can still hold an inactive reference key or wrong amount.

After this lesson, you can:

1. Distinguish **symptoms, contributing factors, root causes, defect mechanisms, trigger conditions, and downstream consequences**.
2. Collect reproducible evidence including **artifact hashes, code commits, config snapshots, schema contracts, reference effective times, input IDs, watermarks, as-of timestamps, and rule outcomes**.
3. Design **before/after** matrices while **holding input data constant** as each pipeline axis varies.
4. Avoid fallacies: **post hoc**, **different sample populations**, **shifting denominators**, **data leakage**, **temporal look-ahead**, and **varying multiple variables at once**.
5. Use PostgreSQL to replay **12 business events** across **10 version scenarios**, isolating four independent defect mechanisms on the fixture.
6. Use Java 17 to implement a replay evaluator, cross-check results against the SQL scenarios, and practice guardrails.
7. Estimate **known affected IDs** and **potential blast radius**, distinguishing data defects, logic bugs, and approved business changes.
8. Build a playbook to fix the right axis, **quarantine/reprocess with audits**, expand regression tests, and monitor post-deploy.

**Note:** All data, versions, timestamps, system names, and contracts in this lesson are **synthetic**. Causal conclusions hold strictly **within the fixture under its defined controlled assumptions**. In production, independently verify input evidence, runtime logic, sources-of-truth, and actual impacts.

---

## 1. Data RCA Differs from Finding a Suspicious Line of Code

Consider the symptom: at 10:15, the rate of order stream records with a valid customer code drops from near 100% to **4/12 = 33.33%**. The pipeline recently saw four changes.

Hasty reaction: "Code-v2 deployed right before, roll back code." Yet if rolling back code only restores **2/8 failing records**, six errors remain from other sources. Conversely, altering a reference table without authority verification can mask a **valid business change** and cause the system to accept expired codes.

RCA does not stop at identifying **who changed something last**. It answers:

- What **changed**, and at which exact version/effective time?
- Which change **affected the failing records**, via what mechanism?
- If **only one factor changes** while holding input and the other three factors fixed, does the outcome change?
- Is it a genuine data defect, false-positive rule, stale/wrong reference, or missing evidence?
- Which root cause has an owner and specific correction?
- Do we need to **block publish, fix source data, fix rules, roll back an artifact, or backfill**?
- What evidence proves the incident is resolved and **will not recur**?

### 1.1. Layers in a Causal Tree

| Layer | Example | How to Verify |
| --- | --- | --- |
| **Symptom** | Surge in `MISSING_CODE` and `REFERENCE_INACTIVE`. | DQ metrics, sample IDs, reason codes. |
| **Direct mechanism** | Parser reads wrong key, untrimmed code, inactive ref. | Trace field extraction, joins, effective times. |
| **Trigger condition** | Payload starts sending `buyer_code`, new config activates. | Producer event contract, config resolution. |
| **Contributing factor** | No canary on VIP cohort, missing schema compatibility tests. | Test coverage, release change history. |
| **Plausible root cause** | Parser v2 hardcodes wrong `account_code` for VIP. | Counterfactual holding source/ref constant. |
| **Control gap** | Reference snapshot not pinned to event time. | Data lineage and reference lookup logs. |
| **Consequence** | Records quarantined, consumers lack data. | Delivery logs, publish manifests, incident review. |

An RCA can have **multiple root causes**. "Root" is an explanatory depth sufficient to produce an **action preventing recurrence with an owner and evidence**; it does not have to be a single event. "Root cause" is not personal blame.

### 1.2. Four Axes to Reconcile

<text color="secondary" size="sm">In this example, C/K/S/R always denote four **distinct version axes**, not four time periods.</text>

| Axis | Change Pattern | Typical Symptoms | Evidence to Collect |
| --- | --- | --- | --- |
| **C — Code** | Commits, parsers, mappers, join predicates, dedup rules, math logic. | Errors appear only on VIP or a specific code branch. | Git commit/artifact digest, build ID, tests, stack traces, field traces. |
| **K — Configuration** | Enable/disable trim, required fields, severity thresholds, timezones, feature flags. | Errors vary by tenant, environment, or config resolution. | Config version, effective scope, resolved runtime snapshot, overrides. |
| **S — Schema/structure** | `customer_code` renamed to `buyer_code`, nested shape, type, enum. | Parser gets NULL, schema compatibility fails, fields shifted. | Producer schema ID, PII-masked payload samples, contract version, mappings. |
| **R — Reference** | Master active/inactive flags, mappings, price lists, CDC snapshots, valid times. | Lookup no-match, stale keys, effective-date mismatches. | Reference snapshot, authority, `valid_from/to`, CDC offsets, business approvals. |

Also examine **input data**: sources can shift distribution or tenant mix even when code, config, schema, and ref stay unchanged. This is a confounding axis that must be **held constant in replays**, never ignored.

### 1.3. Temporal Correlation Is Insufficient

These events can occur concurrently:

- Commit C2 deployed at **09:44**.
- Config K2 activated at **09:46**.
- Source schema S2 began appearing at **09:48**.
- Reference snapshot R2 published at **09:50**.
- Failing events carry event time around **10:02**.
- DQ profile evaluated at **10:15**.

Looking at the timeline alone cannot isolate each axis's contribution. You need **controlled replays on identical populations and inputs**, exact versions, no future reference look-ahead, and **factorial matrices** when interactions exist.

## 2. Write the Investigation Contract Before Inspecting the "Suspect Commit"

### 2.1. Scope, Population, and Grain

**Incident question:** "On the exact 12 order events of snapshot `casebook-v1` (event time 10:02 on 2026-12-10), which customer-code errors does pipeline stack C2/K2/S2/R2 produce, and which changes are necessary conditions or contributing factors?"

**Evaluation grain:** one **logical event** with a unique `event_id`. The fixture contains `E01`–`E12`, with no mid-flight CDC revisions. Production may contain raw technical retries and revisions sharing a business key; deduplicate properly by `(source_id,event_id,revision)` or the matching identity contract.

**Input groups:**

- `NEW_ALIAS`: E01–E02, producer renames `customer_code` to `buyer_code`.
- `VIP_PATH`: E03–E04, parser C2 picks the wrong key solely on the VIP branch.
- `PADDED`: E05–E06, code `C01` has whitespace padding in raw input.
- `REF_CODE`: E07–E08, uses code `C02` marked inactive in R2.
- `CONTROL`: E09–E12, code `C03` unaffected by the four changes.

All events carry a **semantic customer code** in the synthetic source data; none are truly missing in the source logical record. `MISSING_CODE` errors originate in the **extractor** when the parser fails to read the right key. This is fundamentally different from a source actually omitting a customer code.

### 2.2. Which Authority Defines "Correct"?

To judge whether a change is a **bug** or a **valid policy update**, you need an authority external to the implementation:

- **Schema contract:** producer S2 is approved to emit `buyer_code` for NEW_ALIAS; consumers must support that schema during the transition window.
- **Code contract:** parser C2 must preserve the `customer_code` path for VIP; `account_code` is not a customer identifier field.
- **Config contract:** source `customer_code` values may carry padding; normalizing with `trim` before lookup is owner-approved for the casebook.
- **Reference contract:** code `C02` is valid at event time **10:02 on 2026-12-10**; R2 marking it inactive early violates the synthetic authoritative table.

**Crucial:** Replaying `C02` against R1 only proves **R2 changed the verdict**, not by itself that R2 is wrong. In the fixture, an **independent approved reference contract** confirms C02 is valid. In real systems, if deactivation was properly owner-approved, the root cause may be the **source sending an expired code**; never blindly "fix the reference to PASS".

### 2.3. Distinguishing Timestamps

| Timestamp | Meaning |
| --- | --- |
| `event_time` | Business timestamp of the event, used for reference validity when contract requires. |
| `source_updated_at` | When the producer modified the record or revision. |
| `ingestion_time` | When the platform received the event; may lag or retry. |
| `deployed_at` | When a code artifact took effect in runtime. |
| `config_effective_at` | When resolved config took effect, including tenant overrides. |
| `schema_activated_at` | When source actually began emitting the new field/shape. |
| `reference_valid_from/to` | Business validity interval of a code. |
| `reference_loaded_at` | When reference data entered the warehouse; may differ from valid time. |
| `assessed_as_of` | Snapshot computing quality metrics; cannot "see" future fixes. |

**Never** query reference tables at investigation time 11:00 to explain a 10:02 event without recording `as-of` and revisions. Post-incident data changes introduce **temporal look-ahead** and faulty reproductions.

## 3. Build a Hypothesis Matrix Before Concluding

### 3.1. Four Hypotheses with Clear Mechanisms

| ID | Hypothesis | What Will Be Observed If True | How to Falsify |
| --- | --- | --- | --- |
| H-C | C2 reads `account_code` instead of `customer_code` for VIP. | E03/E04 missing after changing only C1→C2. | Replaying C2 on standard payload still reads C01. |
| H-K | K2 disables trim. | E05/E06 lookup `" C01 "` no-match when changing only K. | K1/K2 on same input still produce identical normalized code. |
| H-S | S2 renames field to `buyer_code` for NEW_ALIAS before parser supports it. | E01/E02 missing when changing only S1→S2. | Actual schema payload still carries `customer_code`. |
| H-R | R2 marks C02 inactive before approved effective end. | E07/E08 become REFERENCE_INACTIVE when changing only R. | Source authority verifies C02 truly expired. |

Each hypothesis should include:

1. Mechanism specific enough for **testable predictions**.
2. Principled selection of affected IDs, avoiding cherry-picking only FAIL cases.
3. Negative controls that must remain **unchanged**.
4. Expected observations when changing one factor while holding the other three fixed.
5. Authoritative evidence confirming business correctness.
6. Owner of the change and remediation.
7. A test capable of refuting the hypothesis, not solely confirming evidence.

### 3.2. Counterfactual Scenario Matrix on the **Exact Same 12 Events**

Notation:

- C1/C2: old/new code.
- K1/K2: trim enabled/disabled config.
- S1/S2: old/new producer schema.
- R1/R2: old/new reference snapshot.

| Scenario | Code | Config | Schema | Reference | Purpose |
| --- | --- | --- | --- | --- | --- |
| `BASELINE` | C1 | K1 | S1 | R1 | Verify all 12 events on standard stack. |
| `CODE_ONLY` | C2 | K1 | S1 | R1 | Isolate code change. |
| `CONFIG_ONLY` | C1 | K2 | S1 | R1 | Isolate config change. |
| `SCHEMA_ONLY` | C1 | K1 | S2 | R1 | Isolate source schema change. |
| `REFERENCE_ONLY` | C1 | K1 | S1 | R2 | Isolate reference change. |
| `ALL_CHANGED` | C2 | K2 | S2 | R2 | Simulate the incident. |
| `ROLLBACK_CODE` | C1 | K2 | S2 | R2 | Revert code alone inside incident stack. |
| `ROLLBACK_CONFIG` | C2 | K1 | S2 | R2 | Revert config alone. |
| `ROLLBACK_SCHEMA` | C2 | K2 | S1 | R2 | Revert source shape alone. |
| `ROLLBACK_REFERENCE` | C2 | K2 | S2 | R1 | Revert reference alone. |

**Baseline** here is a **counterfactual replay on W2 inputs**, not a production measurement of W1 with a different population. **Rollback scenarios** are controlled simulations, not commands to immediately roll back production; doing so could violate data or policies approved by the source owner.

### 3.3. Verifiable Outcomes from the Fixture

| Scenario | PASS | MISSING_CODE | REFERENCE_NOT_FOUND | REFERENCE_INACTIVE | Total FAIL |
| --- | ---: | ---: | ---: | ---: | ---: |
| BASELINE | **12** | 0 | 0 | 0 | **0** |
| CODE_ONLY | **10** | 2 | 0 | 0 | **2** |
| CONFIG_ONLY | **10** | 0 | 2 | 0 | **2** |
| SCHEMA_ONLY | **10** | 2 | 0 | 0 | **2** |
| REFERENCE_ONLY | **10** | 0 | 0 | 2 | **2** |
| ALL_CHANGED | **4** | **4** | **2** | **2** | **8** |
| ROLLBACK_CODE | **6** | 2 | 2 | 2 | **6** |
| ROLLBACK_CONFIG | **6** | 4 | 0 | 2 | **6** |
| ROLLBACK_SCHEMA | **6** | 2 | 2 | 2 | **6** |
| ROLLBACK_REFERENCE | **6** | 4 | 2 | 0 | **6** |

In the **intentionally decoupled fixture**:

- Each single change adds exactly **2 FAIL**.
- `ALL_CHANGED` produces **8 FAIL**.
- Reverting any single axis reduces failures by **2 FAIL** compared to the incident stack.
- The four controls E09–E12 stay PASS.

Results are **additive** only because the four impacted groups are **disjoint**. Production frequently exhibits interactions (code fails only with schema-v2, config impacts only tenant B…), so **never** assume single-factor effects add linearly.

### 3.4. Interactions and Factorial Experiments

With four binary factors, a **full factorial** has up to \(2^4=16\) combinations. This lesson uses **10 scenarios**: baseline, four single-factor, all-changed, and four rollbacks-from-all. It **does not cover all 2-way/3-way interactions**.

If `ALL_CHANGED` differs from the sum of single effects, or a condition only fails when C2 **and** S2 appear together, expand the replay:

\[
\mathrm{Interaction}(C,S)
=
Y(C2,S2)-Y(C2,S1)-Y(C1,S2)+Y(C1,S1),
\]

where \(Y\) is **FAIL count on the same 12 input events**, holding K/R fixed. A non-zero interaction indicates one factor's effect depends on the other under the chosen metric; you still need to explain the mechanism and check confounders.

## 4. PostgreSQL: Building Immutable Events and the Source Contract

Examples use **PostgreSQL 14+** with temporary tables/views. Run all SQL sequentially in the **same database session**. Do not read other project files or use real personal data.

### 4.1. Twelve Events with Semantic Customer Codes

~~~sql
CREATE TEMP TABLE rca_events (
    event_id text PRIMARY KEY,
    event_group text NOT NULL
        CHECK (event_group IN (
            'NEW_ALIAS','VIP_PATH','PADDED','REF_CODE','CONTROL'
        )),
    segment text NOT NULL
        CHECK (segment IN ('STANDARD','VIP')),
    raw_customer_code text NOT NULL,
    event_time timestamptz NOT NULL,
    source_snapshot_id text NOT NULL
);

INSERT INTO rca_events VALUES
    ('E01','NEW_ALIAS','STANDARD','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E02','NEW_ALIAS','STANDARD','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E03','VIP_PATH','VIP','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E04','VIP_PATH','VIP','C01',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E05','PADDED','STANDARD',' C01 ',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E06','PADDED','STANDARD',' C01 ',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E07','REF_CODE','STANDARD','C02',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E08','REF_CODE','STANDARD','C02',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E09','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E10','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E11','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1'),
    ('E12','CONTROL','STANDARD','C03',
     TIMESTAMPTZ '2026-12-10 10:02:00+07','casebook-v1');
~~~

`raw_customer_code` is a **semantic field from the source casebook**, not a field a consumer parser is allowed to access directly in production. Consumers may read only the **JSON payload after source schema serialization**. This separation preserves the exact meaning of the 12 events when reconstructing S1/S2 payload shapes.

### 4.2. Manifest and Source Completeness

~~~sql
CREATE TEMP TABLE rca_source_manifest (
    source_snapshot_id text PRIMARY KEY,
    expected_unique bigint NOT NULL CHECK (expected_unique>=0),
    observed_unique bigint NOT NULL CHECK (observed_unique>=0),
    raw_deliveries bigint NOT NULL CHECK (raw_deliveries>=0),
    finalized_at timestamptz NOT NULL,
    assessed_as_of timestamptz NOT NULL
);

INSERT INTO rca_source_manifest VALUES (
    'casebook-v1',12,12,14,
    TIMESTAMPTZ '2026-12-10 10:10:00+07',
    TIMESTAMPTZ '2026-12-10 10:15:00+07'
);

SELECT
    m.source_snapshot_id,
    m.expected_unique,
    m.observed_unique,
    m.raw_deliveries,
    m.raw_deliveries-m.observed_unique AS retry_copies,
    COUNT(e.event_id) AS fixture_event_rows,
    CASE
        WHEN m.finalized_at>m.assessed_as_of
            THEN 'HOLD_MANIFEST_NOT_FINAL'
        WHEN m.observed_unique<>COUNT(e.event_id)
            THEN 'BLOCK_PROFILE_GRAIN'
        WHEN m.expected_unique<>m.observed_unique
            THEN 'HOLD_SOURCE_GAP'
        WHEN m.raw_deliveries<m.observed_unique
            THEN 'BLOCK_COUNT_INVARIANT'
        ELSE 'SOURCE_COUNT_RECONCILED'
    END AS source_count_state
FROM rca_source_manifest m
LEFT JOIN rca_events e
  ON e.source_snapshot_id=m.source_snapshot_id
GROUP BY m.source_snapshot_id;
~~~

Result: **12 expected, 12 observed unique, 14 raw deliveries, 2 copies**, source count reconciled. **Never** conclude "source has no quality issues": event-count completeness can pass while **4/12 required customer codes vanish post-transform**. The fixture **assumes** the two raw copies are exact retries; `rca_events` is already canonical, so this query **does not directly verify payload equality of raw retries**.

### 4.3. Change History Across the Four Axes

~~~sql
CREATE TEMP TABLE rca_changes (
    axis text PRIMARY KEY
        CHECK (axis IN ('CODE','CONFIG','SCHEMA','REFERENCE')),
    previous_version text NOT NULL,
    changed_version text NOT NULL,
    activated_at timestamptz NOT NULL,
    change_ticket text NOT NULL,
    scope_note text NOT NULL
);

INSERT INTO rca_changes VALUES
    ('CODE','C1','C2',
     TIMESTAMPTZ '2026-12-10 09:44:00+07',
     'CHANGE-C2','VIP mapping refactor'),
    ('CONFIG','K1','K2',
     TIMESTAMPTZ '2026-12-10 09:46:00+07',
     'CHANGE-K2','disable trim customer code'),
    ('SCHEMA','S1','S2',
     TIMESTAMPTZ '2026-12-10 09:48:00+07',
     'CHANGE-S2','NEW_ALIAS emits buyer_code'),
    ('REFERENCE','R1','R2',
     TIMESTAMPTZ '2026-12-10 09:50:00+07',
     'CHANGE-R2','C02 unexpectedly inactive');

SELECT *
FROM rca_changes
ORDER BY activated_at;
~~~

In practice, each change row must include **commit SHA, artifact/image digest, deployment receipt, feature flag resolution, schema registry ID, reference CDC snapshot, and approval**. A self-reported `change_ticket` does not prove a change took effect across every process/partition.

### 4.4. Reference Snapshots and Independent Authority

~~~sql
CREATE TEMP TABLE rca_reference_snapshots (
    reference_version text NOT NULL,
    customer_code text NOT NULL,
    is_active boolean NOT NULL,
    PRIMARY KEY (reference_version,customer_code)
);

INSERT INTO rca_reference_snapshots VALUES
    ('R1','C01',TRUE),
    ('R1','C02',TRUE),
    ('R1','C03',TRUE),
    ('R2','C01',TRUE),
    ('R2','C02',FALSE),
    ('R2','C03',TRUE);

CREATE TEMP TABLE rca_approved_reference_contract (
    customer_code text PRIMARY KEY,
    approved_valid_from timestamptz NOT NULL,
    approved_valid_until timestamptz NOT NULL,
    contract_version text NOT NULL,
    CHECK (approved_valid_from<approved_valid_until)
);

INSERT INTO rca_approved_reference_contract VALUES
    ('C01',
     TIMESTAMPTZ '2026-01-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-31 00:00:00+07','master-approved-v1'),
    ('C02',
     TIMESTAMPTZ '2026-01-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-11 00:00:00+07','master-approved-v1'),
    ('C03',
     TIMESTAMPTZ '2026-01-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-31 00:00:00+07','master-approved-v1');
~~~

`reference_version` describes the **published snapshot**, whereas `approved_valid_from/until` describes the **business validity** of a code under an **independent contract**. In the casebook, C02 is valid at 10:02 on 2026-12-10; R2 marked it inactive, so the discrepancy to investigate is **reference state mismatch against approved policy**.

**Never treat `R1` as ground truth simply because it is older.** `rca_approved_reference_contract` is assumed independently signed/approved. If the contract itself is retroactively amended, record **business valid time + transaction/recorded time**, retaining both revisions and reviewer approvals. Never delete prior evidence.

## 5. PostgreSQL: Ten Scenarios Freezing the Four Axes

### 5.1. Version Selectors Table

~~~sql
CREATE TEMP TABLE rca_scenarios (
    scenario_id text PRIMARY KEY,
    scenario_order integer NOT NULL UNIQUE,
    code_version text NOT NULL CHECK (code_version IN ('C1','C2')),
    config_version text NOT NULL CHECK (config_version IN ('K1','K2')),
    schema_version text NOT NULL CHECK (schema_version IN ('S1','S2')),
    reference_version text NOT NULL CHECK (
        reference_version IN ('R1','R2')
    )
);

INSERT INTO rca_scenarios VALUES
    ('BASELINE',1,'C1','K1','S1','R1'),
    ('CODE_ONLY',2,'C2','K1','S1','R1'),
    ('CONFIG_ONLY',3,'C1','K2','S1','R1'),
    ('SCHEMA_ONLY',4,'C1','K1','S2','R1'),
    ('REFERENCE_ONLY',5,'C1','K1','S1','R2'),
    ('ALL_CHANGED',6,'C2','K2','S2','R2'),
    ('ROLLBACK_CODE',7,'C1','K2','S2','R2'),
    ('ROLLBACK_CONFIG',8,'C2','K1','S2','R2'),
    ('ROLLBACK_SCHEMA',9,'C2','K2','S1','R2'),
    ('ROLLBACK_REFERENCE',10,'C2','K2','S2','R1');
~~~

Every scenario uses the **exact same 12 `rca_events`**, identical event time, and identical manifest, without separate samples for older versions. This is the **core principle** preventing composition shifts from being confused with release regressions.

### 5.2. Producer Schema Simulation

~~~sql
CREATE TEMP VIEW rca_serialized_payloads AS
SELECT
    s.scenario_id,
    s.scenario_order,
    s.code_version,
    s.config_version,
    s.schema_version,
    s.reference_version,
    e.event_id,
    e.event_group,
    e.segment,
    e.event_time,
    e.source_snapshot_id,
    CASE
        WHEN s.schema_version='S2'
         AND e.event_group='NEW_ALIAS'
            THEN jsonb_build_object(
                'buyer_code',e.raw_customer_code
            )
        ELSE jsonb_build_object(
                'customer_code',e.raw_customer_code
            )
    END AS source_payload
FROM rca_scenarios s
CROSS JOIN rca_events e;
~~~

For E01/E02:

- S1: `{"customer_code":"C01"}`.
- S2: `{"buyer_code":"C01"}`.

The remaining events keep `customer_code` in both S1 and S2. This is a **subset-scoped schema change**—very common when migrations roll out per source channel/tenant, and why data profiling must stratify.

### 5.3. Code C1/C2: Field Mapping Bug on the VIP Branch

~~~sql
CREATE TEMP VIEW rca_code_extraction AS
SELECT
    p.*,
    CASE
        WHEN p.code_version='C2'
         AND p.segment='VIP'
            THEN p.source_payload->>'account_code'
        ELSE p.source_payload->>'customer_code'
    END AS extracted_code
FROM rca_serialized_payloads p;
~~~

**Hypothesized mechanism:** C1 reads `customer_code` for all segments; C2 wrongly reads `account_code` for VIP, while valid VIP payloads still carry `customer_code`. Thus E03/E04 yield NULL under C2.

Note: C1 also **does not support `buyer_code`**; hence changing S2 alone breaks E01/E02. The fix must cover both **schema compatibility** and the **VIP parser branch**, not merely rolling back an artifact.

### 5.4. Config K1/K2: Toggling Normalization

~~~sql
CREATE TEMP VIEW rca_normalized_codes AS
SELECT
    e.*,
    CASE
        WHEN e.extracted_code IS NULL
            THEN NULL
        WHEN e.config_version='K1'
            THEN UPPER(BTRIM(e.extracted_code))
        ELSE UPPER(e.extracted_code)
    END AS normalized_code
FROM rca_code_extraction e;
~~~

K1 turns `" C01 "` into `"C01"`; K2 omits trim so normalized stays `" C01 "`, failing to match key `C01` in reference. This is a **config defect** per the fixture contract, not proof the source sent an invalid customer ID.

Distinguish *normalization* from *fuzzy correction*: **trimming whitespace** is approved by business policy in the example; **silently replacing C02 with C01** or fuzzy string matching is not allowed.

### 5.5. Reference Lookup R1/R2 and Verdicts

~~~sql
CREATE TEMP VIEW rca_replay_reason AS
SELECT
    n.scenario_id,
    n.scenario_order,
    n.code_version,
    n.config_version,
    n.schema_version,
    n.reference_version,
    n.event_id,
    n.event_group,
    n.segment,
    n.event_time,
    n.source_payload,
    n.extracted_code,
    n.normalized_code,
    r.is_active AS matched_reference_active,
    CASE
        WHEN n.extracted_code IS NULL
          OR BTRIM(n.extracted_code)=''
            THEN 'MISSING_CODE'
        WHEN r.customer_code IS NULL
            THEN 'REFERENCE_NOT_FOUND'
        WHEN NOT r.is_active
            THEN 'REFERENCE_INACTIVE'
        ELSE 'PASS_RULE'
    END AS reason_code
FROM rca_normalized_codes n
LEFT JOIN rca_reference_snapshots r
  ON r.reference_version=n.reference_version
 AND r.customer_code=n.normalized_code;

CREATE TEMP VIEW rca_replay_evaluations AS
SELECT
    r.*,
    CASE
        WHEN reason_code='PASS_RULE' THEN 'PASS'
        ELSE 'FAIL'
    END AS verdict
FROM rca_replay_reason r;
~~~

**Condition ordering matters:** parser returns NULL ⇒ `MISSING_CODE`, never `REFERENCE_NOT_FOUND`. Non-empty normalized string with no lookup match ⇒ `REFERENCE_NOT_FOUND`. Matched reference row marked inactive ⇒ `REFERENCE_INACTIVE`.

In production, add statuses:

- `UNKNOWN_REFERENCE` when reference is unfinalized or snapshot inaccessible; **never** treat as NOT_FOUND.
- `AMBIGUOUS_REFERENCE` when join returns multiple effective rows.
- `SCHEMA_UNSUPPORTED` when payload schema version is unrecognized.
- `INVALID_SOURCE_CODE` when value violates explicit domain rules.
- `NOT_APPLICABLE` when rule applies only to a contract subset.
- `RULE_NOT_EXECUTED` when engine errors or times out.

The fixture intentionally ensures complete, unique reference snapshots and constrained payload types. Those are **controlled assumptions**, not safe production guarantees.

## 6. PostgreSQL: Reading Causal Test Results

### 6.1. Aggregating Properly by Scenario

~~~sql
CREATE TEMP VIEW rca_replay_summary AS
SELECT
    scenario_id,
    scenario_order,
    MIN(code_version) AS code_version,
    MIN(config_version) AS config_version,
    MIN(schema_version) AS schema_version,
    MIN(reference_version) AS reference_version,
    COUNT(*) AS evaluated_events,
    COUNT(*) FILTER (WHERE verdict='PASS') AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS fail_count,
    COUNT(*) FILTER (
        WHERE reason_code='MISSING_CODE'
    ) AS missing_code_count,
    COUNT(*) FILTER (
        WHERE reason_code='REFERENCE_NOT_FOUND'
    ) AS reference_not_found_count,
    COUNT(*) FILTER (
        WHERE reason_code='REFERENCE_INACTIVE'
    ) AS reference_inactive_count
FROM rca_replay_evaluations
GROUP BY scenario_id,scenario_order;

SELECT *
FROM rca_replay_summary
ORDER BY scenario_order;
~~~

Expected exact **10 scenarios × 12 events = 120 evaluation rows**, with no extra business events. The FAIL count in `ALL_CHANGED` is **8/12 = 66.67%** on an **intentionally constructed fixture**, not the error rate of the entire real pipeline.

### 6.2. Root-Cause Evidence by Event Group

~~~sql
SELECT
    event_group,
    reason_code,
    COUNT(*) AS records
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED'
GROUP BY event_group,reason_code
ORDER BY event_group,reason_code;
~~~

| Group | Events | All-changed reason | Count |
| --- | --- | --- | ---: |
| NEW_ALIAS | E01, E02 | MISSING_CODE | **2** |
| VIP_PATH | E03, E04 | MISSING_CODE | **2** |
| PADDED | E05, E06 | REFERENCE_NOT_FOUND | **2** |
| REF_CODE | E07, E08 | REFERENCE_INACTIVE | **2** |
| CONTROL | E09–E12 | PASS_RULE | **4** |

**Do not** label all four groups "source data invalid". Two miss fields due to **extractor/schema compatibility**, the padded group due to **normalization config**, and the inactive group due to **reference lifecycle/policy**.

### 6.3. Single-Axis Effect vs. Baseline

~~~sql
SELECT
    scenario_id,
    evaluated_events,
    pass_count,fail_count,
    fail_count - (
        SELECT fail_count
        FROM rca_replay_summary
        WHERE scenario_id='BASELINE'
    ) AS extra_fail_vs_baseline
FROM rca_replay_summary
WHERE scenario_id IN (
    'BASELINE',
    'CODE_ONLY',
    'CONFIG_ONLY',
    'SCHEMA_ONLY',
    'REFERENCE_ONLY',
    'ALL_CHANGED'
)
ORDER BY scenario_order;
~~~

In the fixture:

- Baseline: **0 FAIL**.
- C2 only: **+2 FAIL** (VIP).
- K2 only: **+2 FAIL** (padding).
- S2 only: **+2 FAIL** (new alias).
- R2 only: **+2 FAIL** (deactivation).
- All changed: **+8 FAIL** (four independent groups).

This is evidence **on identical frozen data**, far more reliable than comparing yesterday's W1 against today's W2 when orders, tenant mix, and business policies all changed.

### 6.4. Single-Factor Rollback Inside the Incident Stack

~~~sql
WITH incident AS (
    SELECT fail_count AS incident_fail_count
    FROM rca_replay_summary
    WHERE scenario_id='ALL_CHANGED'
)
SELECT
    s.scenario_id,
    s.fail_count,
    i.incident_fail_count-s.fail_count
        AS fails_removed_by_one_factor_rollback
FROM rca_replay_summary s
CROSS JOIN incident i
WHERE s.scenario_id IN (
    'ROLLBACK_CODE',
    'ROLLBACK_CONFIG',
    'ROLLBACK_SCHEMA',
    'ROLLBACK_REFERENCE'
)
ORDER BY s.scenario_order;
~~~

Each simulated rollback reduces **8 → 6 FAIL**, removing **2 errors**. However:

- **Do not blindly roll back the producer schema** when other consumers already upgraded to S2.
- **Do not blindly roll back R2** if business authority genuinely expired C02.
- **Do not equate replay PASS with business truth**; reconcile contracts or source records.
- If schema/code/config/reference changed differently across multiple tenants, results on 12 cases do not represent the full population.

### 6.5. Verifying Controls Remain Unchanged

~~~sql
SELECT
    scenario_id,
    COUNT(*) FILTER (
        WHERE event_group='CONTROL'
          AND verdict='PASS'
    ) AS controls_pass,
    COUNT(*) FILTER (
        WHERE event_group='CONTROL'
    ) AS controls_total
FROM rca_replay_evaluations
GROUP BY scenario_id
ORDER BY scenario_id;
~~~

Expected **4/4 controls PASS across all 10 scenarios**. If controls also flip to FAIL, the hypothesis "only the four designated groups are affected" must be revisited: source JSON serialization, global parser, reference snapshot, or the fixture itself may be faulty.

## 7. Comparing Implementation Against Point-in-Time Reference Contract

### 7.1. Comparing R2 Against Authority Rather Than Assuming R1 Is Right

~~~sql
SELECT
    e.event_id,
    e.event_time,
    e.raw_customer_code AS semantic_code,
    c.contract_version,
    c.approved_valid_from,
    c.approved_valid_until,
    r2.is_active AS active_in_r2,
    (
        e.event_time >= c.approved_valid_from
        AND e.event_time < c.approved_valid_until
    ) AS approved_active_at_event_time
FROM rca_events e
JOIN rca_approved_reference_contract c
  ON c.customer_code=BTRIM(e.raw_customer_code)
JOIN rca_reference_snapshots r2
  ON r2.reference_version='R2'
 AND r2.customer_code=BTRIM(e.raw_customer_code)
WHERE e.event_group='REF_CODE'
ORDER BY e.event_id;
~~~

E07/E08 show `approved_active_at_event_time=TRUE` yet `active_in_r2=FALSE`. In the fixture, this proves **R2 violates the synthetic business policy**. Verify who approved the status and validity dates rather than arbitrarily setting `active=true` in production.

### 7.2. Bitemporal Reasoning

A reference table can track:

- **Business valid time:** C02 is accepted for events with `event_time` from date A until before date B.
- **System transaction time:** snapshot R2 recorded inactive status in the warehouse on 12/10.
- **Recorded correction:** at 11:30, a steward confirms C02 was actually valid through the end of 12/10.

If you merely `UPDATE` row R2 in place **without recording a correction version**, you lose the ability to answer "What did the system know at 10:15?" and cannot reproduce the incident. Retain R2 alongside correction R3 with `recorded_at`, `approved_by`, `effective_time`, and `reason`; re-evaluate events at exact business time and publish an audited revision.

### 7.3. Never Patch Code to Bypass Reference Errors

A dangerous "fix":

~~~sql
-- DO NOT DO THIS: turn inactive/not-found reference into PASS.
SELECT
    event_id,
    COALESCE(matched_reference_active, TRUE)
        AS assumed_active
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED';
~~~

Assuming `TRUE` when the JOIN finds no reference masks **REFERENCE_NOT_FOUND**. Conversely, `COALESCE(is_active,FALSE)` lumps **missing-reference evidence** into **inactive**, misdiagnosing the root cause. DQ must keep statuses distinct: absent, inactive, unknown, ambiguous, and pass.

## 8. Evidence Tree by Quality Dimension

### 8.1. Do Not Use One FAIL Rate to Call All DQ "Degraded"

In the incident stack:

- **Source count completeness:** 12 expected / 12 unique observed = **100% by count**.
- **Required field extract completeness:** 8/12 have `normalized_code`, **4/12 MISSING_CODE**.
- **Referential validity/consistency:** among 8 extracted codes, 2 no-match due to padding and 2 inactive per R2; 4 pass.
- **Accuracy vs. independent authority:** E07/E08 have wrong reference status vs. approved contract; other events need separate ground truth to confirm all customer IDs are accurate.
- **Uniqueness:** 12 unique `event_id` in fixture; production must also examine retries and business key semantics.
- **Timeliness:** manifest finalized at 10:10 and assessed at 10:15; if consumer SLA deadline was 10:12, the profile may be **late** despite complete final counts. The fixture provides no consumer SLA, so **do not conclude SLA PASS**.

Dimensions must maintain **separate denominators and confidence levels**, never blended into a single percentage.

### 8.2. Descriptive Formulas on the Incident Stack

\[
\mathrm{ExtractCompleteness}
=\frac{12-4}{12}=\frac{8}{12}\approx66.67\%.
\]

\[
\mathrm{ReferenceCheckPassAmongExtracted}
=\frac{4}{8}=50\%.
\]

\[
\mathrm{EndToEndRulePass}
=\frac{4}{12}\approx33.33\%.
\]

\[
\mathrm{SourceCountCoverage}
=\frac{12}{12}=100\%.
\]

These are four distinct ratios. Never label `4/12` as "reference accuracy 33.33%" since four codes were not even extracted and business ground truth is incomplete.

### 8.3. SQL: Separating Stages with Exact Denominators

~~~sql
SELECT
    COUNT(*) AS input_unique_events,
    COUNT(*) FILTER (
        WHERE extracted_code IS NOT NULL
          AND BTRIM(extracted_code)<>''
    ) AS extracted_present,
    COUNT(*) FILTER (
        WHERE normalized_code IS NOT NULL
          AND BTRIM(normalized_code)<>''
    ) AS normalized_present,
    COUNT(*) FILTER (WHERE verdict='PASS')
        AS rule_pass,
    COUNT(*) FILTER (WHERE reason_code='MISSING_CODE')
        AS missing_extracted,
    COUNT(*) FILTER (WHERE reason_code='REFERENCE_NOT_FOUND')
        AS ref_not_found,
    COUNT(*) FILTER (WHERE reason_code='REFERENCE_INACTIVE')
        AS ref_inactive
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED';
~~~

Result: **12 inputs, 8 extracted present, 8 normalized present, 4 PASS, 4 missing extracted, 2 no-match, 2 inactive**. `normalized_present=8` **does not** prove all eight codes normalized properly; padded `" C01 "` is still a non-blank string.

### 8.4. Timestamping Every Metric

A monitoring result record should capture `input_snapshot`, `manifest_version`, `rule_version`, `code_commit`, `config_hash`, `schema_id`, `reference_snapshot`, `business_time`, `assessed_as_of`, `grain`, and `denominator`. Without these, you cannot reproduce "why did it PASS yesterday yet FAIL today?".

## 9. Record-Level Evidence: Which Failures Vanish When Exactly One Axis Changes?

### 9.1. Placing Replay Results Side by Side

Scenario summaries show counts yet omit **specific ID sets**. To prove direct change impact, compare the **same event ID** across different conditions.

~~~sql
SELECT
    e.event_id,
    e.event_group,
    b.reason_code AS baseline_reason,
    a.reason_code AS all_changed_reason,
    c.reason_code AS code_only_reason,
    k.reason_code AS config_only_reason,
    s.reason_code AS schema_only_reason,
    r.reason_code AS reference_only_reason
FROM rca_replay_evaluations e
JOIN rca_replay_evaluations b
  ON b.scenario_id='BASELINE'
 AND b.event_id=e.event_id
JOIN rca_replay_evaluations a
  ON a.scenario_id='ALL_CHANGED'
 AND a.event_id=e.event_id
JOIN rca_replay_evaluations c
  ON c.scenario_id='CODE_ONLY'
 AND c.event_id=e.event_id
JOIN rca_replay_evaluations k
  ON k.scenario_id='CONFIG_ONLY'
 AND k.event_id=e.event_id
JOIN rca_replay_evaluations s
  ON s.scenario_id='SCHEMA_ONLY'
 AND s.event_id=e.event_id
JOIN rca_replay_evaluations r
  ON r.scenario_id='REFERENCE_ONLY'
 AND r.event_id=e.event_id
WHERE e.scenario_id='BASELINE'
ORDER BY e.event_id;
~~~

| Event IDs | Baseline | Code only | Config only | Schema only | Ref only | All changed |
| --- | --- | --- | --- | --- | --- | --- |
| E01/E02 | PASS | PASS | PASS | **MISSING** | PASS | **MISSING** |
| E03/E04 | PASS | **MISSING** | PASS | PASS | PASS | **MISSING** |
| E05/E06 | PASS | PASS | **REF_NOT_FOUND** | PASS | PASS | **REF_NOT_FOUND** |
| E07/E08 | PASS | PASS | PASS | PASS | **REF_INACTIVE** | **REF_INACTIVE** |
| E09–E12 | PASS | PASS | PASS | PASS | PASS | PASS |

The compact table prints `MISSING` for `MISSING_CODE`, `REF_NOT_FOUND` for `REFERENCE_NOT_FOUND`, and `REF_INACTIVE` for `REFERENCE_INACTIVE`. **The SQL query retains full reason codes.**

**Accurate reading:** E01/E02 fail on **schema** change because the parser lacks new-key support. E03/E04 fail on **code** change due to the VIP branch. E05/E06 fail on **config** change because trim was disabled. E07/E08 fail on **reference** change because R2 disagrees with authority.

### 9.2. Comparing Incident Against Single-Factor Counterfactual Rollbacks

~~~sql
WITH incident AS (
    SELECT event_id,reason_code
    FROM rca_replay_evaluations
    WHERE scenario_id='ALL_CHANGED'
),
restored AS (
    SELECT
        scenario_id,event_id,reason_code
    FROM rca_replay_evaluations
    WHERE scenario_id LIKE 'ROLLBACK_%'
)
SELECT
    r.scenario_id,
    COUNT(*) FILTER (
        WHERE i.reason_code<>'PASS_RULE'
          AND r.reason_code='PASS_RULE'
    ) AS recovered_event_count,
    STRING_AGG(
        r.event_id,', ' ORDER BY r.event_id
    ) FILTER (
        WHERE i.reason_code<>'PASS_RULE'
          AND r.reason_code='PASS_RULE'
    ) AS recovered_ids
FROM incident i
JOIN restored r ON r.event_id=i.event_id
GROUP BY r.scenario_id
ORDER BY r.scenario_id;
~~~

Expected:

| Rollback scenario | Recovered IDs | Recovered count |
| --- | --- | ---: |
| ROLLBACK_CODE | E03, E04 | **2** |
| ROLLBACK_CONFIG | E05, E06 | **2** |
| ROLLBACK_SCHEMA | E01, E02 | **2** |
| ROLLBACK_REFERENCE | E07, E08 | **2** |

Under C2/K2/S2/R2, rolling back **C2→C1** alone does not make **E01/E02, E05/E06, or E07/E08** PASS. Multi-cause incidents require remediation plans covering every group, not just the loudest failure.

### 9.3. Avoid Accidentally Mis-Joining Records

Never join before/after solely by:

- `customer_code` alone, since many events share C01/C02/C03.
- `ROW_NUMBER` order alone, since records arrive late or get filtered.
- Business date alone if a day spans multiple source partitions.
- Amount/hash alone when payloads legitimately update.

In the fixture, `event_id` is a stable identity; production needs `source_system`, `tenant`, `event_id`, `revision`, and potentially `payload_fingerprint` to separate retries from valid business updates. If keys are unstable, label `MATCH_UNCERTAIN` instead of force-joining and fabricating causes.

### 9.4. Questions When Before/After Results Have Different Populations

Suppose last week's traffic was mostly STANDARD and this week's is VIP-heavy. Missing rates can jump **even if code never changed**, because the VIP branch was already broken. Therefore:

1. Count records by `tenant/source/segment/event_group`.
2. Standardize as-of and source manifests.
3. Prefer **same-ID replays** whenever feasible.
4. When analyzing aggregates across periods, report **within-group rates** and composition shifts separately.
5. Never treat W1/W2 aggregates as a randomized experiment when populations differ.
6. Preserve effective-time logic for references and configs.

**Counterfactual replay is mechanism evidence** on controlled inputs. It **does not replace** quantifying production impact scope across real populations.

## 10. RCA as a Verification Chain, Not Just "5 Whys"

### 10.1. Investigation Flow

~~~mermaid
flowchart TD
    A["DQ alert: 8/12 rule failures"] --> B["Freeze input IDs, snapshot, as-of and rule versions"]
    B --> C["Validate source manifest, grain, rule execution and evidence"]
    C --> D["Diff four axes: code / config / schema / reference"]
    D --> E["Write falsifiable hypotheses and expected affected IDs"]
    E --> F["Same-data replay: baseline + one-factor + all-changed"]
    F --> G{"Results match hypotheses?"}
    G -->|No| H["Investigate interactions, hidden state, confounding and missing artifacts"]
    H --> E
    G -->|Yes| I["Validate truth against independent business contracts"]
    I --> J["Quantify confirmed vs potential vs realized impact"]
    J --> K["Correct only authorized versions and data"]
    K --> L["Regression tests, backfill/reprocess and reconciliation"]
    L --> M{"DQ and publication gates pass?"}
    M -->|No| K
    M -->|Yes| N["Publish versioned corrections and monitor"]
~~~

The diagram shows **root-cause hypotheses can be falsified**. When replay results contradict predictions, broaden the investigation—never bend data to fit the initial story.

### 10.2. Why "5 Whys" Is Useful Yet Insufficient

Example for E03/E04:

1. **Why** `MISSING_CODE`? Extractor returned NULL.
2. **Why** NULL? C2 read `account_code` on segment VIP.
3. **Why** wrong key? Refactor pulled the wrong field from account mapping.
4. **Why** didn't tests catch it? Regression suite covered only STANDARD or lacked VIP fixtures.
5. **Why** did release still pass? CI lacked segment/schema matrix contract tests.

This chain uncovers **process gaps** and prevention opportunities. Yet it **cannot explain E01/E02, E05/E06, or E07/E08**. Writing one shared "5 Whys" for all eight records oversimplifies into a wrong root cause.

### 10.3. From "Root Cause" to Causal Evidence

An argument should contain four parts:

**Claim:** C2 caused E03/E04 to lose codes.

**Mechanism:** C2 reads `account_code` for VIP; valid source payloads contain only `customer_code`.

**Experiment:** holding E03/E04 and K1/S1/R1 constant, switching C1→C2 flips PASS→MISSING_CODE; reverting code alone inside the incident stack restores both events to PASS.

**Independent validity check:** VIP schema contract does not require `account_code`; code must read `customer_code`.

A claim **missing any of these four parts** must carry lower confidence; e.g., "C2 deployed right before alerts rose" is merely temporal correlation.

### 10.4. Distinguishing Implementation Defects from Business Requirement Changes

- **Implementation defect:** code violates specification, e.g., VIP reading wrong key.
- **Configuration defect:** resolved K2 violates approved normalization contract.
- **Contract incompatibility:** producer S2 changed shape before consumer supported it; responsibility lies with consumer, producer, or release coordination depending on compatibility policy.
- **Reference-data defect:** R2 holds inactive status contradicting approved effective intervals.
- **Valid policy change:** if the approved contract genuinely expired C02 at event time, R2's alert may be right; then the **source producer** must remap the code rather than reverting R2.
- **Measurement defect:** wrong counts/denominators from retries, late events, or join fan-outs can fire false alerts even when core data is unchanged.

Asking "which file changed?" is not enough. Ask "**who owns the authoritative contract**, which inputs are in scope, which effective versions apply, and which remediation preserves business correctness?".

## 11. Impact Scope: Never Extrapolate Production Rates from a Purpose-Built Fixture

### 11.1. Three Tiers of Blast Radius

| Tier | In the Fixture | In Production |
| --- | --- | --- |
| **Confirmed by replay** | E01–E08 fail on stack C2/K2/S2/R2; E09–E12 PASS. | Must attach exact event IDs and original outputs. |
| **Potential population** | New events matching NEW_ALIAS, VIP_PATH, PADDED, REF_CODE. | Count all partitions, tenants, channels, effective windows under those rule versions. |
| **Realized downstream impact** | Fixture **has no** publish/delivery logs, so unknown. | Query sink manifests, consumer receipts, dataset versions, and consumed records. |

**Never** multiply `8/12=66.67%` by 10 million production rows and declare 6.67 million rows broken. The 12 cases are **purposefully constructed**, without representative sampling design. Measure directly on production snapshots and source manifests.

### 11.2. Avoiding Double-Counting Across Four Causes

In the fixture, the four groups are disjoint, giving `2+2+2+2=8` distinct affected IDs. In reality:

- An event can both use `buyer_code` and be VIP.
- A code can have padding while its reference snapshot is inactive.
- A parser error can mask a downstream reference error.
- The same event can be counted multiple times across retries or CDC revisions.
- A group's root cause can shift once upstream is fixed.

When counting the union:

~~~sql
SELECT
    COUNT(DISTINCT event_id) AS unique_affected_events
FROM rca_replay_evaluations
WHERE scenario_id='ALL_CHANGED'
  AND verdict='FAIL';
~~~

Expected **8**. Production should preserve **multi-causal evidence** rather than restricting to one primary reason when deep analysis is needed.

### 11.3. Pipeline Order Error Masking

Suppose E01 both switched to `buyer_code` and used inactive C02:

- Parser extracts no code, returning `MISSING_CODE`.
- That verdict does not verify reference validity; reference check never ran due to the missing code.
- Once schema mapping is fixed, the same event flips from `MISSING_CODE` to `REFERENCE_INACTIVE`.
- Dashboards may show missing counts dropping while ref-invalid rises, with **business quality not yet genuinely improved**.

This is **error masking**. Persist **stage-level evaluations**, run independent checks whenever evidence suffices, and inspect **transition matrices** post-fix.

### 11.4. Assigning Remediation Owners

| Group | Teams Needed | What Not to Do |
| --- | --- | --- |
| NEW_ALIAS | Producer/consumer contract owners. | Force producer back to S1 when other consumers already moved to S2 without a backward-compatibility plan. |
| VIP_PATH | Parser/code owner. | Rewrite VIP source events as STANDARD to dodge the broken branch. |
| PADDED | Config owner, data standardization steward. | Manually edit raw source customer IDs, destroying original evidence. |
| REF_CODE | Reference steward and business policy owner. | Mark C02 active indefinitely without checking valid times and approvals. |
| CONTROL | DQ QA/observer. | Omit controls from replays just because they passed; they refute overly broad hypotheses. |

**Mechanism-based ownership** stops ping-pong between producer, platform, and steward teams. Never use severity or incident reports to blame an individual without evidence.

## 12. Controlled Remediation Plan and Downstream Protection

### 12.1. Three Remediation Layers: Logic, Source, and History

**Layer 1 — Fix logic and artifacts:** Reviewed parser C3 supports `buyer_code` on NEW_ALIAS while keeping `customer_code` for VIP. Code needs tests across every schema/segment/tier.

**Layer 2 — Config and reference:** K3 restores approved normalization policy; R3 corrects C02 per the **approved valid-time interval**. If reference deactivation was genuinely valid business policy, skip R3 and instead fix the **source emitting expired codes**.

**Layer 3 — Fix processed data:** Re-evaluate original events and outputs under the new version tuple, verify source keys, counts, referential consistency, and consumer exposures, then emit corrected records with revision IDs. Never overwrite historical results without an audit trail.

### 12.2. Why Not "Disable Rules" to Get PASS?

Disabling `customer_code required` or turning `REFERENCE_INACTIVE` into PASS makes dashboards green yet:

- Downstream loses visibility into missing keys.
- Referential joins break or become ambiguous.
- Uniqueness/business identity may be masked.
- Data lineage and corrections lose traceability.
- PASS no longer shares semantics with historical snapshots.
- Valid policies are bypassed without owner approval.

**Fixing root causes** differs from **suppressing symptoms**. You may authorize **partial publication** with quarantine and consumer agreement, explicitly stating excluded record counts, reasons, scope, SLA, and correction paths.

### 12.3. Dependency-Ordered Deployment Plan

Example sequence **subject to approval**:

1. **Freeze** incident evidence: source snapshot, hashes, W2 manifest, resolved versions.
2. Add/update **contract tests** for S2 and VIP before deploying.
3. Run C3 across S1/S2 records for both STANDARD and VIP.
4. Confirm K3 trim policy applies properly per tenant and event type.
5. Verify R3 against approved reference intervals with the master-data owner.
6. Shadow-replay all 12 fixture events and labeled production samples.
7. Run additional profiling: NULL/invalid/reference/duplicates/late.
8. Canary deploy with independent rollback capability per artifact and config.
9. Reprocess source events in affected windows using idempotency keys.
10. Verify stage conservation: expected, accepted, quarantined, rejected, corrected.
11. Obtain consumer reconciliation/acknowledgment before full publication.
12. Record postmortem, root-cause evidence, preventive owners, and regression cases.

When updating published data, account for **CDC retract/update semantics, consumer caching, reconciliation, and exactly-once/at-least-once delivery**. Never insert 8 "fixed rows" alongside 8 bad rows in a sink as if they were two separate business events.

### 12.4. Separate "Data Fixed" from "SLA Met"

Suppose source events reprocess at 11:20 while consumers needed data by 10:30:

- **Data correctness** post-fix may PASS.
- **Timeliness SLA** at the 10:30 deadline remains breached.
- Incident transitions MITIGATING→RECOVERED yet **historical breach records stay intact**.
- Report `original_publish_at`, `corrected_publish_at`, `customer_ack_at`, `missed_deadline`.
- Never use the 11:20 output to claim sufficient data existed at 10:15.

### 12.5. Policy Gates for the RCA Process

| Gate | Requirement | Status When Missing |
| --- | --- | --- |
| **Evidence gate** | Source IDs, frozen inputs, as-of, resolved versions, manifest present. | HOLD_EVIDENCE. |
| **Rule correctness gate** | Golden/negative/boundary/parity tests across code/config/schema/ref. | BLOCK_RELEASE. |
| **Business reference gate** | Reference status matches authority at event time. | HOLD_REFERENCE. |
| **Dataset gate** | DQ rules cover full scope, critical findings handled, count conservation. | HOLD_QUALITY. |
| **Downstream gate** | Consumer contracts, idempotency, correction receipts, approvals. | HOLD_PUBLICATION. |
| **Recovery gate** | Evidence of fixed root causes, regressions, monitoring, SLA documented. | KEEP_INCIDENT_OPEN. |

A **passing replay** cannot authorize `PASS_FULL` if the real source manifest is unfinalized or consumers have not verified the corrected version. Conversely, you may **HOLD quality** even when incident paging thresholds are not crossed.

### 12.6. SQL: Assessing Replay Quality Without Auto-Publishing

~~~sql
CREATE TEMP VIEW rca_replay_gates AS
SELECT
    scenario_id,
    scenario_order,
    evaluated_events,
    pass_count,
    fail_count,
    CASE
        WHEN evaluated_events<>12
            THEN 'BLOCK_REPLAY_COVERAGE'
        WHEN fail_count>0
            THEN 'HOLD_REPLAY_QUALITY'
        ELSE 'PASS_REPLAY_TEST_ONLY'
    END AS replay_gate
FROM rca_replay_summary;

SELECT *
FROM rca_replay_gates
ORDER BY scenario_order;
~~~

`BASELINE` yields **PASS_REPLAY_TEST_ONLY**, `ALL_CHANGED` yields **HOLD_REPLAY_QUALITY**. The name `PASS_REPLAY_TEST_ONLY` is intentional: passing on a fixture does not grant permission to publish production data.

## 13. Java 17: Replaying Ten Scenarios with an Independent Evaluator

The code below uses pure Java 17 (no frameworks), keeping the **12 events from PostgreSQL** and **10 version tuples**. Goal: on identical inputs, every scenario yields identical reason-code distributions; unit assertions catch regressions. **Do not** use Java output as ground truth for SQL; the expected casebook was independently defined in the contract section above.

~~~java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class FourAxisRootCauseReplay {

    enum Reason {
        PASS_RULE,
        MISSING_CODE,
        REFERENCE_NOT_FOUND,
        REFERENCE_INACTIVE
    }

    record Event(
        String id, String eventGroup,
        String segment, String rawCustomerCode
    ) {}

    record Versions(
        String scenario, String code,
        String config, String schema, String reference
    ) {}

    record Evaluation(
        String eventId, String eventGroup,
        Reason reason, String extracted,
        String normalized
    ) {}

    static List<Event> events() {
        return List.of(
            new Event("E01","NEW_ALIAS","STANDARD","C01"),
            new Event("E02","NEW_ALIAS","STANDARD","C01"),
            new Event("E03","VIP_PATH","VIP","C01"),
            new Event("E04","VIP_PATH","VIP","C01"),
            new Event("E05","PADDED","STANDARD"," C01 "),
            new Event("E06","PADDED","STANDARD"," C01 "),
            new Event("E07","REF_CODE","STANDARD","C02"),
            new Event("E08","REF_CODE","STANDARD","C02"),
            new Event("E09","CONTROL","STANDARD","C03"),
            new Event("E10","CONTROL","STANDARD","C03"),
            new Event("E11","CONTROL","STANDARD","C03"),
            new Event("E12","CONTROL","STANDARD","C03")
        );
    }

    static List<Versions> scenarios() {
        return List.of(
            new Versions("BASELINE","C1","K1","S1","R1"),
            new Versions("CODE_ONLY","C2","K1","S1","R1"),
            new Versions("CONFIG_ONLY","C1","K2","S1","R1"),
            new Versions("SCHEMA_ONLY","C1","K1","S2","R1"),
            new Versions("REFERENCE_ONLY","C1","K1","S1","R2"),
            new Versions("ALL_CHANGED","C2","K2","S2","R2"),
            new Versions("ROLLBACK_CODE","C1","K2","S2","R2"),
            new Versions("ROLLBACK_CONFIG","C2","K1","S2","R2"),
            new Versions("ROLLBACK_SCHEMA","C2","K2","S1","R2"),
            new Versions("ROLLBACK_REFERENCE","C2","K2","S2","R1")
        );
    }

    static Map<String,String> payload(Event e, Versions v) {
        String field = "S2".equals(v.schema())
                && "NEW_ALIAS".equals(e.eventGroup())
            ? "buyer_code" : "customer_code";
        return Map.of(field,e.rawCustomerCode());
    }

    static Map<String,Boolean> referenceSnapshot(Versions v) {
        return Map.of(
            "C01",true,
            "C02",!"R2".equals(v.reference()),
            "C03",true
        );
    }

    static Evaluation evaluate(Event event, Versions v) {
        Map<String,String> p = payload(event,v);
        String extracted;
        if ("C2".equals(v.code())
                && "VIP".equals(event.segment())) {
            // C2 bug: wrongly reads account_code for VIP.
            extracted = p.get("account_code");
        } else {
            extracted = p.get("customer_code");
        }

        if (extracted == null || extracted.trim().isEmpty()) {
            return new Evaluation(
                event.id(),event.eventGroup(),
                Reason.MISSING_CODE,extracted,null
            );
        }

        String normalized = "K1".equals(v.config())
            ? extracted.trim().toUpperCase(Locale.ROOT)
            : extracted.toUpperCase(Locale.ROOT);

        Boolean isActive =
            referenceSnapshot(v).get(normalized);
        Reason verdict;
        if (isActive == null) {
            verdict = Reason.REFERENCE_NOT_FOUND;
        } else if (!isActive) {
            verdict = Reason.REFERENCE_INACTIVE;
        } else {
            verdict = Reason.PASS_RULE;
        }

        return new Evaluation(
            event.id(),event.eventGroup(),
            verdict,extracted,normalized
        );
    }

    static Map<Reason,Integer> summarize(
        List<Event> data, Versions v
    ) {
        Map<Reason,Integer> counts =
            new EnumMap<>(Reason.class);
        for (Event event : data) {
            Evaluation e = evaluate(event,v);
            counts.merge(e.reason(),1,Integer::sum);
        }
        return counts;
    }

    static void require(boolean pass, String message) {
        if (!pass) throw new AssertionError(message);
    }

    static int count(Map<Reason,Integer> m, Reason r) {
        return m.getOrDefault(r,0);
    }

    static void verifyScenario(
        Versions v, int pass, int missing,
        int notFound, int inactive
    ) {
        Map<Reason,Integer> actual =
            summarize(events(),v);
        int total = actual.values()
            .stream().mapToInt(Integer::intValue).sum();
        require(total==12,"ROW_LOSS_" + v.scenario());
        require(
            count(actual,Reason.PASS_RULE)==pass
            && count(actual,Reason.MISSING_CODE)==missing
            && count(actual,Reason.REFERENCE_NOT_FOUND)==notFound
            && count(actual,Reason.REFERENCE_INACTIVE)==inactive,
            "MISMATCH_" + v.scenario() + "_" + actual
        );
        System.out.println(
            v.scenario() + " PASS=" + pass
            + " MISSING=" + missing
            + " NOT_FOUND=" + notFound
            + " INACTIVE=" + inactive
        );
    }

    public static void main(String[] args) {
        List<Versions> vers = scenarios();
        int[][] expected = {
            // PASS, MISSING_CODE, NOT_FOUND, INACTIVE
            {12,0,0,0}, // BASELINE
            {10,2,0,0}, // CODE_ONLY
            {10,0,2,0}, // CONFIG_ONLY
            {10,2,0,0}, // SCHEMA_ONLY
            {10,0,0,2}, // REFERENCE_ONLY
            { 4,4,2,2}, // ALL_CHANGED
            { 6,2,2,2}, // ROLLBACK_CODE
            { 6,4,0,2}, // ROLLBACK_CONFIG
            { 6,2,2,2}, // ROLLBACK_SCHEMA
            { 6,4,2,0}  // ROLLBACK_REFERENCE
        };

        require(events().size()==12,"EXPECTED_12_EVENTS");
        require(vers.size()==10,"EXPECTED_10_SCENARIOS");
        int replayRows=0;

        for (int i=0;i<vers.size();i++) {
            int[] e = expected[i];
            verifyScenario(vers.get(i),e[0],e[1],e[2],e[3]);
            replayRows += events().size();
        }
        require(replayRows==120,"TOTAL_REPLAY_ROWS");

        Versions incident = vers.get(5);
        Map<String,Reason> expectedById = new HashMap<>();
        for (String id : List.of("E01","E02","E03","E04")) {
            expectedById.put(id,Reason.MISSING_CODE);
        }
        for (String id : List.of("E05","E06")) {
            expectedById.put(id,Reason.REFERENCE_NOT_FOUND);
        }
        for (String id : List.of("E07","E08")) {
            expectedById.put(id,Reason.REFERENCE_INACTIVE);
        }
        for (String id : List.of("E09","E10","E11","E12")) {
            expectedById.put(id,Reason.PASS_RULE);
        }

        for (Event event : events()) {
            Evaluation actual = evaluate(event,incident);
            require(
                actual.reason()==expectedById.get(event.id()),
                "WRONG_INCIDENT_REASON_" + event.id()
            );
        }

        // Recovered event set when rolling back exactly one factor:
        Map<String,Set<String>> recovery = Map.of(
            "ROLLBACK_CODE",Set.of("E03","E04"),
            "ROLLBACK_CONFIG",Set.of("E05","E06"),
            "ROLLBACK_SCHEMA",Set.of("E01","E02"),
            "ROLLBACK_REFERENCE",Set.of("E07","E08")
        );

        for (Versions rollback : vers.subList(6,10)) {
            List<String> recovered = new ArrayList<>();
            for (Event event : events()) {
                Reason before = evaluate(
                    event,incident
                ).reason();
                Reason after = evaluate(
                    event,rollback
                ).reason();
                if (before!=Reason.PASS_RULE
                        && after==Reason.PASS_RULE) {
                    recovered.add(event.id());
                }
            }
            require(
                Set.copyOf(recovered).equals(
                    recovery.get(rollback.scenario())
                ),
                "WRONG_ROLLBACK_IDS_" + rollback.scenario()
            );
        }

        // Controls stay unchanged in every scenario.
        for (Versions v : vers) {
            for (Event event : events()) {
                if ("CONTROL".equals(event.eventGroup())) {
                    require(
                        evaluate(event,v).reason()
                            ==Reason.PASS_RULE,
                        "CONTROL_CHANGED_" + v.scenario()
                    );
                }
            }
        }

        System.out.println(
            "REPLAY_VERIFIED=120_RESULTS_"
            + "WITH_4_DISJOINT_CAUSES"
        );
    }
}
~~~

### 13.1. Reading the Java Semantics Correctly

- Java mirrors the exact **ten scenario version tuples** of SQL without accessing production.
- Inactive C02 in R2 is modeled **strictly inside the fixture**, not as a real master data change.
- Each scenario processes **12 events**, totaling **120 replay evaluations**.
- Under C2/K2/S2/R2, Java expects 4 PASS, 4 MISSING, 2 NOT_FOUND, 2 INACTIVE.
- The four rollbacks-from-incident restore **E03/E04**, **E05/E06**, **E01/E02**, and **E07/E08** respectively.
- If the CONTROL source event group fails, Java throws an assertion, preventing global breaks from slipping past analysis.
- Java uses `String.trim()` in the demo while PostgreSQL uses `BTRIM(text)`; **because the fixture has only ASCII spaces**, results match. Production with Unicode whitespace, locale rules, collations, and complex canonicalization requires **parity tests**—never assume equivalence from the demo.
- `Map.of` is a small frozen reference snapshot, not a substitute for an effective-dated master data store in real systems.

### 13.2. Where Is the Independent Oracle?

The `expected` and `expectedById` arrays in Java are written **prior to running the evaluator** from the contract interpreted in the casebook table. Generating `expected=actual` using the `evaluate` function itself would always self-certify.

**Important:** Java and SQL both reflect the fixture contract; if both implement the same misunderstood spec, they will agree wrongly. Concluding business correctness requires checking with **schema owners, config owners, approved reference policies, and verified real samples**.

## 14. Monitoring So RCA Never Depends on Deployment Memory

### 14.1. Observability Must Store Independent Versions

A DQ outcome record should contain at least:

| Attribute | Why It Is Needed |
| --- | --- |
| `service/dataset/tenant/partition` | Identifies scope and owner. |
| `source_snapshot_id` | Pins unchanging input population. |
| `event_id/revision` | Compares exact occurrence/logical identity. |
| `ingestion/source_event_time` | Separates lateness from business validity. |
| `code_artifact_digest` | Avoids mutable tags like `latest`. |
| `resolved_config_hash` | Same commit can run with different config. |
| `producer_schema_id` | Consumer needs actual payload shape. |
| `reference_snapshot_id` | Which version was queried and whether authoritative. |
| `business_valid_at` | Business timestamp used for reference validity. |
| `rule_id/version` | Which logic produced PASS/FAIL. |
| `as_of/manifest_version` | Avoids using future data to explain the past. |
| `input/extracted/normalized code` | Understands exact per-stage transformations. |
| `reason_code` | Distinguishes MISSING from NOT_FOUND/INACTIVE. |
| `DQ dimension/grain` | Avoids mixing field and dataset-level signals. |
| `gate/incident_id` | Tracks quarantine/publication and responder. |
| `correction_version` | Reproduces before/after remediation. |

Store only **protected identifiers, hashes, or evidence references** in broadly readable telemetry; never expose PII, secrets, or account credentials in alert payloads.

### 14.2. Alerting When Multiple Version Axes Shift Simultaneously

A single code change should not always page. Yet when dashboards show **DQ error rates spiking, multiple factors changing, and low root-cause confidence**, open an evidence-rich investigation ticket:

~~~text
DATA_QUALITY / ROOT_CAUSE_INVESTIGATION
dataset=orders_demo
source_snapshot=casebook-v1
event_window=2026-12-10T10:00+07:00/10:05+07:00
assessment_as_of=2026-12-10T10:15:00+07:00
manifest=12_expected_12_unique_14_raw
code=C2 activated_at=09:44+07
config=K2 activated_at=09:46+07
schema=S2 activated_at=09:48+07
reference=R2 published_at=09:50+07
rule=R-CUSTOMER-REF:v1
observed_replay_FAIL=8/12
reasons=MISSING_CODE:4,REFERENCE_NOT_FOUND:2,REFERENCE_INACTIVE:2
negative_controls=E09-E12_PASS
business_reference_contract=master-approved-v1
evidence_status=REPLAY_CONFIRMED_FOR_FIXTURE
production_impact_status=NOT_YET_QUANTIFIED
data_publication_gate=HOLD_QUALITY
next_step=freeze_real_source_snapshot_and_reconcile_affected_IDs
~~~

`REPLAY_CONFIRMED_FOR_FIXTURE` **must never** be set to `PRODUCTION_ROOT_CAUSE_CONFIRMED` without traces from the real incident. Similarly, `HOLD_QUALITY` in the payload is an **illustrative policy decision**, not a universal publication gate for every workflow.

### 14.3. Post-Deploy Monitoring to Catch Single-Axis Drift

Monitor by **source/tenant/segment/schema version**:

- `extracted_null_rate` on valid inputs.
- `reference_not_found_rate` among extracted records.
- `reference_inactive_rate` against business valid time.
- `schema_unknown_field_count` and contract-compatibility errors.
- `config_hash_count` per replica/partition; catches inconsistent configs.
- `code_artifact_digest_count`; prevents a pipeline unexpectedly running two versions.
- `source_manifest_expected_vs_observed`.
- `late_event_count` and finalized watermarks.
- `duplicate_event_id_count` and conflicting payload variants.
- `replay_regression_fail_count` and golden case coverage.
- `quarantine_count/age`, correction/republication versions.
- `downstream_consumer_impact_confirmed` and SLA breaches.

A single aggregate chart is insufficient. Stratify by **changed axis and business group**, avoiding blaming a "code bug" merely because VIP traffic share increased.

### 14.4. Signals About Error Types and Migration Lag

If `MISSING_CODE` was low pre-deploy and rises post-deploy solely in NEW_ALIAS and VIP_PATH, that is a **clue** pointing to schema/parser. If `REFERENCE_NOT_FOUND` rises under config hash K2 while raw codes show padding, that is a **clue** pointing to standardization. If `REFERENCE_INACTIVE` rises right after a reference CDC update and contradicts approved valid times, that points to reference lifecycle.

Verify each clue **on identical source IDs or structured samples**, never solely on temporal correlation.

## 15. Preventing Recurrence: Multi-Layered Test Suites

### 15.1. Mandatory Cases for Parsers and Schemas

| Case | Input | Expected |
| --- | --- | --- |
| Code C1, schema S1, STANDARD | `customer_code=C01` | PASS per old contract. |
| Code C1, schema S1, VIP | `customer_code=C01` | PASS. |
| New code C3, schema S2, NEW_ALIAS | `buyer_code=C01` | PASS. |
| Code C3, schema S1, VIP | `customer_code=C01` | PASS, does not read `account_code`. |
| Code C3, schema S2, mixed fields | Both differing customer/buyer codes present | FAIL/AMBIGUOUS_INPUT per migration contract. |
| Producer sends unknown schema ID | Payload outside contract | HOLD_SCHEMA_UNKNOWN, never silent PASS. |
| Customer code contains only spaces | `"   "` | MISSING/INVALID_SOURCE per rule scope. |
| Key contains Unicode whitespace | `"\u00A0C01\u00A0"` | Matches canonicalization policy, SQL/Java parity tested. |
| Empty source snapshot | expected 0 | Never report 100% completeness if denominator undefined. |
| Missing source batch | expected 100, received 0 | HOLD_SOURCE_GAP, never infer expected from received. |

### 15.2. Cases for Configuration and Reference Data

- Config precedence: global → environment → tenant → dataset; log **resolved config**, not just source config files.
- Config K3 enables trim at the right timestamp across all runtime replicas.
- Missing config flags ⇒ `HOLD_CONFIG_EVIDENCE`, never silently apply unapproved defaults.
- Reference code C02 is active at exact `event_time` per `approved_valid_from/until`.
- C02 before, at, and after `valid_until`: **half-open** interval, `valid_from <= event_time < valid_until`.
- Stale reference snapshot ⇒ `UNKNOWN_REFERENCE` or HOLD rather than immediately blaming source codes.
- Overlapping effective-time reference rows ⇒ `AMBIGUOUS_REFERENCE`.
- Backdated reference corrections ⇒ re-evaluate with transaction-time audit trails.
- Never join the **current snapshot** for historical events when contract requires as-of.
- When reference R2 toggles active flags, require owner approval and change-impact assessment.
- Never alter source values to force a match before authority verifies identity.

### 15.3. Cases for Pipelines and Quality

- Raw retries do not multiply unique business events.
- CDC revisions are not confused with technical duplicates.
- Uniqueness/referential integrity scoped to proper tenant namespaces.
- Invalid/missing fields are never silently turned into PASS via `COALESCE`.
- Numeric precision, currency units, timezones, and rounding verified.
- Quarantines record unique event+rule version+cause without masking source gaps.
- Pre/post-stage source manifests reconcile counts and checksums.
- Late records past deadline still retain historical SLA breach records.
- Running the same input/version tuple twice ⇒ idempotent verdicts and side effects.
- Reprocessing never duplicates downstream deliveries.
- Consumer corrections/retractions are ACKed before RESOLVE.

### 15.4. Fault Injection Testing: Intentionally Creating Regressions

Create known-broken variants:

- In C3, revert VIP extraction to `account_code` ⇒ E03/E04 must FAIL tests.
- Disable trim in K3 ⇒ E05/E06 must FAIL tests.
- Drop `buyer_code` alias ⇒ E01/E02 must FAIL tests.
- Mark C02 inactive prior to approved validity ⇒ E07/E08 must FAIL reference audits.
- Treat any missing lookup as active ⇒ NO_MATCH test must catch it.
- Drop tenant from join keys ⇒ cross-tenant/reference uniqueness tests must catch it.
- Pick latest reference snapshot regardless of event time ⇒ temporal tests must catch it.

**Mutation tests** check whether the test suite detects bugs, not production data quality. A 100% passing suite does not guarantee the spec covers every business rule; owner reviews and field monitoring remain essential.

## 16. Pitfalls That Corrupt RCA Conclusions

| Fallacy or Mistake | Consequence | Safeguard |
| --- | --- | --- |
| "Errors appeared after C2 deploy, so C2 is the sole cause." | Misses K2, S2, and R2. | Single-factor and all-changed replays, trace event IDs. |
| Comparing W1 vs. W2 rates without holding population constant. | Confounding from tenant/segment mix and source volume. | Same-ID replays, stratification, manifests. |
| Using test fixtures containing only FAIL records. | Root-cause pattern looks artificially universal. | Include negative controls and explicitly defined populations. |
| Conflating raw deliveries with unique business events. | Retries inflate numerators/denominators. | Identity, dedup, CDC revisions, and source manifests. |
| Using current reference as truth for historical events. | Temporal look-ahead or wrong reference validity. | Business valid time and system/recorded time. |
| Treating reference rollback turning PASS as proof R2 was wrong. | Might accept genuinely expired codes. | Reconcile against independent approved authority. |
| Treating parser missing as source omitting fields. | Fixes wrong team, breaks valid source data. | Payload evidence and extractor traces. |
| `COALESCE` missing ref to active. | Masks missing/unknown reference defects. | Separate NOT_FOUND/INACTIVE/UNKNOWN. |
| Inspecting only aggregated FAILED counts. | Misses distinct mechanisms per group. | Reason breakdowns and stage-level profiling. |
| Using `COUNT(*)`, `SUM(findings)` as unique affected events. | Double-counts multi-finding records and fan-outs. | `COUNT DISTINCT` at exact logical grain. |
| Multiple factors changed simultaneously, comparing only baseline vs. incident. | Cannot isolate per-axis causality. | One-factor and single-rollback experiments. |
| Adding single effects when interactions exist. | Misattributed causality. | Factorial matrices and paired event results. |
| Rolling back everything immediately. | Breaks compatibility or approved policy changes. | Approvals, canaries, per-artifact rollback plans. |
| Editing raw source so old rules PASS. | Destroys audits and can corrupt data. | Fix code/config/ref or issue corrected revisions. |
| Testing parser only on STANDARD happy paths. | VIP code path goes untested. | Segment/schema cross-tests, negative cases. |
| Storing mutable labels like `latest`. | Cannot reproduce exact artifact. | Immutable commits/digests/resolved configs. |
| Ignoring per-tenant config effective dates. | Replay applies wrong historical policy. | Scoped, effective-dated config snapshots. |
| Seeing failure count drop post-fix and declaring recovery. | Failures shifted stages or source dropped data. | Stage conservation, reason transitions, manifests. |
| Assuming complete source counts mean high quality. | Fields, references, and accuracy may still be wrong. | Six DQ dimensions and rule-specific evidence. |
| Fixing one group and closing the incident. | Remaining groups still fail. | Root-cause checklist and quality gates. |
| Backfills erasing historical SLA breaches. | False timeliness reports. | Preserve original and corrected publish timestamps. |
| Reporting estimated impact costs as actual cash loss. | Exaggerated reports. | Separate confirmed/potential/realized impact. |
| Blaming individuals from commit logs. | Lacks causal proof and skips process defects. | Blameless RCA, owners, and preventive tests. |
| Approving partial publish without retaining excluded keys. | Downstream unaware of missing data. | Quarantine manifests and consumer agreements. |
| Omitting corrections from monitoring metrics. | Alerts vanish inexplicably. | Snapshots/revisions/lineage for all outcomes. |

### 16.1. Hallmarks of an Auditable RCA

An investigation record meets the minimum bar when another reviewer can:

- Identify the exact affected source snapshot and event IDs.
- Retrieve the exact code artifact, resolved config, schema, and reference snapshot.
- Inspect reconciliation tables of timestamps, versions, sources, and approvers.
- Reproduce reason codes on the identical population.
- Observe at least one unaffected **control case**.
- Distinguish proven hypotheses from those lacking sufficient evidence.
- Verify business authority confirming which codes/references are valid.
- Inspect **post-fix regressions** and correction impacts.
- Check source and consumer coverage, not just error counts.
- Trace owners, release history, rollbacks, SLAs, and lessons learned.

If reproduction is impossible because artifacts were overwritten or reference snapshots vanished, record **EVIDENCE_UNAVAILABLE** with uncertainty bounds; never invent figures or fake sources to plug gaps.

## 17. Reusable RCA Report Template

Use these sections for real incidents. Example values apply solely to the lesson fixture.

### 17.1. Summary and Evidence

~~~text
RCA REPORT / DATA_QUALITY
incident_id=RCA-DEMO-20261210
title=customer-reference-resolution-regression
service=DATA_QUALITY
owner=data-platform-plus-domain-owners
source_snapshot_id=casebook-v1
business_event_time=2026-12-10T10:02:00+07:00
observed_as_of=2026-12-10T10:15:00+07:00
manifest_expected_unique=12
manifest_observed_unique=12
raw_deliveries=14
technical_retry_copies_assumed=2
population=12_fixed_logical_events
baseline_version_tuple=C1/K1/S1/R1
incident_version_tuple=C2/K2/S2/R2
baseline_rule_pass=12/12
incident_rule_pass=4/12
incident_rule_fail=8/12
incident_fail_reason_1=MISSING_CODE:4
incident_fail_reason_2=REFERENCE_NOT_FOUND:2
incident_fail_reason_3=REFERENCE_INACTIVE:2
negative_control_events=E09,E10,E11,E12
independent_business_reference=master-approved-v1
code_contribution=E03,E04
config_contribution=E05,E06
schema_contribution=E01,E02
reference_contribution=E07,E08
potential_production_blast_radius=NOT_YET_MEASURED
realized_downstream_impact=NOT_YET_CONFIRMED
recommended_gate=HOLD_QUALITY_PENDING_VERIFICATION
next_step=verify_source_contracts_and_release_corrected_versions
~~~

Never use this template to auto-grant `PASS_FULL`; real owners and real evidence are mandatory. These figures come from a fixed fixture; production data must be evaluated independently.

### 17.2. Decisions and Follow-Up

| Section | What to Record |
| --- | --- |
| **Severity and SLA** | Impact tier confirmed by owner/consumer, deadline, actual breaches. |
| **Confirmed causes** | Mechanisms, IDs, version tuples, counterfactual outcomes. |
| **Contributing conditions** | Test coverage, reviews, release coordination. |
| **False hypotheses** | Hypotheses refuted by data and why. |
| **Authority checks** | Schema/config/ref contracts and source-of-truth. |
| **Known impact** | Distinct affected IDs, critical keys, affected partitions. |
| **Potential impact** | Consumers and windows requiring further audit. |
| **Actual exposure** | Delivery receipts or downstream reconciliations. |
| **Immediate mitigation** | Gates/quarantines/traffic freezes/rollbacks with approvals. |
| **Long-term fix** | Code C3, config K3, effective-dated reference R3, schema compatibility. |
| **Verification** | Replay controls, production audits, source manifests, stage conservation. |
| **Correction publish** | Versions, excluded keys, retractions, consumer ACKs. |
| **Prevention** | CI integration tests, change ledgers, observability, reviews. |
| **Owner/due date** | Clear owner, due date, and status per action. |

## 18. Practice Exercises

Use `rca_events`, `rca_source_manifest`, `rca_changes`, `rca_reference_snapshots`, `rca_approved_reference_contract`, `rca_scenarios`, and the replay views presented earlier. When writing extra SQL, filter `scenario_id` for your target—**never** sum 10 scenarios into 120 source records.

1. **Concept distinction:** what are symptom, direct mechanism, root cause, and prevention gap?
2. **Correlation:** why does deploying C2 before 10:02 not prove C2 caused all eight errors?
3. **Version axes:** list the four C/K/S/R axes and immutable evidence to retain for each.
4. **Grain:** what measurement unit does `event_id` represent in the fixture?
5. **Manifest:** why can source count coverage=100% while end-to-end rule pass is only 33.33%?
6. **Retries:** 14 raw deliveries yet 12 logical events; what evidence separates retries from business duplicates?
7. **Hypothesis H-C:** explain the mechanism dropping VIP codes when switching C1→C2.
8. **Hypothesis H-K:** why do E05/E06 produce `REFERENCE_NOT_FOUND` under K2?
9. **Hypothesis H-S:** why do E01/E02 carry semantic customer codes yet the parser still returns missing?
10. **Hypothesis H-R:** why is R2 marking C02 inactive insufficient evidence to call source data wrong?
11. **Time:** distinguish `event_time`, `deployed_at`, `reference_valid_until`, and `assessed_as_of`.
12. **Look-ahead:** why must a reference snapshot from 11:30 not be used as if it existed at 10:15?
13. **Scope:** why is reusing the exact same 12 events more meaningful than comparing W1 vs. W2 across shifting populations?
14. **One-factor:** fill in FAIL counts for `CODE_ONLY`, `CONFIG_ONLY`, `SCHEMA_ONLY`, `REFERENCE_ONLY`.
15. **Baseline:** run a query proving `BASELINE` has 12 PASS / 0 FAIL.
16. **Incident:** verify `ALL_CHANGED` has 4 PASS, 4 MISSING, 2 NOT_FOUND, 2 INACTIVE.
17. **Negative controls:** verify E09–E12 stay PASS across all scenarios.
18. **Affected IDs:** list the eight FAIL events and their cause groups.
19. **SQL extraction:** query `source_payload` of E01 under S1 and S2.
20. **VIP:** query `extracted_code` of E03 under `CODE_ONLY` and `BASELINE`.
21. **Config:** query `normalized_code` of E05 under `CONFIG_ONLY` and `BASELINE`.
22. **Reference:** query `matched_reference_active` of E07 under `REFERENCE_ONLY` and `BASELINE`.
23. **Counterfactual:** count how many FAILs recover when rolling back code alone inside the incident stack.
24. **Counterfactual:** do the same for rolling back config/schema/reference, listing IDs.
25. **Interaction:** why can the four single-factor effects be summed in the fixture, yet must not be assumed additive in production?
26. **Factorial:** how many full-factorial combinations exist for four binary factors?
27. **Pair interaction:** if a defect appears only when C2 and S2 are both active, design at least two additional scenarios to test it.
28. **Authority:** use `rca_approved_reference_contract` to prove C02 is valid at 10:02.
29. **Bitemporal:** how do you store correction R3 while still reproducing what R2 knew at 10:15?
30. **Error masking:** if an event is both NEW_ALIAS and uses C02, what is its first reason? After fixing the parser, what can it turn into?
31. **Dimensions:** distinguish source count completeness, extract completeness, reference consistency, and accuracy.
32. **Denominators:** compute 8/12 extracted present, 4/8 passed among extracted, and 4/12 end-to-end.
33. **Incident owners:** assign owners for parser, config, producer schema, and reference policy.
34. **Unsafe fix:** why is `COALESCE(is_active,TRUE)` dangerous?
35. **Schema migration:** which golden tests does C3 need to support both S1 and S2?
36. **VIP regression:** write a negative/mutation test ensuring C3 does not regress to reading `account_code`.
37. **Config scope:** if K2 applies only to tenant B, which dimension must be added to the fixture/replay?
38. **Reference scope:** if C02's validity differs per tenant, how must the join key change?
39. **Temporal validity:** test events before, exactly at, and after C02's `approved_valid_until`.
40. **Truth vs. rule:** if the business owner verifies C02 actually expired at 09:00, how must the correction direction change?
41. **Production population:** why can't you multiply 8/12 by total production records to measure affected volume?
42. **Unique impact:** when multiple rule findings hit one event, how do you compute the union of affected keys?
43. **Downstream:** what evidence is needed to confirm a consumer actually used faulty records?
44. **Quality gate:** why does `PASS_REPLAY_TEST_ONLY` not suffice for production `PASS_FULL`?
45. **Partial publication:** design a quarantine manifest for eight FAIL records and four PASS records, with approval.
46. **CDC/replay:** post-fix, how do you prevent duplicate business records in the sink?
47. **SLA:** does fixing data at 11:20 erase a 10:30 deadline breach?
48. **Monitoring:** propose a dashboard breaking down by code/config/schema/reference version, segment, and reason.
49. **Java parity:** run `FourAxisRootCauseReplay` and reconcile all 10 scenario rows with PostgreSQL.
50. **Java extension:** construct an event that is both `VIP_PATH` and `NEW_ALIAS` (if the casebook schema allowed multi-flags), explaining changes to fixture data and factorial tests.
51. **Approval:** who authorizes restoring K3 or R3? What evidence must be stored?
52. **Runbook:** outline steps to freeze inputs, compare versions, replay, check authority, remediate, and verify.
53. **Hypothesis failure:** if E09 CONTROL unexpectedly FAILS under `ALL_CHANGED`, what do you do before concluding a cause?
54. **Audit:** what is the difference between a code deploy timestamp and actual artifact digests on replicas?
55. **End-of-lesson RCA:** write a report separating **4 mechanisms confirmed within fixture**, **unquantified production impact**, **business contracts needing verification**, and **preventive actions**.

### Quick Verification Answers

- **Source evidence:** 12 expected, 12 unique observed, 14 raw deliveries, **2 assumed exact retries**. Count completeness **12/12=100%**, not equivalent to valid required fields/references.
- **Before/after controlled replay:** BASELINE **12 PASS / 0 FAIL**; ALL_CHANGED **4 PASS / 8 FAIL**.
- **Code C2 only:** **2 MISSING_CODE** (E03, E04).
- **Config K2 only:** **2 REFERENCE_NOT_FOUND** (E05, E06).
- **Schema S2 only:** **2 MISSING_CODE** (E01, E02).
- **Reference R2 only:** **2 REFERENCE_INACTIVE** (E07, E08).
- **ALL_CHANGED:** **4 MISSING_CODE** (E01–E04), **2 NOT_FOUND** (E05–E06), **2 INACTIVE** (E07–E08), **4 PASS** controls E09–E12.
- **Rollback code/config/schema/reference:** each recovers only **2/8 failures**, leaving **6 FAIL** on the incident stack.
- **Total replay rows:** `10 scenarios × 12 input events = 120`; **not** 120 source events.
- **Full factorial:** four binary factors ⇒ \(2^4=16\) combinations; the 10 scenarios in this lesson **do not** cover all interactions.
- **Reference authority:** C02 is approved until **before 00:00 on 2026-12-11 UTC+07**, so at `event_time=10:02 on 2026-12-10` it is valid; R2 inactive mismatches the **approved contract in the fixture**.
- **Never use rollback to infer truth:** If the business owner genuinely deactivated code C02, fix the source/migration rather than "reactivating to make numbers pretty".
- **Data dimensions:** extracted non-blank **8/12≈66.67%**; reference check PASS among extracted **4/8=50%**; end-to-end PASS **4/12≈33.33%**; accuracy requires independent authority.
- **Sound RCA:** pin identical inputs, four version axes, IDs, event times, and source manifest; test single factors and rollbacks, verify controls, check approved authority, and quantify production impact separately.
- **Safe remediation:** C3 supports alias+VIP; K3 follows normalization contract; R3 follows effective business truth; versioned reprocessing reconciling sinks and preserving SLA history.
- **Never use fixture figures to estimate production prevalence**; measure real populations at manifest/source grain and continue downstream audits.

## Key Takeaways

**Reconciling code, configuration, data structure, and reference data changes must rest on versioned evidence at exact timestamps over identical input sets.** Never conclude a commit is the sole cause just because it deployed before an alert. Separate **symptoms, mechanisms, independent business truth, and blast radius**, then apply **single-factor replays, controls, effective-dated references, stage-level profiling, SQL/Java parity, and quality gates**. When fixing, preserve **original sources, corrected versions, audits, and SLA history**; close an incident only after logic, data, and consumers are all verified. That is how RCA serves the true goal of **DATA_QUALITY**: not merely catching syntax errors, but ensuring trustworthy data across the entire pipeline.
