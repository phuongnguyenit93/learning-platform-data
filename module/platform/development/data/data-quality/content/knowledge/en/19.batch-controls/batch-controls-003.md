# Reconciling Row Counts, Control Totals, and Data Partitions

## 1. Why Do Two Tables with the Same Row Count Still Not Necessarily Reconcile?

A pipeline in **DATA_QUALITY** receives daily POS sales events. The source manifest declares that the period **2026-12-09** must contain **12 logical transactions**, totaling **2,050 VND** (small amounts are used purely to illustrate the arithmetic). When checking after ingestion, operators observe:

- Number of **distinct event IDs** received: **12** — seemingly matching the expected 12.
- Number of **physical receipts** in the broker: **14** — 2 higher.
- Two received event IDs are redeliveries of already-present transactions.
- **One expected event was never received**, and **one event ID is outside the manifest**.
- The sum of amounts across the distinct received event IDs is **2,799**, not 2,050.

If a dashboard simply prints `COUNT(DISTINCT event_id)=12` and turns green, the batch gets certified despite **missing valid data, containing out-of-scope data, and having transport duplicates**. Proper reconciliation must separate these questions:

1. **Do row counts match?** Measured at which grain: receipt, logical event, validated record, or published record?
2. **Are they the exact right rows?** Are there missing/unexpected IDs, duplicates, conflicting revisions, or wrong partitions?
3. **Do control totals match?** Do monetary sums, quantities, debits/credits, and record counts by status match on metric, sign, currency, and cutoff?
4. **Is each partition correct?** Is an entire partition missing, misrouted, late, or masking discrepancies through offsetting across groups?
5. **Can it be proven and re-run?** Are there an independent manifest, source/run versions, watermark, detailed outcomes, and evidence?

Within the **Batch Controls** chapter, this lesson focuses on three check layers: **row count reconciliation**, **control totals reconciliation**, and **partition-level reconciliation**. They support the quality dimensions **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; they do not replace per-record checks or other rules.

### Learning Objectives

After this lesson, you can:

1. Define **grain, expected population, batch boundary, event-time cutoff, data source, and manifest independence**.
2. Reconcile counts across raw receipts → normalized logical events → validated → quarantined → accepted/published.
3. Calculate **missing, unexpected, duplicate receipt surplus, and matched coverage**, without confusing equal counts with equal ID sets.
4. Reconcile **control totals** using `NUMERIC/DECIMAL` with explicit currency, sign, units, aggregation contract, and tolerance.
5. Design **partition keys** and reconcile by channel, source, date/tenant; detect missing, extra, swapped, or late-finishing partitions.
6. Implement self-contained checks in **PostgreSQL** and a **Java 17 BigDecimal** reconciler, then build quality gates, dashboards, alerts, and replay workflows.

## 2. Lock the Batch Contract Before Checking Any Sum

The notion of a "batch" must have a defined **window and membership**, not simply "whatever rows happen to be present."

### 2.1. Defining a Control Batch

In this lesson, assume:

| Attribute | Lab value | Production requirement |
|---|---|---|
| `batch_id` | `POS-2026-12-09-A` | Stable identifier, unique per source/tenant. |
| `source_system` | `POS` | Provenance authenticating which source produced the data. |
| `tenant_id` | `training` | Never merge batches across tenants. |
| `business_date` | `2026-12-09` | Explicit business calendar and timezone. |
| Grain | One logical `SALE` event per source event ID/latest valid version at cutoff. | Retries differ from revisions/CDC corrections. |
| Currency | `VND` | Never sum multiple currencies directly. |
| Amount | Decimal `gross_amount` with contract meaning. | Never mix gross with net/tax/discount. |
| Partition key | `(business_date, channel)`. | Never partition by ingestion timestamp if KPIs are by business date. |
| Expected population | 12 finalized source event IDs. | Independent manifest confirmed as finalized. |
| Cutoff | Closed source snapshot; simulated at a fixed `knowledge_cutoff`. | Includes watermark, allowed lateness, and version. |
| Policy | `batch_control_rule_version=v1`. | Records count/sum/currency/sign/tolerance/partition rules. |

**Important:** `business_date` here is the business date **defined by the source timezone/contract**. If ingested in UTC, convert using the effective timezone and proper business calendar; never blindly use `DATE(ingested_at)` as the partition key and treat it as the sales date.

### 2.2. Grains Commonly Confused

| Grain | What does one row mean? | Risk if misused |
|---|---|---|
| **Transport receipt** | One message delivery by broker/connector. | Retries inflate `COUNT(*)` with no new business events. |
| **Logical source event** | One event with source-defined ID/version. | Confuses CDC revisions or payload conflicts with pure duplicates. |
| **Validated event** | Logical event eligible for control evaluation. | Counting only valid records makes rejected errors vanish from expected population. |
| **Quarantined event** | Logical event held from publishing, with reason/evidence. | Not counted in accepted, yet must remain accounted for. |
| **Published business effect** | Transaction committed at consumer with idempotency. | Not always 1:1 with raw events if corrections/tombstones exist. |
| **Expected manifest member** | Source event/partition guaranteed to appear. | Relying solely on observed misses total source loss. |

A repeated receipt is not automatically a duplicate sale. A valid version 2 of a source event is not automatically a transport retry of version 1. For the same `event_id` and same source version with conflicting payloads, **quarantine/conflict**—never use `MAX(amount)` or `DISTINCT` to clean up metrics.

### 2.3. Defining Three Denominators

- **Expected:** events/batches/partitions required per authoritative source, after locking `as_of`, SLA, and applicability.
- **Observed logical:** event IDs received and identity-resolved (including out-of-manifest events if received).
- **Evaluated/eligible:** events with sufficient data to evaluate a specific metric/rule, recording exclusions/missing dependencies.

If expected lacks a list of event IDs and only provides `expected_count=12`, you can check **count difference** and **sum difference**, yet **cannot pinpoint which specific event is missing**. Never synthesize expected IDs from observed and claim 100% coverage.

### 2.4. The Manifest Must Be Independent of the Data Being Reconciled

A manifest emitted by the producer/ledger/control plane after batch completion may contain:

```text
manifest_id / manifest_version / source_system / tenant_id
business_date / batch_id / partition_key / schema_version
expected_logical_count / expected_total_amount / currency
expected_event_ids_ref (if available) / expected_sequence_ranges
source_snapshot_id / source_watermark / closed_at
producer_approval / checksum_spec_version / signature
```

A manifest built via `SELECT COUNT(*) FROM destination` after ingestion can miss the exact same rows the target is missing; comparing against it **always vacuously matches**. You need a **sufficiently independent control source**: source manifest, CDC high watermark, ledger/cutoff totals, or a separate partition contract. Also store provenance/approval of control totals so a bad producer control figure does not falsely validate the pipeline.

## 3. Illustrative Dataset: Equal Row Counts, Different Events

The batch expects **12 logical events**, split across three partitions on business date `2026-12-09`, source POS, tenant training, currency VND.

### 3.1. Authoritative Detailed Manifest in the Example

| Expected event | Channel (partition) | Expected amount (VND) |
|---|---|---:|
| e01 | WEB | 100 |
| e02 | WEB | 150 |
| e03 | WEB | 200 |
| e04 | WEB | 250 |
| e05 | APP | 120 |
| e06 | APP | 180 |
| e07 | APP | 220 |
| e08 | STORE | 80 |
| e09 | STORE | 130 |
| e10 | STORE | 170 |
| e11 | STORE | 200 |
| e12 | STORE | 250 |
| **Total** | | **2,050** |

Totals by partition:

| Partition | Expected count | Expected control total |
|---|---:|---:|
| WEB | 4 | 700 |
| APP | 3 | 520 |
| STORE | 5 | 830 |
| **Total** | **12** | **2,050** |

In real systems, a manifest might store only **counts/totals** per partition without per-event expected amounts. The expected detail table here serves as a **golden dataset for ID matching and verification calculations**, assumed to be supplied independently by an authoritative source.

### 3.2. Raw Ingress Has 14 Receipts

| Receipt | Event ID | Channel | Amount | Explanation |
|---|---|---|---:|---|
| r01 | e01 | WEB | 100 | First receipt. |
| r02 | e02 | WEB | 150 | First receipt. |
| r03 | e03 | WEB | 200 | First receipt. |
| r04 | e04 | WEB | 250 | First receipt. |
| r05 | e05 | APP | 120 | First receipt. |
| r06 | e06 | APP | 180 | First receipt. |
| r07 | e07 | APP | 220 | First receipt. |
| r08 | e08 | STORE | 80 | First receipt. |
| r09 | e09 | STORE | 130 | First receipt. |
| r10 | e10 | STORE | 170 | First receipt. |
| r11 | e11 | STORE | 200 | First receipt. |
| r12 | e03 | WEB | 200 | **Transport redelivery** same version/payload as e03. |
| r13 | e09 | STORE | 130 | **Transport redelivery** same version/payload as e09. |
| r14 | e99 | STORE | 999 | **Unexpected event ID** outside manifest. |
| *Not received* | **e12** | STORE | **250 expected** | **Missing expected event**. |

Receipts r12/r13 are assumed verified to match the original receipt's **source/version, canonical payload, and signature**. In the SQL/Java demos, consistent values are used for identification. Never treat all rows sharing an ID as retries when payloads/versions conflict.

### 3.3. Four Different "Total Row Count" Numbers

```text
Expected logical events:                12   (e01..e12)
Physical ingress receipts:              14   (r01..r14)
Distinct received logical event IDs:    12   (e01..e11, e99)
Matched expected event IDs:             11   (e01..e11)
Missing expected event IDs:              1   (e12)
Unexpected event IDs:                    1   (e99)
Verified duplicate receipt surplus:     2   (r12,r13)
```

Expected count **12** equals distinct observed **12**, yet **the two ID sets are not equal**:

\[
E=\{e01,e02,\ldots,e12\},\quad
O=\{e01,e02,\ldots,e11,e99\}.
\]

\[
|E|=|O|=12,\quad |E\cap O|=11,\quad
|E\setminus O|=|O\setminus E|=1.
\]

**Therefore `|E|=|O|` does not imply `E=O`.** Missing and unexpected items can cancel out in counts, even when reconciled **per partition**.

### 3.4. Control Totals Across Different Populations

| Population | Formula | Total amount |
|---|---|---:|
| **Expected authoritative** | WEB 700 + APP 520 + STORE 830 | **2,050** |
| **Matched expected IDs, deduped** | e01–e11 | **1,800** |
| **Distinct received IDs, including e99** | e01–e11 + 999 | **2,799** |
| **All physical receipts** | 1,800 + 200 (r12) + 130 (r13) + 999 | **3,129** |

Deltas:

\[
\Delta_{\text{matched}}=1800-2050=\boxed{-250}
\]

because expected e12 of amount 250 is missing.

\[
\Delta_{\text{distinct observed}}=2799-2050
=999-250=\boxed{+749}.
\]

\[
\Delta_{\text{raw receipts}}=3129-2050
=999+200+130-250=\boxed{+1079}.
\]

**Do not** report `3,129` as "received sales" because it adds redeliveries; **do not** report `2,799` as "valid batch sales" because it includes out-of-scope e99. `1,800` is only the currently matched total—missing one of the 12 expected events—so it is **not** the final batch total either.

### 3.5. Why the STORE Partition Is Especially Misleading

| Channel | Expected count / sum | Observed unique count / sum | Matched IDs count / sum | Missing / unexpected |
|---|---|---|---|---|
| WEB | 4 / 700 | 4 / 700 | 4 / 700 | 0 / 0 |
| APP | 3 / 520 | 3 / 520 | 3 / 520 | 0 / 0 |
| STORE | **5 / 830** | **5 / 1,579** | **4 / 580** | **1 / 1** |
| **Total** | **12 / 2,050** | **12 / 2,799** | **11 / 1,800** | **1 / 1** |

In partition STORE, **observed unique count = expected count = 5** because e99 offsets e12. Even a per-partition `COUNT(DISTINCT event_id)` check can **falsely PASS** without set membership/sequence/manifest verification. Total amount exposes the +749 delta yet still does not separately explain missing e12 and extra e99; **counts, control totals, and ID reconciliation** are all needed.

## 4. Row Count Reconciliation: What to Count, When, and by Which State?

### 4.1. Basic Set Formulas

With `E` as expected IDs and `O` as observed logical IDs at cutoff:

\[
\mathrm{Matched}=|E\cap O|,\qquad
\mathrm{Missing}=|E\setminus O|,\qquad
\mathrm{Unexpected}=|O\setminus E|.
\]

\[
\mathrm{Observed}= \mathrm{Matched}+\mathrm{Unexpected},
\quad
\mathrm{Expected}= \mathrm{Matched}+\mathrm{Missing}.
\]

Hence:

\[
\mathrm{Observed}-\mathrm{Expected}
=\mathrm{Unexpected}-\mathrm{Missing}.
\]

In the example `12-12=1-1=0`. This equation proves why a **zero net count difference** can mask two opposite-sign discrepancies.

**Matched coverage**:

\[
\mathrm{MatchedCoverage}
=\frac{|E\cap O|}{|E|}
=11/12\approx\boxed{91.67\%}.
\]

**Unexpected rate over observed unique**:

\[
\mathrm{UnexpectedRate}=1/12\approx8.33\%.
\]

**Verified transport redelivery surplus rate**:

\[
\mathrm{RedeliverySurplusRate}
=\frac{14-12}{14}
=2/14\approx14.29\%.
\]

These three denominators **differ** and are not interchangeable. When conflicting payloads exist, never count all surplus receipts as **verified redeliveries**; separate `same-key-conflict` from verified retries.

### 4.2. Counting and Preserving Downstream States

A real pipeline may further classify received events into:

- `ACCEPTED`: passes rules and accepted for consumer scope.
- `QUARANTINED`: isolated due to contract/identity/security failures.
- `RETRY_SCHEDULED`: temporary dependency not yet ready.
- `REVIEW_PENDING`: awaits business decision.
- `NOT_EVALUATED`: unable to evaluate a specific rule yet.
- `UNEXPECTED`: received yet outside manifest/partition, requires reconciliation.

Do not equate `Matched=Accepted`. An expected event received with the right ID yet violating a validity rule on amount is still **MATCHED on presence**, while **FAILing a quality rule** and potentially being **QUARANTINED**. These quality dimensions must remain independent.

For a **consistent state snapshot**, you may enforce the invariant:

\[
\mathrm{ReceivedLogicalEvents}
=\mathrm{Accepted}+\mathrm{Quarantined}
+\mathrm{RetryPending}+\mathrm{ReviewPending}
+\mathrm{OtherExplicitStates}
\]

**only if** the states form a partition, each event has exactly one current disposition, and the snapshot is frozen at the same cutoff. Never add historical attempts or initial states together with current states.

### 4.3. A System Can Lose an Entire Partition

If expected includes partition `(date=2026-12-09,channel=APP)` with 3 events yet the connector failed to read that partition, a query doing only `GROUP BY channel` on the observed table will **omit the APP row entirely**, rather than returning count 0. Build the **partition universe from the manifest**, then `LEFT JOIN` observed counts, applying `COALESCE(count,0)` in metrics. **Never generate the manifest from observed**, because a completely missing partition vanishes from the denominator.

### 4.4. When ID-Level Verification Information Is Unavailable

Some sources provide only per-partition counts. In that case:

1. Certify **per-partition counts/totals** within the scope backed by evidence.
2. Never claim **ID-level completeness** if the manifest lacks IDs, sequence bounds, or an independent reconciliation source.
3. You may use sequence gaps or CDC offsets to detect missing items if the contract guarantees contiguous sequences; know legitimate gap cases.
4. Record `control_check_type=COUNT_ONLY/TOTAL_ONLY/KEY_SET` and `evidence_scope`.
5. For high-risk data, request the producer to add ID manifests or source ledger reconciliation.

## 5. Control Totals: Measuring Values, Not Just Counting Rows

A **control total** is a defined aggregation computed by both source and target over the **same population, same units, same point in time, and same rules**. A control total need not be a monetary SUM; depending on the data product, it can be:

- `SUM(gross_amount)`, `SUM(net_amount)`, `SUM(quantity)` by currency and event type;
- Count of `DISTINCT order_id` and receipt count after excluding verified retries;
- Counts of `DELETE/INSERT/UPDATE` by CDC operation;
- Count of quarantined/reviewed records, count of unmatched foreign keys;
- `MIN/MAX(event_time)`, watermark, lower/upper sequence bounds;
- Debit/credit totals in double-entry accounting **with proper signs**, in the same accounting scope;
- **Contract-bound hashes/digests** to compare record-level value sets/manifests; never mistake naive hash sums for collision-free guarantees.

### 5.1. Lock Denominator, Units, and Signs Before Summing

Before reconciling amounts, lock down:

| Check | Example | Risk if omitted |
|---|---|---|
| Specific column | `gross_amount`, not `net_amount`. | Two totals both called "sales" carry different meanings. |
| Currency | VND vs VND. | 100 USD + 100 VND is not 200 VND. |
| Scale unit | Dong, thousand dong, cents, or fixed decimal. | 1,000x discrepancy even when row counts match. |
| Sign and event type | SALE positive, REFUND per contract sign rules. | Blindly taking `ABS(refund)` corrupts net revenue. |
| Missing values | `amount IS NULL` is missing eligible input. | `SUM` silently skips NULLs, producing "plausible" totals. |
| Rounding | Rounding applied per record or after SUM. | Both sides may drift by units due to differing policies. |
| Grain | One logical event and right source version. | Retries/CDC double-count totals. |
| Event scope | Only events within the finalized batch, timezone, cutoff. | Mixing dates, batches, and late corrections. |

Use `NUMERIC` in PostgreSQL and `BigDecimal` in Java. **Never use binary floating-point** to store money and compare exact equality, as representation errors can alter reconciliation outcomes. Distinguish **approved tolerance** (e.g., rounding) from picking an arbitrary number to ignore inconsistencies.

### 5.2. Right Count, Wrong Amount

In the example, distinct observed count equals expected count (12), yet the total is:

\[
\Delta_{\mathrm{amount}}=2,799-2,050=+749.
\]

In STORE:

\[
\Delta_{\mathrm{STORE}}=1,579-830=+749.
\]

Looking only at raw receipts `SUM(amount)`:

\[
3,129-2,050=+1,079.
\]

**Do not "balance" the delta by arbitrarily dropping e99** and declaring the batch PASS. After separating e99, matched amount is 1,800, still missing expected e12 of 250. Both the **figures and the list of missing/unexpected items** are needed, not just the net delta.

### 5.3. Equal Totals Still Do Not Prove Individual Records Are Right

Suppose there are no missing/extra IDs, yet in partition APP:

| Event | Expected amount | Observed amount | Delta |
|---|---:|---:|---:|
| e05 | 120 | 130 | +10 |
| e06 | 180 | 170 | −10 |
| e07 | 220 | 220 | 0 |
| **Total** | **520** | **520** | **0** |

Both `COUNT`s equal 3; both `SUM`s equal 520. Yet **two of three records have wrong values** if manifest amounts are authoritative. Two errors **cancel out**, so `ACCURACY_PASS` cannot be concluded from control totals. You also need:

- Record-level matching on `(event_id, version, amount)`.
- `SUM(ABS(observed_amount-expected_amount))` over matched IDs, which equals **20** here.
- Mismatched row count: **2**.
- Source evidence, value/currency tolerances, and correction logic.

**Note:** sum of absolute differences is meaningful only when reliable per-event reference amounts exist; never fabricate per-ID references when the manifest has only partition totals.

### 5.4. Using Hashes for Reconciliation Requires a Strict Contract

Some pipelines use `CRC`/checksums/content hashes. Do not simply add row hashes and treat equal sums as identical sets. Require:

1. **Canonical serialization** specifying field order, delimiters/length prefixes, Unicode normalization, NULLs, decimal scale, and timezone.
2. **Deterministic ordering** by key/sequence when computing a batch digest; both sides must share the standard.
3. **Locked algorithm and version** (e.g., SHA-256) stored with the run.
4. **Population** already properly deduped/revisioned with no undeclared extras/missing rows.
5. Treat digests as a **low-collision-probability supplemental control**, not sole proof of every quality dimension.

If the source provides only `SUM(amount)`, never describe the check as "all record values verified." **Control total reconciliation = contract-level sum verification; record-level accuracy = a separate check target.**

### 5.5. Tolerances Must Have Scope and Justification

You can compute:

\[
\mathrm{AbsoluteDelta}
=|\mathrm{ObservedTotal}-\mathrm{ExpectedTotal}|.
\]

\[
\mathrm{RelativeDelta}
=\frac{|\mathrm{ObservedTotal}-\mathrm{ExpectedTotal}|}
{|\mathrm{ExpectedTotal}|}
\]

**only when the denominator is non-zero and business-meaningful**. For expected total = 0, relative delta is undefined; never divide by 1 and call it an error rate. For accounting sums where positive and negative entries cancel, relative delta can also be meaningless; check gross debits/credits or sum of absolute values alongside net totals.

Example gate:

```text
amount_control_pass =
    expected_total is valid
    AND observed_total is valid
    AND expected_currency = observed_currency
    AND abs(observed_total - expected_total) <= approved_tolerance
```

**Never let a tolerance of 10 units allow two records off by +10 and −10 to pass record-level checks.** A passing control total is one separate outcome and never overrides FAILs on accuracy/consistency rules.

## 6. Data Partitions: How Granularly to Control Without Hiding Errors?

### 6.1. Partition Keys from the Business Contract

Example partitioning by:

```text
(source_system='POS',
 tenant_id='training',
 business_date='2026-12-09',
 channel IN ('WEB','APP','STORE'),
 event_type='SALE',
 currency='VND')
```

If a dashboard counts only by `ingest_date`, a 23:59 event on Dec 09 arriving after midnight lands in the Dec 10 ingest partition, leaving Dec 09 short and Dec 10 over. Never conflate event time, business time, and ingestion time.

A **partition** can be a folder/file, Kafka topic-partition, database shard, or manifest-defined logical group. This lesson uses **logical partition keys**, without assuming a 1:1 correspondence to physical directories.

### 6.2. Partition Keys Must Be Stable and Versioned

When a producer renames channel `APP` to `MOBILE_APP`:

- If renamed under an approved taxonomy, compare via a shared `taxonomy_version` mapping.
- If a genuinely new channel launched, create a new partition with a clear effective date and expected controls.
- If raw channel does not match the taxonomy, quarantine/flag unknown; never lump it into `OTHER` just to match total counts.
- If the same event ID suddenly switches partitions between two receipts of the same version, raise an identity/partition conflict before counting.

A record **misrouted** from STORE to WEB can leave total batch count and sum **unchanged** while both partitions are wrong. If two events swap partitions and share the same amount, even per-partition counts and sums match: only **event/partition membership** or properly defined detail digests catch it.

### 6.3. Build the Partition Universe from the Expected Manifest

Suppose the manifest expects three partitions: WEB, APP, and STORE. To catch a wholly missing partition:

```text
Expected partition universe: WEB, APP, STORE
Observed partition universe: WEB, STORE
Required reconciliation output: WEB, APP(count=0), STORE
```

`LEFT JOIN` from the expected universe so APP remains in the output with `observed_n=0`. To detect **out-of-manifest partitions**, add an observed→expected anti-join or use `FULL OUTER JOIN` across the partition universe. Never run expected `LEFT JOIN` alone and ignore invalid new source partitions.

### 6.4. Offset Discrepancies Can Make a Partition Look Healthy

In the STORE example:

```text
expected_count:         5
observed_unique_count:  5
matched_expected_ids:   4
missing_expected_ids:   1  (e12)
unexpected_ids:         1  (e99)
expected_amount:        830
observed_unique_amount: 1579
matched_amount:         580
```

Looking only at expected=5 and actual=5 produces a false PASS. Instead report:

- `PARTITION_COUNT_MATCH = true` (count comparison only).
- `PARTITION_KEY_SET_MATCH = false`.
- `PARTITION_TOTAL_MATCH = false`.
- `BATCH_READY_FOR_CERTIFICATION = false`.

**One passing control does not mean all controls pass.** Overall status must follow contracted gates and severities.

## 7. Batch Closing Times, Late Data, and Corrections

### 7.1. Three Different Timestamps

| Timestamp | Meaning | Used for |
|---|---|---|
| `event_at` / business time | When the transaction occurred per source. | Choosing business-date partition. |
| `ingested_at` | When broker/pipeline received it. | Measuring latency, retries, and freshness. |
| `knowledge_cutoff` / `as_of` | Which information set is visible when evaluating the batch. | Deterministic replay without reading "the future." |

Also track `source_watermark`/`manifest_closed_at` indicating through what range the producer emitted expected events; `allowed_lateness` defines accepted lateness. A partition prior to its watermark should be `NOT_EVALUATED/IN_PROGRESS` for **final completeness**, rather than prematurely marking `PASS` or `FAIL`.

### 7.2. State Machine for a Batch

```mermaid
stateDiagram-v2
    [*] --> EXPECTED
    EXPECTED --> RECEIVING: Manifest created
    RECEIVING --> WAITING_FOR_WATERMARK: Ingestion active
    WAITING_FOR_WATERMARK --> CLOSED: Source watermark / cutoff
    CLOSED --> RECONCILING: Snapshot frozen
    RECONCILING --> RECONCILED_PASS: All required controls pass
    RECONCILING --> RECONCILED_FAIL: Required controls fail
    RECONCILING --> NOT_EVALUATED: Missing reference/config/evidence
    RECONCILED_FAIL --> CORRECTION_PENDING: Producer fix / backfill
    CORRECTION_PENDING --> REEVALUATING: New run/version
    REEVALUATING --> RECONCILED_PASS: New controls pass
    REEVALUATING --> RECONCILED_FAIL: Still mismatched
    RECONCILED_PASS --> [*]
```

**These are evaluation version transitions**, not overwrites of the old `RECONCILED_FAIL` record. A batch may have an initial evaluation version `FAIL` (missing e12) and a new version `PASS` after the source supplies e12 and resolves e99. Preserve both and link `replay_parent_run`/`comparison_version`.

### 7.3. Never Exclude Errors from Quality Just Because Data Arrived Late

When e12 arrives after cutoff:

1. Record the raw receipt and source version with actual receipt timestamp.
2. Route to the proper business partition `2026-12-09/STORE` instead of pushing it into the arrival-date period.
3. Validate ID/version, amount, currency, schema, uniqueness, and security just like every other event.
4. If policy allows post-close corrections, create a **new reconciliation run** without mutating old history.
5. Reconcile expected vs received **as of the new cutoff**; resolve out-of-manifest e99 as well, not just filling e12.
6. Notify downstream consumers if provisional data already published requires backfill/retraction.

Before SLA, mark `CHECK_PENDING_WATERMARK`. Past SLA, missing partitions/events should emit `SOURCE_PRESENCE_FAIL` when expected evidence suffices, rather than staying pending indefinitely.

### 7.4. CDC and Multiple Event Versions

A source emitting `INSERT/UPDATE/DELETE` can send multiple change events for one business key. Lock the **counting unit**:

- **Change-event count:** each operation in the CDC stream is an event with sequence/offset; verifies log completeness.
- **Current-state row count:** only rows active in the final snapshot per version and tombstones; verifies target table.
- **Transaction/order count:** logical business transactions; revisions/corrections do not increment the count.

Counting `INSERT + UPDATE` as two orders when the manifest counts one order causes false reconciliation FAILs. Deleting tombstones to "match SUM" drops `DELETE` state from the current snapshot. Version `operation_semantics`, `snapshot_mode`, and representative selection rules; never compare mismatched grains.

## 8. PostgreSQL: Reconciling Counts, Sums, Missing, and Unexpected per Partition

The query below is **self-contained and runs directly on PostgreSQL** without production tables. `expected` is the lesson's detailed manifest; `raw_receipts` are the 14 actual receipt messages, sharing source/tenant/batch/date, version `v1`, and currency VND as specified.

### 8.1. Self-Contained Query

```sql
WITH
expected(event_id, channel, amount, currency) AS (
    VALUES
        ('e01'::text,'WEB'::text,100::numeric,'VND'::text),
        ('e02','WEB',150,'VND'),
        ('e03','WEB',200,'VND'),
        ('e04','WEB',250,'VND'),
        ('e05','APP',120,'VND'),
        ('e06','APP',180,'VND'),
        ('e07','APP',220,'VND'),
        ('e08','STORE',80,'VND'),
        ('e09','STORE',130,'VND'),
        ('e10','STORE',170,'VND'),
        ('e11','STORE',200,'VND'),
        ('e12','STORE',250,'VND')
),
raw_receipts(
    receipt_id, event_id, channel, amount,
    currency, source_version, payload_sig
) AS (
    VALUES
        ('r01'::text,'e01'::text,'WEB'::text,100::numeric,
         'VND'::text,'v1'::text,'sig01'::text),
        ('r02','e02','WEB',150,'VND','v1','sig02'),
        ('r03','e03','WEB',200,'VND','v1','sig03'),
        ('r04','e04','WEB',250,'VND','v1','sig04'),
        ('r05','e05','APP',120,'VND','v1','sig05'),
        ('r06','e06','APP',180,'VND','v1','sig06'),
        ('r07','e07','APP',220,'VND','v1','sig07'),
        ('r08','e08','STORE',80,'VND','v1','sig08'),
        ('r09','e09','STORE',130,'VND','v1','sig09'),
        ('r10','e10','STORE',170,'VND','v1','sig10'),
        ('r11','e11','STORE',200,'VND','v1','sig11'),
        ('r12','e03','WEB',200,'VND','v1','sig03'),
        ('r13','e09','STORE',130,'VND','v1','sig09'),
        ('r14','e99','STORE',999,'VND','v1','sig99')
),
receipt_profile AS (
    SELECT
        event_id,
        COUNT(*) AS receipt_n,
        COUNT(DISTINCT (
            channel, amount, currency, source_version, payload_sig
        )) AS payload_variants,
        MIN(receipt_id) AS representative_receipt
    FROM raw_receipts
    GROUP BY event_id
),
canonical AS (
    -- Pick a representative ONLY when receipts of the same ID
    -- share identical version, payload, and control attributes.
    -- Conflicts must be flagged via receipt_profile; never drop silently.
    SELECT
        r.event_id, r.channel, r.amount,
        r.currency, r.source_version
    FROM raw_receipts AS r
    JOIN receipt_profile AS p
      ON p.event_id = r.event_id
     AND p.representative_receipt = r.receipt_id
    WHERE p.payload_variants = 1
),
partition_universe AS (
    SELECT channel FROM expected
    UNION
    SELECT channel FROM canonical
),
expected_partitions AS (
    SELECT channel, COUNT(*) AS expected_n,
           SUM(amount) AS expected_amount
    FROM expected
    GROUP BY channel
),
observed_partitions AS (
    SELECT channel, COUNT(*) AS observed_unique_n,
           SUM(amount) AS observed_unique_amount
    FROM canonical
    GROUP BY channel
),
matched_partitions AS (
    -- Compare both event ID and partition assignment.
    SELECT e.channel, COUNT(*) AS matched_n,
           SUM(a.amount) AS matched_observed_amount
    FROM expected AS e
    JOIN canonical AS a
      ON a.event_id = e.event_id
     AND a.channel = e.channel
    GROUP BY e.channel
),
missing_partitions AS (
    SELECT e.channel, COUNT(*) AS missing_in_partition_n
    FROM expected AS e
    LEFT JOIN canonical AS a
      ON a.event_id = e.event_id
     AND a.channel = e.channel
    WHERE a.event_id IS NULL
    GROUP BY e.channel
),
unexpected_partitions AS (
    SELECT a.channel, COUNT(*) AS unexpected_in_partition_n
    FROM canonical AS a
    LEFT JOIN expected AS e
      ON e.event_id = a.event_id
     AND e.channel = a.channel
    WHERE e.event_id IS NULL
    GROUP BY a.channel
),
partition_result AS (
    SELECT
        u.channel,
        COALESCE(e.expected_n, 0) AS expected_n,
        COALESCE(o.observed_unique_n, 0) AS observed_unique_n,
        COALESCE(m.matched_n, 0) AS matched_n,
        COALESCE(x.missing_in_partition_n, 0)
            AS missing_in_partition_n,
        COALESCE(y.unexpected_in_partition_n, 0)
            AS unexpected_in_partition_n,
        COALESCE(e.expected_amount, 0::numeric)
            AS expected_amount,
        COALESCE(o.observed_unique_amount, 0::numeric)
            AS observed_unique_amount,
        COALESCE(m.matched_observed_amount, 0::numeric)
            AS matched_amount
    FROM partition_universe AS u
    LEFT JOIN expected_partitions AS e
      ON e.channel = u.channel
    LEFT JOIN observed_partitions AS o
      ON o.channel = u.channel
    LEFT JOIN matched_partitions AS m
      ON m.channel = u.channel
    LEFT JOIN missing_partitions AS x
      ON x.channel = u.channel
    LEFT JOIN unexpected_partitions AS y
      ON y.channel = u.channel
),
preflight AS (
    SELECT
        COUNT(*) FILTER (
            WHERE payload_variants > 1
        ) AS conflicting_event_ids,
        SUM(receipt_n) AS raw_receipts,
        SUM(receipt_n - 1) FILTER (
            WHERE payload_variants = 1
        ) AS verified_redelivery_surplus
    FROM receipt_profile
)
SELECT
    CASE WHEN GROUPING(p.channel) = 1
         THEN '__ALL__' ELSE p.channel END AS partition_name,
    SUM(p.expected_n) AS expected_n,
    SUM(p.observed_unique_n) AS observed_unique_n,
    SUM(p.matched_n) AS matched_n,
    SUM(p.missing_in_partition_n) AS missing_in_partition_n,
    SUM(p.unexpected_in_partition_n)
        AS unexpected_in_partition_n,
    SUM(p.expected_amount) AS expected_amount,
    SUM(p.observed_unique_amount) AS observed_unique_amount,
    SUM(p.matched_amount) AS matched_amount,
    SUM(p.observed_unique_amount) - SUM(p.expected_amount)
        AS observed_minus_expected_amount,
    pf.conflicting_event_ids,
    pf.raw_receipts,
    COALESCE(pf.verified_redelivery_surplus, 0)
        AS verified_redelivery_surplus
FROM partition_result AS p
CROSS JOIN preflight AS pf
GROUP BY ROLLUP(p.channel),
         pf.conflicting_event_ids,
         pf.raw_receipts,
         pf.verified_redelivery_surplus
ORDER BY GROUPING(p.channel), p.channel;
```

### 8.2. Results to Verify

| Partition | Expected n | Observed unique n | Matched n | Missing | Unexpected | Expected amount | Observed unique amount | Matched amount | Delta observed−expected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| APP | 3 | 3 | 3 | 0 | 0 | 520 | 520 | 520 | 0 |
| STORE | 5 | 5 | 4 | **1** | **1** | 830 | 1,579 | 580 | **+749** |
| WEB | 4 | 4 | 4 | 0 | 0 | 700 | 700 | 700 | 0 |
| **__ALL__** | **12** | **12** | **11** | **1** | **1** | **2,050** | **2,799** | **1,800** | **+749** |

Preflight columns are identical across partitions: `conflicting_event_ids=0`, `raw_receipts=14`, `verified_redelivery_surplus=2`. These represent **batch-wide ingress metadata**—do not add them four times just because they repeat on result rows.

**Notes on reading the results:**

1. `GROUP BY ROLLUP` emits the summary row `__ALL__`; if an actual channel were named `__ALL__`, never rely on this text label to distinguish totals. Production should emit `GROUPING(channel) AS is_total` or use a separate JSON/metric type.
2. `partition_universe` takes the **union** of expected and observed partitions, catching unexpected partitions too. Expected-only `LEFT JOIN` would miss out-of-manifest partitions unless paired with an anti-join.
3. `missing_in_partition_n` indicates missing **event+partition membership**, not necessarily an absent event: an event recorded under the wrong channel counts as missing in its expected partition and unexpected in its target partition despite existing globally. To distinguish this, add a **mispartitioned events** rule reconciling IDs across both sides.
4. `payload_variants>1` is a **conflict**; never use `MIN(receipt_id)` to pick the "right" payload. The simulation has 0 conflicts. Production must **BLOCK/NOT_EVALUATED** the affected scope if conflicts remain unresolved—never declare canonical complete just because the query excluded conflicts.
5. `SUM` over `canonical` assumes amounts/currencies were checked non-null and uniformly VND. Real data needs separate invalid/null controls and must never `COALESCE(raw amount,0)` to make totals look right.
6. If the manifest has only expected totals without event IDs, run partition `COUNT/SUM` queries, **never** using the demo expected table to fabricate unproven ID gaps.

### 8.3. A Short Query Proving "Equal Sums Still Fail"

The snippet below simulates APP having two offsetting wrong event amounts:

```sql
WITH pairs(event_id, expected_amount, observed_amount) AS (
    VALUES
        ('e05'::text, 120::numeric, 130::numeric),
        ('e06', 180, 170),
        ('e07', 220, 220)
)
SELECT
    COUNT(*) AS matched_ids,
    SUM(expected_amount) AS expected_sum,
    SUM(observed_amount) AS observed_sum,
    SUM(observed_amount - expected_amount) AS signed_delta,
    SUM(ABS(observed_amount - expected_amount))
        AS absolute_row_delta_sum,
    COUNT(*) FILTER (
        WHERE observed_amount <> expected_amount
    ) AS mismatched_rows
FROM pairs;
```

Result:

```text
matched_ids = 3
expected_sum = 520
observed_sum = 520
signed_delta = 0
absolute_row_delta_sum = 20
mismatched_rows = 2
```

This can be computed only when **per-event `expected_amount`** is reliable evidence and both values share the same unit/meaning. If both source and destination suffered from the same buggy mapping, matching a similarly flawed manifest does not prove **absolute accuracy**; high-risk workflows require an independent reconciliation source.

## 9. PostgreSQL on Real Data: Manifest as Denominator Source

A real system typically separates:

```text
dq_batch_manifest_partitions(
  run_id, source_system, tenant_id, business_date,
  channel, event_type, currency,
  expected_n, expected_amount,
  source_manifest_id, manifest_version,
  source_watermark, closed_at
)

dq_batch_canonical_events(
  run_id, source_system, tenant_id,
  event_id, source_event_version,
  business_date, channel, event_type, currency,
  amount, disposition, payload_digest,
  source_event_at, ingested_at
)

dq_batch_control_results(
  run_id, control_rule_version, partition_key,
  expected_n, observed_n, eligible_amount_n,
  expected_total, observed_total,
  count_outcome, amount_outcome, partition_outcome,
  reason_code, knowledge_cutoff, evaluated_at
)
```

All tables here are **suggested practice schemas**, not assumed pre-existing. `:run_id` is a client/application bind parameter; queries using this placeholder must be executed via a driver or parameter substitution in your lab environment.

### 9.1. Pre-Aggregation Constraints

Before summing, verify:

- The manifest has **one row** per `(run,source,tenant,business_date,channel,event_type,currency,manifest_version)` after selecting the right version, with no null partition keys.
- Expected counts are non-negative; expected amounts have numeric types and valid scale/currency/semantics.
- Canonical state has **one valid representative** per logical event at cutoff, with no illegal identity/revision duplicates.
- Raw receipts and conflicts are audited separately; one canonical row does not represent multiple logical events.
- `disposition` has an explicit outcome; quarantined and unexpected records **do not vanish** just because they are unpublished.
- `manifest.closed_at` and `source_watermark` satisfy comparison preconditions; data arriving post-cutoff belongs to another replay/run version.
- `event_type` is uniform: never silently mix SALE and REFUND with differing sign rules.

**Query for duplicate manifest partitions:**

```sql
SELECT
    run_id, source_system, tenant_id, business_date,
    channel, event_type, currency, manifest_version,
    COUNT(*) AS duplicated_manifest_rows
FROM dq_batch_manifest_partitions
WHERE run_id = :run_id
GROUP BY
    run_id, source_system, tenant_id, business_date,
    channel, event_type, currency, manifest_version
HAVING COUNT(*) > 1;
```

**Query for duplicate canonical events at the locked grain** (assuming each run has only **one selected source version** per event):

```sql
SELECT
    run_id, source_system, tenant_id, event_id,
    COUNT(*) AS conflicting_current_rows
FROM dq_batch_canonical_events
WHERE run_id = :run_id
GROUP BY run_id, source_system, tenant_id, event_id
HAVING COUNT(*) > 1;
```

If the pipeline stores full CDC version history in the same table, run this query against the **revision-resolved current snapshot view** rather than the raw history table where updates would falsely look like duplicates. Missing `event_id`/`source_system`/`tenant_id` needs a separate completeness rule; `GROUP BY NULL` does not create a valid business identity.

### 9.2. Reconciling Every Partition, Including Out-of-Manifest Partitions

```sql
WITH manifest AS (
    SELECT
        source_system, tenant_id, business_date,
        channel, event_type, currency,
        expected_n, expected_amount, closed_at
    FROM dq_batch_manifest_partitions
    WHERE run_id = :run_id
      AND manifest_version = :manifest_version
),
actual AS (
    SELECT
        source_system, tenant_id, business_date,
        channel, event_type, currency,
        COUNT(*) AS observed_n,
        COUNT(*) FILTER (
            WHERE amount IS NULL
        ) AS amount_missing_n,
        COUNT(*) FILTER (
            WHERE amount < 0 AND event_type = 'SALE'
        ) AS invalid_negative_sale_n,
        COUNT(*) FILTER (
            WHERE amount IS NOT NULL
              AND (event_type <> 'SALE' OR amount >= 0)
        ) AS amount_eligible_n,
        SUM(amount) FILTER (
            WHERE amount IS NOT NULL
              AND (event_type <> 'SALE' OR amount >= 0)
        ) AS observed_eligible_amount,
        COUNT(*) FILTER (
            WHERE disposition = 'ACCEPTED'
        ) AS accepted_n,
        COUNT(*) FILTER (
            WHERE disposition <> 'ACCEPTED'
               OR disposition IS NULL
        ) AS non_accepted_n
    FROM dq_batch_canonical_events
    WHERE run_id = :run_id
    GROUP BY
        source_system, tenant_id, business_date,
        channel, event_type, currency
),
paired AS (
    SELECT
        COALESCE(m.source_system,a.source_system) AS source_system,
        COALESCE(m.tenant_id,a.tenant_id) AS tenant_id,
        COALESCE(m.business_date,a.business_date) AS business_date,
        COALESCE(m.channel,a.channel) AS channel,
        COALESCE(m.event_type,a.event_type) AS event_type,
        COALESCE(m.currency,a.currency) AS currency,
        (m.source_system IS NOT NULL) AS has_manifest,
        (a.source_system IS NOT NULL) AS has_observed_partition,
        m.closed_at,
        m.expected_n, m.expected_amount,
        COALESCE(a.observed_n,0) AS observed_n,
        COALESCE(a.amount_missing_n,0) AS amount_missing_n,
        COALESCE(a.invalid_negative_sale_n,0) AS invalid_negative_sale_n,
        COALESCE(a.amount_eligible_n,0) AS amount_eligible_n,
        a.observed_eligible_amount,
        COALESCE(a.accepted_n,0) AS accepted_n,
        COALESCE(a.non_accepted_n,0) AS non_accepted_n
    FROM manifest AS m
    FULL OUTER JOIN actual AS a
      ON a.source_system = m.source_system
     AND a.tenant_id = m.tenant_id
     AND a.business_date = m.business_date
     AND a.channel = m.channel
     AND a.event_type = m.event_type
     AND a.currency = m.currency
)
SELECT
    source_system, tenant_id, business_date,
    channel, event_type, currency,
    expected_n, observed_n, amount_eligible_n,
    amount_missing_n, invalid_negative_sale_n,
    accepted_n, non_accepted_n,
    expected_amount, observed_eligible_amount,
    CASE
        WHEN NOT has_manifest THEN 'UNEXPECTED_PARTITION'
        WHEN closed_at IS NULL THEN 'NOT_EVALUATED_OPEN_MANIFEST'
        WHEN expected_n = observed_n THEN 'COUNT_MATCH'
        ELSE 'COUNT_MISMATCH'
    END AS count_control,
    CASE
        WHEN NOT has_manifest THEN 'UNEXPECTED_PARTITION'
        WHEN closed_at IS NULL THEN 'NOT_EVALUATED_OPEN_MANIFEST'
        WHEN amount_missing_n > 0 OR invalid_negative_sale_n > 0
            THEN 'NOT_EVALUATED_INVALID_AMOUNT'
        WHEN NOT has_observed_partition
         AND expected_n > 0 THEN 'AMOUNT_MISMATCH'
        WHEN COALESCE(observed_eligible_amount,0) =
             expected_amount THEN 'AMOUNT_MATCH'
        ELSE 'AMOUNT_MISMATCH'
    END AS amount_control
FROM paired
ORDER BY source_system, tenant_id, business_date,
         channel, event_type, currency;
```

**Query boundaries:**

1. It assumes `dq_batch_canonical_events` truly holds one row per logical event and **has not filtered out quarantined/unexpected rows**. If only ACCEPTED rows are present, add an upstream reconciliation layer tracking receipt/presence and rejected populations.
2. `FULL OUTER JOIN` keeps both missing and unexpected partitions. Yet `has_manifest` only checks manifest row presence—it **does not** prove payload authenticity; preflight authentication, taxonomy, and manifest validity checks are still needed.
3. Amount checks here assume non-negative SALE contracts; refunds/adjustments need separate rules. If amounts are null/invalid, block amount-match conclusions rather than turning null into 0.
4. `expected_n=0` can be valid if the manifest specifies a **closed empty partition**; still reconcile `observed_n=0`. Without a manifest, never auto-PASS.
5. `closed_at IS NULL` illustrates an open manifest. Production also needs **watermark, cutoff, allowed lateness, and confirmation that the right batch closed**; a closed timestamp alone is insufficient.
6. A partition with matching count/amount **still does not prove ID membership**. If the manifest has expected IDs, run key-level anti-joins; if aggregate-only, disclose the reconciliation limit.
7. `expected_amount` is an **independent** control total; multi-currency or multi-event-type data must be separated by scope. Never sum rows across currencies and declare a valid monetary total.
8. Running `observed_eligible_amount` over data not yet checked for **accuracy/consistency** proves only the sum of rule-eligible values. Wrong yet non-negative amounts can still be summed.

### 9.3. When Expected Event IDs Are Available: Full-Key Anti-Join

Suppose the source provides `dq_batch_expected_event_ids` and the canonical view shares the same grain. This detects missing/unexpected IDs that counts cannot catch:

```sql
WITH expected AS (
    SELECT
        source_system, tenant_id, event_id,
        business_date, channel, event_type, currency
    FROM dq_batch_expected_event_ids
    WHERE run_id = :run_id
),
observed AS (
    SELECT
        source_system, tenant_id, event_id,
        business_date, channel, event_type, currency
    FROM dq_batch_canonical_events
    WHERE run_id = :run_id
),
compared AS (
    SELECT
        COALESCE(e.source_system,o.source_system) AS source_system,
        COALESCE(e.tenant_id,o.tenant_id) AS tenant_id,
        COALESCE(e.event_id,o.event_id) AS event_id,
        e.business_date AS expected_date,
        o.business_date AS observed_date,
        e.channel AS expected_channel,
        o.channel AS observed_channel,
        CASE
            WHEN e.event_id IS NULL THEN 'UNEXPECTED_EVENT'
            WHEN o.event_id IS NULL THEN 'MISSING_EVENT'
            WHEN e.business_date IS DISTINCT FROM o.business_date
              OR e.channel IS DISTINCT FROM o.channel
              OR e.event_type IS DISTINCT FROM o.event_type
              OR e.currency IS DISTINCT FROM o.currency
                THEN 'MISPARTITIONED_EVENT'
            ELSE 'MATCHED_EVENT_AND_PARTITION'
        END AS reconciliation_status
    FROM expected AS e
    FULL OUTER JOIN observed AS o
      ON o.source_system = e.source_system
     AND o.tenant_id = e.tenant_id
     AND o.event_id = e.event_id
)
SELECT reconciliation_status, COUNT(*) AS event_count
FROM compared
GROUP BY reconciliation_status
ORDER BY reconciliation_status;
```

Loading the example data into both tables yields: `MATCHED_EVENT_AND_PARTITION=11`, `MISSING_EVENT=1`, `UNEXPECTED_EVENT=1`, `MISPARTITIONED_EVENT=0`. Preflight must ensure **unique IDs** in each table, non-null source/tenant, and zero unresolved conflicts; otherwise `FULL JOIN` can multiply rows and produce untrustworthy counts.

If an event switches partitions, the query **does not** count it as globally missing or globally unexpected, tagging it `MISPARTITIONED_EVENT` instead. This separates missing-source issues from mapping/business-date issues; per partition, a moved event still skews both expected and observed partitions.

### 9.4. Rule Against Dropping Counts During JOINs

A common buggy query:

```sql
-- WRONG: missing expected IDs are dropped, unexpected observed are also dropped.
SELECT COUNT(*) AS looks_matching
FROM dq_batch_expected_event_ids AS e
INNER JOIN dq_batch_canonical_events AS o
  ON e.event_id = o.event_id
WHERE e.run_id = :run_id
  AND o.run_id = :run_id;
```

This query also **omits source/tenant**, risking cross-joining identical event IDs across tenants. A proper JOIN requires full identity scope, version/cutoff semantics, preflight uniqueness, and two-sided comparison. **Never use `COUNT(DISTINCT ...)` as a universal cure for JOIN fanout** when fanout comes from multiple valid business records or payload conflicts requiring investigation.

## 10. Java 17: Reconciler by Event ID and Partition

In a Java service, separate **event validation/identification** from **control metric computation**. The example below takes two collections:

1. Expected records from a finalized manifest.
2. Physical receipts received within the **same run, source, tenant, business date, event type, and currency**, with source version and payload signature.

The method validates inputs, detects duplicate receipt IDs and conflicting payloads on the same event ID, selects **one technical representative only when identical**, and reconciles expected/observed/partitions. The output shows **observed unique count = expected count** while still flagging missing/unexpected events and mismatched totals.

### 10.1. Analyzer Using `BigDecimal`

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

public final class BatchControlReconciler {
    public record ExpectedEvent(
        String eventId, String channel, BigDecimal amount, String currency
    ) {}

    public record Receipt(
        String receiptId, String eventId,
        String channel, BigDecimal amount, String currency,
        String sourceVersion, String payloadSignature
    ) {}

    public record PartitionResult(
        String channel,
        long expectedN, long observedUniqueN, long matchedN,
        long missingInPartitionN, long unexpectedInPartitionN,
        BigDecimal expectedTotal, BigDecimal observedTotal,
        BigDecimal matchedObservedTotal
    ) {
        public BigDecimal observedDelta() {
            return observedTotal.subtract(expectedTotal);
        }
    }

    public record Report(
        int expectedEvents, int receivedUniqueEvents,
        int physicalReceipts, int verifiedRedeliverySurplus,
        int matchedEventsAndPartition,
        int missingEventIds, int unexpectedEventIds,
        int mispartitionedEventIds,
        BigDecimal expectedTotal,
        BigDecimal observedUniqueTotal,
        BigDecimal matchedObservedTotal,
        BigDecimal rawReceiptTotal,
        List<PartitionResult> partitions
    ) {
        public BigDecimal observedDelta() {
            return observedUniqueTotal.subtract(expectedTotal);
        }
    }

    private static final class Acc {
        long expectedN;
        long observedN;
        long matchedN;
        long missingN;
        long unexpectedN;
        BigDecimal expectedSum = BigDecimal.ZERO;
        BigDecimal observedSum = BigDecimal.ZERO;
        BigDecimal matchedSum = BigDecimal.ZERO;
    }

    private static boolean present(String s) {
        return s != null && !s.isBlank();
    }

    private static void validateAmount(BigDecimal value, String currency) {
        if (value == null || value.signum() < 0
                || !"VND".equals(currency)) {
            throw new IllegalArgumentException(
                "NOT_EVALUATED_AMOUNT_OR_CURRENCY_CONTRACT");
        }
    }

    private static void checkExpected(ExpectedEvent e) {
        Objects.requireNonNull(e);
        if (!present(e.eventId()) || !present(e.channel())) {
            throw new IllegalArgumentException("Invalid expected key");
        }
        validateAmount(e.amount(), e.currency());
    }

    private static void checkReceipt(Receipt r) {
        Objects.requireNonNull(r);
        if (!present(r.receiptId()) || !present(r.eventId())
                || !present(r.channel())
                || !present(r.sourceVersion())
                || !present(r.payloadSignature())) {
            throw new IllegalArgumentException(
                "Invalid receipt envelope / route to intake quarantine");
        }
        validateAmount(r.amount(), r.currency());
    }

    private static boolean sameLogicalPayload(
        Receipt left, Receipt right
    ) {
        return left.channel().equals(right.channel())
            && left.amount().compareTo(right.amount()) == 0
            && left.currency().equals(right.currency())
            && left.sourceVersion().equals(right.sourceVersion())
            && left.payloadSignature().equals(right.payloadSignature());
    }

    public static Report reconcile(
        List<ExpectedEvent> expectedEvents,
        List<Receipt> receipts
    ) {
        Objects.requireNonNull(expectedEvents);
        Objects.requireNonNull(receipts);
        if (expectedEvents.isEmpty()) {
            throw new IllegalArgumentException(
                "Missing expected population: no certification");
        }

        Map<String, ExpectedEvent> expectedById = new HashMap<>();
        for (ExpectedEvent e : expectedEvents) {
            checkExpected(e);
            if (expectedById.putIfAbsent(e.eventId(), e) != null) {
                throw new IllegalArgumentException(
                    "Duplicate manifest event ID: " + e.eventId());
            }
        }

        Map<String, List<Receipt>> byEventId = new HashMap<>();
        Set<String> receiptIds = new HashSet<>();
        BigDecimal rawSum = BigDecimal.ZERO;
        for (Receipt r : receipts) {
            checkReceipt(r);
            if (!receiptIds.add(r.receiptId())) {
                throw new IllegalArgumentException(
                    "Duplicate physical receipt ID");
            }
            rawSum = rawSum.add(r.amount());
            byEventId.computeIfAbsent(
                r.eventId(), ignored -> new ArrayList<>()).add(r);
        }

        Map<String, Receipt> canonical = new HashMap<>();
        int redeliverySurplus = 0;
        for (var entry : byEventId.entrySet()) {
            List<Receipt> group = entry.getValue();
            Receipt first = group.get(0);
            boolean conflict = group.stream()
                .anyMatch(r -> !sameLogicalPayload(first, r));
            if (conflict) {
                // Do not pick a representative when same identity
                // has conflicting source version/payload.
                throw new IllegalStateException(
                    "NOT_EVALUATED_CONFLICTING_EVENT: "
                    + entry.getKey());
            }
            redeliverySurplus += group.size() - 1;
            Receipt representative = group.stream()
                .min(Comparator.comparing(Receipt::receiptId))
                .orElseThrow();
            canonical.put(entry.getKey(), representative);
        }

        TreeMap<String, Acc> partitions = new TreeMap<>();
        for (ExpectedEvent e : expectedById.values()) {
            Acc p = partitions.computeIfAbsent(
                e.channel(), ignored -> new Acc());
            p.expectedN++;
            p.expectedSum = p.expectedSum.add(e.amount());
        }
        for (Receipt r : canonical.values()) {
            Acc p = partitions.computeIfAbsent(
                r.channel(), ignored -> new Acc());
            p.observedN++;
            p.observedSum = p.observedSum.add(r.amount());
        }

        int globalMissing = 0;
        int globalUnexpected = 0;
        int mispartitioned = 0;
        int matched = 0;
        BigDecimal matchedSum = BigDecimal.ZERO;

        for (ExpectedEvent e : expectedById.values()) {
            Receipt r = canonical.get(e.eventId());
            if (r == null) globalMissing++;

            boolean samePartition = r != null
                && e.channel().equals(r.channel())
                && e.currency().equals(r.currency());
            if (samePartition) {
                partitions.get(e.channel()).matchedN++;
                partitions.get(e.channel()).matchedSum =
                    partitions.get(e.channel()).matchedSum
                        .add(r.amount());
                matched++;
                matchedSum = matchedSum.add(r.amount());
            } else {
                partitions.get(e.channel()).missingN++;
                if (r != null) mispartitioned++;
            }
        }
        for (Receipt r : canonical.values()) {
            ExpectedEvent e = expectedById.get(r.eventId());
            if (e == null) globalUnexpected++;
            if (e == null || !e.channel().equals(r.channel())
                    || !e.currency().equals(r.currency())) {
                partitions.get(r.channel()).unexpectedN++;
            }
        }

        BigDecimal expectedSum = BigDecimal.ZERO;
        BigDecimal observedSum = BigDecimal.ZERO;
        List<PartitionResult> output = new ArrayList<>();
        for (var entry : partitions.entrySet()) {
            Acc p = entry.getValue();
            expectedSum = expectedSum.add(p.expectedSum);
            observedSum = observedSum.add(p.observedSum);
            output.add(new PartitionResult(
                entry.getKey(),
                p.expectedN, p.observedN, p.matchedN,
                p.missingN, p.unexpectedN,
                p.expectedSum, p.observedSum, p.matchedSum
            ));
        }

        return new Report(
            expectedById.size(), canonical.size(), receipts.size(),
            redeliverySurplus, matched,
            globalMissing, globalUnexpected, mispartitioned,
            expectedSum, observedSum, matchedSum, rawSum,
            List.copyOf(output));
    }
}
```

### 10.2. Running the Golden Dataset from `main`

```java
import java.math.BigDecimal;
import java.util.List;

class BatchControlDemo {
    static BatchControlReconciler.ExpectedEvent expected(
        String id, String channel, String amount
    ) {
        return new BatchControlReconciler.ExpectedEvent(
            id, channel, new BigDecimal(amount), "VND");
    }

    static BatchControlReconciler.Receipt receipt(
        String receiptId, String eventId, String channel,
        String amount, String signature
    ) {
        return new BatchControlReconciler.Receipt(
            receiptId, eventId, channel, new BigDecimal(amount),
            "VND", "v1", signature);
    }

    public static void main(String[] args) {
        var manifest = List.of(
            expected("e01","WEB","100"),
            expected("e02","WEB","150"),
            expected("e03","WEB","200"),
            expected("e04","WEB","250"),
            expected("e05","APP","120"),
            expected("e06","APP","180"),
            expected("e07","APP","220"),
            expected("e08","STORE","80"),
            expected("e09","STORE","130"),
            expected("e10","STORE","170"),
            expected("e11","STORE","200"),
            expected("e12","STORE","250")
        );
        var receipts = List.of(
            receipt("r01","e01","WEB","100","sig01"),
            receipt("r02","e02","WEB","150","sig02"),
            receipt("r03","e03","WEB","200","sig03"),
            receipt("r04","e04","WEB","250","sig04"),
            receipt("r05","e05","APP","120","sig05"),
            receipt("r06","e06","APP","180","sig06"),
            receipt("r07","e07","APP","220","sig07"),
            receipt("r08","e08","STORE","80","sig08"),
            receipt("r09","e09","STORE","130","sig09"),
            receipt("r10","e10","STORE","170","sig10"),
            receipt("r11","e11","STORE","200","sig11"),
            receipt("r12","e03","WEB","200","sig03"),
            receipt("r13","e09","STORE","130","sig09"),
            receipt("r14","e99","STORE","999","sig99")
        );
        var r = BatchControlReconciler.reconcile(manifest, receipts);
        System.out.println("expected=" + r.expectedEvents());
        // 12
        System.out.println("receivedUnique=" + r.receivedUniqueEvents());
        // 12
        System.out.println("physical=" + r.physicalReceipts());
        // 14
        System.out.println("redeliverySurplus="
            + r.verifiedRedeliverySurplus());
        // 2
        System.out.println("matched=" + r.matchedEventsAndPartition());
        // 11
        System.out.println("missing=" + r.missingEventIds());
        // 1
        System.out.println("unexpected=" + r.unexpectedEventIds());
        // 1
        System.out.println("mispartitioned=" + r.mispartitionedEventIds());
        // 0
        System.out.println("expectedTotal=" + r.expectedTotal());
        // 2050
        System.out.println("observedUniqueTotal="
            + r.observedUniqueTotal());
        // 2799
        System.out.println("matchedObservedTotal="
            + r.matchedObservedTotal());
        // 1800
        System.out.println("rawReceiptTotal=" + r.rawReceiptTotal());
        // 3129
        System.out.println("delta=" + r.observedDelta());
        // 749
        r.partitions().forEach(System.out::println);
        // APP:   expected=3 observed=3 matched=3 amount=520/520
        // STORE: expected=5 observed=5 matched=4 amount=830/1579
        // WEB:   expected=4 observed=4 matched=4 amount=700/700
    }
}
```

### 10.3. Interpreting the Correctness of the Java Code

**This analyzer does not perform every task of a production pipeline.** It assumes all expected events and receipts belong to the same source, tenant, run, business date, event type, and currency. When scaling to multiple sources, the map key must be `(source,tenant,event_id,source_event_version/snapshot policy)`, not bare `event_id`. For CDC, selecting the active event version must happen **before** calling this function per the finalized contract.

Safeguards in the example:

1. **Unique expected IDs:** duplicate manifest IDs are rejected rather than overcounting expected.
2. **Unique receipt IDs:** a single technical receipt ID cannot carry two differing payloads or be counted twice.
3. **Payload conflicts are not deduped:** if the same event ID has differing amount/channel/version/signature, the function rejects the whole evaluation to avoid reporting scores based on an arbitrary representative.
4. **Representative only for identical receipts:** `MIN(receiptId)` picks a technical trace after verification, never deciding business values.
5. **Two-way missing and unexpected counts:** set differences never cancel out just because `receivedUnique=expected`.
6. **Partition membership checked:** an event present globally yet in the wrong channel is marked `mispartitioned`, rather than counted as an expected match.
7. **`BigDecimal` for money:** never uses `double` for summing, rounding, or comparing exact totals.
8. **Deterministic output:** input ordering never alters sums, sets, or partition output sorted via `TreeMap`.
9. **No conflation of error/outcome:** the demo rejects null/negative amounts or invalid currencies. Production must record **input quality FAIL/quarantine** and mark the related amount control `NOT_EVALUATED`, rather than silently dropping those receipts.

### 10.4. Recommended Golden Tests

| Test | Expected |
|---|---|
| Shuffle receipt and expected order. | Counts/sums/missing/unexpected unchanged. |
| Remove r12 (e03 redelivery). | Physical=13, redelivery surplus=1; logical counts/sums unchanged. |
| Remove r14 (unexpected e99). | Received unique=11, unexpected=0, missing=1; observed unique total=1,800. |
| Add e12/STORE/250 (new receipt). | Expected matched=12; if e99 still present, unexpected=1. |
| Change r13 to e09/STORE/131 with same version. | `NOT_EVALUATED_CONFLICTING_EVENT`, never arbitrarily pick 130 or 131. |
| Move receipt e10 from STORE to WEB keeping ID/version. | `mispartitioned=1`; both WEB and STORE memberships change. |
| Change e05 observed amount to 130 and e06 to 170 together. | APP sum stays 520, yet requires **record-level amount mismatch** against per-ID reference. |
| Add receipt with `event_id=e99` same payload. | Verified redelivery increments, logical unexpected remains 1. |
| Add duplicate expected ID `e12`. | Reject invalid manifest; do not inflate denominator to 13. |
| Add null amount or USD currency in VND contract. | Reject preflight / N/A metric; never treat null as 0 or sum USD+VND. |
| Empty expected list while raw has data. | Do not report `100% control pass`; verify manifest. |

**Do not treat these sample descriptions as proof that the Java code ran in production; this is a template for learners to compile and verify in their lab environment.** Formal QA, test infrastructure, and testing on real data belong to subsequent stages of the content workflow.

## 11. Designing Batch Control Rules and Quality Gates

A batch is reconciled across **multiple distinct rules**, each with `rule_id`, `rule_version`, expected source, severity, and evidence. Never collapse everything into `SUM(amount)=expected_total` and call it a "data quality pass."

### 11.1. Illustrative Rule Catalog

| Rule ID | Check | Outcome when data is sufficient | Outcome when preconditions missing |
|---|---|---|---|
| `BC-MANIFEST-PRESENCE` | Source manifest exists for run/partition and is signed/closed. | PASS or FAIL if mandatory manifest missing past SLA. | NOT_EVALUATED before SLA. |
| `BC-BATCH-TIMELINESS` | Source watermark and cutoff ensure batch completion. | PASS/FAIL per SLA. | NOT_EVALUATED if deadline not reached. |
| `BC-RECEIPT-IDEMPOTENCY` | Deduplicate only redeliveries with identical ID/version/payload. | PASS if no conflicts. | FAIL/QUARANTINE on ID conflict; never pick arbitrarily. |
| `BC-LOGICAL-COUNT` | Observed unique count vs expected count. | PASS/MISMATCH. | NOT_EVALUATED if identity unresolved. |
| `BC-EVENT-SET` | Missing/unexpected IDs when manifest provides ID list. | PASS when both sets equal. | NOT_EVALUATED without reference ID list. |
| `BC-PARTITION-COUNT` | Count by source/tenant/date/channel/currency. | PASS/MISMATCH per partition. | NOT_EVALUATED if partition/snapshot still open. |
| `BC-PARTITION-MEMBERSHIP` | Event resides in the right partition per source of truth. | PASS/MISMATCH. | NOT_EVALUATED without valid mapping. |
| `BC-AMOUNT-VALIDITY` | Amount matches type, unit, domain, and event type. | PASS/FAIL per event. | NOT_EVALUATED when parser/reference unavailable. |
| `BC-CONTROL-TOTAL` | Total amount per partition/currency within tolerance. | PASS/MISMATCH. | NOT_EVALUATED if invalid amounts or invalid reference exist. |
| `BC-DOWNSTREAM-ACCOUNTING` | Accepted/quarantine/retry/review properly accounted. | PASS/FAIL. | NOT_EVALUATED if current state inconsistent. |

A rule like `BC-EVENT-SET` **is not applicable** if the source emits only counts/totals. Report `CONTROL_UNAVAILABLE_NO_EXPECTED_IDS` with risk assessment—**never convert it to PASS**. Sequence/offset checks can be added if the source contract supports them.

### 11.2. Batch Statuses Have Distinct Meanings

| Status | When used | Recommended publish decision |
|---|---|---|
| `PASS` | All required controls pass, manifest/snapshot complete, no critical issues. | Eligible for release; still must pass other DQ rules. |
| `FAIL` | Confirmed mismatch against reliable reference after cutoff. | HOLD/BLOCK affected scope; investigate. |
| `NOT_EVALUATED` | Snapshot unclosed, expected control missing, unresolved identity conflicts. | Do not CERTIFY; wait or go provisional per contract. |
| `IN_PROGRESS` | Receiving data, before allowed-lateness deadline. | Display progress; do not conclude final completeness. |
| `PROVISIONAL` | Preliminary figures, not eligible for final status. | Must clearly label coverage/cutoff/limitations. |
| `WAIVED_WITH_APPROVAL` | Violation remains, yet business grants time-bound risk waiver. | Preserve raw FAIL, evidence, and waiver scope. |

Never let `COUNT_MATCH` flip the entire batch to `PASS` when `EVENT_SET_MISMATCH` and `TOTAL_MISMATCH` occur. In the example:

```text
BC-MANIFEST-PRESENCE:         PASS (assumed)
BC-BATCH-TIMELINESS:          PASS (snapshot closed)
BC-RECEIPT-IDEMPOTENCY:       PASS (2 verified redeliveries)
BC-LOGICAL-COUNT:             PASS (12 unique observed = 12 expected)
BC-EVENT-SET:                 FAIL (missing e12, unexpected e99)
BC-PARTITION-COUNT:           PASS on all 3 partitions
BC-PARTITION-MEMBERSHIP:      FAIL on STORE
BC-CONTROL-TOTAL:             FAIL on STORE (+749 VND)
BATCH_FINAL_CONTROL_STATUS:   FAIL / HOLD (not certified)
```

This scenario highlights: **individual checks can PASS while the overall gate FAILs**.

### 11.3. Risk-Based Quality Gates

A release contract may stipulate:

1. **BLOCK/HOLD** if manifest is invalid, critical event IDs are missing past SLA, duplicate payload conflicts occur, unexpected critical source events appear, or control total mismatches exceed tolerance.
2. **Do not certify the batch** before the watermark closes; at most offer **provisional** metrics clearly labeled with expected coverage.
3. **Allow per-partition publication** if the consumer supports isolation, a partition independently PASSes, incomplete data is never summed as full-day totals, and held partitions are explicitly noted.
4. **Quarantine** out-of-manifest or invalid-amount events without dropping them from audit; amend source/manifest only with approval.
5. **Scoped waivers**: apply strictly to the specific source/tenant/date/partition/rule/cutoff and expiry; never erase the underlying `FAIL`.
6. **Always preserve evidence:** expected manifest version, actual snapshot, missing/extra IDs or total deltas, reviewer, and decision.

Thresholds on **counts, total amounts, and SLAs** must reflect consumer criticality. A single missing high-value payment can block settlement even at 99.99% count completeness. Conversely, a display rounding variance in analytics can be handled via an approved versioned tolerance—**never** apply arbitrary tolerances to hide real financial errors.

### 11.4. An Unevaluated Control Must Never Default to 0 Errors

Suppose expected is 1,000 and observed is 600 before the watermark closes:

- `observed/expected = 60%` is ingestion progress, not proof that 40% of events are bad.
- `BC-BATCH-TIMELINESS` can be `IN_PROGRESS`, `BC-LOGICAL-COUNT` provisional.
- After cutoff/SLA closes, if 400 events remain missing against an authoritative manifest, `BC-SOURCE-PRESENCE` or count control **FAILs**.
- Without an independent manifest, never report 600/600 = 100% source coverage; report **expected unknown**.

**Never turn `COUNT(*)=0` in an error table green when an entire source is absent.** Low detected error counts may simply mean no data was evaluated.

## 12. Auditing, Incidents, and Re-Running Reconciliation

### 12.1. Metadata of a Reconciliation Run

```text
run_id / batch_id / reconciliation_version / parent_run_id
source_system / tenant_id / business_date / event_type
source_manifest_id / manifest_version / signed_control_ref
source_snapshot_id / destination_snapshot_id
event_time_start/end / source_watermark
as_of / knowledge_cutoff / evaluated_at
timezone / calendar_version / allowed_lateness
logical_grain / idempotency_policy_version
cdc_snapshot_mode / revision_policy_version
partition_spec_version / taxonomy_version / currency
amount_semantics / scale / rounding_rule_version / tolerance_version
expected_n / observed_receipts_n / observed_logical_n
matched_n / missing_n / unexpected_n / duplicate_surplus_n
expected_total / observed_total / matched_total
amount_delta / absolute_row_delta / mismatch_count
rule_outcomes / overall_gate / reason_codes / evidence_refs
affected_partitions / owner / reviewer / remediation_ticket
replay_parent_run / downstream_backfill_reference
```

For sensitive data, expose **IDs/tokens and control aggregates** on dashboards; keep raw data/receipt details in access-controlled storage with retention and access auditing. Never send customer IDs, account numbers, addresses, or raw receipts to public alert logs.

### 12.2. Reproduce vs. Re-Evaluate

**Reproduce:** reuse the exact source/destination snapshots, expected manifest version, source watermark, parser/schema version, event-version selection policy, business timezone, and control rules/tolerances to reproduce the original evaluation result.

**Re-evaluate:** e12 arrives post-cutoff, e99 is proven to belong to another batch, a source correction changes an amount, or a newly approved taxonomy/rule version applies. Create a **new run/version**, preserving:

- Before: `expected=12, observed unique=12, matched=11, missing=1, unexpected=1, observed_sum=2799`.
- After: what was added/fixed, which event IDs moved or were corrected, which source approval applied, how amount delta changed.
- Quality gates of old and new runs, reason/diff, and which consumers need backfill or retraction.

Never overwrite the old run so it looks as if the batch "never missed e12." If e99 legitimately belongs to another date, move it **per the business-date source contract** rather than patching raw fields or pretending it is e12.

### 12.3. Incident Closure Criteria

A count/total mismatch incident should close only when:

1. Root cause and clear **source/partition/event** evidence exist.
2. Corrections or manifest amendments are **owner-approved** with version and effective time.
3. Re-runs execute at the right grain/cutoff, accounting for receipt surplus/extra/missing.
4. Mandatory rules PASS or carry an appropriately scoped, time-bound waiver.
5. Downstream consumers were notified/backfilled if provisional data was previously published.
6. Before-and-after audit records are complete, with no "ownerless" pending states.

### 12.4. Never Fix by "Forcing the Numbers"

Invalid fixes:

- Inserting a fake 250 row to balance totals without an authoritative e12 event.
- Deleting e99 while ignoring missing e12, then comparing matched totals against an altered control total.
- Replacing `NULL` amounts with 0 so `SUM` stays unaffected.
- Taking `ABS(amount)` so all SALE rows turn positive by rule.
- Dropping all quarantined/late events from the expected denominator.
- Raising tolerance from 0 to 1,000 after seeing a 749 delta without approval.
- Writing expected manifests from actual destination counts.

These make dashboards look clean while **failing to bring data into a valid, complete, and consistent state**.

## 13. Multi-Batch Monitoring: Metrics and Alerting

### 13.1. Minimal Dashboard

| Metric group | Formula / Unit | Denominator principle |
|---|---|---|
| **Manifest readiness** | Share of partitions with signed/closed manifest. | Expected partitions, including partitions with zero raw data. |
| **Logical event presence** | `matched expected IDs/expected IDs`. | Only when authoritative expected IDs exist. |
| **Receipt redelivery surplus** | Verified duplicate receipts / physical receipts. | Do not mix with duplicate conflicting payloads. |
| **Count mismatch** | `observed_unique_n - expected_n`. | Same source/tenant/date/partition scope. |
| **Missing IDs** | `\|E\O\|` count/rate. | Denominator is expected IDs, not observed. |
| **Unexpected IDs** | `\|O\E\|` count/rate. | Denominator is observed IDs, with source evidence. |
| **Mispartitioned events** | Matched ID in wrong partition. | IDs in same scope with expected/observed classification. |
| **Control total delta** | `observed_total - expected_total`. | Same currency/event type/scale/version. |
| **Absolute row difference** | `Σ ABS(actual-expected)` per ID. | Only when independent per-ID expected amounts exist. |
| **Partition closure lag** | Actual last arrival − source watermark/cutoff. | By business partition and SLA. |
| **Quarantine/review count** | Events in unpublished states. | Logical events grain, not receipt attempts. |
| **Backfill/replay backlog** | Partitions unreconciled post-correction. | With owner, age, and severity. |
| **Unexpected partition count** | Partitions with data absent from manifest. | Partition universe is the union of both sides. |

If the expected set has only counts/totals, **do not display matched ID coverage=100%** when it cannot be computed. Report `NOT_EVALUATED_NO_ID_MANIFEST`. Dashboards must show manifest version, cutoff, rule/tolerance versions, and `last_successful_run` so users do not mistake stale results for current status.

### 13.2. Alert Classification

| Alert | Example | Investigate first |
|---|---|---|
| `MISSING_EXPECTED_BATCH` | No raw partition despite closed manifest. | Ingestion/connector, offsets, ACLs, source watermark. |
| `COUNT_MISMATCH` | Expected STORE 5, observed 4. | Missing/extra IDs, duplicates, filtered events. |
| `KEY_SET_MISMATCH` | Expected STORE 5, observed STORE 5 yet e12 missing/e99 extra. | ID anti-joins, taxonomy/date assignment. |
| `CONTROL_TOTAL_MISMATCH` | STORE expected 830, observed 1,579. | Currency/units, source corrections, extra/missing, row values. |
| `PARTITION_NOT_CLOSED` | Expected APP 3, APP snapshot before watermark. | Late arrivals, cutoff/SLA; avoid premature final FAIL. |
| `RECEIPT_RETRY_SPIKE` | 14 receipts for 12 logical IDs, climbing above baseline. | Transport redelivery, broker ACKs, dependency outage. |
| `CDC_VERSION_CONFLICT` | Same ID/version with different payload. | Source sequence, revision contract, quarantine. |
| `UNKNOWN_CURRENCY_OR_EVENT_TYPE` | USD entering VND/SALE batch. | Source routing and conversion contract; never combine. |
| `MISSING_CONTROL_EVIDENCE` | Dashboard shows PASS without manifest version/source signature. | Closing procedure and control total provenance. |
| `BACKFILL_STILL_UNRECONCILED` | Retry finished yet totals still mismatch. | Re-evaluation/consumer state, idempotency, late corrections. |

### 13.3. Two Scenarios That Must Not Share Thresholds

- A financial flow requires **zero missing event IDs**, zero unexpected items, and **exact totals** per currency before ledger posting. Even a tiny delta is material.
- An exploratory dashboard may allow publishing **independently PASSing partitions** or provisional metrics labeled with missing/coverage metadata and backfill tracking.

There is no universal "under 1% error is always fine." Thresholds must be approved by owners/consumers based on criticality, sample size, monetary/business impact, and source contracts, and versioned for reproducibility.

### 13.4. Avoiding Simpson's Paradox and Mix Shifts Across Partitions

An overall quality pass rate can drop simply because STORE's share grew, even as every individual channel's quality improved. Therefore:

- Report `expected_n, observed_n, matched_n`, and control totals **per partition**.
- Report `partition_share` and source mix changes across days.
- Never take `AVG(partition_pass_rate)` as the overall record pass rate; use the right pooled denominator.
- To compare intrinsic DQ performance, normalize against a **fixed versioned reference mix** while preserving actual rates separately.
- Never use legitimate mix shifts to excuse mismatched event IDs or wrong control totals.

**Distribution shifts are signals; reconciliation deltas against an authoritative manifest are a separate check.** Both belong on the dashboard, and neither should impersonate the other.

## 14. Practice Exercises

Exercises use the golden dataset from Section 3: expected `e01–e12` (12 events, total 2,050 VND), 14 receipts `r01–r14` with two verified redeliveries for e03/e09, one unexpected e99/999, and one missing e12/250. Remaining records match the manifest's amount, currency, and partition. When a question alters data, treat it as an **independent scenario** without accumulating changes across questions unless stated.

### Exercise 1 — How Can Counts Mislead?

1. Calculate expected logical count, physical receipt count, observed distinct event IDs, matched IDs, missing IDs, and unexpected IDs.
2. Why does `COUNT(DISTINCT event_id)=expected_count` **not prove** batch completeness?
3. List `E∖O` and `O∖E` explicitly.
4. Calculate matched coverage, unexpected rate over observed, and redelivery surplus rate over raw receipts.
5. If using only `COUNT(*)` on raw receipts, by how many rows does the batch differ from expected?
6. If two receipts share an ID yet have different payloads, can they be counted as verified redelivery surplus?
7. If the source provides only expected count 12 without an ID list, can you conclude exactly which event is missing?

### Exercise 2 — Control Totals by Population

1. Calculate expected amounts for WEB, APP, STORE, and the whole batch.
2. Calculate amount sums over **raw receipts**, **observed unique events**, and **matched expected events**.
3. Calculate observed unique − expected, and matched − expected deltas.
4. Explain the components causing raw total to differ from expected: duplicate e03, duplicate e09, extra e99, missing e12.
5. If only e99 is removed while e12 remains unreceived, which total is still short and by how much?
6. Can `ABS(amount)` and `COALESCE(amount,0)` be used by default to make control totals match?
7. Two periods use `USD` and `VND`. Can you sum their totals and report one combined number?

### Exercise 3 — Partition Reconciliation and Misrouting

1. Build a table of expected count/sum, observed unique count/sum, and matched count/sum for WEB, APP, and STORE.
2. Why does STORE have expected count=5 and observed unique count=5 yet still fail?
3. If the source changes e10's channel from STORE to WEB (without a valid version change), which partitions are affected? Is the event still globally ID-matched?
4. If APP is renamed to MOBILE_APP under taxonomy v2, what is needed to compare against a taxonomy v1 manifest?
5. If zero events arrive for APP, how does `GROUP BY channel` on raw behave? How do you report APP with observed=0?
6. If e02 and e10 swap channels while keeping event IDs and amounts, do WEB/STORE `COUNT`s change? Do WEB/STORE `SUM`s change?
7. If multiple events with identical amounts swap partitions so both counts and sums match, what check catches the membership error?

### Exercise 4 — Self-Contained SQL and Production Queries

1. Run the CTE in Section 8.1. Confirm four rows: APP, STORE, WEB, and `__ALL__`.
2. Verify `conflicting_event_ids=0`, `raw_receipts=14`, and `verified_redelivery_surplus=2`.
3. Change r13's amount from 130 to 131 while keeping event ID e09/version v1; observe `payload_variants` and preflight status; can official control totals be published?
4. Remove e99 from raw while keeping e12 in expected; how do STORE observed unique count/sum change?
5. Add receipt e12/STORE/250 while keeping e99; what do counts and sums reflect?
6. In production queries, why are `FULL OUTER JOIN` or two anti-joins needed to catch out-of-manifest partitions?
7. The expected table has a duplicate key yet the JOIN still runs. Why is preflight needed before counting?
8. If the manifest provides only per-partition counts/amounts, is the ID-level SQL in Section 9.3 actually applicable?

### Exercise 5 — Java 17 and Invariants

1. Run `BatchControlDemo` with the given manifest and receipts; cross-check against PostgreSQL.
2. Shuffle the order of the 14 receipts. Do counts and totals change?
3. Remove r12; identify what changes and what stays the same.
4. Change r13 to e09/STORE/131 with the same version; why does Java not use `MIN(receipt_id)` to pick 130?
5. Move receipt e10 to WEB; what is `mispartitionedEventIds`?
6. Add a duplicate expected ID in the manifest. What must happen?
7. Add a receipt with `NULL` amount. How should it be handled while preserving which grain?
8. If a run has two tenants sharing `event_id=e01`, what bug arises when indexing by bare event ID in Java?

### Exercise 6 — Offsetting Discrepancies

Suppose APP has three matched events:

```text
event_id  expected_amount  observed_amount
e05      120              130
e06      180              170
e07      220              220
```

1. Compute count, expected SUM, and observed SUM.
2. Compute signed total delta, sum of absolute row differences, and mismatched row count.
3. Which rules PASS and which FAIL if per-ID manifest amounts are trustworthy?
4. Why can hashes/digests supplement but not replace grain/canonicalization checks and expected manifests?
5. If reference amounts were actually computed from destination records using the same buggy mapping, do matching totals prove accuracy?
6. With expected total = 0, can you compute relative delta by dividing by 1?

### Exercise 7 — Watermarks, Late Arrivals, and CDC

1. A partition for Dec 09 has not passed its watermark and is within allowed lateness. Should you immediately declare a final count FAIL?
2. Past SLA, a partition expects 100 events yet received only 60. Compute presence and gap; suggested status?
3. e12 arrives on Dec 10 with `business_date` Dec 09. Which partition does it belong to?
4. e99 is a valid Dec 10 transaction accidentally tagged to batch Dec 09. Can you rename e99 to e12 so Dec 09 totals match?
5. One logical order emits `INSERT`, `UPDATE`, `DELETE`. When the manifest counts one current-state order, can you compare raw change count=3 directly?
6. When correction version 2 arrives, which IDs/cutoffs/versions do you store for auditable reruns?
7. If a source lacks a finalized expected manifest, should the dashboard report `PASS`, `FAIL`, or `NOT_EVALUATED` for final reconciliation?

### Exercise 8 — Quality Gates and Operations

1. Based on the original dataset, propose verdicts for `BC-LOGICAL-COUNT`, `BC-EVENT-SET`, `BC-PARTITION-COUNT`, and `BC-CONTROL-TOTAL`.
2. If consumers support independent per-partition publishing, which partitions can be considered for release? What conditions must still hold?
3. If a batch has 99.99% matched coverage yet misses one very high-value event, can it default to PASS?
4. If an operator raises the amount tolerance to 1,000 so a 749 delta passes, what is the risk?
5. Give two valid `NOT_EVALUATED` scenarios and two `FAIL` scenarios backed by evidence.
6. For a partition missing source data, what should the owner check: manifest, offsets, watermark, filters, ACLs, source release?
7. Write a concise internal notice explaining why a batch with equal row counts is still placed on HOLD.

### Exercise 9 — Monitoring Schema and Reproducibility

A dev team proposes a single table:

```text
batch_quality(batch_id, expected_count, actual_count, is_pass)
```

1. List at least 12 missing attributes/metadata needed for trustworthy reconciliation.
2. Design a partition-level detail table with unique keys and expected/observed/matched metrics.
3. Name three ways to detect losing an **entire** partition.
4. Name three distinct reasons raw count can exceed expected count.
5. If the source supplies valid e12 and removes e99 via correction, compute new counts/sums/coverage; what replay info must be published?
6. Why must the old FAIL decision never be overwritten?
7. Write at least five dashboard metrics with **explicit denominators**.

## 15. Answers and Solution Guides

### 15.1. Exercise 1 — Counting at the Right Grain

| Metric | Result |
|---|---:|
| Expected logical events | **12** |
| Physical receipts | **14** |
| Observed unique event IDs | **12** |
| Matched IDs | **11** |
| Missing expected IDs | **1**, e12 |
| Unexpected IDs | **1**, e99 |
| Verified redelivery surplus | **2**, r12 and r13 |

\[
E\setminus O=\{e12\},\qquad O\setminus E=\{e99\}.
\]

\[
\mathrm{MatchedCoverage}=\frac{11}{12}\approx91.67\%.
\]

\[
\mathrm{UnexpectedRate}=\frac{1}{12}\approx8.33\%,\quad
\mathrm{RedeliverySurplusRate}=\frac2{14}\approx14.29\%.
\]

Physical count minus expected is `14−12=+2`, yet **the two surplus receipts are redeliveries**, accompanied by one unexpected logical event and one missing expected event. Do not infer two new sales. Observed unique equals expected because `+1 unexpected−1 missing=0`.

If the same event ID/version carries differing payloads, do not count it as a "verified duplicate receipt"; flag a conflict and preserve evidence. With only `expected_count=12` and no expected IDs, there is no basis to pinpoint e12 even when counts match; report the **`COUNT_ONLY`** limitation.

### 15.2. Exercise 2 — Totals by Population

Expected amounts: WEB **700**, APP **520**, STORE **830**, overall batch **2,050 VND**.

```text
Matched expected events:        1,800
Observed unique events:         2,799
Raw physical receipts:          3,129
Expected control total:         2,050

Matched minus expected:          -250
Observed unique minus expected:  +749
Raw receipts minus expected:   +1,079
```

Explanation:

\[
3129-2050=+200\text{ (r12)}
+130\text{ (r13)}
+999\text{ (e99)}
-250\text{ (e12 missing)}
=1079.
\]

If **e99** is excluded via an evidence-backed decision while **e12** is still missing, observed unique total is **1,800**, still short by **250** vs. expected. Never fabricate a 250 event or alter the control total to match. `ABS(amount)` flips signs incorrectly for business rules, and `COALESCE(NULL,0)` turns missing into a fake zero; both need dedicated rules, never hiding errors. Never add USD and VND without approved versioned FX conversion/unit contracts; normally reconcile **per currency**.

### 15.3. Exercise 3 — Partition Membership

| Channel | Expected count/amount | Observed unique count/amount | Matched count/amount |
|---|---|---|---|
| WEB | 4 / 700 | 4 / 700 | 4 / 700 |
| APP | 3 / 520 | 3 / 520 | 3 / 520 |
| STORE | 5 / 830 | 5 / 1,579 | 4 / 580 |

STORE has missing e12 and unexpected e99; these two **offset on count**, not amount. If e10 is misrouted from STORE to WEB:

- Event e10 **still has its ID in both sets**, so it is not globally missing.
- `mispartitioned_event_count=1`, because expected channel is STORE while observed is WEB.
- WEB observed count rises from **4 to 5**, amount from **700 to 870**.
- STORE observed count drops from **5 to 4**, amount from **1,579 to 1,409**.
- In partition reconciliation, e10 counts as **missing in STORE** and **unexpected in WEB**; e12 stays missing, e99 stays unexpected.

If APP is renamed to MOBILE_APP under taxonomy v2, first verify the mapping, effective date, and source approval. Then compare on a **common taxonomy version** or separate cutover phases; do not treat all APP disappearing as a source outage if it is merely a rename.

If APP receives zero raw events, `GROUP BY observed channel` omits the APP row. Use **manifest partition universe LEFT JOIN observed** to keep APP with observed 0, expected 3, expected amount 520.

If e02 (WEB 150) and e10 (STORE 170) swap channels, **row counts per partition stay unchanged**, while:

- WEB amount increases **+20** (700→720).
- STORE amount decreases **−20** (1,579→1,559 on observed including e99).
- Global observed sum stays unchanged; membership is wrong on two IDs.

If amounts also swap or are equal, per-partition counts and sums **may also match**. Checking `(event_id, expected_partition)` or a keyed canonical digest catches this.

### 15.4. Exercise 4 — CTE Output and Input Changes

The Section 8.1 query returns APP, STORE, WEB, and `__ALL__` ordered by `GROUPING,channel`. Totals: `expected_n=12, observed_unique_n=12, matched_n=11, missing=1, unexpected=1`, expected amount **2,050**, observed **2,799**, matched **1,800**. Preflight: `conflicting_event_ids=0`, raw receipts **14**, verified redelivery surplus **2**.

If r13 changes to amount 131 under the same identity/version while r09 remains 130, `payload_variants(e09)=2`. The query **picks no representative for e09**, and preflight reports `conflicting_event_ids=1`. Even though the demo query still returns a summary table after excluding the conflict, those numbers **cannot be certified complete**; quarantine the e09 conflict and re-evaluate once resolved.

Removing r14/e99:

```text
Physical receipts:           13
Received unique events:      11
Matched expected IDs:        11
Missing expected IDs:         1
Unexpected IDs:               0
STORE observed unique:        4 / 580
Global observed unique sum:   1800
```

Adding receipt e12/STORE/250 while **keeping e99**:

```text
Physical receipts:           15
Received unique events:      13
Matched expected IDs:        12
Missing expected IDs:         0
Unexpected IDs:               1
Observed unique sum:          3049
Observed minus expected:      +999
```

Filling missing e12 is not enough: unexpected e99 must still be resolved. `FULL OUTER JOIN` or two anti-joins retain both missing expected partitions and out-of-manifest actual partitions. Duplicate expected keys multiply rows or corrupt denominators; reject in preflight. Without an expected ID manifest, **never run ID-level reconciliation as if the list existed**; run count/total checks only or request additional source evidence.

### 15.5. Exercise 5 — Java 17

`BatchControlDemo` output matching PostgreSQL:

```text
expected=12
receivedUnique=12
physical=14
redeliverySurplus=2
matched=11
missing=1
unexpected=1
mispartitioned=0
expectedTotal=2050
observedUniqueTotal=2799
matchedObservedTotal=1800
rawReceiptTotal=3129
delta=749
```

Shuffling order does not alter results because data is indexed in maps by ID and partitions emit via `TreeMap`. Removing r12 makes physical receipts **13**, verified redelivery surplus **1**, and raw receipt total **2,929**; canonical expected/observed logical/missing/extra/totals stay unchanged.

If r13's amount differs from r09, the method throws `NOT_EVALUATED_CONFLICTING_EVENT` rather than picking min receipt ID. Moving e10 to WEB makes `mispartitionedEventIds=1`. Duplicate expected IDs are rejected. Null amount or wrong units are input contract errors: production stores raw receipts/evidence in quarantine, tracks invalid counts, and marks related amount controls `NOT_EVALUATED` rather than dropping records. The Java demo fails fast so null is never accidentally treated as 0.

Two tenants T1/T2 both having e01 represent **two distinct logical events** when source IDs are tenant-scoped; mapping by bare ID merges them or triggers false conflicts. Production must use a composite key `(source_system,tenant_id,event_id,source_version policy)`.

### 15.6. Exercise 6 — Offsetting Sums

| Metric | Result |
|---|---:|
| Matched count | 3 |
| Expected SUM | 520 |
| Observed SUM | 520 |
| Signed total delta | **0** |
| Sum of absolute row differences | **20** |
| Record mismatch count | **2** |

`COUNT_MATCH` and `CONTROL_TOTAL_MATCH` may PASS, yet **RECORD_AMOUNT_ACCURACY** must FAIL for e05/e06 if reference amounts are trustworthy. Digests over canonical rows can catch differences when both sides share encoding, ordering, and population, yet do not replace keys, source-independent manifests, or business semantic correctness. Two pipelines sharing the same buggy mapping will agree **with each other** while both remain wrong against reality.

Expected total = 0 makes relative delta undefined; use absolute delta, gross debit/credit totals, or appropriate checks rather than dividing by 1.

### 15.7. Exercise 7 — Timeliness and CDC

Before watermark/allowed lateness closes, an incomplete partition stays `IN_PROGRESS/NOT_EVALUATED` for **final completeness**; observed progress may still be shown. Past SLA with expected 100 and received 60, `presence=60/100=60%`, count gap **40**; only if the manifest has a full ID list can you pinpoint the 40 missing IDs. Recommended verdict is **FAIL** for required presence/control after source finalization.

e12 arriving on Dec 10 belongs to **business_date Dec 09**, so update/replay the Dec 09 logical partition in a **new run**, keeping the Dec 10 ingestion timestamp. Never rename e99 to e12: ID is source identity, not a balancing plug.

Three CDC messages (`INSERT/UPDATE/DELETE`) must not be compared directly against a current-state order count. Pick **CDC change-event control** or **current-state snapshot control**, with explicit tombstone/version semantics. When correction version 2 arrives, retain `run_id,source_event_id,source_version,source_sequence,source_snapshot,knowledge_cutoff,manifest_version,rule_version,previous_result_ref`.

Without a closed expected manifest/reference, final reconciliation is **NOT_EVALUATED** (and alert missing source manifest past SLA per policy), never treating observed as expected to pass.

### 15.8. Exercise 8 — Quality Gate and Notice

On the dataset:

| Rule | Verdict |
|---|---|
| Logical unique count | PASS: 12 = 12, though only one control. |
| Event ID set | **FAIL**: e12 missing, e99 unexpected. |
| Partition unique counts | PASS by count on WEB/APP/STORE. |
| Control totals | **FAIL**: STORE delta +749; batch delta +749. |
| Final batch gate | **HOLD/FAIL**, whole batch not certified. |

WEB and APP may be **candidates for independent release** if the source confirms both partitions are complete and independent, other rules PASS, no shared dependencies/corrections affect them, and the consumer supports partial release. STORE must HOLD. For a consumer requiring **all partitions for the full day**, hold the entire batch.

99.99% matched coverage does not make missing a high-value financial transaction acceptable. Raising tolerance to 1,000 **after seeing delta 749** ignores real errors, may violate consumer contracts, and blinds monitoring; use tolerances only with prior approval, effective periods, and clear business rationale.

`NOT_EVALUATED` is appropriate when the source watermark is still open or reliable manifests/currency mappings are absent. `FAIL` is appropriate when past SLA e12 is missing per ID manifest, or STORE control total is off by +749 across compatible source/target snapshots. Triage should check manifest/sequences/offsets, connector logs, upstream releases, filters, null/invalid rows, retries, quarantine, source watermark, tenant ACLs, and downstream write status.

Suggested notice:

> "The 2026-12-09 POS batch received 14 receipts corresponding to 12 distinct event IDs, matching the expected count of 12. However, only 11 IDs match the manifest: e12 is missing and e99 is out of batch scope; two receipts are verified redeliveries. Unique observed amount totals 2,799 VND, exceeding the 2,050 VND control total by 749 VND, concentrated in STORE. Because key-set and amount controls FAILed, the batch is not eligible for certification; please check source e12, classify e99, and run a versioned reconciliation."

### 15.9. Exercise 9 — Schema, Source, and Replay

A table with only `expected_count,actual_count,is_pass` lacks: `run_id/source_system/tenant_id`, business date/timezone, manifest ID/version, cutoff/watermark/closed state, logical grain, source version, idempotency policy, partition key/spec, event type, currency/amount scale, expected/observed/matched sums, missing/extra/mispartitioned counts, tolerance/rule versions, evidence, owner/reviewer, and audit/replay linkage.

Minimal partition-level table:

```text
(run_id, source_system, tenant_id,
 business_date, channel, event_type, currency,
 partition_spec_version, manifest_version)
  -> expected_n, observed_unique_n, matched_n,
     missing_n, unexpected_n,
     expected_amount, observed_amount, matched_amount,
     count_status, key_set_status, total_status,
     cutoff, reason_codes, evidence_ref
```

A **unique key** on the left-hand key holds only if each run/version has one final result; attempt history must live in a separate table or add `evaluation_attempt_id` and select the final attempt. Detect wholly missing partitions via (1) manifest universe LEFT JOIN observed, (2) expected partition file/sequence checklists, (3) closed/watermarked source vs arrived-partition inventory.

Raw count exceeds expected due to **transport redeliveries**, **out-of-scope extra events**, or **multiple CDC revisions/duplicate logic**; or JOIN fanout. Distinguish each rather than applying blanket `DISTINCT`.

If the producer supplies valid e12 and confirms e99 belongs to another batch, the corrected Dec 09 canonical set is `e01–e12`:

```text
Expected logical events:    12
Observed logical events:    12
Matched:                    12
Missing:                     0
Unexpected:                  0
Expected total:           2050
Observed total:           2050
Matched coverage:         100%
STORE observed:          5 / 830
```

Create a **new run/correction record** storing `replay_parent_run`, reason, source/manifest/cutoff versions, raw evidence, approval, and downstream impact. Never overwrite the old `FAIL` run because it accurately records status **at the original cutoff**, vital evidence for SLA/timeliness.

Dashboards should include at least: matched coverage `matched/expected`; unexpected rate `unexpected/observed unique`; redelivery surplus `verified duplicate receipts/raw receipts`; per-partition count delta and amount delta (per currency); missing partitions `missing_expected_partitions/required_partitions`; freshness/watermark lag; control failure count/rate over **closed applicable partitions**; and replay backlog by owner and age.

## 16. Checklist for Operationalizing Batch Reconciliation

### 16.1. Source Contract and Time Boundaries

1. **Lock batch ID and scope:** source, tenant, event type, business date, and timezone.
2. **Independent manifest:** expected counts/totals/partitions, source watermark, version, and source evidence.
3. **Lock logical grain:** receipt, CDC event, current snapshot, or business order—never mix.
4. **Guarantee identity:** event/version keys and policies for retries, revisions, and conflicts.
5. **Lock knowledge cutoff:** prevent old runs from shifting due to late arrivals.
6. **Do not certify open sources:** show pending or provisional with explicit completion conditions.

### 16.2. Count and Partition Reconciliation

7. **Separate counts:** expected, raw receipts, verified duplicate surplus, received unique, matched, missing, unexpected.
8. **Compare IDs both ways:** expected→observed for missing, observed→expected for unexpected.
9. **Never pass on equal counts alone:** verify set/partition membership when reliable expected IDs exist.
10. **Complete manifest partition universe:** absent partitions need a count=0 row; out-of-manifest partitions need alerts.
11. **Preserve partition key semantics:** business date/timezone, channel taxonomy, source/tenant, currency, and schema version.
12. **Never use `COUNT(DISTINCT)` to hide conflicts:** merge only verified redeliveries while preserving distinct revisions and payloads.

### 16.3. Control Totals and Typed Data

13. **Lock total metric:** gross/net amount, quantity, debit/credit, sign, tax/refund, and units.
14. **Use exact decimals:** PostgreSQL `NUMERIC`, Java `BigDecimal` for money.
15. **Never sum mixed currencies:** group by currency or use approved, versioned FX conversions.
16. **Track NULL/invalid:** never coerce missing amounts to 0 or drop them from totals without recording coverage.
17. **Explicit tolerances:** absolute/relative, zero-denominator policy, scale, rounding, and approval.
18. **Never infer accuracy from equal `SUM`s:** use record-level mismatch/absolute error and contract-bound digests when needed.
19. **Never conflate accuracy with completeness:** an ID-matched event can still FAIL validity/accuracy.

### 16.4. Quality Gates, Auditing, and Recovery

20. **Versioned rule catalog:** count, key-set, partition, amount, watermark, and source presence each have distinct outcomes.
21. **Severity-aware gates:** critical missing, unexpected, conflict, or total mismatch must not be masked by aggregate scores.
22. **Retain quarantine/retry/review:** every received logical event has an auditable disposition, not just accepted rows.
23. **Manage evidence:** manifest, source/destination snapshots, missing/extra IDs, and reasons under proper access controls.
24. **Track SLA/age:** stale partitions, missing past cutoff, replay backlogs, and owners.
25. **Reproduce before re-evaluating:** re-run on exact source data/cutoff/policy rather than reading newer versions to spoof old runs.
26. **Approved corrections:** late data, batch moves, taxonomy or reference changes require new runs and before–after diffs.
27. **Never "force a match":** never fabricate events, strip extras without evidence, widen tolerances arbitrarily, or overwrite manifests.
28. **Certify only the scope actually proven:** PASS on one partition does not automatically PASS the whole batch.

### 16.5. Four Quick Verification Questions

Before releasing a reconciliation report, operators must be able to answer:

1. **If one event is missing and another is extra, can row counts still match?** Yes — ID-set checks are required.
2. **If two monetary values are wrong in opposite directions, can totals still match?** Yes — record-level checks are required where references exist.
3. **If an entire partition is lost, will `GROUP BY` on received data detect it?** No — a partition universe from the manifest is required.
4. **If late data arrives after batch close, can history be silently flipped to PASS?** No — re-evaluate with a new run/version and preserve the old outcome.

**Takeaway:** **Batch reconciliation** is not merely checking `COUNT(*)` or `SUM(amount)`. It means proving **the right population, the right events, the right totals, the right partitions, and the right timing**. A batch can have 12 event IDs on both sides yet still miss e12 and hold extra e99; it can have matching amount sums yet hold wrong records; or it can lose a whole partition invisibly to dashboards. By combining **independent manifests, grain/idempotency controls, two-way SQL/Java reconciliation, per-currency totals, watermarks, and evidence-backed quality gates**, **DATA_QUALITY** systems gain a trustworthy, explainable, and auditable foundation to detect shortages, extras, and discrepancies across batches.
