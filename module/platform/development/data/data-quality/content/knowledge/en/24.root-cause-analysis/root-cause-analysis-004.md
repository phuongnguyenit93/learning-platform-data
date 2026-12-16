# Tracing Data Lineage Across Pipeline Stages

## 1. From a Discrepancy Alert to the Question "Where Did It Go Wrong?"

A transaction dashboard displays a daily total order value of **290 synthetic currency units**, whereas the sum of declared values in the source data for the same scope is **380**. A reconciliation check rule detects a **−90** discrepancy.

The alert only reads:

```text
quality_gate: FAIL
rule: DAILY_TOTAL_RECONCILIATION
observed_total: 290
source_control_total: 380
difference: -90
```

This is merely a **symptom**. The source data might be wrong, messages might be duplicated upon arrival, numeric normalization might be faulty, a join might multiply rows, a reference lookup might use the wrong version, a partition might be missing, a filter might drop orders, or an aggregation might use the wrong units. You must know **which records passed through which stages, which data/code versions were used, how values changed, and what evidence exists** to identify the cause.

**Data lineage** is a model linking source datasets, intermediate results, transformations, references, and outputs to answer:

- **Upstream / backward trace:** Which inputs produced a value in a report?
- **Downstream / impact analysis:** Which tables, reports, and consumers are affected if a source, field, pipeline, or rule changes?
- **Transformation trace:** At which stage did a value change from 100 to 10?
- **Control trace:** Which rule blocked or allowed the data, and at what point/as-of time?
- **Reproducibility:** Can the exact input snapshot, code version, reference snapshot, and cutoff be re-executed?

In the **DATA_QUALITY** module, lineage is an investigative tool serving **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, not merely a diagram showing "table A flows into table B". A pipeline with valid schemas can still miscalculate amounts; an accuracy error downstream did not necessarily originate downstream; and having complete lineage **does not by itself prove** data is accurate.

### Learning Objectives

After this lesson, learners can:

1. Distinguish lineage by **dataset, column/field, record, and transformation**, alongside **control/decision lineage**.
2. Model lineage using **directed, versioned graphs with provenance**, including many-to-one merges and one-to-many fan-outs.
3. Trace a quality finding back to the **earliest stage where a discrepancy can be verified**, distinguishing *observation*, *hypothesis*, *verified cause*, and *downstream impact*.
4. Construct the illustrative graph of **19 nodes and 19 directed edges**, featuring **4 logical orders, 5 receipts**, an amount normalization defect, a customer absent from the reference fixture, and a source-originated quantity defect.
5. Use **PostgreSQL recursive CTEs** to find ancestors/descendants and reconcile counts/values across stages.
6. Use **Java 17** with `BigDecimal` to preserve provenance across multiple stages, compute ancestor sets, detect stage-specific divergences, and compute totals.
7. Design audits, safe replays/corrections, CDC/versioned snapshots, reference as-of handling, lineage coverage, privacy, and quality gates.
8. Practice an investigation runbook and answer exercises with solutions without concluding causation from correlation alone.

## 2. Lineage Is a Meaningful Relationship, Not Merely Arrows

### 2.1. Distinguishing Four Granularity Levels of Lineage

| Level | Example | Helps Answer | Limitation |
|---|---|---|---|
| **Dataset-level** | `raw_orders → stg_orders → order_facts → daily_sales` | Which table/stream depends on which? | Does not pinpoint the offending row or column. |
| **Field/column-level** | `raw.unit_price → normalized.amount = quantity × unit_price` | Which fields produce an output column? | With conditional filters/dedups/joins, expression lineage alone cannot explain which rows were selected. |
| **Record-level** | `E03 → S03 → N03 → A03 → DAY01` | Where did a specific record contribute? | Requires reliable IDs/versions and row mappings. |
| **Operation/control-level** | `transform=NORM-v2, rule=RECON-v1, reference=customer-snap-v1` | Which code, reference data, and rules shaped the result? | Knowing a version label does not prove deployed code matched the declared version. |

**Field lineage does not replace record lineage:** knowing `amount = qty × unit_price` does not tell you which order contributed to a dashboard. **Record lineage does not replace field lineage:** knowing E03 flowed into N03 does not explain why `amount` changed from 100 to 10.

### 2.2. DAG Graphs and Different Relationship Semantics

Typically, a normalized lineage graph contains:

```text
Node:
  source record / staged row / normalized row
  reference snapshot row / enriched row
  aggregate result / output materialization

Directed edge:
  source contribution  -> derived output
  reference lookup     -> enrichment
  row participation    -> aggregate
```

A node **can have multiple parents** (join/aggregate) and **one parent can produce multiple children** (fan-out). Edges should carry relationship types, such as:

| Edge type | Meaning | Example |
|---|---|---|
| `COPY` | Row/field passes to next stage, preserving semantics. | `E01→S01` |
| `TRANSFORM` | Value changes via calculation/normalization. | `S03→N03` |
| `ROW_DERIVATION` | New record derived from prior record. | `N03→A03` |
| `REFERENCE_LOOKUP` | Uses a reference table version for enrichment. | `R02→A03` |
| `AGGREGATE_CONTRIBUTION` | Row contributes partially to an aggregate result. | `A03→DAY01` |
| `FILTER_DECISION` | Input evaluated and potentially excluded; needs audit reason. | `S04→rejected-record-decision` |
| `QUALITY_DECISION` | Rule evaluates a node; not equivalent to data generation. | `N03→DQ-FINDING` |

Not every edge signifies direct **arithmetic contribution** to output: a reference lookup might only add a region attribute, a filter decision might drop an input, and a quality decision is an inspection outcome. When investigating a monetary total, understand edge semantics and transforms; blindly summing all ancestors **double-counts**.

### 2.3. A Lineage Graph Might Not Be a DAG If Metadata Is Corrupted

Staged batch execution lineage should be represented as a **versioned execution graph** with no causal cycles. In real systems, however, feedback loops, multi-day cyclic dependencies, snapshot references, or corrupted graph entries can occur. Never assume every graph is always a DAG and run unbounded recursive queries.

Safeguards:

1. Node IDs carry stage/instance versions and effective timestamps.
2. Edges point strictly **parent input → child output** within identical execution semantics.
3. Check for **missing nodes, self-edges, cycles, and unauthorized cross-tenant edges**.
4. Enforce cycle detection / depth limits during traversal and report graph-incomplete/corrupt—never declare "found all sources" if a query stopped at a depth limit.
5. For genuine feedback dataflows, model **execution versions** so each edge points from an earlier snapshot to a later output; never mix logical design graphs with execution-level lineage graphs.

### 2.4. Lineage and Provenance: "Where It Came From" Must Be Reproducible

A path `E03→S03→N03` is insufficient if E03 can be updated later or N03 rebuilt under different code. Attach:

```text
source_system + tenant + entity/order_id
source_event_id + source_event_version / CDC LSN
source partition/offset + raw object reference + payload digest
pipeline_run_id + stage_attempt_id + writer/checkpoint epoch
transform_id + build digest/config version
schema version + normalization policy version
reference dataset/snapshot + lookup as_of/cutoff
input/output snapshot IDs + row/field identity
event_time + processing/commit times + timezone
quality rule ID/version + input population/window
```

**Reproducibility** requires both exact data and exact logic. Tracing E03 backward today and querying the **current** customer reference might yield different results from when A03 ran yesterday. Use the **corresponding snapshot/as-of** and document if snapshots expired due to retention.

### 2.5. Upstream Trace and Downstream Trace

For output `DAY01`:

- **Backward:** walks back through `A01..A04`, `N01..N04`, `S01..S04`, `E01..E04`, and matched reference rows.
- **Forward from E03:** walks through `S03,N03,A03,DAY01`, supporting blast-radius analysis.
- **Forward from customer reference R01:** reaches multiple enrichments (`A01` and `A04`) and the aggregate; check whether it modified amounts or merely customer attributes.

Do not conclude **every ancestor is a cause**: an aggregate can depend on thousands of valid rows. Lineage bounds the **inspection scope**; proving a defect requires adding values, constraints, versions, logs, and counterexamples.

## 3. Mandatory Keys, Timestamps, and Evidence Types to Separate

### 3.1. Event ID, Business ID, Receipt ID, and Materialized Row ID

Example order:

```text
business order ID: O-1001
source logical event ID: E01
event version: v1
transport receipt IDs: receipt-01, receipt-05
staging row ID: S01
normalized row ID: N01
enriched row ID: A01
aggregate output ID: DAY01
```

Two receipts for the **same E01/v1 and payload** represent **one logical source event**. Never create two branches `receipt-01→S01` and `receipt-05→S01B` and double-count revenue when staging deduplicates by event identity. Conversely, **two distinct source events sharing a business order ID** might be a correction, duplicate source business key, or two revisions—apply the domain contract rather than blindly running `DISTINCT order_id`.

### 3.2. Event Time Differs from Ingestion/Processing Time

| Timestamp | Example | Usage |
|---|---|---|
| `source_event_time` | When the order occurred. | Business day, event-time windows. |
| `received_at` | When broker/ingestion received it. | Late delivery, source latency. |
| `normalized_at` | When normalization stage executed. | Pipeline processing latency. |
| `reference_valid_at` | Effective interval of price/customer in reference. | As-of joins and accuracy. |
| `materialized_at` | When aggregate committed. | Dashboard freshness. |
| `evaluated_at` | When quality rule executed. | DQ monitoring and finding timeline. |

Using `received_at` as revenue date instead of `source_event_time` puts a late event on the wrong day. Querying a reference table at `now()` to explain an old output can pick up a changed customer status and misdiagnose the cause.

### 3.3. Row Lineage and Field Lineage Must Bind to the Right Grain

An input `unit_price` on an order item differs from `unit_price` in a product catalog. When a rule compares totals:

```text
raw_order[O-1003].declared_total = 100
staging[S03].declared_total = 100
normalized[N03].amount = 10
aggregate[DAY01].amount = 290
```

To answer *why* amount became 10, you need:

- Raw/staging/normalized values tied to their **row identities**.
- Transformation and **config/code version**: e.g., `NORM-v2`.
- Control equation: `normalized.amount = staging.declared_total` when the rule is amount preservation.
- Commit evidence, checksums, and stage logs.

Knowing a report has E03 upstream is merely a **necessary condition**, not **causal proof**.

### 3.4. Distinguishing Four Conclusion Tiers

| Tier | Statement | Considered Verified Root Cause? |
|---|---|---|
| **Observation** | `DAY01` shows 290 while source control sum is 380. | Not yet. |
| **Localization** | Discrepancy −90 appears at transition `S03→N03`. | Identifies **origin point of discrepancy**, does not fully explain mechanism. |
| **Hypothesis** | Normalization code v2 mis-scales units on branch E03. | Needs code/config/runtime build review and independent reproduction. |
| **Verified cause** | Reproducing on same input/build yields 100→10, fixing yields 100, and downstream sums to 380 within checked scope. | Concludable within evidence scope after checking simultaneous factors. |

Seeing an amount turn 100→10 does **not justify concluding** "downstream broke it" or "source record is wrong" without inspecting transform semantics. Root cause analysis is constrained proof, not connecting lines on a diagram.

## 4. Controlled Investigation Process: From Symptom to Causal Boundary

### 4.1. Eight Recommended Steps

1. **Define the incident:** which rule FAILED, outcome, figures, window, dataset, tenant, version, severity, and consumer impact. Do not start by asking "who changed code".
2. **Freeze evidence scope:** lock `evaluation_run_id`, source event IDs/snapshot, materialization ID, reference cutoff, and rule/code versions. Never compare old outputs against current references.
3. **Control denominators:** expected vs. observed records, evaluated vs. missing, duplicate deliveries, rejected/quarantined, join fan-outs, late arrivals.
4. **Trace output backwards:** find all input contributions, transformations, and reference dependencies; verify the graph has no missing edges, cycles, or expired retention.
5. **Reconcile stage by stage:** compare stage input→output via lineage keys and invariants, not totals alone; record the **earliest verifiable divergent step**.
6. **Form and test hypotheses:** source data defect, schema change, transform bug, wrong as-of join, filter, dedup, aggregation, metric denominator, or monitor bug; seek falsifying evidence.
7. **Bound impact & fix:** trace forward impact from faulty source/stage, decide quarantine/replay/repair with owners and approvals; never arbitrarily change amounts if the source needs verification.
8. **Verify and prevent:** re-run on exact snapshots with fixed code/rules, reconcile input/output totals, compare metrics and coverage, and archive RCA/audit + preventive checks.

### 4.2. Distinguishing "Detection Point" from "Defect Origin Point"

A rule on `DAY01` sees total 290≠380. Tracing backwards:

```text
DAY01 observed 290 (aggregation)
  A01 200  A02 80  A03 10   A04 0
  N01 200  N02 80  N03 10   N04 0
  S01 200  S02 80  S03 100  S04 0
  E01 200  E02 80  E03 100  E04 0
```

Order O-1003's amount first diverges at **S03→N03**, whereas aggregate `DAY01` merely **propagates the consequence** (total off by −90). Do not conclude "aggregate SUM miscalculated" when `SUM(A01..A04)` truly equals 290; SUM operated accurately on wrongly transformed inputs.

For quantity 0 in E04, tracing backwards shows the value was **already wrong in the source payload**; transform and aggregate faithfully preserved 0, so do not blame normalization for quantity.

For C-99 failing to match customer ref, trace to the **join output/reference snapshot** and lookup status. If the reference manifest is not confirmed complete, conclude **reference not evaluated/unknown** rather than claiming C-99 is an invalid customer. In the golden fixture, the reference set is declared complete, allowing a `UNKNOWN_CUSTOMER_REFERENCE` finding.

### 4.3. Hypothesis Matrix and Falsification Tests

| Hypothesis | Evidence to Seek | How to Exclude or Confirm |
|---|---|---|
| Source declared wrong amount | Raw object ref, source schema, original declared/quantity/price. | If raw E03 declared 100 and `2×50=100`, source cannot directly cause 100→10. |
| Duplicate delivery multiplied total | Receipt IDs, logical event ID/version, canonical row count. | 5 receipts yet only 4 logical orders, no second E01 row in aggregate. |
| Filter dropped an order | Rejected-row ledger, predicate version, expected/actual IDs. | 4/4 staged, normalized, enriched, and aggregate-contributing rows in fixture. |
| Join multiplied rows | Key cardinalities, reference uniqueness, fan-out counters. | A01..A04 remain 4 rows; R01 referenced by 2 orders is a valid many-to-one lookup. |
| Normalization altered amount wrongly | Input S03=100, output N03=10, code version, formula, logs. | First −90 divergence at edge S03→N03; reproduces on NORM-v2. |
| SUM aggregate miscalculated | Individual contributions, SQL logic, materialization version. | `200+80+10+0=290`; SUM matches inputs, not an aggregate arithmetic bug. |
| Different reference snapshot | Customer catalog as-of, joined R01/R02, unmatched IDs. | Isolates C-99 separately; cannot explain −90 amount delta without an edge impacting amount. |
| Monitor used different population | Evaluated/rejected counts, dates, currencies, manifest. | Pin 4 logical orders on same date/currency before comparing control totals. |

**Insufficient evidence to refute** differs from **proving a hypothesis false**. If raw snapshots were deleted or version logs expired, the RCA must document conclusion limits and confidence.

### 4.4. Controlled Reproduction, Not "Silent Fixes"

An investigation may compare two runs:

```text
Replay A:
 input: E03/v1, S03 amount declared=100
 transform: NORM-v2
 output: N03 amount=10

Replay B:
 input: exactly same E03/v1, S03
 transform: NORM-v3 (fixed and approved)
 output: N03 amount=100

Expected diagnostic total after controlled replay:
 200 + 80 + 100 + 0 = 380
```

**Do not treat matching totals as sufficient to publish**: E02 still lacks reference C-99, and E04 still has quantity 0. Re-run **all critical quality rules** and verify source/consumer coverage before opening the gate. Reprocessing must version outputs without overwriting v2 failure history; if downstream wrote business effects, enforce idempotency or compensating corrections.

## 5. Golden Dataset: Four Orders, Five Receipts, 19-Node Graph

The data below is **entirely synthetic**, uses no real customer names/IDs, and requires no external connections. All orders share tenant `training`, source `SYN_ORDER_API`, synthetic currency `VND`, business day `2026-12-09`, and source event version `v1`. Amounts are **simulated currency units** for calculation, not real sales or financial figures.

### 5.1. Source Events and Reference Fixture

| Event | Order | Customer | Qty | Unit price | Raw declared total | Note |
|---|---|---|---:|---:|---:|---|
| E01 | O-1001 | C-01 | 2 | 100 | 200 | Valid at source. |
| E02 | O-1002 | C-99 | 1 | 80 | 80 | C-99 absent from complete-confirmed reference fixture. |
| E03 | O-1003 | C-02 | 2 | 50 | 100 | Valid at source; mis-transformed downstream. |
| E04 | O-1004 | C-01 | **0** | 20 | 0 | `NON_POSITIVE_QUANTITY` from source. |

Reference fixture version `CUSTOMERS-snap-v1`:

```text
R01: customer_id=C-01, active=true
R02: customer_id=C-02, active=true
manifest: expected complete for training at cutoff
```

There is no R-C99 entry. In real datasets, an anti-join alone cannot prove a customer does not exist if the catalog snapshot is incomplete; here **manifest completeness is an explicit precondition**, not an unstated assumption.

Five physical receipts:

```text
receipt-01 → E01/v1 payload-digest-h01
receipt-02 → E02/v1 payload-digest-h02
receipt-03 → E03/v1 payload-digest-h03
receipt-04 → E04/v1 payload-digest-h04
receipt-05 → E01/v1 payload-digest-h01  (verified redelivery)
```

Therefore:

\[
\mathrm{PhysicalReceipts}=5,\quad
\mathrm{DistinctLogicalEvents}=4,\quad
\mathrm{VerifiedRedeliverySurplus}=1.
\]

**Do not** create a second order O-1001 due to receipt-05. If the same event ID/version carries a different payload digest, that is an **identity conflict**, not a verified redelivery to ignore.

### 5.2. Stage Materializations

| Stage | IDs | Logic | Amount Values |
|---|---|---|---|
| **Raw** | E01–E04 | Confirmed source events. | 200, 80, 100, 0 |
| **Staging** | S01–S04 | Copy/parse, preserving declared total. | 200, 80, 100, 0 |
| **Normalization** | N01–N04 | Simulates faulty `NORM-v2` on E03. | **200, 80, 10, 0** |
| **Customer enrichment** | A01–A04 | Left join customer ref snapshot, preserves amount. | 200, 80, 10, 0 |
| **Diagnostic aggregate** | DAY01 | SUM **all 4 rows** for cross-stage control total. | **290** |

In the **golden test**, `NORM-v2` injects a fault on E03: output `amount = declared_total / 10`; all other rows stay unchanged. This is an **illustrative bug**, not a valid currency conversion rule.

*Note:* DAY01 is a **diagnostic aggregate not authorized for publication as clean revenue**. It includes reference-failing E02 and invalid-quantity E04 to inspect all contributions. If production policy filters/quarantines bad rows prior to publish, an official aggregate uses a different **key/cutoff/selection policy**; never take the raw unvalidated sum 380 as approved business revenue.

### 5.3. Values and Discrepancies by Stage

```text
Raw control total:         200 + 80 + 100 + 0 = 380
Staging declared total:    200 + 80 + 100 + 0 = 380
Normalized amount:        200 + 80 +  10 + 0 = 290
Enriched amount:          200 + 80 +  10 + 0 = 290
Diagnostic DAY01 total:                     290
Difference vs raw control: 290 - 380 =      -90
```

Per order:

| Order | Raw declared | Staging declared | Normalized | Enriched | Delta normalized − staging |
|---|---:|---:|---:|---:|---:|
| O-1001 | 200 | 200 | 200 | 200 | 0 |
| O-1002 | 80 | 80 | 80 | 80 | 0 |
| O-1003 | 100 | 100 | **10** | 10 | **−90** |
| O-1004 | 0 | 0 | 0 | 0 | 0 |
| **Total** | **380** | **380** | **290** | **290** | **−90** |

The −90 discrepancy **is not caused by SUM** because `A01+A02+A03+A04=290` is exact. Backward tracing isolates source event **E03**, edge **S03→N03**, and transform version **NORM-v2** for mechanism inspection.

### 5.4. The 19-Node, 19-Edge Graph

Nodes in this data lineage version:

```text
Raw source orders:       E01,E02,E03,E04             (4)
Staging:                S01,S02,S03,S04             (4)
Normalized:             N01,N02,N03,N04             (4)
Enriched:               A01,A02,A03,A04             (4)
Customer reference:     R01,R02                     (2)
Diagnostic aggregate:   DAY01                       (1)
                                           Total:   19 nodes
```

Directed edges:

```text
E01→S01→N01→A01→DAY01
E02→S02→N02→A02→DAY01
E03→S03→N03→A03→DAY01
E04→S04→N04→A04→DAY01

R01→A01
R02→A03
R01→A04

4 source→staging + 4 staging→normalized
+ 4 normalized→enriched + 3 matched reference→enriched
+ 4 enriched→aggregate = 19 edges
```

**A02 has no edge R-C99→A02** because **there is no matched reference row**. Do not invent a fake `R-C99` node and call it a real reference. Instead, record a failed lookup with `customer_id='C-99'`, `reference_snapshot='CUSTOMERS-snap-v1'`, complete-manifest evidence, and outcome `NO_MATCH`.

Quality findings do not need to be added as graph parent nodes to preserve the count 19: the findings table lives outside the **19-node data-dependency graph** and links to target nodes via `impacted_node_id`.

### 5.5. Core Relationship Diagram

```mermaid
flowchart LR
    E01["E01 raw 200"] --> S01["S01 staged 200"]
    S01 --> N01["N01 norm 200"]
    N01 --> A01["A01 enrich 200"]
    E02["E02 raw 80 C-99"] --> S02["S02 staged 80"]
    S02 --> N02["N02 norm 80"]
    N02 --> A02["A02 enrich 80 NO_MATCH"]
    E03["E03 raw 100"] --> S03["S03 staged 100"]
    S03 --> N03["N03 norm 10 FAULT"]
    N03 --> A03["A03 enrich 10"]
    E04["E04 raw 0 qty 0"] --> S04["S04 staged 0"]
    S04 --> N04["N04 norm 0"]
    N04 --> A04["A04 enrich 0"]
    R01["R01 C-01 ref"] --> A01
    R01 --> A04
    R02["R02 C-02 ref"] --> A03
    A01 --> DAY01["DAY01 diagnostic SUM 290"]
    A02 --> DAY01
    A03 --> DAY01
    A04 --> DAY01
```

### 5.6. Four Quality Findings, Three Investigation Branches

| Finding | Impacted node | Rule/reason | Localization |
|---|---|---|---|
| F-QTY-04 | **E04** | `DQ-QTY:NON_POSITIVE_QUANTITY` | Defect originates at source data. |
| F-REF-02 | **A02** | `DQ-CUSTOMER-REF:UNKNOWN_CUSTOMER_REFERENCE` | Unmatched reference at enrichment, **requires complete manifest**. |
| F-NORM-03 | **N03** | `DQ-AMOUNT-PRESERVATION:TRANSFORM_AMOUNT_MISMATCH` | First divergence on edge S03→N03. |
| F-DAY-01 | **DAY01** | `DQ-CONTROL-TOTAL:DIAGNOSTIC_TOTAL_MISMATCH` | Downstream symptom from N03's faulty contribution. |

There are **4 finding occurrences** and **3 initially independent investigation branches**: E04 input validity, E02 reference lookup, and E03 amount discrepancy propagating to DAY01. F-DAY-01 **does not require a new root cause** once evidence shows it is a consequence of F-NORM-03. Yet the count of "verified root causes" is declared only after investigation completes; hypothesis-grouped branches cannot replace causal verification.

### 5.7. Mandatory Ancestor/Descendant Results

- Tracing **backward from DAY01** reaches **19 distinct nodes including DAY01 itself**, i.e., **18 ancestors**.
- Upstream root sources comprise **4 raw order events** `E01..E04` and **2 reference rows** `R01,R02`: **6 root nodes**.
- Tracing **forward from E03** reaches `S03,N03,A03,DAY01`: **4 descendants**, excluding E03.
- Tracing **forward from R01** reaches `A01,A04,DAY01`: **3 distinct descendants**; DAY01 is counted once despite two paths.
- **4/4** order events reach staging, **4/4** reach normalization, **4/4** reach enrichment, and **4/4** contribute to the diagnostic aggregate (under verified fixture assumptions and graph).
- Reference lookup matches **3/4** enriched rows; unmatched **1/4**, matching C-99 in the complete fixture.
- Normalization amount preservation FAILS **1/4** rows, at S03→N03.

**Never** treat `18 ancestors` as "18 source records" because they include intermediate stages and references. **Never** sum amounts across all ancestors (raw/staging/normalized/enriched) as revenue: those are **versions of the same data** and would be counted multiple times.

## 6. PostgreSQL: Backward and Forward Tracing on a Versioned Graph

### 6.1. Reading Edges Without Fabricating Sources

A production lineage table typically stores:

```text
node_id, node_type, environment, tenant_id,
dataset_id, data_snapshot_id, business_key,
stage_run_id, schema_version, created_at

edge_id, source_node_id, target_node_id, edge_type,
transform_id, transform_version, pipeline_run_id,
source_snapshot_id, target_snapshot_id,
evidence_ref, committed_at
```

Nodes and edges must belong to the **same execution/snapshot scope** so today's E03/v2 is never drawn as the parent of yesterday's N03/v1. A tool reading table-level catalog metadata can generate relation-level nodes, yet **cannot by itself prove row-level lineage**, especially across joins, filters, and uninstrumented UDFs.

### 6.2. Self-Contained 19-Edge Query Finding All Ancestors of DAY01

Run the SQL below in PostgreSQL. It creates no tables and needs no production data. `WITH RECURSIVE` walks **edges in reverse** (child to parents), guards against cycles in paths, and aggregates `DISTINCT node_id` when a reference reaches an output via multiple paths.

```sql
WITH RECURSIVE
nodes(node_id,node_type) AS (
    VALUES
      ('E01'::text,'SOURCE_ORDER'::text),
      ('E02','SOURCE_ORDER'),
      ('E03','SOURCE_ORDER'),
      ('E04','SOURCE_ORDER'),
      ('S01','STAGING'),('S02','STAGING'),
      ('S03','STAGING'),('S04','STAGING'),
      ('N01','NORMALIZED'),('N02','NORMALIZED'),
      ('N03','NORMALIZED'),('N04','NORMALIZED'),
      ('A01','ENRICHED'),('A02','ENRICHED'),
      ('A03','ENRICHED'),('A04','ENRICHED'),
      ('R01','CUSTOMER_REFERENCE'),
      ('R02','CUSTOMER_REFERENCE'),
      ('DAY01','DIAGNOSTIC_AGGREGATE')
),
edges(parent_id,child_id,edge_kind) AS (
    VALUES
      ('E01'::text,'S01'::text,'COPY'::text),
      ('E02','S02','COPY'),
      ('E03','S03','COPY'),
      ('E04','S04','COPY'),
      ('S01','N01','NORMALIZE'),
      ('S02','N02','NORMALIZE'),
      ('S03','N03','NORMALIZE'),
      ('S04','N04','NORMALIZE'),
      ('N01','A01','ENRICH_BASE'),
      ('N02','A02','ENRICH_BASE'),
      ('N03','A03','ENRICH_BASE'),
      ('N04','A04','ENRICH_BASE'),
      ('R01','A01','REFERENCE_LOOKUP'),
      ('R02','A03','REFERENCE_LOOKUP'),
      ('R01','A04','REFERENCE_LOOKUP'),
      ('A01','DAY01','AGGREGATE_CONTRIBUTION'),
      ('A02','DAY01','AGGREGATE_CONTRIBUTION'),
      ('A03','DAY01','AGGREGATE_CONTRIBUTION'),
      ('A04','DAY01','AGGREGATE_CONTRIBUTION')
),
upstream_walk(node_id,hop_count,visit_path) AS (
    SELECT
        'DAY01'::text AS node_id,
        0::integer AS hop_count,
        ARRAY['DAY01'::text] AS visit_path
    UNION ALL
    SELECT
        e.parent_id,
        w.hop_count+1,
        w.visit_path || e.parent_id
    FROM upstream_walk AS w
    JOIN edges AS e
      ON e.child_id = w.node_id
    WHERE NOT (e.parent_id = ANY(w.visit_path))
      AND w.hop_count < 32
),
unique_ancestors AS (
    SELECT node_id,MIN(hop_count) AS shortest_hops
    FROM upstream_walk
    GROUP BY node_id
)
SELECT
    a.node_id,n.node_type,a.shortest_hops,
    COUNT(*) OVER () AS reachable_nodes_including_self,
    COUNT(*) FILTER (
        WHERE a.node_id<>'DAY01'
    ) OVER () AS distinct_upstream_nodes
FROM unique_ancestors AS a
JOIN nodes AS n USING(node_id)
ORDER BY shortest_hops,a.node_id;
```

### 6.3. Reading Results and Explaining `distinct`

| Shortest hops upstream | Nodes | Count |
|---:|---|---:|
| 0 | DAY01 | 1 |
| 1 | A01,A02,A03,A04 | 4 |
| 2 | N01,N02,N03,N04,R01,R02 | 6 |
| 3 | S01,S02,S03,S04 | 4 |
| 4 | E01,E02,E03,E04 | 4 |
| **Total** | **19 distinct reachable nodes** | **19** |

Total **18 ancestors**, excluding DAY01. `R01` has two paths via A01 and A04, so it can appear as **multiple path rows in the recursive walk**, yet remains **one distinct node** in `unique_ancestors`. Counting source roots E01..E04, R01, and R02 gives **6 roots**.

**Never sum 19 rows as "19 contributions to the total"**: there are only **4 AGGREGATE_CONTRIBUTION edges**, from A01..A04 to DAY01, summing accurately to `200+80+10+0=290`. Other ancestor nodes are historical stages or references, not additive revenue items.

**Depth limit 32 is strictly a technical guard**, not proof a real graph isn't deeper. If a depth limit is hit or a cycle is detected, tracing status must be `INCOMPLETE/INVALID_GRAPH` for investigation—never declare "found all ancestors".

### 6.4. Forward Impact from E03

The standalone query below runs without extra tables because it lists only E03-related edges:

```sql
WITH RECURSIVE
edges(parent_id,child_id) AS (
    VALUES
      ('E03'::text,'S03'::text),
      ('S03','N03'),
      ('N03','A03'),
      ('A03','DAY01')
),
forward_walk(node_id,hop_count,path) AS (
    SELECT 'E03'::text,0::integer,ARRAY['E03'::text]
    UNION ALL
    SELECT
        e.child_id,w.hop_count+1,w.path||e.child_id
    FROM forward_walk AS w
    JOIN edges AS e
      ON e.parent_id=w.node_id
    WHERE NOT (e.child_id=ANY(w.path))
)
SELECT node_id,hop_count
FROM forward_walk
WHERE node_id<>'E03'
ORDER BY hop_count,node_id;
-- S03 1
-- N03 2
-- A03 3
-- DAY01 4
```

This is the *forward impact cone* along the **supplied data-dependency edges**. It shows E03 **can affect** DAY01 rather than proving impact magnitude: you still need expressions, filters, and value changes. An upstream change might leave output unchanged (e.g., filtered out or rounded identically), so downstream impact is **dependency potential**, while actual observed change must be calculated or replayed.

### 6.5. Verifying Graph Integrity Before Trusting It

An auditable graph check must verify:

```text
every edge.source and edge.target exists
no self-reference and no invalid cycle in execution lineage
every derived output has expected parent dependencies
source/target tenant and environment access rules respected
stage_run_id and snapshots immutable or revisioned
reference lookup edge uses committed as-of snapshot
aggregate contributor manifest matches actual edge set
source logical event IDs not multiplied by transport retries
```

In the illustrative SQL, **19 nodes and 19 edges** are built from literal `VALUES` with known valid IDs. A production table can miss edges due to faulty instrumentation or expired retention. Never infer complete lineage coverage merely because a recursive query returned some rows.

### 6.6. Two Trace Directions Serve Two Different Decisions

| Direction | Question | Input | Actionable Outcome |
|---|---|---|---|
| Backward | Why is report DAY01 wrong? | Finding ID + output snapshot. | Narrow down to E03/S03/N03 and transform version to inspect. |
| Forward | If NORM-v2 or E03 is fixed, what is affected? | Source stage/version and commit range. | List A03, DAY01, real downstream consumers, and backfill plan. |

A forward query confined to the 19-node illustrative graph excludes external billing/alerts/export consumers. Production impact analysis must check **consumer inventory**, contract subscriptions, and lineage coverage before claiming full blast radius.

## 7. PostgreSQL: Pinpointing the First Stage That Corrupted Values

### 7.1. Checking by Invariants, Not Intuition

When a stage is declared **amount-preserving**, we have the invariant:

\[
\forall r:\quad
\mathrm{normalizedAmount}(r)
=\mathrm{stagingDeclaredTotal}(r).
\]

For the diagnostic aggregate consuming the same four rows:

\[
\mathrm{DiagnosticTotal}
=\sum_{r\in\mathrm{enrichedRows}}\mathrm{amount}(r).
\]

If normalized amount differs from staging declared total for a row, the error originated **at that stage edge** within the invariant's scope, even though the subsequent aggregate computed SUM accurately. If record counts are missing or multiplied, verify expected→actual row identities before comparing totals, since opposing discrepancies can cancel out.

### 7.2. Complete PostgreSQL Query Without Pre-Existing Tables

The CTE below constructs 4 logical source events, 5 receipts, reference fixture, staging, normalization with the E03 defect, left join, and diagnostic SUM. It produces exactly **4 findings** while reporting control counts at every layer. Arithmetic uses `numeric` to avoid floating-point errors in currency.

```sql
WITH
raw_orders(
    event_id,order_id,customer_id,
    quantity,unit_price,declared_total
) AS (
    VALUES
      ('E01'::text,'O-1001'::text,'C-01'::text,
       2::integer,100::numeric,200::numeric),
      ('E02','O-1002','C-99',1,80,80),
      ('E03','O-1003','C-02',2,50,100),
      ('E04','O-1004','C-01',0,20,0)
),
receipts(receipt_id,event_id,event_version,payload_tag) AS (
    VALUES
      ('receipt-01'::text,'E01'::text,'v1'::text,'h01'::text),
      ('receipt-02','E02','v1','h02'),
      ('receipt-03','E03','v1','h03'),
      ('receipt-04','E04','v1','h04'),
      ('receipt-05','E01','v1','h01')
),
receipt_identity_profile AS (
    SELECT
        event_id,
        COUNT(*) AS physical_receipt_n,
        COUNT(DISTINCT ROW(event_version,payload_tag))
          AS payload_variant_n
    FROM receipts
    GROUP BY event_id
),
stage AS (
    SELECT
        'S' || substr(event_id,2) AS stage_node_id,
        event_id,order_id,customer_id,
        quantity,unit_price,declared_total
    FROM raw_orders
),
normalized AS (
    SELECT
        'N' || substr(event_id,2) AS norm_node_id,
        stage_node_id,event_id,order_id,customer_id,
        quantity,unit_price,declared_total,
        CASE
            WHEN event_id='E03'
              THEN declared_total / 10  -- Simulated BUG in NORM-v2
            ELSE declared_total
        END::numeric AS normalized_amount
    FROM stage
),
customer_reference(ref_node_id,customer_id) AS (
    VALUES
       ('R01'::text,'C-01'::text),
       ('R02','C-02')
),
enriched AS (
    SELECT
        'A' || substr(n.event_id,2) AS enrich_node_id,
        n.*,
        c.ref_node_id,
        n.normalized_amount AS amount
    FROM normalized AS n
    LEFT JOIN customer_reference AS c
      ON c.customer_id=n.customer_id
),
diagnostic_aggregate AS (
    SELECT
        'DAY01'::text AS report_node_id,
        SUM(amount) AS observed_total
    FROM enriched
),
source_control AS (
    SELECT SUM(declared_total) AS source_control_total
    FROM raw_orders
),
findings(finding_id,impacted_node_id,reason_code) AS (
    SELECT
        'F-QTY-04'::text,
        r.event_id,
        'NON_POSITIVE_QUANTITY'::text
    FROM raw_orders AS r
    WHERE r.quantity<=0

    UNION ALL
    SELECT
        'F-REF-02',e.enrich_node_id,
        'UNKNOWN_CUSTOMER_REFERENCE'
    FROM enriched AS e
    WHERE e.customer_id IS NOT NULL
      AND e.ref_node_id IS NULL
      -- Only FAILS with complete reference manifest
      -- at snapshot CUSTOMERS-snap-v1.

    UNION ALL
    SELECT
        'F-NORM-03',n.norm_node_id,
        'TRANSFORM_AMOUNT_MISMATCH'
    FROM normalized AS n
    WHERE n.normalized_amount
          IS DISTINCT FROM n.declared_total

    UNION ALL
    SELECT
        'F-DAY-01',a.report_node_id,
        'DIAGNOSTIC_TOTAL_MISMATCH'
    FROM diagnostic_aggregate AS a
    CROSS JOIN source_control AS s
    WHERE a.observed_total
          IS DISTINCT FROM s.source_control_total
),
stats AS (
    SELECT
        (SELECT COUNT(*) FROM receipts)
            AS physical_receipts,
        (SELECT COUNT(*) FROM receipt_identity_profile)
            AS logical_event_ids,
        (SELECT COALESCE(
           SUM(physical_receipt_n-1)
           FILTER (WHERE payload_variant_n=1),0)
         FROM receipt_identity_profile)
            AS verified_duplicate_receipts,
        (SELECT COUNT(*) FROM receipt_identity_profile
         WHERE payload_variant_n>1)
            AS identity_conflicts,
        (SELECT COUNT(*) FROM stage)
            AS staging_rows,
        (SELECT COUNT(*) FROM normalized)
            AS normalized_rows,
        (SELECT COUNT(*) FROM enriched)
            AS enriched_rows,
        (SELECT COUNT(*) FROM enriched
         WHERE ref_node_id IS NOT NULL)
            AS matched_reference_rows,
        (SELECT COUNT(*) FROM enriched
         WHERE ref_node_id IS NULL)
            AS unmatched_reference_rows,
        (SELECT source_control_total FROM source_control)
            AS source_total,
        (SELECT observed_total FROM diagnostic_aggregate)
            AS diagnostic_total
)
SELECT
    f.finding_id,f.impacted_node_id,f.reason_code,
    s.physical_receipts,s.logical_event_ids,
    s.verified_duplicate_receipts,s.identity_conflicts,
    s.staging_rows,s.normalized_rows,s.enriched_rows,
    s.matched_reference_rows,s.unmatched_reference_rows,
    s.source_total,s.diagnostic_total,
    s.diagnostic_total-s.source_total AS diagnostic_delta
FROM findings AS f
CROSS JOIN stats AS s
ORDER BY f.finding_id;
```

### 7.3. Expected Result

The query returns **4 rows**, one per finding:

| Finding ID | Impacted node | Reason |
|---|---|---|
| F-DAY-01 | DAY01 | DIAGNOSTIC_TOTAL_MISMATCH |
| F-NORM-03 | N03 | TRANSFORM_AMOUNT_MISMATCH |
| F-QTY-04 | E04 | NON_POSITIVE_QUANTITY |
| F-REF-02 | A02 | UNKNOWN_CUSTOMER_REFERENCE |

Across all four rows, the stats columns repeat:

```text
physical_receipts          = 5
logical_event_ids          = 4
verified_duplicate_receipts= 1
identity_conflicts         = 0
staging_rows               = 4
normalized_rows            = 4
enriched_rows              = 4
matched_reference_rows     = 3
unmatched_reference_rows   = 1
source_total               = 380
diagnostic_total           = 290
diagnostic_delta           = -90
```

**Do not SUM stats across the four findings**, as that is a **repeated run-level measurement**, not four separate source copies. To measure total findings, count 4 rows; to measure source orders, count 4 logical IDs; to measure receipts, count 5.

### 7.4. Anti-Join for References: Three Distinct States

In the example, customer reference has only C-01 and C-02, and the **manifest is confirmed complete as of cutoff**. Therefore C-99 can be assigned `UNKNOWN_CUSTOMER_REFERENCE` per the fixture rule.

In production:

| Situation | Allowed DQ Outcome |
|---|---|
| Customer ID NULL/missing | `MISSING_CUSTOMER_ID` (completeness); skip meaningless reference check. |
| Customer ID C-99, snapshot complete, no match | `UNKNOWN_CUSTOMER_REFERENCE` (referential consistency). |
| Snapshot still loading / expired / lacking reference coverage | `NOT_EVALUATED_REFERENCE_UNAVAILABLE`; do not raise false reference FAIL. |
| Join returns two reference rows for same key when contract expects unique | `REFERENCE_DUPLICATE_KEY` / join cardinality anomaly; never pick an arbitrary row. |
| ID matches yet as-of falls outside effective interval | `REFERENCE_TEMPORAL_MISMATCH` per contract; requires historical snapshot. |

**An unmatched LEFT JOIN does not prove a real-world customer doesn't exist.** It proves only **no match existed in that specific snapshot and join predicate**. Source completeness and reference authority determine business meaning.

### 7.5. Matching Totals Can Mask Opposing Errors

A naive total check can PASS even when two rows err in opposite directions:

```text
S03=100 -> N03=90  delta=-10
S04=0   -> N04=10  delta=+10
overall source_total == normalized_total
```

Zero net discrepancy **does not** mean 4/4 records are accurate. Proper reconciliation requires:

- Row identity coverage (`expected IDs ↔ observed IDs`).
- Row count, duplicate/unique business keys.
- Field/row-level invariants and mismatch counts.
- Aggregate control totals, min/max/sum/null counts.
- Reference cardinality / as-of validation.
- Quarantine/exclusion reasons and source manifest.

Select stage invariants carefully: a valid currency conversion may **intentionally change amounts**, so never blindly enforce `normalized=staging`; use the formula and FX-rate snapshot to compute expected normalized values.

### 7.6. Practical Scope of the Example SQL

The `raw_orders,stage,normalized,enriched` CTE tables are **test fixtures**, creating no production tables. They intentionally inject a bug on `E03` so the lesson has a known causal boundary. In a real pipeline, never hard-code `CASE WHEN event_id='E03' THEN amount/10` to illustrate a fix; inspect runtime code/config, compare transformation expressions, and rerun in an authorized environment.

The query does not independently verify byte-level raw JSON, source manifests, or chain-of-custody; nor does it prove the reference snapshot is authoritative if the stated assumption is dropped. The SQL produces **computable reconciliations** on synthetic data, whereas production RCA conclusions require additional provenance from ingest/build/evaluation.

## 8. Java 17: Building the Provenance Graph, Finding Ancestors, and Computing Deltas

### 8.1. Simple Design Preserving Exact Identity

Pure JDK 17 can construct an execution-level lineage graph using `record`, `Map`, `List`, and `BigDecimal`. The practice exercise needs no JSON library, database, HTTP, broker, or production access:

- `RawOrder` models a **logical source event**.
- `Receipt` models **one delivery** of an event that may repeat.
- `NodeType` stores stage type, `Edge` stores dependency direction.
- `Finding` holds ID, impacted node, rule, and reason.
- `Audit` captures counts, totals, graph, and evidence to check against the oracle.

Java uses the same four-order dataset from Section 5. `E03` is intentionally processed by faulty transform `NORM-v2`: amount 10 from declared 100; other rows preserve amount. Java computes row and edge counts, verifies deduplication, extracts ancestor/descendant sets, and reconciles the four quality findings.

### 8.2. Class `LineageRcaDemo.java`, Models and Algorithms

Save all code from both consecutive Java blocks below into **a single file `LineageRcaDemo.java`**: this block opens the class and defines helpers, while Section 8.3 completes `main` and closes the class. When copying, **join the code bodies of both blocks** (without inserting Markdown headings into source).

```java
import java.math.BigDecimal;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class LineageRcaDemo {
    record RawOrder(
        String eventId, String orderId, String customerId,
        int quantity, BigDecimal unitPrice,
        BigDecimal declaredTotal, String sourceVersion
    ) {}
    record Receipt(String receiptId, RawOrder payload) {}
    record Edge(String parent, String child, String edgeKind) {}
    record Finding(
        String findingId, String impactedNode,
        String ruleId, String reasonCode
    ) {}
    record Audit(
        int physicalReceipts,
        int logicalSourceEvents,
        int verifiedRetries,
        int stagingRows,
        int normalizedRows,
        int enrichedRows,
        int matchedReferenceRows,
        BigDecimal rawControlTotal,
        BigDecimal diagnosticTotal,
        Map<String,String> nodeTypes,
        Map<String,BigDecimal> nodeAmounts,
        List<Edge> edges,
        List<Finding> findings
    ) {}

    private LineageRcaDemo() {}

    static BigDecimal d(String value) {
        return new BigDecimal(value);
    }

    static String suffix(String eventId) {
        if (!eventId.matches("E[0-9]{2}")) {
            throw new IllegalArgumentException(
                "UNEXPECTED_FIXTURE_EVENT_ID");
        }
        return eventId.substring(1);
    }

    static List<Receipt> goldenReceipts() {
        RawOrder e01 = new RawOrder(
            "E01","O-1001","C-01",2,d("100"),d("200"),"v1");
        RawOrder e02 = new RawOrder(
            "E02","O-1002","C-99",1,d("80"),d("80"),"v1");
        RawOrder e03 = new RawOrder(
            "E03","O-1003","C-02",2,d("50"),d("100"),"v1");
        RawOrder e04 = new RawOrder(
            "E04","O-1004","C-01",0,d("20"),d("0"),"v1");
        return List.of(
            new Receipt("receipt-01",e01),
            new Receipt("receipt-02",e02),
            new Receipt("receipt-03",e03),
            new Receipt("receipt-04",e04),
            new Receipt("receipt-05",e01) // exact retry
        );
    }

    static Audit execute(List<Receipt> receipts) {
        Objects.requireNonNull(receipts);
        // Fixture: eventId globally unique within training tenant.
        // Production: source + tenant + eventId + version.
        Map<String,RawOrder> canonical =
            new LinkedHashMap<>();
        Set<String> seenReceiptIds = new HashSet<>();
        int verifiedRetries = 0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!seenReceiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_RECEIPT_ID");
            }
            RawOrder payload = Objects.requireNonNull(
                receipt.payload());
            RawOrder previous = canonical.putIfAbsent(
                payload.eventId(),payload);
            if (previous != null) {
                if (!previous.equals(payload)) {
                    throw new IllegalStateException(
                        "SOURCE_ID_PAYLOAD_CONFLICT");
                }
                verifiedRetries++;
            }
        }

        Map<String,String> nodes = new LinkedHashMap<>();
        Map<String,BigDecimal> amountAtNode =
            new LinkedHashMap<>();
        List<Edge> edges = new ArrayList<>();
        List<Finding> findings = new ArrayList<>();
        Map<String,String> referenceByCustomer = Map.of(
            "C-01","R01","C-02","R02");
        nodes.put("R01","CUSTOMER_REFERENCE");
        nodes.put("R02","CUSTOMER_REFERENCE");

        BigDecimal rawTotal = BigDecimal.ZERO;
        BigDecimal diagnosticTotal = BigDecimal.ZERO;
        int matchedRefs = 0;
        int stageRows = 0;
        int normRows = 0;
        int enrichedRows = 0;

        for (RawOrder r : canonical.values()) {
            String suffix = suffix(r.eventId());
            String e = r.eventId();
            String s = "S" + suffix;
            String n = "N" + suffix;
            String a = "A" + suffix;
            nodes.put(e,"SOURCE_ORDER");
            nodes.put(s,"STAGING");
            nodes.put(n,"NORMALIZED");
            nodes.put(a,"ENRICHED");

            BigDecimal staged = r.declaredTotal();
            // Intentionally reproduce NORM-v2 fault specifically on E03.
            BigDecimal normalized = e.equals("E03")
                ? staged.movePointLeft(1) : staged;
            BigDecimal enriched = normalized; // join preserves amount

            amountAtNode.put(e,r.declaredTotal());
            amountAtNode.put(s,staged);
            amountAtNode.put(n,normalized);
            amountAtNode.put(a,enriched);
            edges.add(new Edge(e,s,"COPY"));
            edges.add(new Edge(s,n,"NORMALIZE"));
            edges.add(new Edge(n,a,"ENRICH_BASE"));
            edges.add(new Edge(a,"DAY01","AGGREGATE_CONTRIBUTION"));

            rawTotal = rawTotal.add(r.declaredTotal());
            diagnosticTotal = diagnosticTotal.add(enriched);
            stageRows++;
            normRows++;
            enrichedRows++;

            if (r.quantity() <= 0) {
                findings.add(new Finding(
                    "F-QTY-04",e,"DQ-QTY",
                    "NON_POSITIVE_QUANTITY"));
            }
            if (normalized.compareTo(staged) != 0) {
                findings.add(new Finding(
                    "F-NORM-03",n,"DQ-AMOUNT-PRESERVATION",
                    "TRANSFORM_AMOUNT_MISMATCH"));
            }
            // Customer reference fixture confirmed complete.
            String refNode = referenceByCustomer.get(r.customerId());
            if (refNode == null) {
                findings.add(new Finding(
                    "F-REF-02",a,"DQ-CUSTOMER-REF",
                    "UNKNOWN_CUSTOMER_REFERENCE"));
            } else {
                edges.add(new Edge(refNode,a,"REFERENCE_LOOKUP"));
                matchedRefs++;
            }
        }
        nodes.put("DAY01","DIAGNOSTIC_AGGREGATE");
        amountAtNode.put("DAY01",diagnosticTotal);
        if (diagnosticTotal.compareTo(rawTotal) != 0) {
            findings.add(new Finding(
                "F-DAY-01","DAY01","DQ-CONTROL-TOTAL",
                "DIAGNOSTIC_TOTAL_MISMATCH"));
        }

        findings.sort(
            Comparator.comparing(Finding::findingId));
        validateGraph(nodes,edges);
        return new Audit(
            receipts.size(),canonical.size(),verifiedRetries,
            stageRows,normRows,enrichedRows,matchedRefs,
            rawTotal,diagnosticTotal,
            Map.copyOf(nodes),Map.copyOf(amountAtNode),
            List.copyOf(edges),List.copyOf(findings));
    }

    static void validateGraph(
        Map<String,String> nodeTypes, List<Edge> edges
    ) {
        Map<String,Integer> indegree = new HashMap<>();
        Map<String,List<String>> children = new HashMap<>();
        Set<Edge> seenEdges = new HashSet<>();
        for (String node : nodeTypes.keySet()) indegree.put(node,0);

        for (Edge edge : edges) {
            if (!nodeTypes.containsKey(edge.parent())
                || !nodeTypes.containsKey(edge.child())
                || edge.parent().equals(edge.child())
                || !seenEdges.add(edge)) {
                throw new IllegalStateException(
                    "INVALID_OR_DUPLICATE_LINEAGE_EDGE");
            }
            children.computeIfAbsent(
                edge.parent(),ignored -> new ArrayList<>()
            ).add(edge.child());
            indegree.merge(edge.child(),1,Integer::sum);
        }
        // Kahn topological check to avoid silently skipping cycles.
        Deque<String> ready = new ArrayDeque<>();
        indegree.forEach((node,degree) -> {
            if (degree==0) ready.add(node);
        });
        int visited=0;
        while (!ready.isEmpty()) {
            String node = ready.removeFirst();
            visited++;
            for (String next : children.getOrDefault(
                     node,List.of())) {
                int degree = indegree.merge(next,-1,Integer::sum);
                if (degree==0) ready.addLast(next);
            }
        }
        if (visited!=nodeTypes.size()) {
            throw new IllegalStateException(
                "LINEAGE_GRAPH_CYCLE");
        }
    }

    static Set<String> traverse(
        String start, List<Edge> edges, boolean backwards
    ) {
        Map<String,List<String>> neighbors = new HashMap<>();
        for (Edge edge : edges) {
            String from = backwards ? edge.child() : edge.parent();
            String to = backwards ? edge.parent() : edge.child();
            neighbors.computeIfAbsent(
                from,ignored -> new ArrayList<>()).add(to);
        }
        Set<String> visited = new HashSet<>();
        Deque<String> queue = new ArrayDeque<>();
        queue.add(start);
        while (!queue.isEmpty()) {
            String current = queue.removeFirst();
            if (!visited.add(current)) continue;
            for (String neighbor : neighbors.getOrDefault(
                    current,List.of())) {
                if (!visited.contains(neighbor)) queue.addLast(neighbor);
            }
        }
        return Set.copyOf(visited); // includes start
    }

    static void expect(
        boolean condition, String failure
    ) {
        if (!condition) throw new IllegalStateException(failure);
    }

    static void expectAmount(
        BigDecimal actual, String expected
    ) {
        expect(actual != null
            && actual.compareTo(d(expected))==0,
            "UNEXPECTED_AMOUNT: expected=" + expected);
    }
```

### 8.3. `main`, Golden Result Assertions, and Class Closing Brace

**Append the following block directly at the end of the class body from 8.2**, before compiling `LineageRcaDemo.java`. Copying Markdown code fences literally or omitting the final `}` will prevent compilation.

```java
    public static void main(String[] args) {
        Audit audit = execute(goldenReceipts());

        expect(audit.physicalReceipts()==5,
            "PHYSICAL_RECEIPT_COUNT");
        expect(audit.logicalSourceEvents()==4,
            "LOGICAL_SOURCE_EVENT_COUNT");
        expect(audit.verifiedRetries()==1,
            "REDUPLICATION_COUNT");
        expect(audit.stagingRows()==4
            && audit.normalizedRows()==4
            && audit.enrichedRows()==4,
            "STAGE_ROW_LOSS_OR_DUPLICATION");
        expect(audit.matchedReferenceRows()==3,
            "REFERENCE_MATCH_COUNT");
        expect(audit.nodeTypes().size()==19,
            "LINEAGE_NODE_COUNT");
        expect(audit.edges().size()==19,
            "LINEAGE_EDGE_COUNT");

        expectAmount(audit.rawControlTotal(),"380");
        expectAmount(audit.diagnosticTotal(),"290");
        expectAmount(
            audit.diagnosticTotal().subtract(
                audit.rawControlTotal()),"-90");
        expectAmount(audit.nodeAmounts().get("S03"),"100");
        expectAmount(audit.nodeAmounts().get("N03"),"10");
        expectAmount(audit.nodeAmounts().get("A03"),"10");

        Set<String> ancestors = traverse(
            "DAY01",audit.edges(),true);
        Set<String> e03Downstream = traverse(
            "E03",audit.edges(),false);
        Set<String> r01Downstream = traverse(
            "R01",audit.edges(),false);
        expect(ancestors.size()==19,
            "DAY01_ANCESTORS_INCLUDING_SELF");
        expect(e03Downstream.equals(
            Set.of("E03","S03","N03","A03","DAY01")),
            "E03_FORWARD_LINEAGE");
        expect(r01Downstream.equals(
            Set.of("R01","A01","A04","DAY01")),
            "REFERENCE_FAN_OUT");

        Set<Finding> expectedFindings = Set.of(
            new Finding("F-QTY-04","E04","DQ-QTY",
                "NON_POSITIVE_QUANTITY"),
            new Finding("F-REF-02","A02","DQ-CUSTOMER-REF",
                "UNKNOWN_CUSTOMER_REFERENCE"),
            new Finding("F-NORM-03","N03",
                "DQ-AMOUNT-PRESERVATION",
                "TRANSFORM_AMOUNT_MISMATCH"),
            new Finding("F-DAY-01","DAY01",
                "DQ-CONTROL-TOTAL",
                "DIAGNOSTIC_TOTAL_MISMATCH")
        );
        expect(audit.findings().size()==4
            && new HashSet<>(audit.findings())
                      .equals(expectedFindings),
            "GOLDEN_FINDING_ORACLE_MISMATCH");

        audit.findings().forEach(f ->
            System.out.println(
                f.findingId()+" "+f.impactedNode()
                +" "+f.reasonCode()));
        System.out.println(
            "PASS: receipts=5, logical=4, retry=1,"
            +" nodes=19, edges=19, ancestors=18,"
            +" downstream_E03=4, findings=4,"
            +" raw=380, normalized=290, delta=-90");
    }
}
```

### 8.4. Expected Output When Running `main`

After combining both Java blocks into one file, in a JDK 17 environment:

```text
javac LineageRcaDemo.java
java LineageRcaDemo
```

Expected output (findings sorted by ID):

```text
F-DAY-01 DAY01 DIAGNOSTIC_TOTAL_MISMATCH
F-NORM-03 N03 TRANSFORM_AMOUNT_MISMATCH
F-QTY-04 E04 NON_POSITIVE_QUANTITY
F-REF-02 A02 UNKNOWN_CUSTOMER_REFERENCE
PASS: receipts=5, logical=4, retry=1, nodes=19, edges=19, ancestors=18, downstream_E03=4, findings=4, raw=380, normalized=290, delta=-90
```

This is the **expected output derived from the golden fixture**; it is not a claim that the program was compiled or executed during authoring. Execution checks/unit tests are handled in a dedicated QA step.

### 8.5. Program Invariants

| Invariant | How It Is Protected |
|---|---|
| One logical event per source event/version in fixture | Canonical event ID map; same-ID different payload → conflict. |
| Dedupe does not erase source errors | E04 retains QTY finding; E01 retry does not multiply order. |
| Amounts are never silently altered | `nodeAmounts` retains raw/stage/norm/enrich for reconciliation. |
| Graph validity | Rejects missing endpoints, self-edges, duplicate exact edges, and cycles via DAG topological order. |
| Multi-parent lineage | Enriched row has normalized parent and matched reference parent. |
| Shared reference not counted as multiple nodes | R01 is a single node with two edges to A01/A04. |
| Blast radius preserved per source | `E03` reaches four downstream nodes; distinct `Set` maintained. |
| Test oracle checks beyond counts | Exact comparison of `Finding(findingId,node,rule,reason)`. |
| Exact money arithmetic | `BigDecimal`, never `double` for monetary comparisons. |

**Do not duplicate reference nodes just because a customer has two orders:** `R01→A01` and `R01→A04` are **two valid dependency edges** from the same reference node, not graph duplication.

### 8.6. Boundary Between Java Code and Real JSON Data

This code represents **already-accepted raw payloads** as records, so it does not handle:

- Raw JSON syntax errors, duplicate object keys, malformed encodings.
- Null/missing/wrong-type quantities; `int` cannot represent absence.
- Multi-tenant event ID collisions or v1/v2 event revisions sharing a business key.
- Time-travel snapshots, source watermarks, CDC retractions/compensations, and temporal reference joins.
- Durable checkpoints, database transactions, or exactly-once effect/notification outboxes.
- PII masking, access controls, raw evidence retention, or external replay execution.

In production, add parsing/schema validation and event identities scoped by `(source,tenant,event_id,event_version)`; when payloads flow to multiple targets, capture edges for **each committed output**, not merely pipeline design claims. Never treat `Map.equals` on records as proof of byte-for-byte JSON identity; parsers normalize representations, so use raw digests/canonical semantics and immutable source refs per contract.

### 8.7. What SQL–Java Parity Must Verify

Matching `delta=-90` alone is insufficient. A strong regression test checks:

```text
receipt_count=5
logical_event_count=4
verified_retry_count=1
node_ids and node_types = exact 19-member set
typed directed edges    = exact 19-member set
DAY01 unique ancestors  = 18 upstream nodes
E03 forward descendants = S03,N03,A03,DAY01
reference_matches=3 and no_match=1
FINDINGS exact (ID,node,rule,reason) = 4 records
raw_total=380,diagnostic_total=290,delta=-90
```

Two implementations that both count 19 edges yet link `R02→A02` instead of `R02→A03` **fail parity** because provenance changed. Two implementations that both return 290 yet one errs on E03 and the other on E04 also **fail**. Parity requires matching **entity identities, stage values, evidence, and edge semantics**.

## 9. Designing a Lineage Ledger Usable for Production Investigations

### 9.1. Why Multiple Tables Are Needed Instead of a Path String

A field like `origin_path='/raw/orders/E03'` cannot capture:

- Which **version** of source event E03, which raw bytes, and which code/rules ran?
- Outputs having **multiple parents** from joins, references, and aggregations.
- A source contributing to **multiple outputs** or being filtered out with a reason.
- Which **reference as-of** the lookup used?
- Which expression, rounding/scale, and currency computed `amount`?
- When corrected source events or transform logic changed, which output version committed?

A minimal architecture separates:

1. **Lineage node ledger:** existing data/row/result versions or decision nodes.
2. **Lineage edge ledger:** verified parent→child relationships per committed execution.
3. **Field derivation ledger:** input fields and expressions producing an output field.
4. **Execution manifest:** expected inputs/outputs, source offsets, rule/transform versions, as-of cutoffs.
5. **DQ finding ledger:** rule outcome, target node, evidence, and classification.
6. **Correction/replay ledger:** before/after versions, replaced materializations, compensations, and approvals.

**Never create a relation edge for an unmatched source**: an unmatched C-99 lookup is recorded as a `LOOKUP_NO_MATCH` decision with reference snapshot ID/cutoff, not an edge from a fabricated reference row.

### 9.2. Illustrative PostgreSQL Schema for a Row-Level Graph

The DDL below is a **reference design**, not required to run the earlier `WITH VALUES` examples. It assumes each reference node is recorded within **execution scope** as an alias for an immutable reference snapshot row; production may maintain a global node namespace and separate authorization model.

```sql
CREATE TABLE dq_lineage_nodes (
    environment          text NOT NULL,
    tenant_id            text NOT NULL,
    execution_run_id     text NOT NULL,
    node_id              text NOT NULL,
    node_type            text NOT NULL,
    dataset_id           text NOT NULL,
    snapshot_ref         text NOT NULL,
    schema_version       text NOT NULL,
    entity_key_digest    text,
    source_event_version text,
    event_time           timestamptz,
    committed_at         timestamptz NOT NULL,
    PRIMARY KEY (
        environment,tenant_id,execution_run_id,node_id
    )
);

CREATE TABLE dq_lineage_edges (
    environment         text NOT NULL,
    tenant_id           text NOT NULL,
    execution_run_id    text NOT NULL,
    parent_node_id      text NOT NULL,
    child_node_id       text NOT NULL,
    edge_kind           text NOT NULL,
    transform_version   text,
    expression_ref      text,
    evidence_ref        text,
    committed_at        timestamptz NOT NULL,
    PRIMARY KEY (
        environment,tenant_id,execution_run_id,
        parent_node_id,child_node_id,edge_kind
    ),
    FOREIGN KEY (
        environment,tenant_id,execution_run_id,parent_node_id
    ) REFERENCES dq_lineage_nodes (
        environment,tenant_id,execution_run_id,node_id
    ),
    FOREIGN KEY (
        environment,tenant_id,execution_run_id,child_node_id
    ) REFERENCES dq_lineage_nodes (
        environment,tenant_id,execution_run_id,node_id
    ),
    CHECK (parent_node_id <> child_node_id)
);

CREATE TABLE dq_field_derivations (
    environment          text NOT NULL,
    tenant_id            text NOT NULL,
    execution_run_id     text NOT NULL,
    output_node_id       text NOT NULL,
    output_field_pointer text NOT NULL,
    input_node_id        text NOT NULL,
    input_field_pointer  text NOT NULL,
    expression_ref       text NOT NULL,
    expression_version   text NOT NULL,
    transform_config_ref text,
    PRIMARY KEY (
        environment,tenant_id,execution_run_id,
        output_node_id,output_field_pointer,
        input_node_id,input_field_pointer,
        expression_ref,expression_version
    )
);
```

**DDL limitations:** foreign keys on the edge ledger protect node endpoints, yet **do not enforce DAG/acyclic structure, reference temporal correctness, tenant authorization, retention, or completeness**. `dq_field_derivations` needs additional foreign keys/validation if deployed for real. These primary keys represent **one uniqueness choice**; if an expression references multiple dependency instances of the same field node, add a stable dependency ID rather than silently merging distinct edges.

### 9.3. Binding Field Lineage Accurately to E03's Amount

Example field derivations:

| Output | Field | Input | Field | Expression / stage |
|---|---|---|---|---|
| S03 | `/declaredTotal` | E03 | `/declaredTotal` | `COPY-v1` |
| N03 | `/amount` | S03 | `/declaredTotal` | `NORM-v2`, **bug injected** |
| A03 | `/amount` | N03 | `/amount` | `ENRICH-v1`, preserve amount |
| DAY01 | `/totalAmount` | A01 | `/amount` | `SUM-v1` |
| DAY01 | `/totalAmount` | A02 | `/amount` | `SUM-v1` |
| DAY01 | `/totalAmount` | A03 | `/amount` | `SUM-v1` |
| DAY01 | `/totalAmount` | A04 | `/amount` | `SUM-v1` |

For `N03.amount`, field lineage points to **S03.declaredTotal**, not reference R02: customer lookup in A03 **does not compute amount** in the fixture's contract. This keeps the **candidate cause hypothesis set on the right field**. If a transform used a regional shipping fee from reference R02 to compute amount, then R02 **must** appear in amount's field derivations.

A computed field may depend on multiple inputs:

```text
line_total = quantity * unit_price
input dependencies:
  /quantity
  /unitPrice
output:
  /lineTotal
formula version:
  PRICE_MULTIPLY-v3, scale and rounding policy
```

Do not store only `expression_text` when real code uses a different Java UDF/version/config; capture build ID/digest, entrypoint, versioned config, and input/output snapshots.

### 9.4. Lineage for Filters, Quarantines, and Dropped Rows

A pipeline might reject E04 for `quantity=0`. If nothing is recorded after source, investigators see E04 **vanish** and must guess between ingestion failure and filtering. Better design:

```text
E04 (source event)
  -> S04 (staged)
  -> DQ-REJECT-04 (FILTER_DECISION,
                   rule=DQ-QTY-v1,
                   reason=NON_POSITIVE_QUANTITY)
  -> quarantine_ref / rejected_rows_manifest
```

This is a **different production-policy graph** from the golden diagnostic graph, where E04 still feeds into the diagnostic aggregate for reconciliation. **Do not add `DQ-REJECT-04` to the 19 nodes** when checking golden dataset results; always select the matching execution/run/snapshot.

To prove full conservation:

\[
\mathrm{IngestedLogicalRows}
=\mathrm{AcceptedRows}
+\mathrm{RejectedRows}
+\mathrm{HeldRows}
+\mathrm{DeferredRows}
\]

provided states are **mutually exclusive at a cutoff** and each logical row is counted once. If a row was quarantined, replayed, and accepted, use the current snapshot/status or **versioned event history**, never counting it twice in a single partition of the equation.

### 9.5. Reference As-Of Must Be Attached to the Edge

Customer C-01 might be ACTIVE today yet INACTIVE at the event time of an older order. Enrichment must record:

```text
lookup_key=C-01
reference_dataset=CUSTOMERS
reference_snapshot=CUSTOMERS-snap-v1
lookup_as_of=2026-12-09T10:00:00Z
validity_predicate=valid_from <= as_of < valid_to
matched_ref_node=R01
join_cardinality=ONE_MATCH
```

When sources receive historical corrections or reference tables are **slowly changing dimensions (SCD Type 2)**, lookups must apply **valid-time intervals** and matching snapshot/transaction times. Never query today's customer table to replay yesterday's committed execution and treat discrepancies as bugs.

**If two reference rows match the same key/as-of** when the contract requires one, that is a `REFERENCE_CARDINALITY_BREACH` capable of multiplying rows/amounts. Never pick an arbitrary row via `LIMIT 1` to "fix" statistics artificially.

### 9.6. Indexing, Partitioning, and Retention

Record-level lineage can grow huge. Minimum strategies:

- Partition ledgers by `environment,tenant,time/run` if needed while keeping ancestor traversal across run IDs/cutoffs intact.
- Index by `(execution_run_id,child_node_id)` for backward traces and `(execution_run_id,parent_node_id)` for forward traces.
- Store digests/source refs for raw payloads rather than duplicating full PII on every edge.
- Enforce explicit retention tiers across graph metadata, raw input snapshots, field-value evidence, and downstream artifacts.
- When raw data expires per retention, record `EVIDENCE_UNAVAILABLE` and RCA confidence; never fabricate raw values from remaining outputs.
- Keep build/config/rule versions immutable, and review migrations that alter fingerprints or node identities.

**Graph metadata is not public by default:** tenant IDs, business keys, file paths, topic names, temporal patterns, and dependency graphs can leak internal or personal details. Apply tokenized IDs, ACLs, and access audits appropriately.

## 10. CDC, Corrections, Late Arrivals, and Safe Replay

### 10.1. Same-Event Retries Differ from Source Corrections

| Scenario | Identity / Version | Meaning | Lineage Handling |
|---|---|---|---|
| Receipt-05 retries identical E01/v1 payload. | Same event ID/version/digest. | Delivery duplicate. | Do not create a new logical event or double-add amount; log receipt audit. |
| E03/v2 has different value from E03/v1. | New source revision/CDC LSN. | Valid source correction if verified. | Create new source node/revision, re-evaluate downstream. |
| NORM-v3 replaces NORM-v2 on same E03/v1. | New transform build/run version. | Reprocessing same input via new code. | Create new N03 output revision and correction materialization. |
| Same E03/v1/digest label yet different raw bytes. | Identity collision/conflict. | Data integrity incident. | Quarantine; do not arbitrarily pick the "newer" one. |
| E03 has old source event time yet arrives late. | Late delivery by event time, distinct logical event. | Backfill/correction window. | Add/reconcile window per watermark/manifest, never drop silently. |
| Valid E03 DELETE/tombstone. | CDC deletion with source and version. | Retract contribution from current aggregate. | Retain historical lineage, subtract/recompute current state at proper version. |

Never use `received_at` or `processing_time` as the sole revision ordering when the source provides CDC sequences/LSNs. A slow worker can commit an older revision **after** a newer revision; sinks need a **monotonic version gate** to block overwrites.

### 10.2. Fixing a Transform Bug While Keeping the Source Fixed

On the golden fixture:

```text
Input:
  E03/v1 raw declared=100
  S03/v1 staged declared=100

Old execution:
  NORM-v2 → N03/v1 amount=10
  DAY01/v1 observed=290

Corrected execution:
  NORM-v3 → N03/v2 amount=100
  DAY01/v2 observed=380

Change to E03 contribution:
  new 100 - old 10 = +90

Change to diagnostic aggregate:
  new 380 - old 290 = +90
```

Record a **new output snapshot / materialization version** and `supersedes` links `N03/v1→N03/v2` and `DAY01/v1→DAY01/v2`. In the current view, use only the new contribution; never `SUM(old+new)`. If v1 results were already sent downstream, apply **version-aware upserts or compensating adjustments** with stable operation IDs—never replay blindly and inflate sales.

**Business gate scope still fails:** E04 quantity 0 and E02 C-99 still lack valid reference. Moving the total from 290 to 380 proves the **stage mismatch** in the fixture was fixed, without making all records publish-ready.

### 10.3. Source Correction Changing Amount Simultaneously

In a **separate, independent scenario**, suppose source E03/v2 updates unit price 50→55 and declared total 100→110. Running through fixed NORM-v3:

```text
Old current contribution from NORM-v2: 10
New source E03/v2 declaredTotal:       110
New normalized amount under v3:       110
Replacement delta:                    +100
New diagnostic total:                 290 + 100 = 390
New source control total:             200+80+110+0 = 390
```

**Never mix both scenarios** and claim deltas of +90 and +100 simultaneously for a single event. Explicitly state which input revision and transform version represent the **current authorized state**. In changelog/upsert streams, an updated correction typically requires retracting the old contribution before adding the new one, or recomputing the aggregate; append-only sums are unsafe.

### 10.4. Event-Time Lateness and Source Completeness

Suppose the source manifest expects **5 logical order IDs**, yet only 4 have been observed:

```text
manifest_expected=5
observed_distinct=4
coverage=4/5=80%
missing_expected_id=O-1005
```

You cannot declare `DAY01` the final daily total if the window is not final and the fifth order has not arrived. This is an **extended hypothetical scenario**, leaving the four-event golden fixture unchanged. Observe:

- Manifest or producer sequence/expected counts per partition and cutoff.
- Event-time watermark + allowed lateness policy.
- Ingestion and rule-evaluation coverage at matching identity/window.
- Late arrival and correction/retraction semantics.
- Source restart/cursor/checkpoint state and sink commit version.

**A watermark is merely an event-time progress signal**, not proof that all expected IDs arrived. If the source sends nothing, `invalid_n=0` does not mean completeness PASSED. Raise operational alert `SOURCE_COVERAGE_MISSING` instead of silently modifying totals.

### 10.5. Commit Ordering and Fencing

A common failover bug:

```text
worker-A owns E03/v1 transform NORM-v2
worker-B takes over and commits E03/v1 with NORM-v3
worker-A wakes and writes old N03 amount=10 after new amount=100
```

If the sink uses "last write wins" by processing timestamp, the stale revision overwrites the right one. To prevent this:

1. Use `lease/writer_epoch` or fencing tokens.
2. Enforce domain-level version comparisons: input snapshot, transform build, materialization revision.
3. Commit outputs + lineage edges + DQ results via an **atomic transaction/outbox pattern** or bounded reconciliation.
4. Publish a materialization only once input/reference/transform versions are verified.
5. Make replays of the same event/version/operation ID idempotent.
6. When duplicate commits or stale writers occur, preserve evidence and raise an operational incident.

**An in-memory dedup cache cannot prove end-to-end exactly-once processing.** On restart, the cache disappears; sinks need unique keys, snapshots, and idempotent operations.

### 10.6. Source and Output Lineage Need Two Time Dimensions

In systems with corrections/history, a **bitemporal** model may be needed:

- **Valid time:** when a value is true in business reality.
- **System/transaction time:** when the system recorded that version.

For example, customer reference C-02 had an old region until 12/09, corrected on 12/10 via a backdated update. A report built on 12/09 needs **data as known then** and **data valid at event time**. Querying only current tables by a single timestamp leaves RCA unable to explain why yesterday's report showed a different region.

Record source/target snapshot refs, valid-time boundaries, commit/revision timestamps, and reference versions; when history is absent, document the **evidence gap**.

### 10.7. Materialized Current, History, and Lineage Do Not Share One Grain

```text
source_event_history:
  E03/v1, E03/v2

execution_history:
  N03 under NORM-v2, N03 under NORM-v3

materialized_current:
  one effective N03 contribution (authorized revision)

lineage_history:
  both input→output versioned chains,
  plus supersession/retraction edges
```

Querying from `DAY01/v1` must reveal N03/v1 and build v2; querying from `DAY01/v2` must reveal N03/v2 and build v3. Collapsing both versions into one unversioned node `N03` mixes bug and fix effects, making RCA non-reproducible.

## 11. Lineage for Filter, Join, Aggregate, and Quality Decisions

### 11.1. Not Every Source Input Contributes to Output

A row may follow:

```text
SOURCE
  -> PARSE_OK
  -> SCHEMA_FAIL
  -> QUARANTINE
  -> NO_PUBLISH
```

If edges exist only for **published rows**, backward traces from reports miss excluded rows. That suffices for summing present numeric contributors, yet fails to answer **"why did source have 100 rows while report has 97?"**. Add a **filter/exclusion decision ledger** to explain the 3 missing rows.

Distinguish:

| Category | Lineage |
|---|---|
| **Included rows** | Contribution edge to output. |
| **Rejected rows** | Reject/quarantine decision edge, no amount contribution. |
| **Deferred rows** | Awaiting reference/source/late-data cutoff, unpublished. |
| **Unintentionally dropped rows** | No decision/evidence explaining absence; source→output coverage gap. |

Never call a row absent from output "validly rejected" without a rejected-row ledger or complete manifest proving it.

### 11.2. Join Fan-Out Can Skew Totals Without Bad Arithmetic

Suppose reference C-01 accidentally has two simultaneously effective entries. On join:

```text
N01 amount=200
  -> A01a amount=200 with R01a
  -> A01b amount=200 with R01b
```

If the aggregate SUMs both A01a and A01b, the value **doubles**. Lineage reveals one normalized row spawning **two enriched children**; check `join_cardinality_expected=1`, actual 2. Looking solely at diagnostic totals and query plans without edge/row mapping can mislead investigators into blaming "duplicate source orders".

A check:

\[
\mathrm{JoinFanoutFactor}
=\frac{\text{output joined rows}}
{\text{eligible input rows}}
\]

is meaningful only when inputs/outputs share **grain, window, and policy** with no legitimate one-to-many joins. In the fixture, normalized 4 → enriched 4 gives factor 1, yet there are only 3 `REFERENCE_LOOKUP` edges because A02 **did not match**, not because a row was dropped. **A join factor of 1 does not prove 100% lookup coverage.**

### 11.3. Aggregate Lineage and Weighted Contributions

For `SUM(amount)`, each contributing row carries weight 1 in the example. For `AVG`, ratios, weighted scores, dedups, or window aggregates:

- You cannot directly sum ancestor values to infer output.
- You must know the **measure expression** and denominator.
- A single row may contribute to both numerator and denominator.
- Aggregation may use DISTINCT, filters, quantiles, or non-linear functions.
- An upstream change can alter both group membership and contribution weight.

For example, completeness rate:

\[
\mathrm{CompletenessRate}
=\frac{\mathrm{recordsWithRequiredField}}
{\mathrm{recordsExpected}}.
\]

If the expected source manifest is missing, lineage of the numerator alone cannot determine the denominator. When RCA sees 95% completeness, inspect both **records present in tables** and **expected records absent from tables**—two distinct sources of evidence.

### 11.4. Quality Findings Are Metadata on Nodes, Not Automatic Root Causes

Findings link as:

```text
F-QTY-04 targets E04
F-REF-02 targets A02
F-NORM-03 targets N03
F-DAY-01 targets DAY01
```

Causal hypothesis:

```text
NORM-v2 defect
  -> N03 amount diverged from S03
  -> A03 preserved incorrect amount
  -> DAY01 SUM used incorrect contribution
  -> F-DAY-01 downstream mismatch
```

This is a **testable causal hypothesis** verifiable via replay/counterfactuals. It does **not** make F-DAY-01 and F-NORM-03 the same finding ID, because rule, impacted node, and grain differ. An RCA can group two findings under one causal chain while retaining both for audit and consumer impact.

### 11.5. Syntactically Valid Data Is Not Automatically Business-Accurate

| DATA_QUALITY Dimension | Example Finding | How Lineage Helps |
|---|---|---|
| **Completeness** | An expected order never arrives. | Manifest/producer sequences, ingest stages, missing-window decisions. |
| **Validity** | E04 quantity 0. | Trace source field and schema/rule version rather than blaming aggregate. |
| **Accuracy** | Normalized amount disagrees with authoritative/calculated expected. | Trace input, reference/expression/as-of, and counterfactuals. |
| **Consistency** | DAY01 290 vs. source control 380. | Stage-by-stage reconciliation and exact contribution edges. |
| **Uniqueness** | Same business order multiplied by retries or joins. | Separate receipt/event/business keys, cardinality/edges. |
| **Timeliness** | Source E03 arrives too late or publishes stale. | Source event time→ingest→transform→commit timestamps and cutoffs. |

**Data lineage alone cannot prove every dimension passes.** Lineage describes derivation/provenance; quality assessment requires rules, populations, authorities, ground truth, and thresholds.

## 12. Measuring Lineage Quality and Setting Quality Gates

### 12.1. A Lineage System Can Also Produce Faulty Data

If a pipeline computes E01..E04 accurately yet forgets to emit edge `S03→N03`, report DAY01 still computes 290, yet investigators can no longer prove N03 came from S03. Monitor **lineage metadata quality**:

| Dimension | Control | Consequence If Failed |
|---|---|---|
| **Completeness** | Expected nodes/edges/field derivations vs. committed lineage. | Broken traces, false "unaffected" claims in blast radius. |
| **Validity** | Node/edge types, schemas/IDs/versions, source/target FKs. | Uninterpretable graphs or failing traversals. |
| **Accuracy** | Edges match actual runtime dependencies; source snapshot digests. | Phantom paths, misdirected investigations. |
| **Consistency** | Edge directions, stage run IDs, tenant/snapshot scope, acyclic. | Graph contradicts actual execution. |
| **Uniqueness** | Unique event/version/node/edge identities, verified dedup. | Multiplied or lost source contributions. |
| **Timeliness** | Edges/findings commit promptly with output and meet retention SLA. | Lineage unavailable when an incident strikes. |

A catalog stating "table A uses table B" does not guarantee **row-level lineage coverage**. If a connector only supports dataset granularity, mark `LINEAGE_GRANULARITY=DATASET`; never claim exact row-level ancestor sets without instrumentation.

### 12.2. Control Totals of the Golden Dataset

| Metric / grain | Expected numerator/denominator | Value |
|---|---|---:|
| Verified source receipt surplus | `1 / 5 physical receipts` | 20% of receipts are confirmed redeliveries. |
| Staging materialization coverage | `4 staged logical orders / 4 canonical source orders` | **100%**. |
| Normalization materialization coverage | `4 normalized rows / 4 expected staged rows` | **100%**. |
| Enrichment row continuity | `4 enriched rows / 4 normalized rows` | **100%**. |
| Aggregate contributor edge coverage | `4 recorded contribution edges / 4 expected input rows` | **100%**. |
| Reference match coverage | `3 matched enriched rows / 4 eligible lookups` | **75%**. |
| Reference no-match rate | `1 unmatched / 4 eligible lookups` | **25%**. |
| Amount preservation failure | `1 mismatch / 4 evaluated normalization rows` | **25%**. |
| Node capture (fixture manifest) | `19 committed nodes / 19 expected nodes` | **100%**. |
| Edge capture (fixture manifest) | `19 committed edges / 19 expected edges` | **100%**. |

All **denominators belong to the golden test**. Never claim "100% lineage completeness in production" merely from 19/19 in the fixture; you need real manifest/commit inventories, sampling, instrumentation coverage, and detectors for **unemitted** outputs.

**75% reference match coverage does not mean 75% lineage edge coverage**: A02 intentionally has no reference match, yet if it records a **failed lookup decision** with the right snapshot/cutoff, lineage is descriptively complete. Conversely, failing to record `LOOKUP_NO_MATCH` can leave data nodes at 19/19 while forensic evidence is missing.

### 12.3. Root-Cause Attribution Metrics Do Not Come Automatically from the Graph

Operational metrics:

```text
incidents_with_reproducible_source_snapshot / incidents_reviewed
findings_with_complete_upstream_trace / applicable_findings
source_to_output_reconciliation_passes / assessed_populations
verified_root_causes / root_cause_investigations_closed
unresolved_reference_dependencies / expected_reference_lookups
time_to_identify_first_divergent_stage
time_to_reproduce_with_original_build
time_to_approved_fix_and_reprocessing
downstream_impacts_with_owner_ack / affected_consumers
```

Never label `F-DAY-01 linked to F-NORM-03` as "verified root cause" before reproducing the NORM-v2 step. **Lineage-linked findings** and **verified causality** are different evidence tiers; multiple plausible causes may exist.

### 12.4. Four Coverage Metrics to Report Separately

1. **Source presence coverage:** expected logical events from manifest vs. ingested logical events.
2. **Evaluation coverage:** eligible records/rules vs. actually evaluated, separating NOT_EVALUATED.
3. **Data lineage capture coverage:** expected committed dependency edges vs. observed edges by stage/run.
4. **Diagnostic evidence coverage:** findings having complete source/ref/config versions, values/hashes, and reproduction eligibility.

A pipeline with `100% evaluation coverage` yet `60% lineage capture coverage` still detects defects, yet struggles to investigate them. Conversely, a 100% graph proves neither business accuracy if rules or authoritative references are missing.

### 12.5. Quality Gates by Stage

| Gate | Illustrative Condition | On Failure |
|---|---|---|
| `SOURCE_MANIFEST_GATE` | Exact event identities/versions, expected presence/cutoff. | HOLD unknown population, alert ingestion gap. |
| `RAW_SCHEMA_GATE` | Parse/type/required/uniqueness, durable raw snapshot. | Quarantine raw defect, never invent downstream values. |
| `STAGING_IDENTITY_GATE` | 1:1 source→stage mapping per contract, no retry multiplication. | Stop/reconcile duplicate or missing rows. |
| `NORMALIZATION_INVARIANT_GATE` | Amount preserved or transform formula+reference accurate. | F-NORM-03; block derived data. |
| `REFERENCE_ASOF_GATE` | Complete snapshot, valid match cardinality/temporal range. | NOT_EVALUATED or FAIL reference per evidence. |
| `AGGREGATE_CONTROL_GATE` | Expected contributor set, sum/denominator invariants. | F-DAY-01; never publish diagnostic total as clean. |
| `LINEAGE_INTEGRITY_GATE` | Nodes/edges complete, properly scoped, acyclic. | Flag RCA trace incomplete, raise operational alert. |
| `PUBLICATION_GATE` | Critical DQ rules pass or scoped approved exception. | HOLD/quarantine/review, never auto-PASS. |

In the fixture, the **publication gate fails** for high-quality output requirements: F-QTY-04/F-REF-02/F-NORM-03 still require handling (F-DAY-01 is a downstream symptom). The lesson uses the aggregate purely for **investigation**.

### 12.6. A Pipeline with Incomplete Lineage Must Still Alert

Suppose source E03 is present and N03 amount 10 is present, yet `S03→N03` was dropped by an instrumentation failure:

```text
source=E03/v1
downstream=N03/v1
expected_edge=S03->N03
observed_edge=ABSENT
lineage_coverage=INCOMPLETE
RCA_confidence=LIMITED
```

Never say "E03 does not affect N03" just because the graph lacks an edge. **An absent recorded edge can mean missing instrumentation**, not proof of independence. In blast-radius analysis, scopes lacking lineage require **conservative fallback** (catalog-level dependencies, code inspection, owner review) and explicit uncertainty labels.

### 12.7. Evidence/Privacy: Sensitive Data Resides in Metadata Too

Lineage fields can expose:

- Customer IDs, order IDs, internal dataset/tenant names.
- Business workflows, vendor/partner names, temporal behaviors.
- Reference table keys, masked field values, source object locations.
- Secret-bearing config paths, trace logs, account IDs.
- Source event versions/snapshots linkable to individuals.

Principles:

1. Use **opaque IDs/digests** in dashboards; store raw references in a secure evidence store.
2. Enforce tenant isolation/RBAC/ABAC and audit graph access.
3. Never print raw PII into notifications, tickets, screenshots, or lesson/test fixtures.
4. Retain field values strictly as needed for reconciliation, with redaction/minimization.
5. Align lineage retention with source retention/deletion obligations.
6. Never attempt to reconstruct legally deleted data merely because hashes/IDs remain in the graph.

**Checksums detect inconsistencies**, yet never prove source trustworthiness, replace signatures/authorization, or bypass access controls.

## 13. Runbook for Investigating a Quality Alert Using Lineage

### 13.1. Receiving an Incident and Locking Initial Context

An alert sufficient to open an investigation should provide:

```text
incident_id / finding_id
environment,tenant,dataset,source
rule_id + rule_version + dimension
window_start/end + evaluated_at + cutoff
observed value + expected/control value
expected_count + assessed_count + excluded_count
output materialization ID + snapshot/version
source manifest / raw evidence reference
current severity + consumer impact
owner and runbook version
```

If vital source/snapshot metadata is missing, prioritize **restoring evidence** or isolating the operational issue. Never treat a mismatched total report alone as sufficient proof the upstream data provider is at fault.

### 13.2. Runbook for DAY01=290 Instead of 380

| Step | Concrete Action | Golden Evidence |
|---:|---|---|
| 1 | Confirm identical tenant/day/currency/selection policy. | `training`, 2026-12-09, diagnostic scope 4 rows. |
| 2 | Verify source completeness and deduplication. | 5 receipts → 4 logical E01–E04, E01 retry. |
| 3 | Locate output materialization/result version. | DAY01, SUM of A01–A04. |
| 4 | Traverse backwards to all contributors. | 19 distinct reachable nodes including DAY01. |
| 5 | Reconcile totals at every stage. | Raw 380, staging 380, normalized 290, enriched 290. |
| 6 | Reconcile per order by identity. | E03/S03=100, N03=10; delta −90. |
| 7 | Inspect transform deployment/config/replay. | NORM-v2 fault-injected in fixture; needs verification in real systems. |
| 8 | Check independent issues. | E02 C-99 no-match, E04 qty 0; neither directly explains −90 delta. |
| 9 | Rerun NORM-v3 on the same source snapshot. | N03=100, DAY01 diagnostic=380. |
| 10 | Check all critical quality gates before publishing. | E02/E04 still FAIL; keep HOLD. |
| 11 | Forward impact + correction. | N03→A03→DAY01, versioned materializations. |
| 12 | Document RCA and preventive controls. | Root causal mechanism, scope, affected consumers, invariant tests. |

### 13.3. Separating Causes, Contributing Factors, and Symptoms

```text
Symptom:
  DAILY_TOTAL_RECONCILIATION FAIL at DAY01
  observed=290,control=380,delta=-90

Localization:
  E03 amount divergence at S03→N03

Candidate root cause:
  NORM-v2 incorrectly scales E03 amount by factor 1/10

Evidence to verify:
  immutable code/build/config + stage inputs/outputs
  independent replay (same snapshot) reproduces 100→10
  corrected v3 replay yields 100 and diagnostic sum 380

Other independent findings:
  E04 quantity 0 in source
  E02 customer C-99 no-match under complete ref fixture

Publication decision:
  HOLD until all critical issues addressed/approved
```

**F-DAY-01 and F-NORM-03** belong to one causal chain, yet remain two findings on two nodes. **F-QTY-04** and **F-REF-02** will not be resolved by deploying NORM-v3; they require separate sources/owners/rules.

### 13.4. When Only Lineage Metadata Exists Without Raw Values

If the raw snapshot expired past retention yet you retain:

```text
E03 -> S03 -> N03 -> A03 -> DAY01
NORM-v2 build digest
source_event_digest
field-level metadata
```

then you know the **dependency path** yet might not reproduce `E03=100`. Steps:

1. Record `RAW_EVIDENCE_UNAVAILABLE` and the retention reason.
2. Check source manifests, approved snapshots, and audit logs within permission limits.
3. If the source-of-truth still exists, request a snapshot/replay via authorized processes.
4. If no evidence remains, lower RCA confidence; never hallucinate raw values.
5. Synthetic bug-reproduction tests may be added, yet **synthetic tests do not substitute for real incident evidence**.

### 13.5. When One Ancestor Has Hundreds of Downstream Consumers

If forward impact from E03 in production reaches hundreds of reports:

- Prioritize consumers by business criticality, external publication, and finance/regulatory impact.
- Group by output materialization/version and shared dependencies to avoid duplicate tickets.
- List **known affected**, **potentially affected**, and **unknown due to lineage gaps**.
- Record owner acknowledgments prior to replay/correction.
- Use idempotent updates or compensating events to avoid double-counting.
- Enforce authorized access for PII/tenant evidence; never merge raw data across tenants into one alert.

Do not equate **downstream dependency reachability** with **actual changed records**; calculate deltas using exact expressions and source revisions.

### 13.6. When Reference Fails to Match Yet Source Claims "Customer Is Real"

For C-99:

1. Verify raw keys did not suffer trimming, case, or Unicode mapping errors.
2. Verify reference dataset, snapshot, effective time, and tenant scope.
3. Verify the reference manifest committed completely.
4. Check SCD temporal joins and duplicate reference keys.
5. If the reference is unready, transition the rule from FAIL to `NOT_EVALUATED` per semantics and await retry.
6. If the reference is complete and truly lacks the key, route to source correction/owner—never fabricate a customer row to make FK PASS.

A referential integrity failure can stem from a faulty source key **or** missing/stale reference ETL. Both branches' lineage and cutoffs distinguish the cause; an anti-join alone cannot.

### 13.7. When Row Counts Unexpectedly Grow After a Join

If normalized has 4 rows yet enriched has 6:

- Check join keys and reference uniqueness per tenant/as-of.
- Inspect `N01→A01a,A01b` to isolate multiplication and check reference duplicates.
- Compare `count(distinct source_event_id)` against total joined rows.
- Check filter/currency/rule policies to prevent a row contributing twice against contract.
- Quarantine/disable publication until cardinality is explained.
- Tag `JOIN_CARDINALITY_BREACH` at the join stage rather than blaming the source for "having 6 orders".

If a many-to-many join is **business-valid**, apply defined aggregation/deduplication policies at the target grain; a factor >1 is not automatically a bug.

### 13.8. When Values Are Fixed Yet the Alert Remains Open

Fixing N03 via NORM-v3 while `F-DAY-01` remains FAIL may occur because:

- Materialized DAY01 has not refreshed/backfilled.
- Replay ran yet the sink appended both old and new contributions.
- A consumer is reading a stale cache or old snapshot.
- Reference joins/filters changed the eligible row set post-update.
- The rule monitor evaluates a different window or uses an old source cutoff.
- Downstream corrections retried/rolled back or a stale writer overwrote them.

Using lineage and output version IDs, identify **the exact node/snapshot the consumer actually reads**, not merely the newest row in an intermediate table. Close incidents when **consumer-observable outputs** and quality gates pass, not simply upon merging a patch.

### 13.9. Auditable RCA Conclusion Template

```text
Incident: RCA-DAY01-EXAMPLE
Status: VERIFIED_IN_SYNTHETIC_FIXTURE
Scope: training / 2026-12-09 / diagnostic aggregate
Finding: F-DAY-01, observed 290 vs source-control 380
Trace: E03/v1→S03→N03(NORM-v2)→A03→DAY01
First divergent boundary: S03=100 -> N03=10
Delta: -90
Cause hypothesis: defective amount scaling in NORM-v2
Verification: replay input snapshot using corrected NORM-v3
Corrected diagnostic total: 380
Independent open findings: F-QTY-04, F-REF-02
Publication: HOLD pending additional DQ decisions
Lineage gaps: none within 19-node example
Owners: source, transform, DQ and consumer as assigned
Artifacts: source, reference, code and output snapshot refs
```

**Never use `VERIFIED_IN_SYNTHETIC_FIXTURE` to imply a production incident is proven.** In real operations, mark `VERIFIED` only when evidence, replays, and owner reviews satisfy organizational policy.

## 14. Practice Exercises

All exercises use the golden dataset from Section 5—comprising **E01..E04, receipt-01..05, reference R01/R02, staging S01..S04, normalization N01..N04, enrichment A01..A04, and DAY01**—unless stated otherwise. Modifications in individual questions are **independent**, not cumulative; answers must specify **grain, version, time/cutoff, rule, and evidence**. Never use real production data.

### Exercise 1 — Identifying Lineage and Evidence

1. Distinguish dataset-level, column-level, row-level, and operation/control lineage, giving one concrete example of each from the golden dataset.
2. For the faulty DAY01 report, what question does backward tracing answer? What question does forward tracing from E03 answer?
3. Why is `DAY01→E03` in a diagram insufficient to call E03 the root cause?
4. What do `N03.amount=10` and `S03.declaredTotal=100` allow concluding, and what is still missing to prove NORM-v2 code is the cause?
5. Why can customer reference R01 be an ancestor of DAY01 without **directly** generating amounts?
6. What does a table-level diagram `A→B→C` lack to prove order O-1003 flowed into C?
7. How should a graph with a cycle `A→B→A` within the same version/run be handled?
8. Explain the differences between observation, localization, hypothesis, and verified cause.

### Exercise 2 — Golden Graph and Ancestors

1. How many nodes exist per stage/type and in total?
2. Count edges per type; explain why there are only 3 reference lookup edges.
3. How many distinct nodes are reachable backward from DAY01, both including and excluding the root?
4. List the six upstream source roots.
5. List the four downstream nodes of E03.
6. List distinct downstream nodes of R01 and explain why DAY01 is counted once.
7. If edge `R01→A04` is removed, how do edge/node counts and DAY01's ancestor set change?
8. If edge `S03→N03` is removed yet output N03 still exists, can you conclude E03 does not affect DAY01? Why?
9. Why shouldn't amounts across all 18 ancestor nodes be summed to compute the daily total?

### Exercise 3 — Arithmetic and Pinpointing the Causal Boundary

1. Compute raw control total, staging, normalized, enriched, and diagnostic DAY01 totals.
2. Compute the final delta and per-order deltas.
3. At which stage does a non-zero delta first appear?
4. If NORM-v3 fixes E03 amount 10→100 while source stays unchanged, compute the new diagnostic total and adjustment delta.
5. If source E03/v2 fixes declared 100→110 with a valid transform, compute the new total in this independent scenario.
6. If only F-NORM-03 is fixed, which two independent findings remain?
7. Why can total 290 come from accurate SUM arithmetic while data is still wrong?
8. If two rows err by −10 and +10 leaving the total unchanged, can the quality gate be closed?
9. Why is raw control total 380 in the example not automatically approved for publication as clean revenue?

### Exercise 4 — Source IDs, Receipts, and CDC

1. How many physical receipts and distinct logical events exist?
2. Does receipt-05 repeating E01/v1 create a second source order O-1001?
3. If receipt-05 keeps ID/version E01/v1 yet changes amount to 210, how must it be handled?
4. If E03/v2 has amount 110 due to a source correction, is it a duplicate receipt of E03/v1?
5. Why can deduplicating solely by `business order_id` drop valid corrections?
6. When stale worker-A writes N03/v1 after worker-B already wrote N03/v2, what control is needed?
7. Why is `received_at` neither business event time nor CDC revision?
8. How do you ensure corrections in aggregates **replace** old contributions rather than adding to them?

### Exercise 5 — PostgreSQL Ancestor Query

1. How many rows does `WITH RECURSIVE nodes/edges` return after `unique_ancestors`?
2. Why can `R01` appear in multiple traversal paths yet produce only one output row?
3. In the expected shortest-hops table, at which hop levels are DAY01, A03, R02, S03, and E03?
4. Why does `hop_count<32` not prove the graph is complete?
5. If a graph contains a self-edge, are foreign keys and cycle guards sufficient? What else is needed?
6. Sketch how to modify the query to start from `A03` instead of DAY01. Which ancestors should appear?
7. Which nodes does the forward E03 query return, and why does it exclude R02?
8. If the real graph stores only dataset-level relations, can you use it to claim 18 row-level ancestors?

### Exercise 6 — SQL Amount Query and Quality Oracle

1. How many finding rows does `WITH raw_orders/receipts/stage/normalized/enriched` emit, and with what reasons?
2. What are the values of `physical_receipts,logical_event_ids,verified_duplicate_receipts,identity_conflicts`?
3. Why is `reference match=3`, `unmatched=1` while `enriched_rows=4`?
4. Why does F-NORM-03 target node N03 instead of E03?
5. Why is F-DAY-01 not itself an independent cause of −90?
6. If SQL `CASE WHEN event_id='E03'` is removed, how many findings remain and what is the total?
7. If the reference fixture adds C-99 with a complete manifest, which finding disappears?
8. If the reference snapshot is incomplete, can you still report `UNKNOWN_CUSTOMER_REFERENCE` for C-99?
9. Why must the repeated stats columns across the four finding rows never be SUMmed?

### Exercise 7 — Java 17 and Parity

1. Combine both `LineageRcaDemo.java` blocks and list the control totals verified by the program.
2. Why is `Map<String,RawOrder> canonical` by event identity needed instead of creating a node per receipt?
3. What does the program do if the same E01 has a different payload?
4. Which algorithm does Java use to validate DAGs? What happens if a cycle is detected?
5. What are the cardinalities of DAY01's ancestor set and E03's downstream set (including/excluding root)?
6. If code preserves total 290 yet draws edge `R02→A02` instead of `R02→A03`, can counts look right? Does parity pass?
7. Why is `BigDecimal` suitable for checking currency instead of `double`?
8. Java uses `int quantity`. Which negative schema cases does this limit?
9. If seeds/values stay identical yet the transform build version changes, must lineage run/manifest still be updated?

### Exercise 8 — Reference Lookup, Filters, and Join Fan-Out

1. When C-99 is missing in complete `CUSTOMERS-snap-v1`, what is the outcome?
2. When the reference snapshot has not finished loading, how must the outcome differ?
3. If C-01 has two simultaneously effective reference entries, how can a join affect row counts and totals?
4. If a filter drops E04 due to quantity 0, how should lineage record that E04 was excluded intentionally?
5. With input 4, accepted 2, rejected 1, deferred 1, can conservation be concluded? Under what conditions?
6. Why does `joinFanoutFactor=1` not prove 100% reference match coverage?
7. With `AVG(amount)`, why can't you sum ancestor amounts to derive output?
8. If a reference only enriches region and is unused in amount math, does formula lineage need an edge from reference to amount?

### Exercise 9 — Metrics, Completeness, and Privacy

1. Compute source→staging, stage→normalized, normalized→enriched, and aggregate contribution coverage.
2. Compute reference match/no-match rates and amount-preservation mismatch rate.
3. Compute node/edge capture coverage **within the fixture**; can that prove production completeness?
4. If the manifest expects 5 source orders yet 4 are observed, what is source presence? Can DAY01 be marked final?
5. If a lineage graph lacks edge E03→S03 while output rows exist, does the trace prove E03 is unrelated?
6. Why can't `verified_root_causes/findings` be computed purely from node/edge counts?
7. Which metadata fields can carry sensitive information even when raw amounts are omitted?
8. Propose at least eight fields for forensic evidence without printing raw PII on dashboards.
9. Distinguish source presence, evaluation coverage, lineage capture, and diagnostic evidence coverage.

### Exercise 10 — Designing a Production Investigation

Suppose a deployment just updated `NORM-v2→v3`, a customer snapshot also changed, and late input corrections arrived. A dashboard reports a total mismatch, while runtime logs are incomplete.

1. Outline a ten-step investigation runbook in logical order.
2. Describe how to lock input/reference/transform/rule snapshots prior to replay.
3. Suppose v3 fixes the total yet a consumer still displays 290. Which additional evidence sources must be checked?
4. If a source row is rejected, how do you distinguish intentional quarantine from missing ingestion?
5. State one testable hypothesis for a join duplication defect and one falsification test.
6. What additional evidence is needed to conclude "NORM-v2 caused the **production** incident" compared to synthetic tests?
7. Design a versioned correction mechanism that avoids duplicating business effects upon replay.
8. Which fields in an RCA report should separate VERIFIED, HYPOTHESIS, and INCOMPLETE?
9. List at least three preventive controls so similar incidents do not recur.

## 15. Detailed Answers and Solutions

### 15.1. Exercise 1 — Lineage and Evidence Tiers

1. **Dataset lineage:** `raw_orders→staging→normalized→enriched→DAY01`. **Field lineage:** `S03.declaredTotal→N03.amount` via NORM-v2. **Row lineage:** `E03→S03→N03→A03→DAY01`. **Control lineage:** `DQ-AMOUNT-PRESERVATION-v1` evaluated N03 under build `NORM-v2` and the pinned source snapshot.
2. Backward trace from DAY01 identifies **dependencies that contributed to or relate to** the wrong output. Forward trace from E03 identifies **downstream outputs potentially affected** if E03 or its transform changes.
3. A dependency path only shows **E03 can influence** DAY01. It does not prove E03 is wrong: E03 could be valid, filtered out, or accurately transformed. Deltas, expression semantics, and reproduction are needed.
4. `S03=100,N03=10` proves an **amount preservation invariant was violated at normalization**. Concluding NORM-v2 caused it requires build digests/configs, code paths, lineage commits, and identical-input replays under v2/v3, ruling out source revisions or measurement mismatches.
5. R01 is C-01's reference for A01/A04; in the fixture, the join only attaches customer metadata, **excluding R01 from the SUM amount formula**. Dataset ancestor ≠ numeric contributor.
6. A table diagram `A→B→C` lacks **record IDs, executions/versions, parent-child row mappings, filters, reference as-of, and output snapshots**; you cannot infer order O-1003 specifically entered C.
7. A cycle within the same run/version can cause recursive queries to fail or loop endlessly; check self-edges, endpoints, and cycles (Kahn topological sort, recursive cycle detection), tag `INVALID_GRAPH`, and never declare the trace complete.
8. **Observation:** DAY01 is off by 90. **Localization:** S03→N03 is the first edge off by 90. **Hypothesis:** v2 scaling bug. **Verified cause:** reproducing and fixing/replaying on identical source/config proves cause and scope within verified bounds.

### 15.2. Exercise 2 — 19-Node / 19-Edge Graph

Nodes:

```text
SOURCE_ORDER          4  E01..E04
STAGING               4  S01..S04
NORMALIZED            4  N01..N04
ENRICHED              4  A01..A04
CUSTOMER_REFERENCE    2  R01,R02
DIAGNOSTIC_AGGREGATE  1  DAY01
TOTAL                19
```

Edges:

```text
COPY                      4
NORMALIZE                 4
ENRICH_BASE               4
REFERENCE_LOOKUP          3
AGGREGATE_CONTRIBUTION    4
TOTAL                    19
```

There are only 3 reference edges because A01/A04 share R01, A03 uses R02, and **A02 failed to match C-99**. Backward traversal from DAY01 reaches **19 distinct nodes including DAY01**, **18 ancestors** excluding DAY01. Six root source nodes: E01, E02, E03, E04, R01, R02.

Forward from E03, excluding root: `S03,N03,A03,DAY01` → 4. Forward from R01: `A01,A04,DAY01` → 3; DAY01 counts once in `Set DISTINCT` despite two paths.

Removing `R01→A04`: **edge count 18**, **node count 19** (R01 still exists), DAY01 ancestors **still 19 distinct nodes** because R01 still connects via A01→DAY01. Yet **an actual dependency edge is lost**, meaning the graph is incomplete and A04 loses field/reference provenance; checking ancestor cardinality alone **misses this bug**.

Removing `S03→N03`: traversal from DAY01 can no longer reach **S03 and E03** via that branch; graph ancestry output misses two nodes. That **does not prove E03 had no effect**; it may be an instrumentation gap. Do not sum amounts from 18 ancestors because E03, S03, N03, A03 are **versions** of the same row, references are not monetary transactions, and aggregate contributions are defined at A01–A04.

### 15.3. Exercise 3 — Arithmetic and Causal Boundary

\[
\begin{aligned}
\mathrm{Raw} &=200+80+100+0=380,\\
\mathrm{Staging}&=380,\\
\mathrm{Normalized}&=200+80+10+0=290,\\
\mathrm{Enriched}&=290,\\
\mathrm{DAY01}&=290,\\
\mathrm{Delta}&=290-380=\boxed{-90}.
\end{aligned}
\]

Per order delta:

| Order | Staged declared | Normalized | Delta |
|---|---:|---:|---:|
| O-1001 | 200 | 200 | 0 |
| O-1002 | 80 | 80 | 0 |
| O-1003 | 100 | **10** | **−90** |
| O-1004 | 0 | 0 | 0 |

First divergence occurs at **S03→N03**, not SUM. When fixing solely the NORM-v3 bug on identical source E03/v1: new N03=100, new DAY01=**380**, correction delta **+90**, source control remains 380.

Independent scenario **source E03/v2 declared 110** with fixed transform v3: replaces old contribution 10 with 110, correction delta **+100**; diagnostic total **390**; new source control `200+80+110+0=390`. Never add old 10 and new 110.

Fixing only F-NORM-03 (and thus F-DAY-01 once aggregate refreshes) leaves **F-QTY-04** and **F-REF-02** open. SUM 290 is accurate arithmetic on contribution inputs `200+80+10+0`, yet one contribution was wrongly transformed. If deltas −10 and +10 cancel, **row-level invariants still FAIL**—do not close the gate solely because totals match.

Raw control 380 is the **control total across all four source rows**, which includes unmatched E02 C-99 and zero-quantity E04, so it is **not yet approved revenue**. Production may require quarantine/filtering/rule decisions prior to publish.

### 15.4. Exercise 4 — Receipts/CDC

There are **5 physical receipts**, **4 logical events**, and **1 verified redelivery** (receipt-05 of E01). No second source order exists merely from E01 redelivery.

- Same E01/v1 yet declared amount 210 instead of 200 is an `IDENTITY_PAYLOAD_CONFLICT`; **do not** arbitrarily pick the last arrival by arrival time.
- E03/v2 updating to 110 is a **source revision**, not a duplicate E03/v1; handle via provenance/correction rules.
- Deduplicating solely by business order ID can drop **valid updates of the same order** or **mask duplicate source events**; use event identity/revision and check business uniqueness separately.
- Stale worker-A can be blocked via **fencing/writer epochs**, monotonic materialization versions, and idempotent commits.
- `received_at` tracks transport arrival; **event time** tracks business occurrence; **CDC LSN/revision** tracks update order. None substitutes for the others.
- Aggregate corrections must **retract/replace old contributions** or recompute output from the authoritative current snapshot, logging before/after and stable operation IDs—never append all versions and SUM.

### 15.5. Exercise 5 — PostgreSQL Recursive Trace

`unique_ancestors` returns **19 distinct rows**. `R01` has two paths `R01→A01→DAY01` and `R01→A04→DAY01`, so `upstream_walk` can emit two path rows, yet `GROUP BY node_id` outputs R01 once.

| Node | Shortest hops from DAY01 |
|---|---:|
| DAY01 | 0 |
| A03 | 1 |
| R02 | 2 |
| S03 | 3 |
| E03 | 4 |

`hop_count<32` only stops traversal by depth, **never proving no nodes exist at depth 33+**. If the depth limit is reached or a cycle occurs, mark `INCOMPLETE/INVALID_GRAPH`, increase the bound after review, and run graph validation rather than returning a complete conclusion. Self-edges should be blocked by `CHECK (parent<>child)` or validator rejection; foreign keys only protect endpoint existence, **not cycles of length >1**. DAG validation/cycle detection is required.

Changing the anchor from DAY01 to A03 and walking backwards along the same edges finds `A03` itself plus **N03, S03, E03, R02**: **5 nodes including A03**, **4 ancestors**. A03 has two parent types: normal row contribution N03 and matched reference R02.

Forward E03 along directed edges returns `S03,N03,A03,DAY01`, without walking backward from A03 to R02 because R02 is a **sibling parent dependency**, not a **descendant of E03**.

A graph storing solely dataset-level metadata **cannot** claim to have traced 18 row-level ancestors; disclose granularity and instrumentation limits.

### 15.6. Exercise 6 — SQL Stage Reconciliation and Findings

The full query returns **4 finding rows**:

```text
F-DAY-01   DAY01  DIAGNOSTIC_TOTAL_MISMATCH
F-NORM-03  N03    TRANSFORM_AMOUNT_MISMATCH
F-QTY-04   E04    NON_POSITIVE_QUANTITY
F-REF-02   A02    UNKNOWN_CUSTOMER_REFERENCE
```

Controls:

```text
physical_receipts=5
logical_event_ids=4
verified_duplicate_receipts=1
identity_conflicts=0
staging_rows=4
normalized_rows=4
enriched_rows=4
matched_reference_rows=3
unmatched_reference_rows=1
source_total=380
diagnostic_total=290
diagnostic_delta=-90
```

Enrichment uses **LEFT JOIN**, so A02 remains an output row despite C-99 not matching; matched 3, unmatched 1, total enriched 4. F-NORM-03 targets N03 because **N03=10 is where divergence first appears**, whereas raw E03 has declared 100 matching `qty×price`. F-DAY-01 reflects the downstream total mismatch without proving SUM itself is broken; it summed inputs `200+80+10+0` accurately.

Removing defect `CASE WHEN E03 THEN /10` sets N03=100, making source and diagnostic totals both 380; F-NORM-03 and F-DAY-01 vanish. **2 findings remain**: F-QTY-04 and F-REF-02.

Adding customer C-99 to an **approved complete new reference snapshot** removes F-REF-02; reference matches go 3/4→4/4, and the new execution graph version gains a reference node/edge, **no longer matching the old 19-node/19-edge graph**. If the reference is incomplete, return `NOT_EVALUATED_REFERENCE_UNAVAILABLE`—an anti-join cannot prove C-99 does not exist.

Stats columns **repeat on each finding** due to `CROSS JOIN stats`; never SUM them four times. To get run-level counts, take one row or query the `stats` CTE directly; to count findings, count four rows.

### 15.7. Exercise 7 — Java Parity

The program checks:

```text
receipts=5, logical events=4, verified retries=1
stage=4, normalized=4, enriched=4, reference matched=3
nodes=19, typed directed edges=19
DAY01 ancestors=18 excluding DAY01
E03 descendants=4 excluding E03
R01 descendants=3 excluding R01
staged S03=100, normalized N03=10
source total=380, diagnostic total=290, delta=-90
exact four Finding IDs/node/rule/reason
```

`Map<String,RawOrder> canonical` prevents creating two source nodes from the same E01/v1 event when receipt-05 retries; production must scope event identity by source, tenant, and event version. If the same E01 arrives with a different payload, the program throws `SOURCE_ID_PAYLOAD_CONFLICT` instead of picking an arbitrary version.

Java verifies DAG structure via **Kahn topological sort**: compute indegrees per node, process indegree 0, remove outgoing edges; if fewer than total nodes are processed, a cycle exists. It also rejects missing endpoints, self-edges, and duplicate exact edges. Production pipelines must enforce additional temporal/tenant constraints.

`traverse("DAY01",...,true)` returns **19 nodes including root**, i.e., 18 ancestors; `traverse("E03",...,false)` returns **5 nodes including E03**, i.e., 4 descendants.

If `R02→A02` is wrongly wired while keeping 19 edges, counts **might** look fine. Yet provenance, reference as-of, and expected edge set tests fail; **parity fails**. Compare exact typed directed edges, not just counts.

`BigDecimal` provides exact decimal arithmetic for money/amount invariants; `double` risks binary representation and rounding errors. `int quantity` cannot represent **missing, explicit null, string-typed, or decimal** JSON fields; separate raw parser/typed presence schema tests are required.

Changing the transform build version still requires a new execution/run manifest and output node revision (even if output values happen not to change) to know **which code produced the materialization**. Identical seeds/values do not mean identical provenance.

### 15.8. Exercise 8 — References, Filters, and Joins

When C-99 fails to match in `CUSTOMERS-snap-v1` with a complete manifest, outcome is `UNKNOWN_CUSTOMER_REFERENCE` per the fixture rule. If the snapshot is not ready or lacks population coverage, outcome must be **NOT_EVALUATED_REFERENCE_UNAVAILABLE**—you cannot conclude "the customer definitely doesn't exist".

If C-01 has two matched reference rows in the same validity window, each normalized row using C-01 can emit **two enriched rows**. Then N01 amount 200 could be summed **twice** if aggregation lacks cardinality guards. Verify reference uniqueness per `tenant/customer_id/as_of`, output row counts, and source→enriched fan-out.

If production policy excludes E04 for quantity 0, record a **FILTER_DECISION/QUARANTINE edge** from E04/S04 with reason `NON_POSITIVE_QUANTITY` and log accepted/rejected manifests. The golden diagnostic fixture **does not** exclude E04, so do not replace the example's 19-node count with a new production graph.

With input 4, accepted 2, rejected 1, deferred 1:

\[
4=2+1+1
\]

holds for conservation only at the **same cutoff, same logical grain/version**, with every row in **exactly one** current status. If a row was once rejected and later replayed/accepted, never count it in both current statuses simultaneously.

`joinFanoutFactor=4/4=1` does not prove all lookups matched: **A02 is a left-join row with null reference**, so match rate is 3/4=75% despite 100% row continuity. For AVG, both SUM and denominator/selection matter; never sum ancestor values because stages repeat identical records, references do not directly contribute amounts, and AVG is not a simple SUM.

If a reference only enriches region and never enters amount math, **no edge is needed from reference to amount** in formula lineage, yet you still need the **row-level `REFERENCE_LOOKUP` edge** and a reference→region field derivation. Add an amount dependency only if the formula genuinely uses the region/reference value.

### 15.9. Exercise 9 — Coverage, Lineage Quality, and PII

In the golden fixture, source→staging, staging→normalized, normalized→enriched, and enriched→diagnostic contribution are all **4/4=100%**. Reference matches `3/4=75%`, no-matches `1/4=25%`. Amount preservation mismatch `1/4=25%`.

Node capture `19/19=100%` and edge capture `19/19=100%` hold **solely against the declared complete fixture manifest**; they do not prove production instrumentation/lineage completeness.

If a hypothetical manifest expects 5 logical source orders yet observes 4:

\[
\mathrm{SourcePresence}=\frac{4}{5}=80\%.
\]

You cannot declare DAY01 final for a population of 5. Open a missing-source/late-event incident and check cutoff. This is an **extended scenario**; never silently alter the four-event golden fixture's expected count.

If the graph lacks `E03→S03`, you do not know whether the edge is absent due to independence or an instrumentation failure. Since output still includes E03's contribution per source controls, record `INCOMPLETE_LINEAGE`, fall back to code/manifest/evidence, and **never declare E03 uninvolved**.

`VerifiedRootCauseRate` requires investigated-case ground truth, reproduction, and owner review; node/edge counts do not generate causal labels. A finding with a full trace may still have multiple unexcluded hypotheses.

Sensitive metadata can include tenant IDs, customer/order business keys, source object refs, topic/partition offsets, deployment paths, build/config references, pipeline timestamps, reference join keys, and links to raw payloads. Store evidence refs behind ACLs and display only masked/opaque identifiers.

At least eight forensic-supporting fields:

```text
incident_id,finding_id
environment,tenant_id,source_system,dataset_id
source_event_id,source_event_version
input_snapshot_ref,output_snapshot_ref
pipeline_run_id,transform_build_digest
schema_version,rule_id,rule_version
reference_snapshot_id,lookup_as_of
source_event_time,ingested_at,committed_at
impacted_node_id,edge_kind,field_pointer
observed_digest,expected_digest
evidence_acl_classification,owner_team
```

**Never** assume a hash is completely anonymous or an opaque link lets any user read raw sources. Govern access by tenant, data classification, retention, and audit.

Four coverages:

1. **Source presence:** expected logical events vs. actually ingested.
2. **Evaluation:** eligible rule population vs. assessed, tracking NOT_EVALUATED separately.
3. **Lineage capture:** expected committed nodes/edges/expressions vs. observed.
4. **Diagnostic evidence:** incidents/findings having complete snapshots and source/ref/code lineage for reproduction.

### 15.10. Exercise 10 — Production RCA and Independent Evidence

A ten-step sequence:

1. Confirm severity, impacted consumers, dimensions, rules, and population.
2. Lock incident scope: environment/tenant/dataset, event-time window, cutoff.
3. Lock input/output materializations/versions and source manifest.
4. Check receipt redeliveries, logical events, and missing/duplicate IDs.
5. Backward-trace target, verifying graph integrity/coverage.
6. Compare per-row/per-field values and invariants across each stage.
7. Verify reference as-of, join cardinality, and filters/quarantines.
8. Inspect build digests/configs/runtime logs; formulate and falsify hypotheses.
9. Replay with immutable input/reference snapshots and fixed transform in a test environment; trace forward impact and apply idempotent corrections.
10. Re-evaluate all quality gates, secure owner approval, and update RCA/audit and preventive actions.

Snapshots to freeze minimally include `source event IDs+versions/raw refs, reference dataset/as-of, transform build/config digest, schema/rule versions, pipeline run/checkpoint, output materialization version`. If exact snapshots are irretrievable, note the limitation before comparing outputs.

If NORM-v3 is accurate yet a consumer still displays 290, inspect **DAY01 materialization refreshes, sink/output revisions, cache TTLs, retractions/upserts, stale writers, aggregator selections, monitor cutoffs, and consumer read versions**. The consumer might still read DAY01/v1. Never close an incident merely because N03/v2 committed.

A row absent from staging could be missing at source, quarantined by parser, filtered, missing an upstream partition, or an instrumentation gap. Only when **manifest + rejection/filter ledgers** show intentional quarantine with reason/version can you conclude valid exclusion.

**Join-duplication hypothesis:** reference C-01 has two active rows in the as-of interval causing N01 or N04 fan-out; check `COUNT(*) BY join key/as_of` and edges `N01→A01a/A01b`. **Falsification:** source/ref keys are unique per contract and enriched row counts do not multiply, or amount comparison proves the bug sits in normalization prior to the join.

To conclude NORM-v2 caused the **production** incident, you additionally need:

- Immutable source and code/config snapshots, plus deployment audits proving build v2 ran in that window.
- Evidence of raw/staging/normalized values on affected records, not just aggregate metrics.
- Reproduction with the exact build on approved inputs (`100→10`) and fixed build (`100→100`).
- Checks of alternative causes: late source corrections, currency conversions, join/filter/denominator bugs, sink duplicates.
- Owner/reviewer sign-offs, impact/correction verifications, and remaining limitations.

Safe correction: versioned source/transform outputs, monotonic revisions/fencing, transactionally linked lineage+materialization metadata, retracting/recomputing old contributions, idempotent outbox with stable operation IDs, consumer acknowledgments/reconciliations.

An RCA report should include:

| Field | Value / Meaning |
|---|---|
| `observation` | Confirmed symptoms and measurements. |
| `evidence_status` | Complete/incomplete and evidence sources. |
| `first_divergent_boundary` | Earliest observable point where discrepancy originates. |
| `candidate_cause` | Unverified HYPOTHESIS, alternatives. |
| `causal_verification` | VERIFIED via reproduction, or INCOMPLETE if data missing. |
| `independent_findings` | Issues not directly explaining the main symptom. |
| `blast_radius` | Known, possible, and unknown downstream effects. |
| `correction` | Before/after versions, approver, rollback/compensation. |
| `gates` | Publish/quarantine/review and residual risks. |

Preventive controls: **in-stage amount preservation or formula invariants**, **reference as-of/cardinality checks**, **source→stage row count/identity reconciliation**, **lineage capture completeness gate**, **golden SQL–Java regressions**, **fencing+idempotent replay**, and **rule/transform version audits**. An effective preventive control must trigger an observable failure when broken in unit/integration/production-safe tests.

## 16. Application Checklist and Summary

### 16.1. Checklist for Sources, IDs, and Time

1. **Define incident scope:** environment, source, tenant, dataset, rule, window, consumer.
2. **Lock source manifest:** expected event IDs/counts, partitions, cutoff, and source presence.
3. **Separate receipts from logical events:** deduplicate only when event ID/version/payload truly match.
4. **Never conflate corrections with retries:** track source revisions/CDC LSNs and clear source-of-truth.
5. **Preserve raw source snapshots/digests:** access-controlled, retention-compliant, event time, receive time.
6. **Preserve execution/build versions:** unambiguous transform/config/schema/rule versions.
7. **Pin reference as-of:** snapshot, valid-time interval, match cardinality, and completeness.
8. **Locate exact output:** materialization ID/revision and consumer read version.

### 16.2. Checklist for Lineage Modeling

9. **State granularity:** dataset, field, or record—never overclaim detail level.
10. **Node identities match grain:** input/row/output versions and tenant isolation.
11. **Typed directed edges:** parent input→child output, separating COPY, TRANSFORM, LOOKUP, AGGREGATE, and FILTER/DECISION.
12. **Accurate multi-parent/multi-child:** never delete a reference source because it feeds two branches.
13. **Never invent fake sources for unmatched lookups:** record lookup decisions and snapshot evidence.
14. **Edges match committed outputs:** consistent stage runs, source and target snapshot refs.
15. **Verify completeness against manifests:** nodes, edge types, expected row contribution sets.
16. **Reject invalid graphs:** missing endpoints, self-edges, cycles, unexpected cross-tenant edges.
17. **Enable both backward and forward traces:** inspect both cause candidates and downstream impact.
18. **Version field expressions:** scale/rounding, formula input dependencies, UDF/build digests.
19. **Never sum amounts across all ancestors:** use contribution edges and exact aggregation semantics.

### 16.3. Checklist for Discrepancy Detection and Causality

20. **Measure quality with right denominators:** source, evaluated, quarantined, missing, published differ.
21. **Locate first divergent boundary:** compare stage inputs/outputs on identical logical records.
22. **Separate source-origin defects from transform-introduced defects:** e.g., E04 vs. N03.
23. **Separate reference no-match from reference unavailable:** decided by manifest/cutoff.
24. **Check filter/rejected-row decisions:** never call missing rows intentional rejections without evidence.
25. **Check join cardinality:** never assume 1:1 across temporal or one-to-many relations.
26. **Reconcile per-row + aggregate:** matching totals do not prove individual rows are right.
27. **Separate symptoms from verified causes:** F-DAY-01 is not automatically a new root cause.
28. **Falsify hypotheses:** duplicate deliveries, wrong filters, reference versions, monitor populations, join fan-outs.
29. **Replay on immutable snapshots and versioned builds:** never silently read latest references.
30. **Document uncertainty/evidence gaps:** missing raw data or instrumentation is not proof of zero impact.

### 16.4. Checklist for Correction, Monitoring, and Security

31. **Corrections never overwrite history:** record old/new materialization versions.
32. **Idempotent downstream effects:** retract/upsert/recompute with stable operation IDs.
33. **Monotonic versioning/fencing:** stale workers cannot overwrite newer snapshots.
34. **Backfill by event-time and manifest:** account accurately for late events, retractions, and deletions.
35. **Consumer blast radius:** known/potential/unknown impacts, owners, and acknowledgments.
36. **Enforce quality gates before publish:** diagnostic aggregates help RCA yet are not clean outputs.
37. **Monitor lineage capture health:** missing graph edges also require operational alerts.
38. **Protect PII in metadata:** opaque refs, tenant isolation, ACLs, audits, and retention.
39. **Close RCA when evidence suffices:** verified/reproduced causes, fixes, residual failures, owner approvals.
40. **Regressions use golden datasets:** exact nodes, typed edges, stage totals, findings, version behavior—not just counts.

### 16.5. Four End-of-Lesson Review Questions

**Question 1:** Why is `DAY01=290` insufficient to conclude the aggregate's `SUM` query is buggy?

**Answer:** Because `A01+A02+A03+A04=200+80+10+0=290` is accurate. Divergence began earlier at `S03=100→N03=10`; the aggregate merely consumed an already corrupted contribution.

**Question 2:** Why do 5 physical receipts not mean the source sent five independent orders?

**Answer:** Because receipt-05 is a **verified redelivery of E01/v1** with identical payload. There are **4 logical source events**, and O-1001 must not be multiplied.

**Question 3:** With `R01→A01` and `R01→A04` in the graph, why do DAY01's ancestors still contain only **one R01**?

**Answer:** R01 is **one shared reference node** with two distinct dependency paths. Queries using `GROUP BY node_id`/`Set` count distinct nodes; both edges are still retained for provenance transparency.

**Question 4:** After fixing the normalization bug, control total matches 380, yet E04 quantity 0 and E02 C-99 remain unfixed. Can the whole batch be published as data quality PASS?

**Answer:** **No.** Fixing N03 resolves the stage mismatch and aggregate symptom, yet source validity and reference integrity still FAIL active rules; remaining findings require dedicated handling/quarantine/approval.

### 16.6. Quick Reference: Question Types and Matching Evidence

| Question | Appropriate Evidence |
|---|---|
| "Where did this report come from?" | Backward typed lineage + snapshot refs. |
| "What does this source affect?" | Forward lineage + consumer inventory + output versions. |
| "Where did discrepancy first appear?" | Per-row field invariants across stages + input/output evidence. |
| "Did new code cause it?" | Build digests/configs, deployment history, controlled replays/counterfactuals. |
| "Was data lost?" | Source manifest, expected vs. ingested, reject/defer ledgers, event-time cutoffs. |
| "Were records duplicated?" | Source event identities, receipt/CDC versions, join cardinalities, contribution edge counts. |
| "Is the reference right?" | Reference snapshot/as-of, manifest completeness, valid-time and key uniqueness. |
| "Can we publish after fixing?" | Re-run all applicable DQ gates, approved quarantines/waivers, consumer impact. |

**Key takeaway:** **Data lineage is valuable for investigations only when it accurately captures paths, versions, and the semantics of every transformation.** In this lesson, **5 receipts** hold **4 logical orders**, forming a **19-node, 19-edge** graph. Tracing backwards from **DAY01** reveals **18 upstream ancestors**, yet only stage reconciliation **S03=100→N03=10** pinpoints the **−90** divergence origin; F-DAY-01 is a downstream symptom, while quantity 0 on E04 and reference C-99 on E02 are distinct issues. Combining **PostgreSQL recursive CTEs, Java 17, field derivations, source/reference snapshots, source completeness, versioned replays, quality gates, and RCA evidence** empowers **DATA_QUALITY** not only to detect bad data, but also to **trace transformations, test causal hypotheses, and remediate accurately without erasing history or multiplying downstream effects**.
