# Verifying Results Before Switching Aliases or Deleting Old Data in Elasticsearch

A bulk indexing or reindex run can return HTTP 200 while data in the new index is still incomplete and unsafe to replace the old index. Some items may have failed mapping validation, some requests may have been rejected under load, or documents updated during reindex may not have reached the destination yet. Switching aliases too early causes applications to read missing or stale data; deleting the old index right after cutover destroys your rollback path.

This lesson belongs to the **Bulk Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing and full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard management, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This lesson focuses on **verifying bulk/reindex results before switching aliases or deleting old data**, spanning per-item checks, data reconciliation, concurrent changes, cutover, and rollback.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why an HTTP 200 response from the Bulk API does not prove every item succeeded.
2. Read Bulk API and Reindex API responses, distinguishing retryable errors from errors requiring data or configuration fixes.
3. Verify synchronous reindex results or background tasks before evaluating destination data.
4. Reconcile mappings, settings, document counts, data distributions, and representative documents between old and new indices.
5. Handle documents created, updated, or deleted while reindex is running.
6. Design a business query suite to validate the new index prior to switching aliases.
7. Execute an atomic alias cutover and verify both read and write paths.
8. Maintain a rollback window and establish safety gates before deleting old concrete indices.

## 2. Four Layers of Evidence Before Migration

When migrating from `products-v1` to `products-v2`, answer four independent questions:

| Question | Evidence required |
|---|---|
| Did bulk/reindex finish cleanly? | Item results, task completion, failures, timeouts, and retries |
| Is destination data complete and accurate? | Counts, ID sets, content comparison, distributions, and business rules |
| Does the new application behavior work properly? | Mapping/query regression, aggregations, permissions, routing, and smoke tests |
| Can we switch and roll back safely? | Alias resolution, write target, change sync, snapshots, and rollback plan |

A task can technically finish while still leaving failed items or version conflicts. Two indices with equal document counts can still differ—one missing document A while carrying an extra document B. A successful alias swap can still point to an under-verified index. Treat **execution status, data integrity, and application behavior** as separate verification layers.

### 2.1. General Migration Flow

```mermaid
flowchart TD
    A["Identify source, destination, and alias"] --> B["Create destination index with mapping/settings"]
    B --> C["Bulk load or reindex"]
    C --> D["Inspect item results / task failures"]
    D --> E{"Task completed cleanly?"}
    E -- "No" --> F["Classify errors, fix, and rerun appropriate subset"]
    F --> C
    E -- "Yes" --> G["Reconcile data and queries"]
    G --> H{"Data and app checks pass?"}
    H -- "No" --> F
    H -- "Yes" --> I["Catch up new changes, fence writers"]
    I --> J["Atomic alias switch"]
    J --> K["Smoke test, monitor, and retain old index"]
    K --> L{"Rollback window passed and backed up?"}
    L -- "No" --> K
    L -- "Yes" --> M["Delete old concrete index per runbook"]
```

In continuously writing systems, the **catch up new changes** step must be designed upfront. Plain reindex does not automatically sync updates occurring after the source scan begins.

## 3. Bulk API: HTTP 200 Can Still Be a Partial Success

The Bulk API accepts multiple actions in a single request. The outer response typically contains `took`, `errors`, and an `items` array. **Each element in `items` represents the outcome of one action**, in the exact order sent.

Example:

```http
POST /products-v2/_bulk
{"index":{"_id":"p-101"}}
{"title":"Điện thoại Galaxy S24","category":"dien-thoai","price_vnd":15900000}
{"index":{"_id":"p-102"}}
{"title":"Tai nghe không dây","category":"phu-kien","price_vnd":790000}
{"index":{"_id":"p-103"}}
{"title":"Máy ảnh du lịch","category":"may-anh","price_vnd":"khong-phai-so"}
```

If `price_vnd` is mapped as `long`, the third item is rejected due to an invalid value. Elasticsearch can still return HTTP 200 for the overall Bulk API request because the request itself was accepted and processed at the bulk level; per-item responses reveal which operations actually succeeded.

### 3.1. Fields to Inspect

Illustrative response:

```json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-v2",
        "_id": "p-101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products-v2",
        "_id": "p-102",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products-v2",
        "_id": "p-103",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price_vnd] of type [long]"
        }
      }
    }
  ]
}
```

| Field | How to read |
|---|---|
| `took` | Time Elasticsearch spent processing the bulk request in milliseconds; excludes client batch-prep time |
| `errors` | `true` if at least one item reported an error; `false` if no item errors were reported |
| `items` | Per-action results in exact request order |
| `status` | Per-item HTTP status, e.g., 201 created, 200 updated, or another outcome depending on action |
| `result` | Outcome such as `created`, `updated`, `deleted`, or `noop` when present |
| `error.type` / `error.reason` | Classification and description of item error; retain enough detail to fix and trace |

**Never ignore `errors` simply because the outer HTTP status is 200.** Conversely, `errors=false` only proves no items reported errors in the response; it does not prove business correctness, proper destination mapping, or accurate production query behavior.

### 3.2. Correlating Responses to Actions

The application must match each response item with its corresponding submitted action by position. Never assume responses can be indexed by `_id` as a map, since a bulk request may contain multiple actions targeting the same document or actions without explicit client-assigned IDs.

When constructing batches, keep client-side metadata (ID, action type, event source, business version) so failures can be traced cleanly. Never log raw sensitive documents without appropriate data-protection controls.

## 4. Classifying Errors and Retrying Only Eligible Items

Retrying an entire batch after one item error can cause duplicate writes, overwrites, or conflicts. Classify failures first:

| Error group | Examples | Recommended action |
|---|---|---|
| Invalid data/mapping | HTTP 400, `mapper_parsing_exception`, wrong field type | Fix data or mapping; never retry the unchanged payload |
| Auth/permissions | HTTP 401/403 | Fix credentials/roles; do not retry continuously |
| Overload/temporary rejection | HTTP 429, certain transient 503/transport errors | Retry eligible items/batches with exponential backoff and jitter |
| Version conflict | HTTP 409, version conflict | Read state/version; resolve concurrency logic rather than retrying blindly |
| Missing resource | HTTP 404, wrong or deleted index/alias | Verify target and config before resending |
| Network/timeout | Client missed response | Outcome may be indeterminate; reconcile by ID/idempotency before retrying |
| Ingest pipeline error | Processor failure or unmet condition | Inspect pipeline and item failure; rerun after fixing |

### 4.1. Exponential Backoff for 429 Errors

When Elasticsearch rejects requests under resource pressure, immediate retries usually worsen overload. A baseline strategy:

```text
delay = min(max_delay, base_delay * 2^attempt)
sleep(random(0, delay))       # full jitter
retry only the rejected items
stop after max_attempts or deadline
```

Illustrative starting values for benchmarking: `base_delay = 100 ms`, `max_delay = 5 s`, bounded retry count and total duration. These are illustrative only; tune against measured load, throughput, timeouts, and SLAs.

### 4.2. Verify Idempotency Before Retrying

- Use stable `_id` values so the same entity never accidentally spawns multiple documents with different IDs.
- `index` with a stable ID overwrites prior state; safe when the payload is the latest **full snapshot**, dangerous if stale events arrive late.
- `create` or `op_type=create` fits cases where you want to detect existing IDs; retrying after an initial success can return 409.
- `update` scripts can be non-idempotent if they add, subtract, or increment counters. Resending can apply the mutation twice.
- For concurrent updates, consider `if_seq_no` and `if_primary_term`, or source-managed versioning.

A timeout does not prove the server failed to write. When a response is lost, check state by ID/version before resending commands with side effects.

### 4.3. Do Not Turn Failures into Successes by Ignoring Them

A pipeline can be configured to proceed past errors, yet **continuing execution does not mean bad data was accepted**. If business rules require every product to carry a valid price, even a small group of mapping errors can disqualify the destination index from cutover. Record failed item counts, error types, and data sources, and resolve each group explicitly.

## 5. Reindex API: Verifying Task-Level Results

With Bulk, the application builds the action list; `_reindex` instructs Elasticsearch to read documents from a source index and index them into a destination. It can run synchronously or asynchronously.

Create the destination index and mapping **before** reindexing:

```http
PUT /products-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}

POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

`_reindex` **does not automatically copy mappings, settings, and aliases** from source to destination. Pre-create the destination index with desired mappings, analyzers, shards/replicas, lifecycle policies, and settings before running. Reindex reads `_source`; documents lacking complete `_source` or needing structural changes require dedicated transform strategies.

### 5.1. Reading the Reindex Response

| Field | What to verify |
|---|---|
| `took` | Processing duration |
| `timed_out` | Whether execution timed out under task settings |
| `total` | Documents processed/counted within reindex scope |
| `created` | Documents newly created at destination |
| `updated` | Documents updated at destination |
| `deleted` | Documents deleted where applicable |
| `noops` | Operations skipped |
| `version_conflicts` | Number of version conflicts |
| `retries.bulk` / `retries.search` | Internal retry counts during reindex |
| `throttled_millis` | Time spent throttled |
| `failures` | Specific failures requiring investigation |

Do not look only at `created`. If the destination already held data, some documents count as `updated`. If settings allow skipping or proceeding on conflicts, understand how `noops` and `version_conflicts` behave for your request. For migrations requiring exact data fidelity, **never leave unexplained conflicts or failures unaddressed**.

Illustrative response requiring investigation:

```json
{
  "took": 12450,
  "timed_out": false,
  "total": 100000,
  "created": 99880,
  "updated": 0,
  "deleted": 0,
  "batches": 100,
  "version_conflicts": 120,
  "noops": 0,
  "failures": []
}
```

An empty `failures` array **does not erase the significance of 120 version conflicts**. If those 120 documents were not migrated as intended, the destination is not ready for cutover. Determine why conflicts occurred, which state is newer, and how to reconcile them.

### 5.2. Background Reindex

For large datasets:

```http
POST /_reindex?wait_for_completion=false
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

Elasticsearch returns a `task` ID. Use the actual returned ID to track progress:

```http
GET /_tasks/<TASK_ID>
```

While running, the response reports running status and progress metrics. Upon completion, inspect `completed`, `response.timed_out`, `response.failures`, `response.version_conflicts`, and all counters. Receiving a task ID does not mean reindex succeeded.

To stop a running task:

```http
POST /_tasks/<TASK_ID>/_cancel
```

Canceling a task does not undo documents already written to the destination index. Afterward, assess destination state and decide whether to resume, wipe the destination in a verified non-live environment, or build a fresh destination index. Never delete the source index to "clean up a task."

### 5.3. What `conflicts=proceed` Means

Some reindex workflows pass `conflicts=proceed` to skip version conflicts and keep processing remaining documents:

```http
POST /_reindex?conflicts=proceed&wait_for_completion=true
{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
```

This option only alters how the task reacts to conflicts; it **does not resolve** conflicts or ensure the latest version reached the destination. When used, report conflict counts, identify skipped documents, and run separate reconciliation before cutover.

## 6. Creating the Right Destination Index Before Ingesting

A destination holding every document but configured with the wrong mapping still fails validation. Before running bulk/reindex, verify:

| Check | Questions |
|---|---|
| Mapping | Are field types, nested/object structures, analyzers, multi-fields, and dynamic mapping settings right? |
| Settings | Are primary shards, replicas, refresh interval, routing, and index blocks appropriate? |
| Aliases | Do other aliases already point to the destination? Is there a write index? |
| Pipelines | Do ingest pipelines transform or drop fields unexpectedly? |
| Security | Does the bulk/reindex principal have the right source and destination privileges? |
| Version | Are field types/features compatible with both cluster and client versions? |
| Capacity | Are disk, heap, CPU, I/O, and headroom sufficient for migration? |

Verification APIs:

```http
GET /products-v1/_mapping
GET /products-v2/_mapping

GET /products-v1/_settings
GET /products-v2/_settings

GET /products-v2/_field_caps?fields=product_id,title,category,price_vnd,updated_at
```

`_field_caps` inspects field types and search/aggregation capabilities across queried indices. If the same field name has conflicting types across indices, multi-index aliases can fail or behave inconsistently.

### 6.1. Do Not Rely on Dynamic Mapping for Critical Schema Migrations

If the first document happens to send `price_vnd` as a string, dynamic mapping can infer an unintended type. Subsequent numeric documents will then hit mapping conflicts or be misinterpreted. Define destination mappings explicitly before bulk/reindex, especially for:

- Currency, quantities, and dates/timestamps.
- `keyword` vs. `text`.
- `object` vs. `nested`.
- Analyzers, normalizers, and multi-fields.
- Geo and vector fields with strict constraints.

### 6.2. Verify Transformed Content

If reindex uses a script or ingest pipeline to rename fields, normalize prices, shift timezones, or strip invalid data, test every rule. Compare representative documents before and after transformation, explicitly specifying which fields are allowed to differ. Do not compare raw JSON byte-for-byte if key ordering, metadata, or derived fields are expected to change.

## 7. Data Reconciliation: Counts Are Step One, Not Final Proof

Once writers are fenced at a consistent data checkpoint, the task finishes, and errors are resolved, refresh both source and destination before running search-based checks. This ensures reconciliation queries see acknowledged writes awaiting refresh:

```http
POST /products-v1/_refresh
POST /products-v2/_refresh
```

If the source is still receiving writes and you need an exact comparison, source and destination must be captured at **the same logical data checkpoint** or frozen/synced under a controlled process. Comparing two indices at different points in time can show mismatched counts even when migration succeeded, or matching counts even when documents differ.

### 7.1. Document Counts

```http
GET /products-v1/_count
{
  "query": {
    "match_all": {}
  }
}

GET /products-v2/_count
{
  "query": {
    "match_all": {}
  }
}
```

Compare both counts:

- If equal, that only proves **total document counts** matched at check time.
- If unequal, determine why: live source writes, item errors, query filters, deleted documents, routing, pipelines, or incomplete reindex.
- If an index uses filtered aliases or tenant-scoped queries, compare identical logical scopes; counting a concrete index directly versus counting through a filtered alias can differ.

`_cat/indices` shows `docs.count` for quick inspection, but it should not serve as final sign-off evidence. Use `_count` with an explicit scope and checkpoint.

### 7.2. Reconciling Attribute Distributions

Example checking product counts by category:

```http
GET /products-v1/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 100
      }
    }
  }
}

GET /products-v2/_search
{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 100
      }
    }
  }
}
```

Compare buckets, `doc_count`, and critical business segments. When cardinality exceeds `terms.size`, use a `composite` aggregation to paginate through all buckets—never declare two indices identical from the top 100 buckets alone. Remember `cardinality` aggregations are approximate, not exact ID counts.

You can also compare active vs. inactive counts, numeric min/max/avg metrics, monthly creation distributions, documents missing required fields, and counts per tenant or event type. Keep queries and business definitions identical across source and destination.

### 7.3. Checking Documents by ID

For a chosen set of representative IDs:

```http
GET /products-v1/_mget
{
  "ids": ["p-101", "p-102", "p-103"]
}

GET /products-v2/_mget
{
  "ids": ["p-101", "p-102", "p-103"]
}
```

Compare critical fields: business ID, title, category, price, status, update timestamp, and transformed fields. Do not check just the first few arbitrary documents; sample across data segments, edge cases, and oversized documents.

### 7.4. Full ID-Set Verification When Strictness Requires It

Matching counts will not catch a case where the destination is missing `p-101` but carries an extra `p-999`. For migrations demanding complete reconciliation:

1. Use a stable `keyword` business identifier field (e.g., `product_id`) with doc values enabled.
2. Scan IDs in deterministic order via PIT + `search_after` or a suitable export mechanism.
3. Diff ID sets in the application to catch missing or extra IDs.
4. For matching IDs, compare canonicalized hashes of business fields normalized under identical rules.
5. Save a report of counts, mismatches, and remediation actions.

Do not assume you can run a `terms` aggregation directly on the internal `_id` field across all scenarios; `_id` is not designed like a regular `keyword` field for all aggregations. Use an explicit business key field or paginate hits properly.

### 7.5. Controlled Hash Comparison

One pattern computes application-layer hashes across business-relevant fields:

```text
canonical = normalize({
  product_id,
  title,
  category,
  price_vnd,
  status,
  updated_at
})
digest = SHA-256(canonical)

compare source_digest(product_id)
    with destination_digest(product_id)
```

Canonicalization rules must be consistent: handling nulls, timezones, decimals, Unicode normalization, array ordering, and derived fields. Do not blindly hash raw `_source` if the new index intentionally adds/drops fields, swaps analyzers, or restructures objects. Hashing spots differences; it does not automatically judge whether a difference is intended or buggy.

## 8. Testing Business Queries on the New Index

Matching counts and hashes do not prove application queries still behave correctly. A new index may alter mappings, analyzers, nested paths, field types, normalizers, or routing; always re-run a **representative query suite**.

| Group | What to verify |
|---|---|
| Full-text | `match`, `multi_match`, analyzers, and synonyms |
| Exact/filter | `term` on `keyword`, status/tenant filters |
| Range | Price, dates, scores, and `gte`/`lt` bounds |
| Nested | Correlated conditions on same element, inner hits, and nested aggregations |
| Sort | Numeric, date, keyword, and geo distance sorting |
| Aggregations | Buckets, metrics, cardinality, and composite pagination |
| Highlight | Snippets, offsets, and source text |
| Routing | Queries with/without custom routing per design |
| Security | Role/API key read privileges and document-level scope |
| Pagination | `search_after`/PIT, stable tie-breakers, and deep pagination limits |

Smoke test example:

```http
GET /products-v2/_search
{
  "size": 5,
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "galaxy"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "dien-thoai"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 20000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "price_vnd": "asc" }
  ]
}
```

Verify not just HTTP status, but hit counts, IDs, returned fields, sort order, aggregations, and latency. `_score` can differ between two indices due to document counts, term statistics, analyzers, or shard layouts; evaluate relevance against your query suite and business expectations rather than demanding identical absolute scores.

## 9. Reindexing While the Source Still Receives Writes: The Dangerous Data Gap

`_reindex` reads source documents through a search/scroll context and writes to the destination. It does not lock the entire source for the duration of the job. If the application continues creating, modifying, or deleting documents during reindex:

- Documents created after the reindex search context is established may be missed by that scan.
- Documents updated after the reindex snapshot may still be copied with their stale state.
- Documents deleted at the source after being copied may remain in the destination.
- Interleaving between backfill and new events can let stale backfill writes overwrite newer updates unless versioning/ordering guards are present.

Thus, **reindex completion alone does not guarantee source and destination parity at cutover time**.

### 9.1. Strategy A — Pause Writes During Migration

Simple for correctness, at the cost of a write pause:

1. Enter maintenance mode or pause all relevant writers.
2. Wait for in-flight requests and ingest queues to drain.
3. Verify source stability and take a snapshot if required by policy.
4. Run full bulk/reindex into destination.
5. Refresh destination, then verify zero failures, counts, IDs, contents, and queries.
6. Switch aliases atomically and verify the new write target.
7. Resume writers and monitor closely.

Include every write source: APIs, batch jobs, CDC consumers, ingest pipelines, scheduled tasks, integrations, and admin scripts. Stopping the web app while forgetting a background worker still creates drift.

### 9.2. Strategy B — Online Backfill Paired with CDC/Outbox

For systems requiring continuous writes, maintain an ordered change stream:

```text
T0: start capturing change events (with watermark/offset)
 |
 +--> Reindex backfills existing data into products-v2
 |
 +--> Buffer events generated from T0 onward in stream/queue
 |
 v
Backfill completes
 |
 v
Replay events from T0 in order/version into products-v2
 |
 v
Briefly fence writers or enter short cutover window
 |
 v
Drain up to final watermark, including create/update/delete
 |
 v
Reconcile, switch alias, switch writers
 |
 v
Resume writers and monitor consumer lag
```

To prevent backfill from overwriting newer events, ensure:

- Event capture begins **before or in controlled coordination with** backfill start.
- Events carry a source sequence/version to distinguish newer vs. older states.
- Events replay in per-entity order or use external versioning/guards against stale writes.
- Delete events are emitted and processed; replaying only creates/updates fails to remove source-deleted documents.
- Events can be replayed after failures and a final watermark can be reliably pinned.
- During the brief write pause, queues drain to the pinned offset/watermark before switching aliases.

This is a conceptual model. Without reliable CDC/outbox infrastructure, prefer a write-freeze window or a verifiable diff-sync process. **Never assume running two back-to-back reindexes automatically handles deletes or all race conditions.**

### 9.3. Two-Pass Reindex and Deletion Risks

Re-running `_reindex` from source to destination with stable IDs updates existing documents, yet **it will not delete leftover documents at the destination** that were deleted at the source in the meantime. If repeating from scratch after freezing the source, use a clean new destination index or run controlled deletion reconciliation.

## 10. Inspecting Aliases Before Cutover

An alias is a logical name applications can use in place of a concrete index. Before switching, verify exactly where the alias points and whether it acts as a write alias.

```http
GET /_resolve/index/products-current

GET /_alias/products-current

GET /_cat/indices/products-v1,products-v2?v=true&h=health,status,index,docs.count,store.size
```

Check:

- Whether `products-current` is currently an alias, a concrete index, or another resource.
- Whether the alias points to one index or multiple indices.
- Whether `is_write_index` is configured; if pointing to multiple indices, the write target must be unambiguous.
- Whether the alias carries filters, search routing, or index routing that must be preserved.
- Whether any app or job still accesses `products-v1` directly instead of the alias.
- Whether data streams or backing indices are involved; never confuse regular aliases with data streams.

### 10.1. Verify the Destination Index Independently

Before cutover, test the destination using its **concrete index name**. Querying through the old alias cannot test the new index's mapping while the alias still points to the old index. Run smoke tests directly on `products-v2` first, then re-verify through the alias after cutover.

### 10.2. Preparing the Write Path

If applications write through an alias, configure the write index explicitly whenever the alias spans multiple indices. Example:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products-v2",
        "alias": "products-current",
        "is_write_index": true
      }
    }
  ]
}
```

This only shows adding the alias to the new index; an actual cutover combines `remove` and `add` atomically as shown next while preserving required alias properties. Consider `require_alias=true` on write APIs where supported by your version so applications never accidentally create or write directly to concrete indices.

## 11. Atomic Alias Switching

Once the new index passes validation and source changes are caught up to the pinned watermark, switch the alias in a **single Aliases API request**:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-current"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-current",
        "is_write_index": true
      }
    }
  ]
}
```

The Aliases API applies all actions in a single atomic cluster-state update, avoiding any window where the alias is detached from the old index before pointing to the new one, as happens with two separate requests. Check `acknowledged` in the response, then read the alias back to verify.

```http
GET /_alias/products-current
GET /_resolve/index/products-current
```

Expected state: the alias points to `products-v2` with the intended write index. If unacknowledged or read-back fails validation, halt cutover and investigate cluster state; never proceed to delete the old index.

### 11.1. Preserving Alias Properties

If the old alias had filters or routing, recreate those required properties in the `add` action. Example:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-current"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-current",
        "is_write_index": true,
        "filter": {
          "term": {
            "is_deleted": false
          }
        }
      }
    }
  ]
}
```

The filter above is illustrative. Never copy old properties blindly if destination mappings changed; verify that filter predicates remain valid and preserve intended semantics.

## 12. Post-Cutover Smoke Tests

Immediately after switching the alias:

1. Re-read `_alias` and `_resolve/index` to confirm the target.
2. Run representative queries through the **alias**, not just the concrete index.
3. Verify aggregations, filters, sorting, highlighting, and security permissions.
4. Perform a controlled write through the alias if policy allows; confirm the document lands in the intended write index.
5. Check writers, bulk consumers, dashboards, and API logs.
6. Monitor error rates, latency, rejected writes, shard health, refreshes, and consumer lag.

Example read smoke test through the alias:

```http
GET /products-current/_search
{
  "size": 3,
  "query": {
    "match": {
      "title": "galaxy"
    }
  }
}
```

If creating a dedicated test document is permitted:

```http
PUT /products-current/_doc/cutover-smoke-001?require_alias=true&refresh=wait_for
{
  "product_id": "cutover-smoke-001",
  "title": "Cutover smoke test",
  "category": "internal-test",
  "price_vnd": 1
}
```

Verify the document exists in `products-v2` and not in the old index. Only do this if schema, cleanup rules, and permissions allow; never inject test documents into production business indices without a cleanup plan. Verify `require_alias` support for your version and API.

## 13. Rollback: Keeping the Old Index Does Not Automatically Keep New Data

After cutover, `products-v1` may still exist for rollback. However, once writers move to `products-v2`, new changes land only in v2. Simply flipping the alias back to v1 can cause applications to **lose visibility into data written after cutover**.

| Strategy | Condition | Risk / effort |
|---|---|---|
| Fast rollback before opening new writers | No new writes reached v2 yet | Simplest; requires a strict cutover window |
| Replay changes backward to v1 | CDC/outbox/versioning available and mappings compatible | Must handle reverse schema transform, deletes, and ordering |
| Rebuild old index from authoritative source | Can recreate v1 or compatible index from source | Takes time; not an instant rollback |
| Temporary dual-write | Drift guards and partial-failure handling in place | Two writes are not atomic; requires reconciliation |

If trouble surfaces after cutover:

1. Determine whether the issue affects data, queries, security, or latency.
2. If writes must stop, fence writers and pin a final watermark.
3. Ensure all changes created in v2 are captured/replayed back to the rollback target or authoritative source.
4. Verify the rollback target has caught up.
5. Atomically switch the alias back to the target index.
6. Run smoke tests, re-enable writers, and document the incident.

**Never delete the old index during the rollback window.** Equally, never assume keeping the old index makes rollback automatically lossless; new data must be synced or rebuilt.

## 14. Safety Gates Before Deleting the Old Index

Deleting the old index is the final retirement step, not an automatic part of alias cutover. Proceed only when:

- Bulk/reindex tasks completed; all failures, conflicts, and timeouts are explained/resolved.
- Data reconciliation passed at a pinned watermark or checkpoint.
- Mappings/settings, query regressions, and smoke tests passed.
- Aliases and write targets are verified; no apps or jobs still reference the old index directly.
- New writers ran steadily throughout the defined rollback window.
- A snapshot containing the index is complete, and restore procedures have been tested commensurate with data criticality.
- Data owners and retention policies approve deleting the old index.
- The exact concrete index name is verified—not an alias or active write backing index of a data stream.

### 14.1. Snapshot Before Deleting

Assuming repository `ops_repo` is registered and permissions are verified:

```http
PUT /_snapshot/ops_repo/predelete-products-v1-20261129?wait_for_completion=true
{
  "indices": "products-v1",
  "include_global_state": false
}
```

Verify the snapshot:

```http
GET /_snapshot/ops_repo/predelete-products-v1-20261129
```

Proceed only once the snapshot succeeds and covers the exact intended index. For critical systems, test restoring under a different name and verify document count, mapping, and sample queries. Snapshots do not capture changes occurring after the snapshot timestamp.

### 14.2. Deleting the Exact Concrete Index

Before deleting, verify:

```http
GET /_resolve/index/products-v1
GET /_alias
HEAD /products-v1
```

Only after confirming `products-v1` is the legacy concrete index cleared for deletion should you execute:

```http
DELETE /products-v1
```

Never use wildcards or `_all` in deletion runbooks. Keep cluster settings that require explicit index names for destructive actions; automation should enforce allowlists and target verification. Never pass an alias hoping Elasticsearch deletes the right concrete index.

### 14.3. Data Streams

If data resides in a data stream, inspect its backing indices and write index first. Never delete the active write backing index; use rollover and lifecycle/retention mechanisms instead. The retirement workflow for concrete indices behind an alias cannot be applied verbatim to data streams.

## 15. Sample Runbook from Bulk/Reindex to Delete

| Gate | Pass condition | If failed |
|---|---|---|
| G0 — Scope | Correct cluster, source, dest, alias, and owner | Stop; verify scope |
| G1 — Destination | Mappings/settings, capacity, and security verified | Fix destination before ingesting |
| G2 — Load | Bulk item errors = 0 or all handled; reindex timeouts/failures/conflicts explained | Retry eligible subset, fix data |
| G3 — Data parity | Counts, ID sets, hashes/samples, and distributions match | Reconcile and re-verify |
| G4 — Query parity | Query/aggregation/security regressions pass | Fix mapping/queries or rebuild |
| G5 — Catch-up | Writers/CDC reached final watermark; zero unprocessed create/update/delete lag | Continue draining; hold cutover |
| G6 — Cutover | Atomic alias swap, resolution/write index verified | Halt new traffic, investigate |
| G7 — Stabilization | Smoke tests and metrics stable through rollback window | Roll back with data sync |
| G8 — Retirement | Snapshot/restore, retention, owner sign-off, and exact concrete index verified | Retain old index |

### 15.1. Evidence to Archive in the Migration Report

- Cluster/namespace, source index, destination index, alias, and start/end timestamps.
- Request/task IDs, batch counts, item success/error counts, error types, and retry counts.
- Reindex `total/created/updated/deleted/noops/version_conflicts/failures/timed_out`.
- Source and destination counts and watermarks/offsets.
- Missing/extra ID report, hash mismatches, and exception groups.
- Mapping/settings diff, query regression results, and smoke test results.
- Alias state before/after, write index, and timestamp when writers switched.
- Snapshot ID/repository, restore test confirmation, operator/job ID, and retention deadline.

Never include passwords, API keys, or sensitive document contents in reports. Store only the evidence needed to audit and reproduce decisions.

## 16. Lab: Simulating Pre-Cutover Verification

Use a **dev/test** cluster with dedicated names `migration-lab-v1`, `migration-lab-v2`, and alias `migration-lab-current`. If any of those names already exist, pick fresh names rather than overwriting or deleting unverified resources.

### 16.1. Create Source and Destination

```http
PUT /migration-lab-v1
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "updated_at": { "type": "date" }
    }
  }
}

PUT /migration-lab-v2
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "updated_at": { "type": "date" },
      "migration_version": { "type": "keyword" }
    }
  }
}
```

The destination mapping adds `migration_version` to illustrate schema evolution; this field is optional in real migrations.

### 16.2. Ingest Source Data

```http
POST /migration-lab-v1/_bulk?refresh=wait_for
{"index":{"_id":"p-1"}}
{"product_id":"p-1","title":"Cà phê sữa đá","category":"do-uong","price_vnd":79000,"updated_at":"2026-11-29T08:00:00Z"}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","title":"Điện thoại Galaxy","category":"dien-thoai","price_vnd":15900000,"updated_at":"2026-11-29T08:01:00Z"}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","title":"Tai nghe không dây","category":"phu-kien","price_vnd":790000,"updated_at":"2026-11-29T08:02:00Z"}
```

Check `errors` and each item; then run:

```http
GET /migration-lab-v1/_count
```

Expect 3 documents. If any item failed, stop and fix it before reindexing.

### 16.3. Reindex into Destination

```http
POST /_reindex?wait_for_completion=true
{
  "source": {
    "index": "migration-lab-v1"
  },
  "dest": {
    "index": "migration-lab-v2"
  },
  "script": {
    "lang": "painless",
    "source": "ctx._source.migration_version = 'v2'"
  }
}
```

Verify `timed_out=false`, `failures=[]`, `version_conflicts=0`, and matching counters. Then refresh destination:

```http
POST /migration-lab-v2/_refresh

GET /migration-lab-v2/_count
```

### 16.4. Reconcile Counts and Contents

```http
GET /migration-lab-v1/_count
GET /migration-lab-v2/_count

GET /migration-lab-v1/_mget
{
  "ids": ["p-1", "p-2", "p-3"]
}

GET /migration-lab-v2/_mget
{
  "ids": ["p-1", "p-2", "p-3"]
}
```

Compare IDs, titles, categories, prices, and timestamps. Verify the new `migration_version` field is populated properly at the destination. Run a search query for `galaxy` and a category aggregation on both indices; explain any differences if mappings or contents changed.

### 16.5. Create Alias and Cut Over

First attach the alias to the old index:

```http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "migration-lab-v1",
        "alias": "migration-lab-current",
        "is_write_index": true
      }
    }
  ]
}
```

Switch the alias:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "migration-lab-v1",
        "alias": "migration-lab-current"
      }
    },
    {
      "add": {
        "index": "migration-lab-v2",
        "alias": "migration-lab-current",
        "is_write_index": true
      }
    }
  ]
}

GET /_alias/migration-lab-current
GET /migration-lab-current/_search
```

Expected outcome: alias points to v2; querying through the alias returns the reconciled data.

### 16.6. Practice Rollback Before Deleting Source

In the lab, before any new data is written to v2, you can swap the alias back to v1 using a matching remove/add request and verify. After writing additional data to v2, pause and analyze why a simple alias swap alone can hide new documents. Never use this lab to delete business indices.

## 17. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| HTTP 200 but `errors=true` | Item errors inside bulk | Iterate through all `items` and handle failures |
| Reindex finished with lower count | Errors, filters, missing source, or conflicts | Inspect `total/failures/version_conflicts` and ID parity |
| Counts match yet results differ | Balancing missing/extra IDs or altered content | Diff ID sets and hashes of business fields |
| New mapping has no effect | Destination mapping wasn't created before reindex | Check mappings/settings, build right destination, and rerun |
| Bulk retries corrupted data | Retried non-idempotent operations or stale events | Use IDs/versions and classify actions |
| App breaks right after alias cutover | Wrong alias filter/routing/write index or client hit concrete index | Check alias state and all consumers |
| Rollback shows stale data | Post-cutover writes only hit v2 | Replay/rebuild changes before reverting to v1 |
| Wrong index deleted | Wildcard used or concrete name unverified | Enforce safeguards, allowlists, and snapshot/restore |
| Snapshot exists, restore fails | Repository/compatibility/permissions untested | Test restore to a new name before retirement |
| Cannot delete data stream backing index | Targeting active write backing index | Inspect data stream and lifecycle/rollover |
| Search tests fail post-migration | Changed analyzer, nested, routing, or query semantics | Run regression queries and compare mappings |

## 18. Practice Exercises

### Exercise 1 — Detecting Bulk Partial Failure

Create a test index with `price_vnd: long`. Send a bulk request with two valid items and one type-mismatched item. Record HTTP status, `errors`, per-item statuses, and actual document count.

**Expected result:** prove HTTP 200 does not guarantee all items succeeded; isolate the item needing correction.

### Exercise 2 — Classification and Retry

Simulate a mapping error, a version conflict, and a 429 error in a test environment or sample response. Design retry rules with backoff, idempotency, and attempt caps.

**Expected result:** never retry infinitely or blindly resend the whole batch.

### Exercise 3 — Reading Reindex Responses

Run synchronous reindex on lab data and record `total`, `created`, `updated`, `noops`, `version_conflicts`, `failures`, and `timed_out`. Repeat into a destination that already holds data and explain why `created` changes.

**Expected result:** distinguish processed document counts from newly created counts and spot conflicts.

### Exercise 4 — Counts Alone Are Insufficient

Create two indices with equal document counts, swapping one ID in the destination. Compare `_count` and then verify full ID sets or a hashing pass.

**Expected result:** understand that equal counts do not prove identical datasets.

### Exercise 5 — Testing Mid-Reindex Changes

In the lab, update and delete a source document after backfill begins. Explain why the destination may hold stale data and propose freeze-writes or CDC catch-up.

**Expected result:** explain the race condition and watermark/version requirements.

### Exercise 6 — Cutover and Rollback

Create an alias pointing to v1, verify v2, atomically swap the alias, run smoke tests, and simulate rollback. Then write a new document to v2 and explain why rollback requires syncing changes.

**Expected result:** distinguish alias metadata operations from data synchronization.

### Exercise 7 — Deciding to Delete the Old Index

Write a checklist proving v1 can be retired: zero remaining consumers, successful snapshot, verified restore test, expired rollback window, verified alias, and confirmed concrete index name.

**Expected result:** never delete data solely because the alias swap succeeded.

## 19. Self-Check Questions

1. Why can the Bulk API return HTTP 200 when items fail?
2. What two layers of information do `errors` and `items` provide?
3. How does a 429 error differ from a 400 mapper parsing error in retry strategy?
4. Why can retrying a counter-increment operation corrupt data?
5. Which fields in a Reindex response must be checked before cutover?
6. Does `conflicts=proceed` guarantee all latest documents were transferred?
7. Why doesn't `_reindex` copy mappings, settings, and aliases automatically?
8. Do equal counts prove identical ID sets and contents?
9. Why must you compare queries/aggregations rather than document counts alone?
10. Which types of changes can be missed if reindex runs while the source keeps receiving writes?
11. What problems do watermarks and ordering/versioning solve for CDC/outbox?
12. Why must delete events be synced to the destination index?
13. What gap does an atomic Aliases API call eliminate?
14. If an alias points to multiple indices, which property must be set for the write path?
15. Why does retaining the old index not automatically ensure lossless rollback?
16. Which conditions must be met before deleting an old concrete index?
17. How does a completed snapshot differ from a verified restore?
18. Why shouldn't deletion runbooks use wildcards?
19. When handling data streams, why must you check the write backing index?
20. What evidence should be archived to audit a migration?

## 20. Key Takeaways

Before switching aliases or deleting an old index, verify **every bulk item**, **full reindex results**, **data completeness and accuracy**, **business queries**, and **changes arriving during migration**. HTTP 200, task completion, and matching counts are each only partial evidence; none alone proves a migration is safe.

Perform alias cutover atomically once the destination passes verification and has caught up with writers. After cutover, keep the old index during the rollback window, and plan how to reverse-sync new data if you must revert. Delete the old concrete index only after snapshots/restores, ownership, retention, alias references, and operational health are all confirmed. This discipline applies across bulk ingestion, mapping/analyzer reindexes, and read-model migrations in Java/Spring Data Elasticsearch applications.
