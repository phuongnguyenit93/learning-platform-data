# Distinguishing Auto-Fixable Errors from Errors Requiring Business Verification

## Learning Objectives

After this lesson, learners can:

1. Distinguish **safely auto-fixable representation errors**, **errors requiring business verification**, **identical replays**, and **source data conflicts**.
2. Establish auto-fix criteria based on source contracts, determinism, semantic preservation, reconcilability, and approval authority.
3. Design states `ACCEPT_UNCHANGED`, `AUTO_FIXED`, `HOLD_BUSINESS_REVIEW`, `HOLD_CONFLICT`, `SKIP_IDENTICAL_REPLAY`, `PENDING`, and `ERROR_EVALUATING`.
4. Keep raw immutable and distinguish **normalized candidate values** from **values permitted for publication**.
5. Classify a 16-raw-delivery dataset featuring missing amounts, negative values, ambiguous separators, out-of-contract currencies, unknown statuses, amount/status reference mismatches, and replays.
6. Implement validation, decisions, and reconciliation in **PostgreSQL** and **Java 17**, honoring idempotency and never rounding or altering money arbitrarily.
7. Design quarantine, business review, corrections, auditing, SLIs/SLOs, and tests across the six **`DATA_QUALITY`** dimensions: completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. Problem Statement: Technically Fixable Does Not Mean Business-Correct

In the **Invalid Data Handling** chapter, a record may be syntactically invalid, missing, contradictory, delivered repeatedly, or lacking a reference source. **`DATA_QUALITY`** aims beyond string parsing: it protects **completeness, validity, accuracy, consistency, uniqueness, and timeliness** throughout data acquisition, profiling, rule evaluation, error-record handling, and pipeline monitoring.

Consider these illustrative values:

~~~text
amount_raw = " 120000 "       # Outer spaces
currency_raw = " vnd "        # Non-canonical currency code
status_raw = "canceled"       # Alias possibly approved by source

amount_raw = "1.200.000"      # Grouping separator, unknown locale
amount_raw = "-50000"        # Negative on non-negative amount topic
amount_raw = NULL            # Missing amount
currency_raw = "USD"         # Source uses VND-only contract
status_raw = "UNKNOWN"       # No clear business meaning
amount_raw = "320000"        # Differs from ledger 300000 despite valid format
~~~

Code can easily replace `NULL` with 0, strip dots from `1.200.000`, convert `USD` to `VND`, or overwrite the amount with the ledger value. Yet **being able to program an operation** does not mean **being allowed to treat the output as truth**.

**Principle:** auto-fix only when the transformation is permitted by contract, preserves verified meaning, is deterministic and reproducible, passes full rule checks, and leaves an audit trail. Operations altering currency meaning, identity, status, units, or event counts require business evidence and authorized approval.

> **A "cleaned-up" value does not automatically become correct data.** Unverified changes can erase source errors from dashboards while downstream reports are already wrong.

### 1.1. Four Concepts to Separate

| Stage | Question | Output |
|---|---|---|
| **Detection** | Where does raw violate rules or expectations? | Rule PASS/FAIL/UNKNOWN |
| **Classification** | What is the cause; is representation auto-fixable? | Reason code, remediation class |
| **Candidate transformation** | What form will the candidate value take? | Canonical candidate with provenance |
| **Authorized publication** | Is the candidate eligible for release? | Publish/hold/skip, audit |

Jumping straight from "plausible candidate" to "corrected record" can silently mask **accuracy mismatches** or **duplicates**.

### 1.2. High Auto-Fix Rate Is Not the Sole Goal

Suppose 99% of issues need only trimming while the remaining 1% are settlement amounts disagreeing with the ledger. A tool that "fixes" 100% by copying the ledger into raw boasts an impressive auto-fix rate yet **does not prove source data is accurate**.

Critical metrics include auto-fix false-acceptance rate, unresolved critical issues, evidence per decision, resolution latency, downstream reconciliation, and audited replay/correction capability.

## 2. Criteria for an `AUTO_SAFE` Transformation

A repair is considered safely automatic only when **all** of the following hold simultaneously.

### 2.1. Explicit Data Contract

Example source contract:

~~~text
source_system   = PORTAL_VN
source_event_id = event identity used for idempotency
order_id        = ASCII text matching ^O[0-9]{3}$
amount_raw      = non-negative VND integer, 1..12 ASCII digits
currency_raw    = VND only; ASCII case-insensitive
status_raw      = PAID | PENDING | CANCELLED
approved_alias  = CANCELED -> CANCELLED
trim_policy     = remove only outer ASCII spaces
reference       = authoritative expected amount and status
publishing      = only after every required gate passes
~~~

Under this contract, trimming outer whitespace, uppercasing `VND`, and mapping the source-approved alias can yield **safe fix candidates**. Do not reuse the same parser/alias on another source unless that source has approved those semantics.

### 2.2. Deterministic, Stable, and Testable

- Given the same raw, rule version, reference snapshot, and cutoff, the exact same result must emerge.
- Never rely on "most common value", medians, latest arrival, or AI guesses to substitute legal monetary amounts.
- Never assume dots in a number are grouping separators when locale is undefined.
- Never treat `NULL` as `0`; `NULL` is unknown while `0` is a meaningful observation.
- Never flip `PENDING` to `PAID` just because the current reference is `PAID` without verifying event-time ordering.

### 2.3. Preserves Identity, Units, and Meaning

Coercing identifier `00123` into integer `123` can turn it into a **different entity**. Changing `180000 USD` to `180000 VND` is not representation normalization—it **changes the currency unit**. Statuses `CANCELLED` and `PENDING` are not two spellings of the same meaning.

When normalizing, verify:

1. Is the business entity preserved?
2. Are currency/scale/timezone preserved?
3. Is any unrecoverable information discarded?
4. Is there independent evidence verifying accuracy?
5. Do cross-field and uniqueness rules still pass?

### 2.4. Never Bypass Other Serious Errors

A candidate that parses cleanly yet:

- Mismatches reference amount.
- Uses an out-of-contract currency.
- Has an unrecognized status.
- Violates amount–status relationships.
- Collides on source event ID with a conflicting payload.
- Lacks a required reference source.

**must not be published**, even if trimming/uppercasing succeeded cleanly. **`AUTO_FIXED`** is assigned only after all mandatory gates PASS.

### 2.5. Immutable Raw, Lineage, Replay, and Rollback

Store immutable raw, source event ID, canonical candidate, transformation ID/version, rule results, reference snapshot, cutoff, reason, actor, approval, timestamps, and correction history. Replaying the same event must never add revenue or trigger downstream writes a second time.

## 3. Error Classification and Action Table

| Raw condition | Example | Handling class | Why |
|---|---|---|---|
| Contract-permitted trim | `" 120000 "` | AUTO_SAFE_CANDIDATE | Same integer monetary amount |
| Uppercase currency | `" vnd "` | AUTO_SAFE_CANDIDATE | VND approved by source |
| Approved alias | `canceled → CANCELLED` | AUTO_SAFE_CANDIDATE | Unambiguous meaning in source version |
| Already canonical | `"150000", "VND", "PAID"` | ACCEPT_UNCHANGED | No changes needed |
| Identical event replay | Same event ID, same raw payload | SKIP_IDENTICAL_REPLAY | No second side effect |
| Conflicting event ID | Same event ID, different raw payload | HOLD_CONFLICT | True version unknown |
| Separator outside grammar | `"1.200.000"` | HOLD_BUSINESS_REVIEW | Do not guess locale/scale |
| Negative number | `"-50000"` | HOLD_BUSINESS_REVIEW | Could be refund or sign bug |
| Missing amount | NULL | HOLD_BUSINESS_REVIEW | Do not backfill from reference |
| Wrong currency per contract | `USD` on VND-only | HOLD_BUSINESS_REVIEW | Conversion requires FX/as-of |
| Unknown status | `UNKNOWN` | HOLD_BUSINESS_REVIEW | Do not infer status |
| Amount differs from ledger | 320000 vs 300000 | HOLD_BUSINESS_REVIEW | Do not overwrite source with comparison result |
| Status differs from reference | PENDING vs PAID | HOLD_BUSINESS_REVIEW | Possible event-time/reference lag |
| Reference missing | Order absent from snapshot | HOLD_BUSINESS_REVIEW | Insufficient evidence |
| Reference service timeout | HTTP 503 | RETRY_TECHNICAL / ERROR_EVALUATING | Check failure; do not blame source |
| Window not finalized | Event inside watermark | PENDING | Not mature enough to conclude |

**Important context:** A status differing from reference **does not prove the source is wrong**. Raw may reflect a time before transition, reference may lag, or events may arrive out of order. `STATUS_REFERENCE_MISMATCH` is a **technical observation**, not a label for "fraud" or "source definitely wrong".

### 3.1. When Can a Class Move from REVIEW to `AUTO_SAFE`?

Requires source owner business verification; contract updates/versioning; golden tests for both valid and invalid cases; financial/legal impact assessment; approval; canarying; rollback; and effective time windows. Never reclassify just to boost the auto-fix rate.

### 3.2. Approval Authority Differs from Operational Authority

An engineer authorized to edit mappings does not automatically have authority to certify monetary amounts. For Critical Data Elements (CDEs), proposers and approvers may require separation of duties, evidence, and access control.

## 4. State and Reason Code Taxonomy

### 4.1. Rule Result Is Not a Publication Decision

| Field | Typical values | Meaning |
|---|---|---|
| `input_status` | VALID / MISSING / INVALID | Raw inspection |
| `rule_status` | PASS / FAIL / UNKNOWN / NOT_APPLICABLE / ERROR | Individual rule state |
| `reference_status` | MATCHED / MISMATCHED / NOT_FOUND / UNAVAILABLE | Whether reference comparison succeeded |
| `replay_status` | FIRST / IDENTICAL_REPLAY / CONFLICT | Delivery behavior |
| `evaluation_status` | EVALUATED / PENDING / ERROR_EVALUATING | Readiness to decide |
| `disposition` | ACCEPT / AUTO_FIXED / HOLD / SKIP | Technical action |
| `investigation_result` | PENDING / SOURCE_ERROR / REFERENCE_ERROR / APPROVED_EXCEPTION | Post-verification outcome |

### 4.2. Dispositions with Clear Publication Semantics

- **`ACCEPT_UNCHANGED`:** raw data is already canonical, all hard rules pass, eligible to publish.
- **`AUTO_FIXED`:** canonical candidate differs from raw, transformation is approved, and all gates pass; publish the **candidate** without overwriting raw.
- **`SKIP_IDENTICAL_REPLAY`:** retain physical delivery trace without creating a second side effect.
- **`HOLD_BUSINESS_REVIEW`:** do not publish; await source correction/owner verification.
- **`HOLD_CONFLICT`:** withhold the entire conflicting source-event group; never pick the latest arrival automatically.
- **`PENDING`:** immature or inside watermark; cannot finalize PASS/FAIL.
- **`ERROR_EVALUATING`:** rule/reference system failed; do not treat data as checked.

### 4.3. Reason Codes in This Lesson

~~~text
ELIGIBLE_VERIFIED
IDENTICAL_REPLAY
SOURCE_EVENT_PAYLOAD_CONFLICT
MISSING_BUSINESS_KEY
INVALID_BUSINESS_KEY_GRAMMAR
MISSING_AMOUNT
NEGATIVE_AMOUNT
AMOUNT_FORMAT_NOT_IN_CONTRACT
UNSUPPORTED_CURRENCY
UNRECOGNIZED_STATUS
CROSS_FIELD_CONFLICT
REFERENCE_NOT_FOUND
AMOUNT_REFERENCE_MISMATCH
STATUS_REFERENCE_MISMATCH
~~~

Production should also include `REFERENCE_UNAVAILABLE`, `UNFINALIZED_WINDOW`, `RULE_ENGINE_FAILURE`, `APPROVED_MANUAL_EXCEPTION`, and source-lineage codes.

**A single primary reason** helps route tickets to owners, yet cannot replace a **full table of rule violations**. One raw record can simultaneously have an invalid amount, missing reference, and late arrival.

## 5. Verifiable Order of Error Handling

~~~mermaid
flowchart TD
    A["Immutable raw + source metadata"] --> B["Idempotency: event ID / raw equality"]
    B --> C{"Payload conflict?"}
    C -->|Yes| X["HOLD_CONFLICT whole group"]
    C -->|No| D{"Identical replay, not first?"}
    D -->|Yes| Y["SKIP; no repeat side effects"]
    D -->|No| E["Build canonical candidate"]
    E --> F["Grammar / domain / key / currency / status"]
    F --> G{"Missing, invalid, or ambiguous?"}
    G -->|Yes| H["HOLD_BUSINESS_REVIEW"]
    G -->|No| I["Cross-field and reference as-of"]
    I --> J{"Sufficient evidence & matches?"}
    J -->|No| H
    J -->|Yes| K{"Canonical differs from raw?"}
    K -->|Yes| L["AUTO_FIXED + audit"]
    K -->|No| M["ACCEPT_UNCHANGED"]
    L --> N["Idempotent publish"]
    M --> N
    X --> O["Quarantine & conflict owner"]
    H --> P["Business review & correction"]
    O --> P
    P --> Q["Versioned re-evaluate"]
~~~

### 5.1. Replays and Conflicts Must Be Evaluated Early

For the same `source_event_id`:

- **Identical** raw payload → subsequent delivery logged as `SKIP_IDENTICAL_REPLAY`.
- **Differing** payload → whole group `HOLD_CONFLICT`, including the first delivery, when evaluated on the complete snapshot.

Never use `last-arrival-wins` unless the source contract explicitly defines sequences/corrections. Hashes help group candidates, yet evidentiary decisions still require reliable equality; a lone hash does not replace payload comparison.

### 5.2. Re-Check All Rules After Canonicalization

Trimming an amount is not enough: still validate currency, status, cross-field consistency, reference, uniqueness, and publication authority. Reference connection failures emit `ERROR_EVALUATING` or `RETRY_TECHNICAL`, **never** pretending `REFERENCE_NOT_FOUND`.

### 5.3. Avoid Operations That Destroy Evidence

Do not delete raw duplicates, do not `SELECT DISTINCT` to "clean the table", and do not write fixes over raw. Use **staging candidates**, disposition tables, audits, and idempotent publishing from the **accepted subset**.

## 6. Practice Dataset: 16 Raw Deliveries

### 6.1. Simulated Contract

~~~text
source = PORTAL_VN
physical key = raw_id
idempotency key = source_event_id
order key = ^O[0-9]{3}$, type TEXT
amount = VND integer, 1..12 ASCII digits
currency = VND-only, input case-insensitive
status = PAID | PENDING | CANCELLED
approved status alias = CANCELED -> CANCELLED
PAID requires amount > 0
CANCELLED requires amount = 0
PENDING may have amount >= 0
reference = approved source snapshot by order_id
publish only ACCEPT_UNCHANGED / AUTO_FIXED
~~~

`PENDING` as an order **business status** differs from `PENDING` as an error-processing state. In real systems, these two enums must be separate fields.

### 6.2. Raw Data and Expected Classifications

| Raw | Event ID | Order | Amount raw | Currency | Status raw | Expected decision |
|---|---|---|---|---|---|---|
| R01 | EVT001 | `" O001 "` | `" 120000 "` | `" vnd "` | `" paid "` | AUTO_FIXED |
| R02 | EVT002 | O002 | 150000 | VND | PAID | ACCEPT_UNCHANGED |
| R03 | EVT003 | O003 | `" 250000 "` | vnd | PAID | AUTO_FIXED |
| R04 | EVT004 | O004 | `1.200.000` | VND | PAID | HOLD: amount grammar |
| R05 | EVT005 | O005 | `-50000` | VND | PAID | HOLD: negative |
| R06 | EVT006 | O006 | NULL | VND | PAID | HOLD: missing amount |
| R07 | EVT007 | O007 | 0 | VND | canceled | AUTO_FIXED |
| R08 | EVT008 | O008 | 180000 | USD | PAID | HOLD: currency |
| R09 | EVT009 | O009 | 200000 | VND | UNKNOWN | HOLD: status |
| R10 | EVT010 | O010 | 320000 | VND | PAID | HOLD: ref amount mismatch |
| R11 | EVT011 | O011 | 450000 | VND | PENDING | HOLD: ref status mismatch |
| R12 | EVT012 | O012 | `" 400000 "` | VND | PAID | AUTO_FIXED |
| R13 | EVT002 | O002 | 150000 | VND | PAID | SKIP_IDENTICAL_REPLAY |
| R14 | EVT014 | O014 | `" 500000 "` | `" vnd "` | PAID | AUTO_FIXED |
| R15 | EVT015 | O015 | 600000 | VND | PAID | ACCEPT_UNCHANGED |
| R16 | EVT016 | O016 | 700000 | VND | PAID | HOLD: reference missing |

`R13` shares `source_event_id` and **all four raw business payload fields** with R02, differing only in physical raw ID and ingest timestamp. The sample dataset has no conflicting replay, though we will test that scenario additionally.

### 6.3. Reference Snapshot Considered Authoritative in This Lesson

| Order | Reference amount (VND) | Reference status |
|---|---:|---|
| O001 | 120000 | PAID |
| O002 | 150000 | PAID |
| O003 | 250000 | PAID |
| O004 | 1200000 | PAID |
| O005 | 50000 | PAID |
| O006 | 60000 | PAID |
| O007 | 0 | CANCELLED |
| O008 | 180000 | PAID |
| O009 | 200000 | PAID |
| O010 | 300000 | PAID |
| O011 | 450000 | PAID |
| O012 | 400000 | PAID |
| O014 | 500000 | PAID |
| O015 | 600000 | PAID |
| O016 | **No row** | **None** |

Never backfill R06 from reference, convert R08's USD, or overwrite R10's amount: those are **discrepancies needing business verification**. Nor does a reference match validate R04's grammar.

### 6.4. Expected Results and Reconciliation

| Disposition | Raw IDs | Row count |
|---|---|---:|
| AUTO_FIXED | R01, R03, R07, R12, R14 | **5** |
| ACCEPT_UNCHANGED | R02, R15 | **2** |
| HOLD_BUSINESS_REVIEW | R04, R05, R06, R08, R09, R10, R11, R16 | **8** |
| SKIP_IDENTICAL_REPLAY | R13 | **1** |
| **Total raw** | | **16** |

\[
16=5+2+8+1.
\]

Seven accepted orders: **O001, O002, O003, O007, O012, O014, O015**. Accepted amount sum:

\[
120000+150000+250000+0+400000+500000+600000
=\mathbf{2,020,000\ VND}.
\]

This sum **is not** total source revenue: eight HOLD records remain unresolved. Never report `completeness=100%` simply because the accepted subset contains no NULLs.

### 6.5. States to Track Separately

~~~text
raw_received: 16
unique_source_events: 15
accepted: 7
auto_fixed: 5
accepted_unchanged: 2
business_hold: 8
identical_replay_skipped: 1
conflict_hold: 0
accepted_amount_vnd: 2020000
confirmed_source_error: NOT_YET_INVESTIGATED
~~~

Auto-fix rate over raw is **5/16 = 31.25%**; this is neither the true data defect rate nor a target to maximize unconditionally.

## 7. Classifying by Degree of Semantic Change

### 7.1. R04: Dots Outside Grammar

`"1.200.000"` might signify 1,200,000 VND in one locale, yet the contract accepts only ASCII digits after trimming. **Do not strip dots automatically**. If the source proves grouping separators are permitted, deploy a versioned rule/parser and test malformed inputs like `"1..200.000"`, `"1.20.000"`, and differing decimal separators.

### 7.2. R05: Negative Numbers Could Be Refunds

`-50000` might be a refund/reversal or a sign bug on a non-negative order topic. Never auto-apply `ABS(amount)` or clamp to 0. The source must verify transaction type, event flow, currency, and ledger.

### 7.3. R06: Missing Amount Even When Reference Knows It

Do not run `COALESCE(amount,reference_amount)` to turn missing raw into source-supplied data. The business may issue a **sourced, audited correction**, while the original missing delivery stays logged.

### 7.4. R07: Approved Status Alias

`canceled` to `CANCELLED` is safe only because of a **source-specific** mapping, `amount=0`, and matching reference status. Do not apply globally across systems, since in some domains "cancel request" differs from "cancel completed".

### 7.5. R08: Never Auto-Convert Currency

`USD` on a VND-only source is a semantic mismatch. Even having the same numeric value `180000` as the VND reference does not make the two currencies equal in value. Conversion requires FX rates, timestamps, fee/rounding rules, and approval.

### 7.6. R10 and R11: Reference Mismatch Does Not Guarantee Raw Is Wrong

R10 has `amount=320000` vs `reference=300000`; R11 has status `PENDING` vs `PAID`. Distinguish source bugs, stale references, differing cutoffs, late business events, or missing events. If the reference is fixed with evidence, publish a **reference correction** and re-evaluate rather than deleting rules.

### 7.7. R16: Missing Evidence Is Not an Accuracy FAIL

If the reference service returns no row on a snapshot confirmed complete for the scope, the reason is `REFERENCE_NOT_FOUND`. If the service times out or is incomplete, the reason is `REFERENCE_UNAVAILABLE`; that is an **evaluation capability failure**, not proof the source record is wrong.

## 8. Lifecycle State Model and Approval Authority

A HOLD record can pass through:

~~~text
DETECTED -> CLASSIFIED -> HOLD_OPEN
                     -> AWAITING_SOURCE_EVIDENCE
                     -> AWAITING_BUSINESS_APPROVAL
                     -> CORRECTION_RECEIVED
                     -> REVALIDATED
                     -> PUBLISHED / REJECTED_FINAL / ESCALATED
~~~

Separate three queues:

- **Technical retry:** reference HTTP 503, timeouts, transient DB errors; bounded retry/backoff.
- **Business verification:** money, currency, status, identity, source-of-truth mismatches; with owner/SLA.
- **Conflict resolution:** conflicting payloads on one event ID or business key; needs version/sequence and idempotency reconciliation.

Quarantine **is not a trash bin**. It holds raw references, reasons, severity, owner, deadline, evidence, approval history, and re-evaluation runs. Never automatically retry business HOLDs hundreds of times like network errors.

### 8.1. Manual Overrides Must Not Create Arbitrary Shortcuts

If the business confirms R10 is right and reference is wrong:

1. Update the reference with evidence/version.
2. Re-evaluate raw against the new snapshot.
3. Log the incident and reference-fix decision.
4. Publish once remaining gates PASS.

If exceptions are permitted, attach `exception_policy_id`, scope, expiration, approver, and rationale; never provide an unconditional "force PASS" button.

### 8.2. Minimal Evidence Ledger

~~~text
evaluation_id
raw_id
source_event_id
raw_payload_reference
candidate_payload
rule_set_version
source_contract_version
reference_snapshot_id
evaluation_cutoff
rule_failures[]
primary_reason_code
disposition
business_owner
approval_actor
approval_evidence_ref
approved_at
published_version
correction_id
~~~

Real systems need access controls on order/customer IDs and must avoid putting sensitive values into public metric labels.

## 9. Publication Conditions and Quality Protection

Only fully evaluated `ACCEPT_UNCHANGED` or `AUTO_FIXED` rows may be published. Before publishing:

1. Valid source event ID and business key.
2. No unresolved conflicts/replays.
3. Format/domain/units/currency match contract.
4. Cross-field status–amount rules PASS.
5. Required reference is active and matches.
6. Candidate differs from raw only via approved normalization.
7. No critical HOLDs.
8. Consumers have data usage rights.
9. Publication has an idempotency key and audit trail.

All six `DATA_QUALITY` dimensions must still be monitored **on both raw and published results**:

| Dimension | What to preserve before/after handling |
|---|---|
| Completeness | Received, expected, and accepted; never treat HOLDs as absent from source |
| Validity | Raw invalid count, candidate valid count, and reasons |
| Accuracy | Mismatches against authoritative reference; evidence coverage |
| Consistency | Cross-field and cross-system rule failures |
| Uniqueness | Duplicate physical deliveries, source events, and business orders |
| Timeliness | HOLD age, deadlines, ingest-to-publish delay, correction lag |

In particular, validity on the **accepted subset** is naturally high because it was filtered; never substitute it for validity across the **raw expected population**.

## 10. Reason Precedence Rules for the Runnable Example

Primary checking order:

1. `SOURCE_EVENT_PAYLOAD_CONFLICT`: same source event ID with differing raw payloads → HOLD whole group.
2. `IDENTICAL_REPLAY`: matching payload, not first arrival → SKIP.
3. `MISSING_BUSINESS_KEY` / `INVALID_BUSINESS_KEY_GRAMMAR`.
4. `MISSING_AMOUNT`.
5. `NEGATIVE_AMOUNT`.
6. `AMOUNT_FORMAT_NOT_IN_CONTRACT`.
7. `UNSUPPORTED_CURRENCY`.
8. `UNRECOGNIZED_STATUS`.
9. `CROSS_FIELD_CONFLICT`.
10. `REFERENCE_NOT_FOUND`.
11. `AMOUNT_REFERENCE_MISMATCH`.
12. `STATUS_REFERENCE_MISMATCH`.
13. `ELIGIBLE_VERIFIED`.

From reason to disposition:

| Reason | Disposition |
|---|---|
| ELIGIBLE_VERIFIED; raw already canonical | ACCEPT_UNCHANGED |
| ELIGIBLE_VERIFIED; candidate differs from raw | AUTO_FIXED |
| IDENTICAL_REPLAY | SKIP_IDENTICAL_REPLAY |
| SOURCE_EVENT_PAYLOAD_CONFLICT | HOLD_CONFLICT |
| Other missing/ambiguous/mismatch reasons | HOLD_BUSINESS_REVIEW |

This order selects a **primary reason** in the lesson. Production must retain **all rule failures** per record, not only the first violation. During reference downtime, `REFERENCE_UNAVAILABLE / ERROR_EVALUATING` must stay separate from `REFERENCE_NOT_FOUND`.

## 11. PostgreSQL: Building Raw and Reference Snapshots

Examples use PostgreSQL `TEMP TABLE`s within one session. Raw keeps **both deliveries of `EVT002`** so replay evidence is preserved.

### 11.1. Raw Table and 16 Deliveries

~~~sql
CREATE TEMP TABLE dq_invalid_raw (
    raw_id TEXT PRIMARY KEY,
    source_event_id TEXT NOT NULL,
    order_id_raw TEXT,
    amount_raw TEXT,
    currency_raw TEXT,
    status_raw TEXT,
    received_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_invalid_raw (
    raw_id, source_event_id, order_id_raw,
    amount_raw, currency_raw, status_raw, received_at
) VALUES
 ('R01','EVT001',' O001 ',' 120000 ',' vnd ',' paid ',
  '2026-12-09 09:01:00+00'),
 ('R02','EVT002','O002','150000','VND','PAID',
  '2026-12-09 09:02:00+00'),
 ('R03','EVT003','O003',' 250000 ','vnd','PAID',
  '2026-12-09 09:03:00+00'),
 ('R04','EVT004','O004','1.200.000','VND','PAID',
  '2026-12-09 09:04:00+00'),
 ('R05','EVT005','O005','-50000','VND','PAID',
  '2026-12-09 09:05:00+00'),
 ('R06','EVT006','O006',NULL,'VND','PAID',
  '2026-12-09 09:06:00+00'),
 ('R07','EVT007','O007','0','VND','canceled',
  '2026-12-09 09:07:00+00'),
 ('R08','EVT008','O008','180000','USD','PAID',
  '2026-12-09 09:08:00+00'),
 ('R09','EVT009','O009','200000','VND','UNKNOWN',
  '2026-12-09 09:09:00+00'),
 ('R10','EVT010','O010','320000','VND','PAID',
  '2026-12-09 09:10:00+00'),
 ('R11','EVT011','O011','450000','VND','PENDING',
  '2026-12-09 09:11:00+00'),
 ('R12','EVT012','O012',' 400000 ','VND','PAID',
  '2026-12-09 09:12:00+00'),
 ('R13','EVT002','O002','150000','VND','PAID',
  '2026-12-09 10:02:00+00'),
 ('R14','EVT014','O014',' 500000 ',' vnd ','PAID',
  '2026-12-09 10:05:00+00'),
 ('R15','EVT015','O015','600000','VND','PAID',
  '2026-12-09 10:10:00+00'),
 ('R16','EVT016','O016','700000','VND','PAID',
  '2026-12-09 10:15:00+00');
~~~

`raw_id` is the physical delivery key; `source_event_id` is the idempotency key that may appear multiple times in raw. **Do not** place a `UNIQUE` constraint on `source_event_id` in the raw table and lose unclassified retries/conflicts.

### 11.2. One-to-One Reference Table

~~~sql
CREATE TEMP TABLE dq_invalid_reference (
    order_id TEXT PRIMARY KEY,
    expected_amount_vnd NUMERIC(18,0) NOT NULL,
    expected_status TEXT NOT NULL CHECK (
        expected_status IN ('PAID','PENDING','CANCELLED')
    )
);

INSERT INTO dq_invalid_reference VALUES
 ('O001',120000,'PAID'),
 ('O002',150000,'PAID'),
 ('O003',250000,'PAID'),
 ('O004',1200000,'PAID'),
 ('O005',50000,'PAID'),
 ('O006',60000,'PAID'),
 ('O007',0,'CANCELLED'),
 ('O008',180000,'PAID'),
 ('O009',200000,'PAID'),
 ('O010',300000,'PAID'),
 ('O011',450000,'PAID'),
 ('O012',400000,'PAID'),
 ('O014',500000,'PAID'),
 ('O015',600000,'PAID');
~~~

Reference has no O016. In practice, references require version, effective time, authoritative source, and completeness status. If the reference system **cannot be queried**, never interpret "not found" as a nonexistent business key.

### 11.3. Initial Profiling

~~~sql
SELECT
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT source_event_id) AS source_events,
    COUNT(DISTINCT BTRIM(order_id_raw))
        AS observed_order_ids,
    COUNT(*) FILTER (
        WHERE amount_raw IS NULL
           OR BTRIM(amount_raw) = ''
    ) AS missing_amount_raw,
    COUNT(*) FILTER (
        WHERE BTRIM(amount_raw) ~ '^-[0-9]+$'
    ) AS negative_amount_raw
FROM dq_invalid_raw;
~~~

Expect **16 physical deliveries**, **15 source events**, **15 observed order IDs**, **1 missing amount**, **1 negative amount**. These counts reflect **received rows**, not completeness against an expected manifest.

### 11.4. Verifying Repeatedly Delivered Events

~~~sql
SELECT
    source_event_id,
    COUNT(*) AS delivery_attempts,
    COUNT(DISTINCT ROW(
        order_id_raw,
        amount_raw,
        currency_raw,
        status_raw
    )) AS distinct_raw_payloads
FROM dq_invalid_raw
GROUP BY source_event_id
HAVING COUNT(*) > 1;
~~~

Output: `EVT002` has **2 deliveries** and **1 payload variant**. The `ROW` fields are the **four contract fields determining raw payload equality**; production must include all meaningful fields rather than relying on a lone hash without verifying equality.

## 12. PostgreSQL: Classification with Reasons and Dispositions

The following query builds **canonical candidates** and **decisions**, keeping all raw rows. It combines event-level conflicts, business-key conflicts assuming one final event/order, grammar/domain, cross-field, and reference checks. This is an **evaluation workflow**, not a command mutating source data.

### 12.1. Complete Evaluation View

~~~sql
CREATE TEMP VIEW dq_invalid_decisions AS
WITH event_groups AS (
    SELECT
        source_event_id,
        COUNT(DISTINCT ROW(
            order_id_raw,
            amount_raw,
            currency_raw,
            status_raw
        )) AS payload_variants
    FROM dq_invalid_raw
    GROUP BY source_event_id
),
ranked AS (
    SELECT
        r.*,
        g.payload_variants,
        ROW_NUMBER() OVER (
            PARTITION BY r.source_event_id
            ORDER BY r.received_at, r.raw_id
        ) AS attempt_rank
    FROM dq_invalid_raw AS r
    JOIN event_groups AS g
      ON g.source_event_id = r.source_event_id
),
surface AS (
    SELECT
        r.*,
        NULLIF(BTRIM(r.order_id_raw),'') AS order_id,
        NULLIF(BTRIM(r.amount_raw),'') AS amount_text,
        UPPER(NULLIF(BTRIM(r.currency_raw),''))
            AS currency_code,
        UPPER(NULLIF(BTRIM(r.status_raw),''))
            AS status_text
    FROM ranked AS r
),
normalized AS (
    SELECT
        s.*,
        COALESCE(
            s.amount_text ~ '^[0-9]{1,12}$',
            FALSE
        ) AS amount_shape_ok,
        CASE
          WHEN s.status_text = 'CANCELED'
            THEN 'CANCELLED'
          WHEN s.status_text IN (
              'PAID','PENDING','CANCELLED'
          ) THEN s.status_text
        END AS status_code
    FROM surface AS s
),
typed AS (
    SELECT
        n.*,
        CASE WHEN n.amount_shape_ok
          THEN n.amount_text::numeric(18,0)
        END AS amount_vnd
    FROM normalized AS n
),
logical_groups AS (
    SELECT
        order_id,
        COUNT(DISTINCT source_event_id)
            AS distinct_source_events
    FROM typed
    WHERE order_id IS NOT NULL
    GROUP BY order_id
),
diagnosed AS (
    SELECT
        t.*,
        lg.distinct_source_events,
        ref.expected_amount_vnd,
        ref.expected_status,
        CASE
          WHEN t.payload_variants > 1
            THEN 'SOURCE_EVENT_PAYLOAD_CONFLICT'
          WHEN t.attempt_rank > 1
            THEN 'IDENTICAL_REPLAY'
          WHEN t.order_id IS NULL
            THEN 'MISSING_BUSINESS_KEY'
          WHEN t.order_id !~ '^O[0-9]{3}$'
            THEN 'INVALID_BUSINESS_KEY_GRAMMAR'
          WHEN lg.distinct_source_events > 1
            THEN 'BUSINESS_KEY_CONFLICT'
          WHEN t.amount_text IS NULL
            THEN 'MISSING_AMOUNT'
          WHEN t.amount_text ~ '^-[0-9]+$'
            THEN 'NEGATIVE_AMOUNT'
          WHEN NOT t.amount_shape_ok
            THEN 'AMOUNT_FORMAT_NOT_IN_CONTRACT'
          WHEN t.currency_code IS DISTINCT FROM 'VND'
            THEN 'UNSUPPORTED_CURRENCY'
          WHEN t.status_code IS NULL
            THEN 'UNRECOGNIZED_STATUS'
          WHEN (
              (t.status_code='PAID' AND t.amount_vnd<=0)
              OR
              (t.status_code='CANCELLED'
                AND t.amount_vnd<>0)
          ) THEN 'CROSS_FIELD_CONFLICT'
          WHEN ref.order_id IS NULL
            THEN 'REFERENCE_NOT_FOUND'
          WHEN t.amount_vnd IS DISTINCT FROM
               ref.expected_amount_vnd
            THEN 'AMOUNT_REFERENCE_MISMATCH'
          WHEN t.status_code IS DISTINCT FROM
               ref.expected_status
            THEN 'STATUS_REFERENCE_MISMATCH'
          ELSE 'ELIGIBLE_VERIFIED'
        END AS reason_code
    FROM typed AS t
    LEFT JOIN logical_groups AS lg
      ON lg.order_id = t.order_id
    LEFT JOIN dq_invalid_reference AS ref
      ON ref.order_id = t.order_id
),
decided AS (
    SELECT
        d.*,
        CASE
          WHEN d.reason_code IN (
              'SOURCE_EVENT_PAYLOAD_CONFLICT',
              'BUSINESS_KEY_CONFLICT'
          ) THEN 'HOLD_CONFLICT'
          WHEN d.reason_code='IDENTICAL_REPLAY'
            THEN 'SKIP_IDENTICAL_REPLAY'
          WHEN d.reason_code<>'ELIGIBLE_VERIFIED'
            THEN 'HOLD_BUSINESS_REVIEW'
          WHEN d.order_id_raw IS DISTINCT FROM d.order_id
            OR d.amount_raw IS DISTINCT FROM d.amount_vnd::text
            OR d.currency_raw IS DISTINCT FROM d.currency_code
            OR d.status_raw IS DISTINCT FROM d.status_code
            THEN 'AUTO_FIXED'
          ELSE 'ACCEPT_UNCHANGED'
        END AS disposition
    FROM diagnosed AS d
)
SELECT
    raw_id, source_event_id, received_at,
    order_id_raw, amount_raw, currency_raw, status_raw,
    attempt_rank, payload_variants, distinct_source_events,
    order_id AS candidate_order_id,
    amount_vnd AS candidate_amount_vnd,
    currency_code AS candidate_currency,
    status_code AS candidate_status,
    expected_amount_vnd, expected_status,
    reason_code, disposition
FROM decided;
~~~

### 12.2. Why Is This Workflow Split into CTEs?

- `event_groups` compares payloads per source event ID. If the same event ID has differing versions, **the whole group gets `HOLD_CONFLICT`**.
- `ranked` determines the first arrival **only after verifying payloads are identical**, never assuming the latest arrival is right.
- `surface` performs only contract-permitted trim/uppercase.
- `normalized` applies approved status aliases and grammar flags.
- `typed` `CAST`s only when the regex permits, so `"1.200.000"` and `"-50000"` do not crash the query.
- `logical_groups` blocks two distinct source event IDs sharing an order under the **one final event/order** model. For multi-event CDC lifecycles per order, build dedicated rules using event types and revisions.
- `diagnosed` assigns reasons from **raw + reference evidence**, without editing money or source statuses.
- `decided` emits `AUTO_FIXED` only after `ELIGIBLE_VERIFIED` passes and the candidate differs from raw representation.
- `candidate_*` alone does not permit publishing any row; the disposition state is a **mandatory gate**.

### 12.3. Inspecting Per-Raw Outcomes

~~~sql
SELECT
    raw_id,
    source_event_id,
    candidate_order_id,
    reason_code,
    disposition
FROM dq_invalid_decisions
ORDER BY raw_id;
~~~

Key output:

~~~text
R01 ELIGIBLE_VERIFIED AUTO_FIXED
R02 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R03 ELIGIBLE_VERIFIED AUTO_FIXED
R04 AMOUNT_FORMAT_NOT_IN_CONTRACT HOLD_BUSINESS_REVIEW
R05 NEGATIVE_AMOUNT HOLD_BUSINESS_REVIEW
R06 MISSING_AMOUNT HOLD_BUSINESS_REVIEW
R07 ELIGIBLE_VERIFIED AUTO_FIXED
R08 UNSUPPORTED_CURRENCY HOLD_BUSINESS_REVIEW
R09 UNRECOGNIZED_STATUS HOLD_BUSINESS_REVIEW
R10 AMOUNT_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R11 STATUS_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R12 ELIGIBLE_VERIFIED AUTO_FIXED
R13 IDENTICAL_REPLAY SKIP_IDENTICAL_REPLAY
R14 ELIGIBLE_VERIFIED AUTO_FIXED
R15 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R16 REFERENCE_NOT_FOUND HOLD_BUSINESS_REVIEW
~~~

### 12.4. Reconciling Every Row, Not Just Accepted Ones

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE disposition='AUTO_FIXED'
    ) AS auto_fixed,
    COUNT(*) FILTER (
        WHERE disposition='ACCEPT_UNCHANGED'
    ) AS unchanged,
    COUNT(*) FILTER (
        WHERE disposition='HOLD_BUSINESS_REVIEW'
    ) AS held_business,
    COUNT(*) FILTER (
        WHERE disposition='HOLD_CONFLICT'
    ) AS held_conflict,
    COUNT(*) FILTER (
        WHERE disposition='SKIP_IDENTICAL_REPLAY'
    ) AS replay_skipped
FROM dq_invalid_decisions;
~~~

Expected:

~~~text
raw_rows       = 16
auto_fixed     = 5
unchanged      = 2
held_business  = 8
held_conflict  = 0
replay_skipped = 1
~~~

Conservation:

\[
16=5+2+8+0+1.
\]

If any state falls outside the defined set, a raw row gets multiplied by a join, or a record lacks a decision, **do not publish** until the cause is resolved.

## 13. PostgreSQL: Publishable Subset, Quarantine, and Reconciliation

### 13.1. Only Accepted Rows Enter the Publishable Subset

~~~sql
SELECT
    source_event_id,
    candidate_order_id AS order_id,
    candidate_amount_vnd AS amount_vnd,
    candidate_currency AS currency_code,
    candidate_status AS order_status
FROM dq_invalid_decisions
WHERE disposition IN (
    'AUTO_FIXED','ACCEPT_UNCHANGED'
)
ORDER BY candidate_order_id;
~~~

Expected **7 orders**:

~~~text
EVT001 O001 120000 VND PAID
EVT002 O002 150000 VND PAID
EVT003 O003 250000 VND PAID
EVT007 O007      0 VND CANCELLED
EVT012 O012 400000 VND PAID
EVT014 O014 500000 VND PAID
EVT015 O015 600000 VND PAID
~~~

R10 may carry `candidate_amount_vnd=320000`, yet its disposition is `HOLD`, so it is excluded from the publishable table. A parsable value **is not automatically a business-validated value**.

### 13.2. Reconciling Business Order Count and Total Amount

~~~sql
SELECT
    COUNT(*) AS accepted_deliveries,
    COUNT(DISTINCT candidate_order_id)
        AS accepted_orders,
    COALESCE(SUM(candidate_amount_vnd),0)
        AS accepted_amount_vnd
FROM dq_invalid_decisions
WHERE disposition IN (
    'AUTO_FIXED','ACCEPT_UNCHANGED'
);
~~~

Result: **7 accepted deliveries**, **7 distinct accepted business orders**, **2,020,000 VND**. This may only be labeled as the **sum of the verified subset**, not total period revenue; eight HOLDs remain inconclusive and there is no independent expected manifest.

### 13.3. Retaining HOLD Records in the Exception Store

~~~sql
SELECT
    raw_id, source_event_id,
    order_id_raw, amount_raw,
    currency_raw, status_raw,
    reason_code, disposition, received_at
FROM dq_invalid_decisions
WHERE disposition IN (
    'HOLD_BUSINESS_REVIEW','HOLD_CONFLICT'
)
ORDER BY received_at, raw_id;
~~~

Expect **8 business HOLDs**. Quarantine also needs owner, severity, evidence, SLA, and action history; never delete raw after copying to the queue.

### 13.4. Tracking Rates with Explicit Denominators

~~~sql
SELECT
    COUNT(*) AS raw_received,
    COUNT(*) FILTER (
        WHERE disposition='AUTO_FIXED'
    ) AS auto_fixed,
    COUNT(*) FILTER (
        WHERE disposition='ACCEPT_UNCHANGED'
    ) AS accepted_unchanged,
    COUNT(*) FILTER (
        WHERE disposition IN (
          'HOLD_BUSINESS_REVIEW','HOLD_CONFLICT'
        )
    ) AS held,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE disposition='AUTO_FIXED'
      ) / NULLIF(COUNT(*),0), 2
    ) AS auto_fix_rate_on_raw_pct
FROM dq_invalid_decisions;
~~~

Auto-fix rate = **5/16 = 31.25%** of physical deliveries. Never treat this rate as source error probability or a target to raise at all costs.

### 13.5. Do Not Use Upserts to Swallow Conflicts

A real publication table needs key constraints, concurrency control, and cross-batch idempotency state. Blind `ON CONFLICT DO NOTHING` can **swallow differing payloads** without raising alerts.

Pseudo-protocol:

~~~text
BEGIN TRANSACTION
  protect idempotency key and business key
  if no approved version exists:
      insert canonical payload and lineage
  else if source event + revision + payload match:
      return ALREADY_PUBLISHED_NO_SIDE_EFFECT
  else if source-authorized correction has newer revision:
      append corrected version; reconcile downstream
  else:
      HOLD_CONFLICT; never overwrite silently
COMMIT
~~~

This is an illustrative algorithm, not complete SQL DML. Deployment needs appropriate isolation levels, unique constraints, a source revision contract, and an outbox ensuring idempotent side effects.

## 14. Testing Conflicts That Must Never Auto-Pick a "Winner"

In the main dataset, R13 is an identical replay of R02. Suppose the later delivery still has `source_event_id=EVT002` yet its amount changes from 150000 to 151000.

~~~text
R02 event=EVT002 raw_amount=150000
R13 event=EVT002 raw_amount=151000

Expected on complete snapshot:
    R02 -> HOLD_CONFLICT
    R13 -> HOLD_CONFLICT
    reason -> SOURCE_EVENT_PAYLOAD_CONFLICT
    publication -> none for EVT002
~~~

Do not pick R13 because it arrived later, do not pick R02 because it arrived first, and do not pick whichever matches reference while deleting the other without a **correction/revision contract**. The source must confirm which version is business truth, at what timestamp, and which downstream publications need amendment.

### 14.1. Conflicts Detected After One Version Already Published

When R02 was published in an earlier batch and a differing R13 later appears:

- Never erase history and pretend R02 was never published.
- Flag `PUBLISHED_UNDER_REVIEW` and assess settlement impact.
- Optionally HOLD a transaction group/consumer depending on criticality.
- If changes are needed, publish a versioned correction/compensation.
- Preserve both **as-was-known** and **restated snapshots**.
- Ensure transactions/outboxes never duplicate the same side effect.

### 14.2. Distinguishing Conflict Grains

Same `source_event_id` with differing payloads is an **event-level** conflict. Two differing `source_event_id`s on the same order may be duplicate final events, or **two legitimate lifecycle events** in CDC. The SQL in this lesson assumes **one final event per order per snapshot**, hence `BUSINESS_KEY_CONFLICT`; multi-event/order production systems need event types, sequences, and state reconstruction.

## 15. Comparing Representation Fixes vs. Business Fixes

| Operation | Default decision | Why |
|---|---|---|
| Trim ASCII spaces per contract | AUTO_SAFE | Preserves value/identity |
| Uppercase VND per contract | AUTO_SAFE | Case-insensitive code |
| Approved `CANCELED`→`CANCELLED` | AUTO_SAFE | Approved alias |
| `"000120000"`→`120000` | Conditional | Integer amount fields only; never ID codes |
| `"1.200.000"`→`1200000` | REVIEW | Locale and grammar unapproved |
| `NULL`→`0` | REVIEW | Missing is not zero |
| `-50000`→`50000` | REVIEW | Flips sign; could be refund |
| `USD`→`VND` | REVIEW | Requires FX/as-of/rounding and business rules |
| `PENDING`→`PAID` | REVIEW | Alters lifecycle |
| Copying reference into raw amount | REVIEW | Can mask missing/bad source |
| Last-arrival-wins on conflict | HOLD_CONFLICT | No valid versioning |
| Skip identical replay with audit | DEDUP_TECHNICAL | Prevents duplicate side effects |
| Correction approved by authority | AUTHORIZED_REMEDIATION | Backed by evidence/version/reconciliation |

A `trim` is `AUTO_SAFE` only if it leaves meaning intact under a **specific source contract**. Changing money, identities, or statuses requires inspecting **semantics, evidence sources, and impact**.

### 15.1. CDEs and Hard Gates

Critical Data Elements such as monetary amounts, accounts, order/customer IDs, legal statuses, and data usage rights require **hard gates independent of auto-fix rate**:

- Missing source of truth → HOLD/UNKNOWN.
- Unresolved mismatch → HOLD.
- Identity or currency conflict → HOLD.
- Approved correction → re-evaluate before publishing.
- Rule engine/`ERROR_EVALUATING` → never auto-PASS.

### 15.2. A HOLD Record Can Still Be Observable

Clearly separate three permissions:

~~~text
VISIBLE_TO_AUTHORIZED_DQ_ANALYST = yes
RELEASED_TO_CANONICAL_TABLE = no
PERMITTED_FOR_FINANCIAL_SETTLEMENT = no
~~~

A HOLD record visible in an investigation dashboard does not authorize financial decisions. Governance/privacy/entitlement gates must remain separate from quality scores.

## 16. Quarantine, Business Investigation, and Audited Corrections

### 16.1. Exceptions Tracked as Lifecycle Objects

Example exception record for R10:

~~~yaml
exception_id: example-R10-20261209
raw_id: R10
source_event_id: EVT010
source_system: PORTAL_VN
order_id: O010
primary_reason: AMOUNT_REFERENCE_MISMATCH
disposition: HOLD_BUSINESS_REVIEW
raw_amount: "320000"
candidate_amount_vnd: 320000
reference_amount_vnd: 300000
difference_vnd: 20000
source_contract_version: v1
rule_version: v1
reference_snapshot_id: demo-ref-20261209
evaluation_cutoff: "2026-12-09T11:00:00Z"
investigation_status: AWAITING_EVIDENCE
owner: Settlement Data Owner
approved_override: false
~~~

This is **mock data**, with no conclusion yet on whether 320000 or 300000 is right. `candidate_amount_vnd` remains unpublished while disposition is HOLD.

### 16.2. Three Distinct Queues

- **Technical retry:** reference service 503/timeout; retry with backoff and attempt caps; never assign data defects when the evaluator has not succeeded.
- **Business verification:** money, currency, status, identity, reference sources, and missing critical fields; requires owner/approval.
- **Conflict investigation:** source event/revision conflicts or multiple final business events; hold the whole group and guard side effects.

Quarantine needs raw pointers, rule results, reference versions, `created_at`, severity, owner, `due_at`, escalation, evidence, approvals, and `released_at`/`correction_id`. Never turn HOLD into an **unbounded dumping ground**, nor retry business issues every second.

### 16.3. Runbook When Receiving a HOLD Record

1. Verify raw ID, source event key, business key, source contract version, and source timestamps.
2. Review all rule failures, not just the primary reason.
3. Confirm the reference source is FINAL, complete in scope, and at the right effective time.
4. Reconcile invoices/payments/ledgers or relevant business records.
5. Distinguish source bugs, stale references, correction events, late arrivals, unit drift, and mapping drift.
6. Assess consumer and CDE impact; decide whether to block publication.
7. Request a source correction or reference correction with evidence and approver.
8. Update version/approval without overwriting raw.
9. Re-evaluate **all rules** on the verified snapshot, not only the initial failing rule.
10. Publish/restate idempotently by key/version without double counting.
11. Reconcile raw/accepted/HOLD counts and downstream totals.
12. Close the incident with evidence and add regression tests preventing recurrence.

### 16.4. Business Conclusion Differs from Algorithmic Conclusion

R11 `status=PENDING` may be an older raw event while `reference=PAID` reflects a newer state. Authorized owners may decide to:

- Keep `PENDING` as historical state at event time.
- Update materialized current state using the sequenced `PAID` event.
- Fix the reference if the reference snapshot used the wrong timestamp.
- Confirm the source emitted wrong data and request a correction.

Never take `PAID` from reference and overwrite R11 directly, claiming the original data had no issue.

## 17. Metrics and SLOs to Prevent "Cleanly Wrong" Data

### 17.1. SLIs at Exact Grain

| Metric | Grain / denominator | Value in example |
|---|---|---:|
| `raw_received_count` | Physical deliveries | 16 |
| `unique_source_events` | Source event ID | 15 |
| `accepted_count` | Raw disposition | 7 |
| `auto_fixed_count` | Raw disposition | 5 |
| `accepted_unchanged_count` | Raw disposition | 2 |
| `business_hold_count` | Raw disposition | 8 |
| `conflict_hold_count` | Raw disposition | 0 |
| `identical_replay_count` | Raw disposition | 1 |
| `auto_fix_rate_raw` | AUTO_FIXED / raw | 31.25% |
| `accepted_amount_vnd` | Accepted canonical orders | 2,020,000 |
| `expected_order_coverage` | Expected manifest | **Undetermined** |
| `confirmed_data_error_rate` | Concluded investigations | **Undetermined** |
| `auto_fix_precision` | Audited auto-fixes | **Undetermined** |

"Undetermined" values must never be replaced with 0% or 100%. Without an expected manifest, you cannot claim all source orders were received.

### 17.2. Illustrative SLOs

A data product might target:

- **100% of published records** carry raw/source references, transformation versions, and hard-gate PASSes.
- **0 `HOLD_CONFLICT` records** published without an approved correction contract.
- **0 automatic edits** altering business amount/currency/status outside approved mappings.
- **100% identical replays** emit zero new side effects after equality verification.
- **100% technical evaluator failures** carry independent `ERROR/RETRY` states rather than passing.
- **≥ 99% critical business HOLDs** triaged within agreed SLA.
- **100% corrections** record before/after versions and reconcile downstream.

These are **illustrative targets**, not mandatory standards. Align targets with business risk, volume, sources, and usage rights.

### 17.3. Dashboards Must Show Excluded Data Too

Keeping only the 7 accepted rows and reporting `validity = 7/7 = 100%` paints a false green dashboard despite 8 HOLDs and 1 replay. Publish simultaneously:

~~~text
RAW_RECEIVED       16
AUTO_FIXED          5
ACCEPT_UNCHANGED    2
BUSINESS_HOLD       8
CONFLICT_HOLD       0
REPLAY_SKIPPED      1
PUBLISHED           7
PUBLISHED_AMOUNT    2020000 VND
EXPECTED_UNIVERSE   unknown until manifest verified
BUSINESS_CONFIRMED_ERRORS   pending investigation
~~~

Scores over the accepted subset can monitor output quality, yet **never replace quality scores of the raw/expected population**. `PENDING`, `UNKNOWN`, and `ERROR_EVALUATING` must be tracked separately.

### 17.4. Alerts and Investigation Priorities

- **Critical/high:** payload conflict previously published; CDE monetary/identity mismatches; hard-gate bypasses.
- **Medium:** rising missing amounts, out-of-contract currencies, reference-not-found backlogs, or HOLDs breaching SLA.
- **Technical:** reference outages, retry queue lag, unreachable rule versions.
- **Info:** rising trim/uppercase or alias rates, potentially signaling upstream format drift.
- **Timeliness:** items approved in review yet slow to propagate corrections.

Group alerts by source, reason, severity, time window, owner, and policy version. Raw order/customer IDs belong in access-controlled detail tables, not as labels on millions of metric series.

## 18. Java 17: Implementing Classification, Reconciliation, and Immutable Raw

The example below uses **Java 17** with the same 16 raw records and 14 reference records as PostgreSQL. It separates raw/candidate/decision, checks source event groups **before** evaluating fields, blocks business-key conflicts, and sums amounts only for accepted records.

Contract VND amounts are bounded to **1–12 digits**, fitting within `long`; summation uses `Math.addExact` to catch overflow. For multi-currency or fractional money, use decimal/`BigDecimal`, rounding policies, and currency metadata. Order ID is always **`String`**, never parsed as an integer.

### 18.1. Complete Java 17 Program

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Pattern;

public final class SafeOrBusinessRepair {
    private static final Pattern ORDER =
        Pattern.compile("O[0-9]{3}");
    private static final Pattern AMOUNT =
        Pattern.compile("[0-9]{1,12}");
    private static final Pattern NEGATIVE =
        Pattern.compile("-[0-9]+");

    record Raw(
        String rawId,
        String sourceEventId,
        String orderIdRaw,
        String amountRaw,
        String currencyRaw,
        String statusRaw,
        Instant receivedAt
    ) {}

    record Reference(
        long amountVnd,
        String status
    ) {}

    record Decision(
        Raw raw,
        String candidateOrder,
        Long candidateAmountVnd,
        String candidateCurrency,
        String candidateStatus,
        String reason,
        String disposition
    ) {}

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-12-09T" + hhmm + ":00Z");
    }

    static Raw row(
        String rawId, String eventId,
        String order, String amount,
        String currency, String status,
        String hhmm
    ) {
        return new Raw(
            rawId, eventId, order,
            amount, currency, status, at(hhmm)
        );
    }

    // Exact counterpart of BTRIM for outer ASCII spaces.
    static String outerAsciiTrim(String raw) {
        if (raw == null) return null;
        int start = 0;
        int end = raw.length();
        while (start < end
                && raw.charAt(start) == ' ') {
            start++;
        }
        while (end > start
                && raw.charAt(end - 1) == ' ') {
            end--;
        }
        return start == end
            ? null : raw.substring(start, end);
    }

    static String uppercase(String raw) {
        String t = outerAsciiTrim(raw);
        return t == null
            ? null : t.toUpperCase(Locale.ROOT);
    }

    static String approvedStatus(String raw) {
        String s = uppercase(raw);
        if (s == null) return null;
        return switch (s) {
            case "PAID", "PENDING", "CANCELLED" -> s;
            case "CANCELED" -> "CANCELLED";
            default -> null;
        };
    }

    static boolean samePayload(Raw a, Raw b) {
        return Objects.equals(
                a.orderIdRaw(), b.orderIdRaw())
            && Objects.equals(
                a.amountRaw(), b.amountRaw())
            && Objects.equals(
                a.currencyRaw(), b.currencyRaw())
            && Objects.equals(
                a.statusRaw(), b.statusRaw());
    }

    static Decision decided(
        Raw raw, String order, Long amount,
        String currency, String status,
        String reason, String disposition
    ) {
        return new Decision(
            raw, order, amount, currency,
            status, reason, disposition
        );
    }

    static Map<String, Reference> reference() {
        return Map.ofEntries(
            Map.entry("O001",
                new Reference(120000,"PAID")),
            Map.entry("O002",
                new Reference(150000,"PAID")),
            Map.entry("O003",
                new Reference(250000,"PAID")),
            Map.entry("O004",
                new Reference(1200000,"PAID")),
            Map.entry("O005",
                new Reference(50000,"PAID")),
            Map.entry("O006",
                new Reference(60000,"PAID")),
            Map.entry("O007",
                new Reference(0,"CANCELLED")),
            Map.entry("O008",
                new Reference(180000,"PAID")),
            Map.entry("O009",
                new Reference(200000,"PAID")),
            Map.entry("O010",
                new Reference(300000,"PAID")),
            Map.entry("O011",
                new Reference(450000,"PAID")),
            Map.entry("O012",
                new Reference(400000,"PAID")),
            Map.entry("O014",
                new Reference(500000,"PAID")),
            Map.entry("O015",
                new Reference(600000,"PAID"))
        );
    }

    static List<Raw> sampleRaw() {
        return List.of(
            row("R01","EVT001"," O001 ",
                " 120000 "," vnd "," paid ","09:01"),
            row("R02","EVT002","O002",
                "150000","VND","PAID","09:02"),
            row("R03","EVT003","O003",
                " 250000 ","vnd","PAID","09:03"),
            row("R04","EVT004","O004",
                "1.200.000","VND","PAID","09:04"),
            row("R05","EVT005","O005",
                "-50000","VND","PAID","09:05"),
            row("R06","EVT006","O006",
                null,"VND","PAID","09:06"),
            row("R07","EVT007","O007",
                "0","VND","canceled","09:07"),
            row("R08","EVT008","O008",
                "180000","USD","PAID","09:08"),
            row("R09","EVT009","O009",
                "200000","VND","UNKNOWN","09:09"),
            row("R10","EVT010","O010",
                "320000","VND","PAID","09:10"),
            row("R11","EVT011","O011",
                "450000","VND","PENDING","09:11"),
            row("R12","EVT012","O012",
                " 400000 ","VND","PAID","09:12"),
            row("R13","EVT002","O002",
                "150000","VND","PAID","10:02"),
            row("R14","EVT014","O014",
                " 500000 "," vnd ","PAID","10:05"),
            row("R15","EVT015","O015",
                "600000","VND","PAID","10:10"),
            row("R16","EVT016","O016",
                "700000","VND","PAID","10:15")
        );
    }

    static Decision evaluateOne(
        Raw raw,
        Map<String, Reference> refs,
        Set<String> conflictingEvents,
        Map<String, String> firstRawIdByEvent,
        Map<String, Set<String>> businessEvents
    ) {
        String order = outerAsciiTrim(raw.orderIdRaw());
        String text = outerAsciiTrim(raw.amountRaw());
        String currency = uppercase(raw.currencyRaw());
        String status = approvedStatus(raw.statusRaw());

        if (conflictingEvents.contains(
                raw.sourceEventId())) {
            return decided(
                raw,order,null,currency,status,
                "SOURCE_EVENT_PAYLOAD_CONFLICT",
                "HOLD_CONFLICT"
            );
        }

        if (!raw.rawId().equals(
                firstRawIdByEvent.get(
                    raw.sourceEventId()))) {
            return decided(
                raw,order,null,currency,status,
                "IDENTICAL_REPLAY",
                "SKIP_IDENTICAL_REPLAY"
            );
        }

        if (order == null) {
            return decided(
                raw,order,null,currency,status,
                "MISSING_BUSINESS_KEY",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (!ORDER.matcher(order).matches()) {
            return decided(
                raw,order,null,currency,status,
                "INVALID_BUSINESS_KEY_GRAMMAR",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (businessEvents.getOrDefault(
                order,Set.of()).size() > 1) {
            return decided(
                raw,order,null,currency,status,
                "BUSINESS_KEY_CONFLICT",
                "HOLD_CONFLICT"
            );
        }

        if (text == null) {
            return decided(
                raw,order,null,currency,status,
                "MISSING_AMOUNT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (NEGATIVE.matcher(text).matches()) {
            return decided(
                raw,order,null,currency,status,
                "NEGATIVE_AMOUNT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (!AMOUNT.matcher(text).matches()) {
            return decided(
                raw,order,null,currency,status,
                "AMOUNT_FORMAT_NOT_IN_CONTRACT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        Long amount = Long.valueOf(text);

        if (!"VND".equals(currency)) {
            return decided(
                raw,order,amount,currency,status,
                "UNSUPPORTED_CURRENCY",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (status == null) {
            return decided(
                raw,order,amount,currency,status,
                "UNRECOGNIZED_STATUS",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if ((status.equals("PAID") && amount <= 0)
            || (status.equals("CANCELLED")
                && amount != 0)) {
            return decided(
                raw,order,amount,currency,status,
                "CROSS_FIELD_CONFLICT",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        Reference ref = refs.get(order);
        if (ref == null) {
            return decided(
                raw,order,amount,currency,status,
                "REFERENCE_NOT_FOUND",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (amount.longValue() != ref.amountVnd()) {
            return decided(
                raw,order,amount,currency,status,
                "AMOUNT_REFERENCE_MISMATCH",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        if (!status.equals(ref.status())) {
            return decided(
                raw,order,amount,currency,status,
                "STATUS_REFERENCE_MISMATCH",
                "HOLD_BUSINESS_REVIEW"
            );
        }

        boolean changed =
            !Objects.equals(raw.orderIdRaw(),order)
            || !Objects.equals(
                raw.amountRaw(), Long.toString(amount))
            || !Objects.equals(raw.currencyRaw(),currency)
            || !Objects.equals(raw.statusRaw(),status);

        return decided(
            raw,order,amount,currency,status,
            "ELIGIBLE_VERIFIED",
            changed ? "AUTO_FIXED" : "ACCEPT_UNCHANGED"
        );
    }

    static List<Decision> evaluateAll(
        List<Raw> input, Map<String,Reference> refs
    ) {
        Set<String> uniqueRawIds = new HashSet<>();
        Map<String,List<Raw>> byEvent = new HashMap<>();
        Map<String,Set<String>> businessEvents =
            new HashMap<>();

        for (Raw raw : input) {
            if (raw.rawId() == null
                || !uniqueRawIds.add(raw.rawId())) {
                throw new IllegalArgumentException(
                    "Missing or duplicated physical raw ID");
            }
            if (raw.sourceEventId() == null
                || raw.sourceEventId().isBlank()) {
                throw new IllegalArgumentException(
                    "Missing source event ID");
            }

            byEvent.computeIfAbsent(
                raw.sourceEventId(),
                ignored -> new ArrayList<>()
            ).add(raw);

            String order = outerAsciiTrim(raw.orderIdRaw());
            if (order != null) {
                businessEvents.computeIfAbsent(
                    order,ignored -> new HashSet<>()
                ).add(raw.sourceEventId());
            }
        }

        Map<String,String> firstByEvent =
            new HashMap<>();
        Set<String> conflictEvents = new HashSet<>();

        for (Map.Entry<String,List<Raw>> entry :
                byEvent.entrySet()) {
            List<Raw> attempts = entry.getValue();
            attempts.sort(
                Comparator.comparing(Raw::receivedAt)
                    .thenComparing(Raw::rawId)
            );
            Raw first = attempts.get(0);
            firstByEvent.put(
                entry.getKey(),first.rawId());

            for (Raw attempt : attempts) {
                if (!samePayload(first,attempt)) {
                    conflictEvents.add(entry.getKey());
                }
            }
        }

        List<Decision> output = new ArrayList<>();
        for (Raw raw : input) {
            output.add(evaluateOne(
                raw,refs,conflictEvents,
                firstByEvent,businessEvents
            ));
        }
        output.sort(Comparator.comparing(
            d -> d.raw().rawId()
        ));
        return output;
    }

    static void report(List<Decision> results) {
        Map<String,Integer> counts = new TreeMap<>();
        Set<String> acceptedOrders = new HashSet<>();
        long amountSum = 0;

        for (Decision d : results) {
            System.out.printf(
                Locale.ROOT,
                "%s reason=%s disposition=%s%n",
                d.raw().rawId(),
                d.reason(), d.disposition()
            );
            counts.merge(
                d.disposition(),1,Integer::sum);

            if (d.disposition().equals("AUTO_FIXED")
                || d.disposition().equals(
                    "ACCEPT_UNCHANGED")) {
                if (!acceptedOrders.add(
                        d.candidateOrder())) {
                    throw new IllegalStateException(
                        "Duplicate published order");
                }
                amountSum = Math.addExact(
                    amountSum, d.candidateAmountVnd()
                );
            }
        }

        System.out.println("raw=" + results.size());
        System.out.println("decisions=" + counts);
        System.out.println(
            "accepted_orders=" + acceptedOrders.size()
            + " accepted_amount_vnd=" + amountSum
        );

        if (results.size() != 16
            || counts.getOrDefault("AUTO_FIXED",0) != 5
            || counts.getOrDefault(
                "ACCEPT_UNCHANGED",0) != 2
            || counts.getOrDefault(
                "HOLD_BUSINESS_REVIEW",0) != 8
            || counts.getOrDefault(
                "SKIP_IDENTICAL_REPLAY",0) != 1
            || counts.getOrDefault("HOLD_CONFLICT",0) != 0
            || acceptedOrders.size() != 7
            || amountSum != 2020000) {
            throw new IllegalStateException(
                "Golden totals do not match");
        }
    }

    public static void main(String[] args) {
        List<Raw> raw = sampleRaw();
        Map<String,Reference> refs = reference();
        List<Decision> evaluated = evaluateAll(raw,refs);
        report(evaluated);

        // Second test: changed payload with same event ID.
        List<Raw> withConflict = new ArrayList<>(raw);
        for (int i = 0; i < withConflict.size(); i++) {
            Raw r = withConflict.get(i);
            if (r.rawId().equals("R13")) {
                withConflict.set(i,new Raw(
                    r.rawId(),r.sourceEventId(),
                    r.orderIdRaw(),"151000",
                    r.currencyRaw(),r.statusRaw(),
                    r.receivedAt()
                ));
            }
        }

        List<Decision> conflicts =
            evaluateAll(withConflict,refs);
        for (String id : List.of("R02","R13")) {
            String decision = conflicts.stream()
                .filter(d -> d.raw().rawId().equals(id))
                .findFirst().orElseThrow().disposition();
            if (!decision.equals("HOLD_CONFLICT")) {
                throw new IllegalStateException(
                    "Conflicting event leaked: " + id
                );
            }
        }
        System.out.println(
            "conflicting EVT002 => both HOLD_CONFLICT");
    }
}
~~~

### 18.2. Java Outputs That Must Match SQL

~~~text
R01 ELIGIBLE_VERIFIED AUTO_FIXED
R02 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R03 ELIGIBLE_VERIFIED AUTO_FIXED
R04 AMOUNT_FORMAT_NOT_IN_CONTRACT HOLD_BUSINESS_REVIEW
R05 NEGATIVE_AMOUNT HOLD_BUSINESS_REVIEW
R06 MISSING_AMOUNT HOLD_BUSINESS_REVIEW
R07 ELIGIBLE_VERIFIED AUTO_FIXED
R08 UNSUPPORTED_CURRENCY HOLD_BUSINESS_REVIEW
R09 UNRECOGNIZED_STATUS HOLD_BUSINESS_REVIEW
R10 AMOUNT_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R11 STATUS_REFERENCE_MISMATCH HOLD_BUSINESS_REVIEW
R12 ELIGIBLE_VERIFIED AUTO_FIXED
R13 IDENTICAL_REPLAY SKIP_IDENTICAL_REPLAY
R14 ELIGIBLE_VERIFIED AUTO_FIXED
R15 ELIGIBLE_VERIFIED ACCEPT_UNCHANGED
R16 REFERENCE_NOT_FOUND HOLD_BUSINESS_REVIEW

raw=16
decisions={ACCEPT_UNCHANGED=2, AUTO_FIXED=5,
           HOLD_BUSINESS_REVIEW=8, SKIP_IDENTICAL_REPLAY=1}
accepted_orders=7 accepted_amount_vnd=2020000
conflicting EVT002 => both HOLD_CONFLICT
~~~

Ordering of reasons by `raw_id` is deterministic; `TreeMap` prints dispositions sorted by key. The conflict experiment runs on an **in-memory copy** without mutating the original raw dataset.

### 18.3. Java and SQL Share the Exact Same Contract

- Event ID stays intact; raw ID is unique; replay is skipped only after confirming no conflicting payload variants exist.
- Business order ID is text, trimmed of outer ASCII spaces and matched against `^O[0-9]{3}$`.
- Amount is 1–12 ASCII digits, non-negative integer; never strips grouping separators or currency codes.
- Currency is uppercased and accepts only VND.
- Canonical status is `PAID`/`PENDING`/`CANCELLED`; alias `CANCELED` is approved.
- `PAID` requires `amount > 0`, `CANCELLED` requires `amount = 0`; `PENDING` never auto-flips to `PAID`.
- Reference amount/status must match; if missing, HOLD.
- `AUTO_FIXED` occurs only after all checks pass and raw != canonical.
- Accepted sum adds each logical order once; duplicate accepted orders throw an error.
- Source-event conflicts hold the whole group rather than using last-arrival-wins.

### 18.4. Limitations of the Demo Program

The program loads a full snapshot in RAM and does not process an unbounded stream; it omits transactional publishing, source watermarks, reference unavailability, correction versions, approval workflows, and user access control. Real deployments need a **durable idempotency store**, checkpoints, concurrency control, and transactions/outbox; never rely on an in-JVM `Map` as the sole cross-batch replay guard.

Additionally, `Long.valueOf` is safe only when grammar/length bounds guarantee no overflow; the demo caps at 12 digits so it is safe. For decimal amounts or currency conversion, use decimal types and approved rounding rules.

## 19. Integrating into `DATA_QUALITY` Pipelines and Separating Responsibilities

### 19.1. Proposed Architecture

~~~text
[Raw ingestion + source manifest]
  -> [Schema/contract check]
  -> [Idempotency/replay/conflict]
  -> [Canonical candidate]
  -> [All validation/accuracy/consistency rules]
  -> [Disposition and evidence]
       | Accepted -> [Idempotent canonical publish]
       | Business HOLD -> [Quarantine + owner workflow]
       | Technical error -> [Retry with bounded backoff]
       | Replay -> [Audit, no downstream side effect]
  -> [Reconciliation + SLI/SLO + alerts]
  -> [Corrections -> Re-evaluate -> Versioned restatement]
~~~

### 19.2. Mandatory Boundaries

- **Raw layer:** never modifies received content; adds only lineage metadata.
- **Evaluation layer:** every rule emits PASS/FAIL/UNKNOWN/ERROR and a candidate.
- **Decision layer:** use-case policy decides accept/hold/skip.
- **Business review layer:** authorized reviewers approve, fix sources, resolve conflicts.
- **Publication layer:** only accepted or authorized corrections; idempotent.
- **Observation layer:** measures raw/held/replayed/published, not just accepted.

If **reference evaluation fails**, publication must not be marked PASS. If a **business override** occurs, it must go through audited approvals and downstream recomputation rather than forging the initial source event.

### 19.3. A/B or Shadow Policy Before Promoting to Auto-Fix

To promote a `REVIEW` defect class to `AUTO_SAFE`:

1. Run the new policy in **shadow mode** without altering publications.
2. Compare candidates against business conclusions and golden corpora.
3. Measure false acceptance on CDEs, not just auto-fixed rate.
4. Check results across multiple source versions and locales.
5. Assess impacts on completeness, accuracy, consistency, and uniqueness.
6. Restrict the change by source/effective date and approver authority.
7. Maintain rollback, audit, and restatement procedures if the new policy misfires.

Never "loosen parsers" across all history just to match more raw records without source-specific semantics.

## 20. Common Design Pitfalls

| Pitfall | Harm | Right practice |
|---|---|---|
| Replacing NULL with 0 | Turns missing into fake business values | Keep MISSING, verify source |
| Stripping grouping separators on all amounts | Wrong locale/scale or accepts malformed numbers | Source-specific grammar + tests |
| `ABS(amount)` on negative numbers | Turns refunds/sign bugs into positive sales | HOLD and verify event type |
| Uppercasing/mapping enums globally | Merges distinct business statuses | Versioned approved aliases |
| Changing USD to VND because number matches reference | Wrong monetary unit and totals | Approved FX/as-of/rounding |
| Copying reference amount into raw | Hides producer bugs, corrupts lineage | Evidenced correction, immutable raw |
| Treating reference timeout as `NOT_FOUND` | Blames data for service outages | `ERROR_EVALUATING`/`RETRY_TECHNICAL` |
| Treating `NOT_FOUND` as proven source error | Reference snapshot may be incomplete | HOLD and check coverage/as-of |
| Auto-changing `PENDING` to `PAID` | Loses business history, breaks event-time | Versioned lifecycle reconstruction |
| `SELECT DISTINCT` to drop duplicates | Destroys replay/conflict evidence | Compare payload/source event ID with audit |
| Picking the latest timestamped record | Arrival order does not prove correctness | Source revision/sequence contract |
| Deduping source ID without business key check | Multiple events can double-record an order | Grain/contract and business-key conflicts |
| Hiding HOLDs from all dashboards | Errors vanish from denominators | Report raw, hold, replay, accepted separately |
| Treating `AUTO_FIXED` as modifying source raw | Corrupts provenance | Separate raw/candidate/published |
| Publishing on one rule PASS | Amount may still mismatch ledger | All required gates must PASS |
| Generic reason `INVALID` | Cannot route tickets to the right owner | Stable reason codes + full rule failures |
| Storing only the primary reason | Masks co-occurring violations | Per-rule result table |
| Omitting source/reference versions | Decisions unreproducible | Snapshots, cutoffs, rule versions |
| Re-publishing accepted on batch rerun | Double-counts revenue | Idempotency store and transactional writes |
| `ON CONFLICT DO NOTHING` on differing payloads | Swallows conflicts | Compare approved versions/payloads first |
| Adjusting thresholds to boost auto-fix rate | Masks business risk | Change approvals and backtests |
| Measuring auto-fix rate without false acceptance | Incentivizes corrupting data | Audit precision, critical incidents |
| Quarantine without owner/SLA | HOLDs abandoned | Triage and escalation |
| Ignoring downstream impacts | Source fixed yet KPIs stay stale | Recompute/reconcile |
| Ignoring expected manifest | Accepted subset looks artificially complete | Independent completeness |
| Uncontrolled access to evidence | Leaks sensitive data | Access control and retention |

### 20.1. Critical Mistake: Measuring Validity Only After Filtering

If a dashboard looks only at the 7 accepted records and claims "100% valid records", that statement **is true only of the filtered subset**. Across 16 raw deliveries, 8 business HOLDs, one identical replay, and multiple inconclusive source issues remain.

To assess **source validity**, define the raw population clearly; to assess **canonical output quality**, measure the accepted set while explicitly labeling it as post-gate. These two rates are different.

### 20.2. Critical Mistake: Semantic Changes Labeled as "Normalize"

Example wrong auto-fix:

~~~text
Raw: status=PENDING, amount=450000
Reference: status=PAID, amount=450000

Wrong "normalization":
    status = reference.status  # PAID

Correct classification:
    STATUS_REFERENCE_MISMATCH
    HOLD_BUSINESS_REVIEW
    preserve raw, request event-time evidence
~~~

Changing lifecycle state is a **business decision**, even if technically it is a single string assignment.

## 21. Worked Practice Exercises

### Exercise A — Distinguishing Representation Fixes from Business Fixes

Given four values:

~~~text
" vnd "
" 120000 "
"1.200.000"
NULL
~~~

**Task:** which values may be auto-normalized in a VND-only source under the lesson's contract?

**Solution:** `" vnd " → "VND"` and `" 120000 " → 120000` can form **`AUTO_SAFE_CANDIDATE`**. `"1.200.000"` violates grammar; `NULL` is not zero. Both require HOLD absent new evidence/contract. For the first two candidates, publish only if all other rules and references PASS.

### Exercise B — Choosing Disposition for R07

R07 has `amount=0`, `currency=VND`, raw status `canceled`, and reference `amount=0`, `status=CANCELLED`.

**Solution:** Under a source-specific approved alias, normalize to `CANCELLED`, pass cross-field and reference checks → **`AUTO_FIXED`**. If the alias were unapproved by that source, it must HOLD; the same string can carry a different meaning in another source.

### Exercise C — Missing Amount Even Though Reference Exists

R06 has `amount=NULL`; reference says `60000 VND`.

**Task:** may `NULL` be replaced with `60000` and raw declared valid?

**Solution:** No. `NULL` is missing source evidence. If the business issues a verified correction, publish the versioned correction while preserving raw `NULL`; never pretend the original producer sent 60000.

### Exercise D — Wrong Currency Despite Matching Numeric Amount

R08 sends `amount=180000`, `currency=USD`; reference `amount=180000 VND`.

**Solution:** **`HOLD_BUSINESS_REVIEW/UNSUPPORTED_CURRENCY`**. Never swap USD→VND or treat equal raw numbers as equal monetary value. Requires currency contract, FX/as-of, or source correction.

### Exercise E — Parsing Does Not Guarantee Accuracy

R10 raw `amount=320000`, reference `300000`, valid status/currency.

**Task:** can validity and accuracy differ, and what is the monetary difference?

**Solution:** Yes. Format/domain pass, yet **accuracy mismatch**. Difference = **+20,000 VND**. Classify HOLD; never auto-overwrite source or reference.

### Exercise F — Identical Replay

R02 and R13 share source event ID `EVT002` and all four raw payload fields.

**Solution:** R02 is **`ACCEPT_UNCHANGED`** if all checks PASS; R13 is **`SKIP_IDENTICAL_REPLAY`**. Both raw rows stay stored, yet only one side effect publishes.

### Exercise G — Conflicting Replay

Keep `EVT002` for R02/R13, changing R13's amount to `151000`.

**Solution:** `payload_variants > 1`, so **both R02 and R13 become `HOLD_CONFLICT`** in the jointly evaluated snapshot. Never pick whichever matches reference or arrived last. If R02 already published earlier, open an incident and evaluate correction/restatement.

### Exercise H — One Logical Order with Two Source Event IDs

`EVT100` and `EVT101` both declare the **final state** of order `O020` in one snapshot with different amounts.

**Solution:** Under a **one final event/order** contract, this is `BUSINESS_KEY_CONFLICT` and must HOLD. If the source is a **CDC lifecycle**, multiple events/order may be legitimate; apply source revisions/sequences and state reconstruction rather than mechanically applying the demo rule.

### Exercise I — Status `PENDING` vs. Reference `PAID`

R11 status `PENDING`; reference status `PAID`, both amounts `450000`.

**Task:** may `PENDING` be auto-changed to `PAID` because the amounts match?

**Solution:** **No.** Business statuses differ. Verify as-of/cutoff, event-time sequence, reference source, and corrections. Classify as `STATUS_REFERENCE_MISMATCH`.

### Exercise J — State Counting and Reconciliation

The dataset has 16 raw rows, 5 `AUTO_FIXED`, 2 `ACCEPT_UNCHANGED`, 8 `HOLD_BUSINESS_REVIEW`, and 1 `SKIP_IDENTICAL_REPLAY`.

**Solution:** \(5+2+8+1=\mathbf{16}\). Accepted = **7 deliveries**; 7 distinct orders. The `SKIP` row must not be added to revenue a second time. HOLD rows remain part of the raw audit.

### Exercise K — Accepted Total Amount Reconciliation

Amounts of the seven accepted orders: 120000, 150000, 250000, 0, 400000, 500000, 600000 VND.

**Solution:** Sum = **2,020,000 VND**. Do not call this complete source revenue: unresolved HOLDs remain and an independent expected manifest is missing.

### Exercise L — Auto-Fix Rate Is Not Accuracy

A dashboard reports 5/16 raw records were `AUTO_FIXED`.

**Solution:** Auto-fix rate = **31.25%** of physical deliveries. It measures policy-approved representation normalizations; it is not error probability, accuracy, or fully verified source rate. Conduct sample audits, check false acceptance, and reconcile against sources of truth.

### Exercise M — `REFERENCE_UNAVAILABLE` vs. `REFERENCE_NOT_FOUND`

Looking up `O016` hits a reference API timeout. Another time, the API works on a finalized snapshot and `O016` is absent.

**Solution:** Timeout → **`REFERENCE_UNAVAILABLE/ERROR_EVALUATING`**, technical retry. Healthy reference genuinely lacking the key → **`REFERENCE_NOT_FOUND`**, business HOLD or pending policy. Never conflate the two.

### Exercise N — Choosing Authorized Roles to Fix

An engineer sees R10 disagrees with reference and directly edits raw amount `320000` to `300000` to "sync".

**Solution:** Invalid without source evidence, business authority, and audit. Source/reference owners must verify, emit a versioned correction event, revalidate, and check downstream. Someone fixing parsers does not automatically hold authority to approve settlement amounts.

### Exercise O — Overly Permissive Parser

An engineer changes the grammar check to "strip every non-digit character" to boost parse rates. Strings `"12-34"`, `"1..200.000"`, and `"A50000"` turn into numbers.

**Solution:** This is a **lossy semantic distortion**, not safe parsing. Enforce exact grammar per locale/source contract; malformed inputs must stay FAIL/HOLD. Never strip unexpected characters with regex and declare data valid.

### Exercise P — Late Correction and History

R16 lacks a reference at cutoff; two hours later the reference adds `O016 amount=700000 PAID`.

**Solution:** Do not erase the earlier HOLD trail. Record when reference completed, the new snapshot/reference version, **re-evaluate R16**, publish correction if all gates PASS, and retain both **as-was-known** and **restated** views. Track timeliness/SLA and downstream impacts separately.

### Exercise Q — SLOs and the Risk of "Auto-Fix as Much as Possible"

A team raises `AUTO_FIXED` from 30% to 90% by replacing missing amounts with the median. Which KPIs prove real improvement?

**Solution:** A high auto-fix rate **does not** prove improvement. Measure **verified auto-fix precision**, false acceptance, confirmed monetary errors, evidence coverage, unresolved critical HOLDs, downstream reconciliation, auditing, and business impact. Sources must fix missing data or supply evidenced corrections.

## 22. Golden Tests and Deployment Checklist

### 22.1. SQL–Java Golden Test Vectors

| Test | Input | Expected result |
|---|---|---|
| Trim amount and order key | R01 | AUTO_FIXED |
| Uppercase currency VND | R03 | AUTO_FIXED |
| Approved status alias | R07 canceled | AUTO_FIXED |
| Already canonical | R02 | ACCEPT_UNCHANGED |
| Dotted amount outside grammar | R04 | AMOUNT_FORMAT_NOT_IN_CONTRACT |
| Negative amount | R05 | NEGATIVE_AMOUNT, HOLD |
| Missing amount | R06 | MISSING_AMOUNT, never 0 |
| Wrong currency | R08 USD | UNSUPPORTED_CURRENCY |
| Unknown status | R09 | UNRECOGNIZED_STATUS |
| Amount differs from ledger | R10 | AMOUNT_REFERENCE_MISMATCH |
| Status differs from ledger | R11 | STATUS_REFERENCE_MISMATCH |
| Reference missing | R16 | REFERENCE_NOT_FOUND |
| Identical replay | R13 like R02 | SKIP_IDENTICAL_REPLAY |
| Conflicting replay | R13 amount 151000 | Both R02 and R13 HOLD_CONFLICT |
| Different events, same final order | Two event IDs on same order | BUSINESS_KEY_CONFLICT |
| Raw count conservation | 16 physical deliveries | 5+2+8+1=16 |
| Accepted count | Accepted subset | 7 distinct orders |
| Accepted amount | Seven orders | 2,020,000 VND |
| Unavailable reference | Service timeout | ERROR_EVALUATING, no publish |
| No source manifest | Unknown expected universe | Completeness UNKNOWN |
| Invalid source event ID | Missing ID | Never auto-publish/skip |
| Duplicate raw ID | Two identical physical IDs | Block or conflict |
| Long overflow | Amount/sum exceeds range | No silent wrap |
| Rerun same snapshot | Fixed rule/ref/source versions | Identical decisions/sums |
| Retry publish | Same event/version | No extra side effects |
| Late correction | Authorized revision | Retain previous + restated |
| Out-of-order event | Status PENDING/PAID | Evaluate as-of, never last-arrival-wins |
| Hold is visible | Raw excluded from published | Audit and backlog retain record |
| Unauthorized override | Missing approval | Publication BLOCK |
| Changed alias mapping | New source contract | Golden tests + version |

### 22.2. Production Checklist

- [ ] Declared **source-specific contract**, business grain, event ID, unit, schema, and reference versions.
- [ ] Raw preserved immutably with provenance, checksum/trace, and proper retention.
- [ ] Every rule emits **PASS/FAIL/UNKNOWN/ERROR**, reason, and owner.
- [ ] Distinguished **technical retry**, **business HOLD**, and **source conflict**.
- [ ] `AUTO_SAFE` uses only **deterministic, meaning-preserving, approved** transforms; never auto-imputes CDEs.
- [ ] Never strips monetary grouping separators or switches locales without a verified source grammar.
- [ ] Never implicitly turns NULL to 0, negative to positive, or one currency to another.
- [ ] Approved aliases carry source/version/effective time and regression tests.
- [ ] Source event IDs and business keys are checked **at the right grain**.
- [ ] Exact replays create zero new downstream side effects.
- [ ] Payload conflicts are HELD, never resolved by unsupported last-arrival-wins.
- [ ] Canonical candidates stay separated from published values.
- [ ] Reference checks enforce 1:1 cardinality, snapshot completeness, validity-as-of, and source authority.
- [ ] Never treat reference timeouts as reference not found.
- [ ] Never overwrite source values with reference on accuracy mismatch.
- [ ] All hard gates cover format, domain, cross-field, accuracy, uniqueness, and evidence coverage.
- [ ] HOLD records preserve raw, reasons, rule version, owner, SLA, evidence, and lifecycle history.
- [ ] Business corrections carry approval, source of truth, version, and effective date.
- [ ] Publication uses transactions/idempotency/outbox and concurrency control.
- [ ] Corrections/replays never erase history; preserve **as-was-known** and **restated**.
- [ ] Dashboards measure raw/expected/published/HOLD/replayed/unknown with explicit denominators.
- [ ] Golden tests cover SQL–Java parity, malformed inputs, duplicates/conflicts, missing references, and source outages.
- [ ] SLOs cover false acceptance, resolution latency, critical HOLDs, and correction propagation.
- [ ] CDE/financial/legal data have dedicated policy and permission gates, never skipped for auto-fix rates.
- [ ] Post-processing reconciliation covers **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## Key Takeaways

- **Safe auto-fixing differs from guessing true values.** Trimming/casing/aliases are automatic only when permitted by contract and all other rules PASS; never auto-fix missing amounts, negative signs, currencies, statuses, or unverified mismatches.
- **Raw and candidates must remain separate.** Originals are immutable; only `AUTO_FIXED` and `ACCEPT_UNCHANGED` qualify to publish, while HOLD/CONFLICT/REPLAY follow dedicated workflows and audits.
- **Identical replays must skip side effects; conflicting payloads must HOLD.** Never erase evidence or arbitrarily pick the latest arrival.
- **In the example:** 16 physical deliveries → **5 `AUTO_FIXED`, 2 `ACCEPT_UNCHANGED`, 8 `HOLD_BUSINESS_REVIEW`, 1 `SKIP_IDENTICAL_REPLAY`**; the seven accepted orders total **2,020,000 VND**. Never mistake that sum for complete source revenue.
- Reliable invalid-data handling needs **source contracts, reason classification, references, business verification, idempotent publishing, correction versioning, SLOs, monitoring, and controls across all six `DATA_QUALITY` dimensions**.
