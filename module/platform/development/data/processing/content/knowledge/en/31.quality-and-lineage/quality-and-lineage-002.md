# Tracking Input Data That Produces Each Output (Data Lineage)

A report in a **DATA_PROCESSING** pipeline displays **revenue USD/PHONE = 1,400 cents**. Being arithmetically correct is still not enough to inspire confidence if an administrator cannot answer: which events did it come from, what rules cleaned them, which product catalog version was joined, were redelivered records excluded, and which snapshot is currently published? **Data lineage (tracing the origin and transformation path of data)** answers that chain of questions.

In a normalize → filter → transform → deduplicate → join → group → aggregate pipeline, each output may depend on **multiple sources and multiple transformations**. A `SUM` has millions of contributing records; a join enriches attributes from a reference table; a correction can reduce the value of an already published output. With only a "job succeeded" log, you cannot know *which* inputs produced the current value. Storing only the source filename is also insufficient to trace back exactly which records contributed.

This lesson belongs to the **Quality and Lineage** chapter in the **DATA_PROCESSING** module. Its goal is to design lineage that is **sufficient for verification**, handles differences across batch, streaming, and distributed execution, and avoids blowing up memory, leaking sensitive data, or claiming exact traceability when only high-level statistics are stored. Examples use Java 17, Collections, and the Stream API.

## 1. Learning Objectives

After this lesson, you can:

1. Explain lineage, provenance, business results, operational metadata, audit trails, and logs/traces; recognize that they link together without substituting for one another.
2. Distinguish **dataset-level**, **column/field-level**, **record-level**, and when needed **cell-level lineage**.
3. Design durable identities: `sourceDataset`, `sourceSnapshot`, `partition/offset` or file/row, `eventId`, `runId`, `logicVersion`, `referenceVersion`, `resultKey/revision`.
4. Interpret many-to-many relationships across source events, reference records, joins, groups/windows, and output revisions.
5. Handle lineage for `filter`, `dedup`, `map`, `join`, `groupBy`, `SUM/COUNT`, corrections/retractions, and late data.
6. Distinguish **direct contributors**, **lookup/control dependencies**, and **excluded records**.
7. Know when to store exact contributor IDs versus manifest/range/checksum/lineage summaries, and the verification limits of each choice.
8. Build a Java 17 demo preserving provenance across normalize, dedup, join, and aggregate steps, and trace an output back to input records.
9. Design SQL tables, publication manifests, quality gates, and audits to answer "why does this result exist?" or "which outputs are affected by source data X?".
10. Reconcile lineage across restarts, retries, reference updates, worker rescaling, window revisions, and backfills.
11. Protect sensitive data, control cardinality, manage retention, and enforce access control for lineage.
12. Write tests proving each output has valid provenance, receives no duplicate effects, and never publishes FINAL when lineage/completeness is invalid.

## 2. What Is Lineage, and How Does It Differ from Audit/Log/Trace?

**Data lineage** describes *which data passed through which transformation steps to produce which outputs*. Two common query directions exist:

- **Backward lineage / upstream tracing:** starting from an output and tracing back to source datasets, records, versions, and transformations.
- **Forward lineage / impact analysis:** starting from a source record or rule version and tracing forward to determine which outputs, reports, or systems are affected.

**Provenance** typically emphasizes evidence of data origin/contribution (records, artifacts, versions, derivation); in practice, the two terms are sometimes used nearly interchangeably. This lesson uses *lineage* for the pipeline-wide dependency graph and *provenance* for the evidence proving the origin/contributors of a specific output.

| Question to Answer | Appropriate Information Source | Cannot Be Inferred Solely From |
|---|---|---|
| "Where did today's PHONE = 1,400 cents come from?" | Result lineage by group/window/revision | CPU metrics or log level |
| "Which normalization rule processed event E-03?" | Lineage + `logicVersion`/rule version | `eventId` alone |
| "How many times did P2 retry?" | Attempt audit, structured logs, metrics | How many business effects committed |
| "Why was a unit quarantined?" | Decision audit + source identity + reason code | Published `SUM` |
| "Where did the join stage spend 2 seconds?" | Traces, latency metrics, logs | Which input records produced business output |
| "If source X is fixed, what needs rebuilding?" | Forward lineage/impact index + dependency versions | Trace ID alone |
| "Which output is the current FINAL version?" | Committed publication pointer/manifest | A "publish started" log line |

**A log with a correlation ID does not automatically become record-level lineage.** Logs can be sampled, duplicated, or lost across retries. Conversely, lineage does not replace traces: knowing which file produced an output does not reveal where an HTTP call stalled. For auditability, lineage, audits, and commit markers can live in separate durable, access-controlled stores and be linked by ID.

## 3. Running Example: Revenue and Product Catalog

Suppose source `sales-events` belongs to snapshot `S42`, and reference table `product-catalog` belongs to snapshot `C7`. We receive:

| Event ID | Physical Location | SKU | Amount (cents) | Meaning |
|---|---|---|---:|---|
| E-01 | P0:10 | P1 | +1,200 | SALE |
| E-02 | P0:11 | B1 | +500 | SALE |
| E-03 | P1:20 | P1 | +300 | SALE |
| E-04 | P1:21 | L1 | +2,500 | SALE |
| E-05 | P2:30 | P1 | -100 | Valid CORRECTION |
| E-06 | P2:31 | B1 | +200 | SALE |
| E-03 | P1:22 | P1 | +300 | Redelivery with same ID and payload |

Catalog snapshot `C7`:

| SKU | Category | Reference Source Record |
|---|---|---|
| P1 | PHONE | C7/catalog:0 |
| B1 | BOOK | C7/catalog:1 |
| L1 | LAPTOP | C7/catalog:2 |

Assume all amounts are USD, validation succeeds, and every business event ID is immutable. After deduplication and join:

| Output Key | COUNT | SUM (cents) | Actually Contributing Events |
|---|---:|---:|---|
| USD/PHONE | 3 | 1,400 | E-01 (+1200), E-03 (+300), E-05 (-100) |
| USD/BOOK | 2 | 700 | E-02 (+500), E-06 (+200) |
| USD/LAPTOP | 1 | 2,500 | E-04 (+2500) |
| **Total USD** | **6** | **4,600** | Six unique events |

Thus, tracing `USD/PHONE=1400` backward requires not just the three `eventId` values, but also knowing they joined against catalog record `P1` from version `C7` and which logic/rule version processed them. The E-03 copy at `P1:22` is a **real physical source occurrence**, yet creates no new business contribution; it must appear in the decision/dedup audit, **not** in the contributor set committed twice.

### 3.1. Derivation Graph of an Output

```mermaid
flowchart LR
    S1["E-01 / P0:10 / +1200"] --> N[Normalize + validate]
    S2["E-03 / P1:20 / +300"] --> N
    S3["E-05 / P2:30 / -100"] --> N
    S4["E-03 replay / P1:22"] --> D[Dedup decision: skip]
    N --> J[Join SKU P1]
    R["Catalog C7 / P1 -> PHONE"] --> J
    J --> A["Group USD/PHONE<br>COUNT=3, SUM=1400"]
    A --> V[Validate + staging]
    V --> P["Published output revision"]
    D -.-> U[Dedup/audit ledger]
```

Solid lines depict **contributing data paths**; the replay branch goes to the **excluded-record audit** without increasing the sum. The `Join` step depends on catalog `C7`; merely swapping the catalog to `C8` without recomputing/verifying could change P1's category even with zero new sales.

### 3.2. Lineage Has Multiple Relationship Types

Not every edge means "added a record". The model should distinguish:

- **DERIVED_FROM:** an output fact created from an input fact.
- **CONTRIBUTED_TO:** an event producing a `(+amount,+count)` contribution to an aggregate.
- **LOOKED_UP_IN:** a join using a reference record or reference snapshot.
- **FILTERED_OUT:** an event failing a versioned rule predicate.
- **DEDUP_SKIPPED:** an occurrence skipped because an equivalent event identity already exists.
- **CORRECTED_BY / RETRACTED_BY:** a revision/correction altering a prior effect.
- **PUBLISHED_AS:** a staging artifact selected into an output snapshot/revision.

Using a single generic `dependsOn` edge everywhere invites readers to miscount a reference record as a transaction, or assume a duplicate contributed to revenue.

## 4. Levels of Lineage Granularity

### 4.1. Dataset-Level Lineage

Example:

```text
sales-events (S42) ─┐
                    ├─ normalize+join+group (logic-v5) ─ daily-sales (run-42)
product-catalog (C7) ─┘
```

Shows which **datasets and versions** affect the output dataset. Useful for cataloging, discovery, dependencies, and large-scale impact analysis.

It **does not prove** specifically that E-01 or E-03 contributed to `USD/PHONE`, because dataset-level edges only state that the two datasets participated in the pipeline.

### 4.2. Column/Field-Level Lineage

Example:

```text
sales.amountCents  -> validation -> SUM -> result.totalCents
sales.eventId      -> dedup                -> unique contribution set
sales.sku          -> join catalog.sku
catalog.category   -> normalize            -> result.category
sales.currency     -> normalize            -> result.currency
```

Shows **which input fields** determine each output field. Very helpful during schema drift, rounding changes, or mapping updates. Still, it does not identify **which exact records** contributed to a given output row.

### 4.3. Record-Level Lineage

For `USD/PHONE` revision R1:

```text
resultId = (daily-sales, run-42, R1, USD, PHONE)

contributors:
  E-01 -> sales-events/S42/P0/offset=10; amount=+1200
  E-03 -> sales-events/S42/P1/offset=20; amount=+300
  E-05 -> sales-events/S42/P2/offset=30; amount=-100

lookup dependencies:
  catalog/C7/P1 -> category=PHONE
```

Record-level lineage answers "which source records affected a specific output?". For one-to-many joins, record the identity of the **matched pair** or multiplicity rule rather than just an unstructured list of input IDs.

### 4.4. Cell/Value-Level Lineage

Even within a single output row, different fields can come from different sources:

```text
output.totalCents  <- SUM(amountCents of E-01,E-03,E-05)
output.eventCount  <- COUNT(effective contributions)
output.category    <- catalog C7/P1/category
output.businessDay <- window assignment policy + eventTime
```

Cell-level lineage verifies individual values precisely, yet is **more expensive** than dataset/record-level lineage. Not every pipeline needs to store per-cell edges permanently. Choose granularity based on audit, correction, debugging, and storage-cost requirements.

### 4.5. Granularity Selection Table

| Question | Minimum Level Usually Required |
|---|---|
| Which datasets depend on file A? | Dataset-level + version |
| Which rule produces the `totalCents` field? | Column-level + `logicVersion` |
| Which group did event E-03 enter? | Record-level + reverse index |
| Why is the PHONE result equal to 1400? | Record contributors + transformations |
| Which groups are affected by changing catalog C7 to C8? | Record/key-level reference dependency or conservative dataset-level |
| Which FX rate applied to cell `totalVnd`? | Field/cell-level + reference rate version |
| Can this run be replayed identically? | Source snapshots + versions + deterministic transforms + commit identity |

Coarser levels can estimate a **conservative impact scope**, but you must never claim exact per-event traceability if only dataset names were stored.

## 5. Lineage Identity: Never Overload One Ambiguous ID for Everything

A real-world record has **at least three identity layers**:

1. **Physical source occurrence:** its appearance at a file/row, topic/partition/offset, or object/version.
2. **Logical business event:** a stable `eventId` used to deduplicate redeliveries of the same event.
3. **Effect/output identity:** the transform, group key, window, and revision where the event takes effect.

Example:

```text
Physical reference:
  dataset=sales-events
  snapshot=S42
  partition=P1
  offset=20
  recordId=E-03

Logical event:
  eventId=E-03
  payloadDigest=...

Output:
  dataset=daily-sales
  run=run-42
  logicVersion=logic-v5
  referenceVersion=C7
  key=(USD,PHONE)
  revision=1
```

If E-03 is redelivered at `P1:22`, the physical occurrence changes while the logical event and effect remain unchanged. If E-03 arrives with a different payload, that is a **conflict** and must not be resolved by arbitrarily picking one version. When the business needs to amend a transaction, use a **correction/revision with its own identity linked to the original fact**, rather than reusing an immutable event ID for a new payload.

### 5.1. Source Snapshots Matter More Than Read Timestamps

A filename can be overwritten, a topic has retention, and a reference table changes over time. Traceability and reproducibility require **content version identity**:

- File: URI/path + object version/generation or immutable content digest + row range.
- Kafka-like source: cluster/topic/partition/offset together with topic/source snapshot identity and retention policy.
- Database: table/schema + snapshot/transaction ID or CDC log position + version rule.
- Reference: catalog version, effective time range, and matched record.

**Storing only `readAt=2026-11-29T...` is not enough** to prove source contents did not change.

### 5.2. Transformation Functions Are Part of Lineage Too

With identical inputs:

```text
logic-v1: category = raw category
logic-v2: category = normalized catalog category
```

different outputs can result. Therefore, record `logicVersion`, schema version, config/filter policy, timezone, window definition, currency conversion rule, rounding mode, and reference snapshot as appropriate. When exact reproducibility is required, ensure the code/config/artifacts or an equivalent verified mechanism remains accessible.

## 6. Lineage Across Each Pipeline Operator

| Operator | How Should Outputs Attach Lineage? | Risk If Missing |
|---|---|---|
| **Normalize** | Keep source ref and applied rule/version | Cannot explain why a key changed |
| **Filter** | Record decision + reason with source ref when audit is needed | Events "vanish"; hard to tell errors from skips |
| **Map/transform** | Link output fields to input fields/rules | Unknown origin of computed values |
| **Dedup** | Select one logical effect; log skipped physical occurrences | Double counting or unexplained duplicates |
| **Join** | Record two/many source refs per match and reference version | Unknown which table supplied enriched attributes |
| **GroupBy** | Associate group key with its contribution set | Cannot trace from aggregate back to members |
| **SUM/COUNT** | Record contributions/multiplicity/deltas per contract | Errors during replay, corrections, or windows |
| **Sort/top-k** | Record comparator/rule/tie-breaker determining membership | Hard to reproduce ranking |
| **Window** | Record event-time, window bounds, watermark policy, revision | Cannot explain late updates |
| **Publish** | Link artifact/output revision to run/manifest/commit | Mixing snapshots or tracing inactive builds |

### 6.1. `filter`: Missing Outputs Still Need Reasons When Required

A record with `kind=HEARTBEAT` is dropped by contract; a record with an unparseable `amountCents` must STOP or QUARANTINE per policy. If only accepted outputs are stored, both cases look like "missing records".

A decision record might look like:

```text
sourceRef: sales-events/S42/P3:58
eventId: E-UNKNOWN
decision: QUARANTINED
reasonCode: INVALID_AMOUNT
ruleVersion: validation-v4
commitId: quarantine-334
```

**Do not record `filtered_out` as `contributed=0`** when it is a source error lacking a business decision allowing a skip.

### 6.2. `dedup`: Physical Occurrences Differ from the Contributor Set

In the example, E-03 arrives twice. You can record:

```text
APPLIED logical event E-03 from P1:20
DEDUP_SKIPPED occurrence P1:22 -> references E-03/P1:20
```

The `SUM` lineage counts E-03's contribution **once**. Audits can still record both attempts/occurrences. Retention must span long enough to deduplicate across retries/replays; an in-memory `HashSet` cannot replace a durable dedup ledger across crashes.

### 6.3. `join`: Join Keys Alone Do Not Prove a Match

If `sales.sku=P1` joins `catalog.sku=P1` from snapshot `C7`, each enriched event has two upstream sources:

```text
enriched(E-03) depends_on:
  sale record sales-events/S42/P1:20
  product record product-catalog/C7/catalog:0
```

If poor data quality leaves two P1 rows in the catalog, the join can fan out into two outputs. Lineage must reflect **both actual matches or block the invalid join**; never keep an arbitrary P1 row and claim uniqueness. For as-of/temporal joins, also record `validFrom`/`validTo`, event time, processing time, and reference revision.

### 6.4. `groupBy/SUM`: Contributor Sets and Summation

For group PHONE:

```text
Contribution tuples:
  (E-01, sale=P0:10, catalog=C7/P1, +1200)
  (E-03, sale=P1:20, catalog=C7/P1, +300)
  (E-05, sale=P2:30, catalog=C7/P1, -100)

count = 3
sum   = +1200 + 300 - 100 = 1400
```

Storing only a **set of unique reference sources** shows just one catalog row `P1`; that does not mean the aggregate had only one contribution. One reference row can be looked up many times; a contribution must link both **fact**, **reference**, and the match relationship.

### 6.5. Correction/Retraction: Lineage Needs Time and Version Dimensions

A correction can be modeled as a **separate delta** (like E-05 = -100), or an **upsert/retraction** replacing an old fact value. The two contracts differ:

```text
Delta model:
  SUM += correctionDelta

Replacement model:
  SUM -= oldContribution
  SUM += newContribution
```

In the replacement model, lineage should point to the old output revision, superseded fact, new contributors, and correction reason. Never sum full values across multiple revisions when computing revenue; a new revision **replaces** the prior one rather than representing a brand-new sale event.

## 7. Choosing a Storage Model: Exact Contributors, Manifests, or Summaries?

Recording a lineage edge for every single contribution can be very expensive. If an output table has 100 groups computed from 500 million events, **exact record-level lineage** may require hundreds of millions of contribution edges, not counting join fan-out, sliding windows, and output revisions. Therefore, choose granularity with an explicit budget.

| Model | What Is Stored? | Answers Well | Cannot Answer Alone |
|---|---|---|---|
| **Exact contributor edges** | Output ID → every event/source ref + role/amount | Why does this sum have each contribution? | Large storage/index cost, retention |
| **Unit-level lineage manifest** | Output/run → source snapshots, file/partition/offset ranges, checksums | Which source units did the output use? | Whether a specific event passed filter/join |
| **Column-level graph** | Output field → input fields + rules | What breaks when rules/fields change? | List of individual events contributing to a row |
| **Aggregate summary** | Count, sum, distinct hash/count, min/max source ranges | Statistical completeness reconciliation | Exact contributor set without stored IDs |
| **Compact membership index** | Sorted IDs, bitmaps over integer domains, compressed sets | Membership checks / ID lookups | Requires careful ID domain, version, decoding |
| **On-demand recomputation** | Manifest + immutable sources + code/rules/reference versions | Reconstruct provenance at query time | Impossible if sources/logic were deleted |
| **Sampled lineage** | A representative subset of edges | Investigating trends / example paths | Cannot prove every single contribution |

**Never call a file-level manifest "exact record-level lineage".** A file may hold 10,000 records while a filter keeps only 30; appearing in the manifest does **not** prove all 10,000 contributed. If audits require per-event proof, store full contributor edges or ensure exact deterministic replay from immutable inputs.

### 7.1. Different Query Directions Need Different Indexes

- **Backward:** `outputId -> contributor source IDs`. Can be indexed by `(runId,resultKey,revision)`.
- **Forward:** `sourceId/sourceRef -> affected output IDs`. Can be indexed by `(sourceDataset,sourceSnapshot,partition,offset)` or `(logicalEventId,logicVersion)`.

Storing a JSON array of 10 million IDs inside one output row makes backward queries simple, yet forward impact queries become very hard and updates/corrections become heavy. Edge tables or inverted indexes work better, factoring in storage/index cost and access control.

### 7.2. One Source ID Alone Cannot Reconstruct Values

Lineage edge `E-03 -> PHONE` states E-03 was present. Explaining `SUM` also requires knowing:

- **Which snapshot/version** E-03 was read from;
- How many normalized cents its amount became;
- Which catalog/rule version produced the currency and group key;
- Contribution sign/multiplicity (+300 or -300);
- Whether any correction/retraction superseded it;
- Which result revision is effective.

Storing `amount` on the lineage edge enables quick reconciliation, though sensitive edges must be access-controlled; meanwhile, **the business result remains the source of truth for published figures**, and audit edges must never silently alter committed totals.

### 7.3. Hashes/Checksums Prove Integrity, Not Lineage By Themselves

A SHA-256 digest of a source file or output manifest detects content drift; if the hash matches, it increases confidence that the referenced artifact is unchanged. Yet **hashing a list of input IDs cannot recover the list**. Neither does a hash prove dedup/filter/join policies were right if the hashing code itself was wrong.

Proving contributor membership with Merkle trees or cryptographic proofs requires designing canonical encoding, ordering, tree/versioning, and verification protocols. Never claim "we have checksums, so traceability is complete".

## 8. Lineage Graph Model and Minimum Metadata

A general model has **nodes** and **edges**:

```text
Node types:
  SOURCE_RECORD
  SOURCE_DATASET_VERSION
  REFERENCE_RECORD_VERSION
  TRANSFORM_RUN
  WORK_UNIT_ATTEMPT
  INTERMEDIATE_ARTIFACT
  OUTPUT_RECORD_VERSION
  PUBLISHED_SNAPSHOT

Edge types:
  READ_FROM, DERIVED_FROM, CONTRIBUTED_TO,
  JOINED_WITH, FILTERED_OUT, DEDUP_SKIPPED,
  CORRECTED_BY, PUBLISHED_AS
```

One `OUTPUT_RECORD_VERSION` may link to 10,000 `SOURCE_RECORD` nodes; one input record may link to multiple output windows. **The graph remains a DAG** when every node carries immutable versions/revisions and edges follow derivation direction; using a single mutable "current value" node across revisions easily introduces ambiguity or cycles when newer outputs overwrite older states.

### 8.1. Attach Metadata Early at Ingestion

```text
sourceDatasetId   : sales-events
sourceSnapshotId  : S42
physicalPartition : P1
physicalPosition  : offset 20
recordId          : E-03
schemaVersion     : sale-v2
eventTime         : 2026-11-29T09:59:00Z
payloadDigest     : digest if verification needed
```

Details like partition/offset may only exist at the connector boundary. Losing them before normalization can make "guessing back" a row's origin after joins/groupBy impossible. Wrap provenance metadata in an **immutable envelope** or stable-keyed sidecar and preserve it across transforms.

### 8.2. Pin Logic and Reference Versions for a Run

A minimal run manifest:

```yaml
runId: run-42
datasetId: daily-sales
businessScope: 2026-11-29
sourceSnapshots:
  sales-events: S42
  product-catalog: C7
logicVersion: sales-aggregation-v5
normalizationVersion: normalize-v3
joinPolicy: exact-sku-one-to-one-v2
dedupScope: eventId-within-run-plus-durable-ledger
currency: USD
windowPolicy: daily-utc-v1
expectedUnits: [P0, P1, P2]
resultRevision: 1
visibility: STAGING
```

This is a conceptual example; **not a metadata YAML file to be created by this lesson**. Real systems must model source offsets/ranges, object versions, schema evolution, quality gates, commit markers, and watermark policies appropriately. `STAGING` visibility means consumers must not read it as FINAL.

### 8.3. Distinguish "Traced" from "Committed"

A worker may write lineage edges to staging before the output commits. If the task fails, those edges are **attempt provenance**, not lineage of a published business result.

The rule should be:

```text
Published output revision
  -> committed result artifact
  -> accepted work unit attempts
  -> immutable input snapshot/record refs
  -> immutable transform/config/reference versions
```

Without an accepted-attempt/commit boundary, two attempts of the same work unit could produce two sets of edges and corrupt contributor counts.

## 9. Lineage in Java Collections and the Stream API

In Java Streams, a safe pattern carries provenance alongside business values via **immutable records**.

```java
record SourceRef(
        String dataset, String snapshot, String partition,
        long position, String recordId
) {}

record EnrichedSale(
        String eventId,
        String currency,
        String category,
        long amountCents,
        SourceRef saleRef,
        SourceRef productRef
) {}
```

Then `map` transforms `RawSale` into a new value **carrying its source**; `filter` can emit separate decision audits; `collect` builds aggregates and contributor indexes.

### 9.1. Anti-Pattern: Keeping Only Values and Dropping Metadata Too Soon

```java
Map<String, Long> totals = rawEvents.stream()
        .map(this::normalize)
        .collect(Collectors.groupingBy(
                Sale::category,
                Collectors.summingLong(Sale::amountCents)));
```

This is fine if you **only** need totals and reliable lineage lives elsewhere. However, if all metadata is stripped after `normalize`, a `Map<String, Long>` alone cannot tell you contributor IDs. `Map` does not automatically remember who contributed to each `SUM`.

### 9.2. Retaining Provenance Inside a Contract-Bound Collector

A per-group accumulator can hold:

```java
final class MutableAggregate {
    long count;
    long sumCents;
    List<Contribution> contributors = new ArrayList<>();

    void add(EnrichedSale sale) {
        long nextCount = Math.addExact(count, 1L);
        long nextSum = Math.addExact(sumCents, sale.amountCents());
        contributors.add(new Contribution(
                sale.eventId(),
                sale.saleRef(),
                sale.productRef(),
                sale.amountCents()));
        count = nextCount;
        sumCents = nextSum;
    }
}
```

`Contribution` here is an illustrative type with the fields shown; Section 12 provides complete self-contained code. A mutable accumulator needs a **clear owner**: across parallel tasks, never share unsynchronized `ArrayList`/`HashMap` instances. Use partition-local partial accumulators and merge them, or implement a proper custom `Collector` (`supplier/accumulator/combiner/finisher`).

### 9.3. Never Use `peek` to Persist Mandatory Lineage

```java
// WRONG if edges are mandatory business evidence:
stream.peek(e -> lineageStore.saveEdge(e))
      .count();
```

`peek` is an intermediate operation that may be elided if a terminal operation does not require element traversal. Even when executed, it does not bind output commit and lineage edge persistence inside the same transaction. For critical lineage, build **provenance-carrying data structures** along the computation path, then persist outputs + edges + commit markers via a durable protocol. Never use `logger.info` or `peek` as a transaction log.

### 9.4. Deduplicate Before Aggregating

```java
Map<String, EnrichedSale> accepted = enriched.stream()
        .collect(Collectors.toMap(
                EnrichedSale::eventId,
                Function.identity(),
                (first, again) -> {
                    if (!sameBusinessPayload(first, again)) {
                        throw new IllegalStateException("Event conflict");
                    }
                    return first;
                },
                LinkedHashMap::new));
```

`sameBusinessPayload` is illustrative logic comparing canonical business fields rather than two differing physical `SourceRef` locations of a redelivery. Such a collector keeps one accepted event per ID **within the current batch**; production requires durable dedup across process restarts and checkpoints. Excluded physical occurrences still need separate audits if full explanation is required.

### 9.5. Group Keys Must Include All Dimensions

```text
GroupKey = (currency, category, businessDay,
            windowStart, windowEnd, logicVersion)
```

Grouping by category alone can wrongly merge USD and EUR into the same result. With overlapping windows, one event may validly contribute to multiple windows; in that case, one `eventId` having multiple `CONTRIBUTED_TO` edges is **correct**, not a duplicate effect.

## 10. Storing Lineage in SQL: A Reference Model

The tables below illustrate a dataset aggregated by `(runId,revision,currency,category)` with exact contributors and decisions for physical source occurrences. Syntax follows PostgreSQL and must be adapted for real production schemas and retention policies.

```sql
-- Run with pinned source/logic snapshots.
CREATE TABLE lineage_runs (
    run_id             TEXT PRIMARY KEY,
    output_dataset     TEXT NOT NULL,
    sales_snapshot     TEXT NOT NULL,
    catalog_snapshot   TEXT NOT NULL,
    logic_version      TEXT NOT NULL,
    source_scope       TEXT NOT NULL,
    run_state          TEXT NOT NULL CHECK (
        run_state IN ('BUILDING','BLOCKED','VALIDATED','PUBLISHED')
    ),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One output version; immutable once committed.
CREATE TABLE output_versions (
    run_id          TEXT NOT NULL REFERENCES lineage_runs(run_id),
    revision        BIGINT NOT NULL CHECK (revision > 0),
    currency        TEXT NOT NULL,
    category        TEXT NOT NULL,
    event_count     BIGINT NOT NULL CHECK (event_count >= 0),
    total_cents     BIGINT NOT NULL,
    PRIMARY KEY (run_id,revision,currency,category)
);

-- Each ACCEPTED contribution to an output row.
-- An eventId may span multiple output windows, yet produces
-- at most one effect per output key/revision in this example contract.
CREATE TABLE output_contributors (
    run_id             TEXT NOT NULL,
    revision           BIGINT NOT NULL,
    currency           TEXT NOT NULL,
    category           TEXT NOT NULL,
    event_id           TEXT NOT NULL,
    sale_dataset       TEXT NOT NULL,
    sale_snapshot      TEXT NOT NULL,
    sale_partition     TEXT NOT NULL,
    sale_position      BIGINT NOT NULL,
    catalog_snapshot   TEXT NOT NULL,
    catalog_partition  TEXT NOT NULL,
    catalog_position   BIGINT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    PRIMARY KEY (
        run_id, revision, currency, category, event_id
    ),
    FOREIGN KEY (run_id,revision,currency,category)
        REFERENCES output_versions(
            run_id,revision,currency,category
        )
);

-- Physical occurrences that were skipped, quarantined, or applied.
-- Outcome per occurrence; do not substitute for a committed
-- business-effect ledger under a different protocol.
CREATE TABLE processing_decisions (
    run_id           TEXT NOT NULL REFERENCES lineage_runs(run_id),
    source_dataset   TEXT NOT NULL,
    source_snapshot  TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    source_position  BIGINT NOT NULL,
    event_id         TEXT,
    outcome          TEXT NOT NULL CHECK (
        outcome IN ('APPLIED','DEDUP_SKIPPED','SKIPPED','QUARANTINED')
    ),
    reason_code      TEXT NOT NULL,
    rule_version     TEXT NOT NULL,
    PRIMARY KEY (
        run_id,source_dataset,source_snapshot,
        source_partition,source_position
    )
);

-- Active pointer: consumers read only committed publications.
CREATE TABLE published_outputs (
    dataset_id        TEXT PRIMARY KEY,
    active_run_id     TEXT NOT NULL REFERENCES lineage_runs(run_id),
    active_revision   BIGINT NOT NULL CHECK (active_revision > 0),
    visibility        TEXT NOT NULL CHECK (
        visibility IN ('PROVISIONAL','FINAL')
    )
);

CREATE INDEX idx_contributor_source
    ON output_contributors (
        sale_dataset,sale_snapshot,sale_partition,sale_position
    );

CREATE INDEX idx_contributor_event
    ON output_contributors (event_id);
```

**Design note:** this is an **educational model**, not a complete production schema. Real systems must ensure publication pointers reference only runs/revisions with complete rows and passing quality gates, enforce scope/catalog snapshot constraints, apply access control, partition/index appropriately, prevent post-publish row mutation, and use proper transactions. If a single valid event contributes multiple times to the same output key via a join with multiplicity, the contributor primary key must include `matchId/contributionId` instead of `event_id` alone.

### 10.1. Tracing an Output Backward

```sql
SELECT
    event_id,
    sale_dataset, sale_snapshot, sale_partition, sale_position,
    catalog_snapshot, catalog_partition, catalog_position,
    amount_cents
FROM output_contributors
WHERE run_id = 'run-42'
  AND revision = 1
  AND currency = 'USD'
  AND category = 'PHONE'
ORDER BY event_id;
```

Expected rows include E-01, E-03, and E-05. To query the **active** run, join `published_outputs` and use `active_run_id/active_revision` rather than hardcoding; avoid reading staging outputs.

### 10.2. Tracing Forward from an Event

```sql
SELECT
    run_id, revision, currency, category, amount_cents
FROM output_contributors
WHERE event_id = 'E-03'
ORDER BY run_id, revision, currency, category;
```

This is an impact index by logical event ID. If IDs are unique only within a **dataset/tenant/scope**, include those dimensions in keys and queries; never assume every system generates globally unique IDs.

### 10.3. Reconciling COUNT/SUM Against Contributor Edges

```sql
SELECT
    o.run_id, o.revision, o.currency, o.category,
    o.event_count,
    COUNT(c.event_id) AS contributors_count,
    o.total_cents,
    COALESCE(SUM(c.amount_cents), 0) AS contributors_sum
FROM output_versions AS o
LEFT JOIN output_contributors AS c
  ON c.run_id = o.run_id
 AND c.revision = o.revision
 AND c.currency = o.currency
 AND c.category = o.category
WHERE o.run_id = 'run-42'
GROUP BY
    o.run_id,o.revision,o.currency,o.category,
    o.event_count,o.total_cents;
```

In this example where each unique event contributes one row per output key, expect `event_count = contributors_count` and `total_cents = contributors_sum`. In real systems, PostgreSQL's `SUM(BIGINT)` has specific precision semantics; manage range/scale when exporting to Java or APIs. If using **sampled lineage**, these two equalities do not hold; label `lineageCoverage=PARTIAL/SAMPLED`.

### 10.4. Publication Transactions and Immutability

One organization pattern is **writing staging outputs/edges by run and revision**, validating every unit, and then atomically updating run state and the active pointer inside a transaction:

```sql
BEGIN;

-- Illustrates only the publish step after all artifacts
-- and quality checks have been verified at the proper boundaries.
UPDATE lineage_runs
SET run_state = 'PUBLISHED'
WHERE run_id = 'run-42'
  AND run_state = 'VALIDATED';

-- In a real system, verify the UPDATE affected exactly 1 row,
-- the revision has complete outputs, and no invalid run swap occurred.
INSERT INTO published_outputs (
    dataset_id, active_run_id, active_revision, visibility
)
VALUES ('daily-sales', 'run-42', 1, 'FINAL')
ON CONFLICT (dataset_id)
DO UPDATE SET
    active_run_id = EXCLUDED.active_run_id,
    active_revision = EXCLUDED.active_revision,
    visibility = EXCLUDED.visibility;

COMMIT;
```

**Do not use this snippet as a full production protocol:** if the `UPDATE` affects 0 rows, the `INSERT` could still execute; the application or stored procedure must check row counts and roll back. Moreover, concurrent-writer fencing/CAS on the active pointer and verification that lineage/output rows actually committed are essential. On object stores, manifest pointers do not share the same atomic rename semantics across every storage engine; design according to the store's guarantees.

### 10.5. Attempt Audits Differ from Accepted Output Lineage

The `processing_decisions` table may contain a `DEDUP_SKIPPED` occurrence at P1:22. It is not a contributor to `USD/PHONE`. If a worker crashes and retries, multiple attempt histories may arise while the final output still reflects one accepted effect per logical event ID. Storing per-attempt traces/logs is helpful, yet **does not** replace the committed lineage table.

## 11. Java Contracts: Business Values Carrying Provenance

In Java, a simple way to avoid "dropping" metadata between stages is to create records holding both business values and provenance. You do not need every operator to carry a huge list: use **`SourceRef`/`Contribution`** or an ID pointing to a separate lineage store.

```text
RawSale
  { SourceRef, eventId, sku, currency, kind, amountCents }
        |
        v normalize
Sale
  { SourceRef, canonical eventId/sku/currency/kind, amountCents }
        |
        v dedup(eventId)
Accepted Sale
  + dedup decision for duplicate physical occurrence
        |
        v join Product(sourceRef from catalog snapshot)
Contribution
  { eventId, sale SourceRef, catalog SourceRef, amountCents }
        |
        v group/aggregate
OutputRow
  { outputKey, count, sumCents, contributions }
```

Note the two identities:

- `eventId` serves **logical dedup** of an immutable business event.
- `SourceRef` tracks **physical occurrences**, which can differ across redeliveries.

If you define `record Sale(SourceRef,... )` and compare two records with `equals` for deduplication, two deliveries of E-03 at different positions will **not be equal** because their `SourceRef` differs. Compare **canonical business payloads** keyed by event ID instead of treating physical location as business content.

### 11.1. What Should a Task Return?

For small batches, returning `List<EnrichedSale>` works. For large batches, a task can write partial outputs:

```text
workUnitResult:
  unitId, attemptId, sourceRange, sourceChecksum
  committedPartialStatsPath
  committedLineageEdgesPath
  resultCount/resultChecksum
  lineageCoverage=EXACT
  logicVersion, referenceVersion
```

Fan-in verifies the **same accepted attempt** for both stats and lineage. Never combine stats from attempt A with lineage from attempt B if the two attempts could have used different reference snapshots.

### 11.2. Published Results Should Be Immutable

`Map.copyOf` and `List.copyOf` protect collection structure via the API, yet they are **shallow copies**. If a map holds a `MutableAccumulator`, callers can still mutate the accumulator. Use immutable `record Stats`, `record Contribution`, `record OutputRow`, and explicit snapshot/commit boundaries.

### 11.3. One Event Can Produce Multiple Contributions

Case of a one-to-many join:

```text
sale E7 joins payment PA, PB
=> 2 matched output records
```

If the contract expects one output per match, contribution identity needs `(saleEventId,paymentId)` or a stable `matchId`. Do not key solely on `eventId` and drop valid matches. If the contract expects **one effect per sale**, verify join cardinality and choose a rule before aggregating.

## 12. Complete Java 17 Example: Tracing Output Back to Contributor Events

This self-contained example simulates the exact dataset from Section 3 inside one JVM:

1. Receives seven physical sale occurrences from snapshot `S42`.
2. Normalizes fields to canonical form using `Locale.ROOT`.
3. Deduplicates by logical `eventId` while keeping the physical occurrence of the redelivery.
4. Joins against immutable product catalog snapshot `C7`.
5. Builds `(currency,category)` groups while recording each `Contribution` with sale `SourceRef`, catalog `SourceRef`, and amount.
6. Packages `OutputRow` with `Stats` and an immutable contributor list.
7. Verifies arithmetic and lineage; traces E-03 backward; rejects a missing catalog entry.

The program has **no** real database, Kafka checkpoint, transaction, or publication. `status=STAGING` is printed explicitly so an in-memory report is not mistaken for a committed FINAL publication.

Save the code below as `RecordLineageDemo.java` and run with Java 17:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class RecordLineageDemo {
    static final String RUN_ID = "run-42";
    static final String LOGIC_VERSION = "sales-v5";
    static final String SALES_SNAPSHOT = "S42";
    static final String CATALOG_SNAPSHOT = "C7";

    record SourceRef(
            String dataset,
            String snapshot,
            String partition,
            long position,
            String recordId
    ) {
        SourceRef {
            Objects.requireNonNull(dataset);
            Objects.requireNonNull(snapshot);
            Objects.requireNonNull(partition);
            Objects.requireNonNull(recordId);
            if (position < 0) {
                throw new IllegalArgumentException("Negative position");
            }
        }

        String path() {
            return dataset + "/" + snapshot
                    + "/" + partition + ":" + position;
        }
    }

    record RawSale(
            SourceRef source,
            String eventId,
            String kind,
            String sku,
            String currency,
            long amountCents
    ) {}

    record Sale(
            SourceRef source,
            String eventId,
            String kind,
            String sku,
            String currency,
            long amountCents
    ) {}

    record Product(
            SourceRef source,
            String sku,
            String category
    ) {}

    record GroupKey(String currency, String category) {}

    // An accepted contribution: both fact and lookup are present.
    record Contribution(
            String eventId,
            SourceRef saleSource,
            SourceRef catalogSource,
            long amountCents
    ) {}

    record Stats(long count, long sumCents) {}

    record OutputRow(
            String runId,
            long revision,
            GroupKey key,
            Stats stats,
            List<Contribution> contributions
    ) {
        OutputRow {
            contributions = List.copyOf(contributions);
        }
    }

    record Report(
            String runId,
            String logicVersion,
            String catalogSnapshot,
            int physicalOccurrences,
            int uniqueBusinessEvents,
            Map<GroupKey, OutputRow> rows,
            List<SourceRef> dedupSkippedOccurrences
    ) {
        Report {
            rows = Map.copyOf(rows);
            dedupSkippedOccurrences =
                    List.copyOf(dedupSkippedOccurrences);
        }
    }

    static String canonical(String text, String name) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing " + name);
        }
        return text.strip().toUpperCase(Locale.ROOT);
    }

    static Sale normalize(RawSale raw) {
        Objects.requireNonNull(raw, "raw");
        SourceRef source = Objects.requireNonNull(raw.source());
        if (!source.dataset().equals("sales-events")
                || !source.snapshot().equals(SALES_SNAPSHOT)
                || !Objects.equals(
                        source.recordId(), raw.eventId())) {
            throw new IllegalArgumentException(
                    "Unexpected source snapshot/record identity");
        }

        String id = canonical(raw.eventId(), "eventId");
        String kind = canonical(raw.kind(), "kind");
        String sku = canonical(raw.sku(), "sku");
        String currency = canonical(raw.currency(), "currency");

        if (!kind.equals("SALE") && !kind.equals("CORRECTION")) {
            throw new IllegalArgumentException(
                    "Unsupported kind: " + kind);
        }
        if (!currency.equals("USD")) {
            throw new IllegalArgumentException(
                    "Demo accepts only USD");
        }
        if (kind.equals("SALE") && raw.amountCents() < 0L) {
            throw new IllegalArgumentException("Negative SALE");
        }
        return new Sale(
                source, id, kind, sku,
                currency, raw.amountCents());
    }

    // Physical SourceRef is NOT part of payload comparison
    // for logical redelivery of the same event ID.
    static boolean sameBusinessPayload(Sale a, Sale b) {
        return a.eventId().equals(b.eventId())
                && a.kind().equals(b.kind())
                && a.sku().equals(b.sku())
                && a.currency().equals(b.currency())
                && a.amountCents() == b.amountCents();
    }

    static final class MutableAggregate {
        long count;
        long sumCents;
        final List<Contribution> contributions =
                new ArrayList<>();

        void accept(Sale sale, Product product) {
            long nextCount = Math.addExact(count, 1L);
            long nextSum =
                    Math.addExact(sumCents, sale.amountCents());

            contributions.add(new Contribution(
                    sale.eventId(),
                    sale.source(),
                    product.source(),
                    sale.amountCents()));
            count = nextCount;
            sumCents = nextSum;
        }

        OutputRow freeze(GroupKey key) {
            List<Contribution> ordered =
                    contributions.stream()
                    .sorted(Comparator.comparing(
                            Contribution::eventId))
                    .toList();
            return new OutputRow(
                    RUN_ID,
                    1L,
                    key,
                    new Stats(count, sumCents),
                    ordered);
        }
    }

    static Report build(
            List<RawSale> physicalSource,
            Map<String, Product> products
    ) {
        // Stage 1: Stream normalize without mutating source.
        List<Sale> normalized = physicalSource.stream()
                .map(RecordLineageDemo::normalize)
                .toList();

        // Stage 2: each logical event is APPLIED once.
        Map<String, Sale> acceptedById = new LinkedHashMap<>();
        List<SourceRef> duplicates = new ArrayList<>();
        for (Sale sale : normalized) {
            Sale previous = acceptedById.putIfAbsent(
                    sale.eventId(), sale);
            if (previous != null) {
                if (!sameBusinessPayload(previous, sale)) {
                    throw new IllegalStateException(
                            "Conflicting eventId: " + sale.eventId());
                }
                duplicates.add(sale.source());
            }
        }

        // Stage 3: join with pinned catalog version.
        Map<GroupKey, MutableAggregate> working =
                new HashMap<>();
        for (Sale sale : acceptedById.values()) {
            Product product = products.get(sale.sku());
            if (product == null) {
                throw new IllegalStateException(
                        "Missing catalog SKU: " + sale.sku());
            }
            SourceRef dimSource = product.source();
            if (!"product-catalog".equals(dimSource.dataset())
                    || !CATALOG_SNAPSHOT.equals(
                            dimSource.snapshot())
                    || !product.sku().equals(sale.sku())) {
                throw new IllegalStateException(
                        "Catalog snapshot/key mismatch");
            }
            GroupKey key = new GroupKey(
                    sale.currency(), product.category());
            working.computeIfAbsent(
                    key, ignored -> new MutableAggregate()
            ).accept(sale, product);
        }

        // Stage 4: freeze both results and contributor edges.
        Map<GroupKey, OutputRow> rows = new HashMap<>();
        working.forEach((key, mutable) ->
                rows.put(key, mutable.freeze(key)));

        // Arithmetic invariant: in this example each event produces 1 contribution.
        long sumByGroup = rows.values().stream()
                .mapToLong(r -> r.stats().sumCents())
                .reduce(0L, Math::addExact);
        long sumByAcceptedEvents =
                acceptedById.values().stream()
                .mapToLong(Sale::amountCents)
                .reduce(0L, Math::addExact);
        long contributorsCount = rows.values().stream()
                .mapToLong(r -> r.contributions().size())
                .reduce(0L, Math::addExact);

        if (sumByGroup != sumByAcceptedEvents
                || contributorsCount != acceptedById.size()) {
            throw new AssertionError(
                    "Result and lineage mismatch");
        }

        return new Report(
                RUN_ID, LOGIC_VERSION, CATALOG_SNAPSHOT,
                physicalSource.size(), acceptedById.size(),
                rows, duplicates);
    }

    static SourceRef saleRef(
            String partition, long offset, String eventId
    ) {
        return new SourceRef(
                "sales-events", SALES_SNAPSHOT,
                partition, offset, eventId);
    }

    static SourceRef catalogRef(
            long position, String recordId
    ) {
        return new SourceRef(
                "product-catalog", CATALOG_SNAPSHOT,
                "catalog", position, recordId);
    }

    public static void main(String[] args) {
        Map<String, Product> catalog = Map.of(
                "P1", new Product(
                        catalogRef(0L, "DIM-P1"),
                        "P1", "PHONE"),
                "B1", new Product(
                        catalogRef(1L, "DIM-B1"),
                        "B1", "BOOK"),
                "L1", new Product(
                        catalogRef(2L, "DIM-L1"),
                        "L1", "LAPTOP"));

        List<RawSale> input = List.of(
                new RawSale(saleRef("P0", 10L, "E-01"),
                        "E-01", "SALE", "P1", "usd", 1200L),
                new RawSale(saleRef("P0", 11L, "E-02"),
                        "E-02", "SALE", "B1", "USD", 500L),
                new RawSale(saleRef("P1", 20L, "E-03"),
                        "E-03", "SALE", "P1", "USD", 300L),
                new RawSale(saleRef("P1", 21L, "E-04"),
                        "E-04", "SALE", "L1", "USD", 2500L),
                new RawSale(saleRef("P2", 30L, "E-05"),
                        "E-05", "CORRECTION", "P1",
                        "USD", -100L),
                new RawSale(saleRef("P2", 31L, "E-06"),
                        "E-06", "SALE", "B1", "USD", 200L),
                // Redelivery with same payload, different source position.
                new RawSale(saleRef("P1", 22L, "E-03"),
                        "E-03", "SALE", "P1", "USD", 300L)
        );

        List<RawSale> before = List.copyOf(input);
        Report report = build(input, catalog);

        GroupKey phoneKey = new GroupKey("USD", "PHONE");
        OutputRow phone = report.rows().get(phoneKey);
        long globalTotal = report.rows().values().stream()
                .mapToLong(r -> r.stats().sumCents())
                .reduce(0L, Math::addExact);
        if (!input.equals(before)
                || report.physicalOccurrences() != 7
                || report.uniqueBusinessEvents() != 6
                || report.dedupSkippedOccurrences().size() != 1
                || phone.stats().count() != 3L
                || phone.stats().sumCents() != 1400L
                || globalTotal != 4600L) {
            throw new AssertionError("Unexpected report/lineage");
        }

        System.out.println("status=STAGING");
        System.out.println("physicalOccurrences="
                + report.physicalOccurrences());
        System.out.println("uniqueBusinessEvents="
                + report.uniqueBusinessEvents());
        System.out.println("dedupSkipped="
                + report.dedupSkippedOccurrences().size());
        System.out.println("totalCents=" + globalTotal);

        Comparator<GroupKey> order =
                Comparator.comparing(GroupKey::currency)
                        .thenComparing(GroupKey::category);
        Map<GroupKey, OutputRow> sorted = new TreeMap<>(order);
        sorted.putAll(report.rows());

        sorted.forEach((key, row) ->
                System.out.println(
                        key.currency() + "/" + key.category()
                        + " count=" + row.stats().count()
                        + " sumCents=" + row.stats().sumCents()
                        + " contributors="
                        + row.contributions().stream()
                        .map(Contribution::eventId)
                        .toList()));

        // Backward query: result USD/PHONE <- E-03 source + catalog.
        Contribution e3 = phone.contributions().stream()
                .filter(c -> "E-03".equals(c.eventId()))
                .findFirst().orElseThrow();
        System.out.println("trace E-03: "
                + e3.saleSource().path() + " -> "
                + e3.catalogSource().path()
                + " -> USD/PHONE");

        System.out.println("dedup occurrence: "
                + report.dedupSkippedOccurrences().get(0).path());

        // Missing required reference blocks result creation.
        Map<String, Product> brokenCatalog =
                new HashMap<>(catalog);
        brokenCatalog.remove("P1");
        try {
            build(input, brokenCatalog);
            throw new AssertionError(
                    "Missing catalog must fail");
        } catch (IllegalStateException expected) {
            if (!expected.getMessage()
                    .startsWith("Missing catalog SKU")) {
                throw expected;
            }
            System.out.println("missingDimensionBlocked=true");
        }
    }
}
```

Expected output:

```text
status=STAGING
physicalOccurrences=7
uniqueBusinessEvents=6
dedupSkipped=1
totalCents=4600
USD/BOOK count=2 sumCents=700 contributors=[E-02, E-06]
USD/LAPTOP count=1 sumCents=2500 contributors=[E-04]
USD/PHONE count=3 sumCents=1400 contributors=[E-01, E-03, E-05]
trace E-03: sales-events/S42/P1:20 -> product-catalog/C7/catalog:0 -> USD/PHONE
dedup occurrence: sales-events/S42/P1:22
missingDimensionBlocked=true
```

### 12.1. Explaining Two Key Output Lines

```text
trace E-03: sales-events/S42/P1:20
        -> product-catalog/C7/catalog:0
        -> USD/PHONE
```

This is a **backward lineage** query. We know E-03 originated at P1:20 and belongs to PHONE by joining record P1 from catalog C7. No need to search a "normalized event" log with uncertain retention.

```text
dedup occurrence: sales-events/S42/P1:22
```

This traces a **physical redelivery**. It stays in a separate decision list; no second contributor edge exists for E-03, so `SUM` does not rise from 1400 to 1700.

### 12.2. Why Create a `Contribution` Per Event?

When an `OutputRow` holds `List<Contribution>`, you can:

- Reconcile `COUNT` against contributions under the **one event, one effect per group** model.
- Recompute `SUM(amountCents)` across edges and compare with `Stats.sumCents`.
- Find which event had a negative amount, which reference determined the category, and which source position needs inspection.
- See that the same reference record can be used by many events without multiplying counts.

The trade-off is that edge count grows with event volume. At scale, do not hold all edges in a single worker's heap; stream them in chunks to a **durable lineage store**, or use manifests plus on-demand reconstruction when the contract permits.

### 12.3. Code Limitations

1. All data resides in RAM; there is no Kafka, database commit, checkpoint, watermark, fencing, or publication pointer.
2. `Report` is in `STAGING` state, not FINAL. The code only proves internal invariants within a small run.
3. Dedup state lives only inside `build`; restarts could encounter events again. Production requires a durable ledger/state and commit protocol.
4. Source refs `(dataset,snapshot,partition,position)` must be accurately supplied by the connector; the code does not verify external file/broker contents.
5. `eventId` is assumed stable and identical IDs with identical canonical payloads are treated as equivalent. Corrections are new events with separate IDs; the example does not verify links back to original orders.
6. Is the `P1/B1/L1` lookup join **one-to-many? No:** the demo intentionally uses **one SKU -> one catalog record** because the category contract requires a unique match. Fan-out joins require extending contribution identity.
7. `Map.copyOf` is a shallow copy; it is safe here because keys and values are records containing immutable components.
8. Normalized `String` instances live in RAM; real data may need canonicalization policies, dictionary IDs, privacy/PII handling, and memory bounds.
9. All amounts are USD cents in `long` range; `Math.addExact` checks overflow yet does not cover cases needing `BigInteger`/decimal at larger scales.
10. `Set/Map` and `ArrayList` are not shared across threads in the demo; parallelizing requires thread-safe ownership/collectors/merges.
11. There is no schema evolution or effective-time temporal join; the catalog is pinned to C7 as an example.
12. When a reference is missing, the code blocks the entire run; other products may use QUARANTINE/PROVISIONAL when governed by an explicit policy.
13. Tracing specific records depends on **retaining input bytes/immutable sources** long enough; a list of `SourceRef` entries cannot reconstruct deleted sources.
14. No benchmarks or compiler checks were executed in STEP 4; code execution tests and Content QA are reserved for subsequent verification steps.

## 13. Lineage in Batch Processing

A finite batch usually has a **pre-pinnable source scope**: file list, checksums, partitions, or database snapshot. This enables designing lineage per **work unit**.

```text
Run R42 / source snapshot S42
  F00.parquet -> unit U00 -> stage result S00 + lineage L00
  F01.parquet -> unit U01 -> stage result S01 + lineage L01
  F02.parquet -> unit U02 -> stage result S02 + lineage L02

fan-in:
  verify U00,U01,U02 committed exactly once
  verify result checksums and lineage checksums
  merge contributions by business key
  validate count/sum and lineage coverage
  publish immutable version
```

### 13.1. Source Manifests and Source Boundaries

A source manifest can hold:

```text
sourceSnapshot = S42
sourceUnits = {
  F00: objectVersion=v8, checksum=..., rows=120000
  F01: objectVersion=v3, checksum=..., rows=90000
  F02: objectVersion=v5, checksum=..., rows=110000
}

requiredUnits = {F00,F01,F02}
```

Thus, on rerun, the system knows **which exact files** must be read and can detect drift. However, row counts/checksums only prove unit-level scope/consistency; they do not prove each record passed filters, joins, and aggregations accurately. You still need decision/contribution evidence or eligible deterministic replay.

### 13.2. Retrying After a Unit Already Wrote Results

Suppose F01 wrote partial results and lineage, then crashed before ACK. The coordinator may run F01 a second time:

```text
F01 attempt A -> result S01-A, lineage L01-A
F01 attempt B -> result S01-B, lineage L01-B

acceptedUnitAttempt[F01] = B
```

Fan-in must use **only the pair S01-B + L01-B**; never sum A+B and never take results from A paired with lineage from B. Even if attempts sharing the same source snapshot, logic version, and deterministic processing produce equivalent artifacts, you still need a **commit marker/attempt identity** to pick one winner and clean up unaccepted artifacts.

### 13.3. Does Backfill Erase Old Lineage?

A backfill can create `run-43` from the same source using logic-v6 instead of logic-v5. Retain:

```text
run-42 / logic-v5 / result revision 1
run-43 / logic-v6 / result revision 2
active pointer -> run-43
```

Do not silently overwrite run-42's edges with new edges. If historical audits ask "how was the report displayed at time X produced?", you must be able to trace the **old run and revision** or know where retention expired evidence.

## 14. Lineage in Streaming: Event Time, Watermarks, and State

Streaming lacks a fixed, pre-pinned finite input set like batch. With windowed aggregation, outputs can evolve across early/late events, checkpoints, and revisions.

Example window `W=[10:00,10:05)`:

```text
revision 1 EARLY:
  contributors = {E1,E2}
  count=2, sum=300

revision 2 ON_TIME:
  contributors = {E1,E2,E3}
  count=3, sum=450

revision 3 FINAL:
  contributors = {E1,E2,E3,E4}
  count=4, sum=500
```

**These are three revisions of the same result window**, not three separate transaction sets to sum together. Lineage for revision 3 can be stored as:

- **Full snapshot:** store all contributors of revision 3.
- **Incremental changelog:** record that revision 3 **added E4** relative to revision 2, plus a pointer to the base revision.

With incremental lineage, replay/compact across versions to reconstruct the exact contributor set. Never delete a base revision while consumers or audits still pin to it.

### 14.1. Event Time vs. Processing Time

An event has:

```text
eventTime      = 10:03:57
ingestedAt     = 10:07:14
window         = [10:00,10:05)
sourcePosition = topic sales, partition 3, offset 904
```

To explain why an event updated an already-published ON_TIME window, lineage needs `eventTime` and the window assignment policy, along with allowed lateness/watermark trigger versions. Storing only `ingestedAt` cannot explain window membership accurately.

### 14.2. Late Data and Retraction

If a late event is allowed to trigger a correction:

```text
Output W revision 4:
  replaces revision 3
  reason=ACCEPTED_LATE_EVENT
  addedContributor=E5
  removedContributor=NONE
```

If a correction retracts E2, the lineage changelog can record `removedContributor=E2` and `addedContributor=E6`. Maintain explicit **inter-revision links** so E2 is never reported as still active in the new version.

### 14.3. Watermarks Alone Do Not Prove Completeness

A watermark advancing past a window's end may trigger runtime emission, yet declaring FINAL still requires defining **partition idleness, allowed lateness, source progress, known missing partitions, and correction policy**. If a partition is mistakenly marked idle, a window may finalize early even though valid unseen inputs remain.

Lineage recording only processed contributors cannot detect source records that **never arrived**. Completeness must therefore be reconciled against source offsets/manifests and quality gates, not solely by inspecting the current contributor list.

### 14.4. State TTL and Retention

For exact dedup/window lineage, state can grow proportionally to:

```text
numberOfGroups × numberOfOpenWindows
    × contributionsPerGroupWindow
```

One event may belong to multiple sliding windows, creating multiple valid edges. Evicting state earlier than allowed lateness or required replay/backfill horizons risks losing provenance and corrupting business aggregates. Retaining all events forever in heap makes the pipeline inoperable. Define TTLs, external lineage stores, snapshot compaction, watermark policies, and retention according to business requirements.

## 15. Distributed Processing: Lineage Across Shuffles, Reducers, and Speculative Attempts

In a pipeline with multiple mappers and reducers:

```mermaid
flowchart LR
    A[Source P0 / S42] --> M0[Mapper attempt A]
    B[Source P1 / S42] --> M1[Mapper attempt B]
    M0 --> U[Shuffle by key]
    M1 --> U
    U --> R[Reducer USD/PHONE]
    R --> O[Partial output + contributor lineage]
    O --> C{Accepted commit + version check}
    C --> P[Published output revision]
```

### 15.1. Do Not Treat Every Network Shuffle Message as a Single Contributor

A mapper may pre-combine 1,000 events into one partial:

```text
partialStats=(count=1000,sum=420000)
partialLineage=reference to exact event IDs or immutable range+proof
```

A shuffle message does **not** represent one event. If the reducer keeps only partial stats, discards contributor identities, and source data is no longer replayable, it cannot answer which records formed the output. When exact lineage is required, partials must carry pointers to lineage artifacts or enough identity/provenance to reconstruct them.

### 15.2. Speculative Execution and Fencing

Two attempts of the same map unit may finish simultaneously to reduce tail latency:

```text
M0 attempt 7 -> partial sum 900, lineage artifact L7
M0 attempt 8 -> partial sum 900, lineage artifact L8
```

Only one accepted attempt is used in final fan-in, unless the protocol provides deduplication proving equivalence. If both partials are summed, business `SUM` is wrong; if only one sum is added yet both L7 and L8 enter lineage, contributor counts are wrong. Enforce **synchronized commit/fencing across both data outputs and lineage**.

### 15.3. Reference Broadcasts and Version Drift

A join with a small product table may broadcast the catalog to 20 workers. If 19 workers use C7 while one uses C8, results can mix categories even though every worker "succeeded". Lineage must detect **referenceVersion mismatch**, rather than merely reporting "used product-catalog".

Example quality gate:

```text
expectedCatalogVersion = C7
usedVersions = {C7,C8}
=> REJECT run; do not publish FINAL
```

### 15.4. Hot Keys Exploding Lineage

If 80% of events hit `USD/PHONE`, one reducer could receive tens of millions of contributors. Never keep an unbounded `ArrayList<Contribution>` inside the reducer just to "preserve lineage". Instead:

- Stream append-only lineage edges by segment/chunk;
- Store external object references or compact indexes;
- Partition lineage by output key + segment number;
- Generate manifests/checksums per segment;
- Promote pointers only after both segments and data results commit;
- Bound in-memory bytes and in-flight network buffers.

These are **storage/flow optimizations**, not excuses to drop required provenance.

## 16. Forward Impact Analysis: From a Source Change to Affected Outputs

Suppose catalog record `P1` in snapshot C7 is discovered to have the wrong category. You need to find all affected results:

```text
catalog C7/P1
 -> joined sale events E-01,E-03,E-05
 -> daily-sales USD/PHONE run-42
 -> downstream report monthly-sales
 -> dashboard/partner export
```

### 16.1. Two Types of Impact

1. **Direct impact:** outputs that specifically used the affected record/reference.
2. **Potential impact:** outputs produced by a dataset/rule that might be affected, lacking exact dependencies to narrow down the subset.

With only dataset-level lineage, take a **conservative rebuild scope** such as all runs using C7, rather than claiming only one output key is affected. With record-level reference edges, you can narrow down to the specific groups/partitions involved.

### 16.2. Impact of Schema Changes

Suppose the source renames `amountCents` to `amountMinorUnit`:

```text
sales.amountCents
  -> normalize and validate schema-v2
  -> aggregate.totalCents
  -> result.totalCents
  -> API response
```

Column-level lineage lists all stages and consumers needing updates. Record-level lineage becomes necessary when schema migration corrupts **a subset of records** and you want to trace each affected output.

### 16.3. Impact Does Not Automatically Mean Value Change

An event may sit in the input set of a `MAX` operation without being the current maximum. Slightly changing that event may leave the output unchanged. A `dependsOn` lineage edge typically expresses **potential dependency or calculation participation**, not counterfactual proof that removing the event alters the result.

Determining the exact numeric impact of a change requires recomputing per the operator/rule or using appropriate incremental maintenance. For `AVG`, `COUNT(DISTINCT)`, top-k, and threshold filters, impact depends on the state of other events as well.

### 16.4. Versioned Historical Corrections

Correction workflow:

```text
Detect defect in source/reference/rule
 -> find affected output versions (forward lineage)
 -> pin corrected input/reference snapshot
 -> rerun/recompute affected scope
 -> reconcile contributors and aggregate
 -> create new result revision
 -> publish atomically
 -> preserve link to superseded revision
```

Never edit a published FINAL version in place and erase old trails. Systems may support legal redaction and policy-driven retention, yet must explicitly govern what historical evidence remains stored.

## 17. Quality Gates: Lineage Must Verify, Not Just Draw Graphs

Lineage systems easily fall into "drawing pretty diagrams" without providing evidence for reconciliation. Quality gates over results and lineage must verify **completeness, correct scope, matching units, and valid commits**.

### 17.1. Reconciling Source Scope

Suppose a run expects partitions `P0,P1,P2`:

```text
expectedPartitions = {P0,P1,P2}
receivedPartitions = {P0,P1}
lineageRecords = 100% of records seen in P0,P1
```

Lineage may cover **100% of received records** while the run is still **missing P2**. Thus:

```text
completePublishedInputScope
  = requiredUnitsCovered
  AND acceptedAttemptsValidated
  AND sourceProgressCommitted
  AND schema/referenceVersionsConsistent
```

Never take `lineageCoverage=100%` across two partitions as proof that all three partitions were processed. Coverage must state an explicit **denominator**, scope, and calculation method.

### 17.2. Reconciliation Equalities Under the One-Effect-Per-Event Model

In the Section 12 example:

```text
PhysicalOccurrences = 7
AcceptedLogicalEvents = 6
DedupSkippedOccurrences = 1

AcceptedLogicalEvents
  = SUM(output.eventCount)
  = COUNT(output_contributor_edges)
  = 6

SUM(acceptedEvent.amountCents)
  = SUM(output.sumCents)
  = SUM(contribution.amountCents)
  = 4600
```

These equalities hold only when confirmed that:

1. Every logical event belongs to **one** output group/revision;
2. Joins do not fan out;
3. All accepted events reached the output;
4. No special corrections/retractions exist outside deltas included in the set;
5. Currencies/units and scopes are cleanly separated;
6. No arithmetic overflow or lost partials occurred;
7. Contributor edges are **EXACT**, not sampled.

With sliding windows or one-to-many joins, one event may contribute to multiple output rows; replace the invariant with reconciliation keyed by **contribution identity** and membership rules instead of forcing `COUNT(edges) == COUNT(unique events)` globally.

### 17.3. Checks Linking Lineage and Output

| Check | Question |
|---|---|
| Source snapshot valid | Do source refs still point to the exact declared content version? |
| Schema/logic version | Did any unit run a different rule? |
| Reference consistency | Did all joins use the approved catalog/FX version? |
| Dedup identity | Did any logical event take effect twice in the same projection? |
| Join cardinality | Did match counts obey the specified 1:1 or 1:N rule? |
| Contributor completeness | Does every accepted business effect have an edge or reconstruction pointer? |
| Aggregate reconciliation | Do `SUM/COUNT` from edges match outputs? |
| Quarantine completeness | Were invalid records durably stored before ACK? |
| Window validity | Do events belong to the right windows under event-time policy? |
| Revision link | Does the new revision supersede the old one with a valid correction reason? |
| Accepted attempt | Did stats and lineage come from the same committed attempt? |
| Publication | Does the active pointer reference only VALIDATED outputs and lineage? |

### 17.4. Lineage Coverage Must Be Defined

Useful indicators include:

```text
acceptedLogicalEvents
eventsWithExactContributorEdges
contributorCoverageRatio
expectedWorkUnits
committedWorkUnits
lineageArtifactBytes
sourceRefsResolvableCount
sourceRefsExpiredCount
stagingUncommittedEdges
```

For example, `eventsWithExactContributorEdges / acceptedLogicalEvents` measures coverage within a defined scope; however, if one event creates multiple contributions, specify whether coverage is per event or per contribution. Label `recordLineageMode=EXACT|MANIFEST|SAMPLED|UNKNOWN` so consumers understand evidence limits.

## 18. Lineage and Privacy: Traceability Does Not Mean Unrestricted Payload Access

A lineage graph can reveal:

- Customer/order IDs;
- File paths or topics holding sensitive data;
- Internal source names, endpoints, partner organizations;
- Cash flows, correction statuses, transaction timestamps;
- Links between records not permitted to be combined;
- An individual's presence inside a small group.

Therefore, lineage **is also data requiring governance**.

### 18.1. Layered Access Contracts

| Reader | May Be Granted | Not Granted By Default |
|---|---|---|
| Business consumer | Published results, versions, aggregates, quality status | Raw event IDs/PII |
| Data quality operator | Pseudonymized scope/record IDs, rule failures, quality metadata | Full payloads, secrets |
| Data engineer | Version metadata, source locations, code/rule versions | Unrestricted personal data |
| Audit/compliance role | Durable provenance for authorized purposes | Ability to alter committed records |
| Infrastructure operator | Run/attempt/trace metrics | Raw financial data unless required |

Backward/forward queries may require **row-level/field-level access control**; do not protect `output_rows` while leaving `output_contributors` wide open. In multi-tenant systems, tenant/scope must be part of authorization and sometimes identity/index keys.

### 18.2. Limits of Hashing/Pseudonymization

Replacing `customerId` with a hash reduces direct visibility of identities, yet **hashing does not automatically anonymize data**: on small ID domains or linkable datasets, parties can reverse-lookup or correlate records. When pseudonymization is required, use appropriate techniques such as keyed HMAC/tokenization, key management, access control, and compliant retention.

Never use raw personal identifiers as **metric labels** due to cardinality and leakage. Lineage stores may need granular identities for investigations, yet access must be authorized and queries audited.

### 18.3. Source and Lineage Retention Must Align with Verifiability

If a lineage edge points to a deleted file, it still tells you *which filename/ID was used*, yet cannot prove record contents without retained artifacts, digests, proofs, or authorized archives. Conversely, when personal data deletion is legally mandated, never retain full payload copies indefinitely "for lineage".

Govern:

- Retention of immutable sources/CDC logs;
- Retention of lineage edges/manifests;
- Retention of published output revisions;
- Legal hold/retention exemption workflows when lawful and approved;
- Consistent purge, redaction, or pseudonymization policies;
- Clear disclosure of **what traceability remains available** once sources/artifacts expire.

### 18.4. Lineage Also Needs Integrity and Auditing

If users can directly edit `output_contributors.amount_cents` after results are published, all traceability reports lose credibility. Restrict mutations, create new revisions for corrections, enforce access control, maintain backups, and audit changes. Some systems use append-only storage, checksums/signatures, or WORM retention where required; the choice depends on compliance, threat model, and cost.

## 19. Lineage Storage Costs and Reduction Strategies

Suppose:

```text
N = 10,000,000 accepted events/day
W = number of sliding windows an event participates in
J = average number of matches per join
```

The number of contribution edges is roughly:

```text
O(N × W × J)
```

This is an **order-of-magnitude estimate**, not an exact formula for every pipeline. If outputs are aggregates not needing exact edges, costs can be lower; if multiple revisions each store full contributor sets, costs scale with revision count as well.

### 19.1. Do Not Keep Entire ID Lists in Heap

A `Map<GroupKey,List<Contribution>>` is convenient for demos yet fails when a hot key receives millions of events. Better design approaches:

1. Stream contributor edges to append-only storage by segment.
2. Keep a small `Map<GroupKey,PartialStats>` in RAM where feasible.
3. Record commits/checksums per segment and accepted-attempt ID.
4. Perform fan-in via manifest references without loading all payloads at once.
5. Enforce bounded queues/byte budgets, backpressure, and spill-to-disk when needed.
6. Partition forward/backward indexes according to query patterns.
7. Compact/consolidate lineage changelogs under retention/window policies.

### 19.2. Sampled and Approximate Lineage Must Be Labeled

An observability pipeline might store 1% lineage to inspect typical paths. In that case, asking "did E-03 contribute?" must return **UNKNOWN when no edge is found**, never **NO**. Never use sampled edges to prove exact `COUNT/SUM` or to exclude transactions.

### 19.3. Never Trade Correctness for Cost Savings

Risky choices to avoid:

- Using a Bloom filter (with false positives) as the sole gate to skip financial events;
- Shortening dedup TTL below the replay horizon;
- Evicting window lineage before allowed lateness expires;
- Writing lineage edges best-effort while reporting 100% coverage;
- Keeping only the active snapshot while deleting prior ones consumers still pin;
- Switching exact lineage to sampled without updating metadata.

If budgets are tight, **narrow exact lineage scope by contract** or rely on deterministic reconstruction from immutable sources. Never claim stronger traceability than your actual evidence supports.

## 20. Logging, Metrics, and Tracing for the Lineage System Itself

Lineage is **evidential data**, yet the lineage collection system also needs operational observability:

| Metric/Log | Purpose | Cannot Replace |
|---|---|---|
| `lineage_edges_written_total` | Trend of edges attempted/written by definition | Which exact edges committed |
| `lineage_artifact_bytes` | Storage/output footprint | Contributor identities |
| `lineage_commit_failures_total` | Lineage persistence failures | Proof that business results are right |
| `lineage_coverage_ratio` | Track coverage within scope | Proving missing events never reached source |
| `lineage_lookup_latency_seconds` | Backward/forward query speed | Lineage content |
| `source_ref_unresolved_total` | Detect expired/mismatched refs | Recovering source payloads |
| `lineage_gc_backlog` | Uncollected old data | Correctness of active revisions |
| `runId,unitId,attemptId` in logs | Investigate errors/retries | Accepted-commit markers |
| `traceId` across stages | Performance monitoring | Exact provenance |

A failing metrics exporter must never alter business results; however, if **lineage is mandatory for commit** and the lineage sink fails, policy may require **BLOCKING** FINAL publication. That stems from business consistency boundaries, not from a metrics exporter error.

### 20.1. Metric Label Cardinality

Labels like `stage=normalize|join|aggregate`, `outcome=success|fail`, and `reason=...` have bounded cardinality. Never put `eventId`, raw `sourcePosition`, or customer IDs into metric labels; store granular identities in a durable, access-controlled lineage/audit store.

### 20.2. Distinguish Edge-Write Failures from Transform Errors

An event normalized cleanly, yet writing to the lineage store fails with HTTP 503: there is no reason to label that event "invalid business data". That is an **infrastructure error**. If lineage is mandatory, hold source progress uncommitted or route to retry/outbox; do not quarantine the record as though its currency were wrong.

## 21. Testing Lineage with Invariants, Backward Queries, and Fault Injection

Reliable lineage must be tested across **graph + data + commit** together. Simply asserting `COUNT(edges) > 0` is insufficient: edges might belong to the wrong version or an unaccepted task attempt.

### 21.1. Build a Small Ground Truth Covering Key Cases

Start with the example:

```text
Source S42:
  E-01 P0:10 +1200 SKU P1
  E-02 P0:11 +500  SKU B1
  E-03 P1:20 +300  SKU P1
  E-04 P1:21 +2500 SKU L1
  E-05 P2:30 -100  SKU P1
  E-06 P2:31 +200  SKU B1
  E-03 P1:22 +300  SKU P1 (redelivery)

Catalog C7:
  P1 -> PHONE, B1 -> BOOK, L1 -> LAPTOP
```

Then assert:

- E-03 has **one** effective contributor edge and one deduplicated occurrence.
- PHONE has exactly `{E-01,E-03,E-05}` totaling 1400.
- BOOK has `{E-02,E-06}` totaling 700.
- LAPTOP has `{E-04}` totaling 2500.
- Outputs depend solely on **catalog C7**, never mixing C8.
- All edges point to snapshot S42 and resolvable `SourceRef` instances.
- Source input lists remain unmutated.
- Adding a valid E-07 produces a new contribution/revision per contract.

### 21.2. Bidirectional Traceability Tests

**Backward query:**

```text
OUTPUT USD/PHONE/run-42/revision-1
  -> E-01 / S42/P0:10 / C7/P1
  -> E-03 / S42/P1:20 / C7/P1
  -> E-05 / S42/P2:30 / C7/P1
```

**Forward query:**

```text
SOURCE E-03/S42/P1:20
  -> output USD/PHONE/run-42/revision-1
```

If you add a sliding window or monthly report, one source event may trace forward to **multiple outputs**; tests should allow fan-out when valid under the contract.

### 21.3. Invariant and Uniqueness Tests

Create two occurrences with identical `eventId`/canonical payload at different offsets. Expect **one accepted contribution** and one `DEDUP_SKIPPED` audit. Create two occurrences with identical ID yet differing amounts: expect **STOP/conflict** or handling per the revision model, never silently picking the first.

Verify that unique constraints or ledgers `(projectionId,eventId)` hold across restarts; an in-memory `HashMap` in a demo does not prove production exactly-once behavior.

### 21.4. Testing Source/Checkpoint/Commit Boundaries

| Fault Injection Point | Expected Lineage/Result Behavior |
|---|---|
| Crash before reading source | No new accepted contributions |
| Crash after normalize, before dedup | Retry can rerun; only one effect after commit |
| Duplicate source delivery | Physical audit may increment; business contribution does not double |
| Missing reference lookup | STOP/QUARANTINE per policy; never invent group UNKNOWN |
| Schema drift | Never link source to output under wrong rule |
| Abnormal join fan-out | Block or record exact match count per contract |
| Task wrote result, lineage not yet written | Not FINAL if lineage is a mandatory gate |
| Lineage written, result rolled back | Uncommitted edges never appear as active lineage |
| Task committed, ACK lost | Replay detects accepted attempt/ledger, adds no duplicate effect |
| Two speculative attempts | Only one result+lineage pair selected |
| Mapper used catalog C7, reducer got C8 | Reject version mismatch |
| Premature FINAL watermark | Scope flagging/detection and correction policy exist |
| Correction after FINAL | New revision/supersedes edge; never silently mutate history |
| Publication pointer committed, notification lost | Active version stays correct; notification retries idempotently |
| Source object overwritten | Digest/version check catches drift; never reconstruct from altered bytes |
| Source past retention | Report unresolved lineage or use authorized retained proofs |
| Worker loses metrics exporter | Committed outputs/lineage remain unaffected |
| Quarantine sink fails | Do not ACK record as processed |
| User authorized only for aggregates | Never leak unauthorized raw source IDs |

### 21.5. Property-Based Testing Beyond Examples

Properties to verify with controlled random data generation:

1. **Permutation invariance:** when aggregation is order-independent, permuting inputs does not change `SUM/COUNT` or the *set of contributor IDs* (display order may differ).
2. **Duplicate invariance:** adding redeliveries with identical payload/ID leaves business outputs unchanged.
3. **Partition invariance:** splitting the same inputs into multiple work units and merging accepted results per protocol produces identical outputs.
4. **Reference consistency:** changing catalog snapshot alters outputs only via a new run/revision; never silently mutates an accepted run.
5. **Window membership:** events are assigned to every window defined by policy.
6. **Exact lineage reconciliation:** sum of contributions equals aggregates within the scope permitted by the one-effect-per-event model.
7. **Forward-backward reciprocity:** edge `A→B` is discoverable via both upstream queries from B and downstream queries from A.
8. **Commit visibility:** staging/unaccepted attempt edges never surface in active lineage queries.

When encountering `long` overflow, property checks against an oracle must handle exceptions or use `BigInteger` as the oracle; never treat negative wrap-around as valid.

## 22. An Operational Lineage Implementation Process

**Step 1 — Pin the lineage questions.** Does the system only need "which datasets affect this dashboard?" or must it prove every individual sale event behind an output row? Choose dataset/column/record/cell scope based on usage goals and realistic retention.

**Step 2 — Define identities.** Choose immutable sources and versions, source positions, `eventId`, group/window keys, `runId`/`logicVersion`/`referenceVersion`, `attemptId`, and output revisions. Clarify whether event IDs are tenant/source-unique or globally unique.

**Step 3 — Attach metadata at ingestion.** Capture source envelopes before normalization. For parse failures lacking an event ID, use physical source identity for quarantine and lookup.

**Step 4 — Specify semantics per transform.** For `filter`, record decisions; for `dedup`, separate accepted and skipped; for joins, record match identity/reference version; for aggregates, record contributors or reconstruction pointers.

**Step 5 — Choose storage.** Exact edges, compressed indexes, manifests, external stores, or on-demand replay. Estimate capacity as contributors × window memberships × join fan-out, plus indexes and retention.

**Step 6 — Bind lineage to the commit protocol.** Results and lineage must belong to the same accepted work unit/snapshot. Across separate stores, use an outbox, manifest, or recoverable commit marker rather than two independent best-effort writes.

**Step 7 — Build backward/forward queries.** Trace output → sources and source → affected outputs; verify pagination, authorization, query latency, and `SourceRef` resolvability.

**Step 8 — Build quality gates.** Check expected units, completeness, schema/version consistency, cardinality, `COUNT/SUM` reconciliation, source digests, and `lineageCoverage`.

**Step 9 — Fault injection and backfills.** Test retries, crashes after commit before ACK, reference drift, late events, duplicate ID conflicts, and concurrent publication; preserve traceability to old revisions where policy demands.

**Step 10 — Observe and operate.** Track metrics for lineage write/lookup latency, coverage, storage bytes, unresolved refs, failures/retries, GC backlogs, and per-group costs; clarify data ownership and retention policies.

### 22.1. Setting Clear Responsibility Boundaries

| Component | Responsibility |
|---|---|
| Source connector | Attach stable source ref/version/offset; never guess retroactively |
| Parser/validator | Transform per schema/rule version; record failure decisions |
| Dedup stage | Determine logical identity, reason, and accepted state |
| Join stage | Link source facts to reference versions and match identities |
| Aggregator | Maintain contribution semantics and produce exact `SUM/COUNT` |
| Lineage writer | Durably store edges/manifests with indexes and coverage |
| Coordinator/commit layer | Select accepted attempts; manage atomic visibility |
| Publisher | Publish only VALIDATED result/lineage revisions together |
| Data quality service | Reconcile completeness, uniqueness, schemas, and totals |
| Governance/security | Access control, retention, query auditing, PII protection |

### 22.2. Three Questions You Must Answer Before Claiming "We Have Lineage"

1. **At what level?** Dataset/field/record/cell, and exact/sampled/on-demand?
2. **For which versions?** Source snapshots, code/config versions, output revisions, and accepted attempts?
3. **Is it committed and still resolvable?** Bound to active publications, retention, permissions, and resolvable sources?

If any of the three is missing, openly publish the actual lineage availability level instead of claiming every output traces back to individual records.

## 23. Common Mistakes

1. **Equating data lineage with debug logs/traces.** Logs can drop or repeat; traces measure execution paths rather than storing exact contributors.
2. **Storing only dataset names and claiming record-level traceability.** Dataset-level cannot tell which events survived filters/joins.
3. **Failing to pin source snapshots.** Overwritten files or mutating DB tables break replay reproducibility.
4. **Keeping only `readAt` without object version/offset.** Timestamps do not prove unchanged source contents.
5. **Confusing logical event IDs with physical offsets.** Redeliveries of the same event ID have distinct physical occurrences.
6. **Adding both occurrences of a redelivered event to the contributor list.** Doubles `SUM/COUNT`.
7. **Deduplicating all events by `orderId`.** Can silently drop valid corrections carrying new event IDs.
8. **Silently dropping conflicting payloads with the same ID.** Hides data corruption.
9. **Dropping `SourceRef` after `normalize` and trying to infer backward from aggregates.** Source origins may be unrecoverable.
10. **Writing lineage inside `peek` only.** Callbacks are neither guaranteed to run completely nor bound to durable commits.
11. **Writing lineage without linking output revisions.** Impossible to tell staging edges from published versions.
12. **Storing results and lineage from different attempts.** They may differ in source/logic/reference versions.
13. **Treating a completed task as committed output.** Tasks can finish while sink commits fail.
14. **Merging both speculative attempts.** Multiplies partial sums and edge counts.
15. **Using `eventId` alone as contributor key on one-to-many joins.** Drops valid matches or miscounts.
16. **Reading category keys from the current catalog instead of the run-time catalog.** Historical lineage breaks when references change.
17. **Omitting match identity/temporal join conditions.** Cannot reproduce fan-out or as-of joins.
18. **Summing multiple currencies because `GroupKey` lacks currency.** Syntactically valid math that is semantically wrong.
19. **Summing all window revisions as new events.** Full-value updates get multiplied.
20. **Evicting state too early to save RAM.** Valid late events/replays lose provenance.
21. **Confusing physical row counts with business contributors.** Filtering, dedup, quarantine, and joins alter cardinality.
22. **Assuming 100% lineage coverage on seen partitions proves full source coverage.** Missing partitions may remain.
23. **Using sampled edges to prove exact sums.** Lacks complete evidence.
24. **Treating a hash of IDs as a queryable ID list.** Hashes cannot be inverted back to members.
25. **Treating a `dependsOn` edge as proof that changing the input must change the output.** Dependency does not always imply counterfactual sensitivity.
26. **Lacking a forward index.** Tracing forward from bad source records to outputs becomes prohibitively expensive.
27. **Putting an unbounded contributor list in one row or heap object.** Causes OOM or unmanageable queries.
28. **Ignoring storage retention alignment.** Lineage pointing to expired sources can no longer reconstruct records.
29. **Retaining PII/raw payloads indefinitely in lineage.** Legal and privacy exposure.
30. **Using `eventId` or `customerId` as metric labels.** Causes cardinality explosion and data leaks.
31. **Letting business readers query sensitive source refs.** Missing authorization on lineage queries.
32. **Allowing contributor edges to be edited after FINAL publication.** Destroys historical evidence.
33. **Assuming `Map.copyOf` is a deep copy.** Nested mutable objects can still be altered.
34. **Measuring throughput without checking `COUNT/SUM` and lineage edges.** Fast pipelines can still be wrong.
35. **Skipping tests for crashes after commit before ACK.** Replays can duplicate both results and provenance.
36. **Omitting `logicVersion`/normalization rules.** Replays on identical sources produce unexplained numeric differences.
37. **Assuming `watermark=FINAL` always means zero late data.** Depends on policy and source completeness.
38. **Enforcing exact lineage on every telemetry stream without cost analysis.** Bottlenecks pipelines instead of choosing appropriate scope.

## 24. Applied Exercises

**Exercise 1 — Classifying lineage levels.** Given report `daily-sales` sourced from `sales-events` and `product-catalog`, write a dataset-level lineage, a column-level lineage for `totalCents`, and a record-level lineage for `USD/PHONE`.

**Exercise 2 — Backward query.** From `USD/PHONE=1400` in the example, list the three accepted events, source positions, and catalog snapshot. Why is the E-03 copy at P1:22 excluded?

**Exercise 3 — Forward query.** If E-03 is found to have a wrong amount, which groups/revisions must be inspected? Extend this assuming E-03 also belongs to another sliding window.

**Exercise 4 — Physical vs. logical identity.** E-03 has two physical occurrences. Design `SourceRef` and `eventId` to support both complete auditing and accurate deduplication.

**Exercise 5 — Payload conflict.** Change the redelivered E-03 amount to +301 cents with the same `eventId`. Why must you not arbitrarily pick the first or last one? Propose a valid correction model.

**Exercise 6 — Normalize.** An input has `category=" Phone "`, while the reference has `category="PHONE"`. How do you attach normalization versions so replays produce identical keys?

**Exercise 7 — Column lineage.** Field `totalVnd` is calculated as `amountUsd` × exchange rate. Document all dependency fields, FX snapshot/version, rounding mode, and effective time.

**Exercise 8 — Filter decisions.** A heartbeat is skipped and a sale missing an amount is quarantined. Contrast lineage and audits for both; may either be treated as a 0-amount transaction?

**Exercise 9 — One-to-many join.** One sale matches two payment records. Design contribution identity `(saleId,paymentId)` and explain why `eventId` alone fails.

**Exercise 10 — Reference drift.** One worker uses catalog C7 while another uses C8. Which quality gates must block FINAL and what metadata detects the drift?

**Exercise 11 — SQL backward.** Write a query retrieving `event_id`, `sale_partition`, `sale_position`, and `catalog_snapshot` from `output_contributors` by `run_id/revision/currency/category`.

**Exercise 12 — SQL forward.** Write a query finding all output revisions depending on event E-03. If IDs are unique only per tenant, how must keys and queries change?

**Exercise 13 — Reconciliation.** For the six accepted events, compute contributor edge counts, per-group `COUNT/SUM`, and totals. State conditions where `SUM(groupCount)==uniqueEventCount` no longer holds.

**Exercise 14 — Java code.** Run `RecordLineageDemo` on Java 17. Verify `physicalOccurrences=7`, `uniqueBusinessEvents=6`, `dedupSkipped=1`, and `totalCents=4600`.

**Exercise 15 — Source integrity.** In the demo, change E-03's `SourceRef` snapshot to S41. How should the system react? Why is checking `eventId` alone insufficient?

**Exercise 16 — Missing reference.** Remove SKU P1 from the catalog and run the demo. Why must you not silently assign category UNKNOWN and publish FINAL when the contract requires full joins?

**Exercise 17 — Correction.** E-05=-100 is a delta correction. Write an `oldEffect/newEffect` replacement model and show how to link the new revision to the old one.

**Exercise 18 — Batch retry.** F01 attempts A and B both wrote partial results + lineage. Design an accepted-attempt manifest, checksums, and fencing so only one effect merges.

**Exercise 19 — Lineage granularity.** The system stores only file hashes and source ranges. Can you prove record E-03 contributed to `USD/PHONE`? If not, what more is needed?

**Exercise 20 — Exact vs. sampled.** Out of 10 million events, only 1% of edges are recorded. If an event has no edge, can you conclude "did not contribute"? What coverage metadata should be attached?

**Exercise 21 — Bitmaps.** When record IDs are dense integers from 0 to 1 million, compare storage costs of `HashSet<Long>` versus a bitmap; why do bitmaps fail for random UUIDs?

**Exercise 22 — Sliding windows.** One event belongs to three windows. When querying contributor counts across all windows, why can appearing three times be valid? How do you compute unique contributors across the full span?

**Exercise 23 — Watermarks.** A partition is falsely marked idle, finalizing the watermark before valid events arrive. Why does exact lineage of already-processed events fail to prove completeness?

**Exercise 24 — Incremental lineage.** Revision 1 has `{E1,E2}`, revision 2 adds E3, and revision 3 retracts E2. Design the changelog and show how to reconstruct revision 3's contributor set.

**Exercise 25 — Impact of catalog change.** Catalog C7/P1 changes category from PHONE to ACCESSORY. Use forward lineage to identify outputs needing rebuild; what must you do with only dataset-level lineage?

**Exercise 26 — Column dependency.** Which fields does `COUNT(DISTINCT customerId)` depend on? Why is storing only `SUM(amount)` insufficient for distinct counts or medians?

**Exercise 27 — Storage planning.** With 10 million events/day, each joining 4 sliding windows and 2 matches on average, estimate daily contribution edges under a per-match-per-window model and propose storage partitioning.

**Exercise 28 — Security.** A lineage edge contains `customerId` and transaction file paths. Differentiate permissions for business viewers, engineers, and auditors; propose pseudonymization and query auditing.

**Exercise 29 — Retention.** Results are kept 7 years, raw sources 90 days, and exact lineage edges 1 year. After 18 months, what can the system still prove? What policy changes are needed if audits require detailed replay after 5 years?

**Exercise 30 — Fault injection.** Simulate a failure after result commit before lineage commit, then after both commits before ACK. Design recovery so neither outputs lacking mandatory lineage nor duplicated contributor edges occur.

**Exercise 31 — Concurrent publication.** Two runs attempt to swap the active pointer simultaneously. Why is compare-and-swap/fencing needed? How must snapshots and lineage share identity?

**Exercise 32 — Capstone design.** Design a pipeline sourcing order + payment + product reference to compute daily revenue per currency/category; list required lineage edges, quality gates, retry semantics, window revisions, impact reports, and reconciliation tests.

### Hint for Exercise 2

```text
USD/PHONE=1400
  E-01 sales-events/S42/P0:10 +1200, catalog/C7/P1
  E-03 sales-events/S42/P1:20 +300,  catalog/C7/P1
  E-05 sales-events/S42/P2:30 -100,  catalog/C7/P1

P1:22 is a redelivered occurrence of E-03,
producing no second contribution.
```

### Hint for Exercise 24

```text
Revision 1 = {E1,E2}
Revision 2 = Revision 1 ∪ {E3} = {E1,E2,E3}
Revision 3 = Revision 2 \ {E2} = {E1,E3}
```

This updates the contributor set. Corresponding `SUM/COUNT` values must also apply E2's effect/retraction rather than updating the ID list while leaving old totals intact.

### Hint for Exercise 27

```text
10,000,000 events/day × 4 windows × 2 matches
  = 80,000,000 potential contribution edges/day
```

This is an estimate assuming every event yields two matches across four windows with one edge per match. Actual storage depends on filtering, dedup, compression, revisions, indexes, record sizes, and retention.

## 25. Key Takeaways

**Data lineage answers "which inputs and rules produced each result?"**, while audits, logs, traces, and metrics answer complementary questions about decisions, execution attempts, and operations. Effective traceability must clearly state **granularity** (dataset, field, record, cell), **evidence mode** (exact, manifest, sampled, or on-demand), and **versions** (source snapshots, logic/config/reference versions, accepted work-unit attempts, output revisions).

In **DATA_PROCESSING**, preserve `SourceRef`/event identity across normalize, filter, dedup, join, and aggregation; log discarded/quarantined occurrences separately, and link each accepted contribution to outputs by group/window key. For `SUM/COUNT`, reconcile contributors with outputs **within scopes where assumptions hold**; for fan-out joins, distincts, corrections, or sliding windows, use proper match/contribution identities and revision semantics. **Never** double-count replays, mix reference versions, treat sampled edges as exact, or rely on logs/`peek` as commit evidence.

In batch, ensure results and lineage belong to the **same accepted work-unit attempt**. In streaming, bind event-time/window/watermark/late policies and define how revisions are interpreted. In distributed setups, enforce manifests, fencing, source scopes, checkpoints, and atomic publication. Finally, manage RAM/storage, retention horizons, source resolvability, and privacy. **A trustworthy result is not merely numerically accurate—it can be traced back to the exact accepted inputs and transformations that produced the published version.**
