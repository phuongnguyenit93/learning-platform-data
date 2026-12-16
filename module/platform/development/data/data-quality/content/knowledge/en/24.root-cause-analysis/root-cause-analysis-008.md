# Identifying Root Causes and Error Amplification Factors

> **Chapter:** Root Cause Analysis  
> **Module:** DATA_QUALITY  
> **Objective:** Distinguish the root cause that created defective data, enabling conditions, propagation mechanisms, and failed control barriers; formulate hypotheses and verify them using lineage, snapshots, and truth sources; quantify blast radius at the proper grain; apply data profiling, PostgreSQL, and Java 17 to reproduce errors, evaluate containment, fixes, and prevention controls; and present an evidence-backed RCA rather than speculation.

## 1. End-to-End Scenario: Two Small Defects Become a Corrupt Revenue Report

Sales system `SALES_A` sends SALE transactions into `orders_raw`, through `orders_curated`, and finally into `revenue_mart`. Every event must carry the billed `customer_id`. A producer mapping change caused two events to emit blank strings instead of customer IDs; the validation rule **checked only `IS NOT NULL`**, so both still reported PASS. Transformation then routed them into customer bucket `UNKNOWN`. At the same time, the broker redelivered one record, yet the mart consumer did not enforce idempotency by logical event key, causing revenue to be added twice.

### 1.1. Simulated Dataset

| Event | Customer per Independent Truth | `customer_id` in Raw | Amount VND | Notes |
| --- | --- | --- | ---: | --- |
| E01 | C01 | C01 | 50 | Normal. |
| E02 | C02 | C02 | 80 | Normal. |
| E03 | C03 | `""` | 100 | Producer mapping emitted empty string; delivery retried. |
| E04 | C04 | C04 | 40 | Normal. |
| E05 | C05 | C05 | 120 | Normal. |
| E06 | C06 | `"  "` | 60 | Producer mapping emitted business-blank string. |
| E07 | C07 | C07 | 75 | Normal. |
| E08 | C08 | C08 | 25 | Normal. |

The source manifest expects **8 logical events** E01–E08. Raw holds **9 transport deliveries** because E03 was delivered twice. Amounts above are integer VND in the fixture for clarity; real money requires `NUMERIC`/`BigDecimal`, currency/unit/rounding policies, and voucher reconciliation.

<text strong>Three impacts to separate:</text>

- **Source defect:** E03 and E06 lack valid `customer_id` values even though customers exist per billing records. 2/8 logical events are impacted by the mapping defect.
- **Barrier escape:** the `customer_id IS NOT NULL` rule returned PASS on `""` and `"  "`. This is a **control gap**, not the direct cause of the producer emitting blank strings.
- **Downstream amplification:** the mart grouped both events under `UNKNOWN` (160 VND misattributed by customer) and processed both E03 deliveries as two separate business events, inflating the total by **100 VND**.

Reconciliation:

\[
\text{Correct total over 8 events} = 50+80+100+40+120+60+75+25=550
\]

\[
\text{Erroneous total when adding duplicate E03 delivery} = 550+100=650
\]

**Do not conclude there is only a single root cause**: bad mapping explains missing customers; missing consumer idempotency explains the revenue overcount. The weak rule and `UNKNOWN` fallback pushed customer-attribution damage downstream, yet **did not themselves create the duplicate amount**. A rigorous RCA must explain each symptom with the right causal chain.

### 1.2. Simulated Timeline

```text
08:55  Producer v1: mapping from billing_customer_id works properly
09:05  Deploy producer v2: reads optional loyalty_customer_id instead
09:06  Events E03/E06 appear with blank customer_id
09:07  Parser reads 8 events; IS NOT NULL rule marks all PASS
09:08  Curated falls back blank customer -> UNKNOWN
09:09  Broker replays E03; mart adds E03 effect a second time
09:12  Consumer revenue_mart displays total 650 instead of 550
09:20  Data steward detects UNKNOWN bucket spike
09:28  Invoice source reconciliation proves E03/E06 lack customers
09:32  Control totals prove +100 overcount caused by E03 replay
09:40  Block uncontrolled publish/replay; preserve raw evidence
10:10  Rollback/fix producer mapping; issue new source revision
10:25  Fix blank-check rule and idempotent consumer logic
10:40  Reprocess on pinned snapshot; verify expected keys and uniqueness
10:55  Mart repaired; consumers confirm applied new version
```

This is a training scenario: remediation timestamps and hypotheses **count as verified only once backed by concrete checks/evidence**. In a real incident, never reconstruct a timeline from memory or strictly from ticket creation times.

### 1.3. Investigation Questions to Answer

1. **Where did bad data enter?** Did the producer emit blank values, or did the parser/transform drop IDs?
2. **Why were the two events not blocked?** Did the rule lack a trim/blank predicate, lack required-by-event-type applicability, or fail to execute?
3. **Along which lineage edges did errors propagate?** `Raw → curated → mart → reports/API`, and across which tenants/partitions?
4. **Why did a retry inflate revenue?** Wrong key/grain, missing idempotency, or committing transaction before ACK?
5. **What evidence separates competing hypotheses?** Independent truth sources, source payload hashes, code/config diffs, reference snapshots, decision ledgers, and delivery receipts.
6. **How many records, amounts, and consumers were genuinely affected?** Never equate alert counts or raw delivery counts with business events.
7. **How do we fix both the root defect and propagation mechanisms?** Must re-verify against source revisions, historical data, rules, consumer state, and SLAs.

## 2. RCA Vocabulary: Separating Cause, Mechanism, and Symptom

### 2.1. Conceptual Layers

| Concept | Working Definition | Example |
| --- | --- | --- |
| **Symptom** | What we directly observe. | `UNKNOWN` bucket rises; revenue total reads 650. |
| **Data defect** | Contract/truth violation at the proper grain. | SALE carries blank `customer_id` while invoice truth requires C03. |
| **Trigger** | Event that initiated the failure chain. | Deploying producer v2 at 09:05. |
| **Root cause** | Evidence-backed mechanistic fault whose proper repair prevents recurrence of the defect class in scope. | Mapping read optional loyalty ID instead of required billing customer ID. |
| **Contributing factor** | Increases likelihood or impact, though not necessarily sufficient alone to create the bug. | Lack of contract regression tests covering missing loyalty IDs. |
| **Failed control** | Safeguard meant to detect/block defects that failed to operate properly. | Rule checked SQL NULL only, ignoring blanks; publish gate ignored required failures. |
| **Propagation mechanism** | How the defect travels or transforms across systems. | Curated assigned `UNKNOWN`; mart published without filtering incomplete rows. |
| **Amplifier** | Multiplies affected record counts, amounts, or downstream consumers. | Non-idempotent E03 replay added 100 to revenue. |
| **Detection point** | Where the signal first becomes observable. | Data steward spotted the `UNKNOWN` bucket spike in the mart. |
| **Blast radius** | Impacted logical records, versions, data products, and consumers. | E03/E06 and customer attribution reports; E03 duplicated mart effect. |

"Root cause" is not a magic label pinned onto one final component. One incident can have **multiple defect streams and multiple root causes**. The standard is evidence and counterfactual verification, not finding "one person to blame."

### 2.2. Separating **Creating the Defect** from **Failing to Stop It**

The producer emitting `""` is the **cause of the invalid raw value**. The `IS NOT NULL` rule passing `""` is the **reason the defect escaped control**. These are two separate causal questions:

- "Why was the input invalid?" → producer mapping.
- "Why was invalid input still published?" → rule contract/gate.

Fixing only the rule means producer v2 keeps emitting bad data, flooding quarantine. Fixing only the producer leaves E03/E06 historical records and rule gaps intact, letting a similar bug escape next time. An RCA requires **source-level prevention and defensive barriers**.

### 2.3. Cause of Defect vs. Cause of Amplification

The E03 replay did not **cause** E03's blank customer ID; it doubled revenue because the mart **failed to deduplicate logical events**. Two root causes can coexist:

1. Producer mapping selected the wrong semantic source field → blank ID.
2. Mart consumer keyed on `delivery_id`/append rather than logical key and authoritative revision → duplicate business effect.

Test each mechanism with controlled replay. If source replays E03 while the mart is idempotent, **no** overcount happens; if producer mapping is fixed while the mart remains non-idempotent, overcount still occurs on broker retries. This proves the two faults are largely independent.

### 2.4. "Human Mistake" Is Almost Always Too Shallow

Concluding `"a developer wrote the wrong mapping"` will not prevent recurrence. Dig further:

- Did the schema/semantic field contract explicitly mandate `billing_customer_id` for SALE?
- Did test fixtures cover invoices **lacking a loyalty ID**?
- Did code review assess downstream DQ rules and data products?
- Did deployment include shadow comparison or cohort canaries, or only parser smoke tests?
- Why did data quality report PASS on blank values?
- Why could the consumer apply the same logical event twice?

Never turn an RCA into hunting individuals to blame. Technical, procedural, and organizational causes often coexist, yet reports must cite **evidence and actionable owners**, never speculation on personal motives.

### 2.5. Classifying Hypothesis Certainty Tiers

| Tier | How to Phrase | Condition |
| --- | --- | --- |
| `OBSERVED` | "Raw E03 contains blank `customer_id` in snapshot S12." | Raw bytes/hashes/snapshots and reproducible queries exist. |
| `HYPOTHESIS` | "Producer v2 may have changed field mapping." | Time correlation only; no code/config diff or replay yet. |
| `SUPPORTED` | "Deploy v2 coincided with defect onset; diff touches mapping." | Multiple aligned signals, yet competing explanations remain. |
| `VERIFIED_CAUSAL` | "On identical fixtures, v1 emits C03, v2 emits blank; rollback/patch restores C03 and passes checks." | Controlled replay/diff with pinned scope, versions, and evidence. |
| `REJECTED` | "Delayed reference CDC caused blank raw customer ID." | Raw payload was already blank **before** reference lookup; fails to explain raw symptom. |
| `UNKNOWN` | "Insufficient raw snapshot to attribute defect to producer vs parser." | Insufficient evidence; never fabricate a cause. |

A cause may remain `SUPPORTED` rather than verified if production artifacts expired past retention. Document **conclusion limits** transparently instead of inflating certainty to polish the report.

## 3. Evidence Rules: Pinpointing the First Layer Where Error Appears

### 3.1. Finding the First Bad Boundary

Trace the same event across layers under the **same source revision, as-of timestamp, and rule version**:

```text
Independent billing truth: E03 -> customer C03
Producer serialization v2: E03 -> customer ""
Raw receipt/hash S12: E03 -> customer ""
Parser output: E03 -> customer ""
Curated: E03 -> customer UNKNOWN
Revenue mart: E03 -> UNKNOWN twice after replay
```

The first layer exhibiting the error is **producer output v2**, not curated. Inspecting only the mart could tempt investigators to blame the `COALESCE` transform, even though transform merely **masked/routed** an existing defect.

Had raw producer emitted C03 while parser output turned blank, the root cause would shift to parser/normalization/schema-version handling. **Never conclude prior to capturing evidence immediately before and after the transformation boundary.**

### 3.2. Layer-by-Layer Evidence Matrix

| Layer | Key / Snapshot | Evidence to Preserve | Question Answered |
| --- | --- | --- | --- |
| Source truth | Invoice ID, billing as-of, version | Vouchers / authoritative customer link. | Who is the real customer C03? |
| Producer | Build/commit/config, serialized payload hash | v1/v2 outputs on identical input. | Where did mapping diverge? |
| Transport | Topic/partition/offset/delivery ID | Receipts and payload versions. | Was the event replayed, dropped, or altered? |
| Parser | Schema/version, parse logs | Canonical output, error codes. | Did blank/null/type change? |
| DQ evaluator | Rule ID/version, `evaluated_at`, result/evidence | P/F/U/N/A/M, reason codes. | Was the right contract enforced? |
| Transform | SQL hash, reference snapshot, lookup conditions | Input/output comparison. | Why did `UNKNOWN` appear? |
| Curated | Logical key, current revision, watermark | Set-level reconciliation. | Does each business event have one current row? |
| Mart/consumer | Applied version, effect/idempotency key | Ledger/aggregates/control totals. | Why was money added twice? |

**Table names alone are insufficient lineage**: you need transform versions, job runs, input snapshots/partitions, business `as_of` timestamps, and consumer applied versions. Without pinning them, two production queries might read different snapshots and produce conflicting "evidence."

### 3.3. Separating Observation, Inference, and Conclusion

A well-structured RCA note:

```text
OBSERVATION:
  E03 payload hash H12 has customer_id=""
  invoice truth snapshot B9 maps E03 -> C03
  producer v2 deployed at 09:05

HYPOTHESIS:
  producer mapping reads optional loyalty_customer_id

TEST:
  replay same invoice fixture with v1 and v2,
  pin config/schema, compare serialized customer_id

FINDING:
  v1 emits C03, v2 emits ""
  patch v3 using billing_customer_id emits C03

CONCLUSION:
  mapping regression verified as cause of missing customer_id
```

Do not stamp `VERIFIED` merely because **a dashboard line shifted after deployment**; temporal coincidence does not prove causation. Similarly, a passing patch test run where source snapshots and other controls also changed fails to isolate the specific mechanism.

### 3.4. Negative Evidence Is Also Conditional

`"Customer C03 not found in reference"` does not prove the customer does not exist if reference CDC has not finalized. Verify:

- Reference snapshot/keyspace readiness per tenant and source.
- Event `business_as_of`.
- Valid-time intervals and retroactive corrections.
- Business-owner-approved closed-world assumption.

If reference readiness is incomplete, existence checks should report `INSUFFICIENT_DATA`, not FAIL. A blank raw `customer_id` **needs no reference lookup** to establish a required-field failure, whereas confirming the **right customer** requires an independent truth source.

### 3.5. Completely Missing Data Has No "Bad Row" to Query

If expected event E09 never reached raw, `SELECT * FROM orders_raw WHERE event_id='E09'` returns zero rows. Never conclude "no errors" from an empty query result. Rely on an independent expected key inventory/manifest or source sequence range; if the source is not yet closed, classify as `MISSING_SOURCE_PENDING` and report readiness status.

### 3.6. Evidence Preservation Practices

1. Store raw evidence locators and canonical payload hashes per policy.
2. Attach source manifests, producer builds, and schema/rule/reference versions.
3. Never modify raw snapshots to fit a theory; issue a new correction version instead.
4. Enforce ACLs and retention on PII; never paste invoice or customer IDs into public channels.
5. Record queries, parameters, and `executed_at`/`as_of` timestamps for reproducibility.
6. For audit-grade artifacts, verify digests/contents from trusted stores; a self-reported `sealed=true` flag is insufficient.
7. Log who approved or refuted each hypothesis and which evidence could not be recovered.

## 4. Building a Causal Timeline, Not Just Sorting Timestamps

### 4.1. Event Time, Ingest Time, Detection Time, and Confirmation Time

| Timestamp | Meaning | When Used |
| --- | --- | --- |
| `event_at` | Business transaction occurred. | Truth/as-of alignment, business windows. |
| `source_committed_at` | Producer committed payload/revision. | Pinpointing source defect onset. |
| `ingested_at` | Transport/raw received delivery. | Identifying replays and arrival lag. |
| `processed_at` | Parser/transform executed. | First bad boundary and queue delay. |
| `evaluated_at` | Rule ran and emitted decision. | Whether DQ safeguards executed. |
| `published_at` | Curated/mart generation published. | Exposure start time. |
| `consumer_applied_at` | Consumer applied state/decision. | True downstream exposure window. |
| `detected_at` | Monitor or user noticed symptom. | MTTD; not equivalent to onset. |
| `confirmed_at` | Evidence verified real impact. | Confirmation latency and runbook metrics. |

Log timestamps often reflect **recorded** time rather than **occurred** time, especially under CDC or replay. Store both when material. Never take `ABS(t2−t1)` to hide negative durations caused by clock skew or out-of-order events.

### 4.2. Ordering by Causality

```mermaid
flowchart TD
    T["Invoice truth C03"] --> M["Producer v2 mapping optional loyalty field"]
    M --> B["Serialized E03 customer blank"]
    B --> P["Parser preserves blank"]
    P --> Q["DQ non-null rule incorrectly PASS"]
    Q --> C["Curated fallback UNKNOWN"]
    C --> U["Wrong customer attribution E03/E06"]
    TR["At-least-once transport / retry policy"] --> D["Broker duplicate delivery E03"]
    D --> N["Mart lacks logical-event idempotency"]
    N --> R["Revenue sum 650 instead of 550"]
    Q --> G["Publish gate receives misleading PASS"]
    G --> E["Bad data exposed to consumers"]
```

This diagram is a **hypothesis model requiring verification**. Notice the transport/retry branch is drawn separately—**it does not imply blank IDs caused broker retries**. Replay and mapping bugs can be independent branches; gather evidence per edge and distinguish legitimate at-least-once delivery from duplicate effect application.

### 4.3. A Propagation Timeline Needs Explicit Versions

```text
09:06 raw S12 has bad E03/E06
09:07 DQ rule-v1 marks both PASS
09:08 curated generation G11 includes UNKNOWN customers
09:09 delivery retry D09 of E03
09:12 mart generation M6 includes overcount
09:20 monitor detects UNKNOWN spike
09:32 finance truth confirms +100 overcount
10:40 curated G12 revalidated on source S13
10:55 finance mart M7 applied and reconciled
```

Without recording `G11/G12/M6/M7`, a query at 11:00 sees the repaired mart and reports "no error," erasing proof that **consumers used bad numbers at 09:12**. An RCA must preserve both **historical exposure** and **current recovery**, never overwriting history.

### 4.4. Avoid Mixing Two Time Clocks

A source batch expected complete at 09:00 had its manifest sealed at 09:25, and the detector flagged the gap at 09:27. Report both:

- Business deadline → detection: 27 minutes.
- Source manifest sealed → detection: 2 minutes.

**These are two distinct SLIs.** When diagnosing "late detection," do not blame the detector for all 27 minutes if 25 minutes came from source manifest lag; conversely, do not minimize end-to-end user impact as just 2 minutes. Report both **upstream readiness** and **detector scheduling**.

## 5. Scoping Blast Radius Before Choosing Remediation

### 5.1. Three Distinct Populations

1. **Source defect population:** logical events emitted erroneously by the source, e.g., E03/E06.
2. **Downstream exposed population:** outputs/consumers that actually consumed bad data, e.g., revenue mart M6 and customer reports.
3. **At-risk/unknown population:** unverified slice due to missing raw data, reference lag, rule timeouts, or missing lineage; **never** dump all of it into confirmed affected.

When 1,000 events are expected yet only 900 arrive—with 10 proven FAIL and 100 still missing—do not cite `10/900` as the true rate across all 1,000; nor classify 100 missing source events as 100 record-validity FAILs. Report **confirmed defects, unassessable, missing source, and verified healthy** separately.

### 5.2. Quantifying by Grain

| Quantity | Fixture Value | Grain |
| --- | ---: | --- |
| Source manifest expected | 8 | Logical events. |
| Raw deliveries | 9 | Transport delivery IDs. |
| Distinct raw events | 8 | `(tenant, source, event_id)`. |
| Missing customer IDs | 2 | Logical events. |
| Blank/misattributed amount | 160 VND | Logical sale amount. |
| Duplicate delivery candidates | 1 extra | Transport attempts. |
| Mart duplicated logical effects | 1 extra | Consumer effect. |
| Revenue overcount | 100 VND | Amount delta vs independent truth. |
| DQ false PASS on required customer | 2 | Rule instances. |

Do **not add these numbers together** as though they share one unit. A single incident can break customer attribution while simultaneously inflating totals; "affected amount" depends on whether you measure misattributed logical event value or net monetary discrepancy.

### 5.3. Scoping by Tenant, Source, and Business Domain

Logical event keys should contain `(tenant_id, source_system, event_id)`. Joining purely on `event_id` risks collisions across tenants, fabricating false "duplicates" or leaking cross-tenant data. For CDC, include `source_revision` / effective version when auditing history; for current projections, enforce one authoritative row per logical key.

Never run one global `COUNT(DISTINCT event_id)` across all sources and tenants to judge uniqueness. One valid `SALE` and one valid `REFUND` sharing an `order_id` are two legitimate business events when the contract grain is the event.

### 5.4. Scoping by Effective Time Window

Mapping v2 was active from 09:05 to 10:10, yet only invoices lacking a loyalty ID broke. Candidate affected population:

```text
source = SALES_A
producer_version = v2
source_committed_at in [09:05,10:10)
event_type = SALE
loyalty_customer_id blank/missing
```

**This is a candidate filter**, not proof every matching row failed. Reconcile against independent billing customers and source/batch variants. When pipelines replay historical events inside this window, source commit time and business event time can diverge widely.

### 5.5. Bucketing *Confirmed / Suspected / Unaffected*

| Bucket | Assignment Rule | Example |
| --- | --- | --- |
| Confirmed affected | Verified source/truth mismatch or duplicate consumer effect. | E03/E06 blank; E03 mart counted twice. |
| Suspected | Matches producer version/cohort yet lacks truth/evidence. | v2 event lacking invoice link while truth service is down. |
| Verified unaffected | Checked under identical input/version/grain and verified against truth. | E01/E02; customer IDs match vouchers. |
| Out of scope | Contract explicitly exempts record from the rule. | `HEARTBEAT` events rather than `SALE`. |
| Unknown / measurement gap | Expected key absent or rule execution produced no result. | Missing partition; rule worker timeout. |

The principle **missing evidence ≠ unaffected** is critical when communicating blast radius to business owners.

## 6. RCA Tools: 5 Whys, Fishbone Diagrams, and Fault Trees

### 6.1. 5 Whys Generate Hypotheses, Not Proofs

A chain for E03/E06 wrong customers:

| Asking "Why?" | Hypothesis / Answer | Required Evidence |
| --- | --- | --- |
| 1. Why was customer `UNKNOWN`? | Curated applied a fallback when customer ID was blank. | Transform SQL v4, input/output snapshots. |
| 2. Why was input blank? | Producer serialized `customer_id=""`. | Raw bytes / source payload hash. |
| 3. Why did producer emit blank? | Mapping v2 selected optional loyalty ID. | Commit/config diff and producer replay. |
| 4. Why wasn't bad mapping caught pre-deploy? | Tests only used invoices carrying loyalty IDs. | Regression fixtures / coverage logs. |
| 5. Why didn't the gate block it? | Rule `IS NOT NULL` passed blank strings and publish gate trusted outcome. | Rule v1 SQL + rule decisions/evidence. |

**Question 5 branches sideways** rather than being "the cause of mapping v2." In practice, branch **defect origin** separately from **failed detection/control** whenever causality is no longer strictly sequential. "5" is not magic; stop once you reach actionable, verifiable mechanisms with clear owners.

### 6.2. Capability-Grouped Fishbone Diagram

```text
                               Bad Data Quality and Propagation
  SOURCE / PRODUCER          RULE / CONTRACT        PIPELINE / CONSUMER
  - wrong mapping v2         - null-only check      - fallback UNKNOWN
  - optional loyalty field   - missing blank test   - publish without gate
  - schema drift             - applicability gap    - non-idempotent replay
                \                  |                     /
                 \_________________|____________________/
                                   |
  CHANGE / DELIVERY            PEOPLE / PROCESS       OBSERVABILITY
  - no same-fixture diff     - unclear ownership    - no source manifest
  - weak canary cohorts      - no risk review       - alerts from arrived only
  - no shadow replay         - RCA delayed          - missing evidence hashes
```

Fishbone branches represent **candidate hypotheses to test**. Never declare "lack of training" or "unclear ownership" a root cause merely because it sounds plausible. Ground claims in artifacts and approval trails; unrelated process flaws become standalone improvement items rather than forced causal roots.

### 6.3. Fault Tree for a Specific Consequence

`UNKNOWN_CUSTOMER_PUBLISHED` typically requires an **AND** gate:

```text
PUBLISHED_WRONG_CUSTOMER
  AND:
    - SOURCE_CUSTOMER_ID_WRONG
    - VALIDATION_DID_NOT_BLOCK
    - DOWNSTREAM_USED_OR_DEFAULTED_BAD_VALUE
```

`REVENUE_OVERCOUNT` triggers when **AND**:

```text
REVENUE_OVERCOUNT
  AND:
    - DUPLICATE_DELIVERY_OR_REPLAY
    - CONSUMER_APPLIES_NON_IDEMPOTENT_ADDITION
```

If the source emits **two distinct business events** with the same amount, that is not a duplicate and must be counted twice. Fault trees hold only when "same logical event" is pinned by tenant, source, `event_id`, and `source_revision`.

### 6.4. Incidents Typically Have Multiple Necessary Conditions

If mapping v2 fails yet the blank rule blocks it, **the source defect still exists**, but corrupt records do not reach consumers. If the rule is weak yet source v1 is valid, the symptom never appears. Both act as **necessary conditions for publishing bad customers** in this scenario, yet play **distinct roles** in remediation.

An error caught in staging still warrants a source RCA; `"no downstream incident"` is never an excuse to ignore upstream defects.

### 6.5. Running 5 Whys Across Two Incident Families

Never force "customer became `UNKNOWN`" and "revenue overcounted" into one linear Why chain:

**Branch A — missing customer:** producer mapping regression → bad source field → weak validation → fallback/propagation.

**Branch B — duplicate total:** broker at-least-once retry (valid transport behavior) → mart lacks consumer idempotency → duplicate effect.

In Branch B, **broker replay is not necessarily a bug**. The transport may be designed for at-least-once delivery; the true root cause is the consumer breaking its exactly-once-effect contract. Trying to "fix the broker so it never retries" risks message loss without fixing the real defect.

## 7. Proving Causality: Counterfactuals and Controlled Tests

### 7.1. Temporal Correlation Is Not Enough

Deploying v2 at 09:05 and seeing defects spike at 09:06 is a strong lead, yet alternative explanations exist:

- Billing source changed schema or dataset composition simultaneously.
- Rule or reference snapshots changed at the same time.
- The parser deployed a different version.
- Today's incoming events naturally lacked loyalty IDs more often.
- Worker retries or scheduled jobs reprocessed older data.

Comparing pre- vs. post-deploy across **different cohorts, source snapshots, or reference versions** risks mistaking *confounding* or mix shifts for causation.

### 7.2. Counterfactual Checks

Strong causal proof for the mapping regression:

```text
Same immutable source invoice fixture E03:
  billing_customer_id = C03
  loyalty_customer_id = null

producer v1, same schema/config -> customer_id=C03
producer v2, same schema/config -> customer_id=""
producer v3 patch, same fixture -> customer_id=C03
```

Varying only the mapping implementation and observing the exact predicted output shift strongly supports causation. Where timestamps or references affect outputs, pin clock, `as_of`, configs, and inputs across runs.

### 7.3. Isolating the Barrier Escape Hypothesis

Test **identical payloads**:

```sql
SELECT
    event_id,
    customer_id,
    customer_id IS NOT NULL
        AS old_nonnull_rule_pass,
    customer_id IS NOT NULL
      AND BTRIM(customer_id) <> ''
        AS new_required_value_rule_pass
FROM (
  VALUES
    ('E03',''::text),
    ('E06','  '::text),
    ('E01','C01'::text),
    ('E99',NULL::text)
) AS s(event_id, customer_id);
```

Expected:

| Event | Old Predicate | New Predicate |
| --- | --- | --- |
| E03 `""` | true | false |
| E06 `"  "` | true | false |
| E01 `C01` | true | true |
| E99 SQL NULL | false | false |

PostgreSQL's default `BTRIM` strips standard ASCII spaces, not every invisible Unicode character. If the contract forbids wider whitespace classes, standardize a shared normalization policy across SQL and Java and verify semantic identity—never silently strip arbitrary characters from business IDs.

### 7.4. Isolating the Replay Hypothesis

Hold **identical logical source events** and compare:

```text
Input A: [E01..E08]
Input B: [E01..E08, identical-delivery-of-E03]

Source-truth total = 550
Correct current/consumer total for A = 550
Correct current/consumer total for B = 550
Broken append-based consumer total for B = 650
```

If an idempotent consumer on Input B still inflates the total, investigate event keys, revisions, or truth mismatches. If Input A already outputs 650, replay is not the sole cause; search for transform, fan-out join, or FX conversion defects.

### 7.5. 2×2 Matrix to Decouple the Two Mechanisms

| Producer Mapping | Consumer Effect | Expected Customer Attribution | Expected Revenue Total with E03 Replay |
| --- | --- | --- | ---: |
| v1 valid | Idempotent | Accurate | 550 |
| v2 broken | Idempotent | Wrong E03/E06 | 550 |
| v1 valid | Append-based (bug) | Accurate | 650 |
| v2 broken | Append-based (bug) | Wrong E03/E06 | 650 |

This matrix demonstrates **two independently testable causal axes**. Fixing producer mapping restores customer attribution, yet **is insufficient** to fix the overcount. Fixing consumer idempotency restores total revenue, yet **is insufficient** to fix missing customers. This provides the foundation for prioritizing multi-pronged remediation.

### 7.6. Testing Hypotheses with Negative Controls

Suppose source `ERP_B` did not deploy v2 while sharing reference snapshot R9. Seeing no blank-customer spike in `ERP_B` serves as a **useful negative control**, though it does not uniquely prove producer v2 caused the bug since input distributions may differ. Stronger controls include:

- Identical invoice fixtures before/after mapping changes.
- Holding schema, reference snapshots, and timestamps equal.
- Comparing builds across the same tenant/cohort in canary runs.
- Reconciling against authoritative source truth.
- Grouping defect rates by producer version rather than calendar day alone.

When re-running production data actively to test a hypothesis, execute inside an **isolated test/shadow pipeline** with PII protections and zero live side effects to billing or marketing.

### 7.7. Limits of Causal Inference When Intervention Is Impossible

In multi-source incidents where v2 cannot be rolled back or full truth cannot be replayed due to retention or privacy limits, record explicit **confidence levels** and remaining uneliminated hypotheses. Useful techniques include:

- Natural experiments / canary cohorts already deployed.
- Change-point and before/after comparisons *controlling for cohort composition*.
- Rule/SQL code diffs and temporal lineage.
- Independent audit / source-truth samples.
- Difference-in-differences **only if** parallel-trends assumptions hold and comparison groups are compatible.

Never drop a PSI/drift score or p-value into an RCA and call it causal proof. Distribution shifts can reflect genuine business campaigns, missing sources, or schema migrations rather than defects.

## 8. Classifying Faults Across the Six DQ Dimensions to Prevent Misdiagnosis

### 8.1. Completeness

`customer_id=""` on a SALE is a **field completeness FAIL** under the required-value contract. Yet **batch source completeness** still stands at 8/8 expected logical events. A dashboard showing `arrival_coverage=100%` does not negate two field-level defects.

If the source fails to send E09 altogether, record-level required-field rules never even run on it; rely on an expected source manifest to catch the drop. Emit `MISSING_SOURCE` and enforce timeliness deadlines rather than reporting 100% row-level PASS across 8 arrived records.

### 8.2. Validity

`""` parses cleanly as a JSON string syntactically, yet **fails the business required-value validity rule**. Similarly, customer code `C?` may pass non-blank and regex checks while remaining absent from the effective customer list. Inspect the right contract layer:

```text
JSON parseability
  -> schema type/path
  -> required/conditional applicability
  -> business domain / reference validity
```

Never loosen a length regex as a "quick fix" when the real source issue is broken semantic mapping.

### 8.3. Accuracy

Mart `amount=650` vs. independent billing truth 550 establishes an **aggregate accuracy/reconciliation defect** in the report total. Explain the delta at the level of individual logical events and duplicate effects rather than seeing `+100` and guessing FX errors.

Copies like `orders_curated` and `revenue_mart` can agree with each other while both being wrong. Accuracy requires an **independent truth source** or verified vouchers aligned on grain, unit, currency, rounding, and `as_of`.

### 8.4. Consistency

Raw customer blank, curated `UNKNOWN`, and billing truth `C03` represent a **cross-system mismatch**. Valid customer code changes (SCD2 merges/splits) can look like inconsistencies if historical events are joined against current references; pin valid-time reference snapshots instead.

The mart inflating E03 from 100 to 200 is a mismatch between expected logical-event aggregates and materialized effects. Separate inconsistencies caused by **join multiplicity, missed corrections, or stale consumer revisions** from source defects.

### 8.5. Uniqueness

Two transport deliveries for E03 **can be completely normal** under at-least-once delivery. Error arises when the mart applies two logical effects under the same idempotency key; **never** treat broker retries automatically as duplicate business events.

One order can legitimately emit multiple line items or distinct events; enforcing `UNIQUE(order_id)` across an event-history table causes **false-positive rules**. Specify grain cleanly: one current row per `(tenant, source, event_id)`, while append-only history may hold multiple `source_revision` entries protected by version guards.

### 8.6. Timeliness

Detecting the problem at 09:20 does not mean the defect started at 09:20; bad source events began at 09:06. Finishing backfill at 10:55 **does not erase** the historical timeliness breach. Separate lag metrics:

- `event → ingest` lag.
- `manifest seal` lag.
- `ingest → DQ evaluation` lag.
- `DQ decision → publish` lag.
- `publish → consumer applied` lag.
- `incident onset → detection / confirmation / verified recovery`.

If a source stops arriving, latency histograms over received records stay artificially healthy; monitor expected source/partition inventories and watermarks separately.

### 8.7. Separating Verdict Statuses and Execution Health

| Observation | DQ Assessment | RCA Focus |
| --- | --- | --- |
| E03/E06 blank under explicit SALE contract | Verified FAIL required customer. | Mapping defect + weak rule/pass gate. |
| E03 replayed and mart added twice | Consumer consistency/uniqueness FAIL. | Idempotency defect. |
| Reference incomplete at event time | `U` for reference existence. | Reference availability / CDC lag. |
| Rule timed out with no result | `MISSING_RESULT` in collection. | Rule engine / measurement incident. |
| REFUND proven excluded from SALE-only rule | `N/A`. | Do not treat as missing data. |
| Evidence hash/snapshot mismatch | Stale/untrusted result. | Collector / provenance / contract defect. |

For trustworthy blast radius metrics, keep confirmed P/F, `U`, verified `N/A`, `MISSING`, and source gaps strictly distinct. **Never coerce `U`/`M` into PASS to shrink incident metrics**, nor inflate `U` into confirmed FAIL.

## 9. Propagation Graph and Control Points

### 9.1. Blast Radius Is a Versioned Graph, Not Merely a Table List

```mermaid
flowchart LR
    A["Billing truth / source invoices"] --> B["Producer build v2"]
    B --> C["Raw snapshot S12"]
    C --> D["Parser + DQ v1"]
    D --> E["Curated generation G11"]
    E --> F["Revenue mart M6"]
    E --> G["Customer analytics"]
    F --> H["Finance report"]
    F --> I["Executive dashboard"]
    F --> J["Fraud feature store"]
    D -. "quality gate should block" .-> K["Quarantine + review"]
    E -. "revision after fix" .-> L["Curated generation G12"]
    L --> M["Revenue mart M7"]
    M --> N["Consumer ACK checkpoints"]
```

Never assume every descendant of `E` **actually ingested corrupt data**. Verify:

- Did the consumer read `G11`/`M6` during the exposure window?
- Did tenant/source/window filters exclude E03/E06 for that consumer?
- Did stale caches, snapshots, unscheduled jobs, or external exports alter exposure?
- Has the consumer already adopted `G12`/`M7` and retracted bad effects?
- Do derived artifacts require rebuilds or user notifications?

**Potential exposure** and **confirmed consumption** are separate populations. Without consumer receipts, mark `UNKNOWN_CONSUMPTION` rather than claiming all downstream products were impacted.

### 9.2. Upstream, Mid-Stream, and Downstream Control Points

| Checkpoint | Necessary Condition | Effect When Working |
| --- | --- | --- |
| Producer contract test | SALE requires non-blank billing customer / semantic field. | Prevents invalid source emission. |
| Raw admission schema/validity | Valid types, domains, conditional required fields. | Quarantines E03/E06 prior to curated. |
| Reference / as-of validation | Snapshot ready; customer exists. | Blocks orphans without false-FAIL on lag. |
| Publish quality gate | Mandatory P/F/U/missing/evidence coverage satisfied. | Prevents publishing incomplete/untrusted generations. |
| Curated current uniqueness | Stable logical key and source revision guard. | Prevents duplicate current rows. |
| Mart consumer inbox/idempotency | Each logical business effect applies strictly once. | Prevents E03 replay from doubling revenue. |
| Reconciliation | Source truth control totals and consumer ACKs match. | Catches and corrects errors before formal reporting. |

A valuable RCA explains **why each barrier failed or did not exist**. Avoid reflexively adding rules at every stage regardless of alerting cost, latency, ownership, and false positives; place controls intentionally by risk and contract.

### 9.3. Failure Containment vs. Repair

Keep distinct:

```text
09:40 containment:
  freeze M6 publication, quarantine new blank customers,
  disable unsafe replay to mart, retain source evidence.

10:10 source fix:
  producer v3 selects authoritative billing ID,
  emit corrected source revision for affected events.

10:25 defense fix:
  DQ rule checks nonblank and meaningful ID;
  consumer effect becomes idempotent by logical key.

10:40 data repair:
  backfill/re-evaluate affected source windows,
  source→curated→mart reconciliation, rule evidence.

10:55 downstream recovery:
  required consumers applied new generation,
  historical wrong report exposure documented.
```

A `freeze` **does not fix already-corrupted data**. A source fix **does not automatically repair the historical mart**. A reprocess marked `"SUCCEEDED"` **does not prove all required consumers caught up**. Log every milestone and proof separately.

### 9.4. Uncovering Amplifiers via Fault-Injection Testing

- Re-run the same chunk after DB commit but before broker ACK.
- Replay an identical event carrying the same payload and source revision.
- Deliver an older correction **after** a newer source revision.
- Drop one expected partition while the rest of the batch completes.
- Delay reference CDC; ensure referential rules emit `U` rather than false FAIL.
- Force a rule worker timeout; ensure collector logs `MISSING_RESULT` and the publish gate reacts.
- Delay consumer ACK; ensure recovery is not prematurely declared.
- Join against a reference snapshot holding overlapping validity intervals; check row multiplication.

These tests uncover **mechanisms that amplify scope**, not just content defects. In production environments, run controlled shadow/fault-injection experiments that never cause real financial loss or corrupt live reports.

### 9.5. Measuring Blast Radius Reduction

If the producer still emits 2 invalid records while the admission gate blocks both, **source defect count = 2** stays unchanged while **published bad records = 0**. Report both:

```text
defects_at_source = 2
defects_escaped_dq_gate = 0
confirmed_bad_consumer_effects = 0
quarantined_records = 2
unassessable_or_missing_results = 0
```

Never claim "100% of data is valid" just because published bad records dropped to zero; that may solely reflect **quarantine containment**, while the source still needs fixing so business transactions are not missing. Track time-to-source-correction and post-remediation completeness.

## 10. PostgreSQL: Schema for Truth, Deliveries, Decisions, and Downstream Effects

The SQL examples use **PostgreSQL** and a dedicated `dq_rca` schema. They illustrate the mechanics using **synthetic data**, not a production migration script. Several tables include lineage and version columns essential to avoid drawing false conclusions from `COUNT(*)` alone. When practicing repeatedly, use a governed training database/schema reset per project policy rather than writing test rows into live data.

### 10.1. Expected Logical Event Inventory from Manifest

```sql
CREATE SCHEMA IF NOT EXISTS dq_rca;

CREATE TABLE dq_rca.expected_events (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_window text NOT NULL,
    source_manifest_id text NOT NULL,
    source_manifest_verified boolean NOT NULL,
    expected_event_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    )
);
```

In this fixture, the verified source manifest expects E01–E08. Never derive expected keys from `raw_deliveries`, otherwise a completely missing source or partition would vanish from the denominator. Where a manifest provides only counts or sequence ranges, build a separate control instead of fabricating event IDs.

### 10.2. Independent Truth Source by Business Key

```sql
CREATE TABLE dq_rca.billing_truth (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    truth_snapshot_id text NOT NULL,
    billing_customer_id text NOT NULL,
    expected_amount_vnd numeric(20,0) NOT NULL,
    business_as_of timestamptz NOT NULL,
    truth_verified boolean NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    ),
    FOREIGN KEY (
        run_id, tenant_id, source_system, event_id
    ) REFERENCES dq_rca.expected_events (
        run_id, tenant_id, source_system, event_id
    )
);
```

**Important:** `billing_truth` in this exercise acts as an approved synthetic truth source with verified provenance. In production, verify ownership, completeness, bitemporal versions, invoice validity, and customer relationships. If truth readiness lags, return `INSUFFICIENT_DATA` for accuracy rather than treating curated data as truth.

### 10.3. Raw Deliveries Distinguishing Delivery ID from Event ID

```sql
CREATE TABLE dq_rca.raw_deliveries (
    run_id text NOT NULL,
    delivery_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL
        CHECK (source_revision >= 1),
    producer_build text NOT NULL,
    schema_version text NOT NULL,
    event_type text NOT NULL,
    customer_id text,
    amount_vnd numeric(20,0) NOT NULL,
    payload_hash text NOT NULL,
    source_committed_at timestamptz NOT NULL,
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, delivery_id)
);

CREATE INDEX raw_by_logical_key
ON dq_rca.raw_deliveries (
    run_id, tenant_id, source_system,
    event_id, source_revision
);
```

One event may have multiple deliveries; the same `event_id` with distinct `source_revision` can represent a legitimate correction. Differing `payload_hash` values under the same source revision signal a conflict or canonicalization bug. Never deduplicate blindly on `event_id` without checking the source contract.

### 10.4. Rule v1 Decisions to Expose False PASS

```sql
CREATE TABLE dq_rca.rule_decisions (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    input_payload_hash text NOT NULL,
    outcome text NOT NULL CHECK (
        outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    execution_status text NOT NULL CHECK (
        execution_status IN ('SUCCEEDED','FAILED','TIMEOUT')
    ),
    reason_code text NOT NULL,
    evidence_ref text,
    evaluated_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        event_id, rule_id, rule_version
    )
);
```

This table records **decisions that ran**, which does not prove all expected checks executed; production should generate expected rule instances from a rule catalog and `LEFT JOIN` decisions to catch `MISSING_RESULT`. Decisions must match expected input/reference/rule versions, and PASS/FAIL rows require verifiable evidence.

### 10.5. Current Curated Projection, One Logical Row per Key

```sql
CREATE TABLE dq_rca.curated_current (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    materialization_version text NOT NULL,
    customer_bucket text NOT NULL,
    amount_vnd numeric(20,0) NOT NULL,
    input_payload_hash text NOT NULL,
    published_at timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system, event_id
    )
);
```

The primary key enforces the **current logical event** grain rather than append-only history. Current rows may hold `customer_bucket=UNKNOWN` when source lacks data; if policy permits this only under explicit quarantine or waiver, enforce a publish gate. The DDL itself cannot verify customer validity.

### 10.6. Mart Effects Must Have Their Own Key to Expose Duplicates

```sql
CREATE TABLE dq_rca.mart_effects (
    run_id text NOT NULL,
    effect_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    originating_delivery_id text NOT NULL,
    consumer_generation text NOT NULL,
    customer_bucket text NOT NULL,
    amount_delta_vnd numeric(20,0) NOT NULL,
    applied_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, effect_id)
);

CREATE INDEX mart_effects_by_logical_key
ON dq_rca.mart_effects (
    run_id, tenant_id, source_system,
    event_id, source_revision
);
```

The fixture **intentionally omits a unique constraint** on the logical effect key to reproduce the bug; never copy that omission into production consumers. In real pipelines, enforce inbox/dedup keys, transactional upserts, version guards, or audited reversals so at-least-once deliveries yield exactly-once business effects.

### 10.7. Consumer Checkpoints to Measure Actual Exposure

```sql
CREATE TABLE dq_rca.consumer_checkpoints (
    run_id text NOT NULL,
    consumer_id text NOT NULL,
    required_for_recovery boolean NOT NULL,
    applied_generation text NOT NULL,
    applied_at timestamptz NOT NULL,
    evidence_ref text,
    PRIMARY KEY (run_id, consumer_id)
);
```

A consumer applying generation `M6` containing corrupt data is **confirmed exposed** at the generation level if it actually ingested impacted rows. A consumer appearing only in a dependency graph with no receipt represents **potential/unknown exposure**. Upon remediation, all required consumers must apply and reconcile `M7` rather than stopping at outbox `"dispatched"`.

### 10.8. Evidence from Controlled Producer v1/v2/v3 Replays

```sql
CREATE TABLE dq_rca.producer_replay_checks (
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    build_version text NOT NULL,
    fixture_snapshot_id text NOT NULL,
    serialized_customer_id text,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        run_id, tenant_id, source_system,
        event_id, build_version
    )
);
```

This table stores **evidenced controlled-replay outputs**. Running v1/v2 on different source fixtures proves nothing about mapping causation; pin identical inputs, clocks, configs, and schemas, varying strictly the build/mapping.

## 11. PostgreSQL: Seeding Consistent Fixtures and Reproducing Both Faults

### 11.1. Manifest and Truth for Eight Logical Events

```sql
INSERT INTO dq_rca.expected_events (
    run_id, tenant_id, source_system, event_id,
    source_window, source_manifest_id,
    source_manifest_verified, expected_event_at
)
SELECT
    'RUN1','T1','SALES_A',
    'E' || LPAD(n::text,2,'0'),
    'W09','MANIFEST-S12',true,
    '2026-12-10 09:00:00+07'::timestamptz
       + n * INTERVAL '30 seconds'
FROM generate_series(1,8) AS g(n);

WITH truth(event_id,customer_id,amount_vnd) AS (
    VALUES
      ('E01','C01',50::numeric),
      ('E02','C02',80::numeric),
      ('E03','C03',100::numeric),
      ('E04','C04',40::numeric),
      ('E05','C05',120::numeric),
      ('E06','C06',60::numeric),
      ('E07','C07',75::numeric),
      ('E08','C08',25::numeric)
)
INSERT INTO dq_rca.billing_truth (
    run_id, tenant_id, source_system, event_id,
    truth_snapshot_id, billing_customer_id,
    expected_amount_vnd, business_as_of, truth_verified
)
SELECT
    'RUN1','T1','SALES_A',
    t.event_id,'BILLING-B9',t.customer_id,t.amount_vnd,
    '2026-12-10 09:00:00+07'::timestamptz
        + SUBSTRING(t.event_id FROM 2)::integer
          * INTERVAL '30 seconds',
    true
FROM truth AS t;
```

In production, `truth_verified=true` requires authoritative provenance (invoices/contracts, `as_of`, and access control). Customer IDs above are synthetic tokens rather than real IDs.

### 11.2. Raw Holds Nine Deliveries and Two Blank Customer IDs

```sql
WITH incoming(
    delivery_id, event_id, customer_id, amount_vnd
) AS (
    VALUES
      ('D01','E01','C01',50::numeric),
      ('D02','E02','C02',80::numeric),
      ('D03','E03','',100::numeric),
      ('D04','E04','C04',40::numeric),
      ('D05','E05','C05',120::numeric),
      ('D06','E06','  ',60::numeric),
      ('D07','E07','C07',75::numeric),
      ('D08','E08','C08',25::numeric),
      ('D09','E03','',100::numeric)
)
INSERT INTO dq_rca.raw_deliveries (
    run_id, delivery_id, tenant_id, source_system,
    event_id, source_revision, producer_build,
    schema_version, event_type, customer_id,
    amount_vnd, payload_hash, source_committed_at,
    event_at, ingested_at
)
SELECT
    'RUN1',i.delivery_id,'T1','SALES_A',
    i.event_id,1,'producer-v2','orders-v1','SALE',
    i.customer_id,i.amount_vnd,
    'fixture-hash-' || i.event_id,
    '2026-12-10 09:06:00+07'::timestamptz
      + SUBSTRING(i.event_id FROM 2)::integer
        * INTERVAL '1 second',
    '2026-12-10 09:00:00+07'::timestamptz
      + SUBSTRING(i.event_id FROM 2)::integer
        * INTERVAL '30 seconds',
    CASE WHEN i.delivery_id='D09'
         THEN '2026-12-10 09:09:00+07'::timestamptz
         ELSE '2026-12-10 09:06:15+07'::timestamptz
           + SUBSTRING(i.delivery_id FROM 2)::integer
             * INTERVAL '3 seconds'
    END
FROM incoming AS i;
```

`fixture-hash-*` is **not a real SHA-256 hash**; it simulates two identical E03 deliveries. Since producer v2 deployed at 09:05, all `source_committed_at` values start at 09:06 to align with the timeline. `event_at` is business time and naturally precedes commit/ingest time.

### 11.3. Rule v1 Emits PASS for All Eight Keys

```sql
INSERT INTO dq_rca.rule_decisions (
    run_id, tenant_id, source_system, event_id,
    rule_id, rule_version, input_payload_hash,
    outcome, execution_status, reason_code,
    evidence_ref, evaluated_at
)
SELECT
    e.run_id, e.tenant_id, e.source_system,
    e.event_id,'CUSTOMER_REQUIRED','v1',
    'fixture-hash-' || e.event_id,
    'PASS','SUCCEEDED','CUSTOMER_ID_NOT_SQL_NULL',
    'restricted-rule-v1-' || e.event_id,
    '2026-12-10 09:07:30+07'::timestamptz
FROM dq_rca.expected_events AS e
WHERE e.run_id='RUN1';
```

This is an **intentional negative fixture**: old E03/E06 `PASS` records are **false PASSes against the business contract**, not valid claims. An independent verifier exposes them. Production records must carry true raw payload hashes, versions, and artifact links; the fixture uses `restricted-*` placeholders.

### 11.4. Curated Has All Eight Logical Keys with Wrong Customer Attribution

```sql
WITH one_per_event AS (
    SELECT DISTINCT ON (
        run_id, tenant_id, source_system, event_id
    )
        run_id, tenant_id, source_system, event_id,
        source_revision, customer_id, amount_vnd,
        payload_hash
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY
        run_id, tenant_id, source_system,
        event_id, source_revision DESC, ingested_at ASC
)
INSERT INTO dq_rca.curated_current (
    run_id, tenant_id, source_system, event_id,
    source_revision, materialization_version,
    customer_bucket, amount_vnd, input_payload_hash,
    published_at
)
SELECT
    run_id, tenant_id, source_system, event_id,
    source_revision,'G11',
    CASE
      WHEN customer_id IS NULL OR BTRIM(customer_id)=''
        THEN 'UNKNOWN'
      ELSE customer_id
    END,
    amount_vnd,payload_hash,
    '2026-12-10 09:08:00+07'::timestamptz
FROM one_per_event;
```

`DISTINCT ON` here is safe strictly in the fixture because E03 deliveries share identical payloads and source revision; production must check **same-revision payload conflicts**, select authoritative versions by source sequence, and pin cutoffs. Never pick `MIN`/`MAX` amount or arbitrary first arrival as truth when legitimate source corrections exist.

### 11.5. Mart Applies All Nine Deliveries as Nine Effects

```sql
INSERT INTO dq_rca.mart_effects (
    run_id, effect_id, tenant_id, source_system,
    event_id, source_revision, originating_delivery_id,
    consumer_generation, customer_bucket,
    amount_delta_vnd, applied_at
)
SELECT
    r.run_id,
    'FX-' || r.delivery_id,
    r.tenant_id,r.source_system,r.event_id,
    r.source_revision,r.delivery_id,
    'M6',
    c.customer_bucket,
    r.amount_vnd,
    CASE WHEN r.delivery_id='D09'
         THEN '2026-12-10 09:09:10+07'::timestamptz
         ELSE '2026-12-10 09:08:10+07'::timestamptz
           + SUBSTRING(r.delivery_id FROM 2)::integer
             * INTERVAL '1 second'
    END
FROM dq_rca.raw_deliveries AS r
JOIN dq_rca.curated_current AS c
  ON c.run_id = r.run_id
 AND c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.event_id = r.event_id
WHERE r.run_id='RUN1';
```

**Intentional bug:** the consumer multiplied effects per delivery (nine rows) instead of per stable logical event (eight rows). With retry D09, E03 adds an extra 100. This is a **consumer execution defect**, not the fault of raw duplicate deliveries existing in an at-least-once system.

### 11.6. Checkpoints Confirm Which Generation Consumers Applied

```sql
INSERT INTO dq_rca.consumer_checkpoints (
    run_id, consumer_id, required_for_recovery,
    applied_generation, applied_at, evidence_ref
) VALUES
('RUN1','finance_report',true,'M6',
 '2026-12-10 09:12:00+07','restricted-finance-M6'),
('RUN1','customer_analytics',true,'M6',
 '2026-12-10 09:13:00+07','restricted-analytics-M6'),
('RUN1','fraud_feature_store',true,'M5',
 '2026-12-10 09:12:00+07','restricted-fraud-M5');
```

The first two consumers already applied **bad M6**. `fraud_feature_store` remains on M5 and has no confirmed consumption of M6; however, it still **has not caught up to M7** once remediation requires every consumer on M7. **Never equate "has a dependency" with "was confirmed impacted."**

### 11.7. Controlled Producer Replay Against the Same Fixture

```sql
INSERT INTO dq_rca.producer_replay_checks (
    run_id, tenant_id, source_system,
    event_id, build_version, fixture_snapshot_id,
    serialized_customer_id, evidence_ref
) VALUES
('RUN1','T1','SALES_A','E03','v1','FIXTURE-E03','C03',
 'restricted-replay-v1-E03'),
('RUN1','T1','SALES_A','E03','v2','FIXTURE-E03','',
 'restricted-replay-v2-E03'),
('RUN1','T1','SALES_A','E03','v3','FIXTURE-E03','C03',
 'restricted-replay-v3-E03'),
('RUN1','T1','SALES_A','E06','v1','FIXTURE-E06','C06',
 'restricted-replay-v1-E06'),
('RUN1','T1','SALES_A','E06','v2','FIXTURE-E06','  ',
 'restricted-replay-v2-E06'),
('RUN1','T1','SALES_A','E06','v3','FIXTURE-E06','C06',
 'restricted-replay-v3-E06');
```

The fixture demonstrates **how counterfactual results are stored**, yet a production RCA must prove v1/v2/v3 actually ran on identical immutable inputs with full provenance. **Never pass off manual `INSERT` rows as real verified replay evidence.**

### 11.8. Expected Check Table

| Quantity | Expected |
| --- | ---: |
| Manifest logical events | 8 |
| Billing truth records | 8 |
| Raw deliveries | 9 |
| Distinct raw logical events | 8 |
| Events with blank customer | 2: E03, E06 |
| DQ v1 PASS records | 8 |
| False PASS against required customer | 2 |
| Curated current rows | 8 |
| Curated total amount | 550 |
| Wrong customer bucket amount | 160 |
| Mart effects rows | 9 |
| Mart total amount | 650 |
| Duplicate effect of E03 | 1 extra, +100 |
| Confirmed consumers using M6 | 2 |

These totals stem from the **exact fixture and grains defined above**. Whenever you modify sample rows, re-compute expectations dynamically via the SQL diagnostics below rather than relying blindly on static tables.

## 12. PostgreSQL: Locating the First Bad Boundary via Reconciliation and Profiling

### 12.1. Counting Deliveries and Logical Events Against an Independent Denominator

```sql
WITH expected AS (
    SELECT run_id,tenant_id,source_system,event_id
    FROM dq_rca.expected_events
    WHERE run_id='RUN1'
      AND source_manifest_verified=true
),
arrived AS (
    SELECT
        run_id,tenant_id,source_system,event_id,
        COUNT(*) AS delivery_count,
        COUNT(DISTINCT payload_hash) AS payload_variants
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    GROUP BY run_id,tenant_id,source_system,event_id
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE a.event_id IS NOT NULL
    ) AS arrived_logical_events,
    COUNT(*) FILTER (
        WHERE a.event_id IS NULL
    ) AS missing_source_events,
    COALESCE(SUM(a.delivery_count),0)
        AS raw_deliveries_for_expected_events,
    COUNT(*) FILTER (
        WHERE a.delivery_count > 1
    ) AS logical_keys_with_retries,
    COUNT(*) FILTER (
        WHERE a.payload_variants > 1
    ) AS same_key_conflict_candidates
FROM expected AS e
LEFT JOIN arrived AS a
  ON a.run_id=e.run_id
 AND a.tenant_id=e.tenant_id
 AND a.source_system=e.source_system
 AND a.event_id=e.event_id;
```

**Expected:** `expected=8, arrived=8, missing=0, raw_deliveries=9, keys_with_retries=1, payload_conflict_candidates=0`. This proves **source arrival completeness holds** despite a duplicate delivery; it does **not** prove field values are valid.

To ensure no unexpected sources arrived outside the manifest, run the reverse check:

```sql
SELECT DISTINCT
    r.run_id,r.tenant_id,r.source_system,r.event_id
FROM dq_rca.raw_deliveries AS r
WHERE r.run_id='RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_rca.expected_events AS e
      WHERE e.run_id=r.run_id
        AND e.tenant_id=r.tenant_id
        AND e.source_system=r.source_system
        AND e.event_id=r.event_id
  );
```

Fixture returns **0 rows**. If unexpected keys appear, separate stale manifests or shifted source cohorts from unauthorized injections; never delete them just to force counts to match.

### 12.2. Selecting One Authoritative Source Event Before Profiling

In the fixture, both E03 deliveries share the same payload hash and revision. Profiling query:

```sql
WITH scoped AS (
    SELECT
        run_id,tenant_id,source_system,event_id,
        source_revision,
        COUNT(DISTINCT payload_hash) AS variants,
        COUNT(*) AS deliveries
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    GROUP BY
        run_id,tenant_id,source_system,
        event_id,source_revision
),
stable AS (
    SELECT DISTINCT ON (
        r.run_id,r.tenant_id,r.source_system,r.event_id
    )
        r.run_id,r.tenant_id,r.source_system,
        r.event_id,r.event_type,r.customer_id,
        r.amount_vnd,r.payload_hash,r.producer_build
    FROM dq_rca.raw_deliveries AS r
    JOIN scoped AS s
      ON s.run_id=r.run_id
     AND s.tenant_id=r.tenant_id
     AND s.source_system=r.source_system
     AND s.event_id=r.event_id
     AND s.source_revision=r.source_revision
    WHERE s.variants=1 AND r.run_id='RUN1'
    ORDER BY
        r.run_id,r.tenant_id,r.source_system,
        r.event_id,r.source_revision DESC,r.ingested_at ASC
)
SELECT
    producer_build,event_type,
    COUNT(*) AS stable_logical_events,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
    ) AS sql_null_customer_count,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)=''
    ) AS blank_nonnull_customer_count,
    COUNT(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND BTRIM(customer_id)<>''
    ) AS present_customer_count
FROM stable
GROUP BY producer_build,event_type;
```

**Expected:** 8 stable logical events for `producer-v2`, SQL NULL=0, non-null blank=2, present=6. When handling multiple source revisions, `stable` must select the **source-owner-verified authoritative revision**; `revision DESC` is merely a convenience here because the fixture only has revision 1 and zero conflicts.

### 12.3. Confirming Field Defects Against Billing Truth

```sql
WITH raw_one AS (
    SELECT DISTINCT ON (
        run_id,tenant_id,source_system,event_id
    )
        run_id,tenant_id,source_system,event_id,
        customer_id,amount_vnd,producer_build,payload_hash
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY run_id,tenant_id,source_system,
             event_id,source_revision DESC,ingested_at ASC
)
SELECT
    t.event_id,
    t.billing_customer_id AS truth_customer,
    r.customer_id AS raw_customer,
    t.expected_amount_vnd,
    r.amount_vnd,
    r.producer_build,
    CASE
      WHEN NOT t.truth_verified
        THEN 'INSUFFICIENT_TRUTH_EVIDENCE'
      WHEN r.event_id IS NULL
        THEN 'MISSING_SOURCE_RECORD'
      WHEN r.customer_id IS NULL
        OR BTRIM(r.customer_id)=''
        THEN 'REQUIRED_CUSTOMER_MISSING'
      WHEN r.customer_id=t.billing_customer_id
        THEN 'MATCH'
      ELSE 'CUSTOMER_MISMATCH'
    END AS reconciliation
FROM dq_rca.billing_truth AS t
LEFT JOIN raw_one AS r
  ON r.run_id=t.run_id
 AND r.tenant_id=t.tenant_id
 AND r.source_system=t.source_system
 AND r.event_id=t.event_id
WHERE t.run_id='RUN1'
ORDER BY t.event_id;
```

**Expected:** E03 and E06 `REQUIRED_CUSTOMER_MISSING`, remaining events `MATCH`. Because truth is an independent synthetic fixture and source coverage is complete, both defects are confirmed at the **raw layer**. If `truth_verified=false`, never report accuracy P/F; request verification evidence.

### 12.4. Quantifying Amount Lacking Valid Customer Identity

```sql
WITH raw_one AS (
    SELECT DISTINCT ON (
        run_id,tenant_id,source_system,event_id
    )
        run_id,tenant_id,source_system,event_id,
        customer_id,amount_vnd
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY run_id,tenant_id,source_system,
             event_id,source_revision DESC,ingested_at ASC
)
SELECT
    COUNT(*) FILTER (
        WHERE customer_id IS NULL
           OR BTRIM(customer_id)=''
    ) AS logical_events_missing_customer,
    COALESCE(
        SUM(amount_vnd) FILTER (
            WHERE customer_id IS NULL
               OR BTRIM(customer_id)=''
        ),0::numeric
    ) AS amount_at_risk_of_wrong_attribution_vnd,
    COUNT(*) AS scoped_logical_events
FROM raw_one;
```

Output: `2 events, 160 VND, 8 scoped`. **160 is the value attached to misattributed events**, not revenue overcount; the overcount is **100** from duplicating E03. Never add `160 + 100` and report a "260 total revenue discrepancy"—the two metrics measure completely different impact dimensions.

### 12.5. Catching False-PASS Rules via Independent Check

```sql
WITH raw_one AS (
    SELECT DISTINCT ON (
        run_id,tenant_id,source_system,event_id
    )
        run_id,tenant_id,source_system,event_id,
        event_type,customer_id,payload_hash
    FROM dq_rca.raw_deliveries
    WHERE run_id='RUN1'
    ORDER BY run_id,tenant_id,source_system,
             event_id,source_revision DESC,ingested_at ASC
)
SELECT
    r.event_id,
    r.customer_id,
    q.rule_version,
    q.outcome AS recorded_outcome,
    (r.customer_id IS NOT NULL)
        AS old_nonnull_predicate,
    (r.customer_id IS NOT NULL
     AND BTRIM(r.customer_id)<>'')
        AS corrected_nonblank_predicate,
    CASE
      WHEN q.event_id IS NULL
        THEN 'MISSING_RESULT'
      WHEN q.execution_status IS DISTINCT FROM 'SUCCEEDED'
        THEN 'MEASUREMENT_NOT_COMPLETED'
      WHEN q.input_payload_hash IS DISTINCT FROM r.payload_hash
        THEN 'RESULT_INPUT_VERSION_MISMATCH'
      WHEN r.event_type='SALE'
        AND (r.customer_id IS NULL
             OR BTRIM(r.customer_id)='')
        AND q.outcome='PASS'
        THEN 'FALSE_PASS_AGAINST_REQUIRED_VALUE_CONTRACT'
      ELSE 'NO_FALSE_PASS_OBSERVED'
    END AS independent_diagnosis
FROM raw_one AS r
LEFT JOIN dq_rca.rule_decisions AS q
  ON q.run_id=r.run_id
 AND q.tenant_id=r.tenant_id
 AND q.source_system=r.source_system
 AND q.event_id=r.event_id
 AND q.rule_id='CUSTOMER_REQUIRED'
 AND q.rule_version='v1'
ORDER BY r.event_id;
```

Expect E03/E06 flagged as `FALSE_PASS...`. Checking `q.event_id IS NULL` **before** evaluating execution status ensures missing rule results become `MISSING_RESULT` instead of "no false PASS." In production, cross-check against an **independent expected rule-instance catalog** to catch unscheduled checks too.

### 12.6. Stricter Evidence Classification Variant

Rewrite the `CASE` expression in a similar query as:

```sql
CASE
  WHEN q.event_id IS NULL
    THEN 'MISSING_RESULT'
  WHEN q.execution_status IS DISTINCT FROM 'SUCCEEDED'
    THEN 'MEASUREMENT_NOT_COMPLETED'
  WHEN q.input_payload_hash IS DISTINCT FROM r.payload_hash
    THEN 'RESULT_INPUT_VERSION_MISMATCH'
  WHEN q.outcome = 'PASS'
   AND r.event_type = 'SALE'
   AND (r.customer_id IS NULL OR BTRIM(r.customer_id)='')
    THEN 'FALSE_PASS_AGAINST_BUSINESS_CONTRACT'
  ELSE 'NO_FALSE_PASS_OBSERVED'
END
```

This is a **replacement `CASE` fragment**, not a standalone query. It guards against a subtle SQL trap: `NULL <> 'SUCCEEDED'` evaluates to `UNKNOWN`, skipping that `WHEN` branch. Checking expected rule inventories plus `IS NULL` / `IS DISTINCT FROM` prevents absent decisions from turning into "no bug detected."

### 12.7. Separating Parser Defects from Source Defects

When raw already carries a blank ID and the parser preserves that blank, parser cannot be blamed as the root cause of the blank value. Yet still verify **round-trip preservation**:

```text
serialized_raw_customer_id == parsed_customer_id
parsed_customer_id == normalized_customer_id
normalized_customer_id conforms to business-required rule
```

If normalization turns `" C03 "` into `"C03"`, that may comply with policy. If the parser strips prefixes or applies Unicode normalization that merges two distinct business keys into one, investigate separately. **Raw-to-parser consistency** never proves the raw data was business-valid.

## 13. PostgreSQL: Detecting Amplification, Reconciliation Failures, and Consumer Exposure

### 13.1. Counting Duplicate Deliveries Without Mislabeling Business Events

```sql
SELECT
    tenant_id,source_system,event_id,source_revision,
    COUNT(*) AS delivery_count,
    COUNT(DISTINCT payload_hash) AS payload_variants,
    MIN(ingested_at) AS first_received_at,
    MAX(ingested_at) AS last_received_at
FROM dq_rca.raw_deliveries
WHERE run_id='RUN1'
GROUP BY tenant_id,source_system,event_id,source_revision
HAVING COUNT(*)>1;
```

E03 has `delivery_count=2` and `payload_variants=1`. That marks an **at-least-once duplicate-delivery candidate**; verify transport contracts and idempotency rather than assuming double-counting automatically. Only confirmed duplicate mart effects establish double-counting.

### 13.2. Catching Mart Effects Sharing the Same Logical Key

```sql
SELECT
    tenant_id,source_system,event_id,source_revision,
    COUNT(*) AS applied_effects,
    STRING_AGG(
        originating_delivery_id,',' ORDER BY originating_delivery_id
    ) AS delivery_ids,
    SUM(amount_delta_vnd) AS applied_sum_vnd,
    MAX(amount_delta_vnd) AS one_effect_amount_vnd
FROM dq_rca.mart_effects
WHERE run_id='RUN1'
GROUP BY tenant_id,source_system,event_id,source_revision
HAVING COUNT(*)>1;
```

E03 yields `applied_effects=2`, deliveries `D03,D09`, `applied_sum=200`, and single logical amount `100`. This is a **confirmed duplicate effect in the fixture** because source truth specifies E03 is one business event with one authoritative revision and each effect represents positive revenue addition. Where legitimate credit/reversal adjustments exist, never rely blindly on `COUNT>1`; verify effect type and revision semantics.

### 13.3. Isolating Three Independent Totals

```sql
WITH source_truth AS (
    SELECT SUM(expected_amount_vnd) AS truth_total
    FROM dq_rca.billing_truth
    WHERE run_id='RUN1' AND truth_verified=true
),
curated AS (
    SELECT SUM(amount_vnd) AS curated_total
    FROM dq_rca.curated_current
    WHERE run_id='RUN1'
),
mart AS (
    SELECT SUM(amount_delta_vnd) AS mart_total
    FROM dq_rca.mart_effects
    WHERE run_id='RUN1'
)
SELECT
    t.truth_total,
    c.curated_total,
    m.mart_total,
    c.curated_total-t.truth_total
        AS curated_minus_truth,
    m.mart_total-c.curated_total
        AS mart_minus_curated,
    m.mart_total-t.truth_total
        AS mart_minus_truth
FROM source_truth AS t
CROSS JOIN curated AS c
CROSS JOIN mart AS m;
```

Expected:

```text
truth_total        = 550
curated_total      = 550
mart_total         = 650
curated_minus_truth= 0
mart_minus_curated = 100
mart_minus_truth   = 100
```

**Warning:** `curated_total == truth_total` does not prove every `customer_id` is right. Comparing only aggregate totals misses breakdowns by customer, currency, or document. Here curated amount matches while **customer attribution is wrong**; supplement with row-level and segment reconciliation.

### 13.4. Quantifying Misattributed Amount and Separating Total Inflation

```sql
SELECT
    c.event_id,
    t.billing_customer_id AS truth_customer,
    c.customer_bucket AS curated_customer,
    c.amount_vnd,
    CASE
      WHEN c.customer_bucket=t.billing_customer_id
        THEN 'MATCH'
      WHEN c.customer_bucket='UNKNOWN'
        THEN 'MISATTRIBUTED_TO_UNKNOWN'
      ELSE 'MISATTRIBUTED_OTHER'
    END AS attribution_result
FROM dq_rca.curated_current AS c
JOIN dq_rca.billing_truth AS t
  ON t.run_id=c.run_id
 AND t.tenant_id=c.tenant_id
 AND t.source_system=c.source_system
 AND t.event_id=c.event_id
WHERE c.run_id='RUN1'
  AND t.truth_verified
ORDER BY c.event_id;
```

E03/E06 produce `MISATTRIBUTED_TO_UNKNOWN`, with `SUM(amount_vnd) = 160`. Inside the mart, E03 applied twice, placing **260** (`E03 + E03 + E06`) in the `UNKNOWN` bucket. Not all 260 is total-revenue inflation: 160 is logical-event customer misattribution, and 100 is the extra duplicate effect.

### 13.5. Pinpointing the First Divergence Point of the Overcount

```text
Billing truth total = 550
Raw unique logical-event total = 550
Curated total = 550
Mart effects total = 650
=> first bad total at mart effect application
```

If an upstream reference join with overlapping intervals had doubled E03 before the mart, the "first bad total" would shift **upstream to transform**. Always reconcile across every boundary and materialization version instead of blaming the final wrong table.

### 13.6. Checking Controlled Producer Replay v1/v2/v3

```sql
SELECT
    r.event_id,
    MAX(serialized_customer_id) FILTER (
        WHERE build_version='v1'
    ) AS customer_from_v1,
    MAX(serialized_customer_id) FILTER (
        WHERE build_version='v2'
    ) AS customer_from_v2,
    MAX(serialized_customer_id) FILTER (
        WHERE build_version='v3'
    ) AS customer_from_v3,
    COUNT(DISTINCT fixture_snapshot_id)
        AS distinct_fixture_snapshots
FROM dq_rca.producer_replay_checks AS r
WHERE run_id='RUN1'
GROUP BY r.event_id
ORDER BY r.event_id;
```

Output: E03 `C03/blank/C03`, E06 `C06/blank/C06`; `distinct_fixture_snapshots=1` per event. This supports the **experimental causal explanation** for mapping if v1/v2/v3 actually ran on identical fixtures changing only mapping. Production additionally demands code digests/configs, pinned timestamps/references, and original run logs.

### 13.7. Identifying Which Consumers Actually Applied the Defective Generation

```sql
SELECT
    consumer_id,
    required_for_recovery,
    applied_generation,
    applied_at,
    CASE
      WHEN applied_generation='M6'
        THEN 'CONFIRMED_APPLIED_BAD_GENERATION'
      WHEN applied_generation='M5'
        THEN 'NOT_YET_APPLIED_M6_BUT_RECOVERY_PENDING'
      WHEN applied_generation='M7'
        THEN 'APPLIED_CORRECTED_GENERATION_CHECK_EVIDENCE'
      ELSE 'UNKNOWN_GENERATION'
    END AS consumer_exposure
FROM dq_rca.consumer_checkpoints
WHERE run_id='RUN1'
ORDER BY consumer_id;
```

`finance_report` and `customer_analytics` applied M6; `fraud_feature_store` stayed on M5. Yet **generation checkpoints alone do not prove specific affected records were read**, if the consumer applies downstream filters. Reporting *confirmed row-level consumption* requires consumer output lineage/keys; absent that, report **generation-level confirmed exposure** alongside **row-level potential exposure**.

### 13.8. Verifying Consumers Recovered After Backfill

Suppose the post-correction authoritative generation is `M7`:

```sql
SELECT
    COUNT(*) FILTER (
        WHERE required_for_recovery
    ) AS required_consumers,
    COUNT(*) FILTER (
        WHERE required_for_recovery
          AND applied_generation='M7'
    ) AS required_consumers_applied_M7,
    BOOL_AND(
        NOT required_for_recovery
        OR applied_generation='M7'
    ) AS all_required_consumers_recovered
FROM dq_rca.consumer_checkpoints
WHERE run_id='RUN1';
```

In the initial fixture, expect `3, 0, false`. Once checkpoints are legitimately updated with evidence/ACKs and reconciled against materialized outputs, the query reaches `3, 3, true`. **Never manually `INSERT`/`UPDATE` M7 to make dashboards green** prior to verified corrections and consumer proof. Recovery verification requires both version parity and output control totals.

### 13.9. The `COALESCE` Trap That Hides the Original Defect

```sql
SELECT
    r.event_id,
    r.customer_id AS source_value,
    c.customer_bucket AS curated_value,
    CASE
      WHEN r.customer_id IS NULL OR BTRIM(r.customer_id)=''
        THEN 'SOURCE_REQUIRED_FIELD_MISSING'
      ELSE 'SOURCE_REQUIRED_FIELD_PRESENT'
    END AS source_field_diagnosis
FROM dq_rca.curated_current AS c
JOIN dq_rca.raw_deliveries AS r
  ON r.run_id=c.run_id
 AND r.tenant_id=c.tenant_id
 AND r.source_system=c.source_system
 AND r.event_id=c.event_id
 AND r.delivery_id<>'D09'
WHERE c.run_id='RUN1';
```

Excluding `D09` here relies strictly on **knowing the fixture duplicates D09**—never hardcode that in production. Production queries must deduplicate authoritative source versions/conflicts by rule. An `UNKNOWN` fallback is occasionally an approved business exception, yet for mandatory billing customers on `SALE` it **can mask source defects**; preserve raw values, disposition reasons, and rule decisions rather than keeping only the normalized bucket.

### 13.10. A "Zero FAILs" Query Can Itself Be Broken

```sql
SELECT COUNT(*) AS recorded_fails
FROM dq_rca.rule_decisions
WHERE run_id='RUN1' AND outcome='FAIL';
```

Result `0` **does not** prove clean source data. Rule v1 produced false PASSes on E03/E06 while independent truth proved them invalid. Worse, if the rule worker timed out or never scheduled checks, the results table also shows 0 FAILs. Always check:

1. Expected rule catalog/manifest.
2. Complete execution coverage across PASS/FAIL/U/N/A/MISSING.
3. Evidence/result quality and rule versions.
4. Independent negative samples / source truth.
5. Downstream consumer effects.

**A quality KPI is trustworthy only when measurement itself has high quality.** An RCA needs a dedicated branch examining "why monitoring missed it" rather than treating green monitors as proof of clean data.

## 14. Java 17: Independent Analysis of Logical Events, Blank IDs, and Duplicate Effects

The example below uses **pure JDK 17**. It processes in-memory aggregates without file/DB I/O or external side effects. Its goal is to serve as an **independent arithmetic oracle** verifying raw delivery counts, distinct logical events, blank customer IDs, source-truth totals, and mart overcounts. In production, input records for such an analyzer must be extracted from **verified snapshots and lineage**, never mismatched versions.

### 14.1. Defining the Domain Model and Unit-Safe Outcomes

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DataQualityRootCauseAnalyzer {

    // This training fixture has one tenant/source and
    // one authoritative revision per logical event.
    // Production keys must also carry tenant/source/version.

    public record Truth(
        String eventId,
        String billingCustomerId,
        BigDecimal expectedAmountVnd
    ) {}

    public record Delivery(
        String deliveryId,
        String eventId,
        String customerId,
        BigDecimal amountVnd,
        String payloadHash
    ) {}

    public record ConsumerEffect(
        String effectId,
        String originDeliveryId,
        String eventId,
        String customerBucket,
        BigDecimal amountDeltaVnd
    ) {}

    public record Report(
        int expectedLogicalEvents,
        int rawDeliveries,
        int receivedLogicalEvents,
        int missingExpectedEvents,
        int blankCustomerEvents,
        BigDecimal blankCustomerAmountVnd,
        int falsePassCandidatesUnderOldNonnullRule,
        int repeatDeliveries,
        int extraAppliedEffects,
        BigDecimal truthTotalVnd,
        BigDecimal uniqueRawTotalVnd,
        BigDecimal martTotalVnd,
        BigDecimal martOvercountVnd
    ) {}

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static void require(
        boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }

    public static Report analyze(
        List<Truth> truthRows,
        List<Delivery> rawDeliveries,
        List<ConsumerEffect> martEffects
    ) {
        Objects.requireNonNull(truthRows);
        Objects.requireNonNull(rawDeliveries);
        Objects.requireNonNull(martEffects);

        Map<String, Truth> truthByEvent =
            new LinkedHashMap<>();
        BigDecimal truthTotal = BigDecimal.ZERO;

        for (Truth t : truthRows) {
            require(t != null && t.eventId() != null
                && !blank(t.billingCustomerId())
                && t.expectedAmountVnd() != null,
                "Invalid trusted truth fixture");
            require(
                truthByEvent.putIfAbsent(
                    t.eventId(), t
                ) == null,
                "Duplicate expected logical event");
            truthTotal = truthTotal.add(
                t.expectedAmountVnd()
            );
        }

        Map<String, Delivery> rawByEvent =
            new LinkedHashMap<>();
        Set<String> deliveryIds = new HashSet<>();

        for (Delivery d : rawDeliveries) {
            require(d != null
                && d.deliveryId() != null
                && d.eventId() != null
                && d.payloadHash() != null
                && d.amountVnd() != null,
                "Invalid raw delivery");
            require(
                deliveryIds.add(d.deliveryId()),
                "Duplicate delivery identity");
            require(
                truthByEvent.containsKey(d.eventId()),
                "Unexpected source logical event");

            Delivery existing = rawByEvent.putIfAbsent(
                d.eventId(), d
            );
            if (existing != null) {
                // A safe dedup assumption only in this fixture:
                // same immutable event, same payload and amount.
                require(
                    Objects.equals(
                        existing.payloadHash(),d.payloadHash()
                    )
                    && Objects.equals(
                        existing.customerId(),d.customerId()
                    )
                    && existing.amountVnd().compareTo(
                        d.amountVnd()
                    ) == 0,
                    "Same event has conflicting deliveries; "
                      + "requires revision-aware reconciliation"
                );
            }
        }

        int missing = 0;
        int blankCount = 0;
        int oldFalsePassCount = 0;
        BigDecimal blankAmount = BigDecimal.ZERO;
        BigDecimal uniqueRawTotal = BigDecimal.ZERO;

        for (Truth truth : truthByEvent.values()) {
            Delivery d = rawByEvent.get(truth.eventId());
            if (d == null) {
                missing++;
                continue;
            }
            uniqueRawTotal = uniqueRawTotal.add(
                d.amountVnd()
            );
            if (blank(d.customerId())) {
                blankCount++;
                blankAmount = blankAmount.add(
                    d.amountVnd()
                );
                // Legacy non-null-only rule would PASS
                // empty strings although business contract
                // requires a usable customer ID.
                if (d.customerId() != null) {
                    oldFalsePassCount++;
                }
            }
        }

        Set<String> effectIds = new HashSet<>();
        Map<String, List<ConsumerEffect>> effectsByEvent =
            new HashMap<>();
        BigDecimal martTotal = BigDecimal.ZERO;

        for (ConsumerEffect effect : martEffects) {
            require(
                effect != null
                && effect.effectId() != null
                && effect.originDeliveryId() != null
                && effect.eventId() != null
                && effect.amountDeltaVnd() != null,
                "Invalid consumer effect"
            );
            require(
                effectIds.add(effect.effectId()),
                "Duplicate effect identity"
            );
            require(
                deliveryIds.contains(
                    effect.originDeliveryId()
                ) && rawByEvent.containsKey(effect.eventId()),
                "Consumer effect not linked to raw receipt"
            );
            effectsByEvent
                .computeIfAbsent(
                    effect.eventId(),
                    ignored -> new ArrayList<>()
                )
                .add(effect);
            martTotal = martTotal.add(
                effect.amountDeltaVnd()
            );
        }

        int extraAppliedEffects = 0;
        for (Map.Entry<String,List<ConsumerEffect>> entry
                : effectsByEvent.entrySet()) {
            String eventId = entry.getKey();
            List<ConsumerEffect> effects = entry.getValue();
            BigDecimal expectedAmount = rawByEvent
                .get(eventId).amountVnd();
            // The fixture contract is one positive SALE
            // addition per logical event, no reversals.
            for (ConsumerEffect e : effects) {
                require(
                    e.amountDeltaVnd().compareTo(
                        expectedAmount
                    ) == 0,
                    "Unexpected mart effect amount; "
                      + "investigate transform separately"
                );
            }
            extraAppliedEffects += Math.max(
                0, effects.size() - 1
            );
        }

        return new Report(
            truthByEvent.size(),
            rawDeliveries.size(),
            rawByEvent.size(),
            missing,
            blankCount,
            blankAmount,
            oldFalsePassCount,
            rawDeliveries.size() - rawByEvent.size(),
            extraAppliedEffects,
            truthTotal,
            uniqueRawTotal,
            martTotal,
            martTotal.subtract(truthTotal)
        );
    }

    public static void main(String[] args) {
        long[] amounts = {
            50,80,100,40,120,60,75,25
        };
        List<Truth> truth = new ArrayList<>();
        List<Delivery> deliveries = new ArrayList<>();

        for (int i=0; i<amounts.length; i++) {
            String eventId = String.format(
                "E%02d", i+1
            );
            String deliveryId = String.format(
                "D%02d", i+1
            );
            String goodCustomer = String.format(
                "C%02d", i+1
            );
            String rawCustomer = i==2 ? ""
                : (i==5 ? "  " : goodCustomer);
            BigDecimal amount = BigDecimal.valueOf(
                amounts[i]
            );
            truth.add(new Truth(
                eventId,goodCustomer,amount
            ));
            deliveries.add(new Delivery(
                deliveryId,eventId,rawCustomer,
                amount,"fixture-hash-" + eventId
            ));
        }

        // One duplicate transport delivery for E03.
        deliveries.add(new Delivery(
            "D09","E03","",BigDecimal.valueOf(100),
            "fixture-hash-E03"
        ));

        List<ConsumerEffect> effects = new ArrayList<>();
        for (Delivery d : deliveries) {
            effects.add(new ConsumerEffect(
                "FX-" + d.deliveryId(),
                d.deliveryId(),
                d.eventId(),
                blank(d.customerId())
                    ? "UNKNOWN" : d.customerId(),
                d.amountVnd()
            ));
        }

        Report report = analyze(
            truth,deliveries,effects
        );
        require(
            report.expectedLogicalEvents()==8
            && report.rawDeliveries()==9
            && report.receivedLogicalEvents()==8
            && report.missingExpectedEvents()==0
            && report.blankCustomerEvents()==2
            && report.blankCustomerAmountVnd()
                .compareTo(BigDecimal.valueOf(160))==0
            && report.falsePassCandidatesUnderOldNonnullRule()==2
            && report.repeatDeliveries()==1
            && report.extraAppliedEffects()==1
            && report.truthTotalVnd()
                .compareTo(BigDecimal.valueOf(550))==0
            && report.uniqueRawTotalVnd()
                .compareTo(BigDecimal.valueOf(550))==0
            && report.martTotalVnd()
                .compareTo(BigDecimal.valueOf(650))==0
            && report.martOvercountVnd()
                .compareTo(BigDecimal.valueOf(100))==0,
            "Mismatch with RCA fixture"
        );
        System.out.println(report);
    }
}
```

### 14.2. Expected Output and What It Proves

```text
expectedLogicalEvents=8
rawDeliveries=9
receivedLogicalEvents=8
missingExpectedEvents=0
blankCustomerEvents=2
blankCustomerAmountVnd=160
falsePassCandidatesUnderOldNonnullRule=2
repeatDeliveries=1
extraAppliedEffects=1
truthTotalVnd=550
uniqueRawTotalVnd=550
martTotalVnd=650
martOvercountVnd=100
```

These results provide **arithmetic verification on a synthetic fixture**. They do not alone prove producer v2 has a bug in production; that causal root must be validated with code/config diffs and controlled replays as in Sections 7, 11.7, and 13.6. The analyzer proves **two consequences across two distinct grains** given the assumed truth and effect contracts.

### 14.3. Why Avoid `double` for Money?

`BigDecimal` maintains exact decimal addition, yet does not encode currency, scale, or rounding rules. Production additionally requires:

- Currency/FX rate source/version and effective timestamps.
- Separating source amounts from converted/settled amounts.
- Per-line or per-document rounding policies and approved tolerances.
- Guarding against comparing amounts across different currencies as if both were VND.
- Comparing numeric equality with `BigDecimal.compareTo`, plus explicit scale checks if representation scale is contractual.

### 14.4. Why Separate `Delivery` and `ConsumerEffect`?

E03 had two deliveries D03/D09. Both appearing in the raw audit log **can be normal**, whereas applying two positive additions in effects for the same source event revision violates consumer idempotency. Keeping them distinct prevents "fixing" the bug by deleting D09 from ingest history and destroying the forensic trail.

### 14.5. Limitations of the Java Demo

- Single tenant/source and single authoritative revision; production uses composite keys and revision policies.
- Models positive `SALE` amounts only; refunds, adjustments, and corrections validly generate multiple effects and require separate modeling.
- Real source payloads may conflict across hashes/versions; the demo **rejects** conflicts rather than picking one randomly.
- Reads no real evidence artifacts or SHA-256 hashes, checks no truth-source readiness, and inspects no signed source manifests.
- Does not emit record-level `PASS/FAIL/U/N/A/M` from a DQ rule engine; `oldFalsePassCandidates` evaluates an independent business predicate over the fixture.
- Omits transaction/outbox/idempotent consumer implementation; the analyzer only **detects** duplicate effects.
- Omits bitemporal reference joins, CDC lag, business calendars, missing source partitions, and quantified uncertainty.
- Java's `String.isBlank()` and PostgreSQL's `BTRIM` **handle Unicode whitespace differently**; establish a shared normalization contract and conformance tests before comparing production metrics.

### 14.6. Counterexample and Regression Testing

After patching both producer and consumer, the regression suite should assert:

```text
Property A:
  any SALE with authoritative billing customer
  => serialized customer_id is usable
  (unless a documented business exception applies)

Property B:
  applying same logical event/revision twice
  => exactly one current revenue effect

Property C:
  changing only delivery_id for same payload
  => no change to logical event count or revenue sum

Property D:
  late source correction with version n+1
  => current authoritative version monotonic,
     history preserved, consumer replay idempotent

Property E:
  source manifest has missing partition or rule timeout
  => readiness/measurement U or M, not fabricated PASS
```

Preserve random seeds, generator/rule/schema versions, minimal counterexamples, and truth-fixture refs. A unit test containing only invoices with loyalty IDs **will not catch this mapping bug**; always include invoices **missing a loyalty ID** as well as cases where optional fields carry different values than the billing customer.

## 15. Structuring the Investigation: Hypotheses, Evidence, Owners, and Decisions

### 15.1. Hypothesis Register

Never end an RCA report at `"caused by mapping"`. Track competing hypotheses and the evidence separating them:

| ID | Hypothesis | Symptom Explained | Refutation / Verification Test | Fixture Result |
| --- | --- | --- | --- | --- |
| H1 | Producer v2 reads optional loyalty field. | E03/E06 raw blank. | Same-input v1/v2/v3 replay + source truth. | Verified in fixture; verify real artifacts in prod. |
| H2 | Parser strips valid customer ID. | Raw vs parsed mismatch. | Compare serialized bytes vs canonical parsed output. | Rejected if raw is already blank and parser preserves it. |
| H3 | Delayed reference CDC blanked raw `customer_id`. | Fails to explain raw blank prior to lookup. | Check source payload and reference readiness. | Rejected as root of raw blank; could be separate issue. |
| H4 | DQ v1 checked `NOT NULL` only. | E03/E06 false PASS. | Reproduce predicate on identical fixture. | Verified failed control. |
| H5 | Reference join omitted tenant, multiplying rows. | Revenue overcount. | Profile join multiplicity / SQL hash. | No evidence; E03 replay already explains overcount. |
| H6 | Mart applied duplicate E03 delivery twice. | Revenue +100. | Join `mart_effects` to logical key and delivery receipts. | Verified duplicate-effect mechanism. |
| H7 | Currency rate / rounding distorted amount. | Revenue +100. | Reconcile source/curated/truth totals and currency versions. | Rejected in fixture since `curated == truth`. |
| H8 | User report caches stale generation. | Stale numbers post-fix. | Inspect consumer checkpoints and applied versions. | Check during reprocess and closure. |

Each hypothesis needs `owner`, `evidence_ref`, `confidence`, `missing_evidence`, `falsifying_test`, `status`, and `updated_at`. Never convert a "plausible-sounding" hypothesis into a production fix before verifying its mechanism and impact.

### 15.2. Evidence Precedence Rules

Precedence **depends on the question**, though a general hierarchy helps:

1. **Direct immutable observations:** raw payloads/hashes, verified source manifests, transaction/decision ledgers, source release artifacts.
2. **Independent truth:** invoices, effective-dated registries, signed control totals with provenance.
3. **Controlled reproduction:** identical fixture/version, single-variable intervention, observed predicted change.
4. **Versioned lineage/reconciliation:** materialization input/output diffs, source-of-record reconciliation.
5. **Logs/traces:** diagnostic signals that may be sampled, dropped, or expired.
6. **Dashboard correlations:** helpful leads, rarely sufficient causal proof alone.
7. **Recollections/interviews:** clues pointing to artifacts, never standalone proof.

**Logs are not always weaker than database queries.** An independent signed source audit log can be far more trustworthy than an overwritten database table. What matters are provenance, integrity, coverage, independence, and reproducibility—not technology type.

### 15.3. Causal-Edge Evidence Bundle

```yaml
rca_id: "RCA-SALES-A-001"
status: "VERIFIED_WITH_SCOPED_EVIDENCE"
scope:
  source_system: "SALES_A"
  tenant_scope: "T1"
  producer_version: "v2"
  source_window: "W09"
observed_defects:
  missing_customer_logical_events: 2
  at_risk_attribution_amount_vnd: 160
  mart_extra_effect_amount_vnd: 100
causal_edges:
  - from: "producer_v2_mapping"
    to: "raw_blank_customer"
    hypothesis_id: "H1"
    evidence_ref: "restricted-replay-v1-v2-v3"
    confidence: "VERIFIED_IN_REPLAY"
  - from: "raw_blank_customer"
    to: "dq_v1_false_pass"
    hypothesis_id: "H4"
    evidence_ref: "restricted-rule-v1-vs-required"
    confidence: "VERIFIED_IN_FIXTURE"
  - from: "broker_replay_E03"
    to: "mart_duplicate_effect"
    hypothesis_id: "H6"
    evidence_ref: "restricted-effects-D03-D09"
    confidence: "VERIFIED_IN_FIXTURE"
unresolved:
  - "Did exported customer reports cache the bad M6 rows?"
limitations:
  - "Synthetic fixture is not a production audit artifact."
privacy:
  class: "RESTRICTED_DQ_AUDIT"
  retention_policy: "DQ_RCA_V2"
```

In a real RCA, never paste `VERIFIED` copied from an example table; link directly to real evidence artifacts, signed provenance/hashes, and reviewer sign-offs. Explicitly state which edges remain **unproven** so a "tidy narrative" never leads to the wrong fix.

### 15.4. Cross-Team Responsibilities

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinates scope, decisions, containment priority, and comms; never alters truth directly. |
| Source owner | Owns manifest, mapping code/config, input-output truth, source corrections, and preventive tests. |
| DQ rule owner/steward | Owns contract applicability, P/F/U/N/A outcomes, evidence, and failed-rule analysis. |
| Platform/stream owner | Owns raw delivery, checkpoints, retry/replay mechanics, and exactly-once effect protocols. |
| Analytics/consumer owner | Owns current generation, mart effects, user exposure, reconciliation, and rollbacks. |
| Business truth owner | Approves authoritative customer IDs/amounts, business exceptions, and materiality. |
| Security/privacy | Owns ACLs, PII-safe evidence handling, retention, and audit access. |
| Independent reviewer | Audits competing hypotheses, evidence sufficiency, and closure criteria. |

Avoid dumping every action item onto "the DQ team" when producer owns source mapping and mart owner owns consumer idempotency. **RCA uncovers mechanisms and owners of improvements**, not targets for punishment.

### 15.5. Categorizing Causes by Intervention Leverage

| Type | Mitigated By |
| --- | --- |
| **Defect generation** | Source semantic contract tests, schema/mapper fixes, clear data ownership. |
| **Detection escape** | Required-field/conditional rules, reference readiness checks, coverage gates, rule regressions. |
| **Propagation** | Quarantine/quality gates, versioned data contracts, downstream eligibility checks. |
| **Amplification** | Idempotency, stable keys, source revision guards, multiplicity constraints. |
| **Delayed detection** | Expected manifests, monitor execution heartbeats, drift/reference/consumer alerts. |
| **Delayed recovery** | Reprocessing orchestration, evidence-seal SLAs, consumer checkpoint reconciliations. |

A root fix prevents new defects; an amplifier fix caps blast radius; a detector improves visibility without **eliminating the source defect**. Report outcomes per category rather than collapsing into `"RCA action completed."`

## 16. Designing a Verifiable Three-Layer Remediation Plan

### 16.1. Containment: Halting Spread While Preserving Evidence

For the demo incident, immediate containment steps include:

- Place the publish gate on `HOLD` for source windows/rule cohorts exhibiting required-customer blanks.
- Stop applying non-idempotent consumer effects from un-deduplicated deliveries.
- Quarantine E03/E06 and triage sibling records sharing the producer version/cohort.
- Freeze generation M6 or attach an **invalid/at-risk label**, notifying downstream consumers who already ingested it.
- Preserve raw deliveries D03/D09 alongside payload hashes and the live ledger for forensic inspection.
- Label impact scope `CONFIRMED/SUSPECTED/UNKNOWN` backed by evidence rather than scrubbing history.

Holding rows may reduce **downstream source completeness**; track pending/quarantine age and business impact separately rather than equating "zero published bad rows" with "zero source defects."

### 16.2. Source Correction: Fixing Business Semantics

The updated producer must pull the **authoritative billing customer**, never substituting an optional loyalty ID:

```text
Bad:
  customer_id = invoice.loyalty_customer_id.orElse("")

Correct under the example's business contract:
  customer_id = invoice.billing_customer_id
  assert business_customer_id_exists_and_usable

If billing ID itself unavailable:
  reject/quarantine or explicit INSUFFICIENT_DATA
  do not fabricate customer_id="UNKNOWN" at source
```

This is **pseudocode**. Where certain invoices lack a billing customer under an approved business exception, express that via an applicability/conditional contract rather than forcing every record to look like a standard SALE. Producer fixes require versioning, canary cohorts, and regression fixtures lacking loyalty IDs.

### 16.3. Fixing the DQ Rule: Semantic Validity Rather Than Null-Only

Minimal rule for `SALE` under this contract:

```sql
SELECT
    event_id,
    CASE
      WHEN event_type IS NULL
        THEN 'INSUFFICIENT_DATA'
      WHEN event_type IN ('REFUND','HEARTBEAT')
        THEN 'NOT_APPLICABLE'
      WHEN event_type <> 'SALE'
        THEN 'INSUFFICIENT_DATA'
      WHEN customer_id IS NULL
        OR BTRIM(customer_id)=''
        THEN 'FAIL'
      ELSE 'PASS'
    END AS customer_required_outcome
FROM dq_rca.raw_deliveries
WHERE run_id='RUN1'
  AND delivery_id <> 'D09';
```

**Simplified demo:** checks non-blank required customer on `SALE`. If `event_type` falls outside recognized taxonomy or an unknown schema version lacks a contract, emit `U` with a reason while a separate `EVENT_TYPE_VALIDITY` check may FAIL. If `REFUND`/`HEARTBEAT` are genuinely `N/A`, enforce applicability proof per rule version. In production, select deduplicated authoritative inputs rather than hardcoding `D09`.

### 16.4. Fixing the Consumer: Keying Effects by Logical Event Instead of Delivery

In a **single authoritative current value per event revision** model, one pattern is:

```sql
-- Illustrative production pattern: a separate table with
-- an explicit UNIQUE idempotency key.
CREATE TABLE dq_rca.mart_effects_fixed (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    amount_vnd numeric(20,0) NOT NULL,
    customer_bucket text NOT NULL,
    materialization_version text NOT NULL,
    applied_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,source_system,event_id,source_revision
    )
);

INSERT INTO dq_rca.mart_effects_fixed (
    tenant_id,source_system,event_id,source_revision,
    amount_vnd,customer_bucket,materialization_version,
    applied_at
)
SELECT
    tenant_id,source_system,event_id,source_revision,
    amount_vnd,customer_bucket,'M7',
    '2026-12-10 10:40:00+07'::timestamptz
FROM dq_rca.curated_current
WHERE run_id='RUN1'
ON CONFLICT (
    tenant_id,source_system,event_id,source_revision
)
DO UPDATE SET
    amount_vnd=EXCLUDED.amount_vnd,
    customer_bucket=EXCLUDED.customer_bucket,
    materialization_version=EXCLUDED.materialization_version,
    applied_at=EXCLUDED.applied_at;
```

This **upsert illustration** is not a complete correction mechanism: updating a row in place may still require **retracting old aggregate contributions** prior to applying new values. For append-only financial ledgers, never overwrite historical effects; emit reversal/compensation entries with monotonic decision versions, transactional outboxes, and reconciliation. `run_id` is omitted from the fixed primary key to represent current state across runs; production must verify whether event IDs ever reuse across runs and namespace accordingly. Never apply `ON CONFLICT DO NOTHING` blindly when the same ID carries a differing payload: that may signal a valid correction or a conflict needing review.

### 16.5. Reprocessing and Reconciling Against the Same Expected Manifest

Standard rebuild workflow:

1. Lock affected source windows, manifests, and cutoffs; snapshot backups/evidence of G11 and M6.
2. Ingest corrected source revision v3 for E03/E06 while retaining v2 history.
3. Run parser and rule v2 with pinned reference snapshots and full provenance.
4. Publish curated G12 only once expected applicable rules achieve verified outcomes/coverage passing the gate.
5. Rebuild mart M7 from **authoritative logical events**, never raw un-deduplicated deliveries.
6. Reconcile event keys, source amounts, and customer mappings against truth.
7. Verify zero duplicate consumer effects and zero residual M6 contributions.
8. Confirm all required consumers applied M7 and derived aggregates reconcile; log `consumer_recovered_at`.
9. Issue metric revisions while preserving historical accuracy and timeliness SLA breach records.

**Never erase v1 FAIL / false-PASS history.** Re-runs using rule v2 emit a new decision/evidence version; old v1 PASS rows remain essential proof that the legacy barrier failed.

### 16.6. Acceptance Tests for Source and Barriers

| Test | Input / Condition | Expected Result |
| --- | --- | --- |
| Producer regression E03 | Billing C03, loyalty missing | Emits C03, never blank. |
| Producer regression E06 | Billing C06, loyalty spaces | Emits C06, never spaces. |
| Required customer DQ v2 | SALE with `""` / `"  "` / NULL | FAIL with reason and row evidence. |
| Valid non-blank SALE | Customer C01, known schema | PASS required-field; reference check evaluated separately. |
| Unknown event type/version | Insufficient discriminator | `U` or FAIL per rule type; never auto-`N/A`. |
| Reference snapshot not ready | Customer lookup unready | `U` on reference check, never false FAIL. |
| Delivery replay E03 | Identical event/payload twice | Strictly one authoritative mart effect. |
| Source correction E03 | New source revision | Accurate current state; old audit preserved. |
| Out-of-order correction | v3 arrives before v2 | Consumer version never regresses. |
| Missing expected partition | Zero raw events arrived | Source completeness FAIL after verified cutoff, never 100%. |
| Evaluator timeout | No trusted rule result | `MISSING_RESULT`; publish gate HOLDs per policy. |
| Consumer stale after M7 | Applied generation still M6 | Marked unrecovered; triggers escalation/replay. |

### 16.7. Verifying Correctness via Multi-Dimensional Reconciliation

After repair, do not check only `mart_total=550`. Prove:

\[
\text{expected logical keys} = \text{curated current keys} = \text{mart logical keys}
\]

and against the identical source truth version:

\[
\forall e\in\text{expected SALE}: customer_{\mathrm{curated}}(e)
=customer_{\mathrm{billing}}(e)
\]

\[
\forall e:\ \mathrm{effect\_count}(e,\mathrm{authoritative\ revision})=1
\]

Exceptions—source corrections, retractions/REFUNDs, and SCD2 changes—must follow contract modeling rather than enforcing `effect_count=1` blindly across multi-event histories. Verify bidirectional **set equality**, row-level values, aggregate sums, P/F/U/N/A/M metrics, and consumer checkpoints.

### 16.8. Running Shadow/Canary Before Opening the Gate Fully

Validate across:

- Known defective cohort E03/E06.
- Healthy cohort carrying non-blank loyalty IDs.
- Refunds/adjustments and differing source schema versions.
- Colliding cross-tenant IDs, composite keys, and revision histories.
- High latency/throughput, concurrent workers, and at-least-once retries.
- Unfinalized sources/references to exercise `U` and `MISSING`.
- Consumers with stale checkpoints or dropped ACKs.

Compare v1/v2 against the fix over **identical pinned inputs**, tracking false positives, rule coverage, and performance/cost. If a stricter required-field rule rejects valid business exceptions, coordinate with business owners to refine applicability prior to rollout—never disable the check just to turn dashboards green.

### 16.9. RCA Closure Criteria

Close an RCA only when all conditions are verified or residual risks formally approved:

- Causal roots for every material outcome are verified, or confidence/unknowns are explicitly logged.
- Fix owners, rollout versions, regression tests, and source/control/consumer actions exist.
- Affected scope, keys, amounts, tenants, and consumers are accounted for at proper grains.
- Source corrections and reprocessing carry proof; mandatory U/M outcomes follow policy.
- Current data and downstream effects reconcile against independent truth.
- Historical bad publications and SLA breaches remain audited with notifications sent where needed.
- Monitors can catch recurrences; expected manifests and monitor health eliminate blind spots.
- Observation windows/reopen triggers are tracked, and preventive actions carry target dates.

Never close an RCA merely because `job_status=SUCCESS` or a ticket moved to `Done`.

## 17. Measuring RCA Quality, Detection Speed, and Containment Strength

### 17.1. Never Substitute One Composite Quality Score for Causal Structure

In this scenario, distinct metrics across distinct grains all add clarity:

| Measurement | Numerator / Denominator | Fixture Value |
| --- | --- | --- |
| `source_required_customer_defect_rate` | 2 invalid / 8 logical events with truth | 25%. |
| `rule_v1_recall_on_known_defects` | 0 true FAILs / 2 confirmed defects | 0%. |
| `bad_events_escaped_gate` | 2 published / 2 bad source events | 100%. |
| `wrong_customer_attribution_amount_vnd` | Amount of E03/E06 tagged `UNKNOWN` | 160. |
| `duplicate_consumer_effects` | 1 extra effect / 8 expected effects | 1. |
| `mart_overcount_vnd` | 650 − 550 vs independent truth | 100. |
| `raw_delivery_replay_count` | 9 deliveries − 8 distinct events | 1. |

**Never add 160 and 100** to claim a "260 total revenue discrepancy." 160 measures value misattributed across customers at the logical-event grain, while 100 measures **net excess revenue** at the mart grain. Because E03 applied twice in the mart, the `UNKNOWN` bucket holds 260 VND there, yet net revenue overcount remains 100.

### 17.2. Source Defect Rate and Measurement Coverage

\[
\mathrm{source\_defect\_rate}
=\frac{\#\text{confirmed bad logical events}}
{\#\text{independently assessed expected logical events}}
\]

In the fixture, `2/8 = 25%`. Yet if the manifest expects 100 records and only 80 have been evaluated, never report 25% across **all 100**. Publish `truth_review_coverage = 80/100`, report missing sources/unassessables separately, and disclose sampling bias when reviewing defect-heavy samples.

### 17.3. Escape Rate Measures the Barrier, Not Source Quality

\[
\mathrm{escape\_rate}
=\frac{\#\text{confirmed defects published downstream}}
{\#\text{confirmed defects entering DQ gate}}
\]

Fixture gives `2/2 = 100%`. Once rule v2 deploys—if the producer still emits two blank events while the gate blocks both—`escape_rate` drops to `0%` while `source_defect_rate` stays `25%`. That measures **containment improvement**, not source health. When the denominator is 0 or truth is incomplete, report **not estimable** rather than forcing 0% or 100%.

### 17.4. Consumer Effect Multiplicity Depends on Contract Assumptions

\[
\mathrm{effect\_multiplicity}
=\frac{\#\text{applied effects}}
{\#\text{expected effects per business contract}}
\]

Fixture yields `9/8 = 1.125 (112.5%)`, where the contract defines **one positive SALE effect per authoritative logical event**. Never enforce a multiplicity of 1 on models with legitimate multi-line items, refunds, reversals, or CDC histories. For those, compute expected effects keyed by `(effect_type, source_revision, semantic_key)` plus approved offsets.

### 17.5. Measuring Onset-to-Recovery Latencies

```text
first confirmed bad source committed: 09:06
first quality symptom detected: 09:20
customer defect/impact confirmed: 09:28
revenue duplicate effect confirmed: 09:32
containment: 09:40
source fix: 10:10
revalidation completed: 10:40
required consumer recovery: 10:55
```

For this **single incident**, TTD from 09:06 to 09:20 is 14 minutes. Detection→customer confirmation took 8 minutes; detection→revenue confirmation took 12 minutes; onset→consumer recovery took 109 minutes. Never label 14 minutes a **mean** TTD from one sample. When onset spans a range or clocks skew, report bounded intervals or unknown instead of pretending `onset == detected_at` for `TTD = 0`.

### 17.6. Evaluating Detector Effectiveness Against Ground Truth

```text
true defects on independently reviewed fixture = 2
rule-v1 detected defect FAIL = 0
false negative count = 2
recall for this rule on this fixture = 0/2 = 0%
```

Do not extrapolate this as the recall of all DQ rules or all production streams. Tightening a rule shrinks false negatives yet risks raising false positives on business exceptions; test truth-reviewed clean rows, `N/A` applicability, `U`/reference readiness, and `MISSING_RESULT` coverage too.

### 17.7. KPIs for RCA Execution

| KPI | What It Measures | Interpretation Warning |
| --- | --- | --- |
| `time_to_first_bad_boundary` | Speed to locate earliest divergence layer. | Depends on retention and provenance, not just analyst speed. |
| `time_to_verified_causal_root` | Time until controlled evidence verifies hypothesis. | Do not cut short using weak correlation. |
| `causal_edge_evidence_coverage` | Causal edges backed by valid evidence refs/provenance. | Broken links or inaccessible paths do not count as proof. |
| `confirmed_impact_coverage` | Proportion of affected/untested/unknown scope accounted for. | Never exclude unknowns to flatter denominators. |
| `producer_defect_recurrence` | Mapping regressions reappearing post-fix. | Group by build version and source cohort. |
| `gate_escape_rate` | Source defects passing through publish gates. | 0% may reflect quarantine containment rather than clean sources. |
| `consumer_effect_multiplicity` | Duplicate effects violating contract. | Multi-effect contracts require dedicated expected models. |
| `reopen_rate` | Incidents reopened due to fragile fixes. | Avoid opening dummy tickets to game reopen counts. |
| `prevention_test_coverage` | Contract/replay/fault-injection tests executed. | 100% test execution on weak fixtures still proves little. |
| `source_to_consumer_recovery_lag` | End-to-end delay until required consumers adopt fix. | Outbox dispatched ≠ applied version. |

An incident can close 10 remediation tasks while sources still emit errors. Monitor **live production/canary outcomes** post-fix alongside task checklists.

### 17.8. Warning Signs of Incomplete Remediation

```text
producer_required_customer=PASS
current_mart_total=550
source_manifest_coverage=100%
```

Even those green metrics fail if reference `U` rates rise, another consumer still reads `M6`, replays of old events can still double-apply, one region still runs producer v2, expected rule instances are skipped, or monitor collectors emit stale metrics. Track **producer version distribution, source manifests, rule execution/decision coverage, consumer applied generations, idempotency violations, and independent monitor heartbeats**.

### 17.9. Tagging Unproven Blast Radius Explicitly

```text
CONFIRMED_EXPOSED:
  applied affected generation/keys with evidence
POTENTIALLY_EXPOSED:
  dependency graph reachable, consumption unverified
CONFIRMED_UNAFFECTED:
  independent evidence shows filter/not applied
UNKNOWN:
  no reliable lineage or checkpoint
```

Having 15 descendants in a lineage graph does not prove all 15 read the defective data. If CSV exports or automated emails already went out from M6, that **historical exposure** cannot be undone via DB updates; notify stakeholders and execute business remediation policies.

## 18. RCA Runbook from Signal to Closure and Prevention

### 18.1. Phase A — Intake, Evidence Preservation, and Scoping

1. Open `incident_id`; classify as **source data defect, measurement outage, reference readiness, consumer inconsistency, or mixed**.
2. Record `first_suspected_at`, `detected_at`, source window, `source_manifest_id`, rule versions, and affected data products.
3. Capture independent expected key/partition inventories; check manifest seal/verification and source completeness.
4. Preserve raw payloads/hashes, producer builds/configs, decision/result ledgers, reference snapshots, and consumer checkpoints under retention.
5. Tag scope with `CONFIRMED / SUSPECTED / UNKNOWN / VERIFIED_UNAFFECTED`; never assume every descendant is impacted.
6. Assign an incident commander plus owners for source, DQ rules, transport, transform, consumer, and business truth.
7. For financial or PII exposure, apply precautionary `HOLD`/quarantine per policy without destroying raw evidence or tagging unverified rows FAIL.

**Output:** initial impact inventory stating `as_of`, scope/grain, confidence, and missing evidence gaps.

### 18.2. Phase B — Finding the First Bad Boundary

Trace candidate logical events across:

```text
truth/source invoice
  -> producer serialized bytes
  -> raw transport/receipt
  -> parse/canonicalization
  -> rule evaluation/gate
  -> curated projection
  -> mart effect
  -> consumer applied report
```

At every boundary:

1. Lock **identical tenant, source, `event_id`, revision, and `as_of`**.
2. Record input/output values or trusted hashes/evidence refs.
3. Pin transform, code, rule, and reference snapshot versions.
4. Reconcile against independent truth at the proper grain.
5. Identify the last layer matching truth and the first layer diverging.
6. Where data is missing at a layer, record `UNKNOWN / INSUFFICIENT_EVIDENCE` rather than guessing across gaps.

**Output:** `first_bad_boundary` per symptom backed by proof, rather than naming whichever table users happened to check.

### 18.3. Phase C — Constructing Competing Hypothesis Trees

1. Separate defect origin, failed controls, propagation/amplification, detection delay, and missing evidence as **distinct branches**.
2. Use 5 Whys to drill down, branching whenever causality stops being linear.
3. Organize hypotheses with fishbones across Source/Rule/Transform/Transport/Reference/Process/Monitoring.
4. Build causal graphs with explicit **AND/OR gates** so arrows never imply false causation.
5. Maintain an H1/H2/... table with falsification tests, owners, and expected observations.
6. Prioritize safe, high-information tests without mutating production data first.

**Output:** hypothesis register capturing competing explanations and tests distinguishing them.

### 18.4. Phase D — Evidence Verification and Counterfactuals

1. Replay identical immutable inputs across producer v1/v2/v3 varying only mapping code.
2. Run old vs. new rules across null/blank/whitespace/business-exception fixtures.
3. Reconcile source truth, distinct raw, curated current, and mart effects **strictly by logical key**.
4. Replay duplicate deliveries in a shadow pipeline to test consumer idempotency.
5. Pin reference snapshots and valid-time intervals; never use "latest" lookups for historical runs.
6. Check cohorts outside suspected producer versions to spot confounders.
7. Promote a hypothesis to `VERIFIED_CAUSAL` only with solid artifacts/proof; leave `SUPPORTED/UNKNOWN` if rivals cannot be ruled out.

**Output:** causal-edge evidence map, list of refuted hypotheses, and explicit scope limitations.

### 18.5. Phase E — Reconciled Blast Radius Quantification

1. Compute expected logical events, arrived, missing, parseable, and rule P/F/U/N/A/M separately.
2. Compute confirmed defective records, source value deltas, aggregate deltas, and affected source revision cohorts.
3. At the proper grains, count duplicate deliveries, duplicated **business effects**, and valid multiple events separately.
4. Traverse lineage by **generation/version**, not just table names.
5. Inspect consumer applied versions/receipts to split confirmed vs. potential exposure.
6. Quantify unknown impacts caused by missing references or retention gaps, keeping denominators transparent.
7. List affected reports and derived datasets needing rebuilds or stakeholder notice.

**Output:** impact table sliced by event key, source window, and consumer generation with units, confidence, and evidence.

### 18.6. Phase F — Containment, Fix, Re-Verification, and Closure

1. Contain per risk policy: freeze bad generations, quarantine, block non-idempotent replay.
2. Fix source semantic mapping while preserving old revision audits.
3. Fix required-field DQ rules and hard gates, validating `U`/`N/A`/`M` handling.
4. Enforce consumer idempotency and monotonic revision guards; test concurrent retries.
5. Reprocess affected scope under pinned source/rule/reference versions.
6. Reconcile keys, customer identity, amount/currency, duplicate counts, and source truth.
7. Verify required consumers applied the new generation and derived aggregates match.
8. Version metrics, reports, and corrections; preserve historical exposure and SLA breach records.
9. Close only once fixes, controls, data repair, consumer recovery, and prevention tests have proof—or residual risks carry sign-off.

**Output:** verified resolution bundle, regression/fault-injection tests, owners, and observation window.

### 18.7. Sample Postmortem for the E03/E06 Incident

```yaml
rca_id: "RCA-SALES-A-001"
service: "DATA_QUALITY"
title: "Blank customer attribution and replay overcount"
status: "EXAMPLE_VERIFIED_IN_FIXTURE"
scope:
  tenant_id: "T1"
  source_system: "SALES_A"
  source_manifest_id: "MANIFEST-S12"
  source_snapshot: "S12"
  affected_logical_events: ["E03","E06"]
observed:
  source_expected_logical_events: 8
  raw_deliveries: 9
  confirmed_blank_customer_events: 2
  false_pass_rule_instances: 2
  wrong_customer_attribution_vnd: 160
  mart_overcount_vnd: 100
  consumers_applied_bad_generation: 2
causal_findings:
  - id: "ROOT-MAPPING"
    role: "DEFECT_ORIGIN"
    description: "v2 switched required billing ID to optional loyalty ID"
    evidence_ref: "restricted-producer-replay-v1-v2-v3"
  - id: "RULE-ESCAPE"
    role: "FAILED_CONTROL"
    description: "v1 rule checked IS NOT NULL only"
    evidence_ref: "restricted-rule-comparison"
  - id: "FALLBACK"
    role: "PROPAGATION"
    description: "blank IDs mapped to UNKNOWN instead of gate"
    evidence_ref: "restricted-raw-curated-diff"
  - id: "ROOT-MART-IDEMPOTENCY"
    role: "AMPLIFYING_ROOT_CAUSE"
    description: "same logical E03 applied twice after delivery replay"
    evidence_ref: "restricted-mart-effect-reconciliation"
negative_findings:
  - "FX was not the source of overcount in this fixture"
  - "Reference readiness did not explain raw blank values"
actions:
  source_mapping_fix: "producer-v3 with independent truth tests"
  dq_rule_fix: "required nonblank conditional rule v2"
  publish_gate_fix: "hold unverified mandatory checks"
  consumer_fix: "idempotent key + monotonic revision guard"
  backfill: "correct source revision and rebuild G12/M7"
verification:
  expected_key_set_matched: true
  customer_attribution_reconciled: true
  mart_revenue_reconciled_vnd: 550
  duplicate_business_effects: 0
  required_consumers_applied_corrected_generation: true
limitations:
  - "All values/evidence IDs are synthetic illustrations"
owners:
  producer: "sales-ingestion"
  data_quality: "dq-steward"
  consumer: "finance-mart-owner"
observation:
  reopen_condition: "same mapping/idempotency failure on new cohort"
  evidence_retention_class: "RESTRICTED_DQ_AUDIT"
```

This template **does not claim the real system is already fixed**: `verification.*` fields represent expected post-remediation criteria. In production, if M7 or consumer ACKs are still pending, record `PENDING`/`UNKNOWN` rather than filling `true` prematurely.

### 18.8. Anti-Patterns That Lead to Wrong RCAs

| Anti-Pattern | Risk | Proper Fix |
| --- | --- | --- |
| "Data is wrong because the dashboard is red." | Confuses symptom with cause. | Trace from first bad boundary and source truth. |
| "Developer was careless." | Names no preventable mechanism. | Enforce mapping contracts, regression tests, and gates. |
| "Deployment coincided with failure, so it's the cause." | Temporal confounding. | Run same-fixture counterfactuals and versioned diffs. |
| "Every incident has one root cause." | Misses duplicate consumer effects. | Separate consequences and build AND/OR fault trees. |
| "Rules passed, so source is clean." | False PASS or unexecuted rules. | Verify expected inventories, independent truth, and rule versions. |
| "Query found zero rows, so zero bugs." | Missing sources have no rows. | Check expected manifests and sequence ranges. |
| "`JOIN` NULL means orphan key." | Reference lag. | Pin `as_of` snapshots/watermarks; separate `U` vs FAIL. |
| "`COUNT` of raw deliveries equals events." | Retries inflate counts. | Key by logical event and revision semantics. |
| "`COUNT(source) == COUNT(curated)` suffices." | Offsetting missing and extra keys hide gaps. | Run bidirectional anti-joins and set equality. |
| "Different hash on same ID means corrupt duplicate." | Valid source revision/correction. | Enforce source version and conflict policies. |
| "Matching `SUM` means data is completely right." | Wrong customer attribution or offsetting errors. | Reconcile row-level dimensions alongside totals. |
| "Fixing mart SQL fixes the source." | Producer continues emitting blanks. | Fix source root and backfill history. |
| "Quarantine makes DQ 100%." | Published output is clean, yet completeness drops. | Report source defects, escapes, and quarantined counts together. |
| "Replayed delivery is a broker bug." | At-least-once is standard transport behavior. | Enforce exactly-once business effects in consumers. |
| "Outbox dispatched M7, so consumer recovered." | Applied consumer version may lag. | Verify consumer checkpoints and control totals. |
| "All lineage descendants consumed bad data." | Consumers may not have synced yet. | Report confirmed/potential/unknown exposure separately. |
| "Delete old raw/mart after backfill." | Destroys RCA and SLA audit trail. | Maintain append-only revisions, retention, and audits. |
| "Treat `U`/`MISSING` as PASS on dashboards." | Hides measurement gaps and source drops. | Separate outcomes; alert on readiness and coverage. |
| "Raise thresholds to silence alerts." | Weakens detection without fixing bugs. | Review FP/FN against truth and fix root defects. |
| "Closing tickets fast makes a good RCA." | Misses source recurrences and stale consumers. | Enforce verified resolution and reopen prevention. |
| "Log full payloads everywhere." | Leaks PII, inflates cost, weakens compliance. | Store restricted evidence locators, ACLs, and retention rules. |

### 18.9. Handling Insufficient Evidence

Sometimes source artifacts expire past retention, legacy producer builds cannot be replayed, or truth services lack historical `as_of` views. When that happens:

1. Separate **confirmed symptoms** from **hypothesized root causes**.
2. Document every evidence source checked, plus retention or ACL blockers.
3. Assign honest confidence tiers; never promote `UNKNOWN` to verified.
4. Deploy high-risk precautionary containment without declaring unverified causal roots.
5. Add instrumentation and provenance logging so future incidents retain evidence.
6. Log residual risk, owners, and approvals if closing before full investigation is possible.

An RCA stating `"insufficient evidence to choose between H2 and H5"` is vastly safer and more useful than a confident wrong conclusion.

## 19. Practice Exercises with Answers

### Exercise 1 — Classifying Origin, Failed Control, and Amplifier

The producer read an optional loyalty ID, yielding empty strings. The `customer_id IS NOT NULL` rule returned PASS; curated mapped blanks to `UNKNOWN`; the broker retried E03 and the mart added the amount again.

**Answer:**

| Phenomenon | RCA Role |
| --- | --- |
| Mapping read optional loyalty ID | **Root cause of the blank-customer defect.** |
| `IS NOT NULL` rule | **Failed quality barrier** letting the defect escape. |
| `UNKNOWN` fallback | **Propagation mechanism** hiding missing customers and skewing attribution. |
| Broker at-least-once replay | Trigger/input condition for duplicate delivery; may be valid transport behavior. |
| Mart appended same event twice | **Root cause of the extra business effect** due to missing consumer idempotency. |

Do not automatically call broker replay a source data error. Do not assume fixing only the rule will stop the producer from emitting blanks.

### Exercise 2 — Computing Valid vs. Inflated Totals

Eight SALE amounts: 50, 80, 100, 40, 120, 60, 75, 25. E03 (amount 100) received a duplicate delivery applied again by the mart.

**Answer:** source truth / curated logical total = `550`; mart total = `650`; overcount = `100`. Reconcile in consistent VND units with one authoritative revision per event. Where consumers process legitimate reversals, model expected effects instead of counting rows blindly.

### Exercise 3 — Distinguishing "Value at Risk" from Total Discrepancy

E03 and E06 lacked customer IDs with amounts 100 and 60 respectively. E03 also applied twice.

**Answer:** 160 VND is the **misattributed logical amount**. While the mart `UNKNOWN` bucket holds 260 VND due to E03 applying twice, **net revenue overcount is 100 VND**. Never add 160 + 100 into a 260 total-revenue discrepancy; they measure different quality aspects.

### Exercise 4 — Is `COUNT(DQ FAIL) = 0` Trustworthy?

`rule_decisions` shows 8 PASS, 0 FAIL; independent billing truth confirms E03/E06 had blank customers.

**Answer:** no. Rule v1 produced **two false PASSes**, giving 0% recall across both known defects. Compare identical source snapshots and rule versions, inspect input hashes, expected rule instances, hard gates, and business contracts. In production, if checks failed to run (`MISSING`), 0 FAIL proves nothing about cleanliness.

### Exercise 5 — Rewriting the Required-Customer Rule

Condition: `SALE` requires a usable customer; `REFUND` per the illustrative contract is excluded; unrecognized types must not auto-`N/A`.

**Suggested Answer:**

```sql
CASE
  WHEN event_type IS NULL
    THEN 'INSUFFICIENT_DATA'
  WHEN event_type = 'REFUND'
    THEN 'NOT_APPLICABLE'
  WHEN event_type <> 'SALE'
    THEN 'INSUFFICIENT_DATA'
  WHEN customer_id IS NULL
    OR BTRIM(customer_id)=''
    THEN 'FAIL'
  ELSE 'PASS'
END
```

This is a **`CASE` fragment** belonging inside a `SELECT` over pinned rule/schema versions. Catalog-approved out-of-scope types like `HEARTBEAT` may return verified `N/A`; uncataloged types must never auto-`N/A`. Reference existence and accuracy require separate rules.

### Exercise 6 — Why Is `BTRIM` Insufficient for International Data?

Sources may contain zero-width characters or special Unicode whitespace that PostgreSQL's default `BTRIM` does not strip.

**Answer:** enforce a **versioned normalization policy** with shared conformance tests across PostgreSQL, Java, and producers defining which Unicode whitespace/control characters count as blank. Never strip invisible characters blindly if they carry meaning in business IDs, lest two legitimate IDs collide.

### Exercise 7 — Are Two Deliveries Two Business Events?

Raw has D03 and D09 sharing `(tenant, source, event_id=E03)`, identical source revision, and identical payload hash.

**Answer:** `raw_delivery_count = 2` yet `logical_event_count = 1` for E03. Under at-least-once delivery, redelivery is normal; consumers must be idempotent. If payload hashes differ, investigate corrections, versions, or conflicts rather than deleting one record blindly.

### Exercise 8 — What Evidence Decides Producer vs. Parser as Root Cause?

Hypothesis A: producer serialized blanks. Hypothesis B: parser turned C03 into blank.

**Answer:** capture **raw serialized bytes/hashes prior to parsing** alongside parsed canonical outputs for the same source revision. If raw already holds blank and parser preserves it → A holds while B cannot explain the first bad boundary. If raw holds C03 while parsed turns blank → B holds. Back findings with independent billing truth and pinned v1/v2 replay rather than inspecting curated alone.

### Exercise 9 — Does Comparing Yesterday's v1 Against Today's v2 Prove Causality?

Producer v1 processed invoice cohort A yesterday; v2 processed cohort B today, showing more blank customers.

**Answer:** no. Cohorts differ, missing-loyalty prevalence may shift, and upstream schemas may have drifted; time correlation remains confounded. Replay **identical immutable invoice fixtures** on v1/v2/v3, holding schemas, configs, clocks, and references constant while changing only the mapper. Pair with negative controls, code diffs, and regression tests.

### Exercise 10 — Event Keys with Tenants and Revisions

Both `SALES_A` and `SALES_B` emit event ID `E03`; `E03` also carries source revisions 1 and 2 after a correction.

**Answer:** never key solely on bare `event_id`. Namespace logical events by `(tenant_id, source_system, event_id)`; add `source_revision` for delivery/revision history; project current state from the authoritative revision with a version guard. Deduplicating on `delivery_id` double-counts events; deduplicating blindly on `event_id` drops valid corrections or mixes tenants.

### Exercise 11 — Complete Arrival Counts Yet Defective Fields

Manifest expects 8, distinct arrivals equal 8, raw deliveries equal 9, blank customers equal 2.

**Answer:** `source_arrival_coverage = 8/8 = 100%`, while `required_customer_defect_rate = 2/8 = 25%` against fixture truth; the metrics measure different dimensions. Raw delivery count (9) reflects duplicate deliveries and must not serve as the expected denominator. A source batch complete in **event count** can still fail in **field content**.

### Exercise 12 — Counting Blast Radius Across Lineage

Curated G11 holds bad data; the dependency graph points to 15 downstream products. Only `finance_report` and `customer_analytics` hold receipts showing `M6` applied; `fraud_feature_store` remains on `M5`.

**Answer:** never claim all 15 read bad data. There are **2 confirmed generation-level exposures**; remaining descendants stay potential/unknown pending receipts. While fraud did not ingest M6, it must still catch up to M7 if listed in `required_for_recovery`. Row-level consumption additionally requires inspecting filters and keys.

### Exercise 13 — Does a NULL Reference `JOIN` Prove an Orphan Key?

An event at 09:55 carries `C17`, while reference CDC has only committed through 09:40. `LEFT JOIN` returns NULL.

**Answer:** no. `CUSTOMER_REFERENCE_EXISTS = INSUFFICIENT_DATA` until reference completeness is proven for that tenant, keyspace, and valid time; it is a pending lookup, not a confirmed orphan. It may trigger a separate reference-availability SLA incident. Moreover, delayed reference CDC cannot explain raw blank E03, because raw was blank prior to any lookup.

### Exercise 14 — Is One SQL Query Showing Equal Totals Enough?

Curated total = 550 and billing truth total = 550, yet E03/E06 still sit in `UNKNOWN`.

**Answer:** no. Monetary totals agree while customer attribution is off by 160. Run row-level truth joins on stable keys, aligned on currency, time, `as_of`, and expected populations. Matching sums can also hide offsetting positive/negative errors; always reconcile **key sets, business attributes, and aggregates**.

### Exercise 15 — Controlled Replay Separating Both Causes

Four combinations: producer v1/v2 × mart idempotent/append-based, with duplicate E03 present in input.

**Answer:**

| Mapping | Mart | Attribution | Revenue |
| --- | --- | --- | ---: |
| v1 valid | Idempotent | Accurate | 550 |
| v2 broken | Idempotent | Wrong E03/E06 | 550 |
| v1 valid | Append (bug) | Accurate | 650 |
| v2 broken | Append (bug) | Wrong E03/E06 | 650 |

The experiment confirms mapping drives wrong attribution while missing idempotency drives overcount. Fixing only one branch leaves the other failure intact.

### Exercise 16 — Measuring Escape Rate After Adding a Gate

The producer still emits 2 defective events out of 8. The new rule and gate quarantine both, publishing zero bad events downstream.

**Answer:** source defect rate remains `2/8 = 25%`; escape rate drops from `2/2 = 100%` to `0/2 = 0%`. Published bad rows drop, yet downstream completeness falls and quarantine backlogs grow; the source mapping must still be fixed so valid business transactions are not withheld.

### Exercise 17 — Incomplete Recovery Even Though Mart Matches

Mart M7 totals 550, yet `finance_report` applied M7 while `customer_analytics` remains on M6 and `fraud_feature_store` on M5.

**Answer:** end-to-end recovery is incomplete if all three are required. Check source→mart reconciliation, consumer applied versions/inboxes, caches, and report exports across all required consumers, triggering replay/rebuilds where needed. Never treat `outbox_dispatched` or `mart_rebuild_success` as consumer recovery proof.

### Exercise 18 — Designing an End-to-End RCA for a DATA_QUALITY Pipeline

A batch/stream pipeline has source manifests, parser, customer reference, DQ rules, quarantine, CDC corrections, and multiple consumers. After a deployment, `UNKNOWN` spikes, revenue diverges, and one rule times out. Outline steps to establish root causes and amplification factors.

**Verifiable Plan Answer:**

1. **Incident scope:** record source, tenant, window, schema/rule versions, confirmed vs. suspected scope, false alarms/`U`/`MISSING`, severity, and owners.
2. **Preserve evidence:** manifest, source snapshot, raw payload hashes, producer diff, parser config, rule/attempts, reference readiness, lineage, and consumer checkpoints.
3. **Independent truth:** invoices/registry/business `as_of`; distinguish missing sources, blank raw fields, reference `U`, and unrecognized event types.
4. **First bad boundary:** reconcile `source truth → producer → raw → parser → DQ → curated → mart → consumer` per event and revision.
5. **Causal tree:** separate defect origin, failed rule/gate, fallback propagation, replay amplification, and detection latency branches.
6. **Competing hypotheses:** producer mapping, parser normalization, reference CDC, join multiplicity, FX, consumer idempotency—paired with falsification tests.
7. **Counterfactuals:** same-fixture v1/v2/v3 mapping, old vs. new rules, replay with/without idempotent consumer, pinning source and reference versions.
8. **Blast radius:** expected vs. arrived vs. unknown keys, impacted logical events, at-risk value, excess mart effects, and confirmed/applied consumer generations.
9. **Containment:** HOLD/quarantine, preserve old evidence, halt unsafe effects, avoid reporting current data clean while sources remain defective.
10. **Root fixes:** producer semantic mapping + required-value rule gate + consumer logical-effect idempotency and revision guards.
11. **Reprocess:** ingest corrected source revisions, re-evaluate rules (P/F/U/N/A/M) with provenance, reconcile curated/consumers, and keep historical SLA records.
12. **Acceptance:** set equality, verified customer/amount truth, zero duplicate effects, required consumers on new generation, and traceable proof.
13. **Prevention:** contract/property tests missing optional IDs, post-commit fault injection, source manifest and monitor health alerts, canaries, owners, and due dates.
14. **Report:** RCA causal evidence/confidence, rejected alternatives, metrics, residual risks, reopen criteria, and independent reviewer approval.

**Core takeaway:** a strong RCA not only identifies **"where the error started,"** it proves **"why it bypassed barriers, how far it spread, what amplified its impact, and how we verify fixes prevent recurrence."**

## 20. Implementation Checklist and Key Takeaways

### 20.1. Before Concluding Root Cause

- [ ] Defined incident ID, scope, data products, source windows, severity, grouping policy, and owners.
- [ ] Separated **source defect, failed control, propagation, amplifier, and detection gap**.
- [ ] Separated **symptom** from **root cause**, acknowledging independent causal branches.
- [ ] Anchored source expected manifests, keyspaces, and partition inventories independently of observed arrivals.
- [ ] Pinned source/schema/rule/reference snapshots, business `as_of`, and source revisions.
- [ ] Established independent truth or authoritative evidence supporting accuracy claims.
- [ ] Reconciled `source → raw → parser → DQ → curated → mart → consumer` to locate the first bad boundary.
- [ ] Built timelines tracking event/commit/ingest/evaluation/publish/consumer-applied times, separating occurred vs. recorded timestamps.
- [ ] Classified hypotheses as `OBSERVED / HYPOTHESIS / SUPPORTED / VERIFIED / REJECTED / UNKNOWN`.
- [ ] Backed every material causal edge with falsification tests/evidence or noted unproven status explicitly.
- [ ] Refused to accept deploy correlations, dashboard drift, or `ERROR` logs alone as causal proof.
- [ ] Used 5 Whys/fishbones for ideation while branching whenever causes are not strictly sequential.
- [ ] Tested counterfactuals using **identical fixtures, pinned contexts, and single-variable swaps** wherever feasible.
- [ ] Evaluated competing explanations (source mapping, parser, reference, join, FX, retries, consumer).

### 20.2. When Measuring Defects and Blast Radius

- [ ] Keyed logical events by tenant/source/`event_id` and revision; avoided counting raw deliveries as business events.
- [ ] Measured batch source completeness and field completeness separately against manifest denominators.
- [ ] Kept DQ `P/F/U/verified N/A` and `MISSING/STALE` collection states strictly separate.
- [ ] Backed `N/A` conditions with applicability proofs and `U` with reference/source readiness evidence.
- [ ] Refused to label `JOIN` NULLs as orphans when reference snapshots are incomplete.
- [ ] Ran **bidirectional** count/key diffs; never trusted `COUNT(*)` equality as proof of integrity.
- [ ] Verified `NULL`, blank, whitespace, domains, conditional rules, and false PASS/false FAIL rates.
- [ ] Distinguished logical duplicates from multiple valid business events and at-least-once retries.
- [ ] Profiled by producer build/cohort/tenant and tested change points for mix shifts.
- [ ] Conducted monetary/accuracy reconciliation against independent truth honoring currency, rounding, and versions.
- [ ] Kept misattributed customer value distinct from **net monetary overcount**; never summed metrics across grains.
- [ ] Traced lineage by generation/version and consumer receipts rather than table names alone.
- [ ] Reported **confirmed exposed / potentially exposed / verified unaffected / unknown** separately.
- [ ] Treated missing raw/manifest/reference/evidence as unknown/unassessable, never PASS or unaffected.
- [ ] Tracked historical exposure separately from current recovered state; recovery never erases past SLA breaches.

### 20.3. When Remediating and Preventing Recurrence

- [ ] Executed audited containment: HOLD, quarantine, rollback/freeze, preserving raw evidence.
- [ ] Fixed **source semantic mapping** directly rather than hiding defective sources behind heavier quarantine.
- [ ] Updated rules (`v2`) to enforce required/conditional/semantic validity with tests covering null/blank/exceptions/unknowns.
- [ ] Enforced DQ gates validating expected rule inventories, coverage, mandatory outcomes, and evidence seals.
- [ ] Enforced idempotent consumer effects keyed by logical key and source revision; retries post-COMMIT never double-add.
- [ ] Emitted source corrections as new revisions while preserving prior raw/decision audit logs.
- [ ] Reprocessed/backfilled exact affected scopes under matching contexts without mixing generations.
- [ ] Enforced set/amount/customer reconciliations and version guards all the way to required consumers.
- [ ] Verified consumer applied checkpoints and aggregates rather than stopping at outbox dispatch.
- [ ] Added regression, property, and fault-injection tests covering source mapping, retries, reference lag, stale results, and schema shifts.
- [ ] Verified canary/shadow rollouts against truth, cohort coverage, and false-positive guardrails before opening gates.
- [ ] Published RCA report with owners, actions, causal proofs, rejected alternatives, limitations, residual risks, and due dates.
- [ ] Monitored observation windows, reopen criteria, recurrence rates, and escape rates.
- [ ] Kept raw customer IDs and PII out of public metrics/logs; applied restricted locators, hashes, ACLs, and retention.

### 20.4. Seven Core Takeaways

1. **Where an error starts is rarely where users notice it.** Find the *first bad boundary* across snapshots and lineage; a wrong mart can trace back to producer mapping or consumer replay depending on the symptom.
2. **One incident can have multiple root causes and multiple failed barriers.** Separate source defects, failed rules/gates, propagation, and amplification rather than forcing everything into one vague "system bug."
3. **Correlation is not causation.** Test identical inputs with pinned versions/configs, use negative controls, weigh rival hypotheses, and mark `unknown` when evidence runs short.
4. **Quantify strictly by grain and unit.** Raw deliveries differ from logical events, misattributed amount differs from net revenue overcount, and lineage reachability differs from confirmed consumer adoption.
5. **Unverified data is not valid data.** Missing manifests, reference `U`, `MISSING`/`STALE` rules, and unavailable truth sources must remain explicit in denominators and blast radius reports.
6. **Remediation spans source, barriers, pipeline, and consumers.** Blocking publication is only containment; source fixes must still be revalidated, backfilled, and reconciled downstream with idempotency and version guards.
7. For **DATA_QUALITY**, RCA combines data profiling, SQL/Java 17, the six dimensions (**completeness, validity, accuracy, consistency, uniqueness, timeliness**), expected manifests, rule/evidence ledgers, and pipeline monitoring to prove **defect origins, spread mechanisms, true blast radius, and lasting prevention**.
