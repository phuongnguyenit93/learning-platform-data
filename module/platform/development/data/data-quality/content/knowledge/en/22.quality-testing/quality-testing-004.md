# Property-Based Testing of Rules and Data Invariants

> **Chapter:** Quality Testing  
> **Module:** DATA_QUALITY  
> **Objective:** Distinguish example-based testing from *property-based testing*, data invariants, and *metamorphic testing*; design controlled data generators, define oracles/preconditions, detect counterexamples, and shrink failures; evaluate rules across all six quality dimensions and control PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE outcomes; implement PostgreSQL SQL, Java 17, stateful pipeline testing, CI gates, and coverage measurement without shifting denominators.

## 1. A "Green" Test Suite Does Not Guarantee Rules Are Correct

Suppose a team builds an order-checking pipeline. One rule requires `customer_id` when `order_type=SALE`; another verifies `amount_vnd >= 0` on regular payment transactions. Existing tests:

```text
SALE, customer_id="C100", amount_vnd=100000 -> PASS
SALE, customer_id=null, amount_vnd=100000   -> FAIL
```

These two sample tests miss bugs such as:

- `customer_id="  "` is treated as present because it is not `null`.
- `order_type="RETURN"` has a valid negative amount yet is wrongly hit by the SALE rule.
- One order with two valid events is treated as duplicate merely because they share `order_id`.
- The pipeline silently drops unparseable records, leaving a 100% PASS rate on what remains.
- Retrying the same batch double-counts total revenue while individual record fields still look valid.
- Customer reference is not finalized yet missing lookup results are labeled `FAIL`.

**Property-based testing** (PBT) does not feed just two fixed inputs; it generates **many structured test cases**, checks the expected property for each, and upon failure returns a **reproducible counterexample**. **Invariant testing** verifies relationships that must hold across datasets, pipeline stages, or states over time. However, if the property itself is **wrongly specified** (e.g., "every negative amount is invalid"), thousands of green runs still fail to guarantee true quality.

### 1.1. Running Scenario

A merchant has the following records:

| `event_id` | `order_id` | `event_type` | `customer_id` | `amount_vnd` | Meaning |
| --- | --- | --- | --- | ---: | --- |
| E1 | O10 | SALE | C1 | 100,000 | Valid sale. |
| E2 | O10 | REFUND | C1 | -20,000 | Partial refund, valid per contract. |
| E3 | O11 | SALE | `"   "` | 50,000 | Missing usable customer value. |
| E4 | O12 | SALE | C2 | -50,000 | Violates non-negative rule for SALE, if source is finalized. |
| E5 | O13 | SALE | C3 | 75,000 | Awaiting C3 registry update; cannot yet decide referential existence. |
| E5 (resent) | O13 | SALE | C3 | 75,000 | Likely a delivery duplicate, not a new business transaction. |

**PBT question:** Does the rule behave properly across **every input class within the modeled domain**, not only E1/E3? **Invariant question:** After parsing, normalization, validation, deduplication, and loading into curated tables, what relationships must remain intact and under which conditions?

### 1.2. Four Verification Layers to Separate

| Layer | Example | Nature |
| --- | --- | --- |
| **Execution testing** | Worker does not crash on Unicode or empty arrays. | Software mechanics operate properly. |
| **Measurement testing** | Rule `SALE_CUSTOMER_REQUIRED` distinguishes null/blank/usable. | Rule evaluates accurately per contract. |
| **Data invariant testing** | Every accepted event has a stable source key; no two current rows share a key. | Relationships across data and state. |
| **Ground-truth accuracy testing** | Normalized amount matches source vouchers and FX rules. | Requires an independent oracle / ground truth. |

Never use passing Java unit tests to conclude **production data** has no defects. Tests verify *rules/software*; a data quality run checks *specific datasets*. Both need evidence, versions, and explicit scope.

## 2. Core Concepts: Examples, Properties, Invariants, and Oracles

### 2.1. Concrete Examples (Example-Based Tests)

A test for `normalizeCustomerId(" C001 ")` expecting `"C001"` is easy to read and great for guarding known regressions, yet it covers only that exact case. Unicode whitespace, `null`, casing, and distinct namespaces go untested unless extra examples are written.

### 2.2. Properties

A property is a general statement about a function or dataset **within a domain and under explicit preconditions**. For example, for a normalization function with a clear contract:

\[
\forall x \in D_{\text{supported}},\quad
N(N(x)) = N(x)
\]

This is **idempotence**: normalizing twice makes no further change. It does **not** prove `N` preserves identity if normalization collapses `"A-1"` and `"A1"` into one ID even when they represent two valid distinct entities.

### 2.3. Invariants

An invariant is something that **must always hold** within a defined scope/state. For example:

```text
For each (tenant_id, source_system, event_id)
within one authoritative current-state projection:
  current_row_count <= 1
```

This invariant makes no sense in an **append-only event history**, where multiple versions or attempts of the same event are valid. **Grain and observation point are integral parts of the invariant.**

### 2.4. What Is an Oracle?

An **oracle** is the mechanism that determines expected output, not a restatement of the code under test. It may be:

- A source-of-truth or a contract approved by the data owner.
- A simpler *reference model* independent of the production implementation.
- A mathematical formula with explicit preconditions.
- A metamorphic relation when absolute outputs are unknown.
- Purposefully sampled human-reviewed true/false labels.

**The oracle problem:** if the oracle is computed by the very function under test, checks will effortlessly PASS. Calling `normalizeCustomerId` to compute expected values for all generated inputs and comparing them against `normalizeCustomerId` is circular testing and proves nothing.

### 2.5. Metamorphic Relations

When the exact right output for every individual input is unknown, check **relationships across multiple executions**. For example:

```text
Input S       -> score(S)
Permute S     -> score(permute(S))
If score is defined over a set of records, not order:
  score(permute(S)) == score(S)
```

This only holds if the scorer is truly *order-insensitive* and both runs share the **same snapshot, rule version, ID set, and rounding policy**. If a rule checks monotonic event sequences, permuting events can legitimately change the outcome.

### 2.6. Necessary Criteria for a Good Test Specification

A property should answer:

1. Which **input domain**: tenant/source/type, event or current state, full or partial payload?
2. What **preconditions**: source finalized, reference ready, finite numeric values, compatible version?
3. What **relation/output**: equality, bounded threshold, no lost keys, satisfying P/F/U/N/A?
4. What **precision**: exact decimal, approved tolerance, timezone/calendar, units?
5. Where is the **independent oracle**?
6. How are **counterexamples** recorded and replayed?
7. **Owner and severity:** does a test failure block deployment or publication?

## 3. Classifying Properties Across the Six Quality Dimensions

### 3.1. Suggested Matrix

| DQ Dimension | Testable Property | Key Preconditions |
| --- | --- | --- |
| **Completeness** | Every expected source key has exactly one accepted/rejected/quarantine disposition; expected raw counts reconcile. | Complete expected manifest, clear grain and quarantine policy. |
| **Validity** | Every accepted SALE has a usable customer ID and valid amount domain; all enums belong to the versioned code set. | Subtypes, schema/rule version, and zero/negative semantics defined. |
| **Accuracy** | Normalized/converted values match independent truth/control totals within approved tolerance. | Trustworthy truth source, exact as-of/FX, and rounding. |
| **Consistency** | Computing the same semantic measure from raw and curated over identical scope matches or reconciles cleanly. | Identical cohort, filters, grain, units, point-in-time, and policy. |
| **Uniqueness** | Current view holds at most one row per logical key; replaying the same delivery produces no extra effect. | Distinguish event logs, CDC revisions, and entity lifecycles. |
| **Timeliness** | Events/snapshots publish before deadline for expected sources/partitions; lag respects business calendars. | Manifest, watermark, and SLA version confirmed. |

**Do not write properties broader than the contract.** "Every order amount must be positive" is wrong when refunds/cancellations differ; "every day must have data" is wrong when holidays are approved; "every order_id is unique across all history" is wrong when an order legitimately emits multiple events.

### 3.2. Outcome Codes and Execution Statuses

Evaluating a rule instance can return:

```text
PASS                sufficient evidence, rule satisfied
FAIL                sufficient evidence, rule violated
INSUFFICIENT_DATA   missing input/reference/snapshot to conclude
NOT_APPLICABLE      proven rule does not apply to scope
```

**MISSING_RESULT** belongs to the collection layer when a scheduled rule **produces no reliable result**, usually due to timeouts, bugs, or output write errors. It is not a substitute value for P/F/U/N/A. A test suite must verify both **evaluator outputs** and **expected rule instance accounting**; otherwise a worker crash can produce a fake "0 FAIL" dashboard.

### 3.3. Do Not Confuse Invariants with Alert Thresholds

`COUNT(DISTINCT event_id) <= COUNT(*)` is a valid SQL inequality yet far too weak to guarantee data has no duplicates. A threshold like "NULL rate < 1%" is a **quality threshold** permitting some error rate; it is **not** the invariant "every record has required fields." Distinguish:

- **Logical invariant:** mandatory condition that must never break in data/models (e.g., accepted records must have stable keys).
- **Business threshold:** allowable defect percentage per risk policy (e.g., minimum 99.9% completeness).
- **Detector expectation:** distributional assumption (e.g., refund ratio does not spike).

Properties about detectors only prove the detector behaves as expected on synthetic data; they do not prove every anomalous event is a real-world data defect.

## 4. From Business Requirements to Property Specifications

### 4.1. Example: `SALE_CUSTOMER_REQUIRED`

Contract:

```text
Rule ID: SALE_CUSTOMER_REQUIRED
Rule version: v2
Applies when:
  event_type == SALE
  and schema_version is supported
Expected customer_id:
  string, non-null, nonblank after approved whitespace handling
Condition unknown:
  INSUFFICIENT_DATA for conditional rule
Known non-SALE event:
  NOT_APPLICABLE
```

Properties:

1. Every SALE with a usable ID → rule PASS.
2. Every SALE with `null`, `""`, or blank ID per policy → FAIL.
3. Every REFUND of verified type → N/A for the **SALE rule**, not automatically N/A for all other rules.
4. If event_type is undetermined → U (and a separate type-required/validity rule may FAIL).
5. Changing `amount` while preserving `event_type/customer_id` does not alter the outcome **of the customer-required rule**.
6. Identical event payload + rule version + reference policy → deterministic decision.

### 4.2. Do Not Overgeneralize from Examples

If tests only generate SALE and REFUND, a new producer sending `CHARGEBACK` may go unchecked. When the contract does not yet authorize CHARGEBACK, the evaluator must **classify unsupported enums** or mark conditional rules as U depending on policy, never auto-N/A. A property must not claim "every type other than SALE is N/A" when only **certain types are recognized**.

### 4.3. Conservation Invariants

For each finalized snapshot, if ingestion policy preserves every source logical event with one disposition:

\[
E = A + Q + R + M
\]

Where:

- `E`: count of expected **logical event IDs** from the manifest.
- `A`: accepted, `Q`: quarantined, `R`: rejected per disposition policy.
- `M`: still-missing expected IDs with evidence.

This equation holds only when the **four sets are mutually disjoint and cover all expected keys**, with no unexpected accepted keys, and every count uses the exact same grain. Checking numeric equality alone is **insufficient**: one missing key and one extra key cancel out in raw counts. Verify set differences and uniqueness.

### 4.4. State Preconditions Explicitly

For example, "raw→curated total amount is conserved" can fail validly if:

- Curated excluded invalid events per policy.
- Currency conversion involves rounding.
- The batch contained duplicate deliveries that were deduplicated.
- Source is delta events while curated is current state.
- The amount field changed semantic meaning after normalization.

A more accurate invariant:

> Over the exact same set of **accepted logical events**, identical source snapshot/rule/FX versions, and deterministic conversion, the normalized sum must equal the sum of converted values rounded at the exact specified **level**, within approved tolerance/precision.

Without policy versions or source snapshots guaranteeing these conditions, results remain **inconclusive** rather than treating discrepancies as high-confidence DQ FAILs.

## 5. Domain-Driven Generator Design

### 5.1. Generate Both Valid and Controlled Faulty Inputs

A good generator does more than emit random strings. It models:

```text
tenant_id       : T1/T2, including same customer ID across tenants
source_system   : SALES_A/SALES_B
event_id        : stable unique logical ID, with optional duplicate delivery
event_type      : SALE/REFUND/UNKNOWN/null
schema_version  : supported/unsupported/null
customer_id     : valid/blank/null/wrong format
amount_vnd      : positive/zero/negative/very large/precision boundary
event_at        : before/at/after watermark, timezone/DST edge
reference_state : ready/not ready/absent/ambiguous
delivery_mode   : once/duplicate/out-of-order
```

Generating by **groups with expected labels** lets properties be measured properly instead of picking random values and guessing PASS whenever data happens to "look valid."

### 5.2. Generate Valid Domain Objects First, Then Mutate

Strategy:

1. Construct a `ValidSale` via a builder guaranteeing tenant, stable event ID, usable customer ID, amount VND ≥ 0, and valid version.
2. Mutate **exactly one dimension**: drop customer ID, swap with blank, switch type to REFUND, repeat delivery ID, inject whitespace, swap currency, mark reference unready.
3. Verify outputs change **only on rules legitimately affected**, or remain invariant when changing an unrelated attribute.
4. Inject multiple controlled faults concurrently to test **precedence and multi-violation collection**, not just single-error records.

For instance, mutating `customer_id="C1"→"  "` makes customer-required FAIL without making the amount rule FAIL. Changing `event_type` SALE→REFUND shifts applicability; the amount rule must be evaluated under the new type rather than reusing stale decisions.

### 5.3. Generated Distributions Are Not Production Distributions

To uncover defects, intentionally **oversample edge cases** such as null/blank, timestamp boundaries, duplicates, long strings, and key collisions. Never use the FAIL ratio on generated cases to **estimate real-world defect rates**: generators balance edge cases deliberately, whereas real traffic differs widely. Measure production data quality from expected cohorts and properly designed sampling.

### 5.4. Input Classes That Must Be Included

| Class | Samples | Typical Bugs Found |
| --- | --- | --- |
| Nullability | `null`, absent, explicit JSON null | Faulty COALESCE/default logic. |
| Whitespace | `""`, space, tab, Unicode spaces | Non-blank check gaps. |
| Numeric | 0, negative, max/min, decimal scaling | Overflow, rounding, wrong sign policy. |
| Timestamp | Near SLA, business day edge, late/early | Wrong inclusive/exclusive bounds, timezone bugs. |
| Identity | Same ID across tenants/sources | Missing namespace, false duplicates. |
| Hierarchy | Empty arrays, null elements, nested missing fields | Missed item-level violations. |
| Reference | Gaps, overlaps, late CDC, missing snapshots | FAIL instead of U, wrong as-of lookup. |
| Delivery | Replays/duplicates/reordered/out-of-order | Double counting, stale overwrites. |
| Scope | Empty source partitions, unexpected keys | False PASS via zero denominators. |
| Version | Schema/rule/reference version transitions | Reusing old results under new contracts. |

### 5.5. Do Not Generate Mostly Invalid Inputs Only to Discard Them

PBT frameworks often offer `assume/precondition` to skip unsatisfied inputs. If a generator creates invalid inputs 99% of the time and filters with `assume(valid)`, virtually no cases actually test the property. **Track counts of generated, discarded, executed, and per-class coverage**. Prefer building **valid-by-construction generators**, then applying targeted mutations for invalid inputs.

## 6. Metamorphic Testing: Checking Relations Without Absolute Answers

### 6.1. Record Order Permutation

If a measurement operates over a **set of logical events** with stable keys and order independence:

\[
Q(S) = Q(\operatorname{permute}(S))
\]

For instance, `COUNT DISTINCT accepted event_id` and missing customer rate over a snapshot must stay identical when input order is shuffled. If `ORDER BY`/stream arrival time carries semantic meaning (latest-by-sequence, running balances, session windows), **do not apply this property blindly**.

### 6.2. Partition and Recombine

For sets `S_1` and `S_2` **disjoint in logical keys**:

\[
|S_1 \cup S_2| = |S_1| + |S_2|
\]

However, combined `AVG` cannot equal `AVG(AVG(S_1),AVG(S_2))` when group sizes differ. The true invariant is:

\[
\operatorname{avg}(S_1 \cup S_2)
=\frac{n_1\cdot \operatorname{avg}(S_1)+n_2\cdot \operatorname{avg}(S_2)}
{n_1+n_2}, \qquad n_1+n_2>0
\]

With numeric `NULL`s, weight by **non-null counts** rather than `COUNT(*)`, and define behavior when both groups are empty. For `COUNT(DISTINCT key)`, partition sums add up only when key sets are disjoint.

### 6.3. Duplicate Delivery Without Duplicate Business Events

If a pipeline promises **exactly-once effect** per source event ID:

```text
process([E1, E2])                 -> current state S
process([E1, E2, duplicate(E1)]) -> same logical current state S
```

This property holds only when the duplicate carries the **exact namespace, key, and payload/version**; identical IDs with differing payloads require conflict/revision resolution, never silent dropping. In an append-only **delivery audit**, delivery count rightly increases; the invariant applies to the **current/curated projection**, not the audit log.

### 6.4. Adding or Changing Unrelated Data

If the SALE `customer_id` rule does not depend on `amount`, changing amount 100,000 to 250,000 (within valid bounds) must **leave the customer rule's outcome unchanged**, even though amount rules or control totals may change.

```text
customerRequired(SALE, C1, 100000) = PASS
customerRequired(SALE, C1, 250000) = PASS
```

This is **non-interference**: a check must not depend on fields outside its contract. If a rule indirectly derives `order_type` from amount, document that dependency instead of assuming amount is irrelevant.

### 6.5. Normalization Idempotency

`trim(trim(x)) = trim(x)` usually holds; `normalize(normalize(x)) = normalize(x)` should likewise hold if `normalize` is designed to be idempotent. Still, **uniqueness** of normalized IDs must be checked separately: normalization must never merge two distinct business keys that the contract considers distinct.

### 6.6. Round-Trip Serialization

If `encode/decode` is designed to preserve semantic fields:

\[
\operatorname{decode}(\operatorname{encode}(x))
\equiv_{\text{semantic}} x
\]

Metadata like JSON key ordering, byte whitespace, and timestamp string formatting may change while **business meaning remains equivalent**. Conversely, losing the distinction between absent and JSON null, dropping decimal scale, or shifting event timezone alters meaning and is a bug. Define `semantic equivalence` before writing assertions.

### 6.7. Metamorphic Testing for Time Rules

If a timeliness rule checks `latency = published_at - event_at <= SLA` while **holding event/timezone/SLA constant**, advancing `published_at` by 1 minute **cannot turn a FAIL event into PASS**. This is **latency monotonicity** under fixed preconditions.

However, if a source receives an authorized `backfill exception` or deadlines follow a holiday calendar, outcomes might become N/A or waived under the updated policy. Do not enforce monotonicity across policy transitions.

### 6.8. Metamorphic Relations Break When References Change

Re-evaluating the same event after a **reference snapshot changes** can legitimately flip PASS→FAIL, so "replay always keeps the same outcome" holds **only when pinning identical event payload, rule version, reference snapshot, business as-of, and readiness evidence**.

A poorly designed temporal test demanding "outcomes never change" blocks pipelines from applying retroactive truth corrections.

## 7. Shrinking: Turning Massive Counterexamples into Minimal Understandable Bugs

### 7.1. Why Saving Only the Seed Is Insufficient

A generator emits 5,000 events and finds total amount doubling on retry. To debug quickly, **shrink** the counterexample down to:

```text
tenant=T1
event_id=E1
amount=1
delivery=[E1,E1]
expected current aggregate=1
actual aggregate=2
```

A defect may span both **business rules** and **pipeline idempotency**; shrinking must preserve the failing property and preconditions rather than collapsing into invalid inputs that trigger a completely different error.

### 7.2. Domain-Aware Shrinking Order

1. Remove unrelated records.
2. Shrink groups/partitions/tenants while keeping the triggering namespace.
3. Reduce stateful steps (events, retries, corrections).
4. Simplify strings/timezones/JSON nesting.
5. Reduce numeric values toward 0/1/−1 or boundary points.
6. Try removing optional fields while **preserving fields needed by preconditions**.
7. Re-verify that the minimal counterexample still reproduces under the exact version/seed.

If a bug triggers only at a DST/business-calendar edge, resetting timestamps to an "ordinary day" **erases the bug**; shrinkers must respect boundary dates. If a fault arises from cross-tenant ID collisions, dropping tenant ID alters the root cause.

### 7.3. Persisting Reproducibility Artifacts

Minimum failure artifact:

```yaml
test_id: "CURRENT_VIEW_IDEMPOTENT_REPLAY"
test_version: "v2"
generator_version: "gen-orders-v4"
seed: 20261210
iteration: 1834
shrunk_case_ref: "restricted-regression-case-1834"
input_snapshot_id: "fixture-order-events-v2"
schema_version: "orders-v3"
rule_set_version: "dq-rules-v5"
reference_snapshot_id: "customers-ref-v8"
expected: "one current logical event"
observed: "two current logical events"
reason: "same event replay created duplicate"
```

Do not dump raw PII into public CI build logs. When retention is restricted, store hashes/authorized evidence pointers; reduced fixtures must remain runnable in secure environments. A seed alone **is insufficient** if generator code, schemas, or external data evolve.

### 7.4. PBT Differs from Purely Syntactic Fuzzing

*Fuzzing* helps catch crashes, path traversal, malformed JSON, or Unicode parser exceptions. PBT targets **semantic domain properties**: proper order types, policies, reference lookups, and pipeline invariants. Both techniques complement each other. A system handling 1 million random inputs without crashing can still miscalculate revenue.

## 8. Java 17: Rule Model Separating Conclusions from Evaluability

The example below uses **standard Java 17 only**, requiring no external PBT libraries. Functions `evaluateCustomerRequired` and `evaluateAmountDomain` represent the illustrative **system under test**. In the next section, a test generator drives inputs through these functions against an **independent oracle/model**.

### 8.1. Defining the Data Model and Outcomes

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class SalesQualityRules {

    public enum QualityOutcome {
        PASS,
        FAIL,
        INSUFFICIENT_DATA,
        NOT_APPLICABLE
    }

    public record Event(
        String tenantId,
        String sourceSystem,
        String eventId,
        String eventType,
        String schemaVersion,
        String customerId,
        BigDecimal amountVnd
    ) {}

    public record Result(
        QualityOutcome outcome,
        String reasonCode
    ) {}

    private static boolean supportedType(String type) {
        return Objects.equals(type, "SALE")
            || Objects.equals(type, "REFUND");
    }

    private static boolean supportedSchema(String version) {
        return Objects.equals(version, "v1");
    }

    private static boolean usableString(String value) {
        return value != null && !value.strip().isEmpty();
    }

    public static Result evaluateCustomerRequired(Event e) {
        if (e == null) {
            return new Result(
                QualityOutcome.INSUFFICIENT_DATA,
                "EVENT_NOT_AVAILABLE"
            );
        }

        if (!supportedSchema(e.schemaVersion())
                || !supportedType(e.eventType())) {
            return new Result(
                QualityOutcome.INSUFFICIENT_DATA,
                "CONTRACT_OR_TYPE_NOT_RESOLVED"
            );
        }

        if ("REFUND".equals(e.eventType())) {
            return new Result(
                QualityOutcome.NOT_APPLICABLE,
                "RULE_APPLIES_ONLY_TO_SALE"
            );
        }

        if (!usableString(e.customerId())) {
            return new Result(
                QualityOutcome.FAIL,
                "REQUIRED_CUSTOMER_ID_MISSING_OR_BLANK"
            );
        }

        return new Result(
            QualityOutcome.PASS,
            "REQUIRED_CUSTOMER_ID_PRESENT"
        );
    }

    public static Result evaluateAmountDomain(Event e) {
        if (e == null
                || !supportedSchema(e.schemaVersion())
                || !supportedType(e.eventType())) {
            return new Result(
                QualityOutcome.INSUFFICIENT_DATA,
                "CONTRACT_OR_TYPE_NOT_RESOLVED"
            );
        }

        if (e.amountVnd() == null) {
            return new Result(
                QualityOutcome.FAIL,
                "REQUIRED_AMOUNT_MISSING"
            );
        }

        // v1 contract: SALE >= 0, REFUND <= 0.
        // Zero is allowed on BOTH subtypes in this example.
        int sign = e.amountVnd().signum();
        boolean allowed = "SALE".equals(e.eventType())
            ? sign >= 0
            : sign <= 0;
        return allowed
            ? new Result(
                QualityOutcome.PASS,
                "AMOUNT_SIGN_ALLOWED_FOR_EVENT_TYPE"
              )
            : new Result(
                QualityOutcome.FAIL,
                "AMOUNT_SIGN_NOT_ALLOWED_FOR_EVENT_TYPE"
              );
    }
}
```

### 8.2. Intentional Limitations of the Sample Code

- `schema_version=v1` is a sample contract; production resolves types, versions, and effective policies from a registry rather than hardcoding them arbitrarily.
- `customerId="C1"` only passes **required-value** validation; it does not prove the customer exists or matches the right entity. Reference lookup needs its own rule with snapshots and readiness checks.
- `BigDecimal` represents monetary amounts accurately; the snippet does **not yet** enforce scale, currency, FX, rounding, or amount tolerance.
- `String.strip()` handles many Unicode whitespace characters though not every invisible control character; normalization requires an explicit policy and must not silently alter business IDs.
- `tenantId/sourceSystem/eventId` might be missing, yet these functions only check **customer/amount rules** and do not deem the whole record valid. A publication gate must run **all other mandatory rules**.
- N/A for REFUND on the customer-required rule does **not** mean refunds never need customer IDs elsewhere: it strictly expresses applicability of **one rule**.
- `null/unknown event_type` returns U on both conditional rules; a separate `EVENT_TYPE_REQUIRED/VALID` rule can FAIL if mandated by contract.

### 8.3. Why Retain Reason Codes?

If a test only asserts the PASS/FAIL enum, a code change can shift a reason from `NO_CUSTOMER_REFERENCE` to `BLANK_CUSTOMER_ID` while keeping outcome FAIL, yet triage routing, owner assignment, and quarantine handling diverge. For hard gates, verify both **outcome and reason class/provenance** when required by contract.

### 8.4. Never Use PBT to Certify an Unapproved Policy

In the example, REFUND amounts are negative or zero. Another system may represent refunds as **positive** numbers tagged `event_type=REFUND` and apply the minus sign downstream. Both models are valid. PBT must take the **actual approved contract** upfront instead of elevating a test's assumption into a mandatory "data quality standard."

## 9. Java 17: Property Test Harness with Reproducible Seed

### 9.1. Why Not Just Call Functions with 10,000 Random Strings?

A useful test suite must **know upfront** the expected outcome for each group and generate sufficiently diverse variations. This example uses JDK `SplittableRandom` and builders producing *valid SALE*, *invalid customer*, and *valid/invalid refund* records, checking them against the Section 8 rules.

Save the class below as `SalesQualityPropertyChecks.java` in a practice workspace **if running standalone**; it assumes `SalesQualityRules` from Section 8 is saved in `SalesQualityRules.java` in the same package. This Markdown guide does not create extra files or run scripts; the code supports self-study and integration into project test suites.

### 9.2. Standard-Library-Only Java PBT Code

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.SplittableRandom;

public final class SalesQualityPropertyChecks {

    private static final long SEED = 20261210L;
    private static final int ITERATIONS = 10_000;
    private static final SalesQualityRules.QualityOutcome PASS =
        SalesQualityRules.QualityOutcome.PASS;
    private static final SalesQualityRules.QualityOutcome FAIL =
        SalesQualityRules.QualityOutcome.FAIL;
    private static final SalesQualityRules.QualityOutcome NOT_APPLICABLE =
        SalesQualityRules.QualityOutcome.NOT_APPLICABLE;
    private static final SalesQualityRules.QualityOutcome INSUFFICIENT_DATA =
        SalesQualityRules.QualityOutcome.INSUFFICIENT_DATA;

    public static void main(String[] args) {
        SplittableRandom random = new SplittableRandom(SEED);
        int checked = 0;

        for (int i = 0; i < ITERATIONS; i++) {
            String id = "C" + random.nextLong(1, 100_000);
            BigDecimal nonnegative = BigDecimal.valueOf(
                random.nextLong(0, 1_000_000_000L)
            );
            BigDecimal negative = BigDecimal.valueOf(
                -random.nextLong(1, 1_000_000_000L)
            );

            SalesQualityRules.Event validSale = event(
                i, "SALE", "v1", " " + id + " ", nonnegative
            );

            // Property A: generated valid SALE has customer.
            require(
                SalesQualityRules.evaluateCustomerRequired(validSale)
                    .outcome() == PASS,
                "valid-sale-customer", i, validSale
            );

            // Property B: changing only the amount cannot
            // change customer-required rule's result.
            SalesQualityRules.Event changedAmount = event(
                i, "SALE", "v1", " " + id + " ", negative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(validSale)
                    .equals(
                        SalesQualityRules.evaluateCustomerRequired(
                            changedAmount
                        )
                    ),
                "customer-noninterference-with-amount",
                i, changedAmount
            );

            // Property C: valid amount signs under the
            // versioned illustrative business contract.
            require(
                SalesQualityRules.evaluateAmountDomain(validSale)
                    .outcome() == PASS,
                "nonnegative-sale", i, validSale
            );
            SalesQualityRules.Event validRefund = event(
                i, "REFUND", "v1", id, negative
            );
            require(
                SalesQualityRules.evaluateAmountDomain(validRefund)
                    .outcome() == PASS,
                "negative-refund", i, validRefund
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(validRefund)
                    .outcome() == NOT_APPLICABLE,
                "refund-customer-rule-not-applicable",
                i, validRefund
            );

            // Property D: invalid SALE customer variants.
            for (String blank : List.of("", " ", "  ", "\t")) {
                SalesQualityRules.Event invalid = event(
                    i, "SALE", "v1", blank, nonnegative
                );
                require(
                    SalesQualityRules.evaluateCustomerRequired(invalid)
                        .outcome() == FAIL,
                    "blank-customer-must-fail", i, invalid
                );
                checked++;
            }

            SalesQualityRules.Event nullCustomer = event(
                i, "SALE", "v1", null, nonnegative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(nullCustomer)
                    .outcome() == FAIL,
                "null-customer-must-fail", i, nullCustomer
            );

            // Property E: unknown type/version is not N/A.
            SalesQualityRules.Event unknown = event(
                i, "CHARGEBACK", "v1", id, nonnegative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(unknown)
                    .outcome() == INSUFFICIENT_DATA,
                "unknown-type-not-n-a", i, unknown
            );

            SalesQualityRules.Event unknownVersion = event(
                i, "SALE", "v9", id, nonnegative
            );
            require(
                SalesQualityRules.evaluateCustomerRequired(unknownVersion)
                    .outcome() == INSUFFICIENT_DATA,
                "unknown-schema-not-passed", i, unknownVersion
            );

            // Property F: deterministic evaluation for same input.
            require(
                SalesQualityRules.evaluateAmountDomain(validSale)
                    .equals(
                        SalesQualityRules.evaluateAmountDomain(validSale)
                    ),
                "deterministic-same-input", i, validSale
            );
            checked += 9;
        }

        System.out.println(
            "PASS seed=" + SEED
                + " iterations=" + ITERATIONS
                + " assertions_checked=" + checked
        );
    }

    private static SalesQualityRules.Event event(
        int i,
        String type,
        String version,
        String customer,
        BigDecimal amount
    ) {
        return new SalesQualityRules.Event(
            "T1",
            "SALES_A",
            "E" + i,
            type,
            version,
            customer,
            amount
        );
    }

    private static void require(
        boolean condition,
        String propertyName,
        int iteration,
        Object input
    ) {
        if (!condition) {
            throw new AssertionError(
                "property=" + propertyName
                    + " seed=" + SEED
                    + " iteration=" + iteration
                    + " counterexample=" + input
            );
        }
    }
}
```

### 9.3. What Has This Harness Checked and What Has It Missed?

- **Checked:** numerous contract-compliant SALE/REFUND examples, determinism, amount non-interference with the customer rule, null/blank handling, unknown types/versions, and sign policies.
- **Not checked:** multi-tenant generation, duplicate deliveries, reference readiness, XML/JSON parsers, event-time semantics, schema registry exceptions, SQL/joins, and pipeline side effects.
- **No automatic shrinker:** on failure it prints the counterexample, seed, and iteration; developers shrink manually or adopt a shrinking PBT framework.
- **Does not prove probabilistic "near correctness"** if the generator misses an input class; high iteration counts never compensate for a broken oracle or policy.

**Log safety limit:** demo code prints `input.toString()` for learning clarity. Production must not dump IDs/tax numbers/PII/raw payloads into public CI logs; store a fixture reference and non-sensitive fields sufficient for reproduction.

### 9.4. Using a Dedicated PBT Framework

Frameworks like *jqwik*, *QuickTheories*, or equivalents provide generators/combinators, shrinking, seed replay, and class coverage. When adopting a library, **pin its version and consult that version's API**. The snippet below is **pseudocode**, not a promise to compile under every version:

```text
property("valid SALE customer is present")
  .forAll(validSaleGenerator())
  .check(sale ->
      evaluateCustomerRequired(sale) == PASS)
  .shrinkPreservingPrecondition()
  .reportSeedAndMinimalCounterexample()
```

In CI, always re-run fixed regression fixtures from prior bugs rather than relying solely on fresh random seeds. For concurrency/streaming, add state-machine testing or failure injection since pure PBT functions do not induce race conditions.

### 9.5. Real Counterexamples Should Be Preserved as Regression Tests

If a build wrongly passes `customer_id="\t"`, record:

```text
property = SALE_CUSTOMER_NONBLANK
seed = 20261210
minimal input = {
  schema_version:v1,
  event_type:SALE,
  customer_id:"\t"
}
expected = FAIL
actual = PASS
rule_version = v2
```

After fixing, promote that input into a **fixed regression example** while keeping the property generating thousands of variations. A bug record containing only a "seed" without generator version or contract snapshot may cease reproducing after upgrades.

## 10. PostgreSQL: Building Independent Test Data with Manifests

The SQL examples below use PostgreSQL. The `dq_property` schema separates **expected logical events**, **raw deliveries**, and **current curated events**. The goal is to illustrate invariants that fail even when row counts happen to equalize. Intentionally defective data rows are **not production data**.

### 10.1. Expected Source Manifest

```sql
CREATE SCHEMA IF NOT EXISTS dq_property;

CREATE TABLE dq_property.expected_events (
    test_run_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_type text NOT NULL,
    expected_customer_id text,
    expected_amount_vnd numeric(20,2) NOT NULL,
    expected_by timestamptz NOT NULL,
    source_complete boolean NOT NULL,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system, event_id
    )
);
```

In production, a manifest might hold counts/checksums/offset ranges rather than individual IDs, yet there **must be an independent source** to detect expected partitions/events that never arrived. `source_complete` must come from a verified source manifest/checkpoint, never inferred from already seeing 4 rows.

### 10.2. Delivery Receipt Log Preserving Transport Identity

```sql
CREATE TABLE dq_property.raw_deliveries (
    test_run_id text NOT NULL,
    delivery_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_type text,
    customer_id text,
    amount_vnd numeric(20,2),
    event_at timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL,
    payload_hash text NOT NULL,
    PRIMARY KEY (test_run_id, delivery_id)
);
```

An event can be received multiple times at the transport layer; different `delivery_id`s do not imply different `event_id`s. Two deliveries sharing `event_id` with different `payload_hash`es require a **source revision/conflict** policy; never deduplicate blindly and drop a legitimate change.

### 10.3. Current Curated Table

```sql
CREATE TABLE dq_property.curated_events (
    test_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    event_type text NOT NULL,
    customer_id text,
    amount_vnd numeric(20,2) NOT NULL,
    materialization_version text NOT NULL,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system, event_id
    )
);
```

The primary key protects the *current projection*, **not** event history; if an event receives versioned corrections, the current row updates with CAS/idempotency rather than appending duplicate current rows. This model does not prove accuracy on its own when both source and curated contain the same error.

### 10.4. Test Data Intentionally Containing Missing and Extra Keys

```sql
INSERT INTO dq_property.expected_events (
    test_run_id, source_snapshot_id, tenant_id,
    source_system, event_id, event_type,
    expected_customer_id, expected_amount_vnd,
    expected_by, source_complete
) VALUES
('RUN1','S1','T1','SALES_A','E1','SALE','C1',100000,
 '2026-12-10 12:00:00+07',true),
('RUN1','S1','T1','SALES_A','E2','REFUND','C1',-20000,
 '2026-12-10 12:00:00+07',true),
('RUN1','S1','T1','SALES_A','E3','SALE','C2',50000,
 '2026-12-10 12:00:00+07',true),
('RUN1','S1','T1','SALES_A','E4','SALE','C3',75000,
 '2026-12-10 12:00:00+07',true);

INSERT INTO dq_property.raw_deliveries (
    test_run_id, delivery_id, tenant_id,
    source_system, event_id, event_type,
    customer_id, amount_vnd,
    event_at, ingested_at, payload_hash
) VALUES
('RUN1','D1','T1','SALES_A','E1','SALE','C1',100000,
 '2026-12-10 10:00:00+07',
 '2026-12-10 10:01:00+07','hash-e1'),
('RUN1','D2','T1','SALES_A','E2','REFUND','C1',-20000,
 '2026-12-10 10:01:00+07',
 '2026-12-10 10:02:00+07','hash-e2'),
('RUN1','D3','T1','SALES_A','E3','SALE','  ',50000,
 '2026-12-10 10:02:00+07',
 '2026-12-10 10:03:00+07','hash-e3'),
('RUN1','D4','T1','SALES_A','E3','SALE','  ',50000,
 '2026-12-10 10:02:00+07',
 '2026-12-10 10:05:00+07','hash-e3');

INSERT INTO dq_property.curated_events (
    test_run_id, tenant_id, source_system,
    event_id, event_type, customer_id,
    amount_vnd, materialization_version
) VALUES
('RUN1','T1','SALES_A','E1','SALE','C1',100000,'M1'),
('RUN1','T1','SALES_A','E2','REFUND','C1',-20000,'M1'),
('RUN1','T1','SALES_A','E3','SALE','  ',50000,'M1'),
('RUN1','T1','SALES_A','EXTRA','SALE','C9',99999,'M1');
```

In this test: manifest expects E1–E4, raw only received E1–E3 with E3 delivered twice, and curated has E1/E2/E3 plus **EXTRA**, missing E4. **Expected count = curated count = 4**, yet the key sets differ; E3 also lacks a usable customer ID. The exercise uses these faulty states as a **negative fixture**, not as valid data.

### 10.5. Separating Grains When Reading Tables

| Table | Key / Grain | Used to Measure |
| --- | --- | --- |
| `expected_events` | Logical event IDs per manifest/run | Source completeness, expected denominator. |
| `raw_deliveries` | Transport delivery ID | Ingest latency, duplicate/replay attempts, raw evidence. |
| `curated_events` | Authoritative current logical event key | Uniqueness and current-state reconciliation. |

`COUNT(*)` of `raw_deliveries` is 4 while `COUNT(DISTINCT event_id)` is 3. `COUNT(*)` of curated is also 4 yet includes an extra key. **Set-level invariants** are required rather than comparing raw/curated row counts alone.

## 11. PostgreSQL: Completeness, Uniqueness, and Value Reconciliation Invariants

### 11.1. Checking Missing Logical Keys

```sql
SELECT
    e.test_run_id,
    e.tenant_id,
    e.source_system,
    e.event_id
FROM dq_property.expected_events AS e
WHERE e.test_run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_property.curated_events AS c
      WHERE c.test_run_id = e.test_run_id
        AND c.tenant_id = e.tenant_id
        AND c.source_system = e.source_system
        AND c.event_id = e.event_id
  );
```

**Expected result:** E4 is missing. Absence of E4 in source/curated must be interpreted per source readiness. In the fixture, `source_complete=true` for RUN1, making this a **confirmed completeness failure** for expected key E4 under the illustrative contract. If the manifest is unfinalized, do not conclude `FAIL` from temporary absence; hold U and evaluate delivery timeliness against its own deadline.

### 11.2. Checking Unexpected Keys

```sql
SELECT
    c.test_run_id,
    c.tenant_id,
    c.source_system,
    c.event_id
FROM dq_property.curated_events AS c
WHERE c.test_run_id = 'RUN1'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_property.expected_events AS e
      WHERE e.test_run_id = c.test_run_id
        AND e.tenant_id = c.tenant_id
        AND e.source_system = c.source_system
        AND e.event_id = c.event_id
  );
```

**Result:** EXTRA. **A 4/4 count match does not guarantee key-set equality**. In production, an extra key could stem from a stale manifest or mixed curated partitions; reconcile snapshot/manifest versions before declaring the record "invalid."

### 11.3. Checking Delivery Duplicates and Payload Conflicts Separately

```sql
SELECT
    tenant_id,
    source_system,
    event_id,
    COUNT(*) AS delivery_count,
    COUNT(DISTINCT payload_hash) AS distinct_payloads,
    CASE
        WHEN COUNT(DISTINCT payload_hash) > 1
            THEN 'CONFLICT_OR_SOURCE_REVISION'
        WHEN COUNT(*) > 1
            THEN 'DUPLICATE_DELIVERY_CANDIDATE'
        ELSE 'SINGLE_DELIVERY'
    END AS diagnosis
FROM dq_property.raw_deliveries
WHERE test_run_id = 'RUN1'
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) > 1;
```

E3 has two deliveries with identical payload hash. Duplicate **delivery effects** may be suppressed per source key/sequence contract while keeping audit and ingestion metrics. `COUNT(DISTINCT payload_hash)>1` warns to distinguish legitimate payload revisions from anomalous ID reuse rather than labeling both defective blindly.

### 11.4. Invariant on Amount Domain by Event Type

```sql
SELECT
    test_run_id, tenant_id, source_system,
    event_id, event_type, amount_vnd,
    CASE
        WHEN event_type = 'SALE' AND amount_vnd < 0
            THEN 'FAIL_SALE_NEGATIVE'
        WHEN event_type = 'REFUND' AND amount_vnd > 0
            THEN 'FAIL_REFUND_POSITIVE'
        WHEN event_type IN ('SALE','REFUND')
            THEN 'PASS'
        ELSE 'INSUFFICIENT_DATA_OR_UNSUPPORTED_TYPE'
    END AS amount_domain_result
FROM dq_property.curated_events
WHERE test_run_id = 'RUN1'
ORDER BY tenant_id, source_system, event_id;
```

SQL here demonstrates **sign rule v1** on a `amount_vnd NOT NULL` column. If source sends `NULL` prior to curated loading, required-amount validation must run earlier in raw/staging. When type is unknown, **do not assume N/A**. Amount **accuracy** still requires independent documents/reconciliation.

### 11.5. Invariant on Usable Customer ID for SALE

```sql
SELECT
    c.test_run_id,
    c.tenant_id,
    c.source_system,
    c.event_id,
    c.customer_id,
    CASE
        WHEN c.event_type = 'SALE'
         AND (
             c.customer_id IS NULL
             OR BTRIM(c.customer_id) = ''
         )
            THEN 'FAIL_REQUIRED_CUSTOMER'
        WHEN c.event_type = 'SALE'
            THEN 'PASS_CUSTOMER_VALUE_PRESENT'
        WHEN c.event_type = 'REFUND'
            THEN 'NOT_APPLICABLE_TO_REFUND'
        ELSE 'INSUFFICIENT_DATA'
    END AS customer_required_result
FROM dq_property.curated_events AS c
WHERE c.test_run_id = 'RUN1'
ORDER BY c.event_id;
```

**Result:** E3 FAILs due to `"  "`. This is a required-value rule and does **not** prove E1/E2/C1 match the actual person. `BTRIM` has limits with Unicode whitespace; if the contract normalizes other space characters, align the SQL/Java normalization policy and cross-test both.

### 11.6. Amount Reconciliation Between Expected Source and Curated

```sql
SELECT
    e.event_id,
    e.expected_amount_vnd AS truth_amount_vnd,
    c.amount_vnd AS curated_amount_vnd,
    CASE
        WHEN c.event_id IS NULL
            THEN 'MISSING_CURATED_RECORD'
        WHEN e.expected_amount_vnd = c.amount_vnd
            THEN 'MATCH'
        ELSE 'VALUE_MISMATCH'
    END AS amount_reconciliation
FROM dq_property.expected_events AS e
LEFT JOIN dq_property.curated_events AS c
  ON c.test_run_id = e.test_run_id
 AND c.tenant_id = e.tenant_id
 AND c.source_system = e.source_system
 AND c.event_id = e.event_id
WHERE e.test_run_id = 'RUN1'
ORDER BY e.event_id;
```

In the fixture, expected amount is the independent synthetic truth of the **test oracle**, not real-world proof. Production must query an authoritative truth source; if both source data and curated share the same transform bug, comparing two copies yields a false MATCH. For FX, lock tolerance and rounding rules by contract instead of naive binary float equality.

### 11.7. Checking Join Operators Do Not Multiply Rows

When joining an event against reference records with overlapping validity intervals, one event can fan out into two rows. A protective invariant:

```sql
-- Example candidate/enriched_data table in a real system with
-- (test_run_id, tenant_id, source_system, event_id).
SELECT
    test_run_id, tenant_id, source_system, event_id,
    COUNT(*) AS enriched_rows
FROM enriched_data
WHERE test_run_id = :run_id
GROUP BY test_run_id, tenant_id, source_system, event_id
HAVING COUNT(*) > 1;
```

`enriched_data` is an **illustrative table outside the schema DDL**, not created above. For legitimate one-to-many business relationships, grain must include the child ID. Treat `COUNT>1` as a violation only when the enriched contract specifies **one row per logical event**.

### 11.8. Verifying Schema and Data Versions of Measurements

Reconciling source snapshot S1 against curated materialization M2 built from S2 can raise false errors even when both are healthy. An invariant check should assert:

```text
expected.source_snapshot_id == curated.lineage.source_snapshot_id
expected.schema_version == evaluator.schema_version
expected.rule_set_version == evaluated.rule_set_version
expected.business_as_of == evaluated.business_as_of
```

If versions mismatch, raise `VERSION_SCOPE_MISMATCH`/U before drawing P/F decisions from numbers. A test fixture holding data without provenance cannot prove the pipeline reproduces valid outputs.

## 12. PostgreSQL: Invariants on P/F/U/N/A Outcomes and Denominators

### 12.1. Expected Rule Instances Must Derive from Expected Scope

To prove a test suite is not "green" merely from **missing results**, maintain an independent expected inventory:

```sql
CREATE TABLE dq_property.expected_checks (
    test_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    mandatory boolean NOT NULL,
    applicable_expected boolean,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    ),
    FOREIGN KEY (
        test_run_id, tenant_id, source_system, event_id
    ) REFERENCES dq_property.expected_events (
        test_run_id, tenant_id, source_system, event_id
    )
);

CREATE TABLE dq_property.rule_results (
    test_run_id text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','FAILED','TIMED_OUT','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    applicability_verified boolean NOT NULL DEFAULT FALSE,
    reason_code text,
    evidence_ref text,
    evaluated_at timestamptz,
    PRIMARY KEY (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    ),
    FOREIGN KEY (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    ) REFERENCES dq_property.expected_checks (
        test_run_id, tenant_id, source_system,
        event_id, rule_id
    )
);
```

`applicable_expected=NULL` means applicability is **undetermined**, not FALSE. If the rule catalog/expected checks table itself is completely empty, this join also misses the gap; reconcile `expected_events × mandatory_rule_catalog` to detect **configuration gaps** before trusting denominators.

### 12.2. SQL Distinguishing Verified Results from Missing Results

```sql
WITH verified AS (
    SELECT
        e.test_run_id,
        e.tenant_id,
        e.source_system,
        e.event_id,
        e.rule_id,
        e.rule_version,
        e.mandatory,
        e.applicable_expected,
        r.execution_status,
        r.quality_outcome,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND e.applicable_expected IS FALSE
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND e.applicable_expected IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_property.expected_checks AS e
    LEFT JOIN dq_property.rule_results AS r
      ON r.test_run_id = e.test_run_id
     AND r.tenant_id = e.tenant_id
     AND r.source_system = e.source_system
     AND r.event_id = e.event_id
     AND r.rule_id = e.rule_id
    WHERE e.test_run_id = :run_id
)
SELECT
    test_run_id,
    tenant_id,
    source_system,
    event_id,
    rule_id,
    mandatory,
    applicable_expected,
    execution_status,
    quality_outcome,
    effective_outcome
FROM verified
ORDER BY event_id, rule_id;
```

**Conservative verification definition:** N/A is accepted only when expected applicability=FALSE and proof exists; P/F require expected applicability=TRUE; U needs a reason; any missing/timed-out/invalid-evidence result falls into `MISSING_RESULT` at the **collector/gate**. If applicability evidence changes mid-run, version expected rule instances and re-evaluate instead of mutating silently under the same run ID.

### 12.3. Decision Total Conservation Invariant

When every expected check accounts for one effective state row, with:

\[
N=P+F+U+NA+M
\]

`N` is the **count of expected rule instances**; `P`, `F`, `U`, `NA` are effective outcomes, and `M` is missing/invalid execution results. This equation partitions according to the system's taxonomy and **does not prove rules are bug-free**. If an unclassified/NULL status slips through, sums mismatch or miscount; check status domain and uniqueness.

```sql
WITH classified AS (
    -- Uses the "verified" CTE from Section 12.2, keeping column
    -- effective_outcome. Here it is just an illustrative CTE name.
    SELECT * FROM verified
)
SELECT
    COUNT(*) AS expected_checks,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'PASS'
    ) AS passes,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'FAIL'
    ) AS fails,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'INSUFFICIENT_DATA'
    ) AS unknowns,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'MISSING_RESULT'
    ) AS missing_results
FROM classified;
```

This query **only runs after defining the `verified` CTE again** inside the same SQL statement (PostgreSQL CTEs do not persist across statements). It illustrates the partitioning formula, not a standalone executable script.

### 12.4. Rule Pass Rate Denominators Must Not Drop Unknowns

Example of 100 required rule instances:

```text
P = 80
F = 10
U = 5
NA = 3 (verified)
M = 2
N = 100

coverage_of_decidable_applicable = (80+10)/(80+10+5+2)
                                = 90/97 ≈ 92.78%
pass_share_among_decided = 80/(80+10) ≈ 88.89%
pass_share_of_all_expected = 80/100 = 80%
```

These three ratios answer **different questions**. Never call 88.89% "88.89% of all data is valid," because U/M and N/A remain. For partial datasets with missing source manifests, denominator `N` also requires cohort/source coverage checks; if expected checks are empty due to misconfiguration, never substitute 100% for 0/0.

### 12.5. Checking Consistency Between Outcome Types and Evidence

Properties should enforce:

- `PASS` requires the rule to apply and metrics/evidence to meet contract.
- `FAIL` requires the rule to apply, confirmed violation evidence, and sufficient source snapshots.
- `NOT_APPLICABLE` requires **applicability proof**, not just a flag emitted by the evaluator.
- `INSUFFICIENT_DATA` requires a reason and retry schedule/owner for mandatory rules.
- `MISSING_RESULT` cannot enter verified P/F sets even if the job runner logged success.
- Rule results must bind event, `rule_version`, `input_snapshot_id`, and `reference_version` for replayability.

If `reference_ready=false` yet the evaluator outputs `FAIL: CUSTOMER_NOT_FOUND` on an empty join, a **result provenance** property test must catch the bug even if the SQL query runs cleanly.

## 13. PostgreSQL: Testing Transformation Invariants and Multi-Path Reconciliation

### 13.1. Comparing Two Independent Computation Paths

Suppose the transformation for accepted SALEs leaves VND amounts unchanged. Compare deduplicated raw logical events directly against curated:

```sql
WITH raw_unique AS (
    SELECT
        tenant_id, source_system, event_id,
        MIN(amount_vnd) AS min_amount,
        MAX(amount_vnd) AS max_amount,
        COUNT(DISTINCT payload_hash) AS payload_variants
    FROM dq_property.raw_deliveries
    WHERE test_run_id = 'RUN1'
      AND event_type = 'SALE'
    GROUP BY tenant_id, source_system, event_id
),
raw_stable AS (
    SELECT
        tenant_id, source_system, event_id, min_amount
    FROM raw_unique
    WHERE payload_variants = 1
      AND min_amount = max_amount
),
curated_sales AS (
    SELECT tenant_id, source_system, event_id, amount_vnd
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
      AND event_type = 'SALE'
)
SELECT
    r.event_id,
    r.min_amount AS raw_amount,
    c.amount_vnd AS curated_amount,
    CASE
        WHEN c.event_id IS NULL THEN 'MISSING_CURATED'
        WHEN r.min_amount = c.amount_vnd THEN 'MATCH'
        ELSE 'AMOUNT_MISMATCH'
    END AS result
FROM raw_stable AS r
LEFT JOIN curated_sales AS c
  ON c.tenant_id = r.tenant_id
 AND c.source_system = r.source_system
 AND c.event_id = r.event_id
ORDER BY r.event_id;
```

**Preconditions:** raw deliveries share stable payloads/keys, same run/source snapshot, and `SALE amount unchanged` contract. `MIN/MAX` avoids arbitrarily picking a conflicting version; if source revisions intentionally adjust amounts, pick the **authoritative revision** via source sequence instead of treating MIN/MAX as truth. This query misses curated `EXTRA`; pair it with the unexpected-key query in Section 11.2.

### 13.2. Permutation Testing Is Not `ORDER BY`

SQL `SELECT` gives no ordering guarantees without `ORDER BY`. A property "shuffling inputs yields identical outputs" must compare **keyed sets and values** under canonical rules rather than arbitrary row-order strings. Use symmetric `EXCEPT` or FULL OUTER JOIN by key:

```sql
WITH expected_set AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_property.expected_events
    WHERE test_run_id = 'RUN1'
),
curated_set AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
)
SELECT 'EXPECTED_NOT_CURATED' AS difference_kind, x.*
FROM (
    SELECT * FROM expected_set
    EXCEPT
    SELECT * FROM curated_set
) AS x
UNION ALL
SELECT 'CURATED_NOT_EXPECTED', y.*
FROM (
    SELECT * FROM curated_set
    EXCEPT
    SELECT * FROM expected_set
) AS y
ORDER BY difference_kind, event_id;
```

Expected fixture outcome: `EXPECTED_NOT_CURATED=E4` and `CURATED_NOT_EXPECTED=EXTRA`. `EXCEPT` applies **set semantics**, so separate uniqueness/duplicate checks remain necessary if tables lack PKs or allow duplicate deliveries. Pick exact columns/domains for comparison per contract precision.

### 13.3. Computing Aggregates by Group and Overall

Over a set of **unique logical events**, `SUM` is additive across disjoint partitions while `AVG` requires weighting. SQL checking count/sum conservation:

```sql
WITH by_source AS (
    SELECT
        tenant_id,
        source_system,
        COUNT(*)::bigint AS n,
        SUM(amount_vnd) AS total
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
    GROUP BY tenant_id, source_system
),
combined AS (
    SELECT
        COALESCE(SUM(n), 0) AS from_groups_n,
        COALESCE(SUM(total), 0::numeric) AS from_groups_total
    FROM by_source
),
direct AS (
    SELECT
        COUNT(*)::bigint AS direct_n,
        COALESCE(SUM(amount_vnd), 0::numeric) AS direct_total
    FROM dq_property.curated_events
    WHERE test_run_id = 'RUN1'
)
SELECT
    direct_n = from_groups_n AS count_invariant,
    direct_total = from_groups_total AS sum_invariant
FROM direct
CROSS JOIN combined;
```

This check holds on curated **even when curated contains defective data**: it proves SQL aggregation agrees internally with the table itself, not completeness or accuracy. Never treat it as the sole oracle. With floating-point sums, addition order can alter rounding; prefer `NUMERIC` for money and specify tolerance if approximation is unavoidable.

### 13.4. Testing Fees/Taxes/FX with Justified Tolerance

If `gross = net + tax` in the same currency, assert exact numeric equality unless policy allows rounding variants. When line items round individually vs. rounding once at document level, small differences can be valid; express the exact formula and level:

\[
\text{gross} = \sum_i \operatorname{round}_{\text{line}}(\text{net}_i+\text{tax}_i)
\]

or:

\[
\text{gross} = \operatorname{round}_{\text{document}}\big(\sum_i \text{net}_i+\sum_i\text{tax}_i\big)
\]

These two formulas **are not always equal**. A property must not enforce equality between both rounding schemes when business rules mandate only one.

### 13.5. Dual Computation Paths Sharing the Same Source Can Share Correlated Bugs

If two implementations call the same broken FX library, differential tests still PASS. Maintain at least one independent oracle: owner-verified effective rate tables, finalized source vouchers, expert-reviewed samples, or manual exact-decimal computations. Differential equality is **consistency evidence**, not accuracy truth on its own.

## 14. Stateful Property Testing for Pipelines, Retries, and Event Replay

### 14.1. A Correct Pure Function Fails If Operation Sequences Break

Real batch/stream systems carry state:

```text
Source snapshot S1
  -> attempt A1 -> staging G1
  -> DQ gate -> publish G1
  -> consumer checkpoint C1

Failure: crash or timeout
  -> retry/replay A2
  -> must not duplicate logical effect or regress version
```

Properties must run over **action sequences**, not merely final inputs:

```text
create event
ingest event
ingest duplicate
checkpoint
crash worker
restore
ingest duplicate again
publish
consumer applies event twice
```

An independent state model tracks expected current keys, amounts, and decision versions. Execute actions against the system under test and check output/ledger state after **every key step**, not only final row counts.

### 14.2. Stateful Invariants

| Invariant | Applies When | Counterexample |
| --- | --- | --- |
| **Current unique key** | Current projection, not history. | After retry, two current rows share (tenant, source, event_id). |
| **Idempotent replay** | Identical event ID/payload/version, idempotent consumer effects. | Total amount doubles after duplicate delivery. |
| **Monotonic decision version** | Same event/rule, approved version order. | Event decision version 2 applied; late version 1 overwrites it. |
| **Fencing/CAS** | Writer lease/epoch and active pointer. | Worker token 41 commits after worker 42. |
| **No partial visibility** | Partition-level publish boundary. | Readers see half G1 and half G2. |
| **Source accounting** | Manifest finalized. | Published PASS while expected source partition is still missing. |
| **Audit retention** | Append-only decision/attempt ledger. | Retry deletes prior failed attempt, losing RCA. |
| **Consumer reconciliation** | Required downstream consumers acknowledged receipt. | Outbox sent successfully yet mart stays on old sequence. |

Tests must define **transaction boundaries**. Assuming multi-partition snapshot isolation when a system is only atomic per partition causes dataset-wide all-or-nothing tests to fail despite meeting its published design contract. Test the exact isolation/atomicity guarantees declared by the service.

### 14.3. Pure State-Machine Model

Reference model illustration:

```text
ModelState:
  logical_events : Map<LogicalKey, CanonicalPayload>
  current_decisions : Map<EventRuleKey, DecisionVersion>
  active_generations : Map<Partition, GenerationId>
  consumer_versions : Map<ConsumerEventRuleKey, DecisionVersion>
  accepted_key_set : Set<LogicalKey>
  quarantined_key_set : Set<LogicalKey>

Actions:
  Receive(event)
  ReceiveDuplicate(event)
  CorrectSource(eventKey, sourceRevision, newPayload)
  Validate(ruleVersion, snapshotVersion)
  Publish(generation, expectedActive, fenceToken)
  DeliverOutbox(eventId)
  ReplayConsumer(consumerId)
  CrashAndRestart(workerId)
```

After each action, check properties:

1. A logical key must never reside simultaneously in accepted and quarantine **if the disposition model defines them as mutually exclusive at a given version**.
2. Re-delivering identical payloads does not grow `accepted_key_set`.
3. Valid source corrections create a new version or update current state with audit logs without erasing source history.
4. Stale publisher tokens never alter `active_generations`.
5. Applied consumer versions never decrease; duplicate decision events never inflate aggregate effects.

If an event transitions across **multiple dispositions over time** (quarantined yesterday, accepted after correction), key/compare by `decision_version` rather than applying "never in both" across **entire history**.

### 14.4. Failure Injection Checks

| Crash Point | Expectation |
| --- | --- |
| Before staging commit | Retry leaves no active partial state. |
| After staging commit, before checkpoint | Idempotent chunk/retry does not double-count. |
| After validation, before publish | Active consumers never observe unpublished generations. |
| After publish COMMIT, before ACK | Reading ledger returns `ALREADY_PUBLISHED` without bumping publish_seq again. |
| After outbox insert, before dispatch | Relay resends while consumer inbox deduplicates. |
| After consumer effect, before ACK | Consumer retry does not apply the effect twice. |
| Source schema changes mid-run | Version-pinned runs do not mix schemas; new plans record provenance. |
| Concurrent writers A/B | Fencing tokens + CAS block stale worker overwrites. |

**Never simulate failures solely by throwing exceptions before commit**. The most dangerous failures occur **after commit succeeds yet the client misses the response**, so test uncertain outcomes and idempotent reconciliation.

### 14.5. Do Not Claim Exactly-Once Delivery from Current State Properties Alone

At-least-once delivery works if **exactly-once effect** is enforced by inboxes, transactions, and ledgers. Asserting delivery receipt count equals one misses the target; assert instead:

```text
delivery_count >= 1
logical_effect_count == 1
current_authoritative_version == expected_version
```

For external side effects (sending emails, transferring funds), idempotency keys at destination systems or compensation policies are required; internal database transactions cannot guarantee end-to-end exactly-once.

## 15. Temporal Properties and Evolving References

### 15.1. As-Of Lookups Cannot Blindly Use Latest State

Example:

```text
09:00 reference C1 = ACTIVE
10:00 event E1 occurs
10:05 reference C1 = BLOCKED (valid from 10:05)
10:07 E1 arrives at processor
```

If the rule requires `CUSTOMER_ACTIVE_AT_EVENT_TIME`, E1 must join C1 as of **10:00** using snapshots proving the valid interval, not latest state at 10:07. Property:

```text
For any event t strictly inside [valid_from, valid_to):
  asOfLookup(referenceHistory, t)
    == referenceVersionCovering(t)
```

Test boundaries **t=valid_from** (inclusive) and **t=valid_to** (exclusive). A single misplaced `<=` causes boundary events to match two intervals simultaneously.

### 15.2. Insufficient Snapshots Must Never Yield Referential FAIL

A negative property:

```text
event_at = 10:00
reference_complete_through = 09:55
lookup matched rows = 0

expected: INSUFFICIENT_DATA
for CUSTOMER_REFERENCE_EXISTS
```

Source event watermarks passing 10:00 do not prove **reference CDC** is complete up to that timestamp. Concluding FAIL "customer does not exist" requires proving complete keyspace/tenant/reference snapshot/valid-time coverage and a closed-world policy.

### 15.3. Same Event, Same Snapshot → Deterministic

\[
DQ(e, r, v, s) = DQ(e, r, v, s)
\]

`e`: immutable event payload; `r`: rule ID; `v`: rule version; `s`: reference snapshot. Determinism holds **when the evaluator avoids wall-clock time, randomness, or mutable external state**. If timeliness rules consult `evaluated_at` or dynamic deadlines, **pin evaluation time** in test contexts; never assume two runs an hour apart still preserve identical timeliness outcomes.

### 15.4. Retroactive Reference Corrections Break "Replay Always Identical"

Suppose next day the registry corrects C1 to BLOCKED retroactive to 09:30. Under initial snapshot R10, 10:00 event E1 PASSes; under corrected R11, E1 flips FAIL. Correct property:

```text
same event, same rule, same reference snapshot => same result
new approved reference snapshot may revise decision
revision must increment decision_version
old decision must remain auditable
consumer must not apply older revision after newer revision
```

Never write a property asserting "the same event ID's outcome can never change": it prevents systems from retracting real errors after truth corrections.

### 15.5. Timeliness with Business Calendars

A 15-minute SLA might be calculated as:

```text
deadline = event_at + 15 minutes
on_time if published_at <= deadline
```

Yet another service defines a "15 business-minute" SLA or excludes holidays, defers cutoffs, or grants late-event grace periods. Generators must emit timestamps around deadlines, timezones/DST edges, and test business calendar versions. Never use naive wall-clock addition as an oracle when SLAs follow business hours.

### 15.6. Conditional Monotonicity

Holding event_at and deadline constant:

- Moving `published_at` from on-time to late cannot improve `PASS_timeliness`.
- Increasing lag past the deadline can flip PASS→FAIL.
- However, **re-running checks at a later time** after publication must never alter historical event time or `published_at`.

Backfilling to fix current completeness likewise **does not erase** historical SLA breaches. Tests must separate `historical_timeliness_outcome` from `current_dataset_completeness`.

### 15.7. Empty Data and Not-Applicable Cases

A partition with expected 0 events on an approved holiday can PASS control total 0. However, a partition lacking an expected manifest while receiving 0 rows must yield U/configuration gap rather than auto-N/A or PASS. Generate both cases; oracles must consult **source calendars/manifests**, never observed row counts.

## 16. Testing Accuracy and Detectors: Independent Ground Truth Required

### 16.1. "Two Sources Match" Does Not Prove Real-World Accuracy

Source `orders` and curated `revenue` can both store an amount wrong by a factor of ×10 due to an FX bug upstream before the pipeline split. A SQL join finds matching values while **true accuracy still FAILs**. Comparing copies primarily checks **consistency**; checking accuracy demands independent evidence such as issued invoices, bank statements, contracts, or authoritative master systems at the matching point in time.

An **evidence trail** should record:

```text
event_id / stable source key
business_as_of
reference_snapshot_id
truth_document_id / truth_source
truth_grain
unit/currency and rounding
rule_id + version
evidence_ref + evaluated_at
```

### 16.2. What Should a Truth Sample Balance?

A 100-case sample with 99 normal rows and 1 anomaly is too small to test whether a detector distinguishes valid exceptions. Collect:

- A random sample representative of production distributions if estimating overall defect rates.
- **Purposeful strata:** sources/tenants/types/versions, extreme values, nulls, missing references, refunds, holidays.
- Negative cases (confirmed faults) and **hard negatives** (unusual yet valid).
- Cases predicted PASS by rules to uncover false negatives, rather than inspecting alerts alone.
- U/MISSING cases to measure evaluation coverage.

When oversampling defects for testing power, **never** treat sample defect rates as production prevalence without proper statistical weighting.

### 16.3. Error Detection Matrix

Given ground-truth labels strictly partitioned into **truly invalid** and **truly valid** (excluding U from the binary matrix while reporting U coverage separately):

| Truth | Detector Reports FAIL | Detector Reports PASS |
| --- | --- | --- |
| Truly invalid data | True positive (TP) | False negative (FN) |
| Truly valid data | False positive (FP) | True negative (TN) |

\[
\mathrm{precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN},\qquad
\mathrm{FNR}=\frac{FN}{FN+TP}
\]

With zero denominators, metrics are **undefined** or follow declared conventions; never default to 100% and declare a perfect detector. Separate detector performance from insufficient ground truth, annotation reliability, and sample representativeness.

### 16.4. A Dangerous False-Alert Case

Rule `AMOUNT_NONNEGATIVE` flags every negative record as FAIL. Source contains:

```text
SALE amount=-100 -> confirmed invalid
REFUND amount=-100 -> confirmed valid
```

The detector produces **FPs on refunds** if subtype is omitted. A PBT generator emitting only positive/negative SALEs misses this false positive; generators must include **legitimate business exceptions** and independent oracles. Fix by making the rule **subtype-conditional**, not raising thresholds to hide defects.

### 16.5. Mutation Testing to Measure Test Sensitivity

*Mutation testing* deliberately alters code/rules, such as:

- `<` to `<=` at boundaries.
- `AND` to `OR` in applicability.
- Dropping `tenant_id` from a JOIN predicate.
- Switching `event_at` to `ingested_at`.
- Changing `COUNT(DISTINCT event_id)` to `COUNT(*)`.
- Removing `NULL/blank` checks.
- Turning "missing reference before ready = U" into FAIL.
- Replacing idempotent upsert with append.

A strong PBT suite should **fail against those faulty mutations**. A "high mutation score" still does not replace business oracles or end-to-end tests; a **surviving mutant** can signal a test gap, an equivalent mutant, or unreachable code. Record the breakdown instead of reporting a bare number.

### 16.6. Testing the Tests Themselves

Property tests have bugs too. Assertions reading `assert True`, generators returning the same single record, and oracles calling production logic can all pass falsely. During code review, verify:

1. At least one **negative fixture** makes each property fail against known buggy code.
2. Every critical input class is generated and observed (coverage labels/histograms).
3. Independent oracles or justified metamorphic relations exist.
4. Failures capture seeds/counterexamples and reproduce reliably.
5. No handler swallows `AssertionError` and marks the test PASS.
6. Overly narrow `assume` clauses do not skip nearly all cases.
7. Iteration budgets and timeouts do not silently skip tests in builds.

## 17. Integrating PBT and Invariants into CI/CD, Data Contracts, and Monitoring

### 17.1. Distinct Roles Across Testing Layers

| Layer | Data and Tools | Objective |
| --- | --- | --- |
| **Unit/example** | Small fixtures, Java/JUnit or equivalent. | Document expectations at known boundaries. |
| **Property/mutation** | Domain generators, Java 17/PBT framework. | Expose counterexample classes and applicability bugs. |
| **SQL invariant** | PostgreSQL test schema, static snapshots. | Set equality, grain, nulls, joins, references. |
| **Integration** | Parser → rules → DB → outbox. | Ensure components agree on contract/version. |
| **Stateful/failure injection** | Retries, concurrent writers, replays, CDC gaps. | Idempotency, fencing, atomic publish/retraction. |
| **Shadow/canary** | Real traffic tested under new rule version without blocking. | Assess FP/FN, performance/coverage before hard gates. |
| **Production DQ monitor** | Expected partitions/events, evidence, KPIs. | Catch defective, missing, late, or drifting live data. |

PBT on synthetic fixtures cannot replace production profiling and monitoring; production monitors cannot replace code tests during rule upgrades.

### 17.2. Sample CI Pipeline

```mermaid
flowchart TD
    A["Change to rule / parser / transform"] --> B["Static checks + contract review"]
    B --> C["Example + edge fixtures"]
    C --> D["Seeded property/mutation tests"]
    D --> E["PostgreSQL set invariants + reconciliation"]
    E --> F["Integration/stateful replay tests"]
    F --> G{"All mandatory tests complete and pass?"}
    G -->|No or missing| H["Block release + counterexample/evidence"]
    G -->|Yes| I["Shadow/canary on stratified data"]
    I --> J{"FP/FN, coverage, latency acceptable?"}
    J -->|No/unknown| K["Review or rollback plan"]
    J -->|Yes| L["Approved rollout + production DQ gates"]
    L --> M["Monitor manifest, U/MISSING, drift and SLA"]
```

Key point: **missing or timed-out test steps must block release per policy**, never treated as 0 failures. Systems may permit documented waivers/risk acceptance with owner, approval, and expiry, retaining original outcomes rather than flipping `TEST_FAIL` to `TEST_PASS`.

### 17.3. Fast vs. Deep Test Configurations

Illustrative policy:

```yaml
suite_id: "DQ_RULE_PROPERTIES"
suite_version: "v2"
quick_ci:
  deterministic_seeds: [20261210, 20261211]
  iterations_per_property: 1000
  timeout_policy: "FAIL_CI_NOT_SKIP"
nightly:
  deterministic_seed_count: 20
  iterations_per_property: 20000
  include_stateful_failures: true
  include_reference_late_corrections: true
release:
  require_all_mandatory_properties: true
  require_sql_invariant_fixtures: true
  require_fixed_regression_counterexamples: true
  require_contract_version_approval: true
```

These iteration counts and seeds are **illustrative only**, not universal thresholds. Tune to time, cost, and risk while tracking **classes covered**, mutation sensitivity, and timeout/flake rates. Running 20,000 iterations generating only one always-valid user profile is less trustworthy than 1,000 well-structured cases.

### 17.4. Testing and Measurement Health KPIs

| KPI | Denominator / Unit | Interpretation |
| --- | --- | --- |
| `property_execution_coverage` | Executed properties with results / expected mandatory properties. | Catches skipped/missing tests. |
| `valid_case_rate` | Precondition-satisfying cases / generated cases. | Reveals excessive generator discards. |
| `edge_class_coverage` | Observed classes/boundaries / defined expected classes. | Reveals missing hard cases. |
| `mutation_kill_rate` | Caught faulty mutants / examined non-equivalent mutants. | Suite sensitivity to code bugs. |
| `counterexample_reproduction_rate` | Reproducible failures / total failures. | Seed/fixture/provenance reliability. |
| `flaky_test_rate` | Runs giving unstable outcomes for same input/version / total repeated runs. | Uncovers clocks, races, shared mutable fixtures. |
| `rule_decision_coverage` | Rule P/F with evidence / expected applicable instances. | Evaluation completeness. |
| `source_arrival_coverage` | Received expected source IDs / expected IDs. | Whether data actually arrived. |
| `verified_false_fail_rate` | Truth-reviewed FPs / truth-reviewed FAIL predictions. | Sampled detector quality. |
| `production_dq_fail_rate` | Proven FAIL records/rule instances / exact expected applicable population. | Live production data health. |

**Never merge** `property_execution_coverage` with `production_dq_fail_rate`. One measures whether software tests ran; the other measures whether live data is broken. Every ratio must cite date, source, tenant, grain, rule version, sampling method, and evidence readiness.

### 17.5. When a Test Flakes

Common causes:

- Using `Instant.now()` inside oracles instead of frozen time.
- Reference APIs returning different snapshots across consecutive calls.
- Parallel database tests sharing schemas or transactions.
- Unseeded random generators or seed logs lacking generator versions.
- Non-deterministic ordering/sorting or floating-point aggregation.
- Race conditions / async consumer outboxes still pending when assertions fire.
- Hardwall timing assertions ("completes within 10 ms") on noisy CI runners.

Never fix flakes with `catch(Exception) { }`, infinite retries, or deleting hard assertions. Freeze clocks/snapshots, isolate fixtures by run ID, apply eventual assertions with sensible deadlines for async code, and fix real race conditions.

### 17.6. Contract Changes vs. Incorrectly Grading History

A `CUSTOMER_REQUIRED` v2 rule expanding from SALE to REFUND changes refund outcomes from N/A→PASS/FAIL. That is **not automatically a regression** if the policy change is approved. The test suite should:

- Keep testing **v1 fixtures** under v1 semantics for v1 data while still supported.
- Test **v2 fixtures** under v2 semantics.
- Review **migration impacts** and affected cohorts with owner approval.
- Never alter expectations right after a build breaks without contractual backing.
- Record rule, canonicalizer, reference, and threshold versions in reports.

### 17.7. Quarantining Test Results and Test Evidence

A failing property can synthesize a source-like record carrying sensitive patterns. Never push full payloads to public chat channels. Store:

```text
test ID, seed, iteration, generator version
minimal counterexample ref with ACL
property preconditions
expected/actual result + reason code
rule/schema/reference versions
query/source snapshot IDs
stack trace for software faults, sanitized
owner, issue/incident ID, rerun link
```

Separate `test failure artifact` from `production quarantine case`. Synthetic inputs must never leak into live datasets or production scorecards.

## 18. Common Mistakes and Incident Runbook When Properties Fail

### 18.1. Anti-Patterns to Avoid

| Anti-Pattern | Why Dangerous | Better Alternative |
| --- | --- | --- |
| "More random cases prove correctness." | Generator may hit happy paths only, with wrong oracles. | Class labels, boundary generators, independent oracles. |
| Filtering invalid cases via `assume`. | High discard rate leaves properties barely tested. | Valid-by-construction generators + explicit invalid mutations. |
| Computing expected using the tested function. | Circular oracle easily passes everything. | Independent reference models, ground truth, or metamorphic relations. |
| Asserting every negative amount FAILs. | False positives on valid refunds/adjustments. | Rules conditional on event type and version. |
| Asserting customer IDs unique in append-only logs. | Confuses valid history versions with duplicates. | Scope uniqueness to current projection and logical grain. |
| Asserting source count = curated count. | Missing and extra keys cancel; quarantine/dedup alter counts. | Expected key-set accounting and reconciliation. |
| Using `COUNT(*)` on raw deliveries for event count. | Broker retries inflate business event counts. | Logical event ID + source namespace + version. |
| Treating U or missing results as PASS. | Shrinks coverage while artificially inflating scores. | Explicit expected inventory tracking P/F/U/N/A/M separately. |
| Assigning N/A when discriminators/references are unknown. | Skips mandatory rules silently. | Applicability TRUE/FALSE/UNKNOWN backed by proof. |
| Using latest reference state for historical events. | Breaks replays and late events on as-of checks. | Snapshot-pinned temporal joins matching business time. |
| Requiring replays to keep identical outcomes forever. | Blocks retroactive truth corrections. | Pin versions; allow audited decision revisions. |
| Using `Double` for exact monetary comparisons. | Precision noise flakes tests or accepts wrong totals. | `NUMERIC/BigDecimal` + explicit rounding policy. |
| Comparing SQL rows by unordered output. | Arbitrary spurious failures. | Compare sets/keys or apply deterministic sorting. |
| Shrinking breaks preconditions. | Minimal example tests a totally different bug. | Domain-aware shrinking that re-checks preconditions. |
| Saving seeds without generator versions. | Fails to reproduce after refactors. | Save seed + shrunk case + snapshots/versions. |
| Treating passing unit tests as clean production data. | Software tests do not measure live traffic. | Production DQ checks, profiling, and manifest monitoring. |
| Validating only received rows without missing partitions. | Absent datasets vanish from denominators. | Independent expected partitions/events manifests. |
| Running tests over shared mutable job state. | Races, flakiness, contaminated fixtures. | Isolated run IDs, transactions, and snapshots. |
| Catching test exceptions and reporting PASS. | Hides severe defects. | Record FAIL/MISSING execution and fail CI per policy. |
| Testing idempotency without post-COMMIT crashes. | Misses double effects after client timeouts. | Failure injection before/after commit and ACK. |
| Evaluating precision/recall on alerted items only. | Completely misses false negatives. | Truth-sample both predicted PASS and FAIL items. |
| Using shared code across "independent" checks. | Correlated bugs escape both sides. | Independent sources/references, differential + truth review. |
| Editing test expectations to turn red builds green. | Turns bugs into unapproved contracts. | Policy review, rule versioning, and formal approval. |

### 18.2. Runbook When a Property Fails

**Step A — Determine whether it is a genuine failure or infrastructure fault.**

1. Verify test ID, seed, iteration, generator version, and actual executed case count.
2. Inspect minimal counterexample, class labels, schema/rule/reference versions.
3. Separate `AssertionError` from timeouts, DB unavailability, or fixture load issues.
4. Replay the **exact input/seed/version/snapshot** in isolation where permitted.
5. If non-reproducible, examine clocks, random state, DB isolation, async consumers, and races.

**Step B — Verify validity of the property and oracle.**

1. Review the effective contract approved by the data owner.
2. Confirm grain: raw delivery, logical event, current entity, partition, or window?
3. Check preconditions: source complete, reference ready, type/version known, exact business time.
4. Confirm the oracle **does not share a bug** with the SUT.
5. Check legitimate exceptions: refunds, zero amounts, holidays, partial payloads, reference updates.
6. If the property is overly broad, fix the **specification before editing the SUT**, logging rationale and regression cases.

**Step C — Shrink counterexample and fix.**

1. Shrink while preserving preconditions and the exact failure mechanism.
2. Pinpoint whether the bug lives in parsing, conditional rules, joins, persistence, retries, or collectors.
3. Add a fixed regression example from the minimal counterexample.
4. Patch implementation via a versioned change; never rewrite rule history blindly.
5. Re-run related examples, properties, SQL invariants, integration, and stateful tests.
6. Inspect other tests expected to flip outcomes to catch unintended side effects.

**Step D — Post-incident audit and closing the loop.**

1. Assess which production data might be affected; never assume a synthetic failure means all production is corrupt.
2. Identify affected source snapshots, partitions, tenants, and rule versions via lineage.
3. If wrong data was published, draft a backfill/re-evaluation plan with quarantine and consumer reconciliation per policy.
4. Measure error/unknown/coverage before and after on the exact cohort without silently shifting denominators.
5. Document RCA, owner, corrective/preventive actions, and observation window.
6. Close only when reproduction tests PASS under the fix, impacted data/consumers are resolved or residual risks approved.

### 18.3. Sample Failure Record

```yaml
property_id: "SALE_CUSTOMER_REQUIRED_NONBLANK"
property_version: "v2"
test_status: "FAILED"
generator:
  version: "gen-sales-v4"
  seed: 20261210
  iteration: 1834
input:
  event_type: "SALE"
  customer_id: "  "
  schema_version: "v1"
expected:
  quality_outcome: "FAIL"
  reason_code: "REQUIRED_CUSTOMER_ID_MISSING_OR_BLANK"
actual:
  quality_outcome: "PASS"
rule_set_version: "orders-dq-v5"
affected_scope: "T1/SALES_A/S1"
evidence_ref: "restricted-counterexample-1834"
owner: "orders-dq-maintainer"
incident_state: "TRIAGE"
```

This record is illustrative, not an output from executing tests in this document. Production requires adding test/infra classification, affected manifests, source checkpoints, fix commits/versions, and recheck stages. Never log raw PII or secrets.

### 18.4. Recording False Positives and False Negatives

If a property fails due to a **faulty test specification**, mark `INVALID_PROPERTY_SPEC` with rationale; never record `PRODUCTION_DATA_FAIL` without ground-truth evidence. If a production rule missed a refund branch, evaluate both FP and FN across business cohorts after fixing. Record owner and approvals; never delete tickets or alter ground truth to make metrics look better.

### 18.5. When Properties PASS Yet the Pipeline Remains Broken

A regression property on customer IDs may PASS after a fix, while:

- The producer still failed to send 50 expected events.
- Registry references are unready, keeping customer-existence rules at U.
- Consumers haven't received the decision revision yet.
- Historical timeliness SLAs were already breached.
- Another batch is still executing an outdated rule version.

Hence release/incident closure demands **manifest coverage, version rollouts, quality gates, and consumer reconciliation**, never merely announcing "10,000 property tests passed."

## 19. Practice Exercises with Answers

### Exercise 1 — Distinguishing Examples from Properties

Given `customerRequired(SALE,"C1")==PASS`, write at least three general properties testable across generated data.

**Answer:** (1) SALE/v1 with usable string customer ID → PASS; (2) SALE/v1 with null/blank ID per policy → FAIL; (3) REFUND/v1 → N/A for the **SALE customer rule**; (4) unknown type/version → U; (5) modifying amount leaves the customer-required outcome unchanged. Keep schema/type applicability explicit; if a non-blank customer ID has invalid format, a separate validity rule is needed.

### Exercise 2 — Finding Missing Preconditions

A property states: "Every record with a negative amount is defective." Fixtures `SALE -100` and `REFUND -100` are generated.

**Answer:** The property is wrong because it omits `event_type` and sign policy. Under the illustrative contract, negative SALE → FAIL, while negative REFUND → amount-domain PASS. An unregistered type → U/unsupported contract rather than automatic amount FAIL.

### Exercise 3 — Idempotence Does Not Prove Identity Preservation

`normalize("A 1")="A1"` and `normalize("A1")="A1"`; normalizing again changes nothing.

**Answer:** A function can satisfy `N(N(x))=N(x)` yet still **collapse two business IDs** that the contract treats as distinct. Add a property testing **semantic identity preservation** across distinct truth-labeled key pairs within the same tenant/namespace, not idempotence alone.

### Exercise 4 — Shrinking a Duplicate Counterexample

Generate 100 events; after retry, the total rises by 1,200. Shrinking isolates two deliveries sharing `event_id=E5` and amount 600.

**Answer:** The minimal counterexample contains one logical event received twice; expected current aggregate=600, actual=1,200 under a double-append bug. Preserve tenant/source/payload hash and idempotency keys; dropping event ID would erase the original bug. Add regression tests both before and after COMMIT.

### Exercise 5 — Matching Counts Still Miss Data

Manifest has IDs E1–E4; curated has E1, E2, E3, EXTRA. Both sides have 4 rows.

**Answer:** The count invariant PASSes, yet `expected_minus_curated={E4}` and `curated_minus_expected={EXTRA}`. Source completeness/lineage failed. Use two-way `EXCEPT` or anti-joins; inspect manifest source snapshots and unexpected-key policies. Never authorize publication from count equality alone.

### Exercise 6 — Raw Delivery Count Differs from Business Event Count

Raw log contains E1, E2, E3, and E3 resent with identical payload hash.

**Answer:** `raw_delivery_count=4`, `distinct_logical_event_count=3`. Repeated deliveries are normal under at-least-once transport, yet current projection must never double-count. If identical event IDs carry differing payloads, apply a source revision/conflict policy instead of silently deleting one copy.

### Exercise 7 — Computing Coverage and Scores with Correct Denominators

100 expected rule instances: P=80, F=10, U=5, verified N/A=3, MISSING=2.

**Answer:** `P+F+U+NA+M=100`; coverage of applicable rules yielding P/F conclusions = `90/97≈92.78%` assuming only 3 N/As are proven; pass share among 90 decided P/F instances = `80/90≈88.89%`; pass share across all 100 expected = 80%. Distinct ratios must never be collapsed into "data quality is 88.89%."

### Exercise 8 — Unknown Conditions Are Not N/A

Customer reference rule applies to SALE; event has `event_type=null`, `customer_id=null`.

**Answer:** `EVENT_TYPE_REQUIRED` may FAIL per contract; `SALE_CUSTOMER_REQUIRED` = U because applicability cannot be resolved. `NOT_APPLICABLE` applies only once the record is proven to be REFUND or another recognized out-of-scope type.

### Exercise 9 — Missing Reference Lookup with Insufficient Watermark

Event occurs at 10:00 while reference coverage only reaches 09:55; lookup finds no customer.

**Answer:** `CUSTOMER_REFERENCE_EXISTS=INSUFFICIENT_DATA`. Reporting FAIL purely from an empty JOIN would be a false positive; check source/key-range/temporal readiness first. Once snapshots finalize through 10:00 and closed-world completeness holds, missing keys can FAIL.

### Exercise 10 — Unchanged Outcome When Unrelated Fields Change

Keep SALE/v1 and customer ID C1; change amount from 100,000 to 200,000.

**Answer:** The customer-required rule must keep **identical outcome and reason class**; amount rules evaluate independently. If customer-required flips, either implementation wrongly depends on amount or fixtures accidentally altered something else. This tests metamorphic non-interference.

### Exercise 11 — AVG Property Across Partition Splits

Partition A holds `1,3`; partition B holds `10`. Compute averages of A and B, then average the two averages.

**Answer:** A average=2, B average=10; average-of-averages=(2+10)/2=6 is the **wrong** overall average. True overall average=(1+3+10)/3=14/3≈4.67. Weighted formula `(2×2+1×10)/(2+1)=14/3`. Generate unequal partition sizes so tests catch this defect.

### Exercise 12 — Rounding in Currency Conversion

Summing separately rounded line amounts differs from rounding the document total once. A test asserts both match and FAILs.

**Answer:** The test spec itself may be wrong. Enforce the exact **rounding level approved by business contract**, currency scale, and rate type/date/version. Compare SUT against an independent oracle using that same formula rather than widening tolerances arbitrarily to make tests pass.

### Exercise 13 — Passing Unit Tests While Source Fails to Arrive

A pipeline passes 10,000 property tests, yet the manifest expects 5 partitions and only 4 were ingested.

**Answer:** Unit/property suites prove code behavior on fixtures, whereas **source arrival completeness failed**. Add properties/invariants reconciling expected partitions, watermarks/manifests, and release gates; if a finalized source misses a partition then completeness FAILs, otherwise mark related measures U. Do not auto-publish.

### Exercise 14 — Replay After Commit Before ACK

Publisher COMMITs active pointer `P→G2` and outbox event E2. Client times out missing the ACK and retries.

**Answer:** Check active pointer/outbox ledger and return `ALREADY_PUBLISHED` for the same generation/decision without creating a new publish_seq or re-applying external side effects. Tests must inject crashes **after COMMIT**; crashing only before commit misses this bug.

### Exercise 15 — Decision Revision After Retroactive Reference Correction

A 10:00 event PASSed under R10; the owner corrects the reference effective 09:30, turning it FAIL under R11. An old test asserts `same event ID => same result forever`.

**Answer:** The old test had a faulty precondition: outcomes are deterministic **for a fixed snapshot**, not across changing snapshots. Store R10 PASS and R11 FAIL as distinct decision versions, with consumer version guards preventing older versions from overwriting newer ones. If truth remains uncertain, use U/review per policy.

### Exercise 16 — False Positives and False Negatives

Truth review yields TP=36, FP=9, FN=4, TN=51; U cases are tracked separately.

**Answer:**

```text
precision = 36/(36+9) = 80%
recall = 36/(36+4) = 90%
FPR = 9/(9+51) = 15%
FNR = 4/(4+36) = 10%
```

Never use these 100 reviewed items to estimate production error prevalence if sampling intentionally oversampled alerts. Reliability assessment also requires checking label quality, sampling bias, and U coverage.

### Exercise 17 — Distinguishing Test Metrics from Production Scores

Team reports `property_execution_coverage=100%` and `production_dq_pass_share=100%` over evaluable records. Source manifest is unready and 30% of events remain missing.

**Answer:** The first number simply reflects 100% test execution, **saying nothing about source completeness**; pass share over a subset does not prove whole-dataset quality. Report low source arrival U/coverage, expected event counts, and rule-instance denominators, and keep monitoring. Never turn U into N/A to boost scores.

### Exercise 18 — Test Plan for a DATA_QUALITY System

You must test a pipeline ingesting orders, references, and batch/stream inputs with retries and SLAs. Propose properties, input generation, oracles, runtime checks, metrics, and release criteria.

**Answer Plan:**

1. **Contract:** define grain, subtypes, schema/rule versions, business time, source/reference completeness, and ownership.
2. **Generators:** valid-by-construction SALE/REFUND; mutations for null/blank/0/negative, bad types, Unicode, key collisions, late events, reference overlaps/gaps, duplicate/out-of-order deliveries.
3. **Pure rules:** PBT on required customer and amount domain across P/F/U/N/A with reasons/evidence; test non-interference, determinism, and normalization idempotency.
4. **Relational invariants:** expected vs. curated set equality, duplicate logical keys, amount reconciliation, no cross-tenant leakage, expected source partitions.
5. **Temporal checks:** event-time as-of lookups, unready watermark→U, inclusive/exclusive interval bounds, R10→R11 corrections with versioned decisions.
6. **Stateful checks:** pre/post-commit crashes, retries, inbox deduplication, stale fencing tokens, CAS publish, consumer checkpoint/replay.
7. **Oracles:** independent truth/reference snapshots, reference models, reviewed exceptions, and precondition-bounded metamorphic relations; never generate expectations via SUT.
8. **Shrinking:** retain stable IDs, temporal/version preconditions, log seed/generator version and minimal counterexample ref; promote to fixed regression tests.
9. **CI gates:** mandatory properties, SQL invariants, integration, and failure injection must run and PASS; missing/timeout never turns PASS, and waivers require approval.
10. **Production monitoring:** expected source/measurement/consumer coverage, verified P/F/U/N/A/M, FP/FN, SLA/drift/rollback, with versioned audit trails.
11. **Repair scope:** upon finding a bug, trace affected partitions/tenants/source versions, rebuild, and reconcile rather than fixing only tests.
12. **Closure:** reproduction tests PASS on fix; affected data is remediated or risk-accepted; consumers/derived tables reconcile per policy.

**Practical Conclusion:** Property-based testing cannot substitute for verifying data against real-world evidence; rather, it proves **rule and pipeline behavior remains stable across broad input domains with clear preconditions**. Combined with data invariants, manifests, and monitoring, it eliminates common "green test yet broken data" failures.

## 20. Implementation Checklist and Takeaways

### 20.1. Before Writing Properties

- [ ] Define **business contract, grain, source/tenant/type, rule/schema/reference versions**, and evaluation timestamp.
- [ ] Document preconditions and scope: **raw delivery, logical event, current state, partition, or consumer**.
- [ ] Separate strict invariants (within scope) from business thresholds and anomaly detector hypotheses.
- [ ] Establish an independent oracle, reference model, or justified metamorphic relation.
- [ ] Cover real business exceptions: refunds, zeros, holidays, historical versions, missing sources/references.
- [ ] Lock exact numeric types, units, currency, rounding/tolerance, and timezone/calendar rules.
- [ ] Specify PASS/FAIL/U/N/A; isolate execution `MISSING_RESULT`/timeouts/parse failures.
- [ ] Build generators covering **valid-by-construction, invalid mutations, boundaries, and known/unknown types**.
- [ ] Track class coverage and discard counts, not total iterations alone.
- [ ] Test ID/Unicode normalization for semantic identity preservation, not only idempotency.

### 20.2. Running Code and SQL

- [ ] Equip test harnesses with deterministic seeds, generator versions, minimal counterexamples, and fixed regression fixtures.
- [ ] Ensure shrinkers preserve preconditions, stable keys, and identical root causes.
- [ ] Check two-way **set differences** in SQL; never trust `COUNT(*)` equality alone.
- [ ] Separate duplicate deliveries from multiple legitimate events or source revisions.
- [ ] Validate expected source/partition manifests independently of arrived records.
- [ ] Enforce uniqueness at the **right logical grain**; do not impose current-state constraints on event history.
- [ ] For reference-dependent rules, pin snapshots/readiness and test valid-time plus bitemporal corrections.
- [ ] When comparing totals/AVGs, use proper weights, null semantics, and rounding policies.
- [ ] Account for all expected rule instances, never ignoring missing or timed-out evaluations.
- [ ] Persist rule reasons/evidence, source snapshots, input versions, and `evaluated_at`; never just a boolean.
- [ ] Avoid comparing unordered SQL outputs or relying on implicit system clocks.
- [ ] Test anti-joins, cross-tenant isolation, conditional applicability, and N/A proofs.

### 20.3. Integrating CI, Stateful Pipelines, and Operations

- [ ] Combine unit examples, PBT, mutation tests, SQL invariants, integration, and stateful failure injection.
- [ ] Test crashes **before and after commit**, missing ACKs, duplicate/out-of-order deliveries, and stale worker leases.
- [ ] Verify replaying identical events never doubles effects and applied consumer decision versions never regress.
- [ ] Enforce contract-compliant atomic snapshot/partition publishing; staging failing gates never leaks to active consumers.
- [ ] Ensure rule-version updates and reference corrections emit versioned decision revisions with lineage rather than erasing history.
- [ ] Execution `MISSING`/timeout tests **never** report PASS or auto-convert to N/A.
- [ ] Require owner/evidence/expiry for waivers while retaining raw rule outcomes.
- [ ] Measure FP/FN/coverage in shadow/canary runs over truth-sampled data with sampling metadata.
- [ ] Power production DQ monitors with expected source/rule/consumer denominators, keeping green software tests distinct from data quality.
- [ ] Maintain runbooks for quarantine, backfill, replay, and downstream reconciliation when bugs reach published data.
- [ ] Prevent counterexample logs from leaking PII/secrets; enforce ACLs, retention, and provenance on saved fixtures.
- [ ] Close incidents only once verified fixes pass, impacted data is handled, and SLAs/consumer reconciliations hold with evidence.

### 20.4. Five Key Takeaways

1. **A property is only as strong as its preconditions and oracle.** An assertion running a million times can still be wrong if it ignores subtypes, grain, source readiness, or policy versions.
2. **Invariants must name the data grain.** A current entity may be unique while its event history holds multiple valid events/versions; raw deliveries can repeat while current state stays accurate.
3. **Metamorphic tests catch bugs when absolute expected outputs are unavailable**, via permutation, partition splitting, non-interference, idempotency, and replay — provided business, temporal, and version semantics are respected.
4. **PASS/FAIL/U/N/A/MISSING and independent denominators prevent "false green tests."** Never turn absent sources, rule timeouts, or pending references into PASS or N/A.
5. **Testing rules is part of DATA_QUALITY, not a substitute for measuring real data.** Combine Java 17, PostgreSQL, profiling, expected manifests, truth sources, monitoring, quarantine, and pipeline controls to evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness** with reproducible evidence.