# Reconciling Counts, Versions, and Content Between Two Systems

When an application stores business data in a database and simultaneously replicates it to Elasticsearch for search, the two systems can temporarily or permanently drift apart. A delayed event, a partially failed Bulk request, an unforwarded delete, or a flawed mapping deployment can all introduce discrepancies. Users typically notice only symptoms such as missing search results, stale values, or mismatched statistics.

Data reconciliation is a systematic verification process to identify where two systems differ, assess the scope of impact, and determine which records require repair. Under a model where the database is the source of truth and Elasticsearch is a query-serving search projection, reconciliation must answer three questions:

- Do both sides hold the exact same set of records within the same scope?
- Does every record on both sides carry the exact same version?
- For matching versions, is the business content actually identical?

Comparing total document counts alone is insufficient to conclude data is in sync. Both systems could hold 10,000 records while one misses record A and contains an extra record B. Similarly, IDs may match while some documents still hold stale versions or corrupted field values.

## 1. Defining the Reconciliation Contract

Before writing queries or running checks, clearly specify which data is being compared and what constitutes correctness.

### 1.1. Designating the Source of Truth

Each type of data should have one authority that dictates final state. For example, the orders database is the source of truth; Elasticsearch stores only a transformed copy for search. When discrepancies appear, repair procedures must pull the latest state from the source of truth.

If both systems allow independent writes, establish conflict resolution rules prior to reconciliation. You cannot automatically pick the "newer" record based solely on update timestamps if clocks, write rules, or business meanings differ between the two systems.

### 1.2. Defining the Comparison Scope

Both queries must represent the exact same dataset. The reconciliation contract should specify:

| Element | Question to Settle |
|---|---|
| Identity | Which field uniquely identifies a business entity? |
| Tenant scope | Is comparison scoped by customer, organization, or data region? |
| Status | Are soft-deleted, cancelled, or archived records included? |
| Time window | Comparing all data or a specific time range? |
| Version | Which version is considered latest at check time? |
| Content fields | Which fields carry business significance and must match? |
| Transformations | Are any fields normalized, renamed, computed, or omitted during indexing? |

For example, when reconciling orders for tenant **tenant-7**, both the source and Elasticsearch must filter by that tenant, exclude soft-deleted orders consistently, and evaluate at the same data boundary. If one side includes cancelled orders while the other excludes them, the difference reflects mismatched filters rather than a sync bug.

Distinguish business identifiers from Elasticsearch's **_id**. **_id** is unique only within a single index. If an alias points to multiple indexes, the same business key can appear across multiple indexes and return multiple hits. Store a stable identifier field—such as **entity_id** mapped as **keyword**—to compare cleanly across the entire logical scope.

### 1.3. Choosing a Consistent Data Boundary

Data continues changing while reconciliation runs. Counting the source at 10:00:00 and Elasticsearch at 10:00:10 allows a new order or update in between to make both numbers differ even when the pipeline works properly.

For database sources with transaction logs or CDC, anchor reconciliation to a concrete checkpoint such as an LSN, binlog position, or event stream offset. A typical snapshot-and-catch-up workflow is:

1. Take a consistent snapshot at checkpoint **L0** and record the corresponding CDC position.
2. Load the snapshot into Elasticsearch.
3. Replay events positioned after **L0** following ordering and versioning rules.
4. Choose target checkpoint **L1**; wait until consumers finish processing through **L1**.
5. Compare source state at **L1** against Elasticsearch state fully processed through **L1**.

Do not rely solely on **updated_at** as a checkpoint unless timestamps are guaranteed monotonically increasing, unique, and aligned with commit order. Timestamps can collide, suffer clock skew, or change during data re-imports. When a system lacks snapshots or reliable checkpoints, partition reconciliation and accept a clearly defined tolerance window; re-read records in flux before concluding a mismatch.

## 2. Reconciling Record Counts

Count reconciliation is the first step because it is simple to implement and quickly isolates partitions showing anomalies. It acts only as a high-level signal and never proves matching ID sets.

### 2.1. Counting with Identical Conditions on Both Sides

Source query example on the **orders** table:

~~~sql
SELECT COUNT(*) AS source_count
FROM orders
WHERE tenant_id = 'tenant-7'
  AND is_deleted = false;
~~~

On Elasticsearch, use the Count API with an equivalent filter:

~~~http
POST /orders-read/_count
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-7" } },
        { "term": { "is_deleted": false } }
      ]
    }
  }
}
~~~

The Count API returns the count of documents matching the query in Elasticsearch's currently searchable state. Elasticsearch search is near-real-time: a successful write does not become searchable until a refresh occurs. Therefore, when reconciling after writes, wait for the pipeline to finish and data to refresh per your chosen policy.

During testing or checkpointed reconciliation runs, you may trigger a controlled refresh or use **refresh=wait_for** on appropriate writes. Never force refreshes after every document under high write throughput, as doing so degrades indexing performance.

### 2.2. Avoid Misusing Index Statistics

The **_cat/indices** API is helpful for operational monitoring, yet **docs.count** does not always equal the count of business entities. For instance, `nested` objects are indexed by Elasticsearch as separate internal Lucene documents, making the internal document count higher than the source record count. **docs.deleted** similarly reflects documents marked deleted in Lucene segments rather than surviving business records.

To reconcile order counts, count root documents using queries aligned with your data model. Never directly compare SQL row counts against internal Lucene document counts.

### 2.3. Partitioning Counts

A global total can mask localized drift. Break counts down by operationally meaningful dimensions, such as:

- Tenant or organization.
- Creation date, business month, or time window.
- Entity type or status.
- Data region or source partition.

For example, a reconciliation table might show 1,000,000 total records on both sides while tenant A is missing 120 records and tenant B has 120 extra records. Per-tenant counts uncover problems missed by global totals.

Elasticsearch aggregations can count by `keyword` fields, provided bucket sizes and group limits are controlled. With a very large tenant count, paginate buckets via `composite` aggregations or iterate partition by partition rather than requesting hundreds of thousands of buckets in one call.

### 2.4. Interpreting Count Results Properly

| Result | Initial Interpretation | What to Check |
|---|---|---|
| Source > Elasticsearch | Possible missing documents at destination | Failed bulk items, consumer lag, filters, aliases, mappings, or pending events |
| Elasticsearch > Source | Possible stale or orphaned documents | Delete events, soft deletes, query scope, old index still attached to alias |
| Counts match | Does not yet prove matching data | Compare IDs, versions, and content hashes |
| Discrepancy fluctuates constantly | Likely measuring two different timestamps | Checkpoints, refreshes, active event streams, and open transactions |

A minor discrepancy while the pipeline is actively processing may be temporary lag. Persistent discrepancies past a completed checkpoint signal an issue requiring investigation.

## 3. Reconciling IDs and Versions

Once you know which partition shows drift, the next step is pinpointing missing, extra, or stale records.

### 3.1. Storing Source Versions in Documents

Every document should carry a business version issued by the authoritative source. Example:

~~~json
{
  "entity_id": "ORD-1001",
  "tenant_id": "tenant-7",
  "source_version": 42,
  "source_commit_seq": "0000000000123456",
  "is_deleted": false,
  "content_hash": "sha256:v1:...",
  "status": "PAID",
  "total_amount": 1250000
}
~~~

**source_version** must increase monotonically per entity. It can be a transaction-incremented version column, a revision number, or a reliable change sequence. **source_commit_seq** can record the source checkpoint to trace synchronization progress depending on system capabilities.

Avoid using **updated_at** as a version if timestamps lack strict monotonicity. Likewise, never treat Elasticsearch's internal **_version** field as the source version. **_version** manages Elasticsearch update mechanics and does not automatically carry the same meaning as a database revision.

### 3.2. Using External Versioning Against Out-of-Order Events

A common failure happens when the source emits two events for the same record:

- Event version 41 is delayed in a queue.
- Event version 42 is processed first.
- Event version 41 reaches Elasticsearch afterward.

If the consumer overwrites unconditionally, version 42 gets replaced by version 41. External versioning makes Elasticsearch accept operations only with valid source versions.

Bulk API example:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{ "index": { "_index": "orders-v1", "_id": "ORD-1001", "version": 42, "version_type": "external" } }
{ "entity_id": "ORD-1001", "source_version": 42, "tenant_id": "tenant-7", "status": "PAID" }
~~~

With **version_type: external**, the incoming version must be strictly greater than the current version in Elasticsearch. If an older event arrives later, the write is rejected with a version conflict and the consumer can record it as stale instead of overwriting newer data.

**external_gte** permits incoming versions equal to the current version. Use it only when reprocessing the same version is safe and payloads for a given version are guaranteed immutable. If differing payloads share one version, **external_gte** allows overwriting into an inconsistent state.

External versioning protects update order inside Elasticsearch. It does not replace designing source versions, handling retries, or checking every item in Bulk responses.

### 3.3. Distinguishing Source Versions from Elasticsearch Optimistic Concurrency

Elasticsearch provides **_seq_no** and **_primary_term** to guard updates against the shard's current state. When reading a document and updating based on that exact snapshot, passing these two values detects whether the document changed in between.

That mechanism resolves concurrent write conflicts inside Elasticsearch. It does not replace **source_version**, because **_seq_no** and **_primary_term** do not represent source revisions and cannot verify that two systems agree on the same business version.

### 3.4. Classifying by ID and Version

When comparing individual IDs, categorize results into clear states:

| State | Condition | Action |
|---|---|---|
| Missing in destination | ID exists in source, absent in Elasticsearch | Reload latest source record |
| Extra in destination | ID exists in Elasticsearch, absent from source scope | Verify deletion state, then delete or write tombstone |
| Destination stale | Elasticsearch **source_version** < source | Update with latest source version |
| Destination newer | Elasticsearch version > source snapshot | Inspect checkpoint; re-read source before modifying |
| Matching version | Both hold identical **source_version** | Proceed to content comparison |
| Same ID and version, differing hash | Content drifted or hashing rules differ | Investigate serializers, mappings, and transformations |

When Elasticsearch holds a higher version than the source, the two reads likely did not share a checkpoint or the source read from a lagging replica. Never immediately overwrite the destination with an older snapshot.

## 4. Reconciling Content with Checksums

Comparing IDs and versions catches many bugs, yet does not prove content parity. Two documents can share the same ID and version while one field was transformed erroneously by a serializer, mapping, ingest pipeline, or partial update bug.

### 4.1. Generating a Deterministic Hash

An effective technique computes a hash over normalized business fields. Example:

~~~text
content_hash = SHA-256(canonicalize({
  entity_id,
  tenant_id,
  status,
  total_amount,
  currency,
  customer_id,
  items
}))
~~~

Both sides must apply the exact same canonicalization rules. Standardize:

- JSON key ordering, independent of map serialization order.
- Date-time formats and time zones.
- Decimal precision; avoid comparing monetary amounts via unstable floating-point representations.
- Handling of **null**, missing fields, and empty strings.
- Unicode and whitespace normalization if domain rules permit.
- Array element ordering; sort only if order carries no business meaning.
- Fields excluded from the hash, such as index timestamps, processing times, or Elasticsearch-only metadata.

Do not hash raw JSON returned by Elasticsearch if it includes extra metadata or pipeline-generated fields. Define a versioned hash schema, such as **sha256:v1**, so canonicalization rules can evolve in a controlled way.

For example, documents can store **content_hash** and **hash_schema_version**. Whenever the algorithm or field list changes, the system knows which rule generated each hash.

### 4.2. Multi-Level Comparison

Content checks can operate at three levels:

1. **Record level:** Compare hashes for each ID. This pinpoints exact mismatched records.
2. **Partition level:** Compute record counts and an aggregate digest per tenant or date window to spotlight suspicious partitions.
3. **System level:** Track global totals and digests to spot trends quickly, then drill down when drift appears.

An aggregate digest is meaningful only when both sides use identical ID sets, ordering, and canonicalization rules. Avoid summing hashes as strong proof because additions can mask offsetting mutations. At large scale, build Merkle trees: leaves represent single records or small ID groups, and parent nodes hash child hashes. When root hashes differ, descend branches to pinpoint mismatched regions without transferring all content.

### 4.3. When Hashes Differ

A hash mismatch signals deeper inspection, not automatically that the source is wrong. Re-read business fields from both sides and inspect the exact difference. Common causes include:

- An ingest pipeline altered types or normalized values unexpectedly.
- Mappings truncated precision or altered representation.
- The application hashed values before applying transformation rules while Elasticsearch stored post-transform results.
- A non-business field accidentally entered the hash input.
- Both sides ran different versions of the canonicalization algorithm.
- A partial update accidentally dropped existing fields.

If Elasticsearch intentionally stores transformed data, define a deterministic projection function from source data to search document. Compare hashes of that same logical projection rather than raw JSON from two different shapes.

## 5. Large-Scale Reconciliation Workflows

For a few thousand records, loading IDs into memory to compare is trivial. For millions or billions of records, that consumes excessive memory, bandwidth, and time. Partition the work and stream sequentially in pages.

### 5.1. Partitioning and Scoping

Choose partitions that run and retry independently, such as by tenant or date range. Each partition should track state: source checkpoint, consumer checkpoint, start time, checked record count, and detected mismatch count.

Never run an entire reconciliation in one long-lived request. Small partitions bound cluster load and allow resuming after failures.

### 5.2. Paginating Elasticsearch with PIT and `search_after`

For long scans, Point in Time (PIT) keeps pages reading from a consistent snapshot of Elasticsearch data. Combine with **search_after** to avoid the high cost of deep **from/size** pagination.

Open a PIT:

~~~http
POST /orders-read/_pit?keep_alive=2m
~~~

Read the first page:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 1000,
  "pit": {
    "id": "<pit-id>",
    "keep_alive": "2m"
  },
  "sort": [
    { "entity_id": "asc" }
  ],
  "_source": [
    "entity_id",
    "source_version",
    "content_hash",
    "is_deleted"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-7" } },
        { "term": { "is_deleted": false } }
      ]
    }
  }
}
~~~

On subsequent pages, preserve the exact **query**, **sort**, and **_source** from the first request, adding **search_after** equal to the final hit's full **sort** array. When using PIT, Elasticsearch appends **_shard_doc** as a deterministic tie-breaker, so the response `sort` array may contain this extra element. Copy the full array returned by Elasticsearch rather than reconstructing it manually:

~~~json
{
  "search_after": ["ORD-1001", 4294967298]
}
~~~

The values above merely illustrate array structure; in real requests, pass the exact sort values from the prior page's last hit along with the active PIT ID.

The **entity_id** field should be mapped as **keyword** with doc values enabled and be unique within the comparison scope. If the sort key is not unique, include a deterministic secondary tie-breaker so page order is unambiguous. When finished, close the PIT to release resources:

~~~http
DELETE /_pit
Content-Type: application/json

{
  "id": "<pit-id>"
}
~~~

A PIT holds underlying segments open for its lifetime. Avoid setting overly long **keep_alive** intervals or holding too many concurrent PITs; extend just enough while progressing and close promptly upon completion.

### 5.3. Comparing Two Sorted Streams

Read the source using keyset pagination ordered by the exact same identifier. Once both streams are sorted by **entity_id**, run a linear merge scan:

~~~text
while source has records and destination has documents:
    if source.id < destination.id:
        record MISSING_IN_DESTINATION
        advance source stream
    if source.id > destination.id:
        record EXTRA_IN_DESTINATION
        advance destination stream
    if source.id == destination.id:
        compare source_version
        if versions match:
            compare content_hash
        record outcome
        advance both streams

remaining records in source stream:
    record MISSING_IN_DESTINATION

remaining documents in destination stream:
    record EXTRA_IN_DESTINATION
~~~

Comparison runs in linear time over the records read while holding only a small buffer in memory. Mismatch outcomes can write to a dedicated table or queue for batched repair.

Never use **from/size** for deep scans because Elasticsearch must track and discard large offsets on deep pages. Likewise, avoid sorting directly on **_id** for large scans; store business keys in a `keyword` field with doc values for sorting and pagination.

## 6. Repairing Drift Safely

Reconciliation is valuable only when findings lead to controlled remediation. Each mismatch type demands its own policy.

| Mismatch | Repair Action | Precondition Before Repair |
|---|---|---|
| Missing document | Read latest state from source and re-index | Confirm ID still exists in source |
| Extra document | Delete or write tombstone | Confirm record was genuinely deleted or outside scope |
| Stale destination version | Index latest state with external version | Retrieve current source version |
| Same version, different content | Recompute projection and hash, then index | Confirm correct transformation logic |
| Bulk item failures | Bounded retries or route to DLQ | Separate transient errors from data errors |
| Destination newer than snapshot | Re-read source or rerun at newer checkpoint | Never overwrite with older data |

### 6.1. Handling Deletions with Tombstones

A record disappearing from a source query result is not guaranteed deleted. It might have moved outside the checked tenant, status, or time window. Therefore, before deleting an extra document, verify the record no longer exists in the authoritative source under the same scope.

In CDC architectures, delete events should carry ID and version. You can keep a tombstone in Elasticsearch with **is_deleted: true** and the matching **source_version**. User-facing queries filter out tombstones, while synchronizers use that version to block older events from resurrecting deleted records.

When deleting physically right away, account for older events replaying later. Elasticsearch's internal delete-version retention is time-bounded; it is not a permanent deletion ledger. For long-term anti-resurrection protection, keep tombstones or a source deletion ledger longer than your replay and outage recovery horizon.

### 6.2. Handling Per-Item Bulk Responses

The Bulk API can return HTTP success while individual items fail. Consumers must inspect **errors** and every item's result, then classify:

- Transient errors such as overload, timeouts, or recovering shards: retry with exponential backoff and a retry cap.
- Version conflicts from old events: record as stale, re-read current state if needed; never blindly retry with the same stale payload.
- Mapping errors or invalid data: route to a dead-letter queue (DLQ), saving root cause and trace context for resolution.
- Auth or permission errors: alert operators and pause the pipeline appropriately instead of retrying continuously.

Every repair operation should be idempotent: re-running the same repair never worsens drift. Achieve this with stable IDs, source versions, and deterministic payloads.

### 6.3. Dry Runs Before Bulk Repairs

Reconciliation runs should support a report-only (dry-run) mode. Output should summarize counts per mismatch category, planned repair volume, affected partitions, and traceable sample IDs. Once repair rules are verified, execute in small batches with rate limits while watching cluster load.

Never launch wholesale reloads based solely on a global count mismatch. A partition might differ merely due to a query filter or alias bug; reloading everything wastes capacity and creates unnecessary conflicts.

## 7. Example Database-to-Elasticsearch Reconciliation Workflow

Suppose the **orders** table is the source of truth and alias **orders-read** serves search. An operational run can execute as follows:

~~~mermaid
flowchart TD
    A["Select partition and source checkpoint"] --> B["Wait for Elasticsearch to process to checkpoint"]
    B --> C["Count both sides with identical filters"]
    C --> D{"Counts match?"}
    D -->|No| E["Isolate by tenant or time range"]
    D -->|Yes| F["Paginate IDs in order"]
    E --> F
    F --> G["Compare ID and source_version"]
    G --> H["Compare content_hash"]
    H --> I["Classify discrepancies"]
    I --> J["Dry run and build repair plan"]
    J --> K["Repair in rate-limited batches"]
    K --> L["Re-verify and save report"]
~~~

Concrete execution steps:

1. **Create a reconciliation run:** Generate **reconciliation_run_id**, record dataset module, alias or index, partition, source checkpoint, and start time.
2. **Verify lag:** Confirm consumers have processed through the target checkpoint with zero unclassified Bulk errors remaining.
3. **Count:** Execute matching queries on source and Elasticsearch; record counts per partition.
4. **Scan keys:** Stream IDs, versions, and hashes from both sides in deterministic order.
5. **Classify:** Record each mismatch with ID, error type, both versions, and checkpoint.
6. **Repair:** Fetch latest records from source, build projections, write with external versioning, and inspect every Bulk item.
7. **Verify:** Re-check repaired IDs; mark complete only when reconciliation assertions pass.
8. **Audit:** Persist metrics, errors, repair actions, and operator or service identity for traceability.

Sample report structure:

~~~json
{
  "run_id": "recon-2026-11-29-tenant-7",
  "source_checkpoint": "0000000000123456",
  "destination_alias": "orders-read",
  "scope": {
    "tenant_id": "tenant-7",
    "is_deleted": false
  },
  "counts": {
    "source": 125000,
    "destination": 124997
  },
  "mismatches": {
    "missing_in_destination": 2,
    "extra_in_destination": 1,
    "stale_version": 14,
    "content_hash_mismatch": 3
  },
  "repair": {
    "planned": 20,
    "succeeded": 19,
    "failed": 1
  },
  "verification": "PENDING"
}
~~~

The numbers above merely illustrate report formatting. Production runs should also capture duration, pages scanned, errors by cause, consumer checkpoints, and post-repair verification status.

## 8. Monitoring and Scheduled Operations

Reconciliation should be a scheduled, traceable operational capability rather than a one-off script triggered only when users report missing data.

Useful metrics include:

- Records checked per partition.
- Mismatches by category: missing, extra, stale version, and hash mismatch.
- Checkpoint lag between source and Elasticsearch.
- Failed Bulk items, retry counts, and DLQ counts.
- Reconciliation duration and repair duration.
- Remaining mismatch rate after re-verification.

Set alert thresholds according to data criticality and allowable lag. An analytics index may tolerate several minutes of lag; inventory or payment statuses may require tighter limits. Never attach customer IDs or document IDs as metric labels, as doing so creates unbounded cardinality. Place specific IDs in access-controlled logs or reports instead.

Each run should checkpoint progress and state so it can resume after failures. If one partition fails, retry only that partition. When mappings or projections evolve, record configuration versions to explain why hashes differ across runs.

Periodic reconciliation must also coordinate with rollovers and alias changes. When an alias spans multiple backing indexes, confirm the active index scope and retention policy. During an active reindex, two copies may coexist transiently; the job must know which index is primary for reading and how duplicates are deduplicated.

## 9. Scenarios to Test

Before promoting the workflow to production, test at least these scenarios:

| Scenario | Expected Outcome |
|---|---|
| Lost create event | Reconciliation detects missing ID and reloads it |
| Older version arrives after newer version | External versioning prevents regression |
| Duplicate event delivery | Idempotent processing creates zero drift |
| Delete arrives before older update | Tombstone or versioning blocks record resurrection |
| Partial Bulk failure | Only failed items are classified and reprocessed |
| Delayed refresh | Reports distinguish visibility lag from genuinely missing data |
| Alias points to multiple indexes | Counting scope and business keys do not miss duplicates |
| Nested objects indexed | Entity counting does not confuse internal Lucene doc counts |
| Mapping or projection changed | Hash schema version identifies which transformation rule ran |
| Job stops mid-partition | Resumes cleanly from checkpoint without harmful duplicate repairs |

These tests validate both detection and recovery. A system that merely detects drift without safe repair capabilities quickly accumulates manual operational toil.

## 10. Checklist for a Reconciliation Run

Before running:

- [ ] Authoritative data source and scope are explicitly defined.
- [ ] Both sides share identical tenant, status, and time filters.
- [ ] Consistent checkpoint or snapshot is established.
- [ ] Consumers have caught up to the target checkpoint.
- [ ] ID, version, and hash fields have suitable mappings.

During execution:

- [ ] Count by partition using Count API with matching queries.
- [ ] Paginate with PIT and **search_after** for large datasets.
- [ ] Classify missing IDs, extra IDs, stale versions, and hash mismatches.
- [ ] Inspect every item in Bulk responses.
- [ ] Rate-limit, retry with backoff, and route failures to DLQ.

After execution:

- [ ] Repair only records verified against the source of truth.
- [ ] Use source versions to prevent old updates from overwriting fresh data.
- [ ] Re-verify repaired records.
- [ ] Persist reports, checkpoints, and operation history.
- [ ] Close the PIT and release job resources.

A reliable reconciliation workflow combines counts, ID sets, versions, and content hashes anchored to the same data boundary. Counts localize anomalies; IDs pinpoint missing or extra records; versions uncover stale data; hashes verify content parity. Pairing these verification layers with checkpoints, external versioning, tombstones, and idempotent repairs keeps Elasticsearch projections aligned with the source even amid pipeline lag, retries, and partial failures.
