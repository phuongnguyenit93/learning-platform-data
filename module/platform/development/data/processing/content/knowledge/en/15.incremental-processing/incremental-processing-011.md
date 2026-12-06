# Tracking Algorithm Versions to Scope Reprocessing

> **Chapter:** Incremental Processing  
> **Module:** DATA_PROCESSING  
> **Objective:** Accurately record algorithm versions, parameters, and dependencies that produced results; determine the affected data scope when rules change; reprocess selectively instead of rerunning unconditionally; and verify completeness and recovery across batch, streaming, and distributed processing.

A payment processing fee pipeline charges **5%** across all products. After a policy update, product category **A** uses **6%** starting 2026-11-01, while categories B and C remain at **5%**. With 100 million transactions in a month, must all 100 million rows be reprocessed, or only category A transactions within the effective date range?

The answer depends on what the pipeline can prove: **which output rows came from which rules, inputs, and dependencies, and which rows are impacted by the change**. A release tag like v2 merely signals a new deploy; safe selective reprocessing requires **change semantics** and **result lineage**.

This lesson connects algorithm versioning with normalize, filter, map, join, grouping, and aggregate design in Java Collections and the Stream API, extending to batch, streaming, event time, state, checkpoints, backpressure, failures, and verification.

## 1. Three Questions to Answer Before Running a Backfill

For any published artifact, answer:

1. **How was it produced?** Algorithm, parameters, schemas, rounding rules, reference tables, deployment build, and effective dates.
2. **Which data did it depend on?** Input snapshots, source offsets, logical events, partitions/days, dimension versions, and groups/windows.
3. **If a dependency changes, which results can change?** Individual records, aggregate groups, date partitions, windows, and downstream outputs needing invalidation or rebuilding.

Good incremental processing skips records only with **proof that results remain identical under the new rules**, never simply because a file was processed once before.

### Results Can Turn Stale Even When Inputs Do Not Change

For example, a 100 USD category A transaction had a 5 USD fee computed last month. The input row is untouched, yet the new algorithm computes 6 USD. A system relying solely on `input.updated_at` will **fail to detect** that this transaction needs recomputing.

Conversely, a release touching only logging or performance without changing numerical semantics may **not require** business data backfills. This must be proven via contracts/tests, not guessed from whether a commit hash changed.

## 2. Distinguishing Version Types That Often Get Mixed Up

| Version type | Question | Example | When does it affect outputs? |
| --- | --- | --- | --- |
| Algorithm / semantic version | What is the business transformation? | fee-rule-v1, fee-rule-v2 | Whenever logic or semantics change |
| Code/build version | Which binary/commit ran? | build-20261129-a1 | Code can change with identical output, or vice versa if dependencies shift |
| Configuration/parameter version | Which parameters applied? | rate(A)=0.05 → 0.06 | When data falls within changed parameter scope |
| Input snapshot/version | Which source data was read? | payments-snapshot-072 | When source rows are added, edited, deleted, or backfilled |
| Schema/normalization version | How are fields/types parsed? | amount-v3, units-v2 | When parsing/conversion/rounding changes |
| Reference-data version | Which dimension/FX rate joined? | catalog-snapshot-44 | When reference keys or effective intervals change |
| Window/cutoff version | Which windows, timezone, lateness rules? | window-rules-v4 | When event assignment to groups/windows changes |
| Output dataset revision | Which output snapshot is published? | fees-daily-r7 | On publish, replacement, or correction |
| Checkpoint/source position | How far has reading progressed? | partition 0 nextOffset 1205 | Supports recovery; not synonymous with algorithm version |

**Algorithm version differs from input version.** Inputs can stay static while logic changes; logic can stay static while historical dimensions update, requiring reprocessing.

**Build version differs from semantic version.** The same binary with different rate configs yields different results. Conversely, two builds can implement the exact same rule.

**Checkpoint differs from algorithm version.** Committing a newer offset does not prove past outputs were computed under new rules. Historical reprocessing is a separate workflow, not blindly rewinding the live consumer to offset 0.

## 3. A Running Verification Dataset

Consider payments normalized to **USD**, with fees rounded to two decimal places using **HALF_UP** after multiplying each item. An `eventId` identifies one logical payment within this lesson's source scope.

| Source row | eventId | UTC date | Category | Amount (USD) | Note |
| ---: | --- | --- | --- | ---: | --- |
| 1 | P01 | 2026-11-26 | A | 100.00 | Valid |
| 2 | P02 | 2026-11-26 | B | 200.00 | Valid |
| 3 | P03 | 2026-11-27 | A | 50.00 | Valid |
| 4 | P04 | 2026-11-27 | C | 80.00 | Valid |
| 5 | P05 | 2026-11-28 | A | 120.00 | Valid |
| 6 | P06 | 2026-11-28 | B | 60.00 | Valid |
| 7 | P07 | 2026-11-28 | A | 30.00 | Valid |
| 8 | P08 | 2026-11-29 | B | 40.00 | Valid |
| 9 | P03 | 2026-11-27 | A | 50.00 | Replay of row 3 |

We have **9 source rows, 8 unique logical events, 1 replay**. P03 must not be charged twice.

**Rule v1:** Categories A/B/C all pay 5%.

**Rule v2:** Starting 2026-11-01, category A pays 6%; B and C stay at 5%. Rounding mode, USD unit, reference data, and all other logic are assumed **unchanged** in this problem.

| eventId | Category | Fee v1 | Fee v2 | Needs item recompute? |
| --- | --- | ---: | ---: | --- |
| P01 | A | 5.00 | 6.00 | Yes |
| P02 | B | 10.00 | 10.00 | No, if equivalence is proven |
| P03 | A | 2.50 | 3.00 | Yes |
| P04 | C | 4.00 | 4.00 | No, if equivalence is proven |
| P05 | A | 6.00 | 7.20 | Yes |
| P06 | B | 3.00 | 3.00 | No, if equivalence is proven |
| P07 | A | 1.50 | 1.80 | Yes |
| P08 | B | 2.00 | 2.00 | No, if equivalence is proven |
| **Total** | | **34.00** | **37.00** | **4 of 8 events** |

Total fee change across the snapshot is **+3.00 USD**. Still, check whether outputs are stored **per event** or **per day**; those represent two distinct invalidation levels.

## 4. Algorithm Versions Must Tie to Semantics, Not Just Labels

A name like **fee-rule-v2** must map to a reproducible specification. Example logical manifest:

~~~yaml
algorithm:
  name: payment-fee
  semanticVersion: fee-rule-v2
  codeBuild: build-example-20261129
  effectiveFrom: "2026-11-01"
  parameters:
    categoryRates:
      A: "0.06"
      B: "0.05"
      C: "0.05"
    rounding: HALF_UP
    scale: 2
  currency: USD
  inputContract: payments-clean-v3
  categoryReference: catalog-snapshot-44
  timezone: UTC

execution:
  inputSnapshot: payments-snapshot-072
  cutoff: "2026-11-30T00:00:00Z"
  runId: fee-backfill-017

output:
  dataset: fees-per-payment
  targetRevision: fees-r7
  publishState: STAGED
~~~

This is an illustrative manifest, **not** lesson YAML metadata to edit. In production, each field should come from governed config/artifact registries.

### Minimum Information to Record

- **Algorithm name and semantic version:** identifies the business rule set.
- **Code artifact/build ID:** tracks which binary actually ran.
- **Normalization parameters:** thresholds, multipliers, rounding, precision, timezone, and filter predicates.
- **Schema and mappings:** parser versions, unit conversions, event identity, dedup policy.
- **Reference data:** snapshots/versions of catalogs, FX rates, coefficients, or ML models used in joins/enrichment.
- **Input boundary:** snapshot ID, partition/range, cutoff, or exact source positions.
- **Output key and revision:** which artifact was produced, what it supersedes, and publication state.
- **Lineage:** contributing facts, partitions, and references.
- **Run status:** planned, staged, validated, published, failed, superseded; plus reprocessing reason.

**Never store secrets or sensitive user data inside widely readable manifests.** Store artifact IDs or references, not raw payloads or credentials.

### Fingerprints Must Be Stable

You can compute a **semantic fingerprint** from a canonical representation of all result-determining components: algorithm artifact, parameters, schema, reference tables, and time rules. Hashes accelerate comparisons and integrity checks, yet never replace explicit version and dependency management.

When hashing JSON/YAML, **canonicalize key ordering, decimal formatting, encoding, and timestamp formatting**; otherwise equivalent manifests yield different hashes. Exclude `runId`, execution timestamps, or temp paths from semantic fingerprints unless they genuinely affect outputs. Even with matching hashes, verify artifact provenance and contracts rather than treating hashes as absolute semantic proofs.

## 5. Recording Provenance at the Right Granularity

A pipeline may produce multiple output shapes:

| Output | Natural key | Provenance to record |
| --- | --- | --- |
| Per-event fee | eventId | input event version, algorithmVersion, category lookup, producedBy |
| Daily total fee | day | day's event set, ruleVersion/cutoff, input snapshot |
| Fee by category and day | (day, category) | category version, schema, day, event set |
| Streaming window | (productId, windowStart, windowEnd) | event-time policy, watermark/finality, revision |
| Current-state table | entityId | entity version, source, ruleVersion, latest processed event |
| Multi-source report | reportId/revision | all source snapshots, join rules, dependencies |

Recording `algorithmVersion` only at the **dataset level** obscures which rows came from v1 vs. v2 when reusing unchanged outputs. Conversely, tracking metadata **per row** without recording input cutoffs omits dataset completeness proof.

### `producedBy` Differs from `validatedFor`

Suppose P02 (category B) was computed by v1 with a 10.00 fee. Under v2, category B is unchanged. Two valid options exist:

1. **Recompute P02 with v2** and set `producedBy=fee-rule-v2`. Higher cost, simpler provenance.
2. **Keep P02's v1 output**, backed by change-scope proof that P02 is **equivalent under v2**; publish dataset revision v2 with mixed `producedBy` values while the manifest records reuse scope and `validatedFor`.

**Never falsely stamp `producedBy=v2` on P02 if you merely copied v1's output.** Semantic equivalence permits reuse; it does not rewrite execution history. Audits must trace how equivalence was proved and which version originally computed the value.

## 6. Determining Blast Radius from Dependencies and Transformations

A change impacts different downstream stages:

~~~mermaid
flowchart LR
    A["Payment facts + identity"] --> B["Normalize/validate"]
    R["Category reference snapshot"] --> C["Join category"]
    B --> C
    P["Fee rule + parameters"] --> D["Compute fee per event"]
    C --> D
    D --> E["Group by day"]
    E --> F["Daily report"]
    T["Timezone/window policy"] --> E
~~~

When **rate(A)** changes, trace downstream:

1. Events with category A within the effective range.
2. Fee rows corresponding to those events.
3. Daily groups containing those fee rows.
4. Downstream reports, joins, and aggregations reading those days.

Impact must **propagate along the dependency graph**, never just inspect the final output in isolation.

### Output Granularity Dictates Rebuild Scope

In our fixture:

- **Event-level fees:** 4 category-A events need recomputing; 4 B/C events can be reused if other dependencies stay unchanged.
- **Daily aggregates:** 3 days containing at least one category-A event need republishing (**Nov 26, 27, and 28**). **Nov 29** holds only B and is unaffected.
- **Global total:** the overall Nov 26–29 total must update even though only 4 events changed.
- **Downstream reports:** if monthly reports consume daily totals, monthly totals must update or receive deltas even if monthly report logic stayed unchanged.

| Day | Total v1 | Total v2 | Needs daily aggregate update? |
| --- | ---: | ---: | --- |
| 26/11 | 15.00 | 16.00 | Yes |
| 27/11 | 6.50 | 7.00 | Yes |
| 28/11 | 10.50 | 12.00 | Yes |
| 29/11 | 2.00 | 2.00 | No |
| **Total** | **34.00** | **37.00** | |

**Critical note:** when a day contains multiple categories, rebuilding the daily total must include **all valid events of that day**, including unchanged B/C events, or apply isolated deltas once onto prior totals. Never recompute day 26 using only A events and overwrite 15.00 with 6.00; that erases B's contribution.

### When a Small Blast Radius Cannot Be Proven

Never skip records merely because the new algorithm has a similar name. Changing **deduplication logic**, **grouping timezone**, or **JOIN semantics** can affect rows outside category A. Lacking proof of a narrow scope, choose a **conservative superset** and reprocess more broadly, or rebuild the entire related dataset.

The most dangerous mistake is **under-invalidation**: skipping an artifact that actually changed. Over-reprocessing wastes compute controllably; under-invalidation quietly breaks reports.

## 7. Seven-Phase Workflow for Scoping Reprocessing

Organize the workflow into seven clear phases:

~~~mermaid
flowchart TD
    A["Detect: algorithm/dependency changed"] --> B["Compare semantic manifests"]
    B --> C["Find affected inputs + downstream groups"]
    C --> D["Plan: scope, cost, cutoff, safety"]
    D --> E["Recompute into staging"]
    E --> F["Validate against oracle/invariants"]
    F --> G{"PASS?"}
    G -- "No" --> H["Keep old published revision; investigate"]
    G -- "Yes" --> I["Atomically publish target revision"]
    I --> J["Record lineage and monitoring"]
~~~

### Phase 1 — Detect Changes

Identify one or more triggers: business logic updated; parameters, config, timezone, rounding, or schema changed; reference/dimension tables added, edited, or deleted historically; source corrections, CDC, or late arrivals; runtime arithmetic or ordering behavior changed.

Do not watch file timestamps alone. Require a **change record** holding ID, change type, before/after versions, effective timestamp, and owner.

### Phase 2 — Compare Semantics Between Versions

Produce a **change impact specification**:

~~~yaml
changeId: fee-policy-change-017
before: fee-rule-v1
after: fee-rule-v2
effectiveFrom: "2026-11-01"
changedInputs:
  - categoryRates.A
affectedPredicate:
  category: A
  transactionDateFrom: "2026-11-01"
unchangedAssumptions:
  - currency-is-USD
  - category-reference-is-pinned
  - input-schema-is-payments-clean-v3
  - rounding-is-HALF_UP-at-event-level
publishPolicy: validate-then-replace
~~~

**This spec is a claim requiring verification**, never copied blindly from text diffs. If Java code altered category parsing or effective-date logic, filtering solely on category A is incomplete.

### Phase 3 — Build Affected Dataset and Dependency Graph

Let \(U\) be unique logical events in the snapshot. For the shift from v1 to v2, define the suspect set:

\[
A = \{x\in U\mid \mathrm{mayDiffer}(x,v1,v2)\}.
\]

A safe predicate guarantees:

\[
\mathrm{result}_{v1}(x)\ne\mathrm{result}_{v2}(x)
\ \Longrightarrow\ x\in A.
\]

The converse is **not mandatory**: A may include rows recomputed with unchanged results. That is the rule: **over-invalidation is acceptable, under-invalidation is unacceptable**.

From A, propagate to outputs depending on A:

\[
\mathrm{DirtyOutputs}=
\mathrm{DependentsClosure}(A,\mathrm{LineageGraph}).
\]

For instance, P01's fee change impacts fee row P01, the Nov 26 daily aggregate, and any November report consuming it.

### Phase 4 — Pin Computation Boundaries

Pin **input snapshot/cutoff**, rule version, reference snapshots, and schema/normalization versions. If the source keeps mutating during backfill, pick a strategy:

- Backfill an immutable snapshot, then catch up the changelog from a pinned boundary.
- Close old dates/windows per policy and rerun; route newer corrections to the next revision.
- Coordinate version cutover schedules across streaming and batch so two rules never process the same logical event.

Unclear boundaries risk both **missing new data** and **double-counting old data**.

### Phase 5 — Recompute into Version-Keyed Staging

Never overwrite production row-by-row before validating full scope. Stage by `runId`/`targetRevision`, retaining old published revisions for rollback or reconciliation.

Tasks need idempotency keys, e.g.:

~~~text
ReprocessTaskKey =
  (targetDataset, targetSemanticVersion, inputSnapshotId, partitionKey)
~~~

If a worker crashes and retries, rerunning the same task must not double-add totals. Upsert/replace by partition or emit controlled revisions rather than appending unconditionally.

### Phase 6 — Independent Verification

Verify at minimum:

1. No lost or duplicated logical events.
2. All affected events per change spec are recomputed.
3. Reused rows are genuinely equivalent under the new version.
4. Per-event and per-group results reconcile against reference datasets.
5. Unaffected partitions stay untouched; dirty partitions update completely.
6. Outputs/schemas/metadata carry accurate versions, cutoffs, and publish states.
7. Retries/restarts yield identical final outputs.

### Phase 7 — Publish and Record Lineage

Publish via atomic revision pointer swap, transaction/merge, or equivalent protocol. Record **which version published, which scope, counts recomputed/reused/invalid**, and validation proofs. If validation fails, keep serving the old revision.

## 8. Java 17: Selecting Events to Recompute and Updating Daily Groups

This example implements the **exact Section 3 dataset** without external connections. It uses Java `record` and Collections for events, fee rows, and day totals; the Stream API for dedup, filtering, `groupingBy`, and `reducing`; `Rule` with versions and category rate maps; a predicate selecting affected events; and recomputes fees for only the **4 category-A events** and daily totals for the **3 dirty days**.

**Demo assumptions:** All amounts are USD; `eventId`s are stable; categories and input snapshots do not change; parsing, dedup, and rounding stay identical across both versions. If code, reference data, or dedup rules change, redesign the predicate.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class AlgorithmVersionBackfillDemo {
    static final LocalDate EFFECTIVE_FROM =
        LocalDate.parse("2026-11-01");

    record Payment(
        String eventId,
        LocalDate day,
        String category,
        BigDecimal amount
    ) {
        Payment {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(day);
            Objects.requireNonNull(category);
            Objects.requireNonNull(amount);
            if (eventId.isBlank() || category.isBlank()
                    || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record Rule(
        String version,
        Map<String, BigDecimal> categoryRates,
        int scale,
        RoundingMode rounding
    ) {
        Rule {
            Objects.requireNonNull(version);
            Objects.requireNonNull(categoryRates);
            Objects.requireNonNull(rounding);
            categoryRates = Map.copyOf(categoryRates);
            if (scale < 0) {
                throw new IllegalArgumentException("Invalid scale");
            }
        }

        BigDecimal rateFor(Payment payment) {
            // Both versions apply 5% prior to effective date.
            if (payment.day().isBefore(EFFECTIVE_FROM)) {
                return new BigDecimal("0.05");
            }
            BigDecimal rate = categoryRates.get(payment.category());
            if (rate == null) {
                throw new IllegalArgumentException(
                    "Unknown category: " + payment.category()
                );
            }
            return rate;
        }
    }

    record FeeRow(
        String paymentId,
        BigDecimal fee,
        String producedBy
    ) {}

    static Payment p(
        String id, String day, String category, String amount
    ) {
        return new Payment(
            id, LocalDate.parse(day),
            category, new BigDecimal(amount)
        );
    }

    static FeeRow compute(Payment payment, Rule rule) {
        BigDecimal fee = payment.amount()
            .multiply(rule.rateFor(payment))
            .setScale(rule.scale(), rule.rounding());
        return new FeeRow(payment.eventId(), fee, rule.version());
    }

    // Safe ONLY for fixed rate/rounding/scale and immutable input demo.
    static boolean needsRecompute(
            Payment payment, Rule before, Rule after) {
        if (before.scale() != after.scale()
                || before.rounding() != after.rounding()) {
            return true;
        }
        return before.rateFor(payment).compareTo(
            after.rateFor(payment)
        ) != 0;
    }

    static Map<LocalDate, BigDecimal> totalsByDay(
            Collection<Payment> payments,
            Map<String, FeeRow> feeRows,
            Predicate<LocalDate> includedDay) {

        return payments.stream()
            .filter(payment -> includedDay.test(payment.day()))
            .collect(Collectors.groupingBy(
                Payment::day,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    payment -> feeRows.get(
                        payment.eventId()
                    ).fee(),
                    BigDecimal::add
                )
            ));
    }

    static BigDecimal total(
            Map<LocalDate, BigDecimal> daily) {
        return daily.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Payment> raw = List.of(
            p("P01", "2026-11-26", "A", "100.00"),
            p("P02", "2026-11-26", "B", "200.00"),
            p("P03", "2026-11-27", "A", "50.00"),
            p("P04", "2026-11-27", "C", "80.00"),
            p("P05", "2026-11-28", "A", "120.00"),
            p("P06", "2026-11-28", "B", "60.00"),
            p("P07", "2026-11-28", "A", "30.00"),
            p("P08", "2026-11-29", "B", "40.00"),
            p("P03", "2026-11-27", "A", "50.00") // replay
        );

        // 1. Stable identity: same ID with different payload => conflict.
        Map<String, Payment> unique = raw.stream().collect(
            Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, duplicate) -> {
                    if (!first.equals(duplicate)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + first.eventId()
                        );
                    }
                    return first;
                },
                LinkedHashMap::new
            )
        );

        Rule v1 = new Rule(
            "fee-rule-v1",
            Map.of(
                "A", new BigDecimal("0.05"),
                "B", new BigDecimal("0.05"),
                "C", new BigDecimal("0.05")
            ),
            2, RoundingMode.HALF_UP
        );
        Rule v2 = new Rule(
            "fee-rule-v2",
            Map.of(
                "A", new BigDecimal("0.06"),
                "B", new BigDecimal("0.05"),
                "C", new BigDecimal("0.05")
            ),
            2, RoundingMode.HALF_UP
        );

        // 2. Simulate fee rows originally generated by v1.
        Map<String, FeeRow> oldFees = new LinkedHashMap<>();
        unique.values().forEach(payment ->
            oldFees.put(
                payment.eventId(), compute(payment, v1)
            )
        );
        Map<LocalDate, BigDecimal> oldDaily =
            totalsByDay(unique.values(), oldFees, day -> true);

        // 3. Identify events impacted by the new rule.
        List<Payment> affected = unique.values().stream()
            .filter(payment -> needsRecompute(payment, v1, v2))
            .toList();

        Set<LocalDate> dirtyDays = affected.stream()
            .map(Payment::day)
            .collect(Collectors.toCollection(TreeSet::new));

        // 4. Recompute only required fee rows.
        // Reused rows keep producedBy=fee-rule-v1.
        Map<String, FeeRow> updatedFees =
            new LinkedHashMap<>(oldFees);
        affected.forEach(payment ->
            updatedFees.put(
                payment.eventId(), compute(payment, v2)
            )
        );

        // 5. Rebuild full daily aggregates for affected days.
        // Unchanged B/C events on those days are still included.
        Map<LocalDate, BigDecimal> updatedDaily =
            new TreeMap<>(oldDaily);
        updatedDaily.putAll(
            totalsByDay(
                unique.values(), updatedFees, dirtyDays::contains
            )
        );

        // 6. Verify fixture invariants.
        if (raw.size() != 9 || unique.size() != 8
                || affected.size() != 4
                || dirtyDays.size() != 3
                || total(oldDaily).compareTo(
                    new BigDecimal("34.00")
                ) != 0
                || total(updatedDaily).compareTo(
                    new BigDecimal("37.00")
                ) != 0) {
            throw new AssertionError("Unexpected backfill result");
        }

        Map<String, Long> provenance = updatedFees.values()
            .stream()
            .collect(Collectors.groupingBy(
                FeeRow::producedBy,
                TreeMap::new,
                Collectors.counting()
            ));

        System.out.println("raw=" + raw.size()
            + ", unique=" + unique.size()
            + ", replay=" + (raw.size() - unique.size()));
        System.out.println(
            "recomputed=" + affected.size()
            + ", reused=" + (unique.size() - affected.size())
            + ", changedDays=" + dirtyDays.size()
        );
        System.out.println("oldDaily=" + oldDaily);
        System.out.println("newDaily=" + updatedDaily);
        System.out.println("provenance=" + provenance);
        System.out.println("oldTotal=" + total(oldDaily)
            + ", newTotal=" + total(updatedDaily)
            + ", delta=" + total(updatedDaily)
                .subtract(total(oldDaily)));
    }
}
~~~

Key output:

~~~text
raw=9, unique=8, replay=1
recomputed=4, reused=4, changedDays=3
oldDaily={2026-11-26=15.00, 2026-11-27=6.50, 2026-11-28=10.50, 2026-11-29=2.00}
newDaily={2026-11-26=16.00, 2026-11-27=7.00, 2026-11-28=12.00, 2026-11-29=2.00}
provenance={fee-rule-v1=4, fee-rule-v2=4}
oldTotal=34.00, newTotal=37.00, delta=3.00
~~~

### Interpreting the Output Correctly

- **recomputed=4:** 4 category-A events fall under the rule change and need fee recomputation.
- **reused=4:** 4 B/C events saw no rate, rounding, or scale changes in this fixture and can be reused with semantic proof.
- **changedDays=3:** days 26, 27, and 28 have category-A events and require daily aggregate updates.
- **29/11 untouched:** that day has only P08 in category B.
- **Mixed provenance:** the new dataset revision holds four `FeeRow`s produced by v1 and four by v2. Manifests can record `validatedFor=v2` for reused rows without faking `producedBy`.
- **delta=3.00:** post-reprocessing net difference, not a license to blindly add 3.00 into sinks on retry.

### Example Limitations

The program assumes normalized category metadata that did not change between versions, identical source snapshots, and identical dedup policies. If categories join from a retroactively updated dimension, affected events must be located by `productId`, effective time, and old/new mappings; filtering on the old category alone is insufficient.

State lives strictly in RAM. There is no durable staging, source offsets, checkpoints, persisted artifact fingerprints, or transactional publishing; real backfill workflows require those.

## 9. Different Change Types Yield Different Impact Sets

| Change | What to examine | Why |
| --- | --- | --- |
| Rate(A) changes from date D | Category-A events from D onward and their output groups | B/C keep using old formula |
| Rounding HALF_UP → HALF_EVEN | Events with rounding ties, potentially all | Midpoint outcomes can flip |
| Timezone UTC → another zone | Events near day boundaries, plus both old and new groups | Events shift windows/days |
| Schema or amount parsing changes | Affected types, sometimes full source | Canonical amounts can change |
| Dedup key changes | Raw source events, not just previously deduplicated output | Prior deduplicated outputs lost dropped records |
| ProductCategory JOIN changes | Facts by `productId` and edited valid-time range | Categories and downstream calculations change |
| Average logic shifts from avg-of-avgs to sum/count | Groups lacking true intermediate state | Must rebuild aggregates from granular data |
| Percentile/sketch algorithm changes | Groups relying on old sketches | Different sketches rarely merge cleanly |
| Historical event edited/deleted | Per-event outputs and all impacted groups | Needs retract/add or rebuild |
| Late-arriving event | Old event-time windows and dependent reports | Watermarks/offsets do not prove new-rule execution |
| Logging/metrics added only | Probably no business data rerun needed | Tests must confirm unchanged semantics |

When date or window derivation changes, inspect **both old and new groups**. An event moving from day D1 to D2 must retract from D1 and add to D2. Rebuilding D2 alone leaves stale amounts in D1.

### Schema/Normalization Changes Are Algorithm Changes

An amount column might parse differently by locale. String `"1,000"` can mean one thousand or a decimal depending on contract. If parsers, units, timezones, null handling, or ID canonicalization change, downstream outputs can shift even if the fee formula stays identical. Manifests must cover every output-affecting step, not just the final calculation.

## 10. SQL and Metadata for Scoping Rework

An event-level lineage table might hold:

~~~text
event_id
source_snapshot_id
source_revision
produced_by_algorithm
semantic_fingerprint
reference_snapshot_id
output_revision
processed_at
~~~

A reprocessing plan table might hold:

~~~text
plan_id
target_algorithm_version
input_snapshot_id
affected_predicate_version
candidate_event_id
target_partition
status
attempts
last_error
~~~

Illustrative SQL selecting impacted category-A events:

~~~sql
SELECT DISTINCT
    p.event_id, p.transaction_date, p.category
FROM payments_clean p
WHERE p.input_snapshot_id = :snapshot_id
  AND p.transaction_date >= DATE '2026-11-01'
  AND p.category = 'A';
~~~

Selecting impacted daily partitions:

~~~sql
SELECT DISTINCT transaction_date AS dirty_day
FROM payments_clean
WHERE input_snapshot_id = :snapshot_id
  AND transaction_date >= DATE '2026-11-01'
  AND category = 'A';
~~~

When rebuilding a day's aggregate, **do not** sum only category-A events; read all valid events of that day from the verified target-revision fee rows:

~~~sql
SELECT transaction_date, SUM(fee_amount) AS daily_fee
FROM fees_current_for_target_revision
WHERE transaction_date IN (:dirty_days)
GROUP BY transaction_date;
~~~

These SQL examples illustrate concepts only; list-parameter binding and target-revision mechanics depend on your database. If `category` joins from a mutable dimension, filter predicates must use accurate mappings and history at event time.

### Do Not Rely Solely on `algorithm_version != target`

Querying every row labeled with an old version can **over-recompute** rows already proven equivalent. Worse, it **misses** rows already stamped with the target version whose reference tables or inputs changed afterward, and fails to propagate invalidation to downstream groups. Version is **one dimension of dependencies**, never the entire impact analysis.

## 11. Invariants for Incremental Reprocessing

### Conservation of Logical Events

In our fixture:

\[
N_{\mathrm{raw}}=N_{\mathrm{unique}}+N_{\mathrm{replay}}=8+1=9.
\]

Changing fee rates never creates new business events. If unique event count jumped from 8 to 9, replay P03 was likely double-counted.

### Event Partitioning

Let U be unique events in the same snapshot:

\[
U=U_{\mathrm{recomputed}}\ \dot\cup\ U_{\mathrm{reused}}.
\]

In the fixture, **8 = 4 + 4**. Each event receives one clear plan decision, though retries still require idempotent task keys because operational execution may attempt the same event repeatedly.

### Conservation of Group Totals

\[
\sum_{\mathrm{day}}\mathrm{fee}_{v2}(day)
=\sum_{\mathrm{unique\ event}}\mathrm{fee}_{v2}(event)=37{,}00.
\]

Nov 26 equals **16.00**, not 6.00, because category B still contributes 10.00. Nov 29 remains **2.00**, untouched.

### Delta Reconciliation

\[
\Delta=\sum_{e\in A}(\mathrm{fee}_{v2}(e)-\mathrm{fee}_{v1}(e))=3{,}00.
\]

Use this shortcut to verify global totals only when all events outside A are **proven equivalent**. If joins, rounding, or dedup also changed, A alone is incomplete.

### Full Recompute Cross-Check

On a representative test dataset, compute **all events under v2** as an oracle and compare against incremental recompute+reuse. Compare every `eventId`, every day, and every downstream key, not just the 37.00 total, because opposite errors across groups can mask each other.

## 12. Batch: Immutable Snapshots and Safe Publishing

A sound batch workflow:

1. Pin input snapshot, schema, `ruleVersion`, reference snapshots, and cutoff.
2. Generate a plan recording `targetVersion`, candidate events, and partitions to rebuild.
3. Recompute impacted events while recording provenance.
4. Recompute or adjust dependent aggregates.
5. Write to staging by `runId`/`targetRevision`, **never** mutating live revisions pre-validation.
6. Reconcile event counts, days, totals, schemas, and lineage.
7. Publish atomically or via clearly bounded replacement; on FAIL keep serving the old revision.
8. Retain history of plans, validations, attempts, publish pointers, and rollback reasons.

Task lifecycle states might be:

~~~text
PLANNED -> RUNNING -> STAGED -> VALIDATED -> PUBLISHED
                 |-> RETRYABLE_FAILURE
                 |-> BLOCKED_DATA_QUALITY
~~~

**STAGED does not mean PUBLISHED.** Similarly, finishing one file does not imply dependent reports are updated.

### Retrying a Partition Must Not Inflate Totals

Suppose a worker writes Nov 28 aggregate 12.00 to staging and crashes before acknowledging completion. Rerunning and appending 12.00 turns downstream into 24.00. Use upsert/replace keyed on `(targetRevision, day)` or an equivalent idempotent write.

### Sources Mutating During Backfill

You can backfill historical snapshot S72, pin the changelog boundary at S72, and catch up post-boundary events/corrections using v2. Version handoff must avoid gaps or double counting between **historical** and **new** slices.

Never rewind the main live consumer's committed offsets for backfills if that disrupts production flows. Isolated reprocessing jobs with dedicated input boundaries and output revisions are far easier to verify.

## 13. Streaming: Event Time, Watermarks, and Algorithm Effective Intervals

A streaming event may require metadata:

~~~text
eventId
eventTime
sourcePosition
schemaVersion
referenceVersion
algorithmVersionUsed
ruleEffectiveInterval
outputRevision
~~~

**Source position** marks log location; **`algorithmVersionUsed`** marks which rule executed. The two cannot substitute for each other.

### Which Effective-Time Policy Applies?

- **Event-time policy:** apply v2 to events occurring from 2026-11-01 onward, even if arriving late post-deploy.
- **Deployment-time policy:** apply v2 to every event processed after deployment, regardless of `eventTime`.

These two contracts produce different numbers. Our fee problem uses **the event's business date**, not deploy time.

### Late Data and Closed Windows

Transaction A with `eventTime` Nov 27 ingested on Nov 30 still belongs to Nov 27 in event time. If Nov 27 reports allow updates, update v2 for Nov 27. If reports closed and policy requires historical revisions, route to correction/backfill.

**Watermarks** estimate event-time progress and trigger windows; they never prove which `algorithmVersion` produced an output. **Allowed lateness**, **dedup TTL**, **state retention**, and **algorithm effective interval** are four distinct concepts.

### Changing Stateful Operator Code

If JOIN or window aggregate logic changes, checkpoint state from old versions may be incompatible. Options include schema/invariant-verified state migration, state representation conversion, log/snapshot rebuilds, or running v1/v2 in parallel over identical boundaries before cutover.

Never blindly load old checkpoints into new operator logic and assume reprocessing is done. Old partial aggregates may have lost detail or rounded early, leaving insufficient info to fix metrics.

## 14. Distributed: Planning, Partitioning, and Dependency Propagation

Large pipelines may store fee rows by `eventId`, partition daily, and build monthly reports. When v2 ships, schedulers must coordinate dependent stages:

~~~mermaid
flowchart TB
    A["Change record: fee-rate A"] --> B["Candidate events"]
    B --> C["Backfill fee partitions"]
    C --> D["Rebuild dirty daily groups"]
    D --> E["Rebuild monthly summary"]
    E --> F["Validation gate"]
    F --> G["Publish new revision"]
    B --> H["Unchanged rows: reuse with proof"]
    H --> F
~~~

### Planning via Dependency DAG

Each DAG node represents an artifact or stage like fee-per-event, fee-per-day, or monthly-report. Edges encode dependencies. Start downstream nodes only once all required upstream nodes reach valid states.

If a monthly report blends some days from v2 and some from v1 without proven equivalence or version metadata, publishing it as "complete v2 report" is wrong.

**A DAG helps yet is insufficient alone:** you must compute exact impacted scopes per node, not merely execution order. An edge "daily depends on fees" must concretize which days depend on which events, or at least conservative partition keys and rules.

### Partitioning and Hot Keys

If category A accounts for 90% of volume, filtering affected category A can overload specific workers. You can:

- Shard by day, sub-shard, or `eventId` hash when computing per-event fees.
- Merge computed `FeeRow`s into daily aggregates after shards finish.
- Use checkpoints and bounded queues to avoid holding all candidate rows in RAM.
- Measure affected data ratio, partition sizes, shuffle volume, snapshot read times, and lag.

**Never alter event identity keys** solely for load balancing if doing so breaks deduplication. Execution may shard arbitrarily, yet outputs must keep **stable logical keys** for merging and upserting.

### Backpressure and Job Prioritization

When live streams run under heavy load, large backfills compete for resources. Schedulers need quotas, concurrency limits, bounded queues, and SLA-based priority. When reference stores overload, retry with backoff instead of causing request storms.

You can process daily partitions in waves, yet **never publish dependent reports** with partial results unless marked provisional or incomplete revision. Task progress and dataset completeness are different concepts.

### Multi-Worker Leases and Fencing

Two workers may pick up the same task after retries or rebalances. Use task keys and leases/epochs/fencing tokens so stale workers cannot overwrite newer workers' outputs. Once a worker loses ownership, forbid publishing older revisions even if its in-RAM calculation finished.

## 15. Failures, Retries, and Preventing Double Application

Common failure sequence:

1. Worker recomputes P05's fee as 7.20.
2. Worker writes to staging successfully yet fails to update task status.
3. Worker crashes.
4. Retry re-runs P05 and writes again.

If the sink uses keyless **append**, two P05 fee rows appear and double `SUM`. Require:

- Logical output keys like `(targetRevision, eventId)` for fee rows.
- Aggregate keys like `(targetRevision, day)` for daily totals.
- **Replace/upsert** or transactional writes on those keys.
- Dedup/unique constraints handling source event replays.
- Task state tracking attempts, checkpoints, and commit boundaries.

### Error and Handling Table

| Situation | Action | Avoid |
| --- | --- | --- |
| Raw input missing `eventId` | Quarantine / block data quality | Synthesizing `eventId` from amount and skipping dedup |
| Unrecognized `RuleVersion` | Halt plan or require valid metadata | Silently computing with currently deployed rule |
| Missing reference snapshot | Wait/fetch exact version or raise blocker | Grabbing arbitrary current live snapshot |
| Same `eventId`, differing payload | Raise conflict and investigate | Keeping first seen silently |
| Worker times out after staging write | Idempotent retry by output key | Appending another copy |
| Bad partial aggregate | Rebuild group from verified `FeeRow`s | Tweaking totals manually |
| Incompatible checkpoint state | Controlled migration or replay | Loading old state unverified |
| Source snapshot mutated | Re-pin snapshot or abort plan | Publishing as if input stayed identical |
| Validation FAIL | Keep old revision, log reasons | Publishing first and fixing later without revisions |
| Publish succeeds, ack fails | Check revision pointer before retrying | Unconditionally publishing another revision |

### Exactly-Once Effect Is Not Just a Checkbox

An engine may checkpoint operator state and source positions, yet external sinks may lack compatible commit protocols. An event or partial result can still double-write despite clean internal state recovery.

Define the **guarantee boundary** end-to-end: sources, dedup, state, staging, output revisions, downstream reports, and side outputs. Solutions combine transactional sinks, idempotent upserts, outbox/inbox patterns, or atomic replacements. Test crashes right at every boundary.

## 16. Determinism and Reproducibility

To verify which results an algorithm version produced, eliminate hidden non-determinism:

| Non-determinism source | Example | Control |
| --- | --- | --- |
| Wall-clock time | Filtering via `Instant.now` inside map | Pass fixed cutoff timestamps |
| Unseeded randomness | Random sampling/hashing | Record seeds/algorithms or use deterministic keys |
| Default locale/timezone | Parsing dates/money differently per host | Explicitly pass locale, `ZoneId`, and conversion rules |
| Floating-point reduction order | Parallel `double` sums vary by partition | Pick exact numeric types and tolerance/precision rules |
| Map iteration order | JSON/list serialization varies | Sort by meaningful keys |
| Live external lookups | `ProductCategory` mutates mid-backfill | Pin reference snapshots / as-of joins |
| Runtime/library upgrades | Normalizer behavior shifts | Track build/dependency versions and compatibility tests |
| Processing time | Rules applied by deploy time instead of `eventTime` | Define effective-time semantics explicitly |
| Mutable sources | Files overwritten before reprocess | Checksums, immutable snapshots, transaction cuts |

**Reproducibility** has two targets:

- **Semantic reproducibility:** identical contracted business outcomes, even if serialization order or insignificant formatting differs.
- **Bit-for-bit reproducibility:** byte-identical outputs requiring pinned ordering, formatting, runtimes, and serialization dependencies.

Pick the right target. If money contracts require exact 2 decimal places, never tolerate a 0.01 diff as "close enough." If scientific floats use `double`, specify approved error tolerances instead of byte-for-byte identity.

### Versions After Rollback

Deploying v2 and rolling back to v1 does **not revert published output to the exact old v1 revision**: input snapshots may have moved on. Keep semantic rule versions and output revisions separate — e.g., rule v1 yet dataset revision R8 over snapshot S73. Never mutate old labels to erase rollback history.

## 17. Testing Impact Plans and Reprocessing Scope

A plan is correct only if it **misses zero impacted results**. Tests must cover per-event fixtures and dependency mutations:

| Test | Expectation |
| --- | --- |
| 9-row fixture with one P03 replay | 8 unique events, P03 not double-charged |
| Shift `rate(A)` from 5% to 6% | Selects exact 4 category-A events |
| B/C unchanged | 4 `FeeRow`s reusable while assumptions hold |
| P01 fee | 5.00 → 6.00 |
| P03 fee | 2.50 → 3.00 |
| P05 fee | 6.00 → 7.20 |
| P07 fee | 1.50 → 1.80 |
| Day 26/11 | 15.00 → 16.00, retaining P02/B |
| Day 27/11 | 6.50 → 7.00 |
| Day 28/11 | 10.50 → 12.00 |
| Day 29/11 | Remains 2.00 |
| Total fees | 34.00 → 37.00; delta=3.00 |
| Input dated pre-effective date | Applies old logic per policy |
| Global rounding mode change | Predicate expands beyond category A alone |
| Category dimension edits retroactively | Finds facts via `productId` and valid-time, not old category alone |
| Dedup identity changes | Reprocesses from raw or lineage-complete sources |
| Timezone changes | Retracts from old day and adds to new day |
| Rebuild with reversed input order | Identical canonical results under commutative rules |
| Reprocess one partition twice | Outputs do not double |
| Crash post-staging, pre-ack | Retry does not append totals again |
| v2 output missing one dirty day | Validation FAILS, blocks publication |
| Missing reference snapshot | Refuses unpinned live fallback |
| Post-publish rollback | Serves explicit revision without falsifying provenance |

### Full vs. Incremental Cross-Checks

In test suites, run a **full v2 recompute** from input snapshots alongside **incremental v2** (v1 outputs + affected set). Compare every normalized output key across both.

Add seeded randomized property tests varying rates, amounts, categories, dates, and replay counts. Whenever full and incremental diverge, debug predicates, lineage, or publishing — never relax assertions lazily.

### Scope-Change Tests

Intentionally alter an extra dependency (such as rounding or category reference) while keeping the `ruleVersion` string unchanged. Tests must show that **manifest fingerprints or dependency metadata differ**, preventing the invalidation planner from trusting stale results based solely on matching version strings.

## 18. Operational Observability and Auditing

Metrics and report columns need clear names and units:

| Metric | Meaning |
| --- | --- |
| `reprocess_candidates_total` | Events/partitions flagged as candidates |
| `reprocess_recomputed_total` | Logical events successfully recomputed |
| `reprocess_reused_total` | Logical events proven equivalent and reused |
| `reprocess_dirty_partitions` | Partitions requiring rebuild |
| `reprocess_task_attempts_total` | Execution attempts including retries |
| `reprocess_task_failures_total{reason}` | Failures grouped by bounded reason codes |
| `reprocess_staging_bytes` | Unpublished staged artifact footprint |
| `reprocess_validation_failures_total` | Failed verification checks |
| `output_revision_published` | Current published revision/metadata |
| `reprocess_backlog` | Pending tasks awaiting execution |
| `reprocess_lag_seconds` | Delay from rule/source change to published update |
| `checkpoint_duration_seconds` | Checkpoint execution time |
| `sink_retry_total` | Sink write retry count |

Never put high-cardinality `eventId`, customer IDs, or payloads into metric labels. Event-level details belong in access-controlled lineage tables, logs, or audits with bounded retention. Attempt counters can exceed logical event counts; never reconcile transaction volumes against attempt counters.

### Sample Job Summary Report

~~~text
changeId: fee-policy-change-017
inputSnapshot: S72
targetRule: fee-rule-v2
rawMessages: 9
uniqueEvents: 8
replayMessages: 1
recomputedEvents: 4
reusedEvents: 4
dirtyDays: 2026-11-26, 2026-11-27, 2026-11-28
unaffectedDay: 2026-11-29
oldTotalUSD: 34.00
newTotalUSD: 37.00
deltaUSD: 3.00
validation: PASS
publishRevision: R7
~~~

These numbers are an **illustrative fixture**, not production job output. Reports must link directly to plans, snapshots, and validation evidence rather than emitting a bare `"SUCCESS"`.

## 19. Progressive Practice Exercises

### Exercise 1 — Distinguish Version Types

A fee-summing algorithm changes `codeBuild` while keeping `ruleVersion` identical; later, `ruleVersion` stays identical while the category reference snapshot changes. Identify all metadata needed to detect each case.

**Pass criteria:** Distinguishes code artifacts, semantic rules, configs, schemas, reference snapshots, input snapshots, and output revisions as independent axes.

### Exercise 2 — Hand-Compute Fixture Impact

From the 8 unique events, locate those matching the new `rate(A)`, compute v1/v2 fees, daily totals, and deltas, and note unchanged days.

**Pass criteria:** Finds 4 recomputed events, 3 dirty days, total shifting 34.00 → 37.00, and Nov 29 staying 2.00.

### Exercise 3 — Java Collections and Stream API

Run the Java demo and also print affected `eventId`s. Create rule v3 updating only `rate(B)` to 7%. Write a predicate selecting affected records from v2 to v3, then regroup by day.

**Pass criteria:** Predicate does not compare version strings alone; daily aggregates preserve A/C contributions.

### Exercise 4 — Rounding Config and Boundary Values

Generate small payments whose 2-decimal fees land right on rounding ties. Switch `HALF_UP` to `HALF_EVEN`. Compare full recompute against an incremental plan using a category-A-only predicate.

**Pass criteria:** Proves why a category-A-only predicate is incomplete and must widen scope.

### Exercise 5 — Retroactive Reference Versions

Switch a product's category from B to A effective before the transaction date, yet deliver the dimension update late. Use a temporal join to locate affected events, including those stamped category B in old outputs.

**Pass criteria:** Does not filter solely on old output categories; retracts from and adds to correct groups.

### Exercise 6 — Batch Staging and Retries

Plan 3 dirty days; inject a crash after writing Nov 28 to staging yet before updating task status. Retry the task and verify Nov 28 does not appear twice.

**Pass criteria:** Idempotent staging; validation passes only when all 3 days complete; old live revisions stay unmixed.

### Exercise 7 — Streaming and Distributed Execution

Design handling for event-time policy effective dates alongside a late event, a worker rebalance, and a slow sink using checkpoints, task keys, replays/backfills, and revisions.

**Pass criteria:** Final output matches full batch at identical snapshot/cutoff; zero dropped or double-counted events; per-output provenance preserved.

## 20. Pre-Production Checklist for Incremental Reprocessing

- [ ] Record semantic rule versions, build IDs, and output-affecting parameters.
- [ ] Record schemas, normalization, timezones, rounding, and reference snapshots.
- [ ] Record input snapshots/cutoffs or per-source positions.
- [ ] Record output revisions, keeping `producedBy` distinct from `validatedFor` on reuse.
- [ ] Never equate `algorithmVersion` with checkpoints or business versions.
- [ ] Maintain verified change impact specifications and effective intervals.
- [ ] Keep candidate predicates conservative: never omit inputs whose results can change.
- [ ] Propagate invalidation across all dependent group/report outputs.
- [ ] When windows or timezones change, update both old and new groups.
- [ ] When dedup or schemas change, retain raw sources sufficient to rebuild data.
- [ ] Never silently query live reference tables instead of pinned snapshots.
- [ ] Give both per-event and per-group outputs idempotent keys.
- [ ] Track states separately for plans, tasks, staging, and published revisions.
- [ ] Retrying a task never appends or double-adds totals.
- [ ] Validation compares full recompute against incremental on representative fixtures.
- [ ] Reconcile counts, sums, dirty partitions, and lineage at identical snapshots.
- [ ] Provide checkpoints/recovery and late-data/correction policies.
- [ ] Manage state migration when changing stateful operators or `ruleVersion`.
- [ ] Distributed runs enforce fencing/ownership, concurrency limits, and backpressure.
- [ ] Support clean rollbacks to explicit revisions without erasing old provenance.
- [ ] Monitoring distinguishes logical events from processing attempts.
- [ ] Never publish with missing dependencies or unpassed validation.

**Core point:** Tracking algorithm versions is meaningful when it accurately answers **"which rules and data produced this result, and which results are impacted by a change?"**. In DATA_PROCESSING, correct incremental processing combines **semantic versioning, dependency lineage, safe impact predicates, rebuild planning, verification, and idempotent publication**. Java Collections and the Stream API illustrate event selection and aggregation cleanly; in batch, streaming, or distributed deployments, you must also pin snapshots and manage event time, state, watermarks, backpressure, checkpoints, and sinks to reprocess as little as possible **while never missing records that need fixing**.
