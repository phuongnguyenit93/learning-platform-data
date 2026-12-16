# Testing Transformations Through Input–Output Relationships

**Chapter:** Quality Testing  
**Module:** `DATA_QUALITY`  
**Language:** English

A pipeline ingests 8 physical records from a payment source, drops one resent delivery, selects the latest revision, routes two invalid records to quarantine, and writes four valid events to a serving table. Every SQL statement runs cleanly, the output table contains data, and no `NULL` values remain in required columns. **Yet that still does not prove the transformation is correct.** A `JOIN` might have duplicated a payment; a `DISTINCT` might have erased a valid event; a normalizer might have altered amounts; or defective records might have vanished without quarantine evidence.

To test transformation quality, we must specify the **correct relationship between inputs, transformation steps, and outputs**. Some relationships pin down the exact result; others state invariant properties that must always hold even without knowing every expected row upfront.

For instance, shuffling the order of input rows while keeping event IDs, revisions, source snapshots, and policy unchanged means the output business event set **must not change** for transformations with order-independent semantics. Adding an exact retry copy of a receipt **must not add an extra payment** in business outcomes. Splitting inputs into two partitions, processing them independently, and merging via the exact same deterministic rule must yield results equivalent to processing the whole batch — **only if** the transformation genuinely supports that partitioning property.

This lesson explains how to design, execute, and interpret tests for **filtering, mapping, normalization, joins, aggregation, deduplication, latest-revision selection, and invalid-record classification**. The material connects all six dimensions of `DATA_QUALITY` — **completeness, validity, accuracy, consistency, uniqueness, and timeliness** — alongside **PostgreSQL and Java 17+** examples, reconciliation evidence, violation handling, and pipeline monitoring.

## Learning Objectives

After completing this lesson, you will be able to:

1. Express input–output relationships at the exact **grain, business key, snapshot, tenant/source, and point in time**.
2. Distinguish **exact test oracles**, **property/invariant tests**, **metamorphic tests**, **reconciliation**, and **differential tests**.
3. Design invariants covering **keysets, multisets/bags, row counts, monetary totals, currencies, defect rates, decision states, and idempotence**.
4. Avoid confusing **receipt counts**, **event version counts**, **business event counts**, **operation counts**, and **joined table row counts**.
5. Define input transformations such as **reordering, adding resent copies, splitting batches, and equivalent representation swaps** and predict required output relations.
6. Write SQL checking **missing/extra keys, duplicate outputs, per-key mismatches, aggregate control totals, and quarantine coverage**.
7. Write Java 17+ tests verifying relations over fixtures, especially when transformations are pure functions or run against immutable snapshots.
8. Identify scenarios where invariance **must not** be assumed (top-N, first-write-wins, time windows, approximate aggregations, nondeterministic UDFs, external side effects).
9. Design handling for `PASS/FAIL/UNKNOWN/CHECK_ERROR`, evidence, and release gates when input snapshots or expected sets are incomplete.
10. Integrate testing into CI, batch reconciliation, stream monitoring, and auditable rollback/backfill workflows.

## 1. What Is an Input–Output Relationship?

### 1.1. Don't Just Ask "Does Output Match the Schema?"

Let:

- \(I\): **input snapshot** containing source records within a locked scope.
- \(T\): a **versioned** transformation or pipeline together with fixed configuration, rules, and reference data.
- \(O=T(I)\): the observed result set after transformation.
- \(Q\): the set of rejected/quarantined records with reason codes and evidence.
- \(C\): relational context: tenant, source, business period, grain, watermark, valid time, policy, and permissions.

A test can assert:

\[
R(I,O,Q,C)=\mathrm{TRUE}.
\]

The relation \(R\) need not be "there are exact 1,000 output rows." It may state:

> For every eligible logical payment ID in the input snapshot, output contains **exactly one** row with matching identity, exact selected revision, and matching amount/currency; ineligible IDs appear in quarantine with the exact reason code; no out-of-scope IDs exist.

Under this formulation, **both primary output and quarantine are outputs of the transformation**. Checking `COUNT(*)` solely on the main table misses defective records being **silently dropped** or mistakenly promoted into accepted output.

### 1.2. A Relationship Can Be an Invariant or a Metamorphic Relation

**Transformation invariant:**

\[
\forall e\in E_{\mathrm{eligible}}:
\quad \operatorname{count}_{O}(\operatorname{key}(e))=1.
\]

**Metamorphic relation:** construct a new input \(M_I(I)\) and compare the new output against the old output via relation \(M_O\):

\[
T(M_I(I)) \sim M_O(T(I)).
\]

For example, adding an exact duplicate receipt:

\[
T(I\uplus\{\text{exact retry of }e\})_{\mathrm{business}}
\equiv T(I)_{\mathrm{business}},
\]

where \(\uplus\) denotes **multiset union**, not set union; adding a receipt increases physical occurrences while leaving the business projection unchanged.

**Crucial point:** these relations hold only when preconditions hold. If `first-arrival-wins` is required and the business contract genuinely assigns meaning to arrival order, shuffling input order is **not** an output-preserving transformation. If a new correction revision event is appended, that is **not an exact retry**, so valid outputs may legitimately change.

### 1.3. Strong vs. Weak Relationships

| Relationship | Strength of Proof | Example |
| --- | --- | --- |
| **Exact output equality** | Compares every field/row at defined grain. | Source and curated share identical amount/currency per payment ID. |
| **Keyset equality** | Proves identical logical ID sets, without checking values yet. | No missing or extra event IDs. |
| **Multiset equality** | Preserves **multiplicity** of every item. | Does not accidentally drop meaningful duplicates. |
| **Count conservation** | Compares total row/key counts; weaker than keyset. | Expected=observed=1,000. |
| **Aggregate conservation** | Compares sums by currency/tenant/day. | Post-transform VND total equals source VND total. |
| **Order/partition invariance** | Input represented differently while preserving semantics. | Shuffling receipts does not alter golden output. |
| **Idempotence** | Applying normalization or replay repeatedly yields same result. | `normalize(normalize(x))=normalize(x)`. |
| **Monotonicity** | Certain outputs only grow as inputs grow per contract. | Append-only distinct-key set; invalid for CDC retractions. |
| **Bounded/differential tolerance** | Output delta stays within approved bounds. | Approximations, floating-point/approximate algorithms. |

A check `COUNT(input)=COUNT(output)` **does not apply universally**. `FILTER` rightly reduces row counts; `UNNEST` rightly increases them; `GROUP BY` rightly shrinks them; `JOIN` rightly multiplies rows per relationship cardinality. Formulate an **expected equality/relation tailored to that specific transformation**.

## 2. Defining Comparison Scope Before Writing Assertions

### 2.1. Grain and Business Identity

| Layer | Example | Commonly Mistaken For |
| --- | --- | --- |
| **Physical receipt** | Broker `topic/partition/offset` or file row ID. | One business event; retries create extra receipts. |
| **Source event version** | `(tenant,source,event_id,revision)`. | One current event; multiple revisions exist. |
| **Current logical event** | `(tenant,source,event_id)` with winning revision. | One financial operation; multiple events can share an operation. |
| **Business operation** | `(tenant,operation_type,operation_id)`. | One receipt or one source event ID. |
| **Curated row** | One row per destination contract. | Exact raw source record count. |
| **Quarantine case** | Event version/scope/policy with evidence. | Retry attempts or checker failures count. |

In receipt deduplication, `8 receipts → 6 current logical events` can be valid. In an order–items `JOIN`, `1 order → 5 line rows` can be valid. What must be verified is not "8=6" or "1=5", but **correct business mapping**.

### 2.2. Pinning All Result-Affecting Versions

A test run should record:

~~~text
test_case_id
tenant_id / source_system / business_date
input_snapshot_id / source_manifest_id
transformation_code_version / config_version
rule_policy_version / schema_version
reference_snapshot_id / canonicalization_version
event_time_window / processing_as_of / watermark
expected_grain / observed_grain / identity_namespace
test_oracle_version / expected_mapping_version
dataset_fingerprint / test_run_id / evidence_ref
~~~

If the input snapshot shifts mid-test or a reference table updates between two queries, a mismatch may reflect comparing **two different points in time** rather than a transformation bug.

### 2.3. Set, Bag, and Ordering

SQL operates by default on **multisets (*bags*)**, not sets:

~~~text
Input:  A, A, B
Output: A, B
~~~

Three distinct comparison modes:

- **COUNT equality:** 3 ≠ 2 → detects row loss without explaining why.
- **Set equality:** {A,B} = {A,B} → PASS, **missing** that A's multiplicity shrank.
- **Bag equality:** A appears 2 vs. 1 times → FAIL.

For receipt deduplication, shrinking bag multiplicity is **correct**. For event history preserving two independent actions with identical payloads, collapsing A into one row is **wrong**. Tests must explicitly state whether **shrinking multiplicity is allowed**.

SQL row ordering has **no guarantee** without `ORDER BY`. Do not snapshot-test unsorted `SELECT` output ordering and call it a transformation bug. Conversely, systems that genuinely require ordering by source sequence need an explicit **ordering contract** and dedicated tests.

## 3. Running Example Dataset: Payment Events and Replay

Consider a payment period with 8 receipts from source `PAYMENT_GATEWAY_A`, tenant `A`. It includes one exact retry, one correction revision event, and two ineligible events.

| Receipt | Event ID | Revision | Operation | Amount (minor units) | Currency | Meaning |
| --- | --- | ---: | --- | ---: | --- | --- |
| r1 | E100 | 1 | CAPTURE / OP100 | 10,000 | VND | Valid. |
| r2 | E100 | 1 | CAPTURE / OP100 | 10,000 | VND | **Exact retry** of r1. |
| r3 | E101 | 1 | REFUND / OP101 | −2,000 | VND | Valid; amount is **signed**. |
| r4 | E102 | 1 | CAPTURE / OP102 | 5,000 | VND | Valid. |
| r5 | E103 | 1 | CAPTURE / OP103 | 0 | VND | **Invalid** per contract capture > 0. |
| r6 | E104 | 1 | CAPTURE / OP104 | 7,000 | USD | Old revision. |
| r7 | E104 | 2 | CAPTURE / OP104 | 7,200 | USD | **Correction revision 2** confirmed by source. |
| r8 | E105 | 1 | CAPTURE / OP105 | 3,000 | NULL | Missing currency, must quarantine. |

**Illustrative contract assumptions:**

- Input and output carry `tenant= A`, `source=PAYMENT_GATEWAY_A`, same business date and finalized source snapshot.
- A current logical event has key `(tenant,source,event_id)`; source revision is an **authoritative monotonically increasing sequence**. Never default to `MAX(ingested_at)` as the winning revision.
- Exact retry carries **identical key, revision, and canonical payload fingerprint**; it must never multiply business effects.
- Source revision 2 of E104 **replaces the current representation** of revision 1 while keeping both in history.
- CAPTURE requires amount > 0; REFUND uses signed negative amount; currency must belong to the approved set.
- Every current event is either **accepted** or receives a `QUARANTINE/REJECT` decision with evidence; never silently dropped.
- Serving output consists of **current accepted events**, not all source receipts.

### 3.1. Exact Expected Outcomes

| Logical event | Status | Current revision | Amount minor | Currency |
| --- | --- | ---: | ---: | --- |
| E100 | ACCEPT | 1 | 10,000 | VND |
| E101 | ACCEPT | 1 | −2,000 | VND |
| E102 | ACCEPT | 1 | 5,000 | VND |
| E103 | QUARANTINE | 1 | 0 | VND |
| E104 | ACCEPT | 2 | 7,200 | USD |
| E105 | QUARANTINE | 1 | 3,000 | NULL |

Thus:

<escape>-</escape> `physical_receipts = 8`; `distinct_current_events = 6`; `accepted_events = 4`; `quarantined_events = 2`.

<escape>-</escape> Total **accepted VND** is `10,000 − 2,000 + 5,000 = 13,000 minor units`.

<escape>-</escape> Total **accepted USD** is `7,200 minor units`.

<escape>-</escape> Do not sum VND and USD into a single grand total; multi-currency reports must convert using approved FX rates and snapshot/version.

<escape>-</escape> E104 revision 1 must not be summed alongside revision 2 in current totals; r2 must not increase payment counts.

**Comparing totals alone is still weak:** one payment can be off by +100 and another by −100 while total stays unchanged. Assert **per-key amount/currency**, keyset, and uniqueness.

### 3.2. Outcomes After Replay

Re-sending r1 and r3 **with unchanged payload/revision** adds two physical receipts while current accepted output **stays four records**, VND total stays 13,000, and USD stays 7,200. Retry counters may increment; accepted logical event counts and financial side effects must not grow.

If source emits E104 revision 3 with amount 7,500 USD, that is a **correction**, **not an exact retry**; current output is expected to become 7,500 USD after checking policy and source authority. The metamorphic relation "appending duplicates leaves output unchanged" **does not apply** to a new revision.

## 4. From Input–Output Mappings to Oracle-Backed Test Suites

### 4.1. Exact Oracle and Independent Evidence

For the small fixture above, we know the exact outcome of every event and can compare field by field. This is an **example-based test**:

~~~text
Input snapshot S1
  -> transformation code T/v1
  -> output accepted table O1
  -> quarantine table Q1

Fixture expected O*:
  E100, E101, E102, E104 (rev2)

Fixture expected Q*:
  E103 INVALID_CAPTURE_AMOUNT
  E105 MISSING_CURRENCY
~~~

The oracle must be built **independently** of the implementation under test. Calling **the same buggy function** to populate both expected and actual lets tests PASS despite broken logic. Expected sources can include approved business rule specs, authoritative ledgers, hand-curated golden fixtures, or independently verified reference implementations.

### 4.2. Property Tests When Listing Every Output Is Impractical

A pipeline processing millions of records cannot easily store row-by-row golden outputs. Still, you can verify:

- No output key falls outside the input eligible set.
- Every eligible current event ID appears exactly once.
- A lower source revision never overwrites a higher revision when contracts specify monotonic revisions.
- For non-converted currencies, amount minor is **conserved per accepted key**.
- Invalid events carry evidence with the exact reason class.
- Outcomes remain unchanged when input is **shuffled** if the contract is arrival-order independent.
- Outcomes remain unchanged when exact retries are added.
- Data products publish only after mandatory checks complete.

**These properties do not catch every bug.** A transformation dropping all events and synthesizing valid-looking IDs with fake amounts can slip past count/keyset checks unless per-key value checks run.

### 4.3. Metamorphic Relations When Full Oracles Are Hard to Build

Metamorphic testing constructs a new input from an existing one, knowing the expected **relation** between both outputs without needing the complete ground truth:

~~~text
I0 -> T -> O0
 |
 +--> M(I0) -> T -> O1
                  |
                  +--> compare R(O0,O1)
~~~

For example, injecting **exact retry r1** into I0:

- Expected business projection output: **equal to O0**, after canonical sorting.
- Expected transport/receipt ledger: **+1 physical receipt** if retries allocate new receipt IDs.
- Expected audit: retry attempt may increment; logical invalid/accepted event counts stay unchanged.

This relation is **per output view**, not `every table is bitwise identical`.

## 5. Fundamental Relationships for Data Transformations

### 5.1. Keyset Coverage Without Unexpected Keys

Given eligible input current keys \(E\) and output keys \(O\):

\[
\operatorname{Missing}=E\setminus O,
\qquad
\operatorname{Extra}=O\setminus E.
\]

For an expected 1:1 mapping:

\[
E=O
\iff |E\setminus O|=0 \land |O\setminus E|=0,
\]

**plus output uniqueness by key**. Set comparison alone misses duplicate rows; verify `COUNT(*)` against `COUNT(DISTINCT business_key)` or a uniqueness constraint separately.

If output holds `E100, E101, E102, X999` while expected is `E100, E101, E102, E104`, both have **4 keys** yet:

~~~text
missing = {E104}
extra   = {X999}
matched = {E100,E101,E102}
keyset_coverage = 3/4 = 75%
~~~

Count equality **does not prove keyset equality**.

### 5.2. Multiplicity Relationships in 1:N or N:1

Expanding an order into lines:

\[
\sum_{o\in I}\operatorname{lineCount}(o)
= \#\operatorname{validOutputLineRows}
\]

**provided** every valid line emits one row, with no deduplication/quarantine and no extra rows. When invalid lines are quarantined:

\[
\sum_{o\in I}\operatorname{lineCount}(o)
=\#\mathrm{acceptedLines}+\#\mathrm{quarantinedLines}
\]

at the exact same grain when accepted/quarantined sets are **disjoint** and full source snapshots are complete; duplicate/truncated lines require additional ID checks.

Aggregating events by day:

\[
\operatorname{SUM}_{o\in O}\mathrm{dailyAmount}(o)
=\operatorname{SUM}_{e\in I_{\mathrm{eligible}}}\mathrm{amount}(e).
\]

This relation must **partition by tenant, currency, and business period**, clearly specifying decimals, rounding, refunds, source revisions, and conversions. When aggregate outputs span multiple days/currencies, verify all expected groups rather than comparing one table-wide sum.

### 5.3. Per-Key Value Conservation

For a transformation normalizing field names without recomputing amounts:

\[
\forall k\in E:
\quad \mathrm{out.amountMinor}(k)
=\mathrm{currentSource.amountMinor}(k).
\]

Together with:

\[
\mathrm{out.currency}(k)
=\mathrm{source.currency}(k).
\]

Matching total money **never substitutes** for these two checks. For example:

~~~text
source: E100=10000 VND, E102=5000 VND
output: E100= 9900 VND, E102=5100 VND
sum source=15000, sum output=15000
per-key accuracy FAILs on both IDs
~~~

### 5.4. Filtering Rules: Primary Output Must Equal the Predicted Subset

A valid filter `status='PAID'` satisfies:

\[
O = \{x\in I\mid \operatorname{paid}(x)\},
\]

in **bag semantics** if each input item is a meaningful occurrence. When duplicates exist, evaluate at the right grain.

**Must test both directions:**

- **Completeness:** no qualifying record is dropped.
- **Validity:** no disqualified record slips through.

Asserting only `∀o∈O: status=PAID` PASSes on an empty output. Asserting only `COUNT(O)≤COUNT(I)` likewise fails to catch a filter dropping everything.

### 5.5. Join Relationships

Joining `orders` to `customers` on `(tenant,customer_id)` expects **many-to-one**.

If every order has a required customer in the snapshot, expect:

\[
\#\mathrm{joinedOrders}=\#\mathrm{orders}
\]

with each order key appearing no more than once, **assuming the customer dimension is truly unique** on join key/as-of. If a customer has two versions and the join omits valid-time predicates, one order fans out into two rows. If an inner join encounters a missing parent, the order vanishes.

With optional customers, `LEFT JOIN` preserves the order when the parent is missing, yet **does not validate the relationship**; track `orphan_count` or `unmatched_customer_count` against policy.

### 5.6. Separating Valid Loss from Defective Records

When a transformation partitions into accepted/quarantine/reject:

\[
E_{\mathrm{current}}
= A \,\dot\cup\, Q \,\dot\cup\, J,
\]

where \(\dot\cup\) denotes **disjoint union**, provided policy mandates one terminal decision per logical event on a finalized snapshot. With `PENDING/CHECK_ERROR`, add \(H\) (hold) and **do not treat all records as terminal**:

\[
E_{\mathrm{observed}}
= A\dot\cup Q\dot\cup J\dot\cup H
\]

enforcing `decision coverage`; if one event fails multiple rules yet gets **one final decision**, never count the same event in multiple buckets merely because multiple rules fired.

## 6. Metamorphic Relations Table for Data Pipelines

| Input Transformation \(M_I\) | Expected Output Relation | Preconditions for Validity |
| --- | --- | --- |
| **Permutation**: reorder receipts. | Equal business projections **by set/keys**, not row order. | Transformation is arrival-order independent with deterministic sort/tie-breaking. |
| **Exact retry insertion**: append duplicate with identical event ID/revision/fingerprint. | Curated logical events, amounts, side effects unchanged. | Broker retry carries no new business semantics. |
| **Partition split**: split I into I1, I2. | Merged result equals T(I). | Processing is partition-safe with global key/revision state or proper merge step. |
| **Partition recombination**: shift batch chunk boundaries. | Logically equivalent output snapshot. | No chunk-dependent business rule; stable windows. |
| **Normalization idempotence**: apply normalize twice. | `N(N(x))=N(x)`. | Deterministic canonicalizer that does not drift per pass. |
| **Equivalent representation**: change JSON whitespace/key order. | Canonical business payload unchanged. | Parser/schema semantics accept it; no duplicate keys. |
| **Null substitution**: turn missing field into explicit null. | **Not** invariant by default. | Only when policy explicitly equates both states. |
| **Append unrelated valid event** on another source. | Unrelated tenant/source projection unchanged. | No global caps, top-N, or shared rate limits affecting it. |
| **Append valid event to same group**. | Aggregate count +1 and sum +amount. | Append-only, no window revision/retraction. |
| **Append correction revision**. | Current row updates per revision policy; history grows. | Authoritative source revision, no conflict. |
| **Exact same batch rerun**. | Zero extra logical rows or side effects. | Idempotent sinks and stable business keys. |
| **Reference table reordering**. | Join outcomes unchanged. | Reference identity/as-of unchanged; no unordered `LIMIT 1`. |
| **Currency denomination change** via valid conversion. | Converted value equivalent within tolerance. | Pinned FX rate snapshot, rounding, and currency. |
| **Add invalid record**. | Existing accepted output unchanged; quarantine grows by one logical case. | Within resource limits; no global quarantine gate side effect. |
| **Remove invalid record**. | Quarantine drops accordingly; accepted unchanged. | Independent quarantine policy and no aggregate threshold side effect. |
| **Shuffle streaming events**. | **Not always invariant**. | Event-time/watermarks and tie/revision semantics must be checked. |
| **Shift row timestamps**. | **Not always invariant**. | Timestamps drive windows, SLAs, or revisions. |
| **Scale all numeric values**. | **Not always linear**. | Caps, rounding, thresholds, and integer overflows break linearity. |
| **Duplicate a single dimension row**. | **Do not expect output unchanged** without uniqueness. | *Negative test* meant to catch fanout, not legitimize duplicates. |

**Good test design always states preconditions**: what is **deliberately varied** and what **must remain fixed**. Never impose `shuffle invariance` on a pipeline implementing "first-arrival-wins" without revisiting the contract.

### 6.1. One-Way Equivalence Transformations

Canonical input example:

~~~json
{"event_id":"E100","currency":"VND","amount_minor":10000}
~~~

Reformatted input:

~~~json
{ "amount_minor" : 10000, "currency" : "VND", "event_id" : "E100" }
~~~

Raw SHA-256 and wire byte counts differ, yet if the parser preserves identical semantics:

~~~text
business_id          = same
canonical_amount     = same
canonical_currency   = same
raw_sha256           = may differ
wire_bytes           = may differ
canonical_fingerprint= same (under same version)
~~~

**Do not demand identical raw metadata**. Apply the metamorphic relation to the **business projection** when the source contract treats JSON key order and whitespace as insignificant.

### 6.2. Separating Row Outputs from Side Effects

A rerun can emit identical data rows yet send an email twice. Therefore idempotence requires two conditions:

\[
\mathrm{BusinessOutput}(T(T_{\mathrm{replay}}(I)))
\equiv\mathrm{BusinessOutput}(T(I)),
\]

and:

\[
\Delta\#\mathrm{externalBusinessEffects}=0
\]

for handled exact replays. If a downstream provider times out after executing a payment, observing only a timeout error cannot prove `0 effects`; reconcile against the provider/operation ledger using the stable business operation key.

## 7. Conditions Where Invariants Commonly Break

### 7.1. Nondeterministic Winner Selection

~~~sql
-- Counterexample: picks an arbitrary row by timestamp
-- without a tie-breaker when two records share identical timestamp.
SELECT DISTINCT ON (tenant_id, source_system, event_id)
    *
FROM source_events
ORDER BY
    tenant_id, source_system, event_id,
    ingested_at DESC;
~~~

If two distinct payloads arrive with equal `ingested_at`, results vary with physical layout or parallel plans. Adding `ORDER BY` on a random tie-breaker still fails to resolve a **business conflict**. Check authoritative source revisions, ties/conflicts, and precedence rules with audit logs rather than silently taking `MAX(ingested_at)`.

### 7.2. Top-N, LIMIT, Ranking, and Sampling

An `ORDER BY score DESC LIMIT 100` query is **not monotonic**: appending a high-scoring item can evict another from the top 100. Hence `append event ⇒ all old outputs remain` is **false** for top-N.

Random sampling, Approximate Distinct, Bloom filters, or ML inference need not return bitwise-identical outputs across runs with differing seeds, parallelism, or model versions. Tests need **pinned seeds/versions**, statistical tolerances, and confidence bounds rather than naive exact equality.

### 7.3. CDC, Deletions, and Corrections

With Change Data Capture, adding a tombstone/delete event shrinks current output. The metamorphic rule "adding inputs never shrinks outputs" applies solely to **append-only monotone projections**, not **current state**.

For example:

~~~text
E104 revision1 amount 7000 USD
E104 revision2 amount 7200 USD
current output: 7200 USD only
historical event versions: both preserved
~~~

Appending correction revision 2 alters the **current total** while never multiplying current event IDs. Both properties must be checked separately.

### 7.4. Watermarks, Late Events, and Event-Time Windows

Transformations altering arrival order, partition scheduling, or event times can shift **window closing boundaries** and late-event routing. Require eventual-equivalent results only when:

- Window semantics and allowed lateness are locked.
- Input/source completeness has verified evidence.
- The snapshot **as-of** is frozen after all valid events arrive.
- Late corrections/retractions follow an explicit restatement path.

Never use a fresh snapshot's output to claim an **old deadline's SLA** was met. Backfills fix current completeness without retroactively fixing timeliness.

### 7.5. External References and Permissions

Joining with `customer_current` shifts outputs if reference snapshots change between test runs. Omitting tenant join keys produces cross-tenant false matches. An erasure/suppression request taking effect between runs **legitimately alters output per compliance**, rather than signaling a test bug.

Always pin **reference versions, consent/suppression as-of timestamps, and source snapshots**, or explicitly account for governance-driven changes.

## 8. Combining Oracle Types

| Oracle Type | Input | Expectation | Value | Risk |
| --- | --- | --- | --- | --- |
| **Golden fixture** | Small business-verified dataset. | Exact row/field match. | Catches clear logic bugs. | Doesn't reflect full production scale. |
| **Reference implementation** | Same input through two independent paths. | Equivalent business projections. | Catches rewrite regressions. | Both implementations can misread spec identically. |
| **Invariant/property** | Arbitrary valid inputs. | Formula always holds. | Covers broad input spaces. | Weak properties breed false confidence. |
| **Metamorphic relation** | Input and transformed input. | Relation between two outputs. | Needs no complete oracle. | Requires strict preconditions. |
| **Source reconciliation** | Output vs. authoritative source/ledger. | Keyset, values, control totals. | Grounded in real production. | Non-independent source or skewed snapshots. |
| **Statistical monitoring** | Window/cohort distributions. | No shift past expected baseline. | Spots drift and anomalies. | Alerts alone don't prove defects. |
| **Contract/schema test** | Types, nullability, constraints. | Schema compliance. | Blocks malformed formats. | Cannot verify business values. |

Critical pipelines need **multiple layers**. Golden fixtures pinpoint bugs, properties/metamorphic tests uncover corner cases, reconciliation checks production snapshots, and monitoring catches surprises outside fixtures.

### 8.1. Combining Oracles and Release Gates

~~~mermaid
flowchart TD
    A[Expected source registry / manifest] --> B[Lock input snapshot and business scope]
    B --> C[Run transformation T at fixed version]
    C --> D[Curated output + quarantine / hold]
    B --> E[Golden fixture or independent source oracle]
    E --> F[Keyset, per-key, total, and decision comparisons]
    D --> F
    B --> G[Transform input: shuffle, exact retry, partition split]
    G --> H[Re-run T on transformed input]
    H --> I[Compare business output relations under preconditions]
    D --> I
    F --> J{Mandatory tests complete and passing?}
    I --> J
    J -->|No| K[Evidence + quarantine / fix / rerun]
    J -->|CHECK_ERROR or UNKNOWN| L[Hold and restore measurements]
    J -->|Yes| M[Check privacy / critical effects / source readiness]
    M --> N{Product release gate passed?}
    N -->|No| K
    N -->|Yes| O[Publish snapshot atomically and audit]
    K --> B
    L --> B
~~~

This diagram illustrates **logical relationships only**. Feeding `D`/`E`/`H` into comparisons requires matching identity grain and consistent snapshots/versions without triggering real side effects during mutation runs; a passing metamorphic test does not authorize publication on its own.

## 9. PostgreSQL: Building Input Fixtures and Expected Oracles

The SQL queries below use **PostgreSQL 14+** inside a single database session because they use `TEMP TABLE`s. Execute in a test environment, **never against live payment source tables**. All names, IDs, and amounts are illustrative and expressed in **currency minor units**, not customer balances.

### 9.1. Input Receipts and System Outputs Under Test

~~~sql
CREATE TEMP TABLE dq_fixture_raw (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL CHECK (
        source_revision >= 1
    ),
    operation_type TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    canonical_fingerprint TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL
);

INSERT INTO dq_fixture_raw VALUES
 ('r1','A','PAYMENT_GATEWAY_A','E100',1,
  'CAPTURE','OP100',10000,'VND','F100',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r2','A','PAYMENT_GATEWAY_A','E100',1,
  'CAPTURE','OP100',10000,'VND','F100',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r3','A','PAYMENT_GATEWAY_A','E101',1,
  'REFUND','OP101',-2000,'VND','F101',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r4','A','PAYMENT_GATEWAY_A','E102',1,
  'CAPTURE','OP102',5000,'VND','F102',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r5','A','PAYMENT_GATEWAY_A','E103',1,
  'CAPTURE','OP103',0,'VND','F103',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r6','A','PAYMENT_GATEWAY_A','E104',1,
  'CAPTURE','OP104',7000,'USD','F104-R1',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r7','A','PAYMENT_GATEWAY_A','E104',2,
  'CAPTURE','OP104',7200,'USD','F104-R2',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('r8','A','PAYMENT_GATEWAY_A','E105',1,
  'CAPTURE','OP105',3000,NULL,'F105',
  DATE '2026-12-09','PAY-SNAP-09');

-- Simulated output of the implementation under test.
CREATE TEMP TABLE dq_fixture_curated (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    operation_type TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

INSERT INTO dq_fixture_curated VALUES
 ('A','PAYMENT_GATEWAY_A','E100',1,
  'CAPTURE','OP100',10000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E101',1,
  'REFUND','OP101',-2000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E102',1,
  'CAPTURE','OP102',5000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E104',2,
  'CAPTURE','OP104',7200,'USD',
  DATE '2026-12-09','PAY-SNAP-09');

CREATE TEMP TABLE dq_fixture_quarantine (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    selected_revision INTEGER NOT NULL,
    reason_code TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

INSERT INTO dq_fixture_quarantine VALUES
 ('A','PAYMENT_GATEWAY_A','E103',1,
  'NON_POSITIVE_CAPTURE',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E105',1,
  'MISSING_CURRENCY',
  DATE '2026-12-09','PAY-SNAP-09');
~~~

**Primary keys exist** on both output tables to illustrate `1 current event → at most 1 curated/quarantine row`. Production must also verify deployed **unique constraints/indexes**; deduplication tests cannot replace database uniqueness under concurrency. Never permit the same current event in both accepted and quarantine; separate PKs on two tables do **not automatically make them disjoint**.

### 9.2. Independent Golden Oracle

~~~sql
CREATE TEMP TABLE dq_fixture_expected (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_revision INTEGER NOT NULL,
    expected_action TEXT NOT NULL CHECK (
        expected_action IN ('ACCEPT', 'QUARANTINE')
    ),
    expected_reason TEXT,
    operation_type TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);

-- Expected values from independently verified specification/fixture,
-- DO NOT copy from output under test.
INSERT INTO dq_fixture_expected VALUES
 ('A','PAYMENT_GATEWAY_A','E100',1,'ACCEPT',
  NULL,'CAPTURE','OP100',10000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E101',1,'ACCEPT',
  NULL,'REFUND','OP101',-2000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E102',1,'ACCEPT',
  NULL,'CAPTURE','OP102',5000,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E103',1,'QUARANTINE',
  'NON_POSITIVE_CAPTURE','CAPTURE','OP103',0,'VND',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E104',2,'ACCEPT',
  NULL,'CAPTURE','OP104',7200,'USD',
  DATE '2026-12-09','PAY-SNAP-09'),
 ('A','PAYMENT_GATEWAY_A','E105',1,'QUARANTINE',
  'MISSING_CURRENCY','CAPTURE','OP105',3000,NULL,
  DATE '2026-12-09','PAY-SNAP-09');
~~~

**Never populate `dq_fixture_expected` from `dq_fixture_curated` via `CREATE TABLE AS SELECT`**: that is a circular oracle. In production, expected manifests/keysets must originate from authoritative sources or approved independent calculations. If the expected baseline is missing or incomplete, report `UNKNOWN/INCOMPLETE_EXPECTATION`, never PASS.

## 10. PostgreSQL: Checking Expected Keysets and Duplicates

### 10.1. Counting at the Proper Units

~~~sql
SELECT
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id,
        source_revision
    )) AS distinct_source_event_versions,
    COUNT(DISTINCT (
        tenant_id, source_system, event_id
    )) AS distinct_current_event_ids
FROM dq_fixture_raw;
~~~

Expected: `8 receipts`, `7 distinct event versions` (E104 has 2 revisions), and `6 current event IDs`. PostgreSQL `COUNT(DISTINCT (col1,...))` on composite tuples handles composite comparison semantics; keys here are NOT NULL. Where NULL identities must be checked, detect NULL explicitly instead of collapsing missing IDs into a single sentinel.

### 10.2. Query Checking Same-Key/Same-Revision Source Conflicts

~~~sql
SELECT
    tenant_id, source_system, event_id,
    source_revision,
    COUNT(*) AS physical_receipts,
    COUNT(DISTINCT canonical_fingerprint)
        AS canonical_variants
FROM dq_fixture_raw
GROUP BY
    tenant_id, source_system,
    event_id, source_revision
HAVING COUNT(DISTINCT canonical_fingerprint) > 1
ORDER BY tenant_id, source_system,
         event_id, source_revision;
~~~

Expected: **0 rows**. r1 and r2 are exact retries sharing a fingerprint, creating no conflict. If r2 shared E100/rev1 with a different fingerprint, that triggers `KEY_PAYLOAD_CONFLICT`; never arbitrarily pick the "later receipt" or mask the clash with `DISTINCT`.

Fingerprints in the fixture are illustrative tokens. Production requires a **canonicalization version**, raw SHA-256, schema/reference snapshots, and trusted sources; fingerprints computed across differing versions **cannot be compared directly** as equal definitions.

### 10.3. Detecting Missing and Extra Accepted Keys

~~~sql
WITH expected_accepted AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_fixture_expected
    WHERE expected_action = 'ACCEPT'
),
observed_accepted AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_fixture_curated
),
missing AS (
    SELECT * FROM expected_accepted
    EXCEPT
    SELECT * FROM observed_accepted
),
extra AS (
    SELECT * FROM observed_accepted
    EXCEPT
    SELECT * FROM expected_accepted
)
SELECT 'MISSING_ACCEPTED' AS discrepancy, *
FROM missing
UNION ALL
SELECT 'EXTRA_ACCEPTED' AS discrepancy, *
FROM extra
ORDER BY discrepancy, tenant_id,
         source_system, event_id;
~~~

Expected: **0 rows**. Because `EXCEPT` uses **set semantics**, this query **cannot catch duplicate output occurrences**; the fixture table's PK blocks duplicates here, whereas unconstrained staging outputs need separate bag-multiplicity checks.

### 10.4. Checking Duplicate Output Rows Before/Outside Constraints

~~~sql
SELECT
    tenant_id, source_system, event_id,
    COUNT(*) AS current_rows
FROM dq_fixture_curated
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) <> 1;
~~~

Expected: **0 rows**. An output table with a PK has no duplicates, yet this query illustrates the assertion needed in staging/data lakes lacking enforced uniqueness. Add checks for **quarantine uniqueness** and **business operation IDs** at the proper operation grain.

### 10.5. Checking Overlap Between Accepted and Quarantine

~~~sql
SELECT
    a.tenant_id, a.source_system, a.event_id
FROM dq_fixture_curated AS a
JOIN dq_fixture_quarantine AS q
  ON q.tenant_id = a.tenant_id
 AND q.source_system = a.source_system
 AND q.event_id = a.event_id;
~~~

Expected: **0 rows**. One current event must never be both released and quarantined under the same snapshot/policy. If multiple rule findings arise, keep findings in a separate table; **do not multiply decision rows**.

## 11. PostgreSQL: Per-Key Correctness and Control Totals

### 11.1. Comparing Semantic Fields with `IS DISTINCT FROM`

~~~sql
SELECT
    e.tenant_id, e.source_system, e.event_id,
    e.expected_revision, a.selected_revision,
    e.operation_type AS expected_operation_type,
    a.operation_type AS observed_operation_type,
    e.operation_id AS expected_operation_id,
    a.operation_id AS observed_operation_id,
    e.amount_minor AS expected_amount_minor,
    a.amount_minor AS observed_amount_minor,
    e.currency AS expected_currency,
    a.currency AS observed_currency
FROM dq_fixture_expected AS e
JOIN dq_fixture_curated AS a
  ON a.tenant_id = e.tenant_id
 AND a.source_system = e.source_system
 AND a.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND (
      e.expected_revision
          IS DISTINCT FROM a.selected_revision
      OR e.operation_type
          IS DISTINCT FROM a.operation_type
      OR e.operation_id
          IS DISTINCT FROM a.operation_id
      OR e.amount_minor
          IS DISTINCT FROM a.amount_minor
      OR e.currency
          IS DISTINCT FROM a.currency
      OR e.business_date
          IS DISTINCT FROM a.business_date
      OR e.source_snapshot_id
          IS DISTINCT FROM a.source_snapshot_id
  );
~~~

Expected: **0 rows**. `IS DISTINCT FROM` treats NULL as a **comparable value**: `NULL IS DISTINCT FROM NULL` is FALSE, while `NULL IS DISTINCT FROM 'VND'` is TRUE. This prevents SQL `NULL <> 'VND'` returning UNKNOWN and letting a discrepancy vanish from the WHERE filter.

**JOIN inspects only keys present in both tables**, so run it **together with 10.3** to catch missing/extra keys. An INNER JOIN per-key check alone can PASS even when output loses every single row.

### 11.2. Aggregating Money by Currency and Source

~~~sql
WITH expected_totals AS (
    SELECT
        tenant_id, source_system,
        business_date, currency,
        COUNT(*) AS expected_events,
        COUNT(amount_minor) AS amount_values_known,
        SUM(amount_minor::NUMERIC) AS amount_minor_total
    FROM dq_fixture_expected
    WHERE expected_action = 'ACCEPT'
    GROUP BY
        tenant_id, source_system,
        business_date, currency
),
observed_totals AS (
    SELECT
        tenant_id, source_system,
        business_date, currency,
        COUNT(*) AS observed_events,
        COUNT(amount_minor) AS amount_values_known,
        SUM(amount_minor::NUMERIC) AS amount_minor_total
    FROM dq_fixture_curated
    GROUP BY
        tenant_id, source_system,
        business_date, currency
)
SELECT
    COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
    COALESCE(e.source_system, o.source_system)
        AS source_system,
    COALESCE(e.business_date, o.business_date)
        AS business_date,
    COALESCE(e.currency, o.currency) AS currency,
    e.expected_events, o.observed_events,
    e.amount_minor_total AS expected_minor_total,
    o.amount_minor_total AS observed_minor_total,
    CASE
        WHEN e.tenant_id IS NULL
            THEN 'UNEXPECTED_GROUP'
        WHEN o.tenant_id IS NULL
            THEN 'MISSING_GROUP'
        WHEN e.amount_values_known <> e.expected_events
          OR o.amount_values_known <> o.observed_events
            THEN 'UNKNOWN_AMOUNT'
        WHEN e.expected_events <> o.observed_events
            THEN 'COUNT_MISMATCH'
        WHEN e.amount_minor_total
             IS DISTINCT FROM o.amount_minor_total
            THEN 'CONTROL_TOTAL_MISMATCH'
        ELSE 'TOTALS_RECONCILED'
    END AS reconciliation_state
FROM expected_totals AS e
FULL OUTER JOIN observed_totals AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.currency IS NOT DISTINCT FROM e.currency
ORDER BY tenant_id, source_system,
         business_date, currency;
~~~

Expected:

| Currency | Expected count | Observed count | Expected total | Observed total |
| --- | ---: | ---: | ---: | ---: |
| VND | 3 | 3 | 13,000 | 13,000 |
| USD | 1 | 1 | 7,200 | 7,200 |

**Three warnings:**

1. If expected and observed are **both empty** for a period, this query returns no rows; that **does not mean `COMPLETE_ZERO`**. Consult the source registry/manifest.
2. If expected totals are computed from the **output itself** through the same bug, comparison looks "perfect" while wrong; use an **independent reconciliation source**.
3. Per-currency totals can **cancel out per-key offsets**, so still run check 11.1 and keyset tests. Never sum VND with USD.

### 11.3. Checking Variance Bounds When Tolerance Is Permitted

For decimal conversions, business contracts may allow a tolerance \(\epsilon\), yet **never apply arbitrary ±1 thresholds** to integer payment minor units requiring exact accuracy.

~~~sql
-- Example checking NUMERIC data within a contract-approved
-- tolerance; DO NOT apply blindly to integer minor-unit money.
WITH comparison(
    key_id, expected_value, observed_value, tolerance
) AS (
    VALUES
        ('K1', 1.2000::NUMERIC,
         1.2001::NUMERIC, 0.0002::NUMERIC),
        ('K2', 5.0000::NUMERIC,
         5.1000::NUMERIC, 0.0002::NUMERIC)
)
SELECT
    key_id, expected_value, observed_value, tolerance,
    CASE
        WHEN expected_value IS NULL OR observed_value IS NULL
            THEN 'UNKNOWN'
        WHEN ABS(observed_value - expected_value)
                 <= tolerance
            THEN 'WITHIN_TOLERANCE'
        ELSE 'OUTSIDE_TOLERANCE'
    END AS comparison_state
FROM comparison;
~~~

K1 PASSes within tolerance; K2 FAILs. Document **units, rounding, absolute/relative tolerance**, numeric types, and NULL policies. For floating-point numbers, consider overflow, NaN/Infinity, and numeric stability; never treat tolerance as a license to hide systemic bugs.

## 12. PostgreSQL: Checking Expected–Actual Decision Partitions

### 12.1. No Current Event Lost, Multiplied, or Misrouted

~~~sql
WITH observed_decisions AS (
    SELECT
        tenant_id, source_system, event_id,
        'ACCEPT'::TEXT AS observed_action,
        selected_revision, NULL::TEXT AS observed_reason
    FROM dq_fixture_curated
    UNION ALL
    SELECT
        tenant_id, source_system, event_id,
        'QUARANTINE'::TEXT AS observed_action,
        selected_revision, reason_code
    FROM dq_fixture_quarantine
),
decision_counts AS (
    SELECT tenant_id, source_system, event_id,
           COUNT(*) AS observed_decisions
    FROM observed_decisions
    GROUP BY tenant_id, source_system, event_id
),
comparison AS (
    SELECT
        COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
        COALESCE(e.source_system, o.source_system)
            AS source_system,
        COALESCE(e.event_id, o.event_id) AS event_id,
        e.expected_action, o.observed_action,
        e.expected_revision, o.selected_revision,
        e.expected_reason, o.observed_reason,
        COALESCE(c.observed_decisions, 0)
            AS observed_decision_count,
        CASE
            WHEN e.event_id IS NULL
                THEN 'UNEXPECTED_EVENT_DECISION'
            WHEN o.event_id IS NULL
                THEN 'MISSING_EVENT_DECISION'
            WHEN c.observed_decisions <> 1
                THEN 'DUPLICATE_DECISION'
            WHEN e.expected_action
                  IS DISTINCT FROM o.observed_action
              OR e.expected_revision
                  IS DISTINCT FROM o.selected_revision
              OR e.expected_reason
                  IS DISTINCT FROM o.observed_reason
                THEN 'WRONG_DECISION_OR_REVISION'
            ELSE 'MATCHED_DECISION'
        END AS state
    FROM dq_fixture_expected AS e
    FULL OUTER JOIN observed_decisions AS o
      ON o.tenant_id = e.tenant_id
     AND o.source_system = e.source_system
     AND o.event_id = e.event_id
    LEFT JOIN decision_counts AS c
      ON c.tenant_id = o.tenant_id
     AND c.source_system = o.source_system
     AND c.event_id = o.event_id
)
SELECT *
FROM comparison
WHERE state <> 'MATCHED_DECISION'
ORDER BY tenant_id, source_system, event_id;
~~~

Expected: **0 rows** in the fixture. If an event has two observed decision rows, `FULL JOIN` can emit two rows while `decision_counts` flags `DUPLICATE_DECISION`. If absent from both accepted and quarantine, state is `MISSING_EVENT_DECISION`; if output contains X999 outside the expected source, state is `UNEXPECTED_EVENT_DECISION`.

**Condition:** this golden fixture uses two terminal actions `ACCEPT` and `QUARANTINE`. Production must add `REJECT`, `PENDING`, `CHECK_ERROR`, `SUPPRESSED`, and lifecycle rules as usage demands. Never label `PENDING` a confirmed data error, nor count it as terminal accepted.

### 12.2. Detecting Regressed Current Revisions

~~~sql
WITH latest_source_revision AS (
    SELECT
        tenant_id, source_system, event_id,
        MAX(source_revision) AS latest_revision
    FROM dq_fixture_raw
    GROUP BY tenant_id, source_system, event_id
)
SELECT
    a.tenant_id, a.source_system, a.event_id,
    a.selected_revision,
    s.latest_revision
FROM dq_fixture_curated AS a
JOIN latest_source_revision AS s
  ON s.tenant_id = a.tenant_id
 AND s.source_system = a.source_system
 AND s.event_id = a.event_id
WHERE a.selected_revision <> s.latest_revision;
~~~

Expected: **0 rows**. **Only use `MAX(revision)` when the source contract guarantees revisions are authoritative, monotonically increasing, and snapshots are complete**. Where corrections involve complex valid-time, event-sourcing revisions, or business-effective dates, winner selection must follow dedicated bitemporal/authority rules rather than blindly picking max.

This query inspects curated only; expected `QUARANTINE` events must have their revisions checked via query 12.1 or a dedicated check. If E104 rev2 arrives after E104 rev3 and overwrites rev3, that is a **stale overwrite** even though row counts stay unchanged.

### 12.3. Never Ignore Quarantine Reason Codes

~~~sql
SELECT
    e.tenant_id, e.source_system, e.event_id,
    e.expected_reason, q.reason_code AS observed_reason,
    e.expected_revision, q.selected_revision
FROM dq_fixture_expected AS e
LEFT JOIN dq_fixture_quarantine AS q
  ON q.tenant_id = e.tenant_id
 AND q.source_system = e.source_system
 AND q.event_id = e.event_id
WHERE e.expected_action = 'QUARANTINE'
  AND (
      q.event_id IS NULL
      OR e.expected_reason
          IS DISTINCT FROM q.reason_code
      OR e.expected_revision
          IS DISTINCT FROM q.selected_revision
  );
~~~

Expected: **0 rows**. Production must add **evidence references, rule policy version, owner/SLA, and raw provenance**. A row with the right reason code yet missing raw/evidence pointers can still represent **incomplete verification**.

## 13. PostgreSQL: An Exact-Retry Metamorphic Test

### 13.1. Relationship to Prove

Let `I0` be the raw snapshot; `I1 = I0 ⊎ {r9}` where r9 is a **new physical receipt** carrying an exact source event retry of E100/rev1. The test requires:

~~~text
COUNT(raw I1) = COUNT(raw I0) + 1
current logical event keyset(I1) = keyset(I0)
current revision and payload(I1) = current(I0)
accepted business rows(I1) = accepted rows(I0)
business operation effects(I1) = effects(I0)
~~~

This check is **independent of row ordering**; canonicalize outputs by logical keys before comparing. Do not demand `raw receipt ledger` equality, since it rightly logs the extra receipt.

### 13.2. Constructing Both Sources and Safe Current Projections

~~~sql
WITH base_input AS (
    SELECT
        tenant_id, source_system, event_id,
        source_revision, operation_type,
        operation_id, amount_minor, currency,
        canonical_fingerprint, business_date,
        source_snapshot_id
    FROM dq_fixture_raw
),
mutated_input AS (
    SELECT * FROM base_input
    UNION ALL
    SELECT
        tenant_id, source_system, event_id,
        source_revision, operation_type,
        operation_id, amount_minor, currency,
        canonical_fingerprint, business_date,
        source_snapshot_id
    FROM dq_fixture_raw
    WHERE receipt_id = 'r1'
),
base_versions AS (
    -- Exact retry collapse at event/revision/payload grain.
    SELECT DISTINCT * FROM base_input
),
mutated_versions AS (
    SELECT DISTINCT * FROM mutated_input
),
base_ranked AS (
    SELECT v.*,
           ROW_NUMBER() OVER (
             PARTITION BY
                 tenant_id, source_system, event_id
             ORDER BY source_revision DESC
           ) AS winner_rank
    FROM base_versions AS v
),
mutated_ranked AS (
    SELECT v.*,
           ROW_NUMBER() OVER (
             PARTITION BY
                 tenant_id, source_system, event_id
             ORDER BY source_revision DESC
           ) AS winner_rank
    FROM mutated_versions AS v
),
base_current AS (
    SELECT tenant_id, source_system, event_id,
           source_revision, operation_type,
           operation_id, amount_minor, currency,
           business_date, source_snapshot_id
    FROM base_ranked WHERE winner_rank = 1
),
mutated_current AS (
    SELECT tenant_id, source_system, event_id,
           source_revision, operation_type,
           operation_id, amount_minor, currency,
           business_date, source_snapshot_id
    FROM mutated_ranked WHERE winner_rank = 1
),
delta AS (
    (SELECT * FROM base_current
     EXCEPT SELECT * FROM mutated_current)
    UNION ALL
    (SELECT * FROM mutated_current
     EXCEPT SELECT * FROM base_current)
)
SELECT * FROM delta;
~~~

Expected: **0 rows**. The query illustrates the **current projection** relation on a fixture known to have **no same-revision different-payload conflicts**. With a conflict, `ROW_NUMBER` picks arbitrarily without a business tie-breaker, rendering the test untrustworthy; fail **key-payload conflict check 10.2 first**. SQL `DISTINCT` here only collapses **identical event-version/payload rows** and must never replace conflict detection or business identity.

**Do not treat this query as an end-to-end side-effect test.** Proving zero double-charges also requires checking **business operation ledgers/provider idempotency**, transactions/outboxes, and reconciliation.

### 13.3. Fault Mutation Testing to Prove Test Sensitivity

A trustworthy test must **fail when a bug is deliberately injected** into output:

~~~sql
-- Fault mutation on amount (without altering real fixture).
WITH mutated_output AS (
    SELECT
        tenant_id, source_system, event_id,
        CASE WHEN event_id = 'E100'
             THEN amount_minor - 100
             ELSE amount_minor END AS amount_minor,
        currency
    FROM dq_fixture_curated
)
SELECT
    e.event_id,
    e.amount_minor AS expected_amount,
    m.amount_minor AS mutated_amount
FROM dq_fixture_expected AS e
JOIN mutated_output AS m
  ON m.tenant_id = e.tenant_id
 AND m.source_system = e.source_system
 AND m.event_id = e.event_id
WHERE e.expected_action = 'ACCEPT'
  AND e.amount_minor
      IS DISTINCT FROM m.amount_minor;
~~~

Expected: **1 row** for E100 (10,000 vs. 9,900). If tests still PASS after this mutation, the oracle or comparison scope is defective. Add mutations **replacing E104 with X999** to test keysets, or **duplicating an output row** to test multiplicity.

## 14. PostgreSQL: Checking Join Fanout and Referential Integrity

### 14.1. Order–Customer Relationship Fixture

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
    tenant_id, customer_id, effective_from,
    effective_to, customer_version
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
    SELECT
        o.tenant_id, o.order_id,
        c.customer_version
    FROM orders AS o
    LEFT JOIN customer_dim AS c
      ON c.tenant_id = o.tenant_id
     AND c.customer_id = o.customer_id
     AND o.business_date >= c.effective_from
     AND o.business_date < c.effective_to
)
SELECT
    tenant_id, order_id,
    COUNT(*) AS joined_rows,
    COUNT(customer_version) AS matched_customer_rows
FROM joined
GROUP BY tenant_id, order_id
HAVING COUNT(*) <> 1
    OR COUNT(customer_version) <> 1;
~~~

Expected: **0 rows**. If the join **drops `tenant_id`**, order B/O3 matches both A/C1 and B/C1 (fanout). If the dimension has **two overlapping effective versions** for the same tenant/customer, `matched_customer_rows=2` on the affected order. If the parent is missing, `LEFT JOIN` keeps one order row while `COUNT(customer_version)=0`.

### 14.2. Joins Must Verify Both Uniqueness and Existence

A sound many-to-one join requires:

~~~text
1. Each order key belongs to exactly one tenant/source scope.
2. Customer reference has at most one row valid at order time.
3. Required customer reference has at least one row.
4. Output order key appears exactly once.
5. Source order count = output order count,
   after applying explicit filter/quarantine rules.
6. No source order disappears silently.
~~~

Asserting `COUNT(joined) >= COUNT(orders)` passes when a buggy join doubles every row; `COUNT(joined) <= COUNT(orders)` passes when an inner join drops orders missing parents. Check **keyset + per-key multiplicity + relationship match cardinality**.

### 14.3. Anti-Joins and SQL NULL

When comparing compound keys with NULLs, `NOT IN` can return UNKNOWN and hide missing rows. Prefer `NOT EXISTS`/`LEFT JOIN ... IS NULL` with pinned join predicates, or `IS NOT DISTINCT FROM` when NULL is a contract-allowed identity value. Because **NULL business identities usually signal validity errors**, **block/record explicit reasons** rather than merging all missing IDs into one sentinel.

## 15. Conserving Money Under Calculated Transformations

### 15.1. From Line Totals to Invoice Total

An invoice has \(n\) line items; the business contract stores tax/discount-inclusive `amount_minor` per line and requires integer **minor-unit summation**:

\[
\mathrm{invoiceTotalMinor}
=\sum_{i=1}^{n}\mathrm{lineTotalMinor}_i.
\]

When shipping, fees, refunds, or surcharges exist, extend the formula **strictly per business contract** without omitting or double-counting terms. For example:

\[
\mathrm{payableMinor}
=\mathrm{itemSubtotalMinor}
+\mathrm{shippingMinor}
+\mathrm{taxMinor}
-\mathrm{discountMinor}.
\]

An aggregate validation query:

~~~sql
WITH line_items(
    invoice_id, line_id, amount_minor, currency
) AS (
    VALUES
        ('INV1','L1',10000::BIGINT,'VND'),
        ('INV1','L2', 5000::BIGINT,'VND'),
        ('INV2','L1', 2000::BIGINT,'USD')
),
invoice_headers(
    invoice_id, expected_total_minor, currency
) AS (
    VALUES
        ('INV1',15000::BIGINT,'VND'),
        ('INV2', 2000::BIGINT,'USD')
),
line_totals AS (
    SELECT
        invoice_id, currency,
        COUNT(*) AS line_count,
        SUM(amount_minor::NUMERIC) AS line_total_minor
    FROM line_items
    GROUP BY invoice_id, currency
)
SELECT
    h.invoice_id,
    h.expected_total_minor,
    l.line_total_minor,
    h.currency AS header_currency,
    l.currency AS line_currency
FROM invoice_headers AS h
LEFT JOIN line_totals AS l
  ON l.invoice_id = h.invoice_id
 AND l.currency = h.currency
WHERE l.invoice_id IS NULL
   OR h.expected_total_minor
        IS DISTINCT FROM l.line_total_minor;
~~~

Expected: **0 rows**. If an invoice contains **mixed currency lines violating the contract**, joining on header currency hides extra currency groups; add an **extra-groups check and line-level type/uniqueness checks**. If both headers and line items were computed by the same buggy function, the check still PASSes: rely on **independent ledger/contract evidence**.

### 15.2. Rounding and Non-Linear Transformations

In general, `round(x,2)` does **not** distribute over addition:

\[
\operatorname{round}(a,2)
+\operatorname{round}(b,2)
\ne\operatorname{round}(a+b,2)
\]

for certain inputs. If invoice rules mandate "round per line" whereas code computes "sum then round," assertions must enforce the **approved scheme**, not an arbitrary formula.

**Example:** using half-up on positive values \(a=b=0.005\): rounding each line separately to two decimal places gives \(0.01+0.01=0.02\); summing first gives \(0.010\), which rounds to \(0.01\). Both can be valid in different business contracts, yet must never be swapped mid-pipeline without policy versioning.

### 15.3. Currency Transformations and FX

When source amounts are VND and output is USD, `amountMinor(source)=amountMinor(output)` is a **unit-mismatch error**. Tests must verify:

~~~text
source_currency
source_minor_unit
target_currency
target_minor_unit
fx_rate_snapshot_id
fx_rate_value / direction
rounding_mode
conversion_effective_time
allowed_tolerance
~~~

Comparing post-conversion currency totals alone may miss errors; reconcile per **transaction key** and test when FX rates shift across snapshots. Without an authoritative FX source, return `UNKNOWN_REFERENCE` rather than synthesizing expected outputs from actuals.

## 16. Java 17+: Deterministic Reference Transformation

To test in Java, we first build a **pure** implementation with explicit inputs, independent of broker arrival order, making zero external API calls and mutating zero user records. The code below implements the exact **fixture contract** from Section 3: pick authoritative source revisions, collapse exact retries sharing semantic payloads, detect conflicts, and route to accepted/quarantine.

**Never run this code as a production payment system.** It neither executes real charges/refunds nor enforces consent checks, durable manifests, DBs, or Kafka. Its purpose is a **reference model** for testing input–output relationships.

### 16.1. Pure Transformer Implementation

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class PaymentFixtureTransformer {
    private PaymentFixtureTransformer() {}

    public record EventKey(
            String tenant,
            String source,
            String eventId) {}

    public record EventVersion(
            EventKey key, int revision) {}

    public record Raw(
            String receiptId,
            String tenant,
            String source,
            String eventId,
            int revision,
            String operationType,
            String operationId,
            Long amountMinor,
            String currency,
            String canonicalFingerprint,
            LocalDate businessDate,
            String sourceSnapshotId) {
        public EventKey key() {
            return new EventKey(
                    tenant, source, eventId);
        }
    }

    public record Accepted(
            EventKey key,
            int revision,
            String operationType,
            String operationId,
            long amountMinor,
            String currency,
            LocalDate businessDate,
            String sourceSnapshotId) {}

    public record Quarantined(
            EventKey key,
            int revision,
            String reasonCode) {}

    public record Output(
            Map<EventKey, Accepted> accepted,
            Map<EventKey, Quarantined> quarantined,
            int physicalReceipts,
            int distinctEventVersions,
            int exactRetryReceipts,
            int currentEventKeys) {}

    private static boolean filled(String value) {
        return value != null && !value.isBlank();
    }

    // Do not treat identical digest strings alone as proof of a
    // safe payload: compare semantic fields as well.
    private static boolean sameVersionContent(
            Raw a, Raw b) {
        return Objects.equals(
                    a.canonicalFingerprint(),
                    b.canonicalFingerprint())
            && Objects.equals(
                    a.operationType(), b.operationType())
            && Objects.equals(
                    a.operationId(), b.operationId())
            && Objects.equals(
                    a.amountMinor(), b.amountMinor())
            && Objects.equals(
                    a.currency(), b.currency())
            && Objects.equals(
                    a.businessDate(), b.businessDate())
            && Objects.equals(
                    a.sourceSnapshotId(),
                    b.sourceSnapshotId());
    }

    public static Output transform(List<Raw> receipts) {
        Objects.requireNonNull(receipts);
        Map<EventVersion, Raw> versions = new HashMap<>();
        Set<String> receiptIds = new HashSet<>();
        int exactRetries = 0;

        for (Raw row : receipts) {
            if (row == null
                    || !filled(row.receiptId())
                    || !receiptIds.add(row.receiptId())
                    || !filled(row.tenant())
                    || !filled(row.source())
                    || !filled(row.eventId())
                    || !filled(row.operationType())
                    || !filled(row.operationId())
                    || !filled(row.canonicalFingerprint())
                    || row.revision() < 1
                    || row.businessDate() == null
                    || !filled(row.sourceSnapshotId())) {
                throw new IllegalArgumentException(
                    "Invalid physical identity/input scope");
            }

            EventVersion version = new EventVersion(
                    row.key(), row.revision());
            Raw old = versions.putIfAbsent(
                    version, row);
            if (old != null) {
                if (!sameVersionContent(old, row)) {
                    throw new IllegalStateException(
                        "KEY_PAYLOAD_CONFLICT:" + row.eventId());
                }
                exactRetries++;
            }
        }

        Map<EventKey, Raw> current = new HashMap<>();
        for (Raw version : versions.values()) {
            Raw old = current.get(version.key());
            if (old == null
                    || version.revision() > old.revision()) {
                current.put(version.key(), version);
            }
        }

        Map<EventKey, Accepted> accepted = new HashMap<>();
        Map<EventKey, Quarantined> quarantined =
                new HashMap<>();

        for (Raw row : current.values()) {
            String reason = null;
            if (row.currency() == null) {
                reason = "MISSING_CURRENCY";
            } else if (!Set.of("VND", "USD")
                    .contains(row.currency())) {
                reason = "UNSUPPORTED_CURRENCY";
            } else if (row.amountMinor() == null) {
                reason = "MISSING_AMOUNT";
            } else if ("CAPTURE".equals(row.operationType())
                    && row.amountMinor() <= 0) {
                reason = "NON_POSITIVE_CAPTURE";
            } else if ("REFUND".equals(row.operationType())
                    && row.amountMinor() >= 0) {
                reason = "NON_NEGATIVE_REFUND";
            } else if (!"CAPTURE".equals(
                            row.operationType())
                    && !"REFUND".equals(
                            row.operationType())) {
                reason = "UNKNOWN_OPERATION_TYPE";
            }

            if (reason != null) {
                quarantined.put(
                    row.key(), new Quarantined(
                        row.key(), row.revision(),
                        reason));
            } else {
                accepted.put(
                    row.key(), new Accepted(
                        row.key(), row.revision(),
                        row.operationType(),
                        row.operationId(),
                        row.amountMinor(),
                        row.currency(),
                        row.businessDate(),
                        row.sourceSnapshotId()));
            }
        }

        return new Output(
                Map.copyOf(accepted),
                Map.copyOf(quarantined),
                receipts.size(),
                versions.size(),
                exactRetries,
                current.size());
    }

    public static List<Raw> fixture() {
        LocalDate day = LocalDate.parse("2026-12-09");
        String snapshot = "PAY-SNAP-09";
        List<Raw> out = new ArrayList<>();
        out.add(new Raw(
            "r1","A","PAYMENT_GATEWAY_A",
            "E100",1,"CAPTURE","OP100",
            10000L,"VND","F100",day,snapshot));
        out.add(new Raw(
            "r2","A","PAYMENT_GATEWAY_A",
            "E100",1,"CAPTURE","OP100",
            10000L,"VND","F100",day,snapshot));
        out.add(new Raw(
            "r3","A","PAYMENT_GATEWAY_A",
            "E101",1,"REFUND","OP101",
            -2000L,"VND","F101",day,snapshot));
        out.add(new Raw(
            "r4","A","PAYMENT_GATEWAY_A",
            "E102",1,"CAPTURE","OP102",
            5000L,"VND","F102",day,snapshot));
        out.add(new Raw(
            "r5","A","PAYMENT_GATEWAY_A",
            "E103",1,"CAPTURE","OP103",
            0L,"VND","F103",day,snapshot));
        out.add(new Raw(
            "r6","A","PAYMENT_GATEWAY_A",
            "E104",1,"CAPTURE","OP104",
            7000L,"USD","F104-R1",day,snapshot));
        out.add(new Raw(
            "r7","A","PAYMENT_GATEWAY_A",
            "E104",2,"CAPTURE","OP104",
            7200L,"USD","F104-R2",day,snapshot));
        out.add(new Raw(
            "r8","A","PAYMENT_GATEWAY_A",
            "E105",1,"CAPTURE","OP105",
            3000L,null,"F105",day,snapshot));
        return List.copyOf(out);
    }
}
~~~

### 16.2. Checking Reference Model Constraints

With `fixture()`:

~~~text
Output.physicalReceipts()     = 8
Output.distinctEventVersions()= 7
Output.exactRetryReceipts()   = 1
Output.currentEventKeys()     = 6
Output.accepted().size()      = 4
Output.quarantined().size()   = 2
E104 accepted revision        = 2
E103 quarantine reason       = NON_POSITIVE_CAPTURE
E105 quarantine reason       = MISSING_CURRENCY
accepted sum VND             = 13,000 minor units
accepted sum USD             =  7,200 minor units
~~~

Additional properties to verify:

1. `accepted.keySet()∩quarantined.keySet()=∅`.
2. `accepted.size()+quarantined.size()=currentEventKeys` for fixtures without PENDING/CHECK_ERROR.
3. Every `EventKey` in results originates from the input scope.
4. `selected_revision` equals the maximum verified source revision.
5. Receipt IDs or processing run IDs are never used as logical event keys.
6. Test fixtures emit zero real financial side effects.

**Code limitations:** It does not check business operation uniqueness across **two distinct event IDs**, validate complete source manifests, guarantee all events arrive before watermarks, or cover all payment contracts. Therefore, a **passing reference model does not authorize production publication**.

### 16.3. Prevent Missing Input Context from Turning into PASS

`transform(List.of())` returns empty outputs. That **does not prove** "complete zero batch." When sources are mandatory yet lack manifests or deliver nothing, outer orchestration needs **expected-source registries**, verified `COMPLETE_ZERO`, watermarks, and source reconciliation. Pure functions only inspect **the receipts handed to them**; they cannot detect missing upstream deliveries.

Similarly, on same-revision content conflicts, the code throws `KEY_PAYLOAD_CONFLICT`. Real data-quality orchestrators must capture the conflict, persist durable evidence, quarantine or raise an incident, and **never pick an arbitrary winner**.

## 17. Java 17+: Reproducible Metamorphic Tests

### 17.1. Testing Exact Retries, Shuffles, Revisions, and Idempotency

Place the code below in `PaymentMetamorphicChecks.java` alongside `PaymentFixtureTransformer` to run `main` using Java 17 and the standard library only. Assertions use explicit `check` calls, **independent of Java's `-ea` assertion flag**.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;

public final class PaymentMetamorphicChecks {
    private PaymentMetamorphicChecks() {}

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void sameBusinessProjection(
            PaymentFixtureTransformer.Output first,
            PaymentFixtureTransformer.Output second,
            String testName) {
        check(first.accepted().equals(second.accepted()),
                testName + " changed accepted records");
        check(first.quarantined().equals(
                second.quarantined()),
                testName + " changed quarantine");
    }

    public static void main(String[] args) {
        List<PaymentFixtureTransformer.Raw> raw =
                PaymentFixtureTransformer.fixture();
        var base = PaymentFixtureTransformer.transform(raw);

        check(base.physicalReceipts() == 8,
                "Wrong physical receipt count");
        check(base.distinctEventVersions() == 7,
                "Wrong event version count");
        check(base.currentEventKeys() == 6,
                "Wrong current event count");
        check(base.accepted().size() == 4,
                "Wrong accepted count");
        check(base.quarantined().size() == 2,
                "Wrong quarantine count");
        check(base.exactRetryReceipts() == 1,
                "Wrong retry count");

        check(Collections.disjoint(
                    base.accepted().keySet(),
                    base.quarantined().keySet()),
                "Same event in two terminal routes");
        check(base.accepted().size()
                + base.quarantined().size()
                == base.currentEventKeys(),
                "Current events lost or multiplied");

        long vnd = base.accepted().values().stream()
                .filter(x -> "VND".equals(x.currency()))
                .mapToLong(
                    PaymentFixtureTransformer.Accepted::amountMinor)
                .sum();
        long usd = base.accepted().values().stream()
                .filter(x -> "USD".equals(x.currency()))
                .mapToLong(
                    PaymentFixtureTransformer.Accepted::amountMinor)
                .sum();
        check(vnd == 13000L && usd == 7200L,
                "Currency-specific amount mismatch");

        // MR1: permutation invariance under approved
        // revision/dedup semantics.
        List<PaymentFixtureTransformer.Raw> shuffled =
                new ArrayList<>(raw);
        Collections.shuffle(shuffled, new Random(37));
        var reorder = PaymentFixtureTransformer.transform(
                shuffled);
        sameBusinessProjection(base, reorder,
                "MR1_PERMUTATION");

        // MR2: an exact retry changes transport count,
        // not business current rows.
        PaymentFixtureTransformer.Raw old = raw.get(0);
        var retry = new PaymentFixtureTransformer.Raw(
                "r9", old.tenant(), old.source(),
                old.eventId(), old.revision(),
                old.operationType(), old.operationId(),
                old.amountMinor(), old.currency(),
                old.canonicalFingerprint(),
                old.businessDate(), old.sourceSnapshotId());
        List<PaymentFixtureTransformer.Raw> replay =
                new ArrayList<>(raw);
        replay.add(retry);
        var rerun = PaymentFixtureTransformer.transform(
                replay);
        sameBusinessProjection(base, rerun,
                "MR2_EXACT_RETRY");
        check(rerun.physicalReceipts() == 9,
                "Retry did not add a receipt");
        check(rerun.exactRetryReceipts() == 2,
                "Retry count must increase");

        // MR3: correction is NOT an exact retry:
        // authorized source revision 3 changes E104.
        var corrected = new PaymentFixtureTransformer.Raw(
                "r10","A","PAYMENT_GATEWAY_A",
                "E104",3,"CAPTURE","OP104",
                7500L,"USD","F104-R3",
                old.businessDate(),
                old.sourceSnapshotId());
        List<PaymentFixtureTransformer.Raw> newRevision =
                new ArrayList<>(raw);
        newRevision.add(corrected);
        var next = PaymentFixtureTransformer.transform(
                newRevision);
        var key = new PaymentFixtureTransformer.EventKey(
                "A","PAYMENT_GATEWAY_A","E104");
        check(next.accepted().get(key).revision() == 3,
                "Correction revision was ignored");
        check(next.accepted().get(key).amountMinor() == 7500L,
                "Correction amount was ignored");
        check(!base.accepted().equals(next.accepted()),
                "Correction should change current output");

        // MR4: same event/revision but different payload
        // must NOT silently choose a winner.
        List<PaymentFixtureTransformer.Raw> conflicting =
                new ArrayList<>(raw);
        conflicting.add(
            new PaymentFixtureTransformer.Raw(
                "r11","A","PAYMENT_GATEWAY_A",
                "E100",1,"CAPTURE","OP100",
                12000L,"VND","F100-CONFLICT",
                old.businessDate(),old.sourceSnapshotId()));
        boolean foundConflict = false;
        try {
            PaymentFixtureTransformer.transform(conflicting);
        } catch (IllegalStateException e) {
            foundConflict = e.getMessage().startsWith(
                    "KEY_PAYLOAD_CONFLICT:");
        }
        check(foundConflict,
                "Same revision payload conflict was hidden");
        System.out.println(
                "Fixture + four metamorphic checks passed");
    }
}
~~~

**Notes:**

- `Collections.shuffle(...,new Random(37))` applies a fixed-seed shuffle; tests do not depend on `HashMap` iteration order since `Map.equals` compares keys and values.
- `sameBusinessProjection` intentionally excludes physical counts: exact retries **must** increment receipt counts.
- Correction E104 rev3 **must change output**, rather than wrongly imposing the "output invariant" relation of exact retries.
- Same-key/same-revision conflicts must **raise an error/quarantine**, never resolved arbitrarily by `MAX(updated_at)`.
- `main` touches neither Kafka nor databases; this is a **property check on a pure reference model**, not proof of external side-effect idempotence.

### 17.2. Idempotent Normalization

A currency code canonicalizer might be defined as:

~~~java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;

public final class CurrencyNormalizer {
    private CurrencyNormalizer() {}

    public static String normalize(String raw) {
        Objects.requireNonNull(raw);
        String nfc = Normalizer.normalize(
                raw, Normalizer.Form.NFC);
        return nfc.strip().toUpperCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        String first = normalize(" vnd ");
        String second = normalize(first);
        if (!first.equals("VND")
                || !first.equals(second)) {
            throw new AssertionError(
                    "Normalization idempotence failed");
        }
        // Only canonicalize surface form; validate currency domain
        // in a dedicated rule (VND/USD/... per contract).
    }
}
~~~

**Limitation:** uppercasing and trimming are safe only when the **source contract** treats currency codes as case/whitespace-insensitive. For personal names, legal entity names, or case-sensitive IDs, such transforms corrupt data. `normalize(normalize(x))=normalize(x)` is necessary yet **insufficient** to prove a canonicalizer works: a function returning `""` is also idempotent while destroying information.

### 17.3. Property-Based Testing: Generating Many Cases Beyond One Fixture

Instead of relying solely on three fixed cases, generate many inputs **within a well-defined domain**:

~~~text
Generator preconditions:
  tenant/source/event_id nonempty
  source revision >= 1
  unique logical key per generated new event
  exact retry keeps identical semantic fields
  currency in allowed set for valid cases
  operation amount matches type
  source snapshot fixed

For each generated fixture:
  base = T(input)
  permuted = T(shuffle(input))
  duplicated = T(input + exact_retry(one event))

Assertions:
  base.accepted == permuted.accepted
  base.quarantine == permuted.quarantine
  base.accepted == duplicated.accepted
  base.quarantine == duplicated.quarantine
  duplicated.physicalReceipts = base.physicalReceipts+1
  distinct event keys unaffected
~~~

**Always persist random seeds and shrinking/minimal counterexamples** so failures reproduce. Generators producing only "clean" cases miss NULL/missing/cross-tenant/revision-conflict defects; design separate generators for **invalid/edge cases** rather than accidentally violating preconditions of the relation under test.

### 17.4. Java Formula for Bag Equality Checks

When outputs must preserve multiplicity, do not use `Set.equals`. Compute a frequency map:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class BagAssertions {
    private BagAssertions() {}

    public static <T> Map<T, Long> frequencies(
            List<T> values) {
        Map<T, Long> counts = new HashMap<>();
        for (T value : values) {
            if (value == null) {
                throw new IllegalArgumentException(
                        "BAG_NULL_KEY");
            }
            counts.merge(value, 1L, Math::addExact);
        }
        return Map.copyOf(counts);
    }

    public static <T> void requireSameBag(
            List<T> expected, List<T> observed) {
        if (!frequencies(expected).equals(
                frequencies(observed))) {
            throw new AssertionError(
                    "BAG_MULTIPLICITY_MISMATCH");
        }
    }
}
~~~

This helper suits **transformations requiring bag equality**, not deduplication or aggregations where output multiplicity intentionally differs from input. Because `Map.copyOf` rejects null keys, the code **rejects explicit NULLs** with `BAG_NULL_KEY`; real pipelines must separate **missing/invalid identity** from contract-permitted NULL keys without silently casting NULL to dummy strings.

## 18. Designing Tests Across the Six Data Quality Dimensions

A transformation can pass every schema/format test while still failing correctness, completeness, or timeliness. When designing input–output relationships, map each relation to a **quality dimension, impact level, and evidence source**.

| Dimension | Relationship to Check | Example |
| --- | --- | --- |
| **Completeness** | Every eligible key in the source snapshot reaches accepted or authorized quarantine/reject. | `E105` missing currency is quarantined, never dropped. |
| **Validity** | Outputs conform to data types, enums/domains, and structural constraints. | CAPTURE amount > 0, supported currency. |
| **Accuracy** | Per-key canonical values/sums reconcile against authoritative sources. | E104 rev2 = 7,200 USD; VND sum = 13,000. |
| **Consistency** | Foreign keys, temporal validity, header–line totals, and cross-asset snapshots align. | Order–customer join neither multiplies nor drops keys. |
| **Uniqueness** | Output identity is unique; exact retries create no extra business rows/effects. | r1/r2 → single current E100. |
| **Timeliness** | Event time, readiness time, and window deadlines obey policy without fake backfill edits. | Late parents or settlement corrections follow restatement paths. |

### 18.1. Separating Record Checks from Dataset Checks

**Record-level assertions:** positive amounts, non-null currency, selected revision, customer valid as-of, same-key fields preserved.

**Dataset-level assertions:** expected source coverage, missing/extra keys, uniqueness, totals by currency, aggregate fanout, lateness distribution, quarantine backlog.

**Pipeline-level assertions:** input snapshot committed, mandatory checks complete, idempotent publish, zero duplicate side effects, privacy suppression, and rollback readiness.

Passing record-level checks on all **received records** will not catch an upstream `BANK_SETTLEMENT` source **failing to arrive entirely**; independent required-source registries/manifests and calendars are essential.

### 18.2. Denominators Must Reflect Expected Sources

Suppose the source manifest expects 10,000 payment IDs while the pipeline sees 9,900 IDs, plus 100 exact retry receipts and 50 quarantined current events:

~~~text
expected logical IDs       = 10,000
observed distinct IDs      =  9,900
physical receipts          = 10,000
quarantined current IDs    =     50
accepted current IDs       =  9,850
missing logical IDs        =    100
keyset coverage            =  99.00%
usable coverage            =  98.50%
~~~

**Never use physical_receipts/expected_ids = 100%** to claim completeness. Exact retries cannot fill in for missing expected IDs. If the expected source manifest is missing or pending, the denominator is **unreliable** → report `INCOMPLETE_EXPECTATION/UNKNOWN` instead of substituting observed counts to display 100%.

### 18.3. Relationship Accuracy Must Never Be Masked by Overall Scores

A data product with 99.99% accepted records yet **one confirmed duplicate payment capture** must still be stopped by a hard gate. Weighted scores/averages never substitute for:

- Critical per-operation uniqueness.
- Source snapshot completeness.
- Mandatory checker execution coverage.
- Approved privacy/consent restrictions.
- Publish/side-effect idempotence.

## 19. Test Outcome Taxonomy with Three Measurement States and Final Decisions

### 19.1. Do Not Call Every Anomaly a Data FAIL

| Scenario | Measurement State | Outcome | Release |
| --- | --- | --- | --- |
| Keyset compared cleanly; zero missing/extra. | COMPLETE | PASS | Conditional, depends on remaining gates. |
| Keyset mismatch with authoritative source evidence complete. | COMPLETE | FAIL | Blocked when rule is mandatory. |
| Expected manifest not yet final. | PENDING | UNKNOWN | Held pending finalization. |
| Database checker timed out. | CHECK_ERROR | UNKNOWN | Blocked for mandatory rules. |
| Oracle/reference snapshot missing. | CHECK_ERROR or UNVERIFIABLE | UNKNOWN | Never infer PASS. |
| Test halted early after confirming a missing key. | PARTIAL_WITH_CONFIRMED_VIOLATION | FAIL for confirmed violation. | Blocked; full profile incomplete. |
| Rule inapplicable per proven business condition. | COMPLETE | NOT_APPLICABLE | Per policy; never abuse to skip rules. |
| Input suppressed under governance. | COMPLETE for privacy decision | SUPPRESSED | Blocked from use despite passing data checks. |

**Measurement state differs from data quality decision.** A threshold breach can be confirmed early even when profiling stops short; a checker outage does not prove data is defective. Comparing results across runs requires identical policy/source snapshots or documenting baseline shifts.

### 19.2. Evidence Record for a Failed Check

~~~json
{
  "testCaseId": "DQ-TRANSFORM-PERKEY-001",
  "testRunId": "test-run-20261210-01",
  "assetId": "payment_settlement_daily",
  "tenantId": "A",
  "sourceSystem": "PAYMENT_GATEWAY_A",
  "businessDate": "2026-12-09",
  "inputSnapshotId": "PAY-SNAP-09",
  "outputSnapshotId": "CURATED-SNAP-09-v2",
  "transformationVersion": "payment-etl/2.4",
  "rulePolicyVersion": "DQ-PAY-v3",
  "oracleVersion": "oracle-pay/1",
  "expectedGrain": "(tenant,source,event_id)",
  "measurementState": "COMPLETE",
  "outcome": "FAIL",
  "reasonCode": "PER_KEY_AMOUNT_MISMATCH",
  "eventRef": "secure-ref:events/E100",
  "expectedAmountMinor": 10000,
  "observedAmountMinor": 9900,
  "currency": "VND",
  "evidenceRef": "secure-ref:evidence/run01/E100",
  "evaluatedAt": "2026-12-10T04:30:00Z"
}
~~~

**Illustrative data only.** Avoid placing PII, payment secrets, or raw payloads inside audit events or metrics. `eventRef` should be an access-controlled opaque identifier; source and output snapshots must remain immutable and traceable as-of evaluation time.

### 19.3. Results Must Separate Defects from Check Executions

One event failing 3 rules can emit:

~~~text
logical failed events = 1
rule failures         = 3
test executions       = 3
~~~

Do not report "3 bad events" when only 1 event failed. Rerunning a test 10 times increases attempts, yet invalid business logical keys must not multiply tenfold. Dashboards should track:

~~~text
expected_rule_executions
completed_rule_executions
failed_rule_executions
check_error_rule_executions
distinct_affected_business_keys
distinct_quarantine_cases
retry_attempts
source_manifest_coverage
~~~

### 19.4. Gates Based on Mandatory Checks and Source Readiness

Publishing a data product requires confirming at minimum:

1. Expected source registries/manifests for mandatory sources have complete evidence.
2. Input/output snapshots and transformation versions are locked.
3. Expected mandatory rules produced complete **results**, with none missing due to silent runner drops.
4. Zero unresolved confirmed hard-gate violations remain.
5. Counts and values reconcile by exact grain, currency, time window, and intended usage.
6. Defective records follow an audited disposition with evidence rather than disappearing silently.
7. Privacy/consent/suppression rules impose no blocks.
8. Publication and external business effects pass verified idempotence/transaction protocols.

If any mandatory oracle fails to execute, the verdict must be `RELEASE_BLOCKED_CHECK_ERROR` or `INCOMPLETE_VERIFICATION`; never let passing scores on remaining rules force publication.

## 20. Integrating Testing into CI, Batch, and Streaming

### 20.1. Cost-Aware Testing Pyramid

| Layer | Cadence | Practice | Goal |
| --- | --- | --- | --- |
| Unit / golden fixture | Every commit | Java pure functions, tens to hundreds of cases. | Catch logic and contract bugs. |
| Property / metamorphic | Frequent CI | Random seeds, shuffle/retry/partition transforms. | Uncover unenumerated edge cases. |
| SQL integration | Build / staging | PostgreSQL schemas, joins, dedup, queries. | Catch dialect, constraint, and snapshot bugs. |
| Pipeline smoke | Post-deploy | Bounded test events and output/hold paths. | Catch config, topic, and schema mismatches. |
| Batch reconciliation | Every batch | Required manifests, source keysets, control totals. | Lock completeness/accuracy before publish. |
| Stream verification | Window / epoch checkpoint | Dedup, watermarks, late events, offset/source coverage. | Ensure trustworthy streaming state. |
| Production monitoring | Continuous | DQ rule coverage, drift, incidents, side effects. | Detect post-release issues. |

**Green CI never proves production data is complete.** Code working on fixtures still relies on source manifests and heartbeats to detect an upstream source dropping out in production.

### 20.2. Separating Test Determinism from Live Runtime Execution

When executing metamorphic tests:

- Pin transformation build, rule policy, reference snapshot, timezone, locale, and seed.
- Avoid `now()`, unseeded `random()`, live network state, or implicit `ORDER BY` in pure reference tests.
- When business logic depends on time, **inject a clock** and test at multiple meaningful timestamps.
- For CDC/event-time windows, test **on-time**, **late within grace**, and **late past deadline** separately.
- For concurrent streaming sinks, run integration tests for redeliveries, races, and idempotence beyond pure functional equality.
- Save input fingerprints and minimal counterexamples for reproduction.

### 20.3. Mutation Suite Measuring Test Sensitivity

A trustworthy test suite must **FAIL when corresponding bugs are injected**:

| Simulated Mutation | Which Test Must Catch It? |
| --- | --- |
| Drop E104, add X999 to keep row count unchanged. | Missing/extra keyset checks. |
| Offset E100 amount −100 and E102 amount +100. | Per-key amount correctness. |
| Emit E100 twice after source retry. | Output uniqueness, business operation deduplication. |
| Pick E104 revision 1 instead of revision 2. | Source revision selection. |
| Drop tenant predicate from customer join. | Join fanout / cross-tenant isolation. |
| Route E105 missing currency to ACCEPT. | Domain validity and decision partition. |
| Drop E103 without quarantine. | Decision coverage. |
| Turn all check errors into PASS. | Mandatory evaluation / measurement coverage. |
| Overwrite event time with current output timestamp. | Event-time / timeliness assertions. |
| Disable suppression rule during replay. | Privacy / permission gate. |
| Update source snapshot midway between two queries. | Snapshot / version consistency. |
| Call external capture with a fresh token on every retry. | Business operation ledger / integration tests. |

Mutation testing reveals whether tests are **sensitive to the defects they are meant to block**. A test checking only `COUNT(output)>0` misses almost every mutation above.

### 20.4. Do Not Hide Weak Oracles Behind "Many Tests"

10,000 random cases asserting only `output_count≥0` are far weaker than one thorough per-key golden test. When building a suite:

1. Author the **data transformation contract** first.
2. Specify **identity grain** and expected sources.
3. Choose the strongest valid oracle: per-key > keyset > count, wherever evidence supports it.
4. Add metamorphic relations with explicit preconditions.
5. Add negative tests and error-state tests.
6. Verify observability, side effects, and full source completeness.
7. Hunt for **surviving mutations** to harden the suite.

## 21. Managing Snapshots, Time, and Policy Changes During Re-Verification

### 21.1. Legitimate Source Snapshot Changes

If upstream updates E104 from 7,200 USD in revision 2 to 7,500 USD in revision 3, comparing v2 raw outputs against v3 expectations reports a mismatch even though v2 was **correct at time v2**. Maintain:

~~~text
verification_v2:
  input_snapshot = PAY-SNAP-09
  expected_current E104 revision 2, USD 7200
  output_snapshot = CURATED-v2

verification_v3:
  input_snapshot = PAY-SNAP-10
  expected_current E104 revision 3, USD 7500
  output_snapshot = CURATED-v3
~~~

Never silently overwrite historical expected fixtures; save a **new version** linked to correction provenance.

### 21.2. Rule Threshold Changes

A new policy might normalize `" vnd "` to VND where the old policy rejected it. If rejections fall post-deploy, upstream data hasn't necessarily **improved**; it may simply reflect **policy drift**.

Compare cleanly via either method:

- **Re-score the exact same input snapshot under both policy versions** and isolate the policy effect.
- **Hold policy version fixed** while comparing two source snapshots to isolate the data effect.

Never subtract two rates with different denominators, rules, and source scopes and call it an improvement.

### 21.3. Late Backfills and Historical SLAs

A payment unready before the Dec 09 deadline is backfilled on Dec 11:

~~~text
event_time              = 2026-12-09 23:59 +07:00
business_deadline       = 2026-12-10 08:00 +07:00
historical_as_of        = 2026-12-10 08:00 +07:00
old_ready               = false
backfill_ready_at       = 2026-12-11 09:00 +07:00
new_current_usable      = true
historical_SLA_on_time  = false (unchanged)
~~~

**Current completeness** can recover while **historical timeliness** stays FAIL. Never replace `ready_at` with `source_event_time`, nor count next-day corrections as ready the day before.

### 21.4. Replay Must Test Both Data State and Effect Ledgers

When a transformation writes only to curated tables, row equality after replay may suffice. When pipelines also send emails, trigger payments, or notify downstream systems, enforce:

~~~text
logical_event_id/revision stable
business_operation_id stable
transactional inbox/outbox or equivalent reliable handoff
provider idempotency token and reconciliation
effect_history_count per business operation
no silent retry of UNKNOWN_EFFECT
~~~

Kafka transactions over Kafka topics and consumer offsets **do not automatically make** PostgreSQL and external payment APIs atomic together. Business operation uniqueness must be verified at the relevant side-effect boundary.

## 22. PostgreSQL: Verifying Every Mandatory Check Executed

### 22.1. Start from the Expected Rule Registry, Not PASS Rows

~~~sql
WITH expected_rules(
    asset_id, policy_version, rule_id, mandatory
) AS (
    VALUES
        ('payments','DQ-PAY-v3','SOURCE_MANIFEST',TRUE),
        ('payments','DQ-PAY-v3','KEYSET',TRUE),
        ('payments','DQ-PAY-v3','PER_KEY_AMOUNT',TRUE),
        ('payments','DQ-PAY-v3','CURRENCY_TOTAL',TRUE),
        ('payments','DQ-PAY-v3','OPTIONAL_NOTE',FALSE)
),
observed_results(
    asset_id, policy_version, rule_id,
    measurement_state, outcome
) AS (
    VALUES
        ('payments','DQ-PAY-v3','SOURCE_MANIFEST',
         'COMPLETE','PASS'),
        ('payments','DQ-PAY-v3','KEYSET',
         'COMPLETE','PASS'),
        ('payments','DQ-PAY-v3','PER_KEY_AMOUNT',
         'CHECK_ERROR','UNKNOWN'),
        ('payments','DQ-PAY-v3','OPTIONAL_NOTE',
         'COMPLETE','PASS')
)
SELECT
    e.asset_id, e.policy_version, e.rule_id,
    COALESCE(o.measurement_state, 'MISSING_RESULT')
        AS measurement_state,
    COALESCE(o.outcome, 'UNKNOWN') AS outcome,
    CASE
        WHEN o.rule_id IS NULL THEN 'MISSING_RESULT'
        WHEN o.measurement_state <> 'COMPLETE'
            THEN 'INCOMPLETE_CHECK'
        WHEN o.outcome <> 'PASS'
            THEN 'NON_PASS_OUTCOME'
        ELSE 'VERIFIED_PASS'
    END AS verification_state
FROM expected_rules AS e
LEFT JOIN observed_results AS o
  ON o.asset_id = e.asset_id
 AND o.policy_version = e.policy_version
 AND o.rule_id = e.rule_id
WHERE e.mandatory = TRUE
ORDER BY e.rule_id;
~~~

Result:

~~~text
SOURCE_MANIFEST  COMPLETE     PASS       VERIFIED_PASS
KEYSET           COMPLETE     PASS       VERIFIED_PASS
PER_KEY_AMOUNT   CHECK_ERROR  UNKNOWN    INCOMPLETE_CHECK
CURRENCY_TOTAL   MISSING_RESULT UNKNOWN  MISSING_RESULT
~~~

**Do not release** even though two other rules passed. `CHECK_ERROR` is not a confirmed data FAIL, yet an incomplete mandatory check blocks concluding `all_tests_passed`.

### 22.2. Record Both Source and Intended Usage

Rule `OPTIONAL_NOTE` may be optional for exploratory analytics yet mandatory in another contract; `PER_KEY_AMOUNT` may be critical for settlement. Production registries should capture:

~~~text
tenant / source / asset / intended_usage
policy_version / effective_from / rule_id
mandatory / severity / hard_gate
applicability_condition / allowed_NA
reference_snapshot_dependency
expected_result_count / timeout_policy
owner / approval / evidence requirements
~~~

Do not evaluate policy using **rerun wall-clock time** and assume that was the active policy when yesterday's data published. Pin **policy version and as-of** for reproducibility.

### 22.3. Early-FAIL Tests Must Still Record Partial Profiles

If SQL scans 1 million current IDs and hits a key conflict at row 100, the test can **halt early to block release**. Concluding `KEY_PAYLOAD_CONFLICT=FAIL` is justified, provided you log:

~~~text
measurement_state = PARTIAL_WITH_CONFIRMED_FAIL
first_failure_key = secure-ref:key/E100
processed_rows = 100
source_total_rows = UNKNOWN/manifest-based
all_conflicts_enumerated = false
~~~

Never record `conflict_count=1` as the total conflicts across 1 million IDs when scanning stopped at one failure. Report `observed_at_least_1` and schedule a full scan/incident triage with proper authorization.

## 23. SQL: Detecting Silent Sources Invisible to Record Tests

Suppose a report requires `PAYMENT_GATEWAY_A` and `BANK_SETTLEMENT`, yet raw fixtures contain only the gateway:

~~~sql
WITH required_sources(
    tenant_id, source_system, business_date
) AS (
    VALUES
        ('A','PAYMENT_GATEWAY_A',DATE '2026-12-09'),
        ('A','BANK_SETTLEMENT',DATE '2026-12-09')
),
receipt_sources AS (
    SELECT
        tenant_id, source_system, business_date,
        COUNT(*) AS physical_receipts
    FROM dq_fixture_raw
    GROUP BY tenant_id, source_system, business_date
)
SELECT
    e.tenant_id, e.source_system,
    e.business_date,
    COALESCE(o.physical_receipts, 0)
        AS observed_physical_receipts,
    CASE
        WHEN o.tenant_id IS NULL
            THEN 'NO_RECEIPTS_NEEDS_MANIFEST'
        ELSE 'RECEIPTS_SEEN_NEEDS_COMPLETENESS_CHECK'
    END AS preliminary_state
FROM required_sources AS e
LEFT JOIN receipt_sources AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date;
~~~

`BANK_SETTLEMENT` reports `NO_RECEIPTS_NEEDS_MANIFEST`, which is **not automatically "source defective"**. If the source provides a `COMPLETE` manifest with expected count=0 and output is empty, that is valid `COMPLETE_ZERO`. Without a manifest or sufficient watermark, status is **MISSING_MANIFEST/PENDING/UNKNOWN** per contract, never 100% completeness.

External sources may deliver Dec 09 business-date events on Dec 10; never GROUP BY `ingested_at::date` alone to judge business-period completeness. Use **business event time** and expected scope from the source.

## 24. Metrics and Dashboards Specific to Transformation Testing

| Metric | Numerator / Denominator / Unit | Pitfall |
| --- | --- | --- |
| `expected_source_count` | Required source scopes in registry. | Absent sources leave zero raw rows. |
| `source_manifest_verified_count` | Required sources with reconciled COMPLETE manifest. | Receiving receipts does not prove COMPLETE. |
| `physical_receipts` | Transport receipt count. | Retries ≠ business events. |
| `distinct_source_event_versions` | Distinct (tenant,source,event,revision). | Current events can be fewer due to revisions. |
| `current_logical_event_count` | Distinct current keys. | Not interchangeable with business operation count. |
| `accepted_event_count` | Current event keys in curated. | Can rise from source revisions, not just loads. |
| `quarantine_event_count` | Distinct cases/events per policy. | One event can trigger multiple findings. |
| `missing_current_key_count` | \(|E\setminus O|\) per expected contract. | Without an expected baseline, UNKNOWN. |
| `extra_current_key_count` | \(|O\setminus E|\). | May indicate wrong scope or tenant leak. |
| `duplicate_current_key_count` | Keys with multiplicity > 1. | Never let total row count hide duplicates. |
| `per_key_mismatch_count` | Matched keys with field mismatches. | Aggregate sums can match despite per-key bugs. |
| `total_delta_by_currency` | Observed−expected minor units per currency/scope. | Never combine USD + VND. |
| `mandatory_check_coverage` | Completed mandatory executions / expected executions. | Checker outages falsely depress FAIL rates. |
| `metamorphic_relation_pass_rate` | Complete PASS relations / complete precondition-valid relations. | Exclude UNKNOWN yet still report UNKNOWN count. |
| `mutation_kill_rate` | Relevant mutants caught / relevant mutants run. | Equivalent mutants are not missed bugs. |
| `replay_duplicate_effects` | Confirmed business operations with repeated side effects. | Needs provider/ledger evidence. |
| `current_snapshot_skew_count` | Input/reference/output comparisons skewed as-of. | Produces false mismatches. |
| `release_blocked_count` | Outputs stopped by mandatory/critical gates. | High PASS scores cannot override hard gates. |
| `historical_sla_breaches` | Events unready by historical deadline. | Late backfills must never erase breaches. |

### 24.1. State Units Explicitly When Reporting "Error Rates"

Suppose 10,000 business events are expected, 9,800 are observed, 50 are quarantined, and 20 hit checker errors:

~~~text
keyset_coverage = 9,800 / 10,000 = 98%
observed_quarantine_rate = 50 / 9,800 ~ 0.510%
checker_error_events = 20
source completeness = depends on manifest/source registry
~~~

Never fold the 20 checker errors into **confirmed invalid**; nor call 50/9,800 the rate over total **expected** if measuring over observed eligible events. Rates require **as-of, policy, denominator grain, and coverage state**.

### 24.2. Good Dashboards Surface Mismatch Root Causes

A `DATA_QUALITY` dashboard should slice by:

~~~text
asset_id / intended_usage / tenant / source
business_date / input_snapshot_id / output_snapshot_id
transformation_version / policy_version / oracle_version
reference_snapshot_id / canonicalization_version
comparison_type / failure_reason_code / severity
measurement_state / outcome / profile_complete
expected_count / observed_count / missing / extra
currency / amount_type / control_total_delta
error_owner / incident_id / remediation_state
~~~

Never expose raw customer PII or payment secrets in metric labels. Link instead to **access-controlled opaque evidence refs** with viewer audit logs.

## 25. Common Test Design Mistakes

| Mistake | Why Wrong | Fix |
| --- | --- | --- |
| Checking schema validity only. | Misses lost keys and wrong amounts. | Verify keysets, values, aggregates, business gates. |
| Asserting source row count = output row count. | Dedup/filter/join legitimately changes row counts. | Match relations to operation/grain. |
| Declaring PASS when expected count = observed count. | Missing and extra keys cancel out. | Two-way set comparison plus duplicate checks. |
| Checking aggregate sums only. | +100 and −100 offsets cancel. | Compare per-key and group/snapshot totals. |
| Running `DISTINCT` before every check. | Masks multiplicity and source conflicts. | Count raw/versions/canonical duplicates first. |
| Using `EXCEPT` and thinking bag was checked. | `EXCEPT` drops multiplicity. | Group multiplicities / `EXCEPT ALL` where needed. |
| Picking winners by last-arrival. | Ingest order isn't source authority. | Verified revision/valid-time/precedence policies. |
| Running shuffle tests on arrival-order contracts. | Wrong preconditions. | Test ordering semantics instead of forcing invariance. |
| Splitting partitions, deduping each, and concatenating. | Duplicates/revisions multiply across partitions. | Merge state globally by business key. |
| Using `source_current` as oracle while output shares the bug. | Circular oracle, false PASS. | Independent references or approved fixtures. |
| Comparing runs with mismatched policies/snapshots unversioned. | False regressions/improvements. | Pin baseline or re-score cleanly. |
| INNER JOINing expected–actual to compare fields. | Missing keys vanish from the join. | FULL OUTER / anti-join + field checks. |
| Using SQL `NOT IN` with nullable keys. | NULL yields UNKNOWN, hiding missing keys. | `NOT EXISTS` plus invalid identity rules. |
| Replacing NULL amounts via `COALESCE(...,0)`. | Unknown masquerades as accurate zero. | Nullable outcomes and UNKNOWN states. |
| Mixing currencies in sums. | Totals become meaningless. | Partition by currency and apply FX rules. |
| Floating-point equality on rounded amounts. | Causes false fails or false passes. | NUMERIC/minor units, approved rounding/tolerance. |
| Skipping remaining checks after one FAIL, reporting 100% coverage. | Hides CHECK_ERROR / missing results. | Expected rule registry and partial measurement states. |
| Treating checker timeouts as data FAILs. | Confuses bad data with unmeasured data. | Separate CHECK_ERROR / HOLD paths. |
| Failing to observe completely silent sources. | Zero rows exist to inspect. | Required-source manifests / heartbeats. |
| Checking only row count in metamorphic tests. | Duplicates or wrong amounts keep equal counts. | Compare canonical business projections. |
| Unseeded random generators. | Failures cannot reproduce. | Pin seeds and minimal counterexamples. |
| Relying on SQL implicit row order. | Unordered queries are unstable. | Compare sets/maps; sort where contracts require. |
| Treating rerun row equality as proof against double-charges. | External side effects can still repeat. | Operation ledger / provider reconciliation. |
| Running negative mutation tests against live payments. | Risks real financial damage. | Staging / isolated fixtures and mocks. |
| Relaxing policies unreviewed to make tests PASS. | Covers up upstream bugs. | Versioning/approval separating data vs. policy effects. |
| Deleting quarantine records after corrections. | Erases audit trail and point-in-time reasons. | Issue new evaluation/decision versions with retention. |
| Ignoring source erasure requests on replay. | Reintroduces forbidden data. | Privacy/suppression gate prior to reprocess/publish. |
| Treating passing CI tests as production DQ clearance. | Live traffic/manifests can still fail. | Runtime reconciliation and release gates. |

## 26. Step-by-Step Transformation Relation Design Workflow

### Step 1: Write the Business Contract in Testable Statements

For example:

> "Every valid current logical payment must appear exactly once in settlement output; carry the source-approved revision; have amount/currency matching authoritative data; every invalid record must have a quarantine case and evidence."

### Step 2: Define Identity and Scope

~~~text
identity = tenant + source + event_id
revision = source-authorized source_revision
period = business_date per source contract
snapshot = source manifest and immutable input ID
usage = settlement_daily
~~~

Never write tests before determining whether source event IDs are unique across tenants and revisions.

### Step 3: Separate Transformation Mapping from Allowed Loss/Expansion

| Operation | Allowed Change | Must Never Happen |
| --- | --- | --- |
| Normalize | Contract-approved casing/spacing, canonical forms. | Merging two distinct IDs. |
| Filter | Exclude per explicit predicate; audit if required. | Dropping eligible keys. |
| Dedup | Collapse exact retries. | Collapsing independent events. |
| Latest revision | Retain current winner; preserve history. | Overwriting newer revisions with older ones. |
| Join many-to-one | Enrich each row with one customer. | Unintended fanout or unapproved row loss. |
| Aggregate | Grouped counts/sums at exact grain. | Double counting, cross-currency summation. |
| Quarantine | Isolate invalid records with reasons/evidence. | Vanishing events or appearing in both routes. |

### Step 4: Choose the Strongest Available Oracle

Where independent expected values exist, use **per-key equality**. Where only source manifests and mapping rules exist, use keysets, multiplicity, and control totals. When exact expected outputs are unknown, add metamorphic relations — **never claiming they constitute absolute proof**.

### Step 5: Write Preconditions and Mutations

Example for "adding an exact retry leaves output unchanged":

~~~text
Preconditions:
  event key/revision/fingerprint identical
  same source snapshot/policy
  no new business operation introduced
  sink supports dedup/idempotent business identity

Input mutation:
  add new receipt with same logical event version

Expected:
  physical count +1
  current business projection unchanged
  quarantine cases unchanged
  no new external business effects
~~~

### Step 6: Execute Across Multiple Layers

Unit → property → SQL integration → pipeline integration → production snapshot reconciliation. When a test fails, capture **first mismatch key**, missing/extra counts, source/output snapshots, rule/version, and owner.

### Step 7: Publish Only When Mandatory Verification Completes

If a checker errors out or a source manifest is missing, the verdict must be **INCOMPLETE/RELEASE_BLOCKED**, never flipped to PASS or stripped from denominators. For critical side effects, require additional source/operation evidence before release.

## 27. Boundary Test Case Catalog

Execute the cases below at the appropriate layers: **unit/pure function**, **SQL integration**, **pipeline retry/replay**, and **expected source snapshot reconciliation**. Never assert solely that a job exited with code 0. Record **expected/actual grain, snapshot, rule version, preconditions, and reason codes on FAIL**.

| Case | Scenario / Input Mutation | Expected Result |
| --- | --- | --- |
| **T01** | Payment fixture with 8 receipts, one retry, E104 rev2. | 7 source event versions, 6 current IDs, 4 accepted, 2 quarantined. |
| **T02** | Append exact retry E100/r1 under a new receipt ID. | Physical count +1, logical accepted/quarantine unchanged. |
| **T03** | Append 100 exact retries of one event. | Deduplicate by event/revision; never emit 100 business effects. |
| **T04** | E100/r1 shares key yet differs in amount/fingerprint. | KEY_PAYLOAD_CONFLICT; no arbitrary winner selection. |
| **T05** | Authoritative E104 revision 3 amount 7,500 USD. | Current E104 selects rev3 and amount 7,500; history retains rev1/2. |
| **T06** | Late backfill of revision 1 after rev3 became current. | Current never overwrites backward. |
| **T07** | NULL or blank source event ID. | INVALID_IDENTITY/hold/quarantine, never collapse all NULLs into one event. |
| **T08** | Tenants A and B share identical event ID. | Separate namespaces; no false dedup or cross-tenant join. |
| **T09** | Expected source snapshot S1 vs. observed output from S2. | INVALID_CONTEXT; do not compare as same baseline. |
| **T10** | Wrong business date in output despite matching event ID. | Per-key/scope mismatch. |
| **T11** | E103 CAPTURE amount 0 promoted to accepted. | Non-positive capture validity FAIL. |
| **T12** | E105 missing currency dropped without quarantine. | Missing decision / eligible input coverage FAIL. |
| **T13** | E105 missing currency carries source amount 3,000. | Never default missing currency to VND; quarantine required. |
| **T14** | Expected {A,B,C,D}, output {A,B,C,X}. | Counts both equal 4 yet missing D / extra X, 75% keyset coverage. |
| **T15** | Accepted output holds two rows sharing a logical key. | Duplicate current event violation, even if total count matches accidentally. |
| **T16** | Expected event IDs equal observed IDs while receipt multiplicity differs. | Keyset PASS; bag equality applies only if mandated by contract. |
| **T17** | Expected input amount NULL because source hasn't supplied it. | UNKNOWN/INCOMPLETE_EXPECTATION, no `COALESCE 0`. |
| **T18** | E100 amount reduced by 100 in output. | Per-key mismatch even if all other fields match. |
| **T19** | E100 currency flipped VND→USD keeping amount unchanged. | Currency / per-key correctness FAIL. |
| **T20** | E100 −100, E102 +100 keeping VND sum unchanged. | Per-key test FAILs; aggregate-only falsely PASSes. |
| **T21** | Per-line rounding vs. post-sum rounding. | Test per business rounding contract; never equate blindly. |
| **T22** | FX rate snapshot updates between two runs. | Do not compare as identical reference; bind conversion version. |
| **T23** | Refund amount stored positive when contract mandates signed negative. | Per-key operation/amount semantics FAIL. |
| **T24** | Order has 3 lines, 2 discounts/line; flattened join emits 6 rows. | Count line_count=3, never report 6 order lines. |
| **T25** | Customer join omits `tenant_id`. | Catches cross-tenant fanout or false match. |
| **T26** | Overlapping SCD customer validity intervals. | Order joins two parents → fanout FAIL. |
| **T27** | Required customer reference missing completely. | Referential integrity FAIL/hold, never drop order silently. |
| **T28** | LEFT JOIN preserves parent with NULL child. | Row count can be 1 while matched-child count=0. |
| **T29** | INNER JOIN checks output only while parent is missing. | Missing expected order key caught via anti-join. |
| **T30** | Input bag {A,A,B}, output bag {A,B}. | Equal sets yet bag mismatch; PASS only if transformation deduplicates A. |
| **T31** | `SELECT` without `ORDER BY` returns rows in shifted order. | Not a business data mismatch when output is a set. |
| **T32** | Fixed-seed shuffle of input receipts. | Business projection unchanged for order-independent transforms. |
| **T33** | Pipeline enforces first-arrival-wins per contract. | Do not impose shuffle invariance violating preconditions. |
| **T34** | E104 rev1 and rev2 land on different partitions; deduped separately then concatenated. | Enforce global merge revision policy, never retain two current rows. |
| **T35** | Append high-scoring item to top-100. | Old items can be evicted; monotonicity inapplicable. |
| **T36** | Normalize currency twice. | `N(N(x))=N(x)`. |
| **T37** | Canonicalizer returns `""` for every ID. | Idempotent yet invalid; caught by golden/domain properties. |
| **T38** | JSON whitespace/key order shifts with semantics intact. | Canonical business projections match; raw hashes may differ. |
| **T39** | Raw JSON holds duplicate keys prior to parsing. | Parser-level duplicate detection per contract; JSONB can lose evidence. |
| **T40** | Missing field changed to explicit null. | Not automatically equivalent if null/presence policies differ. |
| **T41** | Normalization collapses two case-sensitive IDs into one. | False merge / uniqueness violation. |
| **T42** | Filter `status=PAID` accidentally drops all rows. | One-sided output validity PASSes; missing-key test FAILs. |
| **T43** | Append one new valid event to append-only aggregate. | Count +1, sum +amount when preconditions hold. |
| **T44** | CDC tombstone deletes a current entity. | Current set shrinks; do not apply append monotonicity. |
| **T45** | Reference snapshot updates mid-join. | Snapshot skew; verification INCOMPLETE/FAIL_CONTEXT. |
| **T46** | Amount checker times out. | CHECK_ERROR/UNKNOWN, neither confirmed invalid nor PASS. |
| **T47** | Mandatory CURRENCY_TOTAL rule produces no result. | MISSING_RESULT, block release. |
| **T48** | Required BANK_SETTLEMENT has zero receipts and no manifest. | MISSING_MANIFEST/UNKNOWN, do not declare source complete. |
| **T49** | Source COMPLETE with expected_count=0, empty output. | COMPLETE_ZERO backed by source evidence; record rate N/A. |
| **T50** | Parent source PENDING prior to watermark/deadline. | Do not confirm orphans without complete source evidence. |
| **T51** | Next-day late backfill restores current completeness. | Historical timeliness at prior deadline still does not PASS. |
| **T52** | Payment provider times out post-capture, retried under new token. | UNKNOWN_EFFECT/reconciliation; double-charge gate FAILs. |
| **T53** | Outbox sends successfully then crashes before marking delivered. | Redelivery creates no duplicate business effect via stable inbox keys. |
| **T54** | Suppression/erasure takes effect in new snapshot. | Never release unlawfully even though schema checks PASS. |
| **T55** | Replay old raw records carrying PII marked for erasure. | Privacy gate blocks restoration; audit per retention policy. |
| **T56** | Policy widens thresholds, lowering invalid counts. | Explain policy drift; do not call data improved automatically. |
| **T57** | Deliberate fault mutation offsetting E100 by 100. | Per-key test must FAIL; suite does more than count checks. |
| **T58** | Expected oracle generated by the same buggy implementation. | Test design rejected: circular oracle. |
| **T59** | Failing property generator omits seed. | Unreproducible tests rejected; log seed and minimal counterexample. |
| **T60** | One confirmed critical duplicate operation among 1M passing events. | Hard gate blocks regardless of aggregate score/rate. |

### 27.1. Partition Split and Global Key Merge Experiment

~~~text
Input:
  partition P0: E100 rev1; E104 rev1
  partition P1: E101 rev1; E104 rev2

Naive:
  current(P0) + current(P1)
  => contains BOTH E104 rev1 AND E104 rev2 (wrong current grain).

Expected correct:
  union event versions
  verify same-revision payload conflicts
  global group by (tenant,source,eventId)
  select authoritative revision
  E104 current rev2 only.
~~~

**Partition-invariance metamorphic relations require a proper merge operator**, never "process chunks independently and concatenate outputs." For stateful streams and late events, also test watermarks, ordering, and fencing.

### 27.2. Crash/Retry Test

~~~text
Source event E100 read from broker offset 501.
DB transaction records result + routing outbox: COMMIT.
Worker crashes before source offset COMMIT.
Broker redelivers offset 501.

Expected:
  physical broker record identity unchanged
  processing attempt count may increase
  case/outbox business event IDs unchanged
  accepted current E100 count remains one
  payment capture effect count remains one
~~~

If the external provider may have executed the effect while the ACK was lost, status is `UNKNOWN_EFFECT` requiring reconciliation. Never claim end-to-end exactly-once external API calls purely from DB uniqueness or Kafka transactions.

### 27.3. Relationship Between Fault Mutations and Test Oracles

~~~text
Original:
  expected: E100=10000 VND, E102=5000 VND
  observed: E100=10000 VND, E102=5000 VND

Mutated output:
  E100= 9900 VND
  E102= 5100 VND

Aggregate:
  expected VND=15000
  observed VND=15000
  => aggregate relation PASS

Per-key:
  E100 mismatch: -100
  E102 mismatch: +100
  => per-key relation FAIL
~~~

This illustrates why test suites **must never consist solely of weak relationships**.

## 28. Practice Exercises

### Exercise A — Reconciling One Input Against Two Outputs

Given the 8-receipt payment fixture:

~~~text
r1 E100 rev1 CAPTURE +10000 VND
r2 E100 rev1 CAPTURE +10000 VND  (exact retry)
r3 E101 rev1 REFUND   -2000 VND
r4 E102 rev1 CAPTURE  +5000 VND
r5 E103 rev1 CAPTURE      0 VND  (invalid)
r6 E104 rev1 CAPTURE  +7000 USD
r7 E104 rev2 CAPTURE  +7200 USD  (correction)
r8 E105 rev1 CAPTURE  +3000 NULL (currency missing)
~~~

**Tasks:**

1. Count physical receipts, distinct source event versions, and current logical event keys.
2. List accepted IDs and quarantined IDs (with exact reason codes).
3. Compute accepted totals for VND and USD, explaining why they cannot be added into one figure.
4. How many **current records** exist in the source input, and how many terminal rows must output decisions produce?
5. If output misses E104 yet contains X999, which test relations catch this? Why is `COUNT(*)` insufficient?
6. If E100 outputs 9,900 and E102 outputs 5,100, why do tests still FAIL even though the VND sum is unchanged?
7. If E105 vanishes from both accepted and quarantine, which invariant breaks?
8. Does checking `COUNT(DISTINCT event_id)` alone prove the right revision was selected?

### Exercise B — Metamorphic Testing and Preconditions

You have a transformation \(T\) picking current events by source revision and filtering valid records. Consider mutations:

~~~text
M1: shuffle physical receipts.
M2: add an exact retry of E100 rev1 with new receipt ID.
M3: add E104 rev3 amount 7500 USD (authorized correction).
M4: change E100 rev1 amount to 12000 VND while keeping revision 1.
M5: replace currency "VND" with " vnd " at input.
M6: split source receipts into two partitions, transform
    each independently, and concatenate results.
~~~

**Tasks:**

1. Which mutations **must leave the business projection unchanged**? State preconditions.
2. Which mutations **are permitted to change current output**? How does it change?
3. Which mutation must raise **KEY_PAYLOAD_CONFLICT** if the same key/revision carries two payloads?
4. Does M5 always preserve outputs? When is such normalization permitted?
5. Is M6 always equivalent to `T(full_input)`? If not, what merge step is required?
6. Identify output views not expected to stay bitwise identical upon retry injection.
7. Design one more mutation testing transaction side effects under broker redelivery.
8. Explain why random seeds, input snapshots, and policy versions must be recorded.

### Exercise C — Joins, Bag Equality, and Counting

A system has 1,000 orders; each order has exactly 2 lines; each line has 3 discounts and 4 tax allocations. The `customer_dim` table has one customer with two versions **simultaneously effective at order time**. A query joins:

~~~text
orders
 -> customer_dim
 -> order_lines
 -> discounts
 -> taxes
 -> COUNT(*)
~~~

**Tasks:**

1. If customer dimension were unique and all children existed, how many rows does the full multi-branch join produce?
2. How does a customer with 2 overlapping effective rows cause fanout?
3. Why does `COUNT(*)` post-explosion represent neither order count nor order-line count?
4. Name 4 test relations proving the join neither drops nor multiplies orders.
5. Contrast `Set.equals` vs. **bag equality** on {A,A,B} vs. {A,B}.
6. In SQL, how do `EXCEPT` and `EXCEPT ALL` differ?
7. If an order has `discounts=[]`, how do `CROSS JOIN LATERAL` and `LEFT JOIN LATERAL` differ?
8. Propose how to store source line keys so line occurrence isn't confused with SKU uniqueness.

### Exercise D — Missing Source, Checker Outage, and Release Blocking

Asset `settlement_daily` requires `PAYMENT_GATEWAY_A` and `BANK_SETTLEMENT`. On Dec 09:

~~~text
PAYMENT_GATEWAY_A:
  manifest COMPLETE, expected 10,000 keys
  observed 9,900 unique keys, 100 exact retry receipts

BANK_SETTLEMENT:
  no receipts, no manifest

mandatory tests:
  KEYSET_PAYMENT: COMPLETE, FAIL (missing 100)
  PER_KEY_AMOUNT: CHECK_ERROR (ledger timeout)
  BANK_SOURCE_COMPLETE: no result
  OPTIONAL_NOTE: COMPLETE, PASS
~~~

**Tasks:**

1. Calculate payment gateway keyset coverage; explain why 10,000 physical receipts do not prove completeness.
2. Classify BANK_SETTLEMENT's status: can it be called `COMPLETE_ZERO`?
3. Distinguish `KEYSET_PAYMENT FAIL`, `PER_KEY_AMOUNT CHECK_ERROR`, and mandatory `BANK_SOURCE_COMPLETE MISSING_RESULT`.
4. With the optional rule PASSing, can we release? Why or why not?
5. Once the ledger checker recovers and PASSes, what still needs checking before release?
6. If the bank sends a signed/authoritative `COMPLETE` manifest with expected_count=0 and output is empty, what is the verdict?
7. Propose an evidence structure sufficient for incident reporting without exposing payment PII.
8. Why shouldn't you lower expected manifest count from 10,000 to 9,900?

### Exercise E — Designing a Test Suite for a New Pipeline

A team builds a pipeline from JSON orders to `orders`, `order_lines`, `line_discounts`, and `order_totals` involving filters, normalization, joins, and summaries. Upstream carries corrections, multi-tenancy, PII, and millions of daily records.

**Tasks:**

1. Define **grain/PK** of input receipts, current orders, order lines, discounts, and output aggregates.
2. Pick **strong** input–output relations for each step: filter, dedup, flatten, join, aggregate.
3. List at least 5 valid metamorphic relations with preconditions.
4. List at least 3 relations that **must not be misapplied** (top-N, CDC, nondeterministic processing, timing).
5. Design expected source registries/manifests and input/reference/output snapshot IDs.
6. Define policies for PENDING/CHECK_ERROR/INVALID with evidence.
7. Write SQL skeletons checking missing/extra order lines and per-line amounts.
8. Propose a mutation testing plan and explain how suite quality is measured.
9. Describe how to ensure output line counts aren't inflated when joining discounts and taxes.
10. Design a monitoring/dashboard suite with at least 12 metrics including denominators/units.

### Exercise F — Backfills, Timeliness, and Side Effects

Event E100 occurred on Dec 09, missing the Dec 10 08:00 +07 deadline. On Dec 11, the pipeline recovers the data, outputs matching keys/amounts, and a downstream publisher sends the message. The publisher crashes after sending yet before persisting `published_at`. Someone suggests retrying with a **new business operation ID** to avoid "duplicate message errors."

**Tasks:**

1. How can current completeness and historical timeliness reach two different conclusions?
2. Which timestamps/as-of markers must be persisted to replay history accurately?
3. Why does `published_at=NULL` fail to prove the message wasn't sent?
4. What consequences can retrying with a new operation ID trigger?
5. Are `event_id` or `quarantine_event_id` alone always enough to stop double-charging?
6. Describe an integration test with Kafka/outbox/provider stub guaranteeing replays emit zero extra side effects.
7. If the same source revision shows a different canonical fingerprint, what state should arise?
8. If a privacy erasure request takes effect between initial processing and replay, must transformed outputs remain unchanged?

### Exercise G — Writing Your Own Metamorphic and Anti-Duplicate SQL Checks

Suppose a pipeline only normalizes currency codes, deduplicates exact retries, and aggregates by currency. Write:

1. A Java function or pseudocode `N(s)` satisfying `N(N(s))=N(s)` plus a golden fixture proving it doesn't collapse `USD` and `VND`.
2. A SQL snippet using `GROUP BY source event identity/revision` catching **same key/revision, multiple canonical fingerprints**.
3. A metamorphic test appending 10 exact receipts with stable keys, predicting which metrics increase and which remain flat.
4. A negative test flipping refund sign contrary to contract.
5. A test showing `EXCEPT ALL` catches a bag mismatch missed by `EXCEPT`.
6. Another test demonstrating **sum conservation is insufficient** when two per-key values shift by offsetting errors.

**Brief SQL hint for item 5:** with `expected=[A,A,B]` and `observed=[A,B]`:

~~~sql
WITH expected(item) AS (
    VALUES ('A'),('A'),('B')
),
observed(item) AS (
    VALUES ('A'),('B')
)
SELECT item FROM expected
EXCEPT ALL
SELECT item FROM observed;
~~~

Expected: **one row `A`**. Using `EXCEPT` without `ALL` yields an empty set because **set values match**.

## 29. Answer Key and Verification Guide

### Answer A — Payment Fixture

1. **8 physical receipts**, **7 distinct event versions**, and **6 current logical event IDs**. Versions are E100/r1, E101/r1, E102/r1, E103/r1, E104/r1, E104/r2, E105/r1.
2. **Accepted:** E100/r1, E101/r1, E102/r1, and E104/r2. **Quarantined:** E103/r1 `NON_POSITIVE_CAPTURE` and E105/r1 `MISSING_CURRENCY`.
3. **VND = 10,000−2,000+5,000 = 13,000 minor units**; **USD = 7,200 minor units**. They cannot be summed into "20,200 money" due to distinct currency/minor-unit contexts; combined reporting needs an FX conversion policy.
4. **6 current source events**; terminal decisions `4 ACCEPT+2 QUARANTINE=6`, exactly one action per key. If policy adds `PENDING/CHECK_ERROR`, expand the partition and avoid labeling everything terminal.
5. `expectedCount=observedCount=4`, yet **missing E104 and extra X999**. Use bidirectional `EXCEPT`/FULL OUTER JOIN keyset checks plus per-key and multiplicity checks. Count equality is weaker than keyset equality.
6. **Per-key accuracy FAILs** on E100 (−100) and E102 (+100). Aggregate VND remains 13,000 so sum-only checks miss it. Sum conservation is necessary for this transform yet insufficient.
7. Violates **decision coverage / no silent drops**: every in-scope current event must map to accepted/quarantine/reject/hold with evidence per policy.
8. **No.** E104 rev1 and rev2 share an event ID; outputs keeping exact IDs while picking revision 1 are still wrong. Check revisions and per-key content explicitly.

### Answer B — Identifying Valid Metamorphic Relations

1. **M1 shuffle** and **M2 exact retry** must preserve the **business projection** given identical source snapshots/policies, idempotent dedup, and arrival-order independence. M2 increments physical receipt count by 1; retry attempt metrics may grow.
2. **M3 revision 3 correction** must update current E104 to rev3 amount 7,500 USD after verifying source authority. History preserves older revisions. Do not force identical outputs with base.
3. **M4**: if the source retains both the 10,000 and 12,000 payloads for E100/r1 under identical event identity and revision → `KEY_PAYLOAD_CONFLICT`. If the mutation genuinely **replaces** rev1 in a new snapshot/version, that invokes a distinct source correction contract requiring metadata/approval rather than treating it as an exact retry.
4. **M5 is not automatically invariant**: outputs stay unchanged only when the contract defines currencies as case/whitespace-insensitive with `strip/uppercase` approved. Under strict enums requiring `"VND"`, `" vnd "` can be a confirmed validity FAIL.
5. **M6 does not always hold**. E104 revisions can land in separate partitions; picking local winners and concatenating produces two current rows. Perform a global merge on `(tenant,source,event_id)` with authoritative revisions/state, conflict detection, and event-time boundaries.
6. Raw receipt logs, transport retry counters, ingestion timestamps, processing attempt histories, and outbox audit logs **may change**. **Current business rows and external side effects** are what stay unchanged on exact retries.
7. For example, make the broker redeliver E100, drop the ACK after outbox commit, restart, and assert **one business operation effect** with stable operation keys while source offsets/retry state may update; provider timeouts must reconcile `UNKNOWN_EFFECT`.
8. Seeds reproduce random inputs, input snapshots pin consistent datasets, and policy versions/reference snapshots pin expected semantics. Missing these creates false regressions or fake improvements.

### Answer C — Join Fanout and Bags

1. With 2 lines per order, 3 discounts per line, and 4 taxes per line, joining all branches simultaneously emits:

   \[
   1,000\times2\times3\times4=\mathbf{24,000\ joined\ rows}.
   \]

   **True order count = 1,000**, lines = 2,000, discount entries = 6,000, tax allocations = 8,000.
2. Every order belonging to the customer with **2 active reference rows** doubles: instead of 24 joined rows/order it emits **48**. Given \(k\) such orders and no other bugs, total rows = \(24,000+24k\). Without knowing \(k\), never invent a fixed total.
3. `COUNT(*)` counts exploded joined tuples, matching neither orders nor order lines. If an inner/cross-joined branch is empty, orders **disappear**, creating false completeness defects.
4. Check expected-vs-observed **order keyset equality**, output **one-row-per-order uniqueness**, **matched customer cardinality = 1**, **foreign-key existence/valid-time consistency**, and scoped order count reconciliation.
5. Sets {A,B} match on both sides; bags {A×2,B×1} differ from {A×1,B×1}. Where multiplicity matters, set equality falls short.
6. `EXCEPT` discards duplicates; `EXCEPT ALL` preserves multiplicity differences in bag subtraction. `expected EXCEPT ALL observed` returns one `A` in the example.
7. On empty arrays, `CROSS JOIN LATERAL` drops the parent row whereas `LEFT JOIN LATERAL` keeps the parent with SQL NULL child. `COUNT(*)=1` differs from `COUNT(child)=0`.
8. Prefer stable source `line_id` per order/tenant. Otherwise store positional semantics by source revision and guard against reorderings. `sku` is not always a line key; one SKU can span multiple lots.

### Answer D — Sources and Measurement States

1. `9,900/10,000=99%` **keyset coverage**. With 100 exact retries, physical receipts reach 10,000 while **still missing 100 expected logical IDs**.
2. **Cannot label `COMPLETE_ZERO`** when both manifest and receipts are missing. Initial state is `MISSING_MANIFEST/UNKNOWN`, or PENDING if before deadline per contract.
3. `KEYSET_PAYMENT=COMPLETE/FAIL` is a measured violation against expected keys; `PER_KEY_AMOUNT=CHECK_ERROR/UNKNOWN` means the checker failed to finish; `BANK_SOURCE_COMPLETE=MISSING_RESULT` means a **mandatory test yielded no result**. Never lump all three into one "invalid data" tally.
4. **No.** Passing optional rules cannot offset missing sources, keyset FAILs, or mandatory checker outages; the release gate stays blocked.
5. Once the ledger check passes, still recover or formally adjust eligibility for the 100 missing keys, verify the BANK source, all mandatory tests, control totals, critical/privacy gates, and snapshots/as-of.
6. If the bank source is **authoritative** and sends a `COMPLETE` manifest confirming expected count 0 within scope alongside empty output, report **`COMPLETE_ZERO`** for that source; represent 0/0 as N/A + evidence rather than 100%.
7. Evidence must carry tenant/source/date, input/output snapshots, manifest ref, rule/policy versions, expected/observed counts, missing-key evidence refs, checker error codes/dependencies, owner/SLA, and timestamps without unauthorized payment PII.
8. Manually lowering expected counts removes missing keys **from the denominator**, creating a fake 100%. Any change to expected sources must go through audited corrections, approvals, and manifest versions.

### Answer E — Order/Line Pipeline

1. Example: receipts by broker/file coordinates; current orders by `(tenant,source,order_id)`; lines by `(tenant,source,order_id,line_id)`; discounts by `(tenant,source,order_id,line_id,discount_id_or_index)`; aggregates by `(tenant,source,business_date,currency,metric_scope)`. Store version/revision history separately.
2. Filter: exact expected predicate subset + zero extras. Dedup: collapse exact retries, flag conflicts. Flatten: conserve sum of line counts and per-parent line keys. Join: one-to-one/many-to-one fanout=1. Aggregate: per-currency/period sums + per-key totals. Quarantine: decision partition + exact reasons.
3. Pick shuffle invariance, append exact retry, normalize twice, partition-recombine via global merge, JSON formatting equivalence, append unrelated tenant event, rerun identical input — all bound to explicit preconditions, source scopes, and versions.
4. Never apply append monotonicity to CDC deletes, permutation invariance to arrival-order contracts, or exact equality to non-deterministic top-N/approximate algorithms without preconditions; never demand bitwise output identity where transforms log receipt audits.
5. Required-source registry by tenant/source/business period, manifest expected keysets/counts, source snapshot IDs and watermarks; pin reference snapshots, transform builds, policy versions, and output snapshot IDs. Every expectation must come from independent/approved sources.
6. `PENDING` while pages/sources are unready; `CHECK_ERROR` on checker outages; `FAIL` on confirmed breaches; `QUARANTINE/REJECT` per policy with raw/evidence refs, reason codes, owners/SLAs. Never auto-release with incomplete measurement.
7. SQL skeleton:

   ~~~sql
   -- expected_lines and observed_lines must be locked
   -- from pinned snapshots / independent oracles.
   WITH missing AS (
     SELECT tenant_id, order_id, line_id
     FROM expected_lines
     EXCEPT
     SELECT tenant_id, order_id, line_id
     FROM observed_lines
   ),
   extra AS (
     SELECT tenant_id, order_id, line_id
     FROM observed_lines
     EXCEPT
     SELECT tenant_id, order_id, line_id
     FROM expected_lines
   )
   SELECT 'MISSING' AS state, * FROM missing
   UNION ALL
   SELECT 'EXTRA' AS state, * FROM extra;
   ~~~

   For per-line amounts, `JOIN` on identical tenant/order/line + snapshot/as-of and filter `WHERE expected.amount_minor IS DISTINCT FROM observed.amount_minor`; run the keyset query upfront since INNER JOIN drops missing rows.
8. Mutations: drop a line, duplicate a line, apply offsetting amount errors, break tenant join, pick stale revision, drop mandatory checker result, flip status. Each mutation must fail at least one test; compute mutation kill rate over **non-equivalent** mutants and inspect survivors.
9. Count original order/line keys prior to explosion; isolate discount and tax branches rather than cross-joining simultaneously; reconcile expected unique lines and child counts; alert on unexpected fanout ratios or one-to-many joins.
10. Metrics covering required sources, verified manifests, physical receipts, expected/observed keys, missing, extra, duplicates, valid lines, per-line mismatches, per-currency deltas, mandatory test coverage, check errors, quarantine cases, snapshot skew, critical effects, and historical SLAs — always recording **numerator, denominator, grain, and version**.

### Answer F — Late Backfills and External Effects

1. Current snapshots can become **complete and usable** after backfill, while **historical timeliness at the original deadline remains FAIL** if E100 missed Dec 10 08:00 +07.
2. Persist event time, source commit time, ingest time, first-seen time, validated/ready time, deadline, verification as-of, input/output snapshots, publish time, and policy versions.
3. The publisher could have sent the Kafka message cleanly and crashed **before updating `published_at`**, making NULL an **unconfirmed ACK state**, not proof Kafka/consumers never received it.
4. A fresh business operation ID can cause **double captures, refunds, or emails** because providers view it as a new operation. Use stable operation tokens/keys plus reconciliation.
5. Not always enough. Two distinct `event_id`s can point to the same business operation. Enforce `(tenant,operation_type,operation_id)` plus ledger/provider idempotency.
6. Build a provider stub recording effects by stable operation key. Simulate outbox commit succeeded with ACK lost; redeliver and assert the provider stub records **one effect**; test worker races and unknown timeouts too.
7. `KEY_PAYLOAD_CONFLICT`/quarantine or incident with raw/canonical evidence, never auto-picking last arrival.
8. **Output need not remain identical**, because privacy/consent rules may mandate suppression/erasure. This is a **legitimate governance-driven change**, not a permutation-invariance failure; pin as-of and permissions.

### Answer G — Custom Test Design

1. For currency tokens, `N(s)=uppercaseROOT(trimNFC(s))` is idempotent where contract allows. Golden tests verify `" vnd "→"VND"`, `"usd"→"USD"`, and `"VND"≠"USD"`. Testing idempotence without preservation/domain checks is too weak.
2. `GROUP BY tenant,source,event_id,revision,canonicalization_version HAVING COUNT(DISTINCT canonical_fingerprint)>1`; report NULL fingerprints separately and never compare hashes across differing canonical versions.
3. Physical receipt count rises by 10 and processing attempts may grow; current event IDs, accepted/quarantine case counts, per-key values, and business effects stay **unchanged** for exact retries.
4. Positive refund amounts trigger `NON_NEGATIVE_REFUND` under the fixture contract; validity checks must FAIL, capture evidence, and block release.
5. `EXCEPT ALL` returns one `A`; `EXCEPT` returns nothing since set contents match.
6. Modifying E100 −100 and E102 +100 leaves VND sum intact while per-key checks FAIL on both. Always run keyset and per-key checks rather than aggregates alone.

## 30. Pre-Production Checklist for Transformations

### Contract, Identity, and Expected Sources

- [ ] Transformation business specification covers intended usage, owner, and policy version.
- [ ] Grains are defined for **physical receipts, event versions, current logical IDs, business operations, and output rows**.
- [ ] Identity namespaces scope by tenant/source/period, never using receipt ID or run ID as a business key.
- [ ] Source manifests / expected-source registries and reliable input snapshots/as-of exist.
- [ ] Reference snapshots, schema/canonicalization versions, and timestamp semantics are pinned.
- [ ] Source corrections/revisions, tombstones, and suppression/erasure rules are explicit.
- [ ] All expected oracles/golden fixtures have independent sources or owner sign-off.

### Input–Output Relationships

- [ ] Bidirectional **missing/extra keyset checks** run at exact grain.
- [ ] Uniqueness/bag multiplicity checks run; `EXCEPT` is never mistaken for a bag check.
- [ ] Per-key field equality enforces explicit NULL handling.
- [ ] Totals/counts partition by currency/source/tenant/business period without cross-unit summing.
- [ ] Filters verify both directions of expected predicates without silent drops.
- [ ] Joins enforce cardinality, valid-time, and foreign-key controls against unintended fanout.
- [ ] Deduplication collapses exact retries only while blocking same-key conflicting payloads.
- [ ] Source revision winner selection is deterministic by authority, never defaulting to arrival time.
- [ ] Accepted/quarantine/reject/hold maintain complete, policy-compliant disjoint decision coverage.
- [ ] Structural/schema validity never substitutes for completeness, accuracy, or business checks.

### Metamorphic, Property, and Negative Tests

- [ ] Every metamorphic relation specifies explicit **preconditions** and output scope.
- [ ] Shuffle, exact retry, idempotence, and partition tests run where contract allows.
- [ ] Correction revision tests confirm **outputs update legitimately**.
- [ ] Cross-tenant, missing/null/wrong-type, bad-key, and duplicate source revision tests exist.
- [ ] Top-N, CDC, and late-event tests prevent misapplying invalid invariances.
- [ ] Random seeds and minimal counterexamples are persisted on property failures.
- [ ] Mutation tests catch lost keys, multiplied rows, wrong amounts, stale revisions, missing tenant joins, and missing checkers.
- [ ] Negative mutations capable of triggering real payments/emails never run against production.

### Reliability, Evidence, and Release

- [ ] Mandatory rules return complete results; `CHECK_ERROR/PENDING` never count as PASS.
- [ ] Missing manifests, `COMPLETE_ZERO`, and `PENDING` are cleanly distinguished.
- [ ] Evidence logs rule/decision/version, mismatch key refs, counts, and owners.
- [ ] Retries/replays never double logical cases or external business side effects.
- [ ] External provider `UNKNOWN_EFFECT` reconciles prior to retrying.
- [ ] Privacy/consent/suppression gates enforce compliance before reprocessing and publishing.
- [ ] Pipeline release gates, atomic snapshot publishing, and rollback/restatement paths exist.
- [ ] Historical SLA adherence is preserved even after late backfills restore completeness.
- [ ] Passing CI/property suites never replace production source reconciliation.
- [ ] Dashboards track coverage, denominators, error states, critical gates, and access-controlled raw evidence.

## Key Takeaways

- **Testing transformations does not stop at schemas or row counts.** You must verify the **exact relationship across inputs, accepted outputs, quarantine/holds, and side effects**.
- **Grain comes first:** 8 physical receipts can map to 7 event versions, 6 current IDs, and 4 accepted records; no single universal row-count equality fits every operation.
- **Keyset equality beats count equality yet stays incomplete** if duplicates or wrong values slip into outputs. Pair it with multiplicity, per-key checks, and per-currency control totals.
- **Metamorphic testing requires explicit preconditions:** shuffling and exact retries preserve business projections, whereas revision corrections, CDC deletes, top-N, and window changes alter valid outputs.
- **Never generate test oracles from the function under test.** Combine independent golden fixtures, invariants, metamorphic relations, mutation tests, and production source reconciliation.
- **`CHECK_ERROR`, `PENDING`, and `MISSING_RESULT` are neither PASS nor confirmed invalid.** Release gates must rest on mandatory test coverage and expected-source readiness.
- **Re-runs producing exact row matches can still duplicate side effects** unless brokers, outboxes, and providers enforce stable business operation keys and reconciliation.
- **Snapshots, policies, reference versions, and timeliness as-of must be persisted**, preventing false regressions and keeping late backfills from rewriting SLA history.
- Within `DATA_QUALITY`, input–output relationships anchor verifiable SQL/Java enforcement of **completeness, validity, accuracy, consistency, uniqueness, and timeliness** with auditable evidence, ownership, and release decisions.