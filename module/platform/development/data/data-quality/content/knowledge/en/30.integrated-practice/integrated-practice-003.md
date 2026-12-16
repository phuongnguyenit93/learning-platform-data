# Data Profiling and Impact-Prioritized Issue Register

A system receives **13 data deliveries** from an order source. The dashboard shows 12 unique records, making it look like only one record is missing relative to total deliveries. However, the source confirmed there must be **14 business events** in the processing window: in reality **two events have not yet arrived**, one event arrived **after cutoff**, two events have **reconciliation ledger discrepancies**, two events share one **business key**, and several fields are missing or violate rules. If the issue list is ranked solely by **error row count**, the team might fix a minor status field before realizing settlement data is at risk.

The lesson **"Data Profiling and Impact-Prioritized Issue Register"** belongs to the **Integrated Practice** chapter of the **DATA_QUALITY** module. Its goal is not to collect a few null rates and compute a generic score, but to connect capabilities: **data profiling**, rule definition, measuring **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, anomaly detection, quarantining bad records, source–target reconciliation, pipeline monitoring, and managing an issue register using **SQL and Java**.

All events, monetary amounts, source names, and thresholds below are **synthetic learning fixtures**. Monetary impact values are bounded examples, **not confirmed losses**. Sample code uses **PostgreSQL 15+** and **Java 17**, with expected outputs and exercises to practice in an isolated environment. Authoring this lesson did not run the dedicated QA phase of STEP 6.

> **Central Principle:** Data profiling answers **"What does the data actually look like, and how strong is the evidence?"**; an issue register answers **"Where is the defect, who is impacted, in what order should it be handled, and what criteria prove it is fixed?"**. Number of rule violations, number of affected events, count of missing source events, and total money at risk are **four distinct quantities**.

## 1. Learning Objectives and Deliverables

After this lesson, learners can:

1. Establish the **observation unit (grain)** for delivery attempts, canonical source events, business entities, rule observations, and published facts.
2. Build a **profile of structure, missingness, value domains, distributions, diversity, keys, freshness, and reference reconciliation** with transparent denominators.
3. Verify completeness using an **independent manifest**, rather than taking observed counts as expected.
4. Distinguish **a retry with the same event ID/payload** from **two different event IDs sharing one business key**.
5. Build data quality rules returning `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, or `ERROR`, alongside evidence and measurement state.
6. Compute exact **96 evaluations = 86 PASS + 9 FAIL + 1 UNKNOWN** on the 12 events × 8 rules fixture.
7. Derive **7 unique quarantined events** and **5 accepted events**, without confusing 9 FAIL occurrences with 9 bad records.
8. Measure **source completeness 12/14**, **source on-time 11/14**, count-based missing source events, and late-delivery causes.
9. Compare records against an **evidenced reference/ledger snapshot**, never turning a wrong-unit currency into "accuracy PASS."
10. Distinguish **anomalous distributions needing investigation** from **evidenced rule violations**.
11. Create an **issue register** with fingerprint, scope, impacted IDs, hypothesized cause, impact, evidence confidence, owner, SLA, action, status, and closure check.
12. Prioritize with policy: **consumer risk, blast radius, urgency, and uncertainty**, never count-only.
13. Avoid **double counting** when one event violates multiple rules or one incident appears across multiple metrics.
14. Compute **absolute ledger delta** and **gross value potentially affected** explicitly, never presenting them as monetary loss.
15. Write PostgreSQL queries for profiling, uniqueness checks, expected-vs-observed, rule counts, reconciliation, and issue scoring.
16. Write Java 17 code for canonicalization, profiling, typed rules, source metrics, decisions, issue ranking, and fact parity.
17. Design tests, response runbooks, and closure criteria for a remediation cycle.
18. Communicate findings to Source Owners, Finance Consumers, Data Stewards, Engineering, and on-call from the same evidence bundle.

**Expected deliverables** of this practical lesson:

- A **profile report** with population/denominators, measurement timestamp, evidence sources, and limitations.
- A **rule-results table** at grain `(sourceSnapshot,eventId,ruleId,ruleVersion)`.
- A **source reconciliation report** by partition and cutoff.
- An **event disposition table**: accepted, quarantined, or pending.
- A **prioritized issue register**, with each issue assigned an owner and remediation proof.
- A **consumer readiness decision** with rationale; never based solely on a "good quality score."

## 2. Case Study: Order Source Feeding Finance Reconciliation

Suppose a simulated organization has an `ORDER_API` source for tenant `T1` emitting `SALE_CONFIRMED` events. The settlement pipeline receives data by business window, checks schema and business rules, reconciles against **ledger-R1**, and moves valid events into candidate facts.

**Fixture contract**:

```text
module/service               DATA_QUALITY
tenant/source                T1 / ORDER_API
event kind                   SALE_CONFIRMED
source snapshot              orders-W0-v1
reference snapshot           ledger-R1-verified
rule catalog                 dq-profile-v1
business event window        [2026-12-10T10:00:00Z,
                              2026-12-10T10:12:00Z)
receipt cutoff               2026-12-10T10:20:00Z
evaluation as-of             2026-12-10T10:30:00Z
timezone of all timestamps   UTC (Instant)
currency expectation         VND
money representation         integer minor units;
                              fixture: 1 minor=1 VND

source manifest              manifest-W0-v1
manifest state               CLOSED + VERIFIED
partition P0 expected        7 unique events
partition P1 expected        7 unique events
expected TOTAL               14 unique events

delivery attempts            13
canonical events             12
same-ID identical retry       1 (E008)
payload identity conflicts    0
observed P0/P1                7/5
on-time P0/P1                 7/4
observed by as-of            12
observed by cutoff           11
```

The manifest **guarantees only counts per partition**, without listing all expected IDs. Therefore, we can conclude **P1 still has two unreceived events as of evaluation time**, yet **cannot invent their IDs, amounts, or customers**.

### 2.1. Distinguishing Three Kinds of "Records"

```text
Transport/delivery attempt:
  D008   eventId E008 first received 10:07:30Z
  D008R  eventId E008 retry received 10:19:00Z
       ↓ identity/payload check
Canonical source event:
  E008   exactly one business event occurrence
       ↓ 8 rule evaluations
Rule observations:
  8 results for E008
       ↓ disposition
Accepted fact:
  at most one logical fact for E008
```

If you use the 13 raw attempts as the denominator for all metrics, a retry gets counted twice. If you apply `DISTINCT event_id` before checking payload conflicts, you can mask cases where the same ID carries **different content**. The right flow is **check conflicts, retain all attempts, then canonicalize under control**.

## 3. Standard Fixture: 12 Unique Events

Events `E001…E012` have `eventAt` at `10:00Z…10:11Z`, within the half-open window `[10:00,10:12)`. `E001…E007` are in `P0`; `E008…E012` are in `P1`. By default, receipt occurs 30 seconds after event time. Specifically, `E011` arrives at `10:25Z` (**late**); `E012` arrives **right at cutoff `10:20Z`**. `E008` has an identical retry at `10:19Z`, while its first receipt remains `10:07:30Z`.

| Event ID | Part | Order | Customer | Status | Currency | Amount | Characteristics |
|---|---|---|---|---|---|---:|---|
| E001 | P0 | O001 | C001 | CAPTURED | VND | 12.000 | Valid |
| E002 | P0 | O002 | C002 | CAPTURED | VND | 20.000 | Valid |
| E003 | P0 | O003 | **NULL** | CAPTURED | VND | 15.000 | Missing customer |
| E004 | P0 | O004 | C004 | CAPTURED | VND | **0** | Invalid amount; ledger shows 30.000 |
| E005 | P0 | O005 | C005 | **UNKNOWN_STATUS** | VND | 9.000 | Status outside domain |
| E006 | P0 | O006 | C006 | CAPTURED | **USD** | 7.500 | Wrong currency vs VND contract |
| E007 | P0 | **O007** | C007 | CAPTURED | VND | **500.000** | Duplicate business key with E012; ledger shows 480.000 |
| E008 | P1 | O008 | C008 | CAPTURED | VND | 25.000 | Valid, has delivery retry |
| E009 | P1 | O009 | C009 | CAPTURED | VND | 40.000 | Valid |
| E010 | P1 | O010 | C010 | CAPTURED | VND | 60.000 | Valid |
| E011 | P1 | O011 | C011 | CAPTURED | VND | **300.000** | Received 10:25Z, after cutoff |
| E012 | P1 | **O007** | C012 | CAPTURED | VND | **7.000** | Duplicate business key with E007; received right at cutoff |

**Unit warning:** E006 has raw amount 7.500 **USD**; it cannot be added into the VND total or converted at a guessed FX rate. Currency/contract and reference authority must be clarified first.

### 3.1. Where Can the Ledger Verify Accuracy?

Snapshot `ledger-R1-verified` provides one reference amount per **source event ID** for **the 11 VND events**. For:

- E004: source amount **0 VND**, ledger amount **30.000 VND**.
- E007: source amount **500.000 VND**, ledger amount **480.000 VND**.
- The other nine VND events: reference amount matches source amount.
- E006: currency USD violates the VND contract → **accuracy UNKNOWN due to unconfirmed unit/appropriate reference**, never compare 7.500 numerically against VND amounts.

**Accuracy can only be verified when a trusted reference exists**, with matching effective-time/identity and identical units. A ledger mismatch is a **proven discrepancy against the reference**; it does not by itself prove the producer is the root cause.

### 3.2. Time Windows and Cutoff

```text
business window: [10:00Z,10:12Z)
   E001 at 10:00Z  → inside
   E012 at 10:11Z  → inside
   at 10:12Z       → outside (exclusive end)

receipt cutoff inclusive: 10:20Z
   E012 received 10:20:00Z → on-time
   E011 received 10:25:00Z → late

evaluation as-of: 10:30Z
   E011 is observed by as-of,
   but historical on-time remains FAIL.
```

Never use current system time as the fixture cutoff, and never rewrite historical on-time status merely because an event arrived later. Use `Clock.fixed` in Java tests and explicit-offset `TIMESTAMPTZ` in SQL.

## 4. Data Profiling Model: What to Measure and With Which Denominator?

**Data profiling** is not a single `COUNT(*)` query. You must specify grain, population, canonicalization method, grouping, query limits, and evidence.

| Profiling Group | Question | Metric / Output |
|---|---|---|
| Structure/schema | Which columns exist, with what types? | Type/schema drift, parse errors |
| Completeness | Are required fields and sources complete? | Missing fields, manifest coverage |
| Validity | Do values fit allowed domains/ranges? | Invalid amount/status/currency |
| Accuracy | Do values match an authoritative reference? | Mismatched IDs, absolute deltas, unknown |
| Consistency | Are units, statuses, and source–target aligned? | Currency contracts, cross-table parity |
| Uniqueness | Are canonical/business keys duplicated? | Distinct IDs, conflict groups |
| Timeliness | Did data meet cutoff/freshness? | First receipt vs cutoff, latency |
| Distribution | Any anomalies in groups/values? | Min/p50/p90/max, null/skew, candidate anomalies |
| Operational evidence | Did measurement run completely? | Required check coverage, monitor health |
| Consumer readiness | Who can safely use this snapshot? | Hard gates, accepted-fact parity |

Every metric requires: `populationId`, `sourceSnapshotId`, `asOf`, `ruleVersion`, `measurementState`, **numerator and denominator**, plus `evidenceRef`. A "99%" rate without knowing the expected population or whether NULL/UNKNOWN were excluded is misleading.

## 5. Delivery-Level Profile: Attempts, Canonical Events, and Conflicts

First determine how many logical events exist:

```text
raw delivery attempts                 13
distinct source event IDs             12
extra attempts relative to IDs         1
same-ID/same-payload retries           1
same-ID/conflicting-payload groups     0
distinct business keys                11
business-duplicate groups              1
business-duplicate affected events     2
```

Distinguish:

1. **Transport retry:** D008 and D008R share `eventId=E008` and identical business payload; only the *redelivery* timestamp differs. They do not create a new sale.
2. **Payload identity conflict:** same `eventId` with differing payloads; requires quarantine/incident, **never auto-pick latest**.
3. **Business duplicate:** E007 and E012 have **different event IDs** yet share business key `(T1,ORDER_API,O007,SALE_CONFIRMED)`. Since the contract allows only one `SALE_CONFIRMED` per business key, **both FAIL** until correction authority resolves them.

Never include the 13 transport attempts in the numerator/denominator of rule-level metrics over 12 canonical events.

## 6. Source Completeness Profile: Expected Cannot Be Derived From Observed

The source manifest verified **P0=7, P1=7**. Observed:

| Partition | Expected | Observed as-of | By cutoff | Missing as-of | Missed cutoff |
|---|---:|---:|---:|---:|---:|
| P0 | 7 | 7 | 7 | 0 | 0 |
| P1 | 7 | **5** | **4** | **2** | **3** |
| **Total** | **14** | **12** | **11** | **2** | **3** |

As-of completeness:

\[
\frac{12}{14}\times100 = 85.7143\%.
\]

On-time completeness:

\[
\frac{11}{14}\times100 = 78.5714\%.
\]

The **3** missed-cutoff count consists of **two events with unknown IDs** and **one event E011 that arrived late**. Do not add E011 into missing-as-of (2). Never assume the two missing source events have value 0 VND.

### 6.1. When Must a Metric Be UNKNOWN?

If the manifest is not CLOSED/VERIFIED, expected 14 may not be trustworthy: the metric must not be FINAL/PASS. Return `UNKNOWN/UNTRUSTED_MANIFEST`. If expected 0 / observed 0, do not arbitrarily report 100%; apply a **valid-empty policy**. If expected partition P1 exists with observed 0, report 7 missing rather than dropping it during grouping.

### 6.2. Source Coverage Differs From Rule Evaluation Coverage

An executor may evaluate **all 96/96 event-rule pairs across 12 observed events**, while the source is still missing **2/14**. These two ratios have different meanings:

```text
evaluation coverage on observed:
  96/96 = 100%

source as-of coverage:
  12/14 = 85.7143%

source on-time coverage:
  11/14 = 78.5714%
```

Never change `sourceExpected=14` to 12 just to make a dashboard green.

## 7. Field and Distribution Profile

Define missing/invalid by contract, not intuition. Results across **12 canonical events**:

| Metric | Numerator | Denominator | Ratio |
|---|---:|---:|---:|
| Non-NULL/non-blank customer | 11 | 12 | 91.6667% |
| Positive amount | 11 | 12 | 91.6667% |
| Status within domain | 11 | 12 | 91.6667% |
| Currency equals VND | 11 | 12 | 91.6667% |
| Business key unique at event level | 10 | 12 | 83.3333% |
| Ledger accuracy PASS (across all canonical) | 9 | 12 | 75.0000% |
| Ledger accuracy PASS **among 11 same-unit evidenced events** | 9 | 11 | 81.8182% |
| Received by cutoff among observed | 11 | 12 | 91.6667% |
| EventAt within business window | 12 | 12 | 100.0000% |

**Do not treat 9/12 as "accuracy rate over applicable evidence" while dropping UNKNOWN**: 9/12 is PASS across the whole canonical population, whereas 9/11 is PASS among the 11 comparable observations (including 2 FAILs). E006 is **UNKNOWN** and must be disclosed separately.

### 7.1. Amount Distribution Across 11 VND Events

Exclude **USD E006** from the VND distribution; keep E004 amount 0 because this is raw profiling and anomalies must be visible. Sorted VND amounts:

```text
0, 7000, 9000, 12000, 15000, 20000,
25000, 40000, 60000, 300000, 500000
```

Fixture statistics:

| Metric | Value |
|---|---:|
| Population VND events | 11 |
| NULL amounts among 11 VND | 0 |
| Nonpositive amounts | 1 |
| Min | 0 VND |
| Median/p50 | 20.000 VND |
| Continuous p90 | 300.000 VND |
| Max | 500.000 VND |
| Sum of raw VND amounts | 988.000 VND |
| Mean | 89.818,1818 VND |

Large values E007 **500.000** and E011 **300.000** warrant review by category/tenant/seasonality, yet **"rare" is not automatically "wrong."** E007 is confirmed accuracy FAIL because of **a ledger mismatch**, not merely because it exceeds p90.

### 7.2. Common Statistical Traps

- Comparing USD amounts with VND in the same histogram mixes incompatible units.
- Computing distributions only on accepted events **hides the very defective fields** you need to discover.
- Median/p90 over 11 data points describes the fixture, not a reliable seasonal baseline.
- `PERCENTILE_CONT` interpolates; `PERCENTILE_DISC` selects an observed value, so the two functions can differ.
- Many nulls or zeros skew p50 and moments; document **population and missing policy**.
- Mixing tenants/partitions with different case mixes causes Simpson's paradox; profile by group before aggregating with proper weights.

## 8. Eight Mandatory Data Quality Rules

| Rule ID | Dimension | PASS | FAIL / UNKNOWN |
|---|---|---|---|
| CUSTOMER_REQUIRED | Completeness | Nonblank customer | FAIL E003 |
| AMOUNT_POSITIVE | Validity | VND-unit amount>0; positivity checked on raw typed amount | FAIL E004 |
| STATUS_DOMAIN | Validity | `CAPTURED` or `REFUNDED` | FAIL E005 |
| CURRENCY_EXPECTED | Consistency/validity | `currency=VND` | FAIL E006 |
| BUSINESS_UNIQUE | Uniqueness | One distinct event ID per business key | FAIL E007, E012 |
| LEDGER_ACCURACY | Accuracy | Amount matches verified ledger in same currency | FAIL E004, E007; UNKNOWN E006 |
| RECEIPT_CUTOFF | Timeliness | First receipt<=10:20Z | FAIL E011 |
| EVENT_WINDOW | Validity/timeliness | 10:00Z<=eventAt<10:12Z | 12 PASS |

Amount positivity is an independent typed numeric rule: E006 amount 7500 is **positive**, so `AMOUNT_POSITIVE=PASS` while `CURRENCY_EXPECTED=FAIL` and `LEDGER_ACCURACY=UNKNOWN`. This shows **passing one rule does not prove a record is fit for use**.

### 8.1. Separate Measurement State

Outcomes:

```text
PASS             evidence checked, rule satisfied
FAIL             evidence checked, rule violated
UNKNOWN          dependency/unit/reference unresolved
NOT_APPLICABLE   applicability proved false
ERROR            evaluator could not complete
```

Measurement metadata:

```text
FINAL            completed and trusted
PROVISIONAL      not yet final
MISSING          no result produced
UNTRUSTED        source/reference evidence unreliable
```

In the fixture, all 96 observations executed; E006 accuracy is a **fully recorded UNKNOWN**, not a missing result. If the collector did not run, that is a **missing measurement**, and coverage cannot be treated as 100%.

## 9. Golden Oracle: Counting Rules Without Double-Counting Events

Every `(eventId,ruleId)` has **exactly one** result. With 12 events × 8 rules:

\[
N_{\mathrm{expected\ checks}}=12\times8=96.
\]

| Rule | PASS | FAIL | UNKNOWN | N/A | Total |
|---|---:|---:|---:|---:|---:|
| CUSTOMER_REQUIRED | 11 | 1 | 0 | 0 | 12 |
| AMOUNT_POSITIVE | 11 | 1 | 0 | 0 | 12 |
| STATUS_DOMAIN | 11 | 1 | 0 | 0 | 12 |
| CURRENCY_EXPECTED | 11 | 1 | 0 | 0 | 12 |
| BUSINESS_UNIQUE | 10 | 2 | 0 | 0 | 12 |
| LEDGER_ACCURACY | 9 | 2 | 1 | 0 | 12 |
| RECEIPT_CUTOFF | 11 | 1 | 0 | 0 | 12 |
| EVENT_WINDOW | 12 | 0 | 0 | 0 | 12 |
| **Total** | **86** | **9** | **1** | **0** | **96** |

There are **9 FAIL occurrences** across only **7 unique event IDs with a FAIL**:

```text
E003  CUSTOMER_REQUIRED
E004  AMOUNT_POSITIVE + LEDGER_ACCURACY
E005  STATUS_DOMAIN
E006  CURRENCY_EXPECTED
      + LEDGER_ACCURACY UNKNOWN
E007  BUSINESS_UNIQUE + LEDGER_ACCURACY
E011  RECEIPT_CUTOFF
E012  BUSINESS_UNIQUE
```

The remaining events **E001, E002, E008, E009, E010** have no FAIL/UNKNOWN across the eight rules and are **accepted candidates**. They **do not automatically** make full-source Finance READY.

### 9.1. Three Distinct Numbers to Publish Together

- `ruleViolations=9`: number of rule FAIL occurrences.
- `distinctFailedEvents=7`: number of source events with at least one FAIL.
- `issues=8`: number of issue groups in the **issue register**, because source completeness is an issue without full IDs, one event can appear in multiple issues, and issues can cover monitoring/contracts rather than rule violations alone.

Never sum the affected-event counts of the eight issues as the number of unique failed events.

## 10. Accepted/Quarantined and Exact Fact Parity

Fixture policy: any hard FAIL → **QUARANTINED**; no FAIL yet hard UNKNOWN/ERROR/missing result → **PENDING**; only PASS/N/A with FINAL evidence → **ACCEPTED**. N/A requires proof of inapplicability, not a default fallback.

| Decision | Event IDs | Count |
|---|---|---:|
| ACCEPTED | E001, E002, E008, E009, E010 | **5** |
| QUARANTINED | E003, E004, E005, E006, E007, E011, E012 | **7** |
| PENDING | None in nominal fixture | 0 |

Accepted-only facts:

```text
E001  O001  12000  VND  10:00Z
E002  O002  20000  VND  10:01Z
E008  O008  25000  VND  10:07Z
E009  O009  40000  VND  10:08Z
E010  O010  60000  VND  10:09Z

accepted facts  = 5 unique event IDs
accepted amount = 157000 VND
```

**Count 5 / sum 157000 is not enough to prove parity**: you must compare exact namespace, event ID, business key, timestamp, amount, currency, snapshot, and publication revision. A row swapped for another row with the same count and total amount is still wrong.

### 10.1. Quarantined Value Is Not Monetary Loss

The total **raw VND amount** across the six quarantined VND events (E003, E004, E005, E007, E011, E012) is:

\[
15000+0+9000+500000+300000+7000
 = 831000\ \mathrm{VND}.
\]

E006 **7.500 USD** is excluded from the VND sum. `831.000 VND` is the **gross raw value of blocked events**, *not* a loss, shortfall, or refundable balance. Issues overlap; **do not add this number to 507.000 or 50.000** to report total damage.

## 11. Ledger Reconciliation: Which Discrepancies Are Confirmed?

Across the 11 VND events with a matching reference:

```text
E004: source 0;      ledger 30000
      signed delta source-ledger = -30000
      absolute delta              = 30000 VND

E007: source 500000; ledger 480000
      signed delta source-ledger = +20000
      absolute delta              = 20000 VND

total confirmed absolute discrepancy
      = 30000 + 20000 = 50000 VND

net signed difference = -30000 + 20000
      = -10000 VND
```

**50.000 VND** is the total **verified absolute discrepancy** across two keys, not a monetary loss. **-10.000 VND** is the net signed delta, which can mask opposing discrepancies. Report **both per-key and gross/net**, never net alone.

E007 also belongs to the duplicate business-key group with E012. We lack authority to decide whether group O007 represents two real transactions or a synchronization bug. **True financial loss remains UNKNOWN** until verified against transaction/settlement/ledger authority.

## 12. Building an Issue Register Differs From Dumping Every Error

A **row-level error table** might contain nine FAIL rows; an **issue register** drives action with owners and impact:

```text
CheckResult:
  one event × one rule
  outcome/reason/evidence

IssueOccurrence:
  rule failure or missing expected source scope
  attributable subject/scope and firstSeen

Issue:
  stable fingerprint
  group of related occurrences
  impact and consumer blast radius
  priority and owner
  root-cause hypothesis vs verified cause
  containment/remediation/verification
  lifecycle and evidence
```

Issue grouping is not a simple `GROUP BY reason_code`. Preserve distinctions: E004 has both amount 0 and accuracy mismatch; E007 has both duplicate key and accuracy mismatch; E011 was both delivered late and reduced on-time source coverage. They may relate to **one or multiple root incidents**. Without investigation, never assert they share a cause.

### 12.1. Issue Fingerprints Must Survive Retries

Example:

```text
issue fingerprint:
  tenant=T1
  source=ORDER_API
  business_window=W0
  issue_category=BUSINESS_KEY_DUPLICATE
  normalized_group_key=O007
  source_snapshot_family=orders-W0

occurrence references:
  E007, E012
  result run=dq-profile-v1
  evidence=restricted://...
```

If every delivery retry spawns a new issue, on-call receives an alert storm. Conversely, never merge different tenants or sources merely because both share `orderId=O007`.

## 13. Defining "Impact" Before Prioritizing

A list sorted by **COUNT(errors)** often pushes a 100-row minor defect ahead of a reconciliation discrepancy blocking settlement. Yet ranking solely by money is also flawed: the source is missing two IDs whose **amounts are unknown**, so treating "exposure=0" is wrong.

An **illustrative scoring formula, subject to owner approval**:

\[
\text{ImpactScore} = 6S + 3C + 2U + X.
\]

Components:

| Component | Range | Explanation |
|---|---|---|
| `S` – severity | 1…5 | Business/consumer consequence, hard contract |
| `C` – scope/critical reach | 1…5 | Affected systems, partitions, consumers |
| `U` – urgency | 1…5 | Deadlines, cutoff, settlement/reporting |
| `X` – uncertainty risk | 0…3 | Lack of evidence to quantify and resolve |

The goal of `X` is **not to score "missing source IDs, amount unknown" as zero risk**. It **does not replace** measurement confidence; every issue still carries its own evidence status.

Suggested mapping for the fixture:

```text
P0: score >= 50  → incident/containment now
P1: 35..49       → urgent owner/SLA
P2: 20..34       → planned remediation + verification
P3: <20          → backlog/monitor

Override:
  consumer hard legal/safety/settlement BLOCK
  or validated materiality policy
  may force P0 even when score lower.
```

Never treat this formula as a universal standard for every organization. If Finance policy mandates BLOCK regardless of score, **hard gates take precedence**.

### 13.1. Explaining Each Weight

`S` carries the highest weight to reflect business severity; `C` comes next because cross-customer/cross-partition defects have wider blast radius; `U` reflects SLA/timing; `X` separates fully evidenced defects from unquantified risks. **Never** use the score to infer monetary amounts or substitute for risk-acceptance authority.

## 14. Impact-Prioritized Issue Register

| Rank | Issue | Evidence / Impact | S/C/U/X | Score | Level |
|---:|---|---|---|---:|---|
| 1 | **DQ-001 Source incomplete** | Expected 14, observed 12; 2 IDs unreceived, on-time 11/14; full-source BLOCK | 5/5/5/3 | **58** | **P0** |
| 2 | **DQ-002 Duplicate business O007** | E007/E012, raw VND amount **507.000** in at-risk group | 5/4/5/1 | **53** | **P0** |
| 3 | **DQ-003 Ledger discrepancies** | E004/E007, verified absolute delta **50.000 VND** | 5/4/5/0 | **52** | **P0** |
| 4 | **DQ-004 Currency contract** | E006 records **7.500 USD**, cannot treat as VND; accuracy UNKNOWN | 4/3/4/3 | **44** | **P1** |
| 5 | **DQ-005 Late receipt** | E011 amount 300.000 VND received 10:25Z, missed cutoff | 4/3/4/0 | **41** | **P1** |
| 6 | **DQ-006 Zero amount** | E004 amount 0; overlaps event with ledger mismatch DQ-003 | 4/2/4/0 | **38** | **P1** |
| 7 | **DQ-007 Missing customer** | E003 amount 15.000 VND; breaks customer dimension join | 3/2/3/0 | **30** | **P2** |
| 8 | **DQ-008 Invalid status** | E005 amount 9.000 VND, status outside domain | 3/2/3/0 | **30** | **P2** |

**Priority scores are work-ordering tools, not proof of loss.** DQ-001 lacks specific event IDs/amounts for the missing portion, yet stays P0 because it blocks full-source readiness. DQ-002's 507.000 VND is **total raw amount of a suspect key group**, **not a confirmed double charge**. DQ-003's 50.000 VND is an absolute discrepancy, not a loss.

### 14.1. Tie-Breaking Rules

DQ-007 and DQ-008 tie at score 30. Break ties deterministically by **hard gate, real deadline, consumer reach, evidence confidence, first seen, and issue ID** per policy; if all else is equal, use issue ID solely for deterministic ordering. Never declare missing customer inherently worse than invalid status without policy basis.

### 14.2. Never Sum Issue Impacts

E004 appears in **DQ-003 and DQ-006**. E007 appears in **DQ-002 and DQ-003**. E011 affects **DQ-001 on-time gap** and **DQ-005 late event**. Therefore:

```text
SUM(issue_affected_event_count)
  != COUNT(DISTINCT affected_event_id)

SUM(issue_raw_amount_at_risk)
  != authoritative monetary loss

SUM(source_missing_count and late_event_count)
  may double count missed cutoff if not scoped
```

To estimate portfolio risk, first **deduplicate by event, business-key group, incident/cause, and consumer scope**, separating overlapping from independent exposures. For the two unknown source IDs, that portion of monetary exposure stays **UNKNOWN**, never filled with zero.

## 15. What Must an Issue Record Contain?

Minimum template:

| Attribute | Question Answered |
|---|---|
| `issueId, fingerprint` | Stable identification across retries/replays? |
| `tenant/source/window/snapshot` | Which source and population? |
| `dimension, ruleIds, ruleVersions` | Which contract was violated? |
| `evidenceState, evidenceRef` | Verified or merely suspected? |
| `expected/observed` | Counted over which population/denominator? |
| `affectedSubjectIds/count` | Which IDs are known? |
| `unknownSubjectCount` | Any missing IDs that cannot be listed? |
| `monetaryValueType, unit` | Actual loss, absolute delta, gross at-risk, or unknown? |
| `severity/scope/urgency/uncertainty` | How priority was computed and any overrides? |
| `consumerReadinessImpact` | Which report/settlement must BLOCK? |
| `owner, onCall, SLA, dueAt` | Who is accountable and by when? |
| `hypothesis vs verifiedCause` | Is RCA backed by evidence yet? |
| `containment, fix, backfill, verification` | How to resolve and prove recovery? |
| `status, firstSeen, lastSeen, revision` | Auditable lifecycle? |
| `exception/waiverRef/expiry` | Is there an approved waiver? |

### 15.1. Never Store Raw PII in Issue Tickets

E003 is missing a customer; other events carry synthetic customer IDs. In production, tickets should contain **opaque event IDs and restricted evidence refs**, never pasting raw emails, names, phone numbers, or payment payloads. Only personnel authorized for the evidence vault view originals; enforce retention, audit, and redaction policies.

## 16. From Priority to Remediation Actions

| Issue | Suggested Owner | Containment | Remediation | Verification to Close |
|---|---|---|---|---|
| DQ-001 missing source | Source Ops | BLOCK full-source publish | Reconcile manifest, replay missing partitions | Verified 14/14 and cutoff breach truthfully logged |
| DQ-002 duplicate O007 | Orders/Source Owner | Quarantine E007/E012; prevent double fact | Confirm authoritative event/correction | Zero unapproved duplicates; exact impacted IDs resolved |
| DQ-003 ledger mismatch | Finance/Data Steward | Block affected fact revisions | Verify ledger, repair source or reference with authority | Exact per-key parity, delta 0 or documented exception |
| DQ-004 currency E006 | Producer/Schema Owner | Quarantine, unit UNKNOWN | Fix mapping/contract, verify FX if policy exists | Currency policy PASS, accuracy FINAL |
| DQ-005 late E011 | Ingestion/SRE | Retain on-time FAIL; reconcile eventually | Investigate lag/backpressure, retry/replay | Subsequent SLA windows pass; incident resolved |
| DQ-006 zero E004 | Producer | Quarantine; link DQ-003 | Restore amount with evidence | Positive amount + ledger match |
| DQ-007 missing customer | Customer Data Owner | Quarantine if consumer requires | Backfill ID/reference with authority | Requiredness/reference integrity PASS |
| DQ-008 invalid status | Producer/Contract Owner | Quarantine | Fix enum/mapping or valid rule version | Domain PASS, consumer re-evaluated |

**Never edit amounts or assign customers arbitrarily to turn tests green.** Repairs require **source correction authority**, preserving revisions/provenance and re-running rules, facts, and consumer gates.

## 17. Issue Lifecycle: From OPEN to VERIFIED

Suggested workflow:

```text
DETECTED
    ↓ evidence triage
OPEN / OWNER_ASSIGNED
    ↓ containment applied
INVESTIGATING
    ↓ root cause evidence
REMEDIATION_IN_PROGRESS
    ↓ replay/correction in new revision
PENDING_VERIFICATION
    ↓ rule + source + fact + consumer gates pass
VERIFIED_CLOSED
```

Branches:

- `FALSE_POSITIVE_CONFIRMED`: proof that the rule/measurement was flawed; update implementation/contract with versioning, **never delete the occurrence**.
- `ACCEPTED_RISK`: exception/waiver with owner, purpose, expiry, and scope; **never turns FAIL into PASS**.
- `REOPENED`: regression/replay fails again.
- `BLOCKED_EXTERNAL`: depends on external source/reference authority; update SLA/next action.

### 17.1. Closure Requires More Than "Fix Deployed"

For example, DQ-003 does not close simply because the producer deployed a code patch. You need a **new source snapshot revision**, authoritative corrected amounts, re-run ledger accuracy on the affected events, exact accepted-fact parity, and a new consumer decision. Retain old discrepancy history for audit.

## 18. PostgreSQL SQL: Checking Attempts and Retries Before Canonicalization

The SQL example runs on small fixture CTEs without creating or modifying production tables. Checking **13 raw delivery attempts** and 12 distinct event IDs does not require full payloads here; in production, store payload digests/identities to distinguish retries from conflicts.

```sql
WITH attempts(delivery_id,event_id,received_at) AS (
  VALUES
  ('D001','E001',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('D002','E002',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('D003','E003',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('D004','E004',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('D005','E005',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('D006','E006',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('D007','E007',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('D008','E008',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('D008R','E008',TIMESTAMPTZ '2026-12-10T10:19:00Z'),
  ('D009','E009',TIMESTAMPTZ '2026-12-10T10:08:30Z'),
  ('D010','E010',TIMESTAMPTZ '2026-12-10T10:09:30Z'),
  ('D011','E011',TIMESTAMPTZ '2026-12-10T10:25:00Z'),
  ('D012','E012',TIMESTAMPTZ '2026-12-10T10:20:00Z')
)
SELECT
  COUNT(*) AS delivery_attempts,
  COUNT(DISTINCT event_id) AS distinct_source_ids,
  COUNT(*) - COUNT(DISTINCT event_id)
    AS additional_attempts
FROM attempts;
```

Expected **13 / 12 / 1**. This query **does not prove retries are identical**. To verify that, compare **payload fingerprints across business fields for the same event ID**, excluding transport headers/`receivedAt` from the payload digest. If digests differ, preserve evidence and raise an identity conflict; never use `DISTINCT ON` to pick a winner before conflict checks.

### 18.1. First Receipt vs Last Receipt

E008 has first receipt `10:07:30Z` and retry `10:19Z`. SLA follows **first valid receipt**, never using the last retry to make E008's latency look higher. Last-attempt and retry counts can be tracked in operational metrics, but **never alter the semantics of the original arrival timestamp**.

## 19. SQL: Shared Canonical Fixture and Ledger

This is a **self-contained query** illustrating the 12 canonical events and 11 authoritative ledger references. In the SQL example, `tenant/source` identity is fixed; production must read real columns and guard against mixed namespaces.

```sql
WITH canonical(
    event_id,part_id,order_id,customer_id,
    status_code,currency_code,amount_minor,
    event_at,first_received_at
) AS (
  VALUES
  ('E001','P0','O001','C001','CAPTURED','VND',
   12000::BIGINT,TIMESTAMPTZ '2026-12-10T10:00:00Z',
   TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('E002','P0','O002','C002','CAPTURED','VND',
   20000::BIGINT,TIMESTAMPTZ '2026-12-10T10:01:00Z',
   TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('E003','P0','O003',NULL::TEXT,'CAPTURED','VND',
   15000::BIGINT,TIMESTAMPTZ '2026-12-10T10:02:00Z',
   TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('E004','P0','O004','C004','CAPTURED','VND',
   0::BIGINT,TIMESTAMPTZ '2026-12-10T10:03:00Z',
   TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('E005','P0','O005','C005','UNKNOWN_STATUS','VND',
   9000::BIGINT,TIMESTAMPTZ '2026-12-10T10:04:00Z',
   TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('E006','P0','O006','C006','CAPTURED','USD',
   7500::BIGINT,TIMESTAMPTZ '2026-12-10T10:05:00Z',
   TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('E007','P0','O007','C007','CAPTURED','VND',
   500000::BIGINT,TIMESTAMPTZ '2026-12-10T10:06:00Z',
   TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('E008','P1','O008','C008','CAPTURED','VND',
   25000::BIGINT,TIMESTAMPTZ '2026-12-10T10:07:00Z',
   TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('E009','P1','O009','C009','CAPTURED','VND',
   40000::BIGINT,TIMESTAMPTZ '2026-12-10T10:08:00Z',
   TIMESTAMPTZ '2026-12-10T10:08:30Z'),
  ('E010','P1','O010','C010','CAPTURED','VND',
   60000::BIGINT,TIMESTAMPTZ '2026-12-10T10:09:00Z',
   TIMESTAMPTZ '2026-12-10T10:09:30Z'),
  ('E011','P1','O011','C011','CAPTURED','VND',
   300000::BIGINT,TIMESTAMPTZ '2026-12-10T10:10:00Z',
   TIMESTAMPTZ '2026-12-10T10:25:00Z'),
  ('E012','P1','O007','C012','CAPTURED','VND',
   7000::BIGINT,TIMESTAMPTZ '2026-12-10T10:11:00Z',
   TIMESTAMPTZ '2026-12-10T10:20:00Z')
),
ledger(event_id,expected_amount_minor) AS (
  VALUES
  ('E001',12000::BIGINT),
  ('E002',20000::BIGINT),
  ('E003',15000::BIGINT),
  ('E004',30000::BIGINT),
  ('E005',9000::BIGINT),
  ('E007',480000::BIGINT),
  ('E008',25000::BIGINT),
  ('E009',40000::BIGINT),
  ('E010',60000::BIGINT),
  ('E011',300000::BIGINT),
  ('E012',7000::BIGINT)
),
prepared AS (
  SELECT
    c.*,
    l.expected_amount_minor,
    COUNT(*) OVER (
      PARTITION BY BTRIM(c.order_id)
    ) AS business_group_size
  FROM canonical c
  LEFT JOIN ledger l ON l.event_id=c.event_id
),
checks AS (
  SELECT
    p.event_id,
    r.rule_id,
    r.outcome
  FROM prepared p
  CROSS JOIN LATERAL (
    VALUES
    (
      'CUSTOMER_REQUIRED',
      CASE WHEN NULLIF(BTRIM(p.customer_id),'') IS NULL
           THEN 'FAIL' ELSE 'PASS' END
    ),
    (
      'AMOUNT_POSITIVE',
      CASE WHEN p.amount_minor IS NULL
                OR p.amount_minor<=0
           THEN 'FAIL' ELSE 'PASS' END
    ),
    (
      'STATUS_DOMAIN',
      CASE WHEN p.status_code IS NULL OR
                p.status_code NOT IN ('CAPTURED','REFUNDED')
           THEN 'FAIL' ELSE 'PASS' END
    ),
    (
      'CURRENCY_EXPECTED',
      CASE WHEN p.currency_code='VND'
           THEN 'PASS' ELSE 'FAIL' END
    ),
    (
      'BUSINESS_UNIQUE',
      CASE WHEN p.business_group_size=1
           THEN 'PASS' ELSE 'FAIL' END
    ),
    (
      'LEDGER_ACCURACY',
      CASE
        WHEN p.currency_code IS DISTINCT FROM 'VND'
          THEN 'UNKNOWN'
        WHEN p.expected_amount_minor IS NULL
          THEN 'UNKNOWN'
        WHEN p.amount_minor IS NULL
          THEN 'UNKNOWN'
        WHEN p.amount_minor
             IS DISTINCT FROM p.expected_amount_minor
          THEN 'FAIL'
        ELSE 'PASS'
      END
    ),
    (
      'RECEIPT_CUTOFF',
      CASE WHEN p.first_received_at <=
        TIMESTAMPTZ '2026-12-10T10:20:00Z'
        THEN 'PASS' ELSE 'FAIL' END
    ),
    (
      'EVENT_WINDOW',
      CASE WHEN p.event_at >=
          TIMESTAMPTZ '2026-12-10T10:00:00Z'
        AND p.event_at <
          TIMESTAMPTZ '2026-12-10T10:12:00Z'
        THEN 'PASS' ELSE 'FAIL' END
    )
  ) AS r(rule_id,outcome)
)
SELECT
  rule_id,
  COUNT(*) AS evaluated,
  COUNT(*) FILTER (WHERE outcome='PASS') AS pass_count,
  COUNT(*) FILTER (WHERE outcome='FAIL') AS fail_count,
  COUNT(*) FILTER (WHERE outcome='UNKNOWN') AS unknown_count
FROM checks
GROUP BY rule_id
ORDER BY rule_id;
```

Expected output matches the eight-rule table in Section 9. The query is a demo for a single tenant/source/event-kind; when running across multiple tenants/sources, business duplicate grouping must be `PARTITION BY tenant,source,normalized_order_id,event_kind`, not `orderId` alone.

### 19.1. Why Are There 96 Observations?

`prepared` has 12 canonical events; `CROSS JOIN LATERAL VALUES` emits **8 rule rows per event**. Before `GROUP BY`, there must be **96 rows and 96 distinct `(event_id,rule_id)`**. Never set expected=`COUNT(checks)` if the evaluator can skip rules; use an independent catalog count × source identity count.

## 20. SQL: Profiling Monetary Distributions Without Mixing Currencies

A compact CTE example with `currency_code,amount_minor`, keeping all 12 source events:

```sql
WITH amounts(event_id,currency_code,amount_minor) AS (
  VALUES
    ('E001','VND',12000::BIGINT),
    ('E002','VND',20000::BIGINT),
    ('E003','VND',15000::BIGINT),
    ('E004','VND',0::BIGINT),
    ('E005','VND',9000::BIGINT),
    ('E006','USD',7500::BIGINT),
    ('E007','VND',500000::BIGINT),
    ('E008','VND',25000::BIGINT),
    ('E009','VND',40000::BIGINT),
    ('E010','VND',60000::BIGINT),
    ('E011','VND',300000::BIGINT),
    ('E012','VND',7000::BIGINT)
)
SELECT
  COUNT(*) AS all_canonical_events,
  COUNT(*) FILTER (WHERE currency_code='VND')
    AS vnd_events,
  COUNT(*) FILTER (WHERE currency_code<>'VND'
                       OR currency_code IS NULL)
    AS unexpected_currency_events,
  COUNT(*) FILTER (WHERE currency_code='VND'
                     AND amount_minor<=0)
    AS nonpositive_vnd_events,
  MIN(amount_minor) FILTER (WHERE currency_code='VND')
    AS vnd_min,
  PERCENTILE_CONT(0.5)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_p50,
  PERCENTILE_CONT(0.9)
    WITHIN GROUP (ORDER BY amount_minor)
    FILTER (WHERE currency_code='VND')
    AS vnd_p90,
  MAX(amount_minor) FILTER (WHERE currency_code='VND')
    AS vnd_max,
  SUM(amount_minor) FILTER (WHERE currency_code='VND')
    AS vnd_sum
FROM amounts;
```

Expected:

```text
all_canonical_events       12
vnd_events                 11
unexpected_currency         1
nonpositive_vnd_events      1
vnd_min                     0
vnd_p50                 20000
vnd_p90                300000
vnd_max                500000
vnd_sum                988000
```

With `amountMinor` typed as `BIGINT`, `PERCENTILE_CONT` returns a numeric-like continuous result in PostgreSQL; fixture values match exact ordered points. If `SUM` can exceed downstream integer limits, check overflow/precision and use `NUMERIC` or `BigDecimal` per contract.

## 21. SQL: Source Manifest by Partition and Cutoff

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',7),('P1',7)
),
canonical(event_id,part_id,first_received_at) AS (
  VALUES
  ('E001','P0',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('E002','P0',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('E003','P0',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('E004','P0',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('E005','P0',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('E006','P0',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('E007','P0',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('E008','P1',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('E009','P1',TIMESTAMPTZ '2026-12-10T10:08:30Z'),
  ('E010','P1',TIMESTAMPTZ '2026-12-10T10:09:30Z'),
  ('E011','P1',TIMESTAMPTZ '2026-12-10T10:25:00Z'),
  ('E012','P1',TIMESTAMPTZ '2026-12-10T10:20:00Z')
),
counts AS (
  SELECT part_id,
    COUNT(DISTINCT event_id) AS observed_asof,
    COUNT(DISTINCT event_id) FILTER (
      WHERE first_received_at <=
        TIMESTAMPTZ '2026-12-10T10:20:00Z'
    ) AS observed_cutoff
  FROM canonical
  WHERE first_received_at <=
    TIMESTAMPTZ '2026-12-10T10:30:00Z'
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(c.observed_asof,0) AS observed_asof,
  COALESCE(c.observed_cutoff,0) AS observed_cutoff,
  m.expected_unique-COALESCE(c.observed_asof,0)
    AS missing_asof,
  m.expected_unique-COALESCE(c.observed_cutoff,0)
    AS missed_cutoff
FROM manifest m LEFT JOIN counts c
  ON c.part_id=m.part_id
ORDER BY m.part_id;
```

Expected **P0(7,7,7,0,0), P1(7,5,4,2,3)**. This CTE assumes the manifest is CLOSED/VERIFIED; production requires verification status/evidence. Also check unexpected partitions with an anti-join rather than only left-joining expected→observed.

## 22. SQL: Two Financial Reconciliation Types That Must Stay Separate

First, **absolute ledger discrepancy** uses the two verified mismatches without assuming whether ledger or source is wrong because the reference `ledger-R1` is pinned:

```sql
WITH differences(
  event_id,source_amount_minor,ledger_amount_minor
) AS (
  VALUES
    ('E004',0::BIGINT,30000::BIGINT),
    ('E007',500000::BIGINT,480000::BIGINT)
)
SELECT
  event_id,
  source_amount_minor-ledger_amount_minor
    AS signed_delta,
  ABS(source_amount_minor-ledger_amount_minor)
    AS absolute_delta
FROM differences
ORDER BY event_id;
```

Expected E004 signed -30.000 / abs 30.000, E007 signed +20.000 / abs 20.000. `SUM(ABS(...))=50000` and `SUM(source-ledger)=-10000` when aggregated across rows. **Do not convert abs delta into confirmed financial loss.**

Next is **potential gross value of duplicate group O007**:

```sql
WITH duplicate_group(
  event_id,order_id,amount_minor,currency
) AS (
  VALUES
  ('E007','O007',500000::BIGINT,'VND'),
  ('E012','O007',  7000::BIGINT,'VND')
)
SELECT
  order_id,
  COUNT(DISTINCT event_id) AS affected_events,
  SUM(amount_minor) AS raw_gross_involved_vnd
FROM duplicate_group
WHERE currency='VND'
GROUP BY order_id;
```

Result **2 events, 507.000 VND**. This is solely the **raw gross amount involved in a duplicate business-key group**. Never claim 507.000 VND of duplicate settlement or add it to ledger discrepancies to announce "total loss."

## 23. SQL: Auditable Issue Prioritization

A query using `VALUES` as an illustrative registry; scores are computed with the published formula:

```sql
WITH issues(
  issue_id,title,severity,scope,urgency,uncertainty,
  owner,status
) AS (
  VALUES
  ('DQ-001','SOURCE_INCOMPLETE',5,5,5,3,
   'SOURCE_OPS','OPEN'),
  ('DQ-002','DUPLICATE_ORDER',5,4,5,1,
   'ORDER_OWNER','OPEN'),
  ('DQ-003','LEDGER_MISMATCH',5,4,5,0,
   'FINANCE','OPEN'),
  ('DQ-004','CURRENCY_CONTRACT',4,3,4,3,
   'PRODUCER','OPEN'),
  ('DQ-005','LATE_RECEIPT',4,3,4,0,
   'INGESTION_SRE','OPEN'),
  ('DQ-006','ZERO_AMOUNT',4,2,4,0,
   'PRODUCER','OPEN'),
  ('DQ-007','MISSING_CUSTOMER',3,2,3,0,
   'CUSTOMER_OWNER','OPEN'),
  ('DQ-008','INVALID_STATUS',3,2,3,0,
   'CONTRACT_OWNER','OPEN')
),
scored AS (
  SELECT *,
    6*severity+3*scope+2*urgency+uncertainty
      AS impact_score
  FROM issues
)
SELECT issue_id,title,impact_score,
  CASE
    WHEN impact_score>=50 THEN 'P0'
    WHEN impact_score>=35 THEN 'P1'
    WHEN impact_score>=20 THEN 'P2'
    ELSE 'P3'
  END AS provisional_priority,
  owner,status
FROM scored
ORDER BY impact_score DESC,issue_id;
```

Expected scores **58, 53, 52, 44, 41, 38, 30, 30**. `provisional_priority` is a scoring recommendation, **never replacing hard consumer gates or owner approval**. In production, store `scoringPolicyVersion`; if weights or thresholds change, historical comparisons must track versions.

## 24. SQL: Accepted Facts and Exact Parity

A self-contained CTE using expected accepted rows and materialized candidate facts. `FULL OUTER JOIN` checks IDs and field values; production needs namespace/snapshot/revision in join keys.

```sql
WITH expected_accepted(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   12000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   20000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   25000::BIGINT,'VND'),
  ('E009','O009',
   TIMESTAMPTZ '2026-12-10T10:08:00Z',
   40000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   60000::BIGINT,'VND')
),
actual_facts(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   12000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   20000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   25000::BIGINT,'VND'),
  ('E009','O009',
   TIMESTAMPTZ '2026-12-10T10:08:00Z',
   40000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   60000::BIGINT,'VND')
),
diff AS (
  SELECT
    COALESCE(e.event_id,a.event_id) AS event_id,
    CASE
      WHEN e.event_id IS NULL THEN 'EXTRA_FACT'
      WHEN a.event_id IS NULL THEN 'MISSING_FACT'
      WHEN e.order_id IS DISTINCT FROM a.order_id
        OR e.event_at IS DISTINCT FROM a.event_at
        OR e.amount_minor IS DISTINCT FROM a.amount_minor
        OR e.currency_code IS DISTINCT FROM a.currency_code
        THEN 'VALUE_MISMATCH'
      ELSE 'MATCH'
    END AS parity
  FROM expected_accepted e FULL OUTER JOIN actual_facts a
    ON a.event_id=e.event_id
)
SELECT parity,COUNT(*) AS event_ids
FROM diff GROUP BY parity ORDER BY parity;
```

Expected **MATCH=5**, no other status. To prevent `FULL OUTER JOIN` from multiplying rows due to duplicate fact IDs, production must verify **unique keys** prior to joining. Count 5 / sum 157000 is only a secondary check; exact key/time/amount/currency comparison is primary.

## 25. Java 17: Integrated Practice Pipeline Model

The code below uses **a single file `IntegratedDataProfileDemo.java`**, JDK 17 only, requiring no database. It separates:

- `Delivery`: raw attempt and delivery timestamp.
- `Event`: immutable business payload, excluding transport receipt metadata.
- `Canonical`: event + first receipt + attempt count.
- `Manifest` and `Context`: expected source, cutoff, as-of, reference.
- `Check`: outcome, rule, reason.
- `SourceMetric`: completeness by partition.
- `Decision`: row disposition with reasons.
- `Fact` and `Parity`: accepted-only candidate facts.
- `Issue`: weights, owner, impacted IDs, risk evidence, and score.

Crucial point: **canonicalize may collapse same-ID attempts only when payloads are completely identical**; `receivedAt` may vary on retries. Any same-ID/different-payload case must raise a conflict, never "last write wins."

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class IntegratedDataProfileDemo {
    private IntegratedDataProfileDemo() {}

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }
    public enum Measurement {
        FINAL, PROVISIONAL, MISSING, UNTRUSTED
    }
    public enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }
    public enum Readiness {
        READY, BLOCK, UNKNOWN
    }
    public enum Rule {
        CUSTOMER_REQUIRED,
        AMOUNT_POSITIVE,
        STATUS_DOMAIN,
        CURRENCY_EXPECTED,
        BUSINESS_UNIQUE,
        LEDGER_ACCURACY,
        RECEIPT_CUTOFF,
        EVENT_WINDOW
    }

    public record Event(
        String id,String tenant,String source,
        String partition,String orderId,
        String kind,String customerId,
        String status,String currency,
        Long amountMinor,Instant eventAt
    ) {}

    public record Delivery(
        String attemptId,Event event,Instant receivedAt
    ) {
        public Delivery {
            Objects.requireNonNull(attemptId);
            Objects.requireNonNull(event);
            Objects.requireNonNull(receivedAt);
            if (attemptId.isBlank())
                throw new IllegalArgumentException(
                    "BLANK_ATTEMPT_ID");
        }
    }

    public record Canonical(
        Event event,Instant firstReceipt,int attempts
    ) {}

    public record Manifest(
        String id,Map<String,Integer> expectedByPart,
        boolean closed,boolean verified
    ) {
        public Manifest {
            Objects.requireNonNull(id);
            expectedByPart=Map.copyOf(expectedByPart);
            for(var e:expectedByPart.entrySet()) {
                if(e.getKey().isBlank()||e.getValue()<0)
                    throw new IllegalArgumentException(
                        "INVALID_MANIFEST");
            }
        }
        public long expected() {
            return expectedByPart.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    public record Context(
        String runId,String snapshotId,
        Instant windowStart,Instant windowEnd,
        Instant cutoff,Instant asOf,
        Manifest manifest,
        String referenceVersion,
        Map<String,Long> verifiedLedgerVnd
    ) {
        public Context {
            Objects.requireNonNull(runId);
            Objects.requireNonNull(snapshotId);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(cutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(manifest);
            Objects.requireNonNull(referenceVersion);
            verifiedLedgerVnd =
                Map.copyOf(verifiedLedgerVnd);
            if(!windowStart.isBefore(windowEnd)
                ||cutoff.isBefore(windowEnd)
                ||asOf.isBefore(cutoff)) {
                throw new IllegalArgumentException(
                    "INVALID_TIME_CONTEXT");
            }
        }
    }

    public record BusinessKey(
        String tenant,String source,String order,
        String kind
    ) {}

    public record Check(
        String eventId,Rule rule,Outcome outcome,
        String reason,Measurement measurement
    ) {
        public Check {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurement);
            if(outcome==Outcome.PASS
                &&measurement!=Measurement.FINAL)
                throw new IllegalArgumentException(
                    "PASS_NEEDS_FINAL_EVIDENCE");
            if((outcome==Outcome.FAIL
                ||outcome==Outcome.UNKNOWN
                ||outcome==Outcome.ERROR)
                &&(reason==null||reason.isBlank()))
                throw new IllegalArgumentException(
                    "NONPASS_NEEDS_REASON");
        }
    }

    public record SourceMetric(
        long expected,long observed,long byCutoff,
        Map<String,Long> observedByPart,
        Map<String,Long> ontimeByPart,
        Measurement measurement,Outcome outcome
    ) {
        public SourceMetric {
            observedByPart=Map.copyOf(observedByPart);
            ontimeByPart=Map.copyOf(ontimeByPart);
        }
    }

    public record Decision(
        String eventId,Disposition disposition,
        List<String> reasons
    ) {
        public Decision {
            reasons=List.copyOf(reasons);
        }
    }

    public record Fact(
        String snapshotId,String eventId,
        String orderId,Instant eventAt,
        long amountMinor,String currency
    ) {}

    public record Parity(
        boolean exact,long totalMinor,
        List<String> differences
    ) {
        public Parity {
            differences=List.copyOf(differences);
        }
    }

    public record Issue(
        String id,String title,String owner,
        int severity,int scope,
        int urgency,int uncertainty,
        Set<String> knownAffectedIds,
        String impactEvidence
    ) {
        public Issue {
            knownAffectedIds=
                Set.copyOf(knownAffectedIds);
            if(severity<1||severity>5
                ||scope<1||scope>5
                ||urgency<1||urgency>5
                ||uncertainty<0||uncertainty>3)
                throw new IllegalArgumentException(
                    "INVALID_IMPACT_INPUTS");
        }
        public int score() {
            return 6*severity+3*scope
                +2*urgency+uncertainty;
        }
        public String priority() {
            return score()>=50?"P0"
                :score()>=35?"P1"
                :score()>=20?"P2":"P3";
        }
    }

    static Instant time(String hhmmss) {
        return Instant.parse(
            "2026-12-10T"+hhmmss+"Z");
    }

    static String id(String prefix,int i) {
        return prefix+String.format(
            java.util.Locale.ROOT,"%03d",i);
    }

    static String normalize(String raw) {
        if(raw==null) return null;
        String normalized=raw.strip();
        return normalized.isEmpty()?null:normalized;
    }

    static void verify(boolean condition,String label) {
        if(!condition)
            throw new AssertionError(label);
    }

    public static List<Delivery> fixtureDeliveries() {
        long[] values={
            12000L,20000L,15000L,0L,
            9000L,7500L,500000L,25000L,
            40000L,60000L,300000L,7000L
        };
        List<Delivery> attempts=new ArrayList<>();

        for(int i=1;i<=12;i++) {
            Event event=new Event(
                id("E",i),"T1","ORDER_API",
                i<=7?"P0":"P1",
                i==12?"O007":id("O",i),
                "SALE_CONFIRMED",
                i==3?null:id("C",i),
                i==5?"UNKNOWN_STATUS":"CAPTURED",
                i==6?"USD":"VND",
                values[i-1],
                time(String.format(
                    java.util.Locale.ROOT,
                    "10:%02d:00",i-1))
            );

            Instant received=i==11
                ? time("10:25:00")
                :i==12
                    ? time("10:20:00")
                    :event.eventAt().plusSeconds(30);

            attempts.add(new Delivery(
                id("D",i),event,received));

            if(i==8) {
                // Same business payload, later transport retry.
                attempts.add(new Delivery(
                    "D008R",event,time("10:19:00")));
            }
        }
        return List.copyOf(attempts);
    }

    public static List<Canonical> canonicalize(
        List<Delivery> deliveries
    ) {
        Set<String> attemptIds=new HashSet<>();
        Map<String,List<Delivery>> groups=new HashMap<>();

        for(Delivery attempt:deliveries) {
            if(!attemptIds.add(attempt.attemptId()))
                throw new IllegalArgumentException(
                    "DUPLICATE_ATTEMPT_ID");
            groups.computeIfAbsent(
                attempt.event().id(),
                ignored->new ArrayList<>()
            ).add(attempt);
        }

        List<Canonical> result=new ArrayList<>();
        for(var entry:groups.entrySet()) {
            List<Delivery> batch=entry.getValue();
            Event first=batch.get(0).event();

            if(batch.stream().anyMatch(
                a->!first.equals(a.event()))) {
                throw new IllegalArgumentException(
                    "SAME_ID_PAYLOAD_CONFLICT:"
                    +entry.getKey());
            }
            Instant earliest=batch.stream()
                .map(Delivery::receivedAt)
                .min(Comparator.naturalOrder())
                .orElseThrow();

            result.add(new Canonical(
                first,earliest,batch.size()));
        }

        result.sort(Comparator.comparing(
            c->c.event().id()));
        return List.copyOf(result);
    }

    public static Context fixtureContext(Clock clock) {
        Map<String,Long> ledger=new HashMap<>();
        for(Canonical c:canonicalize(
                fixtureDeliveries())) {
            Event e=c.event();
            if("VND".equals(e.currency())) {
                ledger.put(e.id(),
                    e.id().equals("E004")?30000L
                    :e.id().equals("E007")?480000L
                    :e.amountMinor());
            }
        }

        return new Context(
            "dq-W0-profile-v1","orders-W0-v1",
            time("10:00:00"),time("10:12:00"),
            time("10:20:00"),clock.instant(),
            new Manifest(
                "manifest-W0-v1",
                Map.of("P0",7,"P1",7),
                true,true),
            "ledger-R1-verified",ledger);
    }

    public static void validate(
        Context ctx,List<Canonical> events
    ) {
        Set<String> ids=new HashSet<>();
        for(Canonical c:events) {
            Event e=c.event();
            if(!ids.add(e.id()))
                throw new IllegalArgumentException(
                    "DUPLICATE_CANONICAL_ID");
            if(!"T1".equals(e.tenant())
                ||!"ORDER_API".equals(e.source())
                ||!"SALE_CONFIRMED".equals(e.kind()))
                throw new IllegalArgumentException(
                    "SCOPE_MISMATCH");
            if(c.firstReceipt().isAfter(ctx.asOf()))
                throw new IllegalArgumentException(
                    "RECEIPT_AFTER_ASOF");
        }
    }

    static Check check(
        Event e,Rule rule,Outcome o,String reason
    ) {
        return new Check(
            e.id(),rule,o,reason,Measurement.FINAL);
    }

    public static List<Check> evaluate(
        Context ctx,List<Canonical> events
    ) {
        validate(ctx,events);
        Map<BusinessKey,Long> groupSizes=
            new HashMap<>();

        for(Canonical c:events) {
            Event e=c.event();
            String order=normalize(e.orderId());
            if(order!=null) {
                groupSizes.merge(
                    new BusinessKey(
                        e.tenant(),e.source(),
                        order,e.kind()),
                    1L,Long::sum);
            }
        }

        List<Check> out=new ArrayList<>();

        for(Canonical c:events) {
            Event e=c.event();

            // 1. Completeness.
            boolean customer=normalize(
                e.customerId())!=null;
            out.add(check(
                e,Rule.CUSTOMER_REQUIRED,
                customer?Outcome.PASS:Outcome.FAIL,
                customer?null:"MISSING_CUSTOMER"));

            // 2. Numeric positivity, regardless of unit.
            boolean positive=e.amountMinor()!=null
                &&e.amountMinor()>0;
            out.add(check(
                e,Rule.AMOUNT_POSITIVE,
                positive?Outcome.PASS:Outcome.FAIL,
                positive?null:"NON_POSITIVE_AMOUNT"));

            // 3. Typed business domain.
            boolean status="CAPTURED".equals(e.status())
                ||"REFUNDED".equals(e.status());
            out.add(check(
                e,Rule.STATUS_DOMAIN,
                status?Outcome.PASS:Outcome.FAIL,
                status?null:"INVALID_STATUS"));

            // 4. Currency contract.
            boolean vnd="VND".equals(e.currency());
            out.add(check(
                e,Rule.CURRENCY_EXPECTED,
                vnd?Outcome.PASS:Outcome.FAIL,
                vnd?null:"UNEXPECTED_CURRENCY"));

            // 5. Uniqueness at business grain.
            String order=normalize(e.orderId());
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),order,e.kind());
            boolean unique=order!=null
                &&groupSizes.getOrDefault(key,0L)==1;
            out.add(check(
                e,Rule.BUSINESS_UNIQUE,
                unique?Outcome.PASS:Outcome.FAIL,
                unique?null:"DUPLICATE_OR_MISSING_BUSINESS_KEY"));

            // 6. Accuracy against verified VND ledger.
            if(!vnd) {
                out.add(check(
                    e,Rule.LEDGER_ACCURACY,
                    Outcome.UNKNOWN,
                    "UNIT_INCOMPATIBLE_FOR_LEDGER"));
            } else {
                Long expected=ctx.verifiedLedgerVnd()
                    .get(e.id());
                if(expected==null||e.amountMinor()==null) {
                    out.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        Outcome.UNKNOWN,
                        "MISSING_COMPARABLE_LEDGER_VALUE"));
                } else {
                    boolean same=expected.equals(
                        e.amountMinor());
                    out.add(check(
                        e,Rule.LEDGER_ACCURACY,
                        same?Outcome.PASS:Outcome.FAIL,
                        same?null:"LEDGER_AMOUNT_MISMATCH"));
                }
            }

            // 7. Source cutoff inclusive.
            boolean timely=!c.firstReceipt().isAfter(
                ctx.cutoff());
            out.add(check(
                e,Rule.RECEIPT_CUTOFF,
                timely?Outcome.PASS:Outcome.FAIL,
                timely?null:"LATE_SOURCE_RECEIPT"));

            // 8. Event-time half-open business window.
            boolean inWindow=e.eventAt()!=null
                &&!e.eventAt().isBefore(
                    ctx.windowStart())
                &&e.eventAt().isBefore(ctx.windowEnd());
            out.add(check(
                e,Rule.EVENT_WINDOW,
                inWindow?Outcome.PASS:Outcome.FAIL,
                inWindow?null:"OUTSIDE_EVENT_WINDOW"));
        }

        return List.copyOf(out);
    }

    public static SourceMetric sourceMetric(
        Context ctx,List<Canonical> events
    ) {
        validate(ctx,events);
        Map<String,Long> observed=new HashMap<>();
        Map<String,Long> onTime=new HashMap<>();
        for(Canonical c:events) {
            observed.merge(
                c.event().partition(),1L,Long::sum);
            if(!c.firstReceipt().isAfter(ctx.cutoff())) {
                onTime.merge(
                    c.event().partition(),1L,Long::sum);
            }
        }

        long expected=ctx.manifest().expected();
        long arrived=events.size();
        long timely=onTime.values().stream()
            .mapToLong(Long::longValue).sum();

        if(!ctx.manifest().closed()
            ||!ctx.manifest().verified()) {
            return new SourceMetric(
                expected,arrived,timely,
                observed,onTime,
                Measurement.UNTRUSTED,Outcome.UNKNOWN);
        }

        boolean unexpected=observed.keySet().stream()
            .anyMatch(p->!ctx.manifest()
                .expectedByPart().containsKey(p));
        boolean exactAsOf=ctx.manifest()
            .expectedByPart().entrySet()
            .stream().allMatch(e->
                observed.getOrDefault(
                    e.getKey(),0L)==e.getValue());
        boolean exactOnTime=ctx.manifest()
            .expectedByPart().entrySet()
            .stream().allMatch(e->
                onTime.getOrDefault(
                    e.getKey(),0L)==e.getValue());

        boolean complete=!unexpected&&exactAsOf
            &&exactOnTime&&expected>0
            &&arrived==expected&&timely==expected;

        return new SourceMetric(
            expected,arrived,timely,observed,onTime,
            Measurement.FINAL,
            complete?Outcome.PASS:Outcome.FAIL);
    }

    public static Map<Rule,Map<Outcome,Long>> rollup(
        List<Check> checks
    ) {
        Map<Rule,Map<Outcome,Long>> out=
            new EnumMap<>(Rule.class);

        for(Rule rule:Rule.values()) {
            Map<Outcome,Long> counts=
                new EnumMap<>(Outcome.class);
            for(Outcome o:Outcome.values())
                counts.put(o,0L);
            for(Check c:checks)
                if(c.rule()==rule)
                    counts.put(c.outcome(),
                        counts.get(c.outcome())+1);
            out.put(rule,Map.copyOf(counts));
        }
        return Map.copyOf(out);
    }

    public static List<Decision> decide(
        List<Canonical> events,List<Check> checks
    ) {
        Map<String,List<Check>> perEvent=
            checks.stream().collect(
                Collectors.groupingBy(Check::eventId));
        List<Decision> decisions=new ArrayList<>();

        for(Canonical c:events) {
            List<Check> group=perEvent
                .getOrDefault(c.event().id(),List.of());
            long distinctRules=group.stream()
                .map(Check::rule).distinct().count();

            if(group.size()!=Rule.values().length
                ||distinctRules!=Rule.values().length) {
                decisions.add(new Decision(
                    c.event().id(),Disposition.PENDING,
                    List.of("INCOMPLETE_RULE_COVERAGE")));
                continue;
            }

            boolean failed=false,unknown=false;
            List<String> reasons=new ArrayList<>();

            for(Check check:group) {
                if(check.outcome()==Outcome.FAIL) {
                    failed=true;
                    reasons.add(check.reason());
                } else if(check.outcome()==Outcome.UNKNOWN
                    ||check.outcome()==Outcome.ERROR
                    ||check.measurement()
                        !=Measurement.FINAL) {
                    unknown=true;
                    reasons.add(check.reason()!=null
                        ?check.reason()
                        :"UNTRUSTED_MEASUREMENT");
                }
            }

            decisions.add(new Decision(
                c.event().id(),
                failed?Disposition.QUARANTINED
                  :unknown?Disposition.PENDING
                    :Disposition.ACCEPTED,
                reasons));
        }
        return List.copyOf(decisions);
    }

    public static List<Fact> acceptedFacts(
        Context ctx,List<Canonical> events,
        List<Decision> decisions
    ) {
        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(Decision::eventId)
            .collect(Collectors.toSet());
        Set<BusinessKey> used=new HashSet<>();
        List<Fact> facts=new ArrayList<>();

        for(Canonical c:events) {
            Event e=c.event();
            if(!accepted.contains(e.id())) continue;
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),
                normalize(e.orderId()),e.kind());
            if(!used.add(key)||e.amountMinor()==null
                ||e.amountMinor()<=0
                ||!"VND".equals(e.currency())) {
                throw new IllegalStateException(
                    "INVALID_ACCEPTED_FACT");
            }
            facts.add(new Fact(
                ctx.snapshotId(),e.id(),
                normalize(e.orderId()),e.eventAt(),
                e.amountMinor(),e.currency()));
        }
        return List.copyOf(facts);
    }

    public static Parity parity(
        Context ctx,List<Canonical> events,
        List<Decision> decisions,List<Fact> facts
    ) {
        Map<String,Event> byId=events.stream()
            .map(Canonical::event).collect(
                Collectors.toMap(Event::id,e->e));
        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()
                ==Disposition.ACCEPTED)
            .map(Decision::eventId)
            .collect(Collectors.toSet());

        Map<String,Fact> actual=new TreeMap<>();
        List<String> differences=new ArrayList<>();
        for(Fact f:facts) {
            if(actual.putIfAbsent(f.eventId(),f)!=null)
                differences.add(
                    "DUPLICATE_FACT:"+f.eventId());
        }
        for(String id:accepted) {
            Event e=byId.get(id);
            Fact f=actual.get(id);
            if(e==null||f==null) {
                differences.add("MISSING_FACT:"+id);
            } else if(!ctx.snapshotId().equals(
                f.snapshotId())
                ||!Objects.equals(
                    normalize(e.orderId()),f.orderId())
                ||!Objects.equals(
                    e.eventAt(),f.eventAt())
                ||!Objects.equals(
                    e.amountMinor(),f.amountMinor())
                ||!Objects.equals(
                    e.currency(),f.currency())) {
                differences.add("FACT_MISMATCH:"+id);
            }
        }
        for(Fact f:facts)
            if(!accepted.contains(f.eventId()))
                differences.add(
                    "UNAPPROVED_FACT:"+f.eventId());

        long sum=0;
        for(Fact f:facts)
            sum=Math.addExact(sum,f.amountMinor());
        return new Parity(
            differences.isEmpty(),sum,differences);
    }

    public static List<Issue> issueRegister() {
        List<Issue> issues=List.of(
            new Issue(
                "DQ-001","SOURCE_INCOMPLETE",
                "SOURCE_OPS",5,5,5,3,Set.of(),
                "2 missing expected IDs; values unknown"),
            new Issue(
                "DQ-002","DUPLICATE_O007",
                "ORDER_OWNER",5,4,5,1,
                Set.of("E007","E012"),
                "507000 VND gross involved; not loss"),
            new Issue(
                "DQ-003","LEDGER_MISMATCH",
                "FINANCE",5,4,5,0,
                Set.of("E004","E007"),
                "50000 VND absolute delta; not loss"),
            new Issue(
                "DQ-004","CURRENCY_CONTRACT",
                "PRODUCER",4,3,4,3,
                Set.of("E006"),
                "7500 USD; cannot sum with VND"),
            new Issue(
                "DQ-005","LATE_RECEIPT",
                "INGESTION_SRE",4,3,4,0,
                Set.of("E011"),
                "300000 VND delayed; part of source missed cutoff"),
            new Issue(
                "DQ-006","ZERO_AMOUNT",
                "PRODUCER",4,2,4,0,
                Set.of("E004"),
                "Overlaps DQ-003; ledger says 30000 VND"),
            new Issue(
                "DQ-007","MISSING_CUSTOMER",
                "CUSTOMER_OWNER",3,2,3,0,
                Set.of("E003"),
                "15000 VND raw event pending join"),
            new Issue(
                "DQ-008","INVALID_STATUS",
                "CONTRACT_OWNER",3,2,3,0,
                Set.of("E005"),
                "9000 VND raw event quarantined")
        );
        return issues.stream()
            .sorted(Comparator
                .comparingInt(Issue::score).reversed()
                .thenComparing(Issue::id))
            .toList();
    }

    public static void main(String[] args) {
        Clock clock=Clock.fixed(
            time("10:30:00"),ZoneOffset.UTC);
        Context ctx=fixtureContext(clock);
        List<Delivery> attempts=fixtureDeliveries();
        List<Canonical> events=canonicalize(attempts);

        verify(attempts.size()==13,"13 attempts");
        verify(events.size()==12,"12 canonical IDs");
        verify(events.stream()
            .mapToInt(Canonical::attempts).sum()==13,
            "preserve retry attempts");
        verify(events.stream().filter(
            c->c.attempts()==2).count()==1,
            "one identical retry");

        SourceMetric source=sourceMetric(ctx,events);
        verify(source.expected()==14
            &&source.observed()==12
            &&source.byCutoff()==11,
            "source completeness 14/12/11");
        verify(source.observedByPart()
            .getOrDefault("P0",0L)==7
            &&source.observedByPart()
                .getOrDefault("P1",0L)==5,
            "P0/P1 as-of 7/5");
        verify(source.ontimeByPart()
            .getOrDefault("P1",0L)==4,
            "P1 ontime4");

        List<Check> checks=evaluate(ctx,events);
        verify(checks.size()==96,"12x8 checks");
        long pass=checks.stream().filter(
            c->c.outcome()==Outcome.PASS).count();
        long fail=checks.stream().filter(
            c->c.outcome()==Outcome.FAIL).count();
        long unknown=checks.stream().filter(
            c->c.outcome()==Outcome.UNKNOWN).count();

        verify(pass==86&&fail==9&&unknown==1,
            "86 PASS 9 FAIL 1 UNKNOWN");

        Set<String> errorIds=checks.stream()
            .filter(c->c.outcome()==Outcome.FAIL)
            .map(Check::eventId)
            .collect(Collectors.toSet());
        verify(errorIds.equals(Set.of(
            "E003","E004","E005","E006",
            "E007","E011","E012")),
            "7 unique failed source IDs");

        List<Decision> decisions=decide(events,checks);
        verify(decisions.stream().filter(
            d->d.disposition()==Disposition.ACCEPTED)
            .count()==5,"5 accepted");
        verify(decisions.stream().filter(
            d->d.disposition()==Disposition.QUARANTINED)
            .count()==7,"7 quarantined");

        List<Fact> facts=acceptedFacts(
            ctx,events,decisions);
        Parity parity=parity(ctx,events,decisions,facts);
        verify(parity.exact()
            &&facts.size()==5
            &&parity.totalMinor()==157000L,
            "5 facts 157000 VND parity");

        List<Issue> ranked=issueRegister();
        int[] expectedScores={
            58,53,52,44,41,38,30,30
        };
        for(int i=0;i<expectedScores.length;i++)
            verify(ranked.get(i).score()==expectedScores[i],
                "issue priority "+i);

        System.out.println(
            "attempts="+attempts.size()
            +" canonical="+events.size()
            +" expected="+source.expected()
            +" ontime="+source.byCutoff());
        System.out.println(
            "checks="+checks.size()
            +" pass="+pass+" fail="+fail
            +" unknown="+unknown);
        System.out.println(
            "acceptedFacts="+facts.size()
            +" totalVND="+parity.totalMinor()
            +" parity="+parity.exact());
        for(Issue issue:ranked)
            System.out.println(
                issue.id()+" "+issue.priority()
                +" score="+issue.score()
                +" owner="+issue.owner()
                +" evidence="+issue.impactEvidence());
        System.out.println(
            "Finance full-source: BLOCK "
            +"(source incomplete, critical failures)");
    }
}
```

### 25.1. Expected Output of the Java Demo

```text
attempts=13 canonical=12 expected=14 ontime=11
checks=96 pass=86 fail=9 unknown=1
acceptedFacts=5 totalVND=157000 parity=true

DQ-001 P0 score=58 ...
DQ-002 P0 score=53 ...
DQ-003 P0 score=52 ...
DQ-004 P1 score=44 ...
DQ-005 P1 score=41 ...
DQ-006 P1 score=38 ...
DQ-007 P2 score=30 ...
DQ-008 P2 score=30 ...

Finance full-source: BLOCK
```

In the demo, `main` uses `verify` to throw `AssertionError` if the fixture deviates. This is a small **self-check** for easy execution; professional test suites should use JUnit with independent oracles, negative cases, and integration scenarios.

### 25.2. Limitations That Must Not Be Hidden

- In-memory Java does not prove database constraints/concurrency or queue exactly-once guarantees.
- `Event.equals` compares all demo business fields, whereas production payload digests require canonical serialization, versioning, and PII policies.
- `LEDGER_ACCURACY` trusts `ledger-R1` as pinned by the fixture; it does not verify authority signatures or reference effective-times.
- `Context` hardcodes tenant/source in the demo; production requires multi-tenancy/multi-currency and source identity grain validation.
- `acceptedFacts` is a candidate projection, **not published** and not granting Finance READY.
- Issue `severity/scope/urgency/uncertainty` come from **assumed policy**, not an objective algorithm derived from logs.
- Never auto-convert E006 USD to VND or assign monetary impact to the two unreceived source IDs.
- Production requires per-run as-of/provenance measurement, a rule registry, audits, retry receipts, correction revisions, and ACLs.

## 26. JUnit 5: Turning the Oracle Into Regression Tests

In a Java 17 project with `org.junit.jupiter:junit-jupiter`, you can create `IntegratedDataProfileDemoTest.java`. Expected constants come from **the fixture and business contract**, never computed by calling a production method as the oracle.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.ZoneOffset;
import java.util.*;
import java.util.stream.Collectors;

import org.junit.jupiter.api.*;
import org.junit.jupiter.params.*;
import org.junit.jupiter.params.provider.*;

class IntegratedDataProfileDemoTest {
    IntegratedDataProfileDemo.Context ctx;
    List<IntegratedDataProfileDemo.Canonical> events;

    @BeforeEach
    void init() {
        ctx=IntegratedDataProfileDemo.fixtureContext(
            Clock.fixed(
                IntegratedDataProfileDemo.time(
                    "10:30:00"),
                ZoneOffset.UTC));
        events=IntegratedDataProfileDemo.canonicalize(
            IntegratedDataProfileDemo.fixtureDeliveries());
    }

    @Test
    void sourceInventoryAndCutoffAreDistinct() {
        var source=IntegratedDataProfileDemo.sourceMetric(
            ctx,events);
        assertAll(
            ()->assertEquals(14,source.expected()),
            ()->assertEquals(12,source.observed()),
            ()->assertEquals(11,source.byCutoff()),
            ()->assertEquals(
                IntegratedDataProfileDemo.Outcome.FAIL,
                source.outcome())
        );
    }

    @Test
    void oneTransportRetryDoesNotIncreaseCanonicalCount() {
        var attempts=IntegratedDataProfileDemo
            .fixtureDeliveries();
        assertEquals(13,attempts.size());
        assertEquals(12,events.size());
        assertEquals(1,events.stream()
            .filter(e->e.attempts()==2).count());
    }

    @Test
    void exactRuleRollupOracle() {
        var checks=IntegratedDataProfileDemo.evaluate(
            ctx,events);
        assertEquals(96,checks.size());
        assertEquals(96,checks.stream()
            .map(c->c.eventId()+":"+c.rule())
            .distinct().count());

        assertAll(
            ()->assertEquals(86,checks.stream()
                .filter(c->c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.PASS)
                .count()),
            ()->assertEquals(9,checks.stream()
                .filter(c->c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.FAIL)
                .count()),
            ()->assertEquals(1,checks.stream()
                .filter(c->c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.UNKNOWN)
                .count())
        );
    }

    @Test
    void exactAffectedEventIdsNotFailureOccurrences() {
        var errors=IntegratedDataProfileDemo.evaluate(
            ctx,events).stream()
            .filter(c->c.outcome()
                ==IntegratedDataProfileDemo.Outcome.FAIL)
            .map(IntegratedDataProfileDemo.Check::eventId)
            .collect(Collectors.toSet());

        assertEquals(Set.of(
            "E003","E004","E005","E006",
            "E007","E011","E012"),errors);
    }

    @Test
    void ledgerUnknownIsNotPassForWrongCurrency() {
        var accuracy=IntegratedDataProfileDemo.evaluate(
            ctx,events).stream()
            .filter(c->c.eventId().equals("E006")
                &&c.rule()
                    ==IntegratedDataProfileDemo.Rule.LEDGER_ACCURACY)
            .findFirst().orElseThrow();

        assertEquals(
            IntegratedDataProfileDemo.Outcome.UNKNOWN,
            accuracy.outcome());
        assertEquals(
            "UNIT_INCOMPATIBLE_FOR_LEDGER",
            accuracy.reason());
    }

    @Test
    void duplicateOrderFailsBothDistinctEventIds() {
        var unique=IntegratedDataProfileDemo.evaluate(
            ctx,events).stream()
            .filter(c->c.rule()
                ==IntegratedDataProfileDemo.Rule.BUSINESS_UNIQUE
                &&c.outcome()
                    ==IntegratedDataProfileDemo.Outcome.FAIL)
            .map(IntegratedDataProfileDemo.Check::eventId)
            .collect(Collectors.toSet());
        assertEquals(Set.of("E007","E012"),unique);
    }

    @Test
    void exactAcceptedFactsAndImpactOrdering() {
        var checks=IntegratedDataProfileDemo.evaluate(
            ctx,events);
        var decisions=IntegratedDataProfileDemo.decide(
            events,checks);
        var facts=IntegratedDataProfileDemo.acceptedFacts(
            ctx,events,decisions);
        var parity=IntegratedDataProfileDemo.parity(
            ctx,events,decisions,facts);

        assertAll(
            ()->assertEquals(5,facts.size()),
            ()->assertEquals(Set.of(
                "E001","E002","E008","E009","E010"),
                facts.stream()
                    .map(IntegratedDataProfileDemo.Fact::eventId)
                    .collect(Collectors.toSet())),
            ()->assertTrue(parity.exact()),
            ()->assertEquals(157000L,parity.totalMinor()),
            ()->assertEquals(List.of(
                58,53,52,44,41,38,30,30),
                IntegratedDataProfileDemo.issueRegister()
                    .stream()
                    .map(IntegratedDataProfileDemo.Issue::score)
                    .toList())
        );
    }

    @Test
    void conflictingSameIdPayloadMustNotPickWinner() {
        var attempts=new ArrayList<>(
            IntegratedDataProfileDemo.fixtureDeliveries());
        var first=attempts.get(0);
        var e=first.event();
        var altered=new IntegratedDataProfileDemo.Event(
            e.id(),e.tenant(),e.source(),
            e.partition(),e.orderId(),e.kind(),
            e.customerId(),e.status(),e.currency(),
            999999L,e.eventAt());

        attempts.add(new IntegratedDataProfileDemo.Delivery(
            "D001_ALT",altered,
            IntegratedDataProfileDemo.time("10:19:30")));

        assertThrows(
            IllegalArgumentException.class,
            ()->IntegratedDataProfileDemo.canonicalize(
                attempts));
    }
}
```

### 26.1. Which Boundary Tests Should Be Added?

- E012 received right at cutoff `10:20:00Z` → PASS; `cutoff+1ns` → FAIL.
- `eventAt` at `windowEnd` `10:12:00Z` → FAIL; at `start` `10:00Z` → PASS.
- Unverified manifest → UNKNOWN, not PASS even if counts match.
- Reference timeout or missing → UNKNOWN/ERROR, never turned into accuracy PASS.
- Duplicate rule result or missing one of the 8 rules per event → PENDING.
- Same-ID/same-payload retry → one logical event; same-ID/different-payload → conflict.
- Unknown E006 must stay outside the known-applicable ledger denominator.
- Mutate amount/time/currency in an accepted fact → exact parity FAILS.
- Changing scoring policy weights must produce a new version and regression expected order.
- Source returns 0 rows while manifest expects 14 → missing 14, not `0/0=100%`.
- Replay after source correction must create a new revision without overwriting old evidence.

## 27. Pseudocode to Verify Incidents Before Setting Priority

A real-world executor may consist of multiple layers:

```text
1. ingest raw attempts
2. validate source identity/digest conflicts
3. canonicalize idempotently
4. verify manifest and expected schedule
5. capture immutable as-of/reference/rule context
6. run profile statistics on canonical snapshot
7. evaluate all required checks
8. assert exact event × rule coverage
9. compute per-rule numerator/denominator/outcomes
10. reconcile ledger/reference and source counts
11. decide row disposition
12. project accepted candidate facts
13. compare exact accepted-to-fact parity
14. generate issue occurrences
15. group by stable issue fingerprint
16. attach impact evidence and unknown exposure
17. apply versioned priority policy + hard gate
18. route owner/on-call and containment
19. publish dashboards/alerts with provenance
20. verify remediation before closing issues
```

### 27.1. Never Let Step 14 Fabricate Missing-Source Errors by ID

The source manifest indicates expected P1=7, observed P1=5. The `SOURCE_INCOMPLETE` issue must preserve **missingByCount=2**; if the source manifest does not provide expected IDs, **do not invent two row-level errors**. This is a critical distinction between a **source-level issue** and an **event-level issue**.

## 28. Assessing Impact by Consumer

A defect may be critical for Finance yet have minor impact on exploratory reporting:

| Consumer | Purpose | Key Criteria |
|---|---|---|
| **Finance settlement** | Full settlement, no duplicate money | Expected source complete/on-time, zero critical accuracy/uniqueness errors, exact parity |
| **Operations alerting** | Track order counts and lag | Source freshness, status, monitoring completeness |
| **Customer 360** | Link order–customer | Customer completeness, referential integrity, identity |
| **Exploratory analytics** | Explore broad distributions | May use labeled subset if approved |
| **Compliance/audit** | Trace exact history | Provenance, immutable results, versioning/retention |

The same E003 event missing a customer can BLOCK Customer 360 and Finance per contract, while an inventory report not using the customer dimension might receive approved limited use **if authorized**. Never flip E003 from FAIL to PASS to build that view.

### 28.1. Fixture Decision

For Finance full-source, **READY=BLOCK** because:

1. Expected 14, yet only 12 received and 11 by cutoff.
2. Unresolved hard violations: ledger discrepancies and duplicate business key.
3. Currency contract mismatch and quarantined rows exist.
4. Accepted-only fact parity PASS **does not** prove full-source ledger reconciliation.

**Do not take "5 valid accepted facts" as proof that all 14 expected events are ready.**

## 29. Evidence Confidence and Root-Cause Hypotheses

An issue must distinguish:

```text
CONFIRMED_MEASUREMENT:
  source manifest verified
  event+rule output FINAL
  reference ledger-R1 verified

CONFIRMED_VIOLATION:
  e.g. E004 amount=0 vs >0,
       E007 vs E012 business key conflict

ROOT_CAUSE_HYPOTHESIS:
  e.g. source mapping bug,
       duplicate submit,
       queue backlog

VERIFIED_ROOT_CAUSE:
  only after traces, replay,
  producer acknowledgement and evidence
```

Detecting E004=0 does not prove the producer rounded wrongly. Late E011 does not prove the network was slow; inspect source publish time, queue lag, consumer offsets, backpressure, and availability alongside clock uncertainty. Low confidence increases the need for investigation, **never justifying setting amount=0 and treating risk as zero**.

## 30. Sampling vs Full Scan in Profiling

On a 12-event fixture, scanning everything is trivial. On billions of rows:

- **Hard constraints** like uniqueness, source completeness, referential integrity, and accepted-fact parity require full-scope checks or provably exhaustive coverage.
- Sampling helps for **distribution profiles, exploratory anomalies, and manual accuracy checks**, provided method/seed/strata/confidence are documented and labeled **estimated**, never presented as exact full-table counts.
- For rare yet high-impact events, random sampling can miss defects; use **risk-based stratification** and full-scope policies on critical segments.
- Approximate distinct sketches (HLL) carry estimation error; never use them to decide **hard unique business-key violations** without exact verification.
- Partition pruning improves performance, yet must never drop **expected partitions** that have zero observed rows.
- Enforce source snapshot consistency so counts do not shift mid-scan.

### 30.1. Two Reports to Keep Separate

```text
Observed sample finding:
  "estimated null rate 1.2% ±..."
  confidence depends on method

Full snapshot DQ result:
  "1 of 12 observed canonical events missing customer"
  verified within fixed snapshot
```

Never compare a sample estimate with full-scan exact counts as the same metric without disclosing methodology.

## 31. Group-Wise Profiling to Catch Systematic Gaps

Global ratios can hide defects concentrated in a source or partition:

- P0 observed 7/expected 7, yet contains **customer/amount/status/currency/accuracy/uniqueness failures**.
- P1 observed 5/expected 7, containing **a late event and a business duplicate**, plus 2 missing source events.
- Source incompleteness exists only in P1; a dashboard looking only at P0 would falsely report "100% complete."
- Event E007 belongs to P0 and E012 to P1 yet share a business key: checking uniqueness **only within each partition** misses cross-partition duplicates.

This shows that **source completeness partitioning** and **business uniqueness scope** are not necessarily identical. Contract keys can span partition boundaries.

### 31.1. Simpson's Paradox and Mix Effects

If P0 has mostly high-quality events and P1 has mostly low-quality events, overall rates can shift purely from partition mix. Report per-partition numerators/denominators and explicit weighting choices; never take a simple average of two partition ratios when the goal is an event-weighted rate.

## 32. Data Quality Scores Do Not Replace Issue Priority

Six-dimension scores can be normalized for trend tracking, yet consumer release decisions require:

- **Hard gates:** source completeness, critical accuracy, uniqueness, legal/financial integrity.
- **Soft signals:** distribution skew, moderate null rates, anomaly candidates.
- **Evidence/coverage:** rules executed, reference availability, verified source manifest.
- **Business exposure:** severity, scope, urgency, unknowable missing cases.

An overall score of 80/100 can look high even while a critical duplicate settlement exists. Conversely, many cosmetic WARNs can pull a score down while the data product remains fit for an approved use case. **A score is a signal, never a waiver for a hard FAIL.**

## 33. Handling Defective Data and Controlled Reprocessing

Practical steps:

1. Preserve **raw delivery evidence** and identity conflicts.
2. Quarantine canonical events with hard FAILs; retain all reasons.
3. Attach issue IDs/fingerprints and owners; never repair data without authority.
4. For the 2 missing source events, request producer/manifest inventory; upon backfill, separate historical cutoff breaches from eventual completeness.
5. For duplicate O007, the source owner determines original vs correction vs duplicate submit. Publish only the winner per approved policy, preserving lineage for rejected records.
6. For accuracy E004/E007, verify reference ledger version and timestamp; if the source must fix data, emit a **new source revision**.
7. For currency E006, confirm whether USD is valid under a new contract or a mapping bug; **never measure accuracy across mismatched units**.
8. Re-run exact rules on the corrected snapshot without overwriting old outcomes.
9. Rebuild accepted facts idempotently with exact key/value/time parity.
10. Consumer owner signs off on release/limited-use decisions and audits exemptions.
11. Track 7/12 quarantined shrinking across revisions without changing denominators covertly.
12. Close issues only after **verification queries + evidence + owner approval**.

**Quarantine does not automatically fix missing sources**, and **reprocessing an event does not erase a historical source timeliness breach**.

## 34. Pipeline Monitoring and Monitor-of-Monitor

Operational systems must measure **measurability**:

```text
expected source partitions     P0,P1
expected source events         14
observed canonical events      12
expected rule checks           12*8 = 96
observed rule checks           96
rule evaluation coverage       100% of observed
source as-of completeness      12/14
source cutoff completeness     11/14
reference coverage (VND)      11/11 verified
accuracy measurement UNKNOWN   1 (E006 unit)
quarantine unique events       7
accepted unique facts          5
accepted fact parity           PASS
Finance full-source gate       BLOCK
```

If the monitoring collector stops emitting results, `alert_count=0` or `fail_count=0` **does not prove clean data**. Generate a `MISSING_MEASUREMENT` incident, verifying expected evaluation schedules, rule catalogs, event populations, heartbeats, and reference availability.

## 35. Writing a Ticket/Runbook for the Eight Issues

Example for DQ-003:

```yaml
issue_id: DQ-003
fingerprint: T1/ORDER_API/W0/LEDGER_MISMATCH/ledger-R1
source_snapshot_id: orders-W0-v1
reference_snapshot_id: ledger-R1-verified
rule_id: LEDGER_ACCURACY
rule_version: dq-profile-v1
measurement: FINAL
affected_event_ids: [E004, E007]
affected_unique_events: 2
metric:
  mismatch_count: 2
  known_applicable_count: 11
  unknown_count: 1
financial_evidence:
  amount_type: CONFIRMED_ABSOLUTE_REFERENCE_DELTA
  currency: VND
  value_minor: 50000
  net_signed_delta_minor: -10000
  disclaimer: not_confirmed_loss
impact:
  severity: 5
  scope: 4
  urgency: 5
  uncertainty: 0
  policy_version: triage-illustrative-v1
  score: 52
  priority: P0
owner: FINANCE
status: OPEN
containment: quarantine_affected_fact_candidates
root_cause: NOT_VERIFIED
verification:
  - source_reference_per_key_equality
  - reprocess_corrected_revision
  - accepted_fact_exact_parity
  - consumer_policy_recheck
evidence_ref: restricted://demo/dq/ledger-R1
```

This is a **synthetic template**, not a real production ticket. A ticket for DQ-001 must record `missingByCount=2` and `unknownExpectedEventIds=true`, never guessing E013/E014.

## 36. Quality Checklist Before Delivering Reports

A **trustworthy** profile/issue register report must satisfy:

- Clear grain and scope, with references aligned in time and currency.
- Source manifest expectations separated from observed data and verified.
- Delivery attempt, retry, and canonical counts kept separate.
- Populations and denominators pinned by snapshot/as-of.
- Null, invalid, N/A, UNKNOWN, and ERROR separated.
- Required rule-pair coverage independently reconciled.
- Business-key duplicate groups include cross-partition members.
- Accuracy uses an authoritative reference; incomparable cases marked UNKNOWN.
- Amount distributions never mix currencies and report min/p50/p90/max.
- Monetary impacts specify type: raw gross, absolute delta, signed delta, confirmed loss, or unknown.
- Issue register has owners, SLAs, evidence refs, and stable fingerprints.
- Priority scores carry policy versions; hard gates retain override authority.
- Issues, impacted events, and exposures are never double-counted by summing.
- Quarantine vs accepted/pending follow policy with all reasons preserved.
- Accepted-only fact parity checks exact keys and values.
- Consumer readiness is decided by fitness for purpose, not an overall score.
- Fixes carry authorization, revisions, replay/verification, and audit trails.

## 37. Proposed 80-Test Matrix

This is a **test design**, not a claim that 80 automated tests were executed. IDs `T01–T80` help the practice team translate cases into parameterized JUnit, SQL integration, consumer contract, and runbook verification tests.

| ID | Scenario | Oracle / Expected |
|---|---|---|
| T01 | Manifest expected P0=7,P1=7 | Total 14 |
| T02 | Unverified manifest | UNKNOWN/UNTRUSTED |
| T03 | Manifest expected 0 observed 0 | Valid-empty policy/UNKNOWN |
| T04 | Expected P1 yet none received | Missing 7 by count |
| T05 | Unexpected source partition | Scope violation |
| T06 | 13 raw delivery attempts | Attempts 13 |
| T07 | E008 identical retry | One canonical E008 |
| T08 | E008 retry later transport time | First receipt unchanged |
| T09 | Same-ID conflicting payload | Reject/quarantine |
| T10 | Duplicate delivery attempt ID | Reject |
| T11 | 12 canonical unique source IDs | Canonical 12 |
| T12 | Observed P0/P1=7/5 | As-of 12 |
| T13 | By cutoff P0/P1=7/4 | On-time 11 |
| T14 | Source as-of completeness | 12/14 |
| T15 | Source on-time completeness | 11/14 |
| T16 | Missing as-of IDs not enumerated | Count 2 only |
| T17 | E011 late yet eventually observed | Timeliness FAIL, included in as-of |
| T18 | E012 exactly at cutoff | On-time PASS |
| T19 | Cutoff +1ns | FAIL late |
| T20 | EventAt exactly at window start | PASS |
| T21 | EventAt exactly at endExclusive | FAIL |
| T22 | 12 events x 8 rules | 96 checks |
| T23 | 96 distinct event-rule pairs | No missing/duplicate |
| T24 | Total PASS | 86 |
| T25 | Total FAIL | 9 |
| T26 | Total UNKNOWN | 1 |
| T27 | Total N/A | 0 |
| T28 | Customer E003 NULL | FAIL |
| T29 | Customer blank after normalization | FAIL |
| T30 | Customer nonblank | PASS |
| T31 | E004 amount 0 | FAIL positivity |
| T32 | Negative amount | FAIL positivity |
| T33 | NULL amount | FAIL positivity |
| T34 | E005 status UNKNOWN_STATUS | FAIL domain |
| T35 | Status CAPTURED/REFUNDED | PASS |
| T36 | E006 currency USD | FAIL contract |
| T37 | E006 numeric amount positive | Positivity PASS |
| T38 | E006 accuracy with incompatible unit | UNKNOWN, not PASS |
| T39 | E004 source 0 vs ledger 30000 | Accuracy FAIL |
| T40 | E007 source 500k vs ledger 480k | Accuracy FAIL |
| T41 | Ledger matching source | Accuracy PASS |
| T42 | Ledger unavailable/timeout | UNKNOWN/ERROR |
| T43 | Accuracy PASS count | 9 |
| T44 | Accuracy FAIL count | 2 |
| T45 | Accuracy UNKNOWN count | 1 |
| T46 | E007/E012 same business O007 | Both uniqueness FAIL |
| T47 | Same order different tenant | Distinct business key |
| T48 | Same order different source | Distinct business key |
| T49 | Same order different eventKind | Scope-dependent distinct key |
| T50 | Uniqueness checked only within partitions | Cross-partition bug caught |
| T51 | 9 FAIL occurrences | 7 unique failed IDs |
| T52 | Exact quarantined IDs | E003,E004,E005,E006,E007,E011,E012 |
| T53 | Exact accepted IDs | E001,E002,E008,E009,E010 |
| T54 | Accepted facts count | 5 |
| T55 | Accepted VND amount | 157000 |
| T56 | Accepted fact key/time/amount parity | PASS |
| T57 | Fact amount +1 mutation | Parity FAIL |
| T58 | Missing accepted fact E001 | Parity FAIL |
| T59 | Unauthorized fact E007 | Parity FAIL |
| T60 | Raw VND sum | 988000 |
| T61 | VND events count | 11 |
| T62 | Mixed currency added to VND sum | Reject |
| T63 | VND median | 20000 |
| T64 | VND continuous p90 | 300000 |
| T65 | E007/E011 high amounts | Candidate anomalies, not auto FAIL |
| T66 | E004/E007 absolute ledger deltas | 50000 VND |
| T67 | E004/E007 signed net delta | -10000 VND |
| T68 | Duplicate group raw gross | 507000 VND at risk, not loss |
| T69 | Source missing two IDs | Monetary exposure UNKNOWN |
| T70 | Overlapping issues E004/E007 | No double counting |
| T71 | Impact score DQ-001 | 58/P0 |
| T72 | Impact score DQ-002 | 53/P0 |
| T73 | Impact score DQ-003 | 52/P0 |
| T74 | Impact score DQ-004 | 44/P1 |
| T75 | Impact score DQ-005 | 41/P1 |
| T76 | Impact scores DQ-006,7,8 | 38,30,30 |
| T77 | Missing mandatory rule result | PENDING not ACCEPTED |
| T78 | Monitor offline/no results | MISSING_MEASUREMENT |
| T79 | Finance accepted facts parity PASS yet source FAIL | Finance BLOCK |
| T80 | Corrected event/replay with same old ID | New revision, audit retained |

## 38. Twenty Practice Exercises With Solutions

### 38.1. Exercise A — Distinguishing Attempts From Canonical Events

There are 13 attempts, with E008 appearing twice with identical payload.

**Answer A:** **12 canonical source events**, **1 extra delivery attempt**. Never count a retry as a business event or canonical duplicate. If same-ID contents differ, preserve conflict evidence and never auto-pick the later delivery.

### 38.2. Exercise B — Source Completeness

Manifest P0=7, P1=7; observed P0=7, P1=5.

**Answer B:** Expected 14, observed 12, missing-asOf 2 by count. As-of completeness `12/14 ≈ 85.7143%`. Never guess the two missing source event IDs.

### 38.3. Exercise C — On-Time Completeness

Among 12 observed, E011 arrived after cutoff; E012 arrived right at cutoff.

**Answer C:** By-cutoff 11, on-time source completeness `11/14 ≈ 78.5714%`. Missed cutoff 3 (two missing-asOf + one late E011). Historical on-time for E011 remains FAIL even after arriving late.

### 38.4. Exercise D — Missing Customer Profile

E003 has customer NULL; the remaining 11 events are nonblank.

**Answer D:** Requiredness PASS `11/12 ≈ 91.6667%`, FAIL `1/12`. This metric differs from source completeness `12/14`; never merge the two denominators.

### 38.5. Exercise E — Currency Mismatch

E006 amount 7500, currency USD, source contract VND-only.

**Answer E:** Currency rule FAIL; positivity PASS since 7500>0; ledger accuracy UNKNOWN because the unit is unverified. Never add 7500 USD into VND amounts or auto-convert.

### 38.6. Exercise F — Over Which Denominator Is Accuracy Evaluated?

Nine VND events match the ledger, two mismatch, one USD is unknown.

**Answer F:** Accuracy checks: PASS 9, FAIL 2, UNKNOWN 1. Known-comparable rate `9/(9+2) = 9/11 ≈ 81.8182%`; PASS share over all canonical `9/12 = 75%`. Disclose unknown/coverage too; never report "100% accuracy" after dropping mismatches.

### 38.7. Exercise G — Business Duplicate

E007 is in P0, E012 is in P1; both share order O007.

**Answer G:** Both get `BUSINESS_UNIQUE=FAIL` within scope `tenant+source+event-kind`. Grouping solely by partition misses cross-partition conflicts.

### 38.8. Exercise H — Total Outcomes

Eight rules run across 12 events. Counts: PASS 86, FAIL 9, UNKNOWN 1, N/A 0.

**Answer H:** Total **96**. An engine emitting only 95 checks or duplicate pairs must raise a measurement/executor error rather than silently ACCEPTING an event missing a rule.

### 38.9. Exercise I — Unique Failed Events

E004 has two FAILs, E007 has two FAILs; the others have one FAIL each.

**Answer I:** **9 FAIL occurrences** yet **7 distinct event IDs with FAIL**: E003, E004, E005, E006, E007, E011, E012. Do not infer a 9/12 quarantine rate; the true rate is **7/12 ≈ 58.3333%**.

### 38.10. Exercise J — Accepted-Only Amount

E001, E002, E008, E009, E010 have amounts 12000, 20000, 25000, 40000, 60000 VND.

**Answer J:** 5 accepted facts, total **157.000 VND**. This is the accepted subset, not an approved settlement total across all 14 expected source events.

### 38.11. Exercise K — Raw VND Amount

There are 11 VND events and one USD event. What is the raw VND total in the fixture?

**Answer K:** **988.000 VND** across 11 events, including zero E004 and high-value E007/E011. Exclude 7.500 USD. VND median is 20.000, continuous p90 is 300.000.

### 38.12. Exercise L — Absolute and Signed Ledger Deltas

E004 source 0 / ledger 30000; E007 source 500000 / ledger 480000.

**Answer L:** Absolute deltas `30000+20000 = 50000 VND`, signed net `-30000+20000 = -10000 VND`. Call neither confirmed loss; net can mask offsetting discrepancies.

### 38.13. Exercise M — Duplicate Gross At-Risk

O007 has E007 500000 VND and E012 7000 VND.

**Answer M:** Raw gross involved **507.000 VND**, affected IDs 2; this does not prove a double charge, overstatement, or loss. Root-cause/settlement verification is needed.

### 38.14. Exercise N — Prioritizing Without Count-Only

DQ-001 only lacks two unknown-amount event IDs, whereas DQ-007 lacks a customer on one 15k event.

**Answer N:** DQ-001 stays **P0 / score 58** due to full-source settlement impact + scope/urgency/uncertainty. Never treat unknown monetary value as 0 to lower priority; the score is illustrative policy, while hard gates are always checked independently.

### 38.15. Exercise O — Computing DQ-003 Score

Severity 5, scope 4, urgency 5, uncertainty 0. Score?

**Answer O:** `6×5+3×4+2×5+0 = 52`, level P0. Score computation must persist `scoringPolicyVersion` and evidence (two verified ledger mismatches); never mistake score 52 for 52.000 VND.

### 38.16. Exercise P — Is Summing Impacts Valid?

A report adds 831000 VND rejected gross + 507000 VND duplicate gross + 50000 VND ledger delta as total exposure.

**Answer P:** **No.** E007/E012/E004 appear in multiple metrics and carry different meanings. You must deduplicate by event/group/cause, separating **raw held value, potential duplicate gross, verified discrepancy, and unknown missing-source value**; never invent a bogus total loss.

### 38.17. Exercise Q — Distribution Profile vs Anomaly

E007=500000 VND, E011=300000 VND; median 20k, p90=300k.

**Answer Q:** Both events are **candidates** to inspect by tenant/category/seasonality, never FAILing solely for high amount. E007's accuracy FAIL has ledger evidence; E011's timeliness FAIL has cutoff evidence. DQ issues require accurate reasons, never equating "outlier = wrong."

### 38.18. Exercise R — Missing Expected IDs

The producer signed a manifest expecting 7 in P1, yet only 5 arrived; no expected event key list exists.

**Answer R:** Create a source-level issue `missingByCount=2`, keeping monetary exposure UNKNOWN. Do not invent E013/E014 or assign amount=0. Ask the source owner for authoritative inventory/replay.

### 38.19. Exercise S — Source Fixed, Can the Issue Close?

The producer fixed E004 amount to 30000 without a new snapshot revision or fact reconciliation.

**Answer S:** **Not yet.** You need an approved source correction, re-evaluated amount/accuracy, updated quarantine disposition, exact accepted-fact parity, consumer policy decision, and an audit link between old/new revisions. Never overwrite old observations.

### 38.20. Exercise T — Finance READY Decision

All eight rules ran completely, the 5-fact accepted subset passed parity; yet source observed 12 / expected 14, on-time 11, duplicate O007, and ledger mismatches remain.

**Answer T:** **Finance full-source BLOCK.** Green software/test/accepted-parity does not override **source completeness and hard quality gates**. The issue register retains P0 DQ-001/002/003 with owners; corrections must be verified before release.

## 39. End-of-Lesson Practical Runbook

1. **Confirm consumer scope:** Finance full-source or limited-use.
2. **Pin metadata:** tenant, source, event kind, business window, cutoff, as-of, rule/reference versions.
3. **Verify manifest** expected partitions/IDs or expected counts.
4. **Inspect raw attempts:** counts, delivery IDs, duplicate event IDs, payload digests.
5. **Canonicalize under control** and preserve evidence of retries/conflicts.
6. **Check source completeness** before interpreting row-level quality rates.
7. **Profile schema/NULL/domain/amount/currency/distributions** on the same snapshot.
8. **Check business uniqueness** cross-partition by exact composite key.
9. **Reconcile ledger/reference** with units, effective time, and evidence status.
10. **Run all required rules** across canonical events.
11. **Verify 96 distinct event-rule pairs**, with no drops or duplicates.
12. **Aggregate PASS/FAIL/UNKNOWN/N/A** by rule and population.
13. **Compute distinct affected event IDs**, never using FAIL occurrences as row counts.
14. **Quarantine, accept, or pend** per hard gates and evidence trust.
15. **Generate accepted-only facts**, checking exact key/time/value/currency parity.
16. **Emit issue occurrences** from rule failures and source-level missing conditions.
17. **Group by issue fingerprints**, preserving per-event evidence and links to related issues.
18. **Assess impact** by consumer, scope, deadline, and uncertainty.
19. **Rank priority** via versioned scoring policy and hard overrides.
20. **Assign owner/SLA/containment:** P0 does not wait for minor field fixes.
21. **Investigate root cause** with producer/ledger/source logs instead of guessing.
22. **Fix with authority** and produce a correction/reprocessing revision.
23. **Re-run full verification:** manifest, rules, impacted IDs, parity, consumer gates.
24. **Update issue lifecycle/alerts/dashboards** while preserving history.
25. **Report within exact bounds:** "value at risk," "absolute discrepancy," and "unknown missing amount" differ from confirmed loss.

### 39.1. Post-Profile Fixture Scorecard

```text
SERVICE_NAME                 DATA_QUALITY
tenant/source                T1/ORDER_API
snapshot                     orders-W0-v1
reference                    ledger-R1-verified
asOf                         2026-12-10T10:30:00Z
source cutoff                2026-12-10T10:20:00Z

SOURCE:
 expected unique             14 (P0=7,P1=7)
 raw attempts                13
 canonical unique            12 (P0=7,P1=5)
 identical retries            1 (E008)
 identity conflicts           0
 received by cutoff          11 (P0=7,P1=4)
 missing at asOf              2 by count
 missed cutoff                3 by count
 asOf completeness           85.7143%
 ontime completeness         78.5714%

RULE EXECUTION:
 required rules               8
 canonical events            12
 expected checks             96
 actual checks               96
 PASS                        86
 FAIL                         9
 UNKNOWN                      1
 NOT_APPLICABLE               0
 distinct failed event IDs    7

DECISIONS:
 ACCEPTED                     5
  E001,E002,E008,E009,E010
 QUARANTINED                  7
  E003,E004,E005,E006,E007,E011,E012
 PENDING                      0

FINANCIAL EVIDENCE:
 11 VND canonical events
 raw VND total           988000
 median VND               20000
 p90 VND                 300000
 known ledger abs delta   50000 (not loss)
 known ledger net delta  -10000 (not loss)
 O007 gross involved     507000 (not loss)
 missing source IDs           2 (amount unknown)
 USD raw E006             7500 USD (not summed)

FACT:
 accepted unique facts         5
 accepted total VND       157000
 accepted exact parity      PASS

ISSUES:
 DQ-001  P0 score58 Source incomplete
 DQ-002  P0 score53 Duplicate O007
 DQ-003  P0 score52 Ledger mismatch
 DQ-004  P1 score44 Currency contract
 DQ-005  P1 score41 Late receipt
 DQ-006  P1 score38 Zero amount
 DQ-007  P2 score30 Missing customer
 DQ-008  P2 score30 Invalid status

Finance full-source readiness: BLOCK
```

## 40. Common Pitfalls

| Pitfall | Why Dangerous | Right Practice |
|---|---|---|
| Using 13 raw attempts as canonical count | Retry E008 counted twice | Identity-aware canonicalization |
| `DISTINCT event_id` before comparing payloads | Hides same-ID conflicting values | Check payload digest then dedup |
| Using observed 12 as expected | Source self-reports 100% | Verified manifest 14 |
| Skipping LEFT JOIN on expected partitions | Missing P1 records vanish | Manifest→observed left join |
| Assigning amount 0 to two missing IDs | Fabricated evidence | Missing count, value UNKNOWN |
| Treating late E011 as missing-asOf | Double counting | Separate cutoff vs asOf |
| Treating exact-cutoff E012 as late | Off-by-one bug | Inclusive cutoff boundary |
| Checking uniqueness only inside P0/P1 | Misses cross-partition duplicate O007 | Global business-grain scope |
| Adding event ID to business key | Duplicate disappears | Contract-defined business key |
| Treating customer NULL as accuracy error | Wrong dimension | Completeness vs reference accuracy |
| Treating USD amount 7500 as 7500 VND | Wrong unit and money | Separate currency, UNKNOWN accuracy |
| Summing USD into VND histogram | Corrupted distribution | Per-unit profiling |
| Treating outlier as automatic FAIL | False positive | Anomaly review + verified rule |
| Assuming latest ledger is always right | Reference temporal drift | Pin verified reference snapshot |
| Missing ledger marked PASS | False green | UNKNOWN/ERROR evidence |
| Counting 9 FAILs as 9 events | Double counts E004/E007 | 7 distinct failed IDs |
| Counting 8 issues as 8 failed events | Source issue lacks IDs | Separate issue/event grains |
| Summing 831k+507k+50k | Overlap + unlike measures | Deduplicate, label exposure type |
| Net signed delta -10k treated as loss | Hides offsetting errors | Per-key + absolute discrepancy |
| Calling 507k a duplicate loss | No settlement proof | Gross involved, verify root cause |
| Count-only scoring | Low-count critical issue demoted | Consumer risk model |
| Score equals approval to publish | Hard gates bypassed | Versioned policy + owner |
| Collector dead yet FAIL=0 | Missing measurement looks clean | Monitor-of-monitor |
| Computing pass rate over checked subset | Biased denominator | Coverage + population |
| Profiling only accepted rows | Quarantined defects vanish | Raw/canonical profiling |
| Fact count/sum match equals parity | Keys/time/currency wrong | Exact keyed reconciliation |
| Reprocessing overwrites history | Breaks auditability | Immutable revisions/evidence |
| Fixing data without authority | Can corrupt source of truth | Approved correction |
| Opening tickets without owner/verification | Infinite backlog | Issue lifecycle and SLA |
| Logging PII in issue tickets | Data leak | Opaque IDs/restricted refs |
| High overall dashboard score → READY | Critical accuracy/uniqueness FAIL | Consumer-specific hard gates |
| Green JUnit → clean data | Tests can PASS when catching FAILs | Separate code/data readiness |

## 41. Key Takeaways

**Data profiling and an impact-prioritized issue register** form an end-to-end control chain: **define population → verify manifest → separate attempts/canonical/business grain → profile by dimension → evaluate rules and evidence → reconcile references/source–target → assign dispositions → build issue register → prioritize with owner/SLA → remediate and verify**.

The fixture has **14 expected source events**, **13 delivery attempts**, **12 canonical events**, and **11 arriving by cutoff**. Across 12 canonical events, eight rules produce **96 observations = 86 PASS + 9 FAIL + 1 UNKNOWN**; **7 unique quarantined**, **5 accepted** totaling **157.000 VND** with exact parity PASS. Even so, **Finance full-source remains BLOCKED** due to two missing source events by count, one late event, a duplicate business key, and ledger discrepancies.

The eight issues are ranked by **severity, scope, urgency, and uncertainty**, yet scores never replace evidence: **50.000 VND absolute ledger delta**, **507.000 VND gross duplicate-group amount**, and **two missing source IDs with UNKNOWN value** are **three distinct exposure types that must not be summed as "total loss."** The value of profiling lies not in the number of charts or rule FAILs, but in **pinpointing what is wrong, explaining impact without exaggeration, routing to the right owner, and proving data is safe for its intended use**.
