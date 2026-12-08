# Read Aliases, Write Aliases, `is_write_index`, and Atomic Alias Switching

In Elasticsearch, an **index** is where documents and search structures are stored; an **alias** is a logical name pointing to one or more indices (or, where applicable, data streams). Applications call the alias to search and write data, while the system can swap the physical index behind it. This mechanism is essential when changing mappings/analyzers, reindexing, rolling out a new version, rolling over time-based data, or changing topology without modifying application endpoints.

This lesson belongs to the **Indexes and Aliases** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The focus is on distinguishing **read aliases**, **write aliases**, setting **`is_write_index`**, and safely performing **atomic alias switching**. Examples use the REST API; the same principles apply when working via the Elasticsearch Java API Client or Spring Data Elasticsearch. This also forms the foundation for mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, and data governance.

## 1. Physical Index and Logical Alias

Suppose a retail application accesses index `products-v1`. One day you need to change a field type or analyzer and create index `products-v2`. If clients reference `products-v1` directly, switching to the new index forces applications to change configurations, redeploy, or coordinate multiple clients.

Instead, use two stable aliases:

- **`products-read`**: the application's `_search` query target.
- **`products-write`**: the target for indexing, updating, or deleting documents.

~~~mermaid
flowchart LR
    App["Application / Java / Spring"] -->|"Search via products-read"| RA["Read alias"]
    App -->|"Index via products-write"| WA["Write alias"]
    RA --> V1["products-v1 (physical index)"]
    WA --> V1
    V2["products-v2 (new prepared index)"]
    Switch["Switch aliases in one request"] -.-> RA
    Switch -.-> WA
    RA -. "After cutover" .-> V2
    WA -. "After cutover" .-> V2
~~~

**Aliases do not copy documents and do not automatically synchronize data between indices.** An alias is metadata managing target names. Changing an alias is very fast compared to migrating millions of documents, yet the application or migration workflow must still ensure data in the new index is complete.

| Property | Physical Index | Alias |
| --- | --- | --- |
| Contains shards, mappings, data | Yes | Not directly |
| Can be used in REST API paths | Yes | Yes, with supported APIs and usage |
| One name can cover multiple indices | No | Yes |
| Suitable for version identifiers | `products-v1`, `products-v2` | `products-read`, `products-write` |
| Effect when renaming target | Must update clients if called directly | Clients keep the alias; admin updates metadata |

For clarity, this lesson uses **index aliases** (aliases pointing to regular indices). Data stream aliases have separate write rules, noted later.

## 2. Creating an Index and Two Aliases from the Start

The examples below assume an Elasticsearch cluster is running and the REST API is protected by appropriate authentication/TLS. Send requests in Kibana Dev Tools or an authorized HTTP client.

### 2.1. Creating Index `products-v1`

~~~http
PUT /products-v1
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  },
  "aliases": {
    "products-read": {
      "is_write_index": false
    },
    "products-write": {
      "is_write_index": true
    }
  }
}
~~~

In this configuration:

1. **`products-v1`** is the index holding the actual mapping and shards.
2. **`products-read`** is set to `is_write_index: false` to prevent accidentally using it as a write target while pointing to an index.
3. **`products-write`** is set to `is_write_index: true` to explicitly designate the index receiving write operations.

Both aliases currently point to `products-v1`, yet they have distinct purposes and write rules. Elasticsearch **does not have two separate object types called "read alias" and "write alias"**; this is a naming, authorization, and business configuration pattern. `is_write_index` is the property that identifies the write target when an alias can reference multiple indices.

### 2.2. Writing via the Write Alias

~~~http
PUT /products-write/_doc/p-1001?require_alias=true&refresh=wait_for
Content-Type: application/json

{
  "name": "Tai nghe Bluetooth chống ồn",
  "category": "audio",
  "price": 1290000,
  "status": "active",
  "updated_at": "2026-11-29T08:00:00Z"
}
~~~

Elasticsearch receives target `products-write`, resolves the **write index** as `products-v1`, and routes the operation to the appropriate shard. The document actually resides in `products-v1`; the alias acts only as the target name.

The **`require_alias=true`** parameter requires the write target to be an alias rather than allowing a physical index name directly on APIs supporting this parameter. It helps catch cases where a client mistypes an alias or accidentally writes to a physical index. **`refresh=wait_for`** is used in the lab to wait until data becomes visible in search; under heavy write loads, choose a refresh strategy based on performance and latency requirements.

### 2.3. Searching via the Read Alias

~~~http
GET /products-read/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "price": { "lte": 1500000 } } }
      ]
    }
  }
}
~~~

Results can contain hits with `_index: "products-v1"`, because Elasticsearch still stores documents in the physical index. Clients can keep using `products-read` even after the underlying index switches to `products-v2`.

## 3. A Read Alias Can Point to Multiple Indices

**An index alias used for search can point to one or more indices.** For example, a logging system has time-based indices `events-2026-10` and `events-2026-11`; an alias `events-read` covers both. Physical indices must exist before adding the alias.

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "events-2026-10",
        "alias": "events-read"
      }
    },
    {
      "add": {
        "index": "events-2026-11",
        "alias": "events-read"
      }
    }
  ]
}
~~~

Then:

~~~http
GET /events-read/_search
Content-Type: application/json

{
  "query": {
    "match_all": {}
  }
}
~~~

Elasticsearch searches across the relevant shards of **both indices** and coordinates the results. Things to verify when an alias spans multiple indices:

- Whether mappings and analyzers for queried fields are **compatible**; the same field name with different types can cause errors or incomparable scores/results.
- Results come from multiple indices, so **`_id` values can collide across indices**. When uniquely identifying a hit, consider both `_index` and `_id`.
- Querying too many indices/shards can increase fan-out, CPU, memory, and latency. Aliases do not eliminate distributed search costs.
- Non-search or write APIs may have special rules when an alias points to multiple indices; do not assume every API accepts a multi-index target.

### 3.1. Filtered Aliases

An index alias can include a **filter** to restrict documents when running Query DSL queries. For example, exposing only active products:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "products-v1",
        "alias": "products-active",
        "filter": {
          "term": {
            "status": "active"
          }
        }
      }
    }
  ]
}
~~~

Now `GET /products-active/_search` combines the alias filter with the user's query. However, **an alias filter is not an authorization mechanism**: alias filters apply to Query DSL and **are not enforced as an equivalent protection layer for fetching a document by ID**. Do not rely on filtered aliases to isolate customer data; design appropriate roles/privileges, document-level security, or an authorized application layer.

### 3.2. Alias Routing

Aliases also support **`routing`**, **`search_routing`**, and **`index_routing`** to direct requests to shards matching the appropriate routing value:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "tenant-orders-v1",
        "alias": "tenant-a-orders",
        "filter": {
          "term": { "tenant_id": "tenant-a" }
        },
        "search_routing": "tenant-a",
        "index_routing": "tenant-a"
      }
    }
  ]
}
~~~

This example assumes `tenant-orders-v1` already exists and documents for this tenant were written with the corresponding routing value. **Routing is only accurate when all indexing and lookup paths are consistent**, not merely from adding a new alias. It helps limit the shards searched, but does not replace access control. When an alias has multiple routing values, understand how your Elasticsearch version interprets them for search/index operations.

## 4. Write Aliases and the `is_write_index` Rule

Core rule: an alias can read from **multiple indices**, but writing through an index alias must resolve to **a single unambiguous write index**.

| Alias Target State | `is_write_index` | Write via Alias? | Explanation |
| --- | --- | --- | --- |
| Points to **one index** | Omitted | **Yes** | Elasticsearch can treat the sole index as the write index |
| Points to **one index** | `true` | **Yes** | Write target is explicitly designated |
| Points to **one index** | `false` | **No** | Writing through this alias is disabled |
| Points to **multiple indices** | None is `true` | **No** | No unique write index to select |
| Points to **multiple indices** | Exactly one is `true` | **Yes** | Writes go only to the designated index |
| Points to **multiple indices** | Attempting multiple write indices | **Invalid configuration** | Cannot have two write indices for the same alias |

Recommendation for applications: **explicitly set `is_write_index: true` on the write alias**, even when the alias currently points to one index. This keeps behavior clear and avoids surprises when the alias is later expanded.

### 4.1. Example: Multiple Indices with One Write Target

Suppose `logs-000001` and `logs-000002` already exist:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {
      "add": {
        "index": "logs-000001",
        "alias": "logs-write",
        "is_write_index": false
      }
    },
    {
      "add": {
        "index": "logs-000002",
        "alias": "logs-write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Here `PUT /logs-write/_doc/log-100` writes to `logs-000002`, while searching via `logs-write` can still include data from **both** indices. Having "write" in an alias name **does not mean searches only read the current write index**.

If the search set should differ from the write-receiving index, use **two aliases**: `logs-read` for the indices to search and `logs-write` for the write index. This separation keeps applications decoupled from the physical index list.

### 4.2. Note on Data Stream Aliases

Data stream aliases also have a write target, yet **they do not infer a write data stream merely because the alias points to one data stream**. You must set `is_write_index` appropriately. Furthermore, data streams follow an append-oriented model with dedicated write rules, such as using the `create` action when adding documents to a data stream. Do not mechanically apply this lesson's index alias update commands to data streams.

## 5. What Is an Atomic Alias Switch?

To switch `products-read` and `products-write` from `products-v1` to `products-v2`, Elasticsearch provides the **Update aliases API**:

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-read", "is_write_index": false } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
~~~

Valid alias actions are applied in **a single atomic cluster metadata update**. This avoids an intentional intermediate step like "delete alias in request 1, wait, then add in request 2" where clients wouldn't know where the alias points. Inspect `acknowledged`/`errors` and the alias state afterward; in some failure cases within an action list, the response can report per-action results, so **do not conclude success solely from a favorable HTTP status**.

**Atomicity of alias metadata is not a data transaction.** The command above:

- Does not copy documents from v1 to v2.
- Does not wait for any `_reindex` task to finish.
- Does not lock all in-flight requests or synchronize all clients instantaneously against a shared clock.
- Does not resolve documents written to v1 mid-switch.
- Does not guarantee v2 has the right mappings, analyzers, data, or replicas.

Therefore, a "zero-downtime alias switch" requires a **data synchronization plan**, not just a `POST /_aliases` call.

## 6. Controlled Index Transition Workflow: v1 → v2

Suppose you need to change a product index structure to improve Vietnamese search. Some mapping/analyzer changes cannot be applied directly to already-indexed data; the common pattern is creating a new index, reindexing, and switching aliases.

~~~mermaid
flowchart TD
    A["products-v1 serving via aliases"] --> B["Create products-v2 with new mapping/analyzer"]
    B --> C["Reindex data from v1 to v2"]
    C --> D["Reconcile document counts and data quality"]
    D --> E["Pause writes or sync final delta"]
    E --> F["POST /_aliases: atomic read + write switch"]
    F --> G["Verify read/write; resume write stream"]
    G --> H["Monitor, retain v1 long enough as fallback"]
~~~

### Step 1. Index v1 Is Serving Traffic

From Section 2, the system has `products-v1` with:

~~~text
products-read  -> products-v1 (is_write_index=false)
products-write -> products-v1 (is_write_index=true)
~~~

Applications use these logical names in configuration. If some component still writes directly to `products-v1`, the alias switch will not control every write path; identify and fix this before cutover.

### Step 2. Create Index v2 with the New Mapping

For example, updating `name` to a **multi-field** configuration:

~~~http
PUT /products-v2
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword" }
        }
      },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" },
      "updated_at": { "type": "date" }
    }
  }
}
~~~

This example uses a multi-field solely for illustration. For a real analyzer change, design the tokenizer, filters, and normalizers and test on a representative Vietnamese dataset **before** bulk indexing. Verify primary/replica shard counts, refresh, lifecycle, and security on the new index before putting it into service.

### Step 3. Reindex Documents

~~~http
POST /_reindex
Content-Type: application/json

{
  "source": {
    "index": "products-v1"
  },
  "dest": {
    "index": "products-v2"
  }
}
~~~

`_reindex` copies documents by reading from the source and writing to the destination; **it does not automatically copy configurations, settings, mappings, aliases, or index templates**. Hence v2 must be created beforehand. Check `created`, `updated`, `failures`, document counts, and data anomalies in the reindex output.

When executed asynchronously, wait for the task to finish and inspect task results before cutover. Do not assume an accepted request means all data has finished migrating.

### Step 4. Handle Changes Occurring During Reindex

This is the most critical step for **data correctness**. While v1 is still accepting writes, reindex may miss changes arriving after the source snapshot point. Example:

~~~text
09:00  Reindex starts, reads product p-100 at price 1,000,000
09:01  Application updates p-100 in v1 to 900,000
09:02  Reindex finishes; v2 may still hold the old price
09:03  Switch alias without reconciliation -> app sees stale data
~~~

Choose an approach aligned with business needs:

1. **Brief write-pause window:** pause data-mutating operations, sync remaining changes or reindex the necessary delta, verify, and switch aliases before resuming writes.
2. **CDC/outbox/event replay:** capture change events and replay all creates/updates/deletes to v2 in controlled order; catch up to a consistent checkpoint and cut over.
3. **Controlled dual-write:** write to both v1 and v2 during the transition period with retries, idempotency, and reconciliation; handle partial failures (one succeeds, one fails) and out-of-order events.

Do not compare **`_count`** alone: identical counts do not prove identical contents, especially for documents updated or deleted mid-migration. Reconcile by ID/version/timestamp accounting for update semantics and deletes, and run representative queries after reindexing.

### Step 5. Switch Both Aliases in a Single Request

Once v2 reaches the required consistency and the write stream is controlled, send **exactly one** `POST /_aliases` request as in Section 5. That is when logical names switch from v1 to v2.

When search and write paths are separate, switching both aliases in the same request avoids an intentionally inconsistent state like "read is already on v2 while write still goes to v1" during transition. However, **in-flight** requests must still be accounted for in your sync and reconciliation plan.

### Step 6. Verify After Switching and Resume Writes

~~~http
# Check targets of each alias
GET /_alias/products-read
GET /_alias/products-write

# Test querying via read alias
GET /products-read/_search
Content-Type: application/json

{
  "query": {
    "term": { "category": "audio" }
  }
}

# Test writing via write alias
PUT /products-write/_doc/p-verify?require_alias=true&refresh=wait_for
Content-Type: application/json

{
  "name": "Sản phẩm kiểm tra",
  "category": "test",
  "price": 1000,
  "status": "active",
  "updated_at": "2026-11-29T09:00:00Z"
}

# Confirm write reached the new index
GET /products-read/_doc/p-verify
~~~

Writing `p-verify` is a **data-mutating** operation and is only appropriate in test indices or with an approved test-data procedure. In production, verify via read commands, telemetry, and planned business requests.

After cutover, inspect `_index` in results where appropriate and confirm it is `products-v2`. Monitor write errors, search errors, refresh latency, shard resources, query latency, and sync events. Only delete `products-v1` after an observation window and with a proper recovery plan.

## 7. Rollback: Reversing an Alias Does Not Move Data Back

At the metadata level, a `POST /_aliases` request can switch back from v2 to v1. However, if v2 has already accepted new writes after cutover, **v1 does not automatically contain those changes**. Immediate alias rollback can hide recent operations or bring stale data back.

Before rolling back:

- Identify the cause, scope, and impact of the issue.
- Freeze or control the write path according to plan.
- Sync/replay v2 changes back to v1 if you genuinely intend to serve from v1 again.
- Reconcile data, schema, and search requests after recovery.
- Switch aliases in one request and monitor results.

**Snapshot/restore** is the safety net when data is accidentally deleted/corrupted or needs point-in-time recovery, whereas aliases coordinate target names. Replicas and aliases do not replace snapshots.

## 8. Rollover Aliases: Relationship with `is_write_index`

Beyond schema version migrations, `is_write_index` is very useful for continuously growing data such as logs or events. Example index initialization:

~~~http
PUT /events-000001
Content-Type: application/json

{
  "aliases": {
    "events-write": {
      "is_write_index": true
    }
  }
}
~~~

Then you can request rollover on the alias:

~~~http
POST /events-write/_rollover
Content-Type: application/json

{
  "conditions": {
    "max_primary_shard_size": "50gb"
  }
}
~~~

When conditions are met, Elasticsearch can create a new incrementing index such as `events-000002` and update the **write index** of `events-write` to the new index. The old index can remain under the alias for search, while no longer being the write target.

Note that rollover **is not reindexing**: it opens a new write destination without moving older documents. Lifecycle policies can automate rollover in suitable deployments. If using a **separate read alias** such as `events-read`, configure index templates/policies so new indices also receive the read alias as designed; do not assume rolling over one alias automatically updates all other aliases.

## 9. Inspecting and Monitoring Aliases

Useful APIs:

~~~http
# View all aliases
GET /_cat/aliases?v

# View alias by name
GET /_alias/products-read
GET /_alias/products-write

# View aliases attached to an index
GET /products-v2/_alias

# View index info and document counts of physical indices
GET /products-v1/_count
GET /products-v2/_count

# Check shard status of the new index
GET /_cat/shards/products-v2?v
GET /_cluster/health/products-v2
~~~

In the `GET /_alias/products-write` output, verify which index the alias is attached to and its `is_write_index` value. **CAT APIs** are convenient for human operators; automated programs should prefer JSON APIs for stable data structures.

Additional checks:

1. **Alias targets:** do read and write aliases point to the intended indices, and does the write alias have exactly one write index?
2. **Mappings:** do fields used by Query DSL, filters, aggregations, and sorting have the right data types?
3. **Data:** were all required documents migrated, and were concurrent updates/deletes handled?
4. **Cluster health:** do shards, replicas, resource allocation, and query latency meet requirements?
5. **Permissions:** does the application account have least-privilege access to search via the read alias and write via the write alias, while admins hold alias/index management privileges?

## 10. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Writing via alias fails due to missing write index | Alias points to multiple indices and none has `is_write_index: true` | Designate exactly one write index |
| Writing via read alias is rejected | Alias is configured with `is_write_index: false` | Use the designated write alias |
| `_search` returns stale data after cutover | v2 missing delta sync, client using physical index, caching, or in-flight requests | Check alias targets, sync stream, request paths, and refresh |
| Alias points to new index, but search fails | Mappings/analyzers differ across versions; incompatible queries | Inspect v2 mappings and run query regression tests before cutover |
| Accidental writes to an index named similarly to the alias | Typo combined with auto-create index | Use `require_alias=true`, control auto-create, and restrict app privileges |
| `_reindex` completes, but data is missing | Data changed during reindex or task had failures | Reconcile, replay delta, and inspect logs/task output |
| Rollback loses recent updates | v1 did not receive writes after switching to v2 | Back-sync/recover data as planned before flipping aliases |
| Filtered alias does not block fetching document by ID | Alias filter is not a security mechanism | Apply proper authorization; do not use filters as tenant boundaries |
| Rollover lacks new documents on separate read alias | Read alias was not attached to the newly created index | Check index templates and alias attachment actions |

**Strictly distinguish** the `remove` action in `/_aliases` (detaching an alias from an index) from the **`remove_index`** action (deleting an index). In a cutover plan, use `remove` to keep v1 around for reconciliation or rollback; delete an index only with an explicit decision and recovery plan.

## 11. How Should Java and Spring Data Elasticsearch Applications Use Aliases?

For Java/Spring applications, keep target names in configuration:

~~~yaml
search:
  products:
    read-alias: products-read
    write-alias: products-write
~~~

The search service calls `GET /products-read/_search`, while the document creation/update service uses `products-write`. That way, switching `products-v1` → `products-v2` is handled inside the cluster without changing index names across multiple services.

Illustrative usage with the **Elasticsearch Java API Client** (assuming a declared `ProductDoc` DTO class):

~~~java
// Write to write alias; ProductDoc is the application DTO
client.index(i -> i
    .index("products-write")
    .id("p-1001")
    .document(productDoc)
);

// Search via read alias
var results = client.search(s -> s
    .index("products-read")
    .query(q -> q.match(m -> m
        .field("name")
        .query("tai nghe bluetooth")
    )),
    ProductDoc.class
);
~~~

In **Spring Data Elasticsearch**, you can pass `IndexCoordinates.of("products-read")` for search operations and `IndexCoordinates.of("products-write")` for save/write operations via `ElasticsearchOperations`. If using repositories with a fixed index name, design/configure them so read and write paths target the proper aliases; by default, a repository does not automatically know two aliases serve different roles.

Clients must still handle timeouts, retries, and errors when aliases are changing or the cluster is unavailable. Retrying a write with the same `_id` may overwrite the document, whereas auto-generated IDs can create duplicates; design idempotency to match business needs. Aliases stabilize target names—**they do not solve retry semantics or transactional consistency between the source system and the search index**.

## 12. Self-Check Practice Lab

Run on **test indices**:

1. Create `products-v1` along with `products-read` (`is_write_index: false`) and `products-write` (`is_write_index: true`). Write three products via the write alias, then query via the read alias.
2. Try writing a document to `products-read`. Explain why the request is rejected when the read alias has `is_write_index: false`.
3. Create `products-v2` with a new mapping, reindex from v1 to v2. Compare counts, IDs, contents, and key queries.
4. Pause writes in the lab and send **one** `POST /_aliases` request to switch both aliases. Use `GET /_alias/products-read` and `GET /_alias/products-write` to verify.
5. Write `p-verify` via `products-write`, then retrieve it via `products-read`. Confirm the `_index` field in the response is `products-v2`.
6. Create alias `events-read` pointing to two existing indices. Observe search returning data from multiple indices; state the risk if the two indices have incompatible mappings.
7. Explain three cases: an alias with one index and no `is_write_index` specified; an alias with two indices and no write index specified; an alias with two indices where one has `is_write_index: true`.
8. A system updates products while `_reindex` is running. Explain why matching document counts between v1 and v2 are insufficient to approve cutover; design a catch-up or write-pause plan.

## 13. Summary

**Read aliases** let applications search across one or more indices without depending on physical index names. **Write aliases** establish a stable write path; when an alias references multiple indices, there must be **exactly one write index** marked with `is_write_index: true`. Within a single `POST /_aliases` request, Elasticsearch can **update alias metadata atomically**, switching both read and write paths to a new index version.

What determines whether a transition is safe is **data completeness and write-path control**: v2 mappings tested, reindex and deltas completed, concurrent operations handled, aliases verified post-cutover, and a rollback/snapshot plan ready. These principles allow rolling out mapping/analyzer updates, search optimizations, and index lifecycle management while keeping a stable API for application systems.
