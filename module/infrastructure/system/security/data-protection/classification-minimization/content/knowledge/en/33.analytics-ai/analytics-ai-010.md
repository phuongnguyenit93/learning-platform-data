# Data Lineage for Datasets

Within the **Analytics and AI** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **data lineage for datasets** records and traces **where a dataset originated, which transformations it passed through, which data versions it consumed, where it was materialized or copied, and who is accountable for each step**. Lineage helps learners design data classification and minimization policies spanning inventory, sensitivity labels, processing purposes, sharing scopes, masking, retention, deletion, and protection across logs, copies, test data, and AI workflows.

For example, a delivery system holds orders, addresses, shipping events, and support logs. A pipeline copies them into a data warehouse, joins them into operational reports, then produces a late-delivery feature set, a training dataset, and a dashboard. When a phone number is deleted at the source under a valid request, the question does not end with a `DELETE` statement on the first table: **which downstream datasets, caches, exports, feature stores, training snapshots, vector indexes, or partner copies still retain or can infer related data?** Lineage maps the impact surface; retention/deletion workflows and execution evidence confirm actual outcomes.

This lesson focuses on lineage **for datasets** rather than only a single ETL file or single column. It distinguishes declared metadata from runtime evidence, dataset-level from column/row-level granularity, transformations from copies, and historical lineage from active permissions. Table names, schemas, labels, timestamps, and policies here are technical assumptions, **not legal statutes, approved retention schedules, or production configurations**.

> **Principle:** Accurate lineage answers **source – transformation – version – destination – purpose – owner – confidence – data obligations**. Never turn a lineage catalog into a new raw PII warehouse; never treat a drawn data edge as proof that a copy is authorized, deleted, absent from backups, or cleared for AI training.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain dataset lineage, provenance, data catalogs, data flow maps, copy inventories, and dependency graphs.
2. Model **dataset nodes, dataset versions, jobs/runs, input/output edges, field/row lineage, and transformation metadata**.
3. Identify lineage capture points across **ingestion, CDC, ETL/ELT, SQL, BI, feature engineering, model training, batch/streaming, exports, and RAG**.
4. Distinguish **`DERIVED_FROM`, `COPIED_FROM`, `AGGREGATED_FROM`, `JOINED_FROM`, `FILTERED_FROM`, `MASKED_FROM`, `EXPORTED_TO`** edges and the obligations each introduces.
5. Track **classification, C/I/A, purpose, compartment, access, tenant, recipient, retention, deletion, and legal holds** in proper scope.
6. Understand why joins, aggregations, or pseudonymization do not automatically turn outputs Public or Anonymous.
7. Design versioned lineage events/manifests tracking **dataset versions, schema versions, code/config versions, watermarks, run IDs, and snapshot refs**.
8. Build approaches for **impact analysis, subject/deletion propagation, restore/replay gates, and discovery of unregistered copies**.
9. Describe pipelines using **SQL, YAML, JSON, Java/Spring Boot, pseudocode, and Mermaid**.
10. Evaluate lineage accuracy and completeness via **coverage, freshness, attribution, confidence, exceptions, and observed evidence**.
11. Protect sensitive metadata, enforce cross-tenant isolation, stop SQL literal leakage, and govern lineage query access.
12. Design tests, monitoring, runbooks, case studies, and implementation checklists for analytics/AI datasets.

## 2. What Is Data Lineage for Datasets?

A dataset can be a relational table, partition, view/materialized view, Parquet collection in object storage, CSV export, feature set, training corpus, document index, vector store, or event stream. **Dataset lineage** tracks the relationships creating or altering these datasets over time.

A minimal lineage unit typically includes:

- **Source dataset**: input data or copy read.
- **Processing job/run**: computation with code/config and environment.
- **Output dataset**: created or updated result.
- **Relationship**: transformation type, dependency, projection, and scope.
- **Time/version**: exact inputs and outputs at a given point.
- **Owner/purpose/evidence**: accountable owner, processing basis, and provenance.

### 2.1. A Directed Graph

Typically, lineage forms a directed graph from inputs to outputs. However, retries, replays, self-referencing views, or periodic materializations can appear cyclic if all versions collapse into a single node. **Version-aware lineage** separates legitimate iterative processing from accidental circular dependencies.

### 2.2. More Than Drawing Arrows

An arrow `orders -> dashboard` tells nothing about whether the dashboard holds every order or just counts, includes phone numbers, refreshes hourly, went out to external parties, or expires on a set date. Capture transformation type, versions, and field/record scope whenever possible.

### 2.3. Data Lineage Is Metadata, Not the Whole Dataset

A lineage service generally needs object references, vetted schema names, field paths, transformation refs, run IDs, version IDs, and evidence refs—never copying entire customer records just to prove relationships.

## 3. Lineage vs. Provenance, Catalogs, Inventories, and Audits

| Concept | Question answered | Value | What it does NOT prove alone |
| --- | --- | --- | --- |
| **Data inventory** | Which data assets exist? | Governance scope | How a dataset was produced |
| **Data catalog** | What are the owner, schema, description, and labels? | Search & governance | Whether runtime jobs behaved correctly |
| **Lineage** | Where did data flow and transform to? | Impact & dependency map | Whether ACLs or deletions executed |
| **Provenance** | What evidence proves source and creation process? | Auditing & reproducibility | That business calculations are valid |
| **Data flow map** | Which systems, locations, or recipients touch data? | Trust boundaries | Per-version or field granularity |
| **Copy ledger** | Which copies were registered/observed? | Retention & deletion scope | That unmanaged copies disappeared |
| **Audit log** | Which actor performed what action and when? | Accountability | Every downstream dependency exists |
| **Access policy** | Who may read, share, alter, or delete? | Enforcement | No other copies exist elsewhere |
| **Data quality checks** | Is output complete, accurate, and consistent? | Reliability | Output complies with purpose |
| **Model registry** | Which models, versions, and artifacts exist? | MLOps governance | All training inputs were traced |

### 3.1. Declared vs. Observed

A DAG config declares a job reads `orders`, yet at runtime the job reads a cached table, a test dataset, or an older version. Code-derived graphs are **declared lineage**; runtime events give **observed lineage**. Reconcile both with provenance and catch drift.

### 3.2. Having Lineage Is Not Compliance

A complete graph where `training_data` holds raw phone numbers, lacks a valid purpose, or opens publicly still violates policy. Lineage informs governance; it never replaces guardrails.

### 3.3. Preserve Evidence Reliability

A `job finished` event does not prove complete output. Require output manifests, schema/record counts, checksums/digests where helpful, and handling of partial failures.

## 4. Dataset Identity: Names, Versions, and Representations

A dataset generically called `orders` can exist across multiple systems, versions, and timestamps. Using the name alone causes lineage collisions.

### 4.1. Identity Elements

- **Namespace/location**: catalog, database, schema, bucket, project, or tenant.
- **Logical `datasetRef`**: durable catalog identifier.
- **Physical `representationRef`**: table, view, object prefix, or feature group.
- **`Dataset versionRef`**: snapshot ID, commit hash, table version, or partition range.
- **Schema version**: field structure and data types.
- **Source version/watermark**: cutoff point of consumed inputs.
- **Run ID**: job instance plus code and configuration used.
- **Lifecycle state**: active, superseded, held, deleted, unknown.
- **Classification/purpose**: governance bindings inseparable from the copy.

### 4.2. Logical Datasets Differ From Physical Copies

A dashboard view and a materialized table may share a logical product name while sitting in separate storage layers. Tracking only business product names misses raw warehouse copies or exports.

### 4.3. Data Versions Differ From Schema Versions

One schema `v3` can span thousands of data snapshots, whereas historical snapshots preserve schema `v2`. Reproducing training jobs requires recording both. Never rely on file timestamps alone to guarantee consistent snapshots.

### 4.4. IDs and Paths Can Be Sensitive Too

Object keys embedding emails, phone numbers, customer IDs, or secret `caseRef` identifiers leak via catalogs. Use opaque refs inside lineage and gated mappings; keep raw identifiers out of metric labels.

## 5. Granularity Levels of Lineage

| Level | Description | Example | Limitation |
| --- | --- | --- | --- |
| System-level | Flow between systems | Order DB -> warehouse | Misses specific datasets |
| Dataset-level | Source/output datasets | `orders -> delivery_mart` | Misses field sets |
| Partition-level | Partition/time slice | `orders/2026-11` | Misses individual records |
| Column-level | Source field -> output field | `order.status -> delivery.status` | Does not prove row membership |
| Row-level | Linked record sets/keys | `orderRef R -> output row R` | High cost and sensitivity |
| Cell/field-instance | Specific value transformed | Masked single phone value | Very sensitive / hard to scale |
| Model/feature-level | Features, training, model artifacts | `features v5 -> model v8` | Does not isolate individual influence |
| Recipient/copy-level | Dataset sent to recipients | `CSV v2 -> partner` | Offline/unmanaged copies unobservable |

### 5.1. Full Row-Level Graphs Are Not Always Warranted

Logging row-by-row edges across billions of warehouse rows balloons graph scale and builds a central personal-activity index. Prefer **predicates, partition ranges, `snapshotRef`, and transformation proofs**, drilling down strictly per authorized case.

### 5.2. Match Metadata to the Question Asked

For "which dashboards break if this column changes?", dataset/column lineage usually suffices. For "where do Subject X's records still exist?", combine authorized record-membership indexes, deletion registries, and runtime checks—never deduce from a dataset-level arrow that every row contains the subject.

### 5.3. State the Level With Coverage Claims

A graph holding 100% dataset-level edges cannot be reported as "100% record-level lineage." State exact coverage type and limits accurately.

## 6. Graph Node and Edge Model

Graphs often model **dataset versions** and **job runs** as nodes. Common edge types:

| Edge | Meaning | What to verify |
| --- | --- | --- |
| `READS` | Job reads dataset version | Exact snapshot actually consumed |
| `WRITES` | Job writes output version | Atomicity / partial write handling |
| `DERIVED_FROM` | Output computed from input | Transformation logic/code |
| `COPIED_FROM` | Duplicate in same/other format | Owner, recipient, retention |
| `FILTERED_FROM` | Output subsets input rows | Filter predicates and policy |
| `PROJECTED_FROM` | Output selects subset of fields | Field allowlists and unknown fields |
| `JOINED_FROM` | Output combines multiple inputs | Linkage and C/I/A risks |
| `AGGREGATED_FROM` | Output groups/summarizes rows | Small-group inference |
| `MASKED_FROM` | Output obscures displayed values | Do raw/source copies persist? |
| `TOKENIZED_FROM` | Values swapped for tokens | Key/lookup access and linkability |
| `TRAINED_ON` | Model trained on data versions | Snapshot, scope, and provider |
| `EMBEDDED_FROM` | Vectors/chunks built from docs | Content and metadata deletion |
| `EXPORTED_TO` | Dataset/file sent externally | Recipient and copy boundaries |
| `SNAPSHOT_OF` | Point-in-time capture | Restores and tombstones |
| `REPLAYED_FROM` | Rebuilt from event history | Active obligations applied |
| `CORRECTED_BY` | Version amended/corrected | Preserve history without silent overwrite |

### 6.1. `READS` Does Not Imply Output Contains Every Input Field

A job reading phone numbers to validate regions may write only regional counts. Track column lineage and purpose while checking whether outputs permit reverse inference.

### 6.2. Edges Do Not Grant Sharing Permission

`EXPORTED_TO` records that data moved; it proves neither recipient clearance nor downstream deletion. Policy engines verify recipients, purposes, and obligations independently.

### 6.3. Multiple Edges Between Two Nodes

One job may join and derive across two tables via distinct paths. Distinguish edges by `relationRef`, `runRef`, and version rather than collapsing A -> B into one edge.

## 7. Dataset Lineage Architecture

~~~mermaid
flowchart TD
    A["Authoritative source datasets"] --> B["Ingestion/CDC and ETL/ELT jobs"]
    B --> C["Warehouse/lakehouse datasets"]
    C --> D["BI marts and exports"]
    C --> E["Feature engineering datasets"]
    E --> F["Training/evaluation dataset versions"]
    F --> G["Model artifacts and inference services"]
    C --> H["RAG documents/chunks/embeddings"]
    H --> I["Retrieval and AI outputs"]
    J["Run events, SQL parser, manifests, catalogs"] --> K["Lineage event intake"]
    B -. "run metadata" .-> K
    C -. "snapshot/version" .-> K
    F -. "dataset provenance" .-> K
    H -. "chunk mapping" .-> K
    K --> L["Metadata validation and normalization"]
    L --> M["Versioned lineage graph/catalog"]
    N["Classification/purpose/retention/hold registries"] --> M
    O["Deletion and access-control registries"] --> M
    M --> P["Impact analysis and governance checks"]
    M --> Q["Scoped review and deletion workflows"]
    P --> R["Owners, alerts and minimal audit"]
    Q --> R
~~~

### 7.1. Capture Must Not Copy Raw Payloads

Lineage intake collects refs, schemas/versions, transformations, safe counts/ranges, timestamps, and policy/evidence refs—never full customer rows. Sanitize sensitive SQL text, query literals, URLs, and raw object keys before persisting.

### 7.2. Catalogs Coordinate, Never Enforce Alone

Graph nodes mirror assets living in physical stores. Graphs cannot delete objects, revoke IAM, mask columns, or stop external providers from keeping copies.

### 7.3. Reconcile Pipelines Lacking Instrumentation

Ad-hoc scripts or uninstrumented jobs still create exports and staging tables. Combine storage discovery and provider inventories to detect unregistered outputs missing run events.

## 8. End-to-End Example: From Orders to Analytics/AI

Suppose an enterprise runs Order Service, Delivery Service, CRM, Support Portal, a warehouse, BI, a feature store, and a late-delivery AI pipeline.

Source datasets (simulated):

| Dataset | Example fields | Original purpose | Risk |
| --- | --- | --- | --- |
| `orders` | `orderRef`, `customerRef`, `status`, `completedAt` | Order management | Linkability |
| `delivery_events` | `orderRef`, `route`, `scanAt`, `outcome` | Delivery tracking | Location/time cues |
| `recipient_contact` | `orderRef`, `phone`, `address` | Delivery fulfillment | PII / Confidential |
| `support_notes` | `caseRef`, `orderRef`, `noteText` | Issue resolution | Unstructured / Unknown |
| `payment_events` | `orderRef`, `paymentStatus`, `credentialRef` | Payment processing | Sensitive / Restricted |
| `export_registry` | `exportRef`, `recipientRef`, `purpose` | Copy governance | Linkable metadata |

### 8.1. Approved Targets

- `delivery_daily_summary`: success/failure totals across large enough groups.
- `late_delivery_features`: operational features restricted to approved fields.
- `late_delivery_training_vN`: training snapshot with version, purpose, and retention.
- `support_masked_view`: view masking phones according to caller role.
- `customer_contact_export`: temporary extract with explicit recipient, purpose, and TTL.

### 8.2. Paths Requiring Control

A training dataset drawing from `orders`, `delivery_events`, and `support_notes` that joins raw phones without purpose violates minimization—caught via lineage. Even if model predictions emit zero phones, ingesting raw phones during training remains out of scope.

### 8.3. Source Deletions and Downstream Datasets

When a deletion order targets a record, lineage locates dataset versions that could include it—yet dataset edges alone never prove row presence. Pair with authorized `subjectRef` indexes, snapshot/partition maps, and output-specific actions.

## 9. Source Ingestion, CDC, and Lineage Events

Ingestion boundaries are where teams routinely lose track of **which snapshot ran** or whether changes landed downstream.

### 9.1. Batch Ingestion

Record input `datasetRef`/snapshot, extract window, schema version, job/run, transform version, output manifest/object list, and status. Never record only `jobStartedAt`—jobs reading concurrent mutations capture inconsistent slices.

### 9.2. CDC

Change Data Capture streams INSERT/UPDATE/DELETE via offsets/LSNs; capture stream/topic, source watermarks, applied sink offsets, event schema versions, and tombstone handling. CDC is transport, **neither a deletion policy nor full lineage**.

### 9.3. Late Events

Late delivery events invalidate past mart totals. Log correction/reprocessing runs and superseded outputs without erasing provenance of snapshots already used in older trained models.

### 9.4. Replays

Rebuilding datasets from historical event logs must apply active deletion registries and classification/access policies prior to serving. Otherwise, replaying old INSERTs while skipping tombstones resurrects deleted records.

### 9.5. Runtime Lineage vs. Static Declarations

If a DAG declares `orders_daily` yet falls back at runtime to `orders_backup_copy`, events must record the actual read input. Flag mismatches as drift rather than silently overwriting history.

## 10. Lineage for SQL Projections, Filters, and Joins

A query selecting few columns can still create sensitive inferences or cross-tenant leaks through joins.

### 10.1. Early Projection

~~~sql
SELECT
    o.tenant_ref,
    o.order_ref,
    o.completed_at,
    e.final_delivery_status
FROM orders o
JOIN approved_delivery_events e
  ON e.tenant_ref = o.tenant_ref
 AND e.order_ref = o.order_ref
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.business_state = 'CLOSED'
  AND e.event_status = 'VERIFIED_FINAL';
~~~

Select strictly workflow-approved fields. Avoid `SELECT *` and exclude phones, addresses, or `supportNote` unless justified.

### 10.2. Capturing Query Lineage

- Input datasets: `orders@sourceVersion`, `approved_delivery_events@sourceVersion`.
- Output: `completed_delivery_projection@datasetVersion`.
- Field lineage: `completed_at <- orders.completed_at`.
- Field lineage: `final_delivery_status <- delivery_events.final_delivery_status`.
- Filter semantics: `CLOSED + VERIFIED_FINAL`.
- Join keys: `tenant_ref` and `order_ref`.
- Scope: verified tenant, approved date window.
- `TransformationRef`: vetted SQL template version without PII literals.

### 10.3. Joins on `orderRef` Remain Linkable

Datasets carrying just `orderRef` and timestamps join back to external order tables to identify customers. Dropping names/phones never justifies auto-declassification.

### 10.4. Cross-Tenant Isolation

Joining solely on `order_ref` when keys collide across tenants blends data. Verify tenant join predicates in SQL checks alongside backend authorization—lineage alone enforces zero access boundaries.

### 10.5. Query Text Metadata Can Leak Secrets

Dynamic SQL strings embed phones, tokens, or literal filters. Store vetted SQL template refs/hashes with versions inside gated catalogs instead of raw query literals.

## 11. Column-Level Lineage and Transformation Semantics

Column lineage pinpoints impact whenever source fields upgrade classifications, change schemas, or face sharing bans.

| Output field | Input fields | Transformation | Notes |
| --- | --- | --- | --- |
| `delivery_status` | `delivery_events.status` | Latest approved event | Watermark provenance |
| `completion_date` | `orders.completedAt` | Date truncation | Timezone semantics |
| `late_flag` | `expectedAt`, `actualAt` | Comparison | Can infer exact timing |
| `avg_delivery_minutes` | per-order durations | Aggregation | Review cohort sizes |
| `masked_phone` | `recipient.phone` | Masking | Raw source still persists |
| `customer_token` | `customerRef` | Tokenization | Key custody and linkability |
| `feature_delivery_count` | `delivery_events.orderRef` | Windowed count | Keys still identify entities |

### 11.1. One Output Depends on Multiple Inputs

`AVG(x)` reflects every `x` in the group; `CASE` expressions read conditional columns absent from `SELECT`; `JOIN`/`WHERE` clauses govern row membership silently.

### 11.2. Direct and Indirect Dependencies

- **Direct value flow**: source phone -> `masked_phone`.
- **Indirect/control flow**: `risk_flag` inside `WHERE` dictates row presence despite zero `SELECT` output.
- **Join influence**: existence of rows in joined tables alters aggregates.
- **Statistical influence**: training corpora shape weights without explicit column edges.

### 11.3. Column Lineage Never Certifies Privacy

`status` alone can predict sensitive traits; tiny aggregates isolate people. Run output disclosure reviews instead of trusting transformation names.

### 11.4. Unknown Fields Under Schema Evolution

Adding `payment_credential` upstream causes `SELECT *` consumers to swallow it silently. Enforce projection allowlists, schema drift gates, and anomaly flags on unseen fields.

## 12. Row-Level Lineage, Record Membership, and Privacy Costs

Answering "where does Person X appear?" requires more than dataset edges.

### 12.1. Record Membership Indexes

Maintain gated mappings from opaque `subjectRef`/`recordRef` to `datasetVersion`/`partitionRef`, `projectionRef`, and `operationRef`—never publicly indexed by plaintext phone/email.

### 12.2. Avoid Naive Row-by-Row Edge Explosion

Many-to-many joins generate billions of edges, inflating cost and building surveillance maps. Prefer partition/window bounds, data manifests, controlled Bloom filters, `snapshotRef`, predicates, and audited task logs.

### 12.3. Bloom Filters Cannot Prove Absence Alone

False positives prevent destructive deletes from Bloom hits alone, and negative assurances depend on build completeness and hash guarantees. Guard filter hashes against membership probing too.

### 12.4. Joins Alter Record Granularity

Deleting one delivery event linked to an aggregate window often requires recomputing aggregates or features rather than deleting one target row cleanly.

### 12.5. Separate Lineage Catalogs From Subject Lookups

Subject-level queries demand requester, case, purpose, and permission checks—never let general analysts trace individual histories in graph UIs.

## 13. Propagating Classifications and C/I/A Across Transforms

Downstream datasets blend multi-source inputs of varied sensitivity. **Never classify by how "anonymous" column names sound.**

### 13.1. Confidentiality

Copying or joining Confidential/Restricted data requires inheriting at least baseline protections unless a **signed transformation/declassification review** authorizes lowering. Masking, tokenization, and aggregation do not strip linkability automatically.

### 13.2. Integrity

Flawed operational status fields, broken joins, or poisoned training sets cause severe Integrity failures even without PII.

### 13.3. Availability

Real-time inference stores demand different RTO/RPO than research corpora. Lineage identifies upstream dependencies and blast radii without proving backups are restorable.

### 13.4. Obligation Tags

`Confidential` alone omits purpose limits, legal bases, consents, regions, contracts, holds, and subject restrictions. Attach obligation tags across sources, transforms, and outputs.

### 13.5. Label Resolution Is Not Always Naive `max()`

Large population aggregates may warrant lower sensitivity than raw rows, whereas tiny cells risk reversal. Naive `max()` serves as a conservative default rather than a finished output review. Declassification demands clear authority, evidence, policy versions, and tests.

## 14. Purpose Limitation and Minimization Inside Lineage Graphs

Full lineage still violates policy if jobs over-collect or repurpose data. Attach purposes to **jobs, outputs, and recipients**, not sources alone.

### 14.1. Source Purposes Never Auto-Inherit Downstream

Contacts collected for delivery carry zero implicit license for ad targeting or AI training. Feature jobs touching contacts require explicit separate purpose authorization.

### 14.2. Field Minimization

Jobs needing delivery duration must strip raw phones prior to dataframes, snapshots, logs, and AI feature groups.

### 14.3. Row Minimization

Filter upfront by tenant, window, status, and authorized scope rather than cloning entire histories for daily counts.

### 14.4. Recipient and Copy Boundaries

Internal clearance grants zero export rights. `EXPORTED_TO` edges must carry `recipientRef`, purpose, scope, retention duties, and copy tracking.

### 14.5. Renaming Never Changes Purpose

Naming a table `anonymized_marketing_features` alters neither data sensitivity nor legal basis. Governance inspects provenance, fields, and true risk.

## 15. Materializations, Views, and Copies: Track Physical Storage

Logical views vs. materialized tables alter retention and deletion realities sharply.

### 15.1. Logical Views

Views execute on read, yet query caches, exports, and BI engines materialize shadow copies requiring inventory.

### 15.2. Materialized Views

Snapshots store independent bytes with independent lifecycles; deleting upstream rows leaves materialized views untouched until refreshed or purged.

### 15.3. Object Storage Versioning

Overwriting Parquet paths leaves noncurrent object versions and table manifests intact. Pin edges to exact object/manifest versions rather than marking Deleted when paths rotate.

### 15.4. Export Files

CSVs, spreadsheets, PDFs, notebook outputs, and BI downloads spawn independent copies lacking server telemetry if forwarded locally—document verification limits explicitly.

### 15.5. Caches, Indexes, and Logs

Search indexes, OCR outputs, embedding caches, and debug logs form derived copies requiring lineage or automated orphan discovery.

## 16. Designing Minimal, Safe Lineage Metadata

Capture **references**, never full customer payloads.

### 16.1. What to Record

- `datasetRef`, namespace, version, and `schemaRef`.
- `jobRef`, `runRef`, `codeCommit`, and `configVersion`.
- Input/output `edgeRef` and transformation type.
- Snapshot/partition bounds, watermarks, and safe counts.
- Classification, purpose, and retention refs.
- Actor/`workloadRef` and verified tenant scope.
- Event and ingestion timestamps.
- `evidenceRef`, coverage, and confidence state.
- Technical statuses and safe error categories.

### 16.2. Never Log by Default

- Full SQL statements containing raw literals or parameters.
- Customer names, phones, emails, or identity document text.
- Authorization headers, API keys, or credentials.
- Object paths embedding plaintext PII.
- Raw sample rows "for illustration."
- AI prompts, retrieved chunks, or raw completions.
- Stack traces echoing user payloads.
- Live bearer-token download links.

### 16.3. Lineage Metadata Needs Classification Too

Graphs exposing partner destinations, financial feature pipelines, or restricted repositories carry high sensitivity without customer rows. Enforce asset/tenant/purpose ACLs, auditing, and retention on graph queries.

### 16.4. Prevent Lineage Tools From Becoming Raw Shadow Lakes

Disable automatic raw dataframe previews and SQL literal capture by default rather than turning schema inspection into another PII bucket.

## 17. Lineage Confidence, Coverage, and Evidence

Graphs become trustworthy only when marking **verified vs. inferred vs. uninspected** edges cleanly.

| Evidence state | Source | Supported conclusion |
| --- | --- | --- |
| `DECLARED` | Static DAG/SQL definitions | Dependency declared in code |
| `PARSED` | Static SQL/code parser | Syntactically plausible dependency |
| `RUNTIME_OBSERVED` | Job/run event with refs | Job execution logged those inputs |
| `MANIFEST_VERIFIED` | Storage/snapshot/object manifest | Exact output versions evidenced |
| `FIELD_LINEAGE_VERIFIED` | Column expressions + tests | Field mapping verified in scope |
| `REPRODUCED` | Re-run yielded matching outputs | Stronger reproducibility proof |
| `INFERRED` | Naming heuristics or content scans | Flag for review; never proof |
| `UNKNOWN` | Missing connectors, events, or ACLs | Cannot claim absence |
| `RECIPIENT_REPORTED` | External partner attestation | Does not independently verify all copies |

### 17.1. Missing Edges Never Prove Non-Existence

Uninstrumented notebooks or manual exports create ungraphed outputs. Expose coverage gaps with owners instead of treating empty graphs as "zero copies."

### 17.2. Observations Age Over Time

Record `observedAt`, code/config versions, sequence order, and run status—last year's run proves nothing about current inputs.

### 17.3. Partial Failures

Outputs may commit while events drop or vice versa. Use durable outboxes/reconciliation marking `PENDING`/`ORPHAN` instead of trusting single events blindly.

### 17.4. Never Overclaim Static Precision

Static parsers miss dynamic SQL, UDFs, and conditional branches. Report confidence and gaps honestly rather than asserting 100% column coverage globally.

## 18. Data Contracts, Ownership, and Schema Evolution

**Data contracts** bind producers and consumers on schemas, semantics, quality, freshness, purpose, classification, and change notices. Lineage maps contracts onto live runs.

### 18.1. Bind Contracts to Versions

Moving `v2 -> v3` can redefine fields silently (`late_flag`). Lineage tracks which runs and models read which versions rather than relying on matching field names.

### 18.2. Breaking Changes

Switching `duration_minutes` to `duration_seconds` inflates features 60x unless transforms adapt. Column lineage alerts downstream consumers while contract tests check units and ranges.

### 18.3. Newly Added Sensitive Fields

Adding `recipient_phone` upstream feeds `SELECT *` consumers straight into warehouses and training snapshots. Require allowlisted projections, classification reviews, and drift regressions upfront.

### 18.4. Owners and Change Notifications

Critical nodes assign data owners, technical operators, stewards, and consumer owners so schema, label, or retention updates notify affected consumers automatically.

### 18.5. Contract Versions Differ From Policy Versions

Schema mutations and security/retention policy changes follow distinct timelines; store both in snapshot lineage to explain why historical jobs passed yet require reassessment today.

## 19. Capturing Lineage: Static Parsing, Runtime Events, and Manifests

No single collector covers ETL, SQL, notebooks, streams, and AI.

| Technique | What it captures | Limitations |
| --- | --- | --- |
| **Static parsing** | SQL/DAG definitions and column refs | Misses dynamic SQL, UDFs, runtime branches |
| **Runtime instrumentation** | Run IDs, real inputs/outputs, statuses | Connector gaps, dropped events |
| **Storage manifests** | Exact files, versions, partitions, counts | Lacks domain semantics |
| **CDC metadata** | Offsets, snapshots, deltas, watermarks | Blind to downstream analytics |
| **Query history** | Executed SQL and tables | Can contain PII literals |
| **Catalog APIs** | Registered dataset descriptions | Often diverges from reality |
| **Model/feature registries** | Training/feature/version refs | Misses row-level model impact |
| **External recipient ledgers** | Export logs and partner attestations | Blind to unmanaged external copies |
| **Independent discovery** | Unregistered datasets/objects | Often lacks original source/purpose |

### 19.1. Bind Runtime Events to Lifecycle States

`FAILED` jobs leave partial files behind. Separate `STARTED`, `RUNNING`, `COMPLETED`, `FAILED`/`ABORTED`, retries, and reconciliations before promoting outputs.

### 19.2. Trace Deployment Versions

Code commits, container digests, SQL templates, feature flags, and environment configs alter transforms—capture safe config hashes without credentials.

### 19.3. Outboxes and Orphan Gaps

Use outbox reconciliation when jobs commit bytes yet fail to emit events; surface `UNKNOWN`/`UNREGISTERED` findings cleanly.

### 19.4. Never Infer Safety From Pipeline Names

A job named `anonymize_orders` may hash phones weakly or dump raw staging files. Trace true transforms and verify outputs empirically.

## 20. Streaming Datasets, Windows, and Late-Arriving Data

Stream outputs evolve continuously rather than landing as single static files.

### 20.1. Event Time vs. Processing Time

Deliveries at 10:00 arriving at 10:10 span window boundaries. Track window definitions and lateness policies so yesterday's numbers shifting today remain explainable.

### 20.2. Window Lineage

Daily aggregates depend on event-time windows, watermarks, and late-event policies—record bounds rather than merely `"consumes delivery_events"`.

### 20.3. Retractions and Corrections

Late edits or deletions trigger retractions, recomputes, or versioned outputs; link source revisions directly to affected output windows.

### 20.4. Consumer Checkpoints

Record Kafka/CDC topics, partitions, offset ranges, and `checkpointRef` per run. Dropped tombstones leave zombie sink rows while upstream sources show deleted.

### 20.5. Overlapping Windows

Sliding windows replicate events across multiple buckets; impact traversals must inspect window specs rather than assuming 1:1 row mapping.

### 20.6. Stage-Specific Permissions

Stream processors hold raw PII inside memory, state stores, checkpoint backups, and DLQs even when final topics emit counts—govern each store's ACL and TTL separately.

## 21. Feature Store Lineage: Offline, Online, and Point-in-Time Correctness

Feature pipelines populate **offline stores** (training/batch) and **online stores** (low-latency serving).

### 21.1. Feature Examples

| Feature | Source | Calculation | Risk |
| --- | --- | --- | --- |
| `last_7d_delivery_count` | `delivery_events` | Count per approved key/window | Entity linkability |
| `average_delay_minutes` | `delivery_events` | Mean duration | Small groups / quality |
| `failed_delivery_ratio` | verified outcomes | Ratio | Consequential impact |
| `service_region` | approved route metadata | Coarse grouping | Small-group inference |
| `support_note_embedding` | `support_notes` | Text embedding | Encodes sensitive content |
| `customer_contact_token` | `recipient_contact` | Tokenization | Key custody and linkability |

### 21.2. Version Feature Definitions

Changing `7d` to `30d` transforms meaning while keeping the same name. Pin `featureRef`/version, formulas, source snapshots, event-time semantics, normalization, and config versions.

### 21.3. Point-in-Time Joins

Training datasets must exclude post-prediction events to avoid **target leakage**. Record `as-of` constraints, feature availability timestamps, and source watermarks.

### 21.4. Online/Offline Consistency

Training on offline `v4` while serving online `v5` introduces silent drift. Link `modelVersion <-> featureVersion <-> online/offline dataset refs` to verify parity and correction impact.

### 21.5. Deletion Propagation

Valid deletions require locating impacted entity keys/partitions across offline snapshots and online caches for recomputation, backfills, or TTL eviction—purging online keys never deletes historical training snapshots.

### 21.6. Avoid Surplus Identity Keys

Join keys do not require raw names, phones, or addresses; enforce opaque entity refs, isolated key maps, and purpose-bound ACLs.

## 22. Training, Validation, and Test Dataset Lineage

Model reproducibility, privacy, and defect impact depend on knowing **which exact datasets, versions, and splits fed training**.

### 22.1. Metadata to Capture

- `TrainingDatasetRef`, version, and snapshot.
- Input sources, transforms, and `featureRef` versions.
- Target label definitions and prediction timestamps.
- Split strategy, split version, and deterministic `seedRef` where applicable.
- Population inclusion/exclusion filters.
- Safe class balances, counts, and quality metrics.
- Owners, approved purposes, recipients/providers, regions.
- Classification/obligation tags and retention/hold refs.
- Training runs, model registry refs, code/config versions.
- Sanitization/masking/tokenization methods and review evidence.
- Secondary artifacts: checkpoints, eval exports, caches, notebooks.

### 22.2. Split Membership Is Sensitive

Recording whether a person sat in train vs. test leaks dataset membership. Keep membership lists gated and keep raw subject IDs and seed maps out of public artifacts.

### 22.3. ML Target Leakage

Future labels leaking into training features distort offline accuracy; pair lineage dependency checks with point-in-time validation tests.

### 22.4. Security Data Leakage

Training corpora containing unneeded raw PII breach minimization—separate from target leakage—requiring field allowlists, classifications, egress reviews, and retention.

### 22.5. Test Files Are Not Automatically Less Sensitive

Renaming a production dump to `test.csv` never lowers classification; record true sources and vetted sanitization methods.

### 22.6. Historical Training Snapshots After Expiry

Training files may purge on TTL while trained weights live on. Keep lineage to scope model impact upon deletion or quality defects—**never claim file deletion wiped the model**.

## 23. Model Lineage: Datasets Do Not End at Training

Model binaries, checkpoints, LoRA adapters, evaluation decks, inference logs, and serving bundles all descend from datasets.

### 23.1. Extended Graph

~~~mermaid
flowchart LR
    A["Source datasets + approved scope"] --> B["Feature dataset v4"]
    B --> C["Training snapshot v7"]
    B --> D["Validation snapshot v3"]
    C --> E["Training run RUN-101"]
    D --> E
    E --> F["Model artifact v8"]
    F --> G["Model deployment"]
    G --> H["Inference telemetry / outputs"]
    C --> I["Checkpoint/cache artifacts"]
    D --> J["Evaluation reports"]
~~~

### 23.2. Model Lineage Does Not Explain Single Predictions

`TRAINED_ON` links datasets to artifacts without isolating individual training-row responsibility for specific predictions—causal attribution requires separate techniques and assumptions.

### 23.3. Deleted Data vs. Model Weights

Deleting training CSVs leaves learned weight influence intact; governance evaluates unlearning, retraining, retirement, or provider deletions rather than declaring `"completely erased"`.

### 23.4. Inference Prompts and Logs

Production inference collects runtime user prompts and outputs—a distinct data stream governed separately from training lineage.

### 23.5. Govern Evaluation Corpora Too

Holdout benchmarks and vendor eval sets frequently hold real customer inputs and human annotations requiring matching lineage and cleanup.

## 24. RAG Lineage: Documents -> Chunks -> Embeddings -> Retrieval

RAG multiplies derived assets: extracted text, chunks, vectors, index metadata, caches, and runtime prompt contexts.

### 24.1. RAG Lineage Chain

~~~mermaid
flowchart TD
    A["Approved source document version"] --> B["Text extraction and sanitization"]
    B --> C["Chunk set with source/version refs"]
    C --> D["Embedding/vector index version"]
    D --> E["ACL-checked retrieval"]
    E --> F["Prompt context / tool response"]
    F --> G["Model response"]
    G --> H["Optional output/log/export"]
    I["Current classification + access policy"] --> E
    J["Deletion registry / correction events"] --> D
    J --> E
~~~

### 24.2. Bind Chunk IDs to Source Versions

Updated PDFs alter chunk boundaries; store `documentRef`/version, `chunkRangeRef`, transform version, and index version so deletions purge obsolete vectors accurately.

### 24.3. Embeddings Are Not Public by Default

Vectors retain semantic cues and combine with metadata; apply purpose, ACLs, retention, and output assessments rather than ignoring risk because text isn't printed verbatim.

### 24.4. Pre-Retrieval Authorization

Lineage locates source docs and chunks, while retrieval services enforce **active user/tenant/compartment ACLs** ahead of prompt assembly.

### 24.5. RAG Corpus Deletion

Deleting or correcting a document triggers finding chunk sets, vector indexes, metadata, retrieval caches, prompt traces, and exports, rebuilding/verifying indexes while handling backups and vendor caches separately.

### 24.6. Prompt Injection and Provenance

Source trust tags separate untrusted retrieved documents from system instructions—**provenance never promotes untrusted document text into policy**.

## 25. Pseudonymization, Aggregation, and Declassification

Transformations labeled "anonymization" require rigorous verification.

### 25.1. Hashing and Tokenization

Phone/email hashes invite dictionary guessing and cross-dataset linkage; tokens depend on lookup custody. Log `transformRef` and `keyPolicyRef` in lineage—**never log keys or secrets**.

### 25.2. Masking

Masking reporting views leaves upstream raw sources, staging caches, logs, and debug files exposed—map actual representations and copy scopes clearly.

### 25.3. Aggregation

Daily regional counts reduce direct identifiers yet remain vulnerable to small cohorts and multi-report differencing; pair with k-style thresholds, suppression/noise reviews, and explicit declassification sign-offs.

### 25.4. Differential Privacy

When claiming formal DP, log exact mechanisms/versions, privacy budgets, population units, composition rules, and reviews—never call arbitrary jitter `"DP"`, and note lineage cannot redeem flawed math.

### 25.5. Authorized Declassification

Lowering labels demands explicit approvers, rationale, scopes, policy versions, transform refs, and test evidence—never auto-public simply for lacking direct IDs.

## 26. Lineage-Driven Deletion: Impact Analysis Before Action

Lineage shines when records, columns, or datasets require deletion or restriction.

### 26.1. Deletion Request Inputs

- Trusted deletion/correction event or verified subject request.
- Source `datasetRef`, `recordRef`/`fieldRef`, and version.
- Authority, purpose, and policy scope.
- Effective timestamp, active holds, and retention rules.
- Accountable owners and downstream custodians.

### 26.2. Discover Downstream Candidates

Traverse `DERIVED_FROM`, `COPIED_FROM`, `EXPORTED_TO`, `TRAINED_ON`, and `EMBEDDED_FROM` from the source version to enumerate candidate snapshots, files, materializations, caches, features, indexes, models/checkpoints, and external recipients.

### 26.3. Never Assume Every Candidate Holds the Subject

Filtered tables or partial windows may contain zero trace of the subject; verify authorized record/partition membership before destructive action.

### 26.4. Actions Tailored per Target Type

| Downstream asset | Likely action required |
| --- | --- |
| Raw warehouse rows | Delete/update per active policy and holds |
| Materialized views | Refresh, rebuild, or retire version |
| Feature stores | Delete or recompute affected keys/windows |
| Training snapshots | Dispose or rebuild per obligations |
| Model artifacts | Assess retraining, unlearning, or retirement |
| Vector indexes | Purge affected chunks, reindex, and verify |
| BI exports | Revoke/delete per copy and coordinate recipients |
| Caches/search | Invalidate and verify live responses |
| Immutable backups | Enforce rotation, ACLs, and restore tombstones |
| External partners/vendors | Issue scoped deletion requests and verify ACKs |

### 26.5. Deletion Evidence Tracks Actual Outcomes

A `DELETE_REQUESTED` edge proves nothing about storage deletion; record per-copy results (`pending`, `held`, `unknown`), versions, `evidenceRef`, and timestamps without claiming global erasure blindly.

### 26.6. Block Resurrection on Replay

Restores, replays, and reindexing against historical snapshots must enforce active deletion ledgers and tombstones prior to serving.

## 27. Retention, Legal Holds, and Lifecycles of Derivatives

Derived assets carry distinct timelines by purpose and record family.

### 27.1. Never Apply One Blanket TTL Across the Graph

Orders obey business rules, raw support exports expire swiftly, training sets obey ML governance, and inference logs hold shorter windows—sensitivity labels alone never dictate exact durations.

### 27.2. Retention Triggers

Count durations from transaction completion, case closure, training completion, model retirement, or approval events—capturing trigger refs, policy versions, timezones, and owners cleanly.

### 27.3. Scoped Legal Holds

Scope holds tightly to relevant cases/records/copies rather than freezing whole datasets indefinitely; block deletion while held and re-evaluate upon hold release.

### 27.4. Source vs. Derivative Drift

Materialized views outliving expired sources signal `RETENTION_DRIFT`. Preserved backups never license launching fresh analytics pipelines.

### 27.5. Keep Minimal Lineage Post-Deletion

Audits may require retaining minimal deletion/lineage proofs under scheduled retention—stripping raw PII, SQL literals, and payloads completely while gating graph metadata itself.

### 27.6. Immutable Snapshots and Object Versions

Delete markers, immutable locks, and deduplicated chunks behave differently from physical wipes; state realistic deletion semantics and enforce restore gates.

## 28. Illustrative Versioned Lineage Event JSON

Custom **educational schema** inspired by run/dataset lineage specs—not a claim of drop-in compatibility with any specific vendor format; validate schemas and map adapters in production.

~~~json
{
  "eventType": "DATASET_RUN_COMPLETED",
  "eventVersion": "lineage-event-v1",
  "eventRef": "EVENT-DEMO-2048",
  "runRef": "RUN-ETL-2048",
  "jobRef": "delivery-analytics-projection",
  "workloadRef": "WORKLOAD-CONTROLLED",
  "tenantScopeRef": "TENANT-SCOPE-APPROVED",
  "occurredAt": "2026-11-30T08:00:00Z",
  "codeVersionRef": "GIT-COMMIT-OPAQUE",
  "configVersionRef": "CONFIG-APPROVED-V3",
  "inputs": [
    {
      "datasetRef": "orders",
      "versionRef": "SOURCE-SNAPSHOT-V17",
      "schemaRef": "orders-schema-v5",
      "fieldsRead": ["tenant_ref", "order_ref", "completed_at"],
      "watermarkRef": "SOURCE-COMMIT-OPAQUE"
    },
    {
      "datasetRef": "approved_delivery_events",
      "versionRef": "EVENT-WINDOW-V6",
      "schemaRef": "events-schema-v2",
      "fieldsRead": ["tenant_ref", "order_ref", "status"],
      "watermarkRef": "CDC-CHECKPOINT-OPAQUE"
    }
  ],
  "outputs": [
    {
      "datasetRef": "completed_delivery_projection",
      "versionRef": "WAREHOUSE-V18",
      "schemaRef": "projection-schema-v3",
      "manifestRef": "CONTROLLED-MANIFEST-REF",
      "fieldsWritten": ["order_ref", "completed_at", "final_delivery_status"],
      "publicationState": "VERIFIED"
    }
  ],
  "transformation": {
    "type": "JOIN_FILTER_PROJECT",
    "logicVersionRef": "SQL-TEMPLATE-V3",
    "fieldMappingRef": "CONTROLLED-FIELD-MAPPING",
    "approvedProjectionRef": "ORDER-DELIVERY-PROFILE"
  },
  "governance": {
    "purposeRef": "APPROVED_DELIVERY_ANALYTICS",
    "classificationPolicyRef": "DATA-LABEL-V4",
    "retentionRuleRef": "APPROVED-DATASET-SCHEDULE",
    "recipientScopeRef": "INTERNAL-APPROVED-ANALYTICS",
    "obligationRefs": ["COMPARTMENT-APPROVED"]
  },
  "quality": {
    "recordCount": 1000,
    "schemaValidated": true,
    "snapshotConsistent": true,
    "coverage": "RUNTIME_AND_MANIFEST_VERIFIED"
  }
}
~~~

### 28.1. Zero Raw Records Inside Events

Events carry opaque refs and metadata exclusively—never raw values, credentials, or customer rows; restrict small `recordCount` visibility where sensitive.

### 28.2. Runtime Events vs. Output Proofs

Job completion signals one step without proving storage commit or readability; verify manifests, integrity, availability, and partial-commit reconciliations.

### 28.3. Event Time vs. Receipt Time

Deduplicate delayed/retried events via `eventRef`/`runRef` preserving correction history accurately.

## 29. YAML Policy-as-Code for Dataset Lineage

**Illustrative design specification**, not native syntax for Spring Boot, OpenLineage, Spark, or specific catalogs; wire real adapters, validators, and authoritative registries in production.

~~~yaml
policy_id: GOVERNED-DATASET-LINEAGE-EXAMPLE
version: 2
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Analytics and AI
topic: Data lineage for datasets

governance:
  accountable_data_owner_role: domain_data_owner
  steward_role: analytics_data_steward
  technical_operator_role: lineage_platform_team
  security_reviewer_role: data_security
  privacy_legal_review: when_applicable
  separate_approvals_for:
    - cross_tenant_data_join
    - declassification_of_sensitive_output
    - new_external_recipient
    - deleting_held_or_required_copies
    - model_training_purpose_change

datasets:
  identity:
    required:
      - tenant_scope_ref
      - dataset_ref
      - version_ref
      - schema_version
      - representation
  inventory:
    required_fields:
      - owner_role
      - business_purpose_ref
      - approved_field_profile_ref
      - effective_classification_ref
      - retention_rule_ref
      - access_policy_ref
    unknown_label: RESTRICT_AND_REVIEW
    missing_retention: OWNER_REVIEW_REQUIRED

lineage:
  event_capture:
    job_run_ref: required
    input_output_versions: required
    transformation_type: required
    code_or_sql_template_version: required
    execution_status: required
    observed_at: required
    evidence_ref: required_when_available
  levels:
    dataset: required
    column: where_supported_and_approved
    partition: where_available
    record: only_for_scoped_authorized_workflows
  source:
    static_declaration: supported
    runtime_observation: preferred_for_actual_execution
    storage_discovery: required_for_orphan_detection
  quality:
    missing_event: UNKNOWN_NOT_ABSENT
    partial_run: NOT_PUBLISHED_AS_COMPLETE
    unverified_claim: REVIEW_REQUIRED
    stale_observation: FLAG_FRESHNESS_GAP
    cyclic_version_graph: FLAG_FOR_REVIEW

transformation_controls:
  schema_projection_allowlist: required
  cross_tenant_join: explicitly_authorized_only
  no_raw_payment_credentials: true
  no_unapproved_personal_contact_fields: true
  reclassification_after_join_or_aggregation: required
  masking_does_not_prove_anonymity: true
  declassification_requires_signed_review_ref: true
  unknown_fields_block_unreviewed_export: true

analytics_and_ai:
  feature_store:
    record_feature_definition_version: true
    record_offline_online_representations: true
    record_point_in_time_join_policy: true
  training:
    record_snapshot_and_split_ref: true
    record_model_training_run_ref: true
    record_provider_and_recipient_scope: true
    record_evaluation_dataset_ref: true
  rag:
    record_document_version_to_chunk_index_mapping: true
    enforce_current_acl_before_retrieval: true
    carry_classification_into_vector_metadata: where_supported
    reindex_or_remove_on_approved_deletion: true
  model_deletion:
    never_claim_training_data_erased_from_weights_by_file_delete: true
    require_model_impact_review: when_applicable

retention_and_deletion:
  resolved_schedule_from_authoritative_registry: required
  per_copy_category_clock: required
  scoped_holds: enforce
  source_deletion_event: trigger_downstream_impact_plan
  subject_membership: use_authorized_verification
  unknown_lineage: include_in_limitation_report
  prevent_restore_or_replay_resurrection: true
  actual_provider_deletion_evidence: required_for_verified_state

security:
  workload_identity: verified
  tenant_isolation: enforced_on_all_graph_queries
  purpose_based_read_access: required
  metadata_may_be_sensitive: true
  raw_record_values_in_lineage_events: prohibited_by_default
  raw_sql_literals_and_credentials: prohibited
  lineage_query_audit: required_for_sensitive_scopes
  storage_and_transport_encryption: approved_platform_baseline

monitoring:
  - lineage_event_coverage
  - runtime_vs_declared_dependency_drift
  - orphan_datasets_and_unregistered_exports
  - unknown_and_partial_evidence
  - schema_and_label_propagation_drift
  - unauthorized_recipient_edges
  - retention_expired_downstream_copies
  - deletion_propagation_backlog
  - restore_resurrection_failures
  - metadata_leakage_regressions

change_triggers:
  - new_column_or_dataset_version
  - changed_sql_or_feature_definition
  - new_destination_or_external_provider
  - classification_or_purpose_change
  - hold_or_deletion_event
  - model_training_or_rag_corpus_update
  - storage_or_replication_topology_change
~~~

### 29.1. Never Treat YAML as Enforcement

Enforcement happens through verified identities, policy services, schema validators, and CI gates—pipelines missing allowlists still run `SELECT *` while lineage merely observes the mistake.

### 29.2. `Unknown` Demands Action

Unobserved notebooks or partner exports denote coverage gaps with owners, never "100% lineage complete."

### 29.3. Separate Retention for Graph Metadata

Lineage audits often follow different schedules than raw datasets; enforce dedicated permissions and minimal references without sneaking raw payloads into metadata.

## 30. SQL: Modeling Dataset Versions, Job Runs, and Edges

PostgreSQL-style illustrative DDL; production teams design composite keys, constraints, partitioning, indexes, RLS, migrations, and audits. **Never store raw rows in lineage tables.**

~~~sql
CREATE TABLE governed_dataset_versions (
    version_ref           TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    dataset_ref           TEXT NOT NULL,
    representation        TEXT NOT NULL,
    schema_version        TEXT NOT NULL,
    owner_ref             TEXT NOT NULL,
    purpose_ref           TEXT NOT NULL,
    classification_ref    TEXT NOT NULL,
    retention_rule_ref    TEXT NOT NULL,
    access_policy_ref     TEXT NOT NULL,
    lifecycle_state       TEXT NOT NULL,
    source_manifest_ref   TEXT,
    created_at            TIMESTAMPTZ NOT NULL
);

CREATE TABLE governed_job_runs (
    run_ref               TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    job_ref               TEXT NOT NULL,
    code_version_ref      TEXT NOT NULL,
    config_version_ref    TEXT,
    purpose_ref           TEXT NOT NULL,
    run_state             TEXT NOT NULL,
    started_at            TIMESTAMPTZ NOT NULL,
    completed_at          TIMESTAMPTZ,
    evidence_ref          TEXT
);

CREATE TABLE governed_lineage_edges (
    edge_ref              TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    from_version_ref      TEXT NOT NULL,
    to_version_ref        TEXT NOT NULL,
    producing_run_ref     TEXT NOT NULL,
    relation_type         TEXT NOT NULL,
    transform_ref         TEXT NOT NULL,
    evidence_state        TEXT NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (from_version_ref)
      REFERENCES governed_dataset_versions(version_ref),
    FOREIGN KEY (to_version_ref)
      REFERENCES governed_dataset_versions(version_ref),
    FOREIGN KEY (producing_run_ref)
      REFERENCES governed_job_runs(run_ref)
);

CREATE TABLE governed_field_lineage (
    field_edge_ref        TEXT PRIMARY KEY,
    edge_ref              TEXT NOT NULL,
    input_field_ref       TEXT NOT NULL,
    output_field_ref      TEXT NOT NULL,
    influence_type        TEXT NOT NULL,
    mapping_version_ref   TEXT NOT NULL,
    FOREIGN KEY (edge_ref)
      REFERENCES governed_lineage_edges(edge_ref)
);

CREATE TABLE governed_lineage_findings (
    finding_ref           TEXT PRIMARY KEY,
    tenant_scope_ref      TEXT NOT NULL,
    subject_version_ref   TEXT NOT NULL,
    finding_category      TEXT NOT NULL,
    evidence_ref          TEXT,
    confidence_state      TEXT NOT NULL,
    owner_role            TEXT NOT NULL,
    resolution_state      TEXT NOT NULL,
    detected_at           TIMESTAMPTZ NOT NULL
);
~~~

### 30.1. Add Composite Tenant Constraints

Single-column foreign keys cannot prevent accidental cross-tenant edges; enforce composite tenant FKs or transactional checks + RLS, verified by negative cross-tenant tests.

### 30.2. Separate Staging for Unregistered Discoveries

Orphan objects/exports found outside catalogs lack `versionRef`; stage them in `unregistered_dataset_discoveries` for owner mapping and review.

### 30.3. Multi-Input/Multi-Output Runs

Jobs joining three datasets to emit two targets link via `producing_run_ref`; optionally model explicit job `READS`/`WRITES` edges so non-participating inputs aren't falsely tied to unrelated outputs.

### 30.4. Guard Catalog Access

Catalog tables expose asset existence, sources, and purposes—enforce actor/tenant/compartment/purpose checks ahead of graph APIs rather than opening tables broadly.

## 31. SQL: Directed-Graph Impact Analysis

Illustrative **PostgreSQL recursive CTE** traversing downstream dataset versions from a source version with depth bounds and cycle prevention—returning **candidates for review**, not blind deletion targets.

~~~sql
WITH RECURSIVE downstream AS (
    SELECT
        v.tenant_scope_ref,
        v.version_ref,
        0 AS depth,
        ARRAY[v.version_ref]::TEXT[] AS visited
    FROM governed_dataset_versions v
    WHERE v.tenant_scope_ref = :verified_tenant_ref
      AND v.version_ref = :approved_source_version_ref

    UNION ALL

    SELECT
        e.tenant_scope_ref,
        e.to_version_ref AS version_ref,
        d.depth + 1 AS depth,
        d.visited || e.to_version_ref AS visited
    FROM downstream d
    JOIN governed_lineage_edges e
      ON e.tenant_scope_ref = d.tenant_scope_ref
     AND e.from_version_ref = d.version_ref
    WHERE d.depth < :approved_max_depth
      AND NOT e.to_version_ref = ANY(d.visited)
)
SELECT DISTINCT
    d.tenant_scope_ref,
    d.version_ref,
    v.dataset_ref,
    v.representation,
    v.lifecycle_state
FROM downstream d
JOIN governed_dataset_versions v
  ON v.version_ref = d.version_ref
 AND v.tenant_scope_ref = d.tenant_scope_ref
WHERE d.depth > 0
ORDER BY v.dataset_ref, d.version_ref;
~~~

### 31.1. Bound Recursive Traversals

Large DAGs fan out rapidly; enforce max depth, timeouts, row caps, and indexed views while blocking unauthorized cross-tenant metadata returns.

### 31.2. Filter Meaningful Relation Types

`TRAINED_ON`, `SNAPSHOT_OF`, and `EXPORTED_TO` demand different workflows than `DERIVED_FROM`. Filter by `relationType`, validity, and scope during impact assessments.

### 31.3. Never Blindly Delete Every Returned Node

Verify subject membership, active holds/obligations, and proper actions (recompute, reindex, retrain review) before acting.

### 31.4. Missing Edges Create False Negatives

SQL traverses recorded edges only; combine independent storage discovery, export ledgers, runtime telemetry, and connector coverage reports.

### 31.5. Versioned Nodes Prevent False Cycles

Treating logical names as nodes collapses multi-run refreshes into loops; versioning nodes alongside `visited` paths ensures finite traversal cleanly.

## 32. SQL: Column Analysis and Reclassification Impact

When a source field upgrades to Restricted, trace downstream field edges needing review:

~~~sql
SELECT DISTINCT
    e.to_version_ref,
    v.dataset_ref AS output_dataset,
    f.output_field_ref,
    f.influence_type,
    e.transform_ref,
    e.evidence_state
FROM governed_lineage_edges e
JOIN governed_field_lineage f
  ON f.edge_ref = e.edge_ref
JOIN governed_dataset_versions v
  ON v.version_ref = e.to_version_ref
 AND v.tenant_scope_ref = e.tenant_scope_ref
WHERE e.tenant_scope_ref = :verified_tenant_ref
  AND e.from_version_ref = :source_version_ref
  AND f.input_field_ref = :approved_source_field_ref;
~~~

### 32.1. Influence Types Matter

Columns appearing in `WHERE`/`JOIN` shape outputs without appearing in `SELECT`. Record indirect dependencies or document parser limits explicitly.

### 32.2. Multi-Hop Column Impact Needs Field Graphs

This query inspects one hop only; build multi-hop field-instance graphs with bounded traversal when transitive column tracking is required.

### 32.3. Policy Engines Determine Labels

Label mismatches trigger taxonomy, compartment, purpose, and declassification checks rather than letting lineage guesses downgrade classifications.

## 33. Java/Spring Boot: Types for Run and Lineage Events

**Architectural illustrations**, not complete production libraries with transaction management, auth, and multi-tenant isolation.

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedLineageProducer(
    String workloadRef,
    String authorizedTenantScopeRef,
    String approvedPurposeRef
) {}

public record DatasetVersionRef(
    String datasetRef,
    String versionRef,
    String schemaVersionRef,
    String representation
) {}

public record DatasetRunEvent(
    String eventRef,
    String runRef,
    String jobRef,
    String codeVersionRef,
    String transformVersionRef,
    Instant occurredAt,
    List<DatasetVersionRef> inputs,
    List<DatasetVersionRef> outputs,
    String approvedProjectionRef,
    String evidenceRef,
    String runState
) {}

public enum LineageEvidenceState {
    DECLARED,
    RUNTIME_OBSERVED,
    MANIFEST_VERIFIED,
    UNKNOWN
}

public record ImpactCandidate(
    DatasetVersionRef target,
    String relationType,
    LineageEvidenceState evidenceState,
    String reviewReason
) {}

public record ImpactReport(
    String requestRef,
    List<ImpactCandidate> candidates,
    boolean coverageComplete,
    List<String> limitations
) {}
~~~

### 33.1. Never Accept `VerifiedLineageProducer` From Arbitrary Client JSON

Resolve verified workload identities from infrastructure authentication rather than client-supplied tenants or purposes.

### 33.2. Keep Raw Rows and Raw SQL Out of Run Events

Events carry asset/transform/evidence refs; isolated query diagnostics require sanitization and strict ACLs.

### 33.3. Graphs Alone Do Not Know Uninstrumented Copies

Compute `ImpactReport.coverageComplete` from connector health and discovery scans—never merely from having finished reading recorded graph rows.

## 34. Java/Spring Boot: Validated Lineage Event Ingestion Service

Illustrates **authorized metadata capture**; implement persistence, schema validation, outboxes, reconciliation, and RLS per project.

~~~java
import org.springframework.stereotype.Service;

@Service
public final class GovernedLineageEventService {
    private final LineageEventAuthorizer authorizer;
    private final LineageEventValidator validator;
    private final LineageRegistry registry;
    private final SafeLineageAudit audit;

    public GovernedLineageEventService(
        LineageEventAuthorizer authorizer,
        LineageEventValidator validator,
        LineageRegistry registry,
        SafeLineageAudit audit
    ) {
        this.authorizer = authorizer;
        this.validator = validator;
        this.registry = registry;
        this.audit = audit;
    }

    public void capture(
        VerifiedLineageProducer producer,
        DatasetRunEvent event
    ) {
        authorizer.requireProducerScope(producer, event);
        validator.requireValidSchemaAndSafeMetadata(event);
        validator.requireInputsOutputsInAuthorizedScope(
            producer, event
        );

        if (!"COMPLETED".equals(event.runState())) {
            registry.recordRunStateWithoutPublishingOutput(
                producer, event
            );
            audit.recordMetadataOnly(
                event.eventRef(), event.runRef(), "RUN_NOT_PUBLISHED"
            );
            return;
        }

        // Must be backed by a real output/manifest check.
        if (!validator.outputManifestsVerified(event)) {
            registry.recordPendingVerification(producer, event);
            audit.recordMetadataOnly(
                event.eventRef(), event.runRef(), "PENDING_VERIFICATION"
            );
            return;
        }

        // Idempotent eventRef/runRef + version constraints
        // are required in the persistence implementation.
        registry.upsertVerifiedLineage(producer, event);
        audit.recordMetadataOnly(
            event.eventRef(), event.runRef(), "LINEAGE_RECORDED"
        );
    }
}

interface LineageEventAuthorizer {
    void requireProducerScope(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );
}

interface LineageEventValidator {
    void requireValidSchemaAndSafeMetadata(DatasetRunEvent event);

    void requireInputsOutputsInAuthorizedScope(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );

    boolean outputManifestsVerified(DatasetRunEvent event);
}

interface LineageRegistry {
    void recordRunStateWithoutPublishingOutput(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );

    void recordPendingVerification(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );

    void upsertVerifiedLineage(
        VerifiedLineageProducer producer, DatasetRunEvent event
    );
}

interface SafeLineageAudit {
    void recordMetadataOnly(
        String eventRef, String runRef, String outcome
    );
}
~~~

### 34.1. Key Limitations

- `runState` and record fields require strict enum/version validation in production.
- Omits outbox/transaction isolation and race handling between manifests and event commits.
- Never trust caller-supplied classification or retention values.
- Does not reconcile unregistered discovered copies.
- Omits per-query graph ACL checks.
- Test dependency libraries so third-party frameworks do not log raw arguments silently.

### 34.2. "Verified" Requires Real Implementation

`outputManifestsVerified` must inspect storage objects, versions, schemas, and counts—not a client-submitted boolean flag.

### 34.3. Never Publish Partial Outputs as Ready

ETL jobs staging Parquet files prior to commits leave unreadable/incomplete artifacts; distinguish staged, committed, and verified states with orphan cleanup.

## 35. Pseudocode: Impact Analysis Upon Deletion or Reclassification

Data owners and deletion workflows query lineage to build **review plans**, never blindly purging every reachable node.

~~~text
function assessDownstreamImpact(request):
    actor = identity.verifyAuthorizedRequester(request.actor)

    source = catalog.resolveControlledSource(
        request.sourceRef,
        actor.authorizedTenantScope
    )

    if not authorization.allowed(actor, source, request.action):
        return DENY

    policy = policyRegistry.loadCurrentPolicy(source)
    change = workflow.verifyTrustedChangeOrDeletionCase(request)

    if not change.authorized():
        return DENY

    graph = lineageGraph.traverseDownstream(
        sourceVersion = change.sourceVersion,
        maxDepth = approvedTraversalBudget,
        tenantScope = actor.authorizedTenantScope,
        includeRelations = approvedImpactRelations
    )

    candidates = []
    for target in graph.reachableTargets:
        exactScope = scopeResolver.verifyMembershipOrDependency(
            source, target, change.recordOrFieldScope
        )

        if exactScope.unknown():
            candidates.add(reviewCandidate(
                target, "MEMBERSHIP_UNKNOWN"
            ))
            continue

        obligations = governance.resolveCurrentObligations(target)
        hold = holdRegistry.currentEffectiveHold(target)

        if hold.applies():
            candidates.add(restrictAndReview(
                target, hold.reference
            ))
            continue

        if not authorization.canRemediateTarget(target, change):
            candidates.add(ownerReview(target))
            continue

        candidates.add(remediationPlanner.planByType({
            target,
            exactScope,
            changeType: change.type,
            currentRetention: obligations.retention,
            currentLabel: obligations.classification,
            recipientScope: obligations.recipient,
            targetRepresentation: target.representation
        }))

    candidates.addAll(
        discovery.reconcileUnregisteredCopiesAndExports(
            source, change
        )
    )

    report = impactLedger.persistMetadataOnly({
        sourceRef: source.opaqueRef,
        candidates,
        coverage: graph.coverage,
        limitations: graph.unknownEdges,
        policyVersion: policy.version
    })

    return REPORT_FOR_APPROVED_ACTIONS_AND_REVIEW
~~~

### 35.1. Revalidate Before Destructive Actions

Holds, retention, recipients, and rights shift between planning and execution; re-verify current policies and hold states at execution time, routing uncertain targets to review.

### 35.2. Some Targets Need Recomputation, Not Deletion

Aggregates may need window recomputation; training sets may need rebuilding and model evaluation; partner exports need recipient coordination.

### 35.3. Never Auto-Claim "Model Erased"

`TRAINED_ON` links artifacts to corpora without proving how weights retained or dropped single records; model actions rely on specialist review, obligations, and evidence.

### 35.4. Traversal Coverage Is Rarely 100%

Notebooks, ad-hoc exports, logs, and external AI providers leave gaps; document unknown scopes, owners, and follow-up actions rather than claiming total remediation.

## 36. Reproducibility and Lineage Correctness

Lineage supports model/analytics explainability alongside security.

### 36.1. Reproducible Run Manifests

Include:
- Exact input dataset versions and snapshot consistency cutoffs.
- Query/transform logic versions.
- Code commits and config versions.
- Library, runtime, and container versions.
- Random seeds and their behavioral scope.
- Timezone, currency, and unit semantics.
- Partition, window, and filter specifications.
- Output manifests, hashes, and schema versions.
- Nondeterminism notes (external APIs, concurrent mutations, lookup tables).

### 36.2. Byte-Equal Is Not Business-Correct

Matching checksums still fail business rules if tenant joins broke, currencies rounded wrongly, or timezones drifted—pair lineage with data-quality tests.

### 36.3. Nondeterministic Transforms

Sampling, approximate sketches, or generative calls yield varying bytes on re-runs; document expected tolerances, seeds, model versions, and methodology.

### 36.4. Never Archive Raw Rows Solely to Prove Reproducibility

Manifests, `snapshotRefs`, and controlled archives cover most needs without turning lineage services into raw duplicate stores.

## 37. Orphan Dataset Detection and Reconciliation

Graphs fed strictly by registered jobs miss ad-hoc SQL dumps, notebooks, BI downloads, and manual copies.

### 37.1. Observed vs. Expected

- **Expected**: assets/copies aligned with approved pipelines, purposes, recipients, and retention.
- **Observed**: storage, warehouse, BI, and provider inventories plus runtime events within scope.
- **Findings**: `UNREGISTERED_DATASET`, `UNKNOWN_OWNER`, `EXTRA_COPY`, `STALE_VERSION`, `LABEL_DRIFT`, `ACCESS_DRIFT`, `RETENTION_DRIFT`, or `MISSING_EXPECTED`.

### 37.2. Reverse Discovery Joins

Scan storage inventories for assets lacking catalog nodes/versions rather than traversing strictly from registered sources. Route discoveries to owners—never auto-delete orphans blindly, as they may hold legal holds or evidence.

### 37.3. Incomplete Discovery Is Never a Clean Report

HTTP 403 errors, timeouts, or skipped object-version histories yield `UNKNOWN` coverage, never "zero shadow copies." Remediate observation blind spots.

### 37.4. Post-Policy-Change Drift

When a source upgrades to Restricted while downstream marts read Internal, impact traversals highlight gaps so backend IAM permissions—not just graph tags—get tightened.

### 37.5. Pending Deletions

`DELETE_REQUESTED` edges alongside active object versions or live RAG chunks reflect reconciliation failures caught only by inspecting live target stores.

## 38. Lineage Access Control: RBAC, ABAC, and Separation of Duties

Lineage graphs map business architectures, external partners, field classifications, and record membership.

### 38.1. Consumer Roles

| Actor | Appropriate access | Must not receive by default |
| --- | --- | --- |
| Data steward | Domain catalog and lineage | Raw dataset downloads |
| Data owner | Approve policies/purposes, review impact | Bypass holds/tenant bounds |
| Pipeline operator | Emit run metadata in workload scope | Arbitrarily mark outputs Public |
| Security/privacy reviewer | Inspect labels, obligations, evidence needed | Unrestricted org-wide metadata exports |
| Data analyst | Lineage of authorized datasets | Subject-membership indexes |
| MLOps engineer | Project model/feature lineage | Raw personal contacts |
| Deletion operator | Execute approved disposal plans | Delete held evidence improperly |
| Auditor | Scoped read-only evidence | Alter graphs or read raw payloads |
| External partner | Contract-scoped receipts only | Internal dependency graphs |

### 38.2. Enforce at APIs and Storage

UI hiding fails if graph APIs leak cross-tenant nodes; enforce resource, action, purpose, and tenant filters server-side.

### 38.3. Audit Metadata Queries Too

Probing subject-level deletion impact or Restricted assets is sensitive; log `actorRef`, scope, action, and outcome without raw payloads or SQL literals.

### 38.4. Separate Workload Writers From Readers and Remediators

Lineage-writing service accounts should never gain raw data read or target `DELETE` privileges; isolate producers, viewers, reviewers, and execution workers.

### 38.5. Cross-Tenant Joins and Traversals

Edges crossing tenants demand explicit authorization and recipient controls rather than open graph traversal.

## 39. Lineage Threat Model and Security Risks

Lineage concentrates architectural, vendor, classification, and flow maps in one catalog.

### 39.1. Common Threats

- **Metadata exfiltration:** unauthorized readers discover restricted sources, vendors, or training lineage.
- **Event spoofing:** rogue workloads emit fake lineage claiming sanitization occurred.
- **Provenance tampering:** altered run/manifest refs conceal source origins.
- **Cross-tenant edges:** faulty or malicious edges connect Tenant A inputs to Tenant B outputs.
- **SQL literal leakage:** captures store raw emails, tokens, or IDs inside SQL metadata.
- **Traversal overreach:** unbounded impact queries map entire consumer/vendor networks.
- **Stale classifications:** upstream upgrades leave downstream catalog labels outdated.
- **Delete spoofing:** jobs emit `DELETE_SUCCESS` without purging bytes.
- **Missing events:** notebooks, manual exports, and partial fails go ungraphed.
- **Retention abuse:** preserving full record mappings forever under "governance" excuses.
- **Indirect membership disclosure:** graph queries confirm whether `recordRef X` entered training.

### 39.2. Defense in Depth

Combine workload auth, strict schema validation, signed/verified run refs where applicable, tamper-evident/append-only logs, graph ACLs, allowlisted metadata, finite retention, and independent storage discovery.

### 39.3. Data Poisoning in Analytics/AI

Lineage locates which input versions/producers fed poisoned models, yet content validation and training gates must defend data integrity independently.

### 39.4. Graph Queries as Side Channels

Querying "did `recordRef X` enter training?" leaks membership even without raw values; protect sensitive lookups with actor verification, aggregation, and output minimization.

## 40. Technical Evidence: Integrity, Confidence, and Run Lifecycles

**Graph completeness** and **evidence integrity** are distinct goals; a full DAG built from spoofed calls remains untrustworthy.

### 40.1. Run Lifecycle States

~~~text
REGISTERED
  -> STARTED
  -> INPUT_SNAPSHOT_RESOLVED
  -> PROCESSING
  -> OUTPUT_STAGED
  -> OUTPUT_VALIDATED
  -> OUTPUT_COMMITTED
  -> LINEAGE_RECORDED

Failure at any step -> RETRYABLE / FAILED / REVIEW_REQUIRED
Never publish staged or unverified output as ready dataset.
~~~

### 40.2. Snapshot Consistency

Reading Table A at 09:00 and Table B at 09:05 across live updates skews outputs; pin transaction snapshots, watermarks, and source versions rather than relying on `runStartedAt`.

### 40.3. Hashes and Checksums

Byte digests verify representation integrity yet vary between compressed Parquet and CSV holding identical logical rows—and never verify field mapping, purpose, ACLs, or deletion.

### 40.4. Actual State vs. Events

Reconcile aborted table commits and orphaned object writes via idempotent `runRef`/`manifestRef` keys and storage verification.

### 40.5. Confidence Is Not a Made-Up Percentage

Record sources, scopes, timestamps, evidence tiers, and gaps directly rather than slapping `confidence=100%` onto unverified edges.

## 41. Lineage Monitoring and Metrics

Measure **coverage, freshness, actionability, and reporting honesty**.

| Metric | Question answered |
| --- | --- |
| % critical datasets with owner and version | Governance coverage |
| % critical jobs emitting runtime events | Capture coverage |
| % storage outputs mapped in catalog | Orphan detection |
| % edges with verified input/output versions | Evidence quality |
| % fields inside approved projections | Field minimization |
| Unreviewed schema/label drift count | Policy backlog |
| High-risk cross-tenant edges | Isolation exposure |
| Unregistered exports and notebook outputs | Shadow copies |
| Training/model versions holding snapshot refs | MLOps reproducibility |
| RAG index entries retaining `sourceVersion` refs | Content provenance |
| Deletion requests missing downstream maps | Deletion coverage gap |
| Stale downstream datasets post-correction | Quality / disposal lag |
| Expired assets pending disposal | Retention execution |
| Holds overdue for review | Over-retention |
| Restore/replay resurrected records | Deletion protection regressions |
| Graph query latency / max-depth blocks | Runtime reliability |
| `Unknown`/unverified lineage count | Uncertainty |
| Event lag, loss, and duplicate rates | Capture trustworthiness |
| Sensitive metadata leak findings | Lineage privacy |
| Unauthorized graph query attempts | Security monitoring |

### 41.1. Edge Counts Are Not Quality

Millions of edges missing versions, tenants, or exports fail real governance; track business and policy questions answered cleanly.

### 41.2. Never Drop `Unknown` From Denominators

A warehouse connector hitting 403 must lower coverage percentages honestly rather than claiming 100% across scanned nodes; report denominators, lag, freshness, and unknowns.

### 41.3. Keep Raw Identifiers Out of Metrics

Exclude phones, emails, tokens, and PII object keys from metric labels, and guard small counts against disclosure.

### 41.4. Track Impact Resolution Latency

Measure time from source schema/label/deletion triggers to downstream discovery, owner review, remediation, and actual verification.

## 42. Runbooks: Schema, Classification, or Purpose Changes

### 42.1. When Schemas Change

1. Receive schema-change event from trusted source.
2. Identify `datasetRef`/version, fields, and semantic shifts.
3. Traverse direct and transitive downstream scopes.
4. Inspect field/partition coverage and dynamic SQL/UDF unknowns.
5. Flag impacted BI dashboards, features, training jobs, and RAG pipelines.
6. Run contract tests covering types, units, nullability, and joins.
7. Publish updated approved projections and transform versions.
8. Migrate/rebuild targets per owner approvals.
9. Record exact run/manifest versions and verify data quality.
10. Notify downstream owners rather than altering history silently.

### 42.2. When Field Classifications Upgrade

1. Pull effective labels and reasons from authoritative catalogs.
2. Trace direct and indirect field dependencies.
3. Inspect whether downstream copies remain raw/linkable or hold vetted declassification.
4. Narrow access and copy exposure per risk and authority.
5. Check shares, vendors, BI exports, vector indexes, and training snapshots.
6. Update ACLs, tags, field profiles, and retention rules.
7. Run negative and positive access tests—never just update graph labels and walk away.

### 42.3. When Purpose Changes

Wanting delivery contacts for marketing ML requires a **fresh purpose approval**, never inheriting historical operational clearances; block or route for review upfront.

### 42.4. When Sources Are Corrected

Locate stale downstream versions, recompute against corrected inputs preserving full provenance, and assess model retraining/rollback if training corpora carried bad values.

## 43. Case Study: Data Lineage for Late-Delivery Forecasting

### 43.1. Context

Systems span Order DB, Delivery Events, Support Portal, data lake, warehouse, BI dashboards, feature store, training/eval datasets, model registry, and a RAG support bot under approved purpose **delivery tracking and delay prediction using strictly operational attributes**.

Sources:

~~~text
orders:
  tenant_ref
  order_ref
  completed_at
  customer_ref
  delivery_region
  payment_credential_ref

recipient_contact:
  order_ref
  recipient_name
  recipient_phone
  shipping_address

delivery_events:
  tenant_ref
  order_ref
  event_at
  event_type
  route_id
  actual_delivery_at

support_cases:
  case_ref
  order_ref
  ticket_status
  note_text
~~~

Classify per policy: e.g., phone/address Confidential, `payment_credential_ref` high-risk, `note_text` Unknown until reviewed.

### 43.2. Flawed Unminimized Pipeline

A notebook runs `SELECT *` over all four tables, joins on `orderRef` omitting `tenantRef`, writes training Parquet to object storage, trains a model, exports CSVs, and dumps `support_notes` into RAG while recording just `"data lake -> model"`.

Consequences:
- Ingests raw contacts and payment refs out of purpose.
- Mixes tenants via bad join keys.
- Loses snapshot/version provenance behind models.
- Embeds unclassified notes into vectors.
- Spawns ownerless CSV exports and object versions.
- Blocks propagation of source deletions/corrections to features and indexes.
- Transfers data to unreviewed providers.
- Fails to explain model drift.

### 43.3. Improved Design

1. **Source contracts:** Data owners restrict AI inputs to operational fields, banning raw phones and payment credentials.
2. **Ingestion:** CDC/batch jobs capture `datasetRef`/snapshots/watermarks and event versions.
3. **Projections:** SQL selects approved columns early with verified tenant predicates and composite keys.
4. **Warehouse:** Every materialized output records version, schema/field lineage, manifest, and effective label.
5. **Features:** Version feature specs, event-time windows, and point-in-time joins.
6. **Training:** Track snapshots, splits, code/configs, and model registry refs.
7. **RAG:** Index only cleared docs carrying chunk/source/index versions and enforce pre-retrieval ACLs.
8. **Copy inventory:** Track BI exports, eval artifacts, vendor transfers, notebook outputs, and restore test sets.
9. **Lifecycles:** Trigger impact plans, per-copy dispositions/recomputes, and restore gates on deletions/holds.
10. **Evidence:** Emit run manifests, coverage metrics, and metadata-only audits.

### 43.4. Improved Graph

~~~mermaid
flowchart LR
    A["orders v17"] --> C["approved_delivery_projection v3"]
    B["delivery_events v6"] --> C
    C --> D["delivery_mart v8"]
    D --> E["late_delivery_features v4"]
    E --> F["training_snapshot v7"]
    F --> G["model v8"]
    D --> H["BI dashboard v5"]
    I["approved_support_docs v2"] --> J["chunk_set v4"]
    J --> K["RAG index v5"]
    K --> L["support retrieval with ACL"]
    M["deletion/correction registry"] -. "revalidate" .-> D
    M -. "recompute/review" .-> E
    M -. "remove affected chunks" .-> K
~~~

### 43.5. Deletion Scenario

Upon verified order deletion:
- Trace affected `orders` versions/partitions and downstream consumers.
- Check actual warehouse/feature membership instead of assuming presence everywhere.
- Check retention, holds, and source families.
- Recompute/delete affected rows, materialized marts, features, and index chunks per policy.
- Review models trained on impacted snapshots without claiming file deletion wiped weights.
- Issue scoped requests to external recipients where applicable.
- Enforce restore/replay tombstones blocking resurrection.
- Record verified outcomes alongside `pending`/`held`/`unknown` gaps.

### 43.6. Measurable Outcomes

| Objective | Evidence |
| --- | --- |
| Training omits raw phones | Projection/schema checks + runtime evidence |
| Zero cross-tenant joins | SQL contract tests |
| Point-in-time feature correctness | Event-time tests + feature versions |
| Reproducible model inputs | Manifest/code/config/split refs |
| RAG respects source ACLs | Retrieval authorization tests |
| Downstream deletion impact assessed | Impact graph + membership checks |
| Copies carry distinct lifecycles | Export/backup/provider ledgers |
| Unknowns remain visible | Coverage and orphan discovery reports |

## 44. Integrating Into CI/CD and Change Management

Build lineage into schema, SQL, workflow, and model changes upfront rather than reactively post-incident.

### 44.1. Pre-Merge Checks

- Enforce column allowlists on queries and features.
- Verify owners and purpose refs exist.
- Flag missing tenant join scopes or `SELECT *` on sensitive tables.
- Validate schema/contract versions and transform mappings.
- Flag new external recipients, regions, or providers.
- Inspect classification/obligation propagation shifts.
- Gate label downgrades and newly added Restricted inputs on review.

### 44.2. Deployment Checks

- Emit run/job/code-version lineage events.
- Verify actual inputs, outputs, and manifests.
- Compare runtime observed lineage against declared plans.
- Hold partial writes from publishing as complete.
- Monitor event gaps, orphans, and schema drift.
- Gate BI/model/index releases on active access/label/retention checks.

### 44.3. Rollbacks

Code rollbacks do not automatically roll back materialized datasets or external exports—consult version graphs across tables, checkpoints, caches, deletion ledgers, and active ACLs.

### 44.4. Synthetic Tests Over Production Samples

Demonstrate column lineage using synthetic fixtures and controlled manifests instead of dumping raw customer rows into CI logs.

## 45. Data Lineage Test Matrix for Datasets

| Scenario | Expected outcome |
| --- | --- |
| ETL reads exact `sourceVersion`, writes verified output | Runtime edge logged with `runRef`/manifest |
| DAG declaration diverges from runtime input | `DECLARED`/`RUNTIME` drift finding |
| Uncommitted input snapshot | Edge withheld from published complete state |
| Bytes written while lineage event fails | Caught and reconciled as orphan |
| `Completed` event emitted with missing object | Verification fails / stays `PENDING` |
| Duplicate delivery of same `eventRef`/`runRef` | Idempotent; zero phantom edges |
| Schema `v2 -> v3` swaps minutes to seconds | Caught by contract/impact checks |
| Source adds new Restricted field | Projection allowlist omits it automatically |
| Dynamic SQL parser misses dependency | Surfaces `UNKNOWN` coverage + runtime checks |
| UDF references field inside condition | Influence/coverage flagged for review |
| Join omits `tenantRef` | Fails isolation test |
| Tenant A user queries Tenant B lineage | `Deny`/`NotFound` |
| Field inside `WHERE` omitted from `SELECT` | Indirect dependency tracked |
| Parser captures `SELECT` columns only | Documents coverage limit honestly |
| Row map tries indexing plaintext phone | Rejected by privacy design check |
| Phone hashed to build opaque ID | Linkability risk assessed |
| Split changes seed or strategy | New version/provenance logged |
| Training snapshot lacks manifest | Reproducibility gap flagged |
| Offline feature `v4` vs. online `v5` | Version consistency drift caught |
| Feature reads future post-prediction event | Fails point-in-time leakage check |
| CDC delete dropped before sink | Caught by deletion propagation check |
| Late event shifts daily aggregate | Correction/version edge recorded |
| Deleted source row lingers in warehouse | Flagged as downstream delete candidate |
| Deleted row absent from filtered target | Membership check avoids wrong deletes |
| Aggregate incorporates deleted row | Routed to recomputation review |
| Materialized view preserves stale version | Flagged as stale output |
| Current path removed, noncurrent versions remain | Versioned copy check catches it |
| Unregistered BI CSV export | Caught by independent discovery |
| Notebook saves ungraphed output | Marked `UNKNOWN`/unregistered output |
| Vector index retains chunks of deleted doc | Removed/reindexed/verified |
| RAG retrieves chunk failing active ACL | Fails authorization test |
| AI prompt/tool leaks raw customer data | Fails field minimization |
| Provider copy deletion unconfirmed | Marked `PENDING`/`UNKNOWN` recipient |
| Training file deleted -> model claimed unlearned | Rejected; triggers model review |
| Active legal hold on dataset | Destructive delete blocked in scope |
| Hold lifts post-retention expiry | Triggers disposition re-evaluation |
| Source upgrades label while mart stays low | Label drift caught and tightened |
| Single-person cohort aggregate labeled Public | Fails inference review |
| Steward reads graph without raw data | Raw data reads denied |
| Graph metadata stores SQL literal token | Fails sanitization test |
| Object key embeds raw email | Metadata leak finding raised |
| Backup restore serves deleted row | Blocked by restore gate |
| Restore reactivates departed staff ACLs | Reapplies current IAM |
| Traversal exceeds `maxDepth` | Bounded/timed out cleanly |
| Scanner lacks permissions -> zero findings | Reports `UNKNOWN`, not 100% clean |
| Storage object lacks catalog node | Reverse discovery flags orphan |
| Clock skew or delayed events | Ordered and reconciled by version |
| Corrupt output manifest | Fails integrity check |
| CSV and Parquet bytes yield differing digests | Handled representation-aware |
| Multiple graph paths reach one target | Deduplicated preserving evidence |
| Out-of-purpose query against membership index | Denied with minimal audit |
| Expired retention collides with snapshot hold | Scoped review prevents bypass |
| Unprivileged reviewer sets label Public | Restricted strictly to policy authority |
| Graph metadata exceeds audit retention | Governed metadata disposal applied |

### 45.1. Positive and Negative Tests

Prove valid pipelines run cleanly with reproducible versions and accurate impact queries—while failing cross-tenant reads, raw leaks, silent dropped events, bogus deletion claims, and hold breaches.

### 45.2. Synthetic End-to-End Suites

Build fake orders/events through projection -> features -> training snapshot -> RAG index; inject schema shifts, deletions, and holds; query the graph and inspect real sinks keeping raw test values out of logs.

### 45.3. Fault-Injection for Blind Spots

Kill connectors, drop events, truncate paginated APIs, and spawn ad-hoc notebook CSVs to verify systems accurately surface `Unknown`/`Incomplete` instead of false certainty.

## 46. Incident Scenario: Sensitive Dataset Used Out-of-Purpose for Training

Suppose an analyst builds a training snapshot from `orders` and `support_notes` carrying plaintext phones inside `noteText` and ships it to an unapproved AI vendor.

### 46.1. Response Workflow

1. Confirm incident origin, `snapshotRef`, provider/recipient, and exposed fields.
2. Contain permissions, exports, and schedules without destroying required evidence.
3. Inspect source classifications and approved purposes.
4. Traverse lineage upstream to source snapshots and downstream to checkpoints, evals, notebooks, and cached features.
5. Verify manifests rather than guessing contents from dataset names.
6. Inventory external recipients, subprocessors, and actual transfers.
7. Check retention/hold exceptions and obligations per copy.
8. Coordinate deletion, restriction, key rotation, and retraining reviews across owners, Privacy, Security, and Legal.
9. Track provider attestations distinctly from verified deletion.
10. Re-check access, logs, caches, object versions, training artifacts, and restore gates.
11. Harden source allowlists, training contracts, and CI checks.
12. Publish a minimal-metadata postmortem citing unverified bounds honestly.

### 46.2. Lineage Cannot Measure External Exposure Alone

`EXPORTED_TO` proves neither whether partners opened files nor rules out ungraphed exports—pair with network/provider logs and controlled inventories.

### 46.3. Do Not Create Extra Raw Copies During Incidents

Never paste training rows into chat threads or tickets; reference protected `evidenceRef` handles inside controlled environments.

## 47. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Table-name-only lineage | Blind to versions and fields | Versioned nodes + field maps |
| Treating DAG configs as runtime truth | Misses fallbacks/manual runs | Runtime events + reconciliation |
| Treating graph nodes as deletion proof | Bytes remain in storage | Real target/provider verification |
| Deleting sources while ignoring downstream | Features, caches, exports linger | Impact traversal + remediation |
| Writing raw rows into lineage DBs | Creates shadow PII warehouse | Metadata-only refs |
| Storing raw SQL literals | Exposes secrets and IDs | Sanitized templates |
| Putting raw phones in object keys | Leaks via catalogs/logs | Opaque IDs |
| Ignoring data owners and purposes | Normalizes out-of-scope use | Governance gates |
| Calling hashed phones Anonymous | Re-linkable and guessable | Risk and transform reviews |
| Auto-downgrading aggregates to Public | Small-group inference | Signed declassification reviews |
| `SELECT *` from raw warehouses | New fields flow straight to AI | Allowlisted projections |
| Tenantless joins | Cross-tenant contamination | Scoped SQL + authorization |
| Unversioned schemas and code | Zero reproducibility | Reproducibility manifests |
| Feature stores lacking `snapshotRef` | Silent online/offline drift | Feature version lineage |
| Unversioned training splits | Unreproducible evaluations | Split/method metadata |
| Treating deleted CSVs as unlearned models | Weights still retain influence | Model impact reviews |
| Deleting PDFs while keeping vectors | Stale RAG leaks | Chunk/index lineage |
| Skipping live ACLs in RAG | Unauthorized chunks retrieved | Pre-retrieval authorization |
| Silent scanners reporting 100% coverage | Blind spots hidden | Coverage/health accounting |
| Traversing only from registered sources | Unmanaged orphans missed | Reverse discovery |
| Blindly auto-deleting orphans | Destroys legal holds | Owner/hold reviews |
| Forever holding entire domains | Over-retention | Scoped holds and reviews |
| One global TTL across all derivatives | Purpose mismatch | Per-family retention schedules |
| Restoring snapshots lacking tombstones | Deleted rows resurrect | Pre-serving deletion gates |
| Org-wide unrestricted graph browsing | Leaks architecture and partners | RBAC/ABAC/tenant scoping |
| Emitting events ahead of commits | Phantom lineage edges | State/manifest verification |
| Ignoring partial failures | Lost evidence and stray files | Explicit staged/failed states |
| Hash-only quality verification | Business bugs slip past | Semantic/quality tests |
| Ignoring dropped lineage events | Silent blind spots | Collector reliability metrics |
| Missing BI/export inventories | Unreachable copies at deletion | Copy ledger integration |
| Indefinite metadata hoarding | Overcollection | Evidence retention |
| Naive global row-level graphs | Cost explosion and privacy risk | Risk-driven granularity |

## 48. Scenario Exercises

### A — Graph Lacks Snapshot Versions

Model `v8` consumes `late_delivery_features`, yet the catalog records only the feature name.

**Question:** Can training be reproduced?

**Guidance:** No—feature definitions/versions, input snapshots/watermarks, split versions, code/configs, and runtime manifests are all required.

### B — Data Scientist Calls `hash(phone)` Anonymous

An AI dataset retains hashed phones, `customerRef`, and timestamps.

**Question:** Can it be downgraded to Public automatically?

**Guidance:** No. Hashed phones are brute-forceable and joinable alongside other IDs; require risk review, authority, and controls.

### C — Source Deleted While Aggregates Persist

An order underwent verified deletion while regional daily counts still reflect history.

**Question:** Must every historical report be erased immediately?

**Guidance:** Weigh obligations/holds, output sensitivity, cohort sizes, retention, and recomputation rules rather than equating every aggregate with raw records.

### D — Training Data Held Raw Phones Though Model Outputs Do Not

**Question:** Was minimization achieved?

**Guidance:** No. Unneeded raw PII was ingested and trained on; inspect purposes, projections, copies, and model exposure.

### E — Notebook Exported CSVs Outside DAGs

Discovery finds an ungraphed bucket file with no upstream edge.

**Question:** What does this mean?

**Guidance:** `UNREGISTERED_COPY`/`UNKNOWN_LINEAGE` requiring owner review—never interpret missing edges as absence.

### F — SQL Join Missing Tenant

`orders` and `delivery_events` collide on `orderRef` across two tenants.

**Question:** Does lineage prevent the leak automatically?

**Guidance:** No. Backend authz, tenant-scoped joins, and data-quality guards enforce isolation; lineage only reveals the flaw.

### G — Customer Deletion and Model Weights

Snapshots containing deleted customers were purged.

**Question:** Can we certify the model erased all customer influence?

**Guidance:** No. Review training scope, retraining/unlearning/retirement feasibility, and actual evidence.

### H — Updated RAG Doc With Stale Embeddings

PDF `v3` replaced `v2` while vector indexes still return `v2` chunks.

**Question:** How do we catch this?

**Guidance:** Track chunk/`sourceVersion`/`indexVersion` lineage and run stale-version reindexing/reconciliation.

### I — Source Field Upgraded to Restricted

Downstream marts previously carried `Internal`.

**Question:** Must labels flip immediately without inspection?

**Guidance:** Narrow access proportionally first, inspect direct/indirect dependencies and vetted declassifications, then reclassify and remediate.

### J — Legal Hold Covering Subset of Dataset

Ten records sit under hold while deletion targets the full Parquet partition.

**Question:** Appropriate decision?

**Guidance:** Enforce scoped holds, partition-rewrite strategies preserving held rows while purging eligible ones, avoiding both unlawful erasure and blanket retention.

### K — `COMPLETED` Event With Missing Output File

**Question:** Can downstream consumers treat the dataset as READY?

**Guidance:** No; verify manifests, schemas, availability, and reconcile events against physical storage.

### L — Metadata Queries Leak Restricted Sources

An analyst without Restricted access views restricted source names, partners, and SQL literals in the lineage UI.

**Question:** What went wrong?

**Guidance:** Graph metadata is itself sensitive; enforce graph ACLs, sanitize SQL literals, and audit lookups.

### M — CDC Replay Resurrects Deleted Records

Post-DR, sinks replay historical INSERTs omitting tombstones.

**Question:** Which control is missing?

**Guidance:** Active deletion registries, checkpoints, and pre-serving restore gates.

### N — Sensitive Field Used Inside `WHERE`

Column parser omits `riskFlag` because `SELECT` skips it.

**Question:** Accurate?

**Guidance:** No; `WHERE`/`JOIN` controls output row membership. Track indirect influence or disclose coverage gaps.

### O — Same Records, Different Hashes

JSON and Parquet copies yield distinct SHA-256 digests so deduplication misses the connection.

**Question:** What is missing?

**Guidance:** Representation-aware matching via schemas, manifests, and lineage instead of raw file hashes alone.

### P — Scanner Permission Lost, Reports Zero Stale Data

**Question:** Can we confirm old training files are gone?

**Guidance:** No. Surface `UNKNOWN_COVERAGE`, restore permissions, check versions/providers, and document blind spots.

## 49. Dataset Data Lineage Implementation Checklist

### 49.1. Inventory and Identity

- [ ] Owners, stewards, purposes, and classifications assigned per dataset.
- [ ] `datasetRef`, `versionRef`, `schemaVersion`, and physical representations distinct.
- [ ] Input `snapshotRef`/watermarks, `jobRef`/`runRef`, code, and config versions captured.
- [ ] Flows mapped across lakes, warehouses, BI, feature stores, models, RAG, and exports.
- [ ] Copies, versions, replicas, caches, logs, and test datasets inventoried.
- [ ] Raw phones, emails, and customer IDs kept out of public object keys and metadata.
- [ ] Lineage metadata carries its own ACLs, retention, and audits.

### 49.2. Capture and Quality

- [ ] Static declarations paired with runtime events where supported.
- [ ] Output edges tied to committed/verified storage manifests.
- [ ] Failed jobs and partial writes tracked with retries and reconciliation.
- [ ] Dataset edges capture explicit relationship semantics.
- [ ] Column lineage tracks both direct and indirect influences where feasible.
- [ ] Record/subject tracing restricted strictly to authorized workflows.
- [ ] Confidence, coverage, freshness, and `Unknown` states surfaced explicitly.
- [ ] Reverse discovery hunts orphan datasets and unregistered exports.
- [ ] Schema drift guards and projection allowlists enforced.
- [ ] Data-quality and business completeness verified beyond checksums.

### 49.3. Analytics and AI

- [ ] Feature definitions track versions and point-in-time semantics.
- [ ] Offline/online feature stores verify version consistency.
- [ ] Training/validation/test snapshots, splits, and run refs logged.
- [ ] Model artifacts, checkpoints, evals, and external providers traced.
- [ ] RAG documents, chunks, vectors, and indexes track `sourceVersion` mappings.
- [ ] Retrieval enforces active user/tenant/record ACLs prior to prompts.
- [ ] Embeddings and hashed IDs never assumed anonymous automatically.
- [ ] Training-file deletion never equated with model forgetting.
- [ ] Prompt traces, notebooks, and vendor copies maintain separate retention.
- [ ] New purposes and recipients reviewed prior to materialization/export.

### 49.4. Privacy, Security, and Lifecycle

- [ ] Field and row minimization enforced before creating new copies.
- [ ] Classifications, C/I/A, and obligations propagate accurately across transforms.
- [ ] Declassification backed by sign-offs, evidence, and risk reviews, never automated.
- [ ] Cross-tenant joins and graph API ACLs tested.
- [ ] Retention schedules/triggers match asset families rather than guessing from labels.
- [ ] Legal holds scoped tightly with authority, reviews, and release handling.
- [ ] Source deletions trigger downstream impact and membership resolution.
- [ ] Dispositions track per-copy physical outcomes rather than graph labels alone.
- [ ] Backups and immutable versions enforce policies and restore gates.
- [ ] Restores, replays, retraining, and reindexing block deleted record resurrection.
- [ ] Partner confirmations separate reported vs. verified status.
- [ ] Metadata logs, SQL templates, and evidence omit raw secrets.

### 49.5. Testing and Operations

- [ ] Unit/integration/E2E suites use synthetic sources and targets.
- [ ] Dropped events, partial manifests, and orphan discoveries tested.
- [ ] Schema mutations, label upgrades, and impact traversals tested.
- [ ] Join isolation, point-in-time guards, and quality drift tested.
- [ ] Membership verification prevents deleting unrelated filtered datasets.
- [ ] Graph query permissions, compartments, and side-channels tested.
- [ ] Active holds vs. deletions, releases, and expired schedules tested.
- [ ] RAG cleanup, feature recomputation, and model impact reviews tested.
- [ ] Backup restores reconciled against active deletion/ACL ledgers.
- [ ] Coverage, freshness, unknowns, policy drift, and resolution latency monitored.
- [ ] Runbooks ready for schema, label, recipient, incident, and deletion events.
- [ ] Reports state exact evidenced scopes and limits honestly.
- [ ] Do not treat drafting this article in STEP 4 as a substitute for specialist QA or production rollout.

---

**Key takeaways:** **Data lineage for datasets** provides a versioned map of **sources, transformations, storage copies, purposes, recipients, and evidence** across analytics and AI. Lineage drives impact analysis when schemas or labels shift, ensures reproducible ML training, secures RAG/feature stores, and traces candidates for retention or deletion. Yet **a graph edge proves neither record presence, permitted processing, nor actual erasure**—pair lineage with runtime policy enforcement, field/record scoping, verified manifests, storage discovery, independent verification, legal holds, and restore gates. Strong implementations **keep metadata minimal, surface `Unknown`/`Partial` gaps honestly, never auto-downgrade labels across transforms, and never claim input-file deletion erased data from trained models**.
