# Closing, Opening, and Deleting Indices and Safeguards Against Accidental Operations in Elasticsearch

During Elasticsearch operations, administrators may need to pause access to an index, reopen historical data, or remove indices that are no longer needed. The three operations—**close**, **open**, and **delete**—sound simple, yet differ fundamentally in read/write availability, retained data, required privileges, and recoverability. In particular, deleting the wrong index can wipe all documents, mappings, and settings of that index from the cluster.

This lesson belongs to the **Indexes and Aliases** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document indexing, full-text search, and document analysis with mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search, alongside shard management, query optimization, security, backup, and Java/Spring Data Elasticsearch integration. The focus here is **controlled index lifecycle management**, including accurately identifying target resources before acting, protecting aliases/data streams, and recovering when needed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **open**, **closed**, and **deleted** index states; understand their effects on search APIs, writes, and disk usage.
2. Execute `POST /{index}/_close`, `POST /{index}/_open`, and `DELETE /{index}` using **explicitly verified concrete index names**.
3. Check index status, aliases, write indices, data streams, shards, and document counts before deciding.
4. Explain why **close is not a backup**, **delete is not close**, and opening an index does not guarantee shards are immediately ready.
5. Design a safe sequence: verify target → stop/redirect writes if needed → snapshot/verify → execute → verify post-operation.
6. Use aliases to switch applications to a new index while keeping a fallback path before deleting the old index.
7. Recognize special cases such as data stream backing indices, `manage`/`delete_index` permissions, wildcards, and mistakes during cluster instability.

## 2. Three States with Distinct Operational Meanings

A standard index is created in the **open** state. When closing an index, Elasticsearch keeps metadata and data on disk, but disallows document access like an open index. When deleting an index, Elasticsearch removes the index resource itself from the cluster; recovering old data requires an independent recovery path such as a valid snapshot.

| Criterion | Open | Closed | Deleted |
|---|---|---|---|
| Index remains in cluster metadata | Yes | Yes | No |
| Can search documents with `_search` | Yes, if shards are ready and authorized | No | No |
| Can index/update/delete documents | Yes, if unblocked and authorized | No | No |
| Existing data on disk | Maintained | Maintained | Index data is removed from the cluster |
| Can reopen via `_open` | Already open | Yes, if environment allows | No |
| Can recover from the operation itself | Not needed | Use `_open` | No direct undo |
| Replaces snapshot/backup | No | No | No |

```text
    PUT /index                         POST /index/_close
  (create index)               +------------------------------+
        |                      |                              |
        v                      v                              |
     +--------+             +---------+                      |
     |  OPEN  | ----------> | CLOSED  |                      |
     +--------+             +---------+                      |
        ^                      |                              |
        +----------------------+                              |
               POST /index/_open                               |
        |                                                     |
        +---------------------- DELETE /index ----------------+
                                   |
                                   v
                               [DELETED]
                       (cannot _open again)
```

This diagram illustrates logical state transitions. In practice, `_close` and `_open` require cluster state updates, shard resource allocation/release, and may wait on specific conditions; `acknowledged` should not be interpreted as all replicas and queries being immediately ready.

### 2.1. What Resources Does a Closed Index Still Consume?

A closed index still consumes **disk storage** and **cluster state metadata**. It reduces resources dedicated to indexing and searching compared to an open index, yet it is not a disk-freeing operation, log purge, or storage policy substitute. If the goal is reclaiming capacity long-term, evaluate retention, snapshots, and controlled deletion.

### 2.2. Deleting an Index vs. Deleting Documents

Compare three APIs:

```http
DELETE /orders-v1/_doc/order-1001

POST /orders-v1/_delete_by_query
{
  "query": {
    "term": {
      "status": "expired"
    }
  }
}

DELETE /orders-v1
```

- `DELETE /orders-v1/_doc/order-1001` deletes **one document**.
- `_delete_by_query` deletes documents matching a query, subject to conditions, permissions, and conflict handling.
- `DELETE /orders-v1` deletes **the entire index**: documents, mappings, settings, and storage structures associated with that index. This is the highest-impact operation.

Never run the last example on a real business index until completing the protective checks presented below.

## 3. Identifying the Right Resource: Concrete Index, Alias, Data Stream

Before closing, opening, or deleting, the most important step is knowing whether the name you see represents a **concrete index**, an **alias**, or a **data stream**.

| Type | Role | Mistake to Avoid |
|---|---|---|
| Concrete index, e.g., `products-v1` | Resource storing data, holding shards, mappings, and settings | Deleting an index applications still write to |
| Index alias, e.g., `products-current` | Logical name pointing to one or more indices | Thinking removing an alias deletes data, or assuming an alias always points to one index |
| Data stream, e.g., `events-app` | Collection of backing indices managed for event data | Manually closing/deleting an active **write backing index** |
| Hidden/system index | Index serving system or internal features | Wildcard or near-match operations breaking services |

An **alias** is not a copy of data. Removing an alias mapping changes only logical access; the physical index remains. Conversely, one index can be referenced by many aliases, so deleting an index impacts every alias, pipeline, and application relying on it.

### 3.1. Verify Names Before Touching an Index

The commands below are primarily for **reading and verification**; run them in Kibana Dev Tools:

```http
GET /_resolve/index/products-current

GET /_alias/products-current

GET /_cat/indices/products-v1?v=true&h=health,status,index,docs.count,store.size

GET /products-v1/_settings

GET /products-v1/_mapping

GET /_cluster/health/products-v1?pretty
```

- `_resolve/index` identifies whether a name is an index, alias, or data stream on versions supporting this API.
- `_alias/products-current` shows which concrete indices the alias points to and properties such as `is_write_index`, filter, or routing.
- `_cat/indices` shows `open`/`close` status and basic metrics; document stats may be absent while an index is closed.
- `_settings` and `_mapping` confirm you are acting on the index with the expected design.
- `_cluster/health/{index}` checks shard allocation health before closing or opening.

If an alias does not exist, `GET /_alias/...` may return 404; that verifies the alias is absent, not whether a concrete index of the same name exists. Always record the **exact concrete index name** an administrative operation will target.

### 3.2. Can You Delete Through an Alias?

Index management APIs have specific rules for index names and wildcards. Specifically, the **Delete Index API requires a concrete index name**—do not pass an alias name expecting Elasticsearch to pick an index to delete. If an alias points to multiple indices, picking "the first index" would be unsafe.

Compare two very different operations:

```http
DELETE /products-v1/_alias/products-current

DELETE /products-v1
```

The first command **removes alias `products-current` from `products-v1`**; the second **deletes index `products-v1`**. If applications actively rely on that alias, removing the alias can still disrupt service even though data has not been deleted.

### 3.3. Be Careful with Data Streams

A data stream typically has multiple backing indices and one active **write index**. Avoid acting directly on a backing index still used by the data stream for writes. With the Delete Index API, Elasticsearch prevents deleting the **current write index** of a data stream; roll over to obtain a new write index before handling older backing indices under retention policies.

Inspect a data stream with:

```http
GET /_data_stream/events-app
```

For logs/metrics/time-series data, prefer **data stream lifecycle or ILM** according to your version/deployment capabilities instead of manually closing/deleting backing indices one by one. Avoid confusing regular index aliases with data stream aliases, as write and rollover rules can differ.

## 4. Closing an Index: `POST /{index}/_close`

**Closing an index** is useful when retiring an older dataset while keeping the option to reopen it, or when operational policy moves rarely accessed indices out of a searchable state.

### 4.1. Syntax

```http
POST /products-v1/_close
```

User-facing effects:

1. Elasticsearch processes the close request and updates cluster state.
2. Documents and storage structures for the index remain on disk.
3. Search and document write operations on the index are blocked while closed.
4. Index state is visible via admin APIs; searching resumes only after reopening succeeds and shards recover sufficiently.

Where permitted, some versions allow closing multiple indices at once, yet safe operational practice favors **explicit index names** and checking whether each index is an active write target.

### 4.2. Is Closing the Same as Blocking Writes?

No. Closing an index also blocks **searching/reading documents**, whereas real-world needs are often "stop writes to the old index while letting users continue querying it."

To keep an index searchable while temporarily blocking writes, consider a **write block**:

```http
PUT /products-v1/_block/write
```

Once ready for writes again and the block reason is verified, remove it via the corresponding setting:

```http
PUT /products-v1/_settings
{
  "index.blocks.write": false
}
```

The write-block API ensures the block takes effect under Elasticsearch mechanics; it is useful before workflows that must halt new writes. **Never remove a block blindly** if another cause placed it—such as system policy, disk capacity alarms, migration workflows, or maintenance. A write block is not a backup measure.

### 4.3. Impact on Applications and Jobs

Before closing, verify whether applications reference the index directly or via aliases; ingest jobs, bulk loaders, updates, transforms, reindex tasks, dashboards, or queries might still depend on it. After closing, search/write requests generally fail with errors such as `index_closed_exception`. This is a disruptive API behavior change even though data remains intact.

If retiring an old index during migration, normally switch aliases/write paths to the new index before closing the old one. Also check **snapshot policies**: standard Elasticsearch snapshots usually cover eligible **open indices** only, so take and verify required backups **before closing**, rather than assuming closed indices will be backed up in future snapshots.

## 5. Opening an Index: `POST /{index}/_open`

**Opening an index** returns a closed index to a usable state. Elasticsearch must allocate shards and recover required structures before the index serves full queries.

```http
POST /products-v1/_open
```

You can wait for a minimum number of active shard copies when opening:

```http
POST /products-v1/_open?wait_for_active_shards=1&timeout=30s
```

The response may contain fields such as `acknowledged` and `shards_acknowledged`, depending on version. **`acknowledged: true` does not mean all replicas are STARTED**, and `shards_acknowledged: false` must be reviewed alongside cluster health and post-operation checks.

After opening, verify:

```http
GET /_cat/indices/products-v1?v=true&h=index,status,health,docs.count

GET /_cat/shards/products-v1?v=true&h=index,shard,prirep,state,node

GET /_cluster/health/products-v1?wait_for_status=yellow&timeout=30s

GET /products-v1/_search
{
  "size": 1,
  "query": {
    "match_all": {}
  }
}
```

In a cluster with active primaries but missing replicas, health can remain `yellow`; opening successfully does not instantly make the cluster `green`. Verify application expectations and actual allocated replica counts before routing production traffic.

### 5.1. Why Can `_open` Fail or Be Slow?

- The cluster lacks storage/CPU/I/O resources to allocate shards.
- Some primary shards cannot recover or lack valid copies.
- Allocation filtering, disk watermarks, or placement rules block shard assignment.
- Caller privileges or managed/serverless environment policies disallow the operation.
- The index holds many segments/data and recovery takes time.

Do not try to "fix" this by deleting replicas or dismissing warnings before understanding the root cause. Use cluster health, shard allocation explain, and logs to diagnose.

## 6. Deleting an Index: `DELETE /{index}`

The **Delete Index API** destroys an index resource. A successful request removes the index and its metadata from the cluster; `_open` cannot undo this deletion.

```http
DELETE /products-v1
```

The command above **illustrates a dangerous syntax**. Execute it only when `products-v1` is truly eligible for deletion and data protection steps are complete. For practice, use the dedicated test index in Section 10.

### 6.1. Consequences to Understand Clearly

- **Documents, mappings, settings, and shard data** for the index are removed; queries against that index stop working.
- **Aliases pointing to the deleted index** lose that reference. If an alias has no remaining indices, applications may fail immediately.
- **Previously completed snapshots** can restore data, provided a working repository, valid snapshot, and tested restore procedure exist.
- **Replicas are not independent backups:** deleting an index removes both primaries and replicas—you cannot "open a replica" to undo it.
- **Delete Index** differs from **Delete Document** and **Delete By Query**; never mix up similar-looking API names.

Exactly how many filesystem bytes are freed and when depends on OS state, open file handles, shard lifecycle, and snapshot repositories; never use `DELETE` as an unverified cure-all for disk alerts.

### 6.2. Index Name Safeguards on Destructive Operations

Elasticsearch provides cluster setting `action.destructive_requires_name` to restrict destructive operations using ambiguous names like `_all` or wildcards. In typical setups this is `true`, requiring the Delete Index API to receive an **explicit index name**.

Keep this protection enabled and avoid patterns like:

```text
DELETE /*
DELETE /_all
DELETE /logs-*
```

These lines are shown solely to recognize operations **never to put in runbooks**. Wildcard support or exact behavior can vary by version and configuration; do not disable safeguards for "easier cleanup."

**Prevention:** automated tools should first fetch the **list of intended concrete indices**, present it for review, validate against allowlists, and execute against explicit targets one by one. Never concatenate untrusted input directly into the Delete Index API.

### 6.3. Index Deletion Requires Separate Privileges from Document Deletion

Elasticsearch separates index-level privileges such as `delete` (deleting documents) and `delete_index` (deleting an entire index). Open/close APIs generally require index management privileges such as `manage` on the target index; the Delete Index API requires appropriate privileges, typically `delete_index`.

An application that only searches or writes data **should never** be granted `delete_index`. For retention cleanup jobs, use a dedicated automation identity, scoped to specific index patterns, with auditing to trace who or what executed the deletion.

## 7. Mandatory Checklist Before Deleting a Real Index

A deletion may follow reindexing, migration, end of data retention, or cleanup. Identify one exact index (e.g., `orders-v1`) and proceed step by step:

### Step 1 — Verify Environment, Cluster, and Identity

- Confirm which endpoint and cluster you are connected to: **dev/staging/production**.
- Check the active account, purpose of the operation, and permitted index scope.
- Record the concrete index name, namespace, creation date/logical version, data owner, and associated ticket/runbook.
- Never infer an index from similar prefixes; `orders-v1` and `orders-v10` are different indices.

### Step 2 — Verify the Index and All References

```http
HEAD /orders-v1

GET /_cat/indices/orders-v1?v=true&h=index,status,health,docs.count,store.size

GET /orders-v1/_mapping

GET /orders-v1/_settings

GET /_alias
```

`GET /_alias` can return all cluster aliases, so on large systems query or inspect only the relevant scope. The goal is spotting aliases pointing to the index and applications using them. Also check data stream backing indices, write pipelines, dashboards, transforms, batch jobs, ILM policies, and any direct callers.

### Step 3 — Halt or Redirect Writes and Perform Final Data Checks

If writers remain active, deletion can lose data arriving between verification and deletion. For migrations, move applications to the new alias/write index per procedure. If data must be frozen cleanly before a snapshot, stop writers and apply a write block where appropriate.

To check data scale deliberately:

```http
GET /orders-v1/_count
{
  "query": {
    "match_all": {}
  }
}

GET /orders-v1/_search
{
  "size": 3,
  "query": {
    "match_all": {}
  }
}
```

Document counts or a few sample documents support verification only—they do not prove all data is backed up. If data is sensitive, never paste returned contents into public tickets.

### Step 4 — Take a Snapshot Before Deleting and Verify Restore Capability

Elasticsearch snapshots are normally created via a **registered, properly configured repository**. Assuming `ops_repo` already exists with proper access:

```http
PUT /_snapshot/ops_repo/predelete-orders-v1-20261129?wait_for_completion=true
{
  "indices": "orders-v1",
  "include_global_state": false
}
```

Then verify the snapshot:

```http
GET /_snapshot/ops_repo/predelete-orders-v1-20261129
```

Proceed only once the snapshot **completed successfully** and includes the expected index. Do not treat API acceptance of the snapshot request as proof of completion. Take snapshots **while the index is open**; closed indices should not be assumed to be backed up in normal snapshots.

For critical systems, test restoring under a new name in an appropriate environment (and verify mappings, document count, and sample queries):

```http
POST /_snapshot/ops_repo/predelete-orders-v1-20261129/_restore
{
  "indices": "orders-v1",
  "rename_pattern": "orders-v1",
  "rename_replacement": "orders-v1-restored",
  "include_global_state": false
}
```

The restored index name **must not collide** with an existing index; also check version compatibility, permissions, disk space, and shard resources. If writes continued after the snapshot, the snapshot will not contain changes occurring after the snapshot point—so the transition window must be controlled.

### Step 5 — Confirm the Name and Execute Deletion

Before sending the request, verify **exactly one concrete index** against the approved list, snapshot completeness, and write-path status. Organizational process may require data-owner approval, especially in production.

```http
DELETE /orders-v1
```

Once the server returns success, verify:

```http
HEAD /orders-v1

GET /_resolve/index/orders-current
```

`HEAD /orders-v1` returning 404 shows the index name no longer exists at check time; also verify alias `orders-current` (if any) still points to a valid index and writers/searchers behave as expected. Record the outcome in the operations log.

### Step 6 — Retain Recovery Info and Monitor Post-Operation

Keep the snapshot and restore runbook per retention policy. Monitor application 404/403/5xx errors, ingestion health, document counts on the new write target, and cluster health. If an accidental deletion is discovered, **stop any further actions that could complicate recovery** and restore per plan; do not try running `_open` on a deleted index.

## 8. Using Aliases to Avoid Deleting an Index Serving Applications

The purpose of an alias is decoupling **the logical name applications use** from **physical index names**. Example:

```text
Initially:
    Application ---> products-current (alias) ---> products-v1 (index)

Create new index:
    Reindex/migrate ---> products-v2 (index)

Switch alias:
    Application ---> products-current (alias) ---> products-v2 (index)
    products-v1 still exists for comparison/rollback

After retention window and backup:
    Delete products-v1 per runbook
```

Assuming `products-v2` has been created, populated, verified for mappings/queries, and writers are consistent, switch the alias with one atomic alias update request:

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

Here, `remove` only detaches the alias mapping from `products-v1`, while `add` attaches it to `products-v2`. Use `is_write_index` to specify the write target explicitly; when an alias points to multiple indices, designating the write index is especially critical. After switching:

```http
GET /_alias/products-current

GET /products-current/_count
{
  "query": {
    "match_all": {}
  }
}
```

**Never confuse the `remove` and `remove_index` actions in the Aliases API.** `remove_index` deletes the index, whereas `remove` only detaches the alias; using the wrong one destroys data. Never put `remove_index` in a cutover request when the goal is merely switching aliases.

### 8.1. What Aliases Help With—and What They Do Not

Aliases redirect access and let you keep the old index around for rollback for a period of time. However:

- Aliases do not synchronize data between `products-v1` and `products-v2`.
- Reindex/migration must handle changes occurring during data transfer; write locks, delta catch-up, or controlled dual-write may be required.
- Switching aliases does not replace snapshots and data quality verification.
- If an application still uses the concrete index name `products-v1` in config, it will not automatically follow the alias.
- An alias may carry filters/routing; when switching aliases, verify those properties so read scope or write routing does not change unintentionally.

In time-series pipelines using data streams, also study rollover and lifecycle policies, because backing index workflows differ from a manually managed chain of concrete indices and aliases.

## 9. Choosing the Right Operation for Your Goal

| Need | Action | What Must Be Checked |
|---|---|---|
| Pause both reads and writes on an index, keeping data | `_close` if environment permits | Aliases, dependent jobs, taking snapshots before closing |
| Query previously closed data again | `_open` | Shard recovery, health, permissions, searchability |
| Stop writes while allowing reads | Write block or switch write alias | Writers coordinated, block applied for the right reason |
| Move to a new mapping/schema | New index, reindex, verify, switch alias | Data completeness, cutover, and rollback |
| Reclaim space after retention expires | Snapshot per policy, then `DELETE /concrete-index` | Retention, data stream/ILM, target list, restore readiness |
| Delete one bad document | `DELETE /index/_doc/id` | ID, routing, and OCC if needed |
| Delete documents matching a condition | `_delete_by_query` | Query, expected doc count, conflicts, cluster load |
| Automatically expire time-based log data | Lifecycle/retention for data streams or ILM | Rollover conditions, retention phases, privileges |
| Recover a deleted index | Restore from a valid snapshot | Repository, index name, compatibility, resources |

## 10. Safe Lab: Create → Close → Open → Delete a Test Index

The commands below are for a **dev/test cluster** with index management privileges, using an easily recognizable name `lab-index-lifecycle-001`. Operate only on lab indices you created yourself. If the name already exists, pick another name so you never overwrite or delete someone else's data.

### 10.1. Create an Index with Minimal Mapping

```http
PUT /lab-index-lifecycle-001
{
  "mappings": {
    "properties": {
      "message": { "type": "text" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" }
    }
  }
}
```

Insert one document and wait for refresh so queries see it:

```http
PUT /lab-index-lifecycle-001/_doc/demo-1?refresh=wait_for
{
  "message": "Kiểm thử vòng đời index",
  "status": "demo",
  "created_at": "2026-11-29T09:00:00Z"
}
```

Verify:

```http
GET /_cat/indices/lab-index-lifecycle-001?v=true&h=index,status,health,docs.count,store.size

GET /lab-index-lifecycle-001/_doc/demo-1
```

Expected result: the index is `open` and contains document `demo-1`.

### 10.2. Close the Index and Observe Access Errors

```http
POST /lab-index-lifecycle-001/_close

GET /_cat/indices/lab-index-lifecycle-001?v=true&h=index,status,health,docs.count,store.size
```

The index transitions to `close`. Try querying:

```http
GET /lab-index-lifecycle-001/_search
{
  "query": {
    "match_all": {}
  }
}
```

Expected result: the query fails because the index is closed (typically `index_closed_exception`). Do not misinterpret this error as documents having been deleted.

### 10.3. Reopen and Verify Data

```http
POST /lab-index-lifecycle-001/_open?wait_for_active_shards=1&timeout=30s

GET /_cluster/health/lab-index-lifecycle-001?wait_for_status=yellow&timeout=30s

GET /lab-index-lifecycle-001/_doc/demo-1
```

If primaries are active and permissions are valid, reading `demo-1` succeeds. This proves data survived close/open, not that close acts as a backup.

### 10.4. Delete the Lab Index After Verifying the Exact Name

First confirm the name and state:

```http
GET /_cat/indices/lab-index-lifecycle-001?v=true&h=index,status,health,docs.count

HEAD /lab-index-lifecycle-001
```

Only when certain this is a disposable lab index with no data to keep, run:

```http
DELETE /lab-index-lifecycle-001

HEAD /lab-index-lifecycle-001
```

Expected outcome: delete succeeds, and HEAD then returns 404. Trying `POST /lab-index-lifecycle-001/_open` will not bring old data back. If a new index is created with the same name, it is a **brand new index**, not a recovery of the deleted one.

### 10.5. Keeping a Recovery Point in the Lab

When a test snapshot repository is registered, take a snapshot while the lab index is **open**, prior to deletion. Restore afterward to a **different index name** to compare. Never test backup procedures by deleting a real index to "verify restore."

## 11. Common Errors and Troubleshooting

| Symptom | Likely Cause | Resolution |
|---|---|---|
`index_closed_exception` when searching | Index is closed | Check state; reopen if permitted and appropriate |
`index_not_found_exception` after delete | Index does not exist | Verify name; if deleted by mistake, restore from snapshot |
`security_exception` or HTTP 403 | Missing `manage` / `delete_index` privilege | Check roles and identity; avoid granting broad superuser |
Alias returns wrong index | Multi-target alias or incomplete cutover | `GET /_alias/{alias}`, verify `is_write_index` |
Open returns `acknowledged: true` yet queries fail | Shards not active yet or recovery still running | Check `_cat/shards` and cluster health |
Delete blocked due to wildcard name | `action.destructive_requires_name` or version restriction | Specify exact concrete index; keep safeguards intact |
Cannot delete write backing index | Index is currently a data stream's write index | Inspect data stream, roll over/apply lifecycle first |
Close rejected in managed environment | Cluster policy/deployment disables close | Read message, check ops policy; consider ILM, write block, or aliases |
Disk usage doesn't drop as expected after close | Close retains data on disk | Use controlled retention/snapshot/delete |
No data after restore | Snapshot lacked index, incomplete restore, wrong target name | Inspect snapshot manifest, restore status, and target index name |

### 11.1. Checking Index Existence and Shard Allocation

```http
HEAD /lab-index-lifecycle-001

GET /_cluster/health/lab-index-lifecycle-001?pretty

GET /_cat/shards/lab-index-lifecycle-001?v=true&h=index,shard,prirep,state,node
```

In large environments, CAT APIs are mainly for human observation. For monitoring systems or automated jobs, prefer stable JSON APIs suited to the task, and retain traces/audit logs for config-mutating requests.

## 12. Integrating into Java/Spring Admin Tools

Java or Spring Data Elasticsearch applications normally work with **documents** and do not need privileges to delete entire indices. Close/open/delete actions belong in a **separate administrative service**, executed only with an appropriately privileged identity and target-verification checks.

With a configured `ElasticsearchClient`, conceptual example using Elasticsearch Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;

public final class IndexLifecycleAdmin {
    private final ElasticsearchClient client;

    public IndexLifecycleAdmin(ElasticsearchClient client) {
        this.client = client;
    }

    public void closeLabIndex() throws Exception {
        client.indices().close(c -> c.index("lab-index-lifecycle-001"));
    }

    public void reopenLabIndex() throws Exception {
        client.indices().open(c -> c.index("lab-index-lifecycle-001"));
    }

    // Use only on lab indices verified as safe to delete.
    public void deleteLabIndex() throws Exception {
        client.indices().delete(c -> c.index("lab-index-lifecycle-001"));
    }
}
```

This snippet illustrates SDK API calls only; it is **not a production runbook**, and index-deletion endpoints should never be exposed arbitrarily to user interfaces. Real automation requires:

- An **allowlist** or validation mechanism for concrete index names and environments.
- A dry-run mode listing target resources without running destructive commands.
- Least-privilege separation from search/ingest application accounts.
- Execution logs capturing cluster, index name, triggering user/job, request ID, outcome, and related snapshot; strip credentials/secrets.
- Error/timeout handling that checks actual cluster state before retrying. Never assume a timed-out request did not execute.

Similarly, in Spring Data Elasticsearch, verify your client/abstraction version and prevent lifecycle operations from running automatically on every application startup, since they affect the whole cluster.

## 13. Reinforcement Exercises

### Exercise 1 — Distinguishing Close and Delete

Create a lab index with a few documents, close it, and try searching. Reopen it and confirm documents remain intact. Then delete the lab index, try reopening it, and explain why the data cannot be recovered.

**Expected outcome:** distinguish surviving data after close from deleted data; understand `_open` is not restore.

### Exercise 2 — Spotting Risks with Aliases

Create `orders-v1`, alias `orders-current`, and a test app using the alias. Next create `orders-v2` and switch the alias via `POST /_aliases`. Check the write target, search target, and whether the old index still exists.

**Expected outcome:** understand the difference between removing an alias, switching an alias, and deleting a concrete index; never use `remove_index` just to switch aliases.

### Exercise 3 — Building a Pre-Delete Checklist

Suppose you receive a request to delete `logs-2026.10` from production. List everything to check: environment, write target, ILM/data stream, aliases, document count, snapshot, restore verification, permissions, and post-delete monitoring.

**Expected outcome:** proceed only after verifying the exact concrete index name and confirming no data needs to be retained.

### Exercise 4 — Keeping Reads Alive While Blocking Writes

On an open lab index, test applying a write block. Confirm writes are rejected while read queries still succeed; then remove the block properly.

**Expected outcome:** understand why write blocks are better than closing in certain migration scenarios.

### Exercise 5 — Restoring to a New Name

Using a test snapshot repository, snapshot a lab index while it is open, restore it to a new index name, and compare document counts and mappings. Contrast this with closing/opening an index to identify which mechanism truly recovers from a backup copy.

**Expected outcome:** grasp the relationship between index lifecycle and snapshot/restore without relying on replicas or closing as backups.

## 14. Self-Check Questions

1. Does a closed index still retain metadata and disk space? When should close be used?
2. Why does `DELETE /index` differ fundamentally from `DELETE /index/_doc/id`?
3. When an alias points to two indices, which property must be inspected to determine the write target?
4. Why must you verify the concrete index name before calling the Delete Index API?
5. What does `action.destructive_requires_name` protect against? Should it be disabled to run wildcard cleanups?
6. After opening an index, why should you inspect shard states and cluster health?
7. Why must a snapshot finish before deletion? Can closing substitute for a snapshot?
8. When should a write block be used instead of closing?
9. Why can't you directly delete the active write backing index of a data stream?
10. What is the difference between `remove` and `remove_index` in the Aliases API?
11. If a Delete Index request times out, should you immediately retry with a guessed name?
12. Should a Java application using Spring Data Elasticsearch hold `delete_index` privilege by default? Why?

## 15. Takeaways

**Close** pauses reads and writes while keeping the index and data on disk; **open** returns a closed index to service once shards are ready; **delete** removes the index with no direct undo. A safe workflow starts with knowing the exact resource name and any associated aliases/data streams, then verifying privileges, impact on writers/searchers, backups, and restore readiness before changing state.

When operating Elasticsearch for full-text search, aggregations, or vector search, a single index can serve multiple applications while underlying resources span shards and replicas. Therefore, index lifecycle actions must be treated as system-level changes—controlled with aliases, least-privilege access, snapshots, and post-action verification. The same principle applies when building admin tooling in Java/Spring Data Elasticsearch: **the API call is short, but verifying the exact target and having a recovery path are what matter most.**
