# Index API and Create API: Creating New vs. Overwriting by `_id`

## 1. Context and Objectives

In Elasticsearch, two requests that look nearly identical can carry **very different write contracts**:

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "name": "Coffee grinder",
  "price_vnd": 850000
}
~~~

~~~http
PUT /products_ops_demo/_create/P-100
{
  "name": "Coffee grinder",
  "price_vnd": 850000
}
~~~

Both can **create a document** when `_id=P-100` does not exist yet. However, if the ID already exists:

- **Index API** with the default operation `op_type=index` **replaces the entire document** that has the same `_id` with the new content.
- **Create API**, equivalent to `op_type=create`, **refuses to overwrite** and returns a conflict error, typically HTTP `409 Conflict`.

This difference directly affects data protection during retries, duplicate imports, synchronization from a source database, and product status updates. A developer who uses the Index API to "only update the price" and sends only the `price_vnd` field can accidentally **lose `name` and all other fields in `_source`**.

This lesson belongs to the **Document Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, document analysis, working with mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search, while practicing shards, performance, security, backup, and Java/Spring Data Elasticsearch integration. This section focuses on the semantics of **writing a document with a specific ID**.

**After completing this lesson, you should be able to:**

1. Distinguish between the Index API, Create API, auto-generated `_id`, and Update API.
2. Predict whether the outcome will be `created`, `updated`, or `version_conflict_engine_exception` when resending the same `_id`.
3. Explain why the Index API is a **replace/full document write**, not a JSON merge/partial update.
4. Choose the appropriate API for products, events, imports, retries, and **create-if-absent** business logic.
5. Use `if_seq_no`/`if_primary_term` to prevent **lost updates** across multiple writers.
6. Understand `refresh`, routing, aliases, mappings, and data streams when performing writes.
7. Practice a sequence of REST API calls whose results can be verified using GET and search.

> **Scope:** Examples use the Elasticsearch REST API style **without document types** (`_doc`) on a regular index. Data and response values are illustrative; `_seq_no`, `_primary_term`, timings, and shard counts vary by run. Do not test overwrite or delete operations against production data.

## 2. The Big Picture: How Is a Document Identified?

### 2.1. The Triad of `index`, `_id`, and `_source`

A search document typically has a response structure like:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "_version": 1,
  "_source": {
    "product_id": "P-100",
    "name": "Coffee grinder",
    "price_vnd": 850000
  }
}
~~~

- `_index`: the physical index containing the document.
- `_id`: the document identifier at the Elasticsearch layer; used in GET/write/delete-by-ID URLs.
- `_source`: the JSON content of the document stored/represented according to the index configuration.
- `_version`: the internal version number returned when supported, useful for observing writes.

`product_id` inside `_source` is **not automatically** `_id`. An application can intentionally set both to `P-100`, but Elasticsearch does not automatically enforce a constraint that "the `product_id` field must equal `_id`".

In the standard case, an ID identifies a document **within a single index** with consistent routing. The same `_id` can still appear in **two different indices**. When custom routing is used inconsistently, the same `_id` can even be routed to different shards; therefore, `_id` should not be treated as a cluster-wide or cross-tenant unique key.

### 2.2. Decision Flow

~~~mermaid
flowchart TD
    REQ["Write JSON document"] --> ID{"Client-specified _id?"}
    ID -->|"No"| AUTO["POST /index/_doc<br/>Elasticsearch generates ID"]
    ID -->|"Yes"| MODE{"Allowed to replace<br/>an existing ID?"}
    MODE -->|"Yes"| INDEX["PUT /index/_doc/id<br/>op_type=index"]
    MODE -->|"No"| CREATE["PUT /index/_create/id<br/>op_type=create"]
    INDEX --> EXIST{"ID already exists?"}
    EXIST -->|"No"| NEW["result=created"]
    EXIST -->|"Yes"| REPLACE["Replace entire _source<br/>result=updated"]
    CREATE --> EXISTS{"ID already exists?"}
    EXISTS -->|"No"| CREATED["result=created"]
    EXISTS -->|"Yes"| CONFLICT["HTTP 409<br/>keep old document"]
~~~

The diagram illustrates the logical semantics of operations on a **regular index**; it does not depict mapping validation, permissions, routing, optimistic concurrency, or infrastructure errors that may occur before or during a write.

### 2.3. Four Request Forms to Distinguish

| REST Syntax | `_id` Source | When ID Does Not Exist | When ID Already Exists |
|---|---|---|---|
| `PUT /products_ops_demo/_doc/P-100` | Client chooses `P-100` | Creates document | **Replaces document** |
| `POST /products_ops_demo/_doc` | Server auto-generates ID | Creates with a new ID | Does not use a fixed ID to detect business duplicates |
| `PUT /products_ops_demo/_create/P-100` | Client chooses `P-100` | Creates document | **409 Conflict** |
| `PUT /products_ops_demo/_doc/P-100?op_type=create` | Client chooses `P-100` | Creates document | **409 Conflict** |

The Create API also supports `POST /{index}/_create/{id}`. The Index API supports some `POST` forms with an ID depending on the version; for the create/replace-by-ID examples in this lesson, using `PUT` makes the intent clearer.

**Do not misunderstand:** `POST /index/_doc` is not an "auto-update" API. When no ID is provided, Elasticsearch generates a new ID, which easily produces **business-duplicate documents** when a request is retried without a deterministic key.

## 3. Index API: Creating or Replacing the Entire Document

### 3.1. Syntax and Default Behavior

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "product_id": "P-100",
  "name": "Coffee grinder",
  "price_vnd": 850000,
  "status": "active"
}
~~~

If the ID does not yet exist in the index, a successful response typically has `result: created` and HTTP `201 Created`. Abbreviated example response:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "_version": 1,
  "result": "created",
  "_shards": {
    "total": 1,
    "successful": 1,
    "failed": 0
  },
  "_seq_no": 0,
  "_primary_term": 1
}
~~~

The numbers are **illustrative**; do not write tests asserting that `_seq_no` is always `0`. If the ID already exists, the default `op_type=index` operation replaces the document, typically returning `result: updated` and HTTP `200 OK`.

### 3.2. Overwriting Means **Replace**, Not Merge

Suppose the current document is:

~~~json
{
  "product_id": "P-100",
  "name": "Coffee grinder",
  "price_vnd": 850000,
  "status": "active"
}
~~~

Then an **Index API** request is sent with only the price:

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "price_vnd": 790000
}
~~~

Result if the mapping allows it:

~~~json
{
  "_source": {
    "price_vnd": 790000
  }
}
~~~

The `product_id`, `name`, and `status` fields from the old document are **not automatically preserved**. The Index API does not interpret the new JSON as a "patch to merge with the old document".

Reason: the entire body of the Index API is treated as **the document content to be indexed**. Even though the same `_id` is used, the previous source data is replaced by the new body; analyzers, mappings, indexed values, and doc values must be updated accordingly.

**Real-world risk:** Client A reads the document at T0, Client B updates the status at T1, and Client A resends its stale copy with a new price at T2. If A uses the Index API without a version condition, B's change can be overwritten.

### 3.3. What If the Body Is Identical to the Previous One?

The Index API is not a partial-update optimization with no-op detection like the cases supported by the Update API. A request re-indexing the same JSON can still be processed as a write operation and increment the version. Therefore, do not use `result: updated` to infer that the content actually differed from the previous version.

For high-frequency write pipelines, re-indexing unchanged documents increases analysis/indexing, refresh, and merge costs. You may consider emitting events only when the source data actually changes or using a more suitable API, but do not sacrifice distributed correctness just to save writes.

### 3.4. When Is the Index API Useful?

- Synchronizing the **entire** search document from a source database using a stable business key.
- Replacing a document snapshot that has been fully assembled by a worker.
- Restoring/replaying a full state snapshot with proper versioning and ordering handling.
- Intentionally allowing create-or-replace according to a defined business rule.
- Writing idempotently at the **final-state** level when retrying the same payload, while still controlling versions if out-of-order delivery is possible.

Idempotency **with respect to final state** does not mean retries create no new version, incur zero cost, or avoid concurrency issues. In an event pipeline, replaying an old event after a newer one can still revert data to an old state if ordering/version checks are missing.

## 4. Create API: Adding a Document Only When `_id` Is Absent

### 4.1. Syntax

~~~http
PUT /products_ops_demo/_create/P-200
{
  "product_id": "P-200",
  "name": "Roasted coffee beans",
  "price_vnd": 160000,
  "status": "active"
}
~~~

If `P-200` does not exist yet, the operation creates the document. If sent again:

~~~http
PUT /products_ops_demo/_create/P-200
{
  "product_id": "P-200",
  "name": "Roasted coffee beans",
  "price_vnd": 140000,
  "status": "inactive"
}
~~~

Elasticsearch rejects it due to the duplicate ID and **does not replace the old source with the new body**. Typical error response:

~~~json
{
  "error": {
    "type": "version_conflict_engine_exception",
    "reason": "version conflict, document already exists"
  },
  "status": 409
}
~~~

The actual `reason` may be longer and include other index/shard/version details. What matters to check is **HTTP status 409** and the appropriate conflict error type, rather than exact string matching on the explanation message.

### 4.2. `_create` Is Equivalent to `op_type=create`

Both approaches below share the same **create-if-absent** semantics:

~~~http
PUT /products_ops_demo/_create/P-201
{
  "name": "Stainless steel coffee phin",
  "price_vnd": 89000
}
~~~

~~~http
PUT /products_ops_demo/_doc/P-202?op_type=create
{
  "name": "Insulated bottle",
  "price_vnd": 210000
}
~~~

Both succeed only when the corresponding ID does not yet exist. If the ID already exists, both raise a conflict instead of falling back to an overwrite.

The default `op_type` when specifying an ID on the Index API is `index`; when using `POST /index/_doc` to auto-generate an ID, the operation carries creation semantics.

### 4.3. Is HTTP 409 Always an Application Error?

It depends on the business contract:

- **Creating a new account/product whose ID must not collide:** `409` is a valid conflict to return to the client; do not overwrite.
- **Retrying after a timeout on a create request:** `409` may appear because the first attempt already succeeded; **read back and reconcile** the content/business key rather than blindly treating it as success.
- **Worker processing a duplicate event:** `409` may indicate the record already exists, but you must verify the source state/version before skipping.
- **Same ID with a different payload:** do not ignore the conflict if there is any risk of writing the wrong owner, tenant, or state.

Preventing overwrites with `_create` **does not by itself provide system-wide exactly-once delivery**. It only checks whether the ID exists at the write target under the given routing/context.

### 4.4. When to Use the Create API?

- An event should only be added if that specific event key does not exist yet.
- Creating the initial document for an entity that **must not replace** an existing record.
- Importing data with the goal of reporting duplicate IDs for investigation.
- Writing append-only documents, especially for data streams that require a create operation.
- Enforcing a "create-only" rule in Elasticsearch when the caller holds appropriate permissions.

The Create API does not guarantee all business constraints: unique email/phone, unique SKU **across all indices**, or uniqueness on arbitrary fields must be enforced through key design, the source of truth, and concurrency control. Elasticsearch does not provide general-purpose unique constraints on arbitrary fields like a relational database's unique constraint.

## 5. Comparing Index, Create, and Update APIs

| Property | Index API `_doc/{id}` | Create API `_create/{id}` | Update API `_update/{id}` |
|---|---|---|---|
| When `_id` does not exist | Creates new | Creates new | Usually errors unless upsert is requested |
| When `_id` already exists | **Replaces entire document** | **409, does not replace** | Updates via `doc`/script |
| Typical request body | Full JSON document | Full JSON document | Object with `doc`, `script`, optional upsert |
| Used to edit one field | Should not send a body with only that field | No | Yes |
| Has `noop` detection when unchanged? | Not like the Update API | Not applicable if ID collides | Yes depending on features; no-op detection is on by default for `doc` |
| Use case | Replacing a source snapshot | Create-if-absent | Partial updates, incrementing counters, editing a subset |

**Update API example**, changing only `price_vnd` while keeping other fields:

~~~http
POST /products_ops_demo/_update/P-100
{
  "doc": {
    "price_vnd": 790000
  }
}
~~~

When the document exists and the operation succeeds, the Update API reads the existing content on the shard, merges the partial `doc` or executes the script, and re-indexes the result. This is not an in-place partial mutation of a Lucene segment: updating still incurs the cost of re-indexing the document.

When you need operations like incrementing a counter, modifying complex JSON objects, or handling conflicts, you must understand scripts, retries, and optimistic concurrency in the Update API. Do not automatically replace every Index API call with the Update API; the two APIs serve different **write contracts**.

### 5.1. Why Does `PUT` Not Mean Partial Update?

In the REST API, `PUT /index/_doc/id` is a request whose document body represents the **complete state** of the resource. A developer accustomed to JSON PATCH/MERGE PATCH in other APIs might send:

~~~json
{
  "status": "inactive"
}
~~~

and assume the remaining fields will be preserved. Elasticsearch does not define the Index API with those semantics. To edit a field, use the Update API with `doc` or rebuild the **entire** search document from the authoritative source and issue an Index API call with version control.

### 5.2. The Update API Can Upsert, but the Semantics Must Be Clear

Some use cases need to update if present and create if absent. The Update API provides `upsert` or `doc_as_upsert` options:

~~~http
POST /products_ops_demo/_update/P-300
{
  "doc": {
    "status": "active"
  },
  "doc_as_upsert": true
}
~~~

With `doc_as_upsert`, if the document does not exist yet, the data in `doc` is used to create it. If it already exists, only the sent fields are updated. Note that ingest pipelines and upsert modes have API/version-specific limitations; check the documentation for your version before applying them.

**Do not confuse** these three needs: (1) create only; (2) create or replace completely; (3) update partially or create if absent.


## 6. Concurrency Conflicts: `if_seq_no` and `if_primary_term`

### 6.1. How Does a Lost Update Happen?

Suppose document `P-100` has `status=active` and `price_vnd=850000`. Two workers read the state at the initial time:

~~~text
T0: Worker A reads document version X
T0: Worker B reads document version X

T1: Worker B changes status=inactive, writes successfully
T2: Worker A modifies price_vnd=790000 from the old copy, sends Index API
T3: Document is replaced with A's copy => status=active comes back
~~~

If the Index API lacks concurrency control, **a later request can overwrite an earlier result**. Using the same `_id` alone cannot protect edits made by multiple writers.

### 6.2. Reading the Document's Version Tokens

~~~http
GET /products_ops_demo/_doc/P-100
~~~

Example response:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "_version": 3,
  "_seq_no": 12,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "product_id": "P-100",
    "name": "Coffee grinder",
    "price_vnd": 790000,
    "status": "active"
  }
}
~~~

`_seq_no` (sequence number) and `_primary_term` are tokens used for **optimistic concurrency control** over the document's state in its index/shard.

### 6.3. Conditional Write

Having read `_seq_no=12` and `_primary_term=1`, the worker can call the Index API with both conditions:

~~~http
PUT /products_ops_demo/_doc/P-100?if_seq_no=12&if_primary_term=1
{
  "product_id": "P-100",
  "name": "Coffee grinder",
  "price_vnd": 790000,
  "status": "inactive"
}
~~~

If nobody has modified the document since that read, the operation is accepted. If another writer modified it beforehand, the condition does not match and Elasticsearch returns **HTTP 409**. Upon receiving 409, the application must re-read, decide whether to merge/retry or report the conflict to the user, rather than resending the stale copy indefinitely.

Use **both `if_seq_no` and `if_primary_term` together**; do not guess a value from `_version`. The numbers in the example must be replaced with the actual values just read.

### 6.4. Distinguishing Two Types of 409

| Scenario | Primary Reason | Application Behavior |
|---|---|---|
| Create API with an existing `_id` | Record already exists; overwrite is disallowed | Reconcile business logic; do not retry blindly |
| Index API with stale `if_seq_no`/`if_primary_term` | Concurrent modification occurred since read | Re-read state and resolve conflict |

The HTTP status is the same, but the **cause and remediation differ**. Logs should record the operation type, index/alias, ID, routing, HTTP status, and error type, while avoiding exposing auth tokens or sensitive data in the request body.

### 6.5. External Versioning for Data Sync Pipelines

A system whose source database maintains a monotonically increasing `source_version` sometimes uses:

~~~http
PUT /products_ops_demo/_doc/P-100?version=105&version_type=external
{
  "product_id": "P-100",
  "name": "Coffee grinder",
  "price_vnd": 790000,
  "status": "active"
}
~~~

With `version_type=external`, Elasticsearch accepts the operation only when the incoming version is **strictly greater than** the stored version; older/out-of-order versions cause a conflict. This can help a pipeline avoid writing stale state backwards when events are delivered out of order.

Distinguish clearly:

- `_seq_no`/`_primary_term`: optimistic concurrency based on Elasticsearch's tokens for a document on a shard.
- `version_type=external`: compares a version supplied by an **external source** under a monotonically increasing version contract.
- `version_type=external_gte`: allows equal versions, which carries risk if payloads differ; use only when the data stream's semantics are fully understood and controlled.

For DELETE events and late retries, a numeric version alone may **not be enough** to solve all tombstone and long-term recovery problems. Especially when exceeding the deletion retention window, event ordering and source-of-truth checks must be designed explicitly.

## 7. When Does a Document Become Visible in Search?

### 7.1. A Successful Write Is Not Necessarily Searchable Immediately

Elasticsearch is a **near real-time search engine**. A successful Index/Create API call means the write has been processed according to the API contract, but **search** may not see the change until the shard is refreshed.

Example:

~~~http
PUT /products_ops_demo/_doc/P-100
{
  "name": "Coffee grinder",
  "price_vnd": 850000
}
~~~

Immediately afterward:

~~~http
GET /products_ops_demo/_search
{
  "query": {
    "term": {
      "_id": "P-100"
    }
  }
}
~~~

The new document may not appear yet if a refresh has not occurred. Meanwhile, a **direct GET by ID** supports real-time reading by default in normal situations:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

Do not confuse **write acknowledgment** with **search visibility**.

### 7.2. Three `refresh` Values to Remember

| `refresh` | Effect | When to Use |
|---|---|---|
| `false` (default) | Does not trigger or wait for a per-request refresh | Normal high-throughput writes |
| `wait_for` | Waits for the next refresh so data is searchable | Workflows needing to read via search right after writing |
| `true` | Actively refreshes affected shards so changes become visible promptly | Labs/debugging or special cases with explicit requirements |

Example:

~~~http
PUT /products_ops_demo/_create/P-500?refresh=wait_for
{
  "name": "Experimental coffee",
  "price_vnd": 95000
}
~~~

Once the `wait_for` request completes successfully, a subsequent search can see the document according to the awaited refresh state. This is convenient in a lab; in production, you must weigh refresh wait latency, write rate, listener count, refresh interval, and performance.

Do not attach `refresh=true` to every high-volume write request because continuous refreshes incur CPU/I/O/segment overhead. Likewise, do not force manual `_refresh` calls in an application loop when ordinary NRT behavior suffices.

### 7.3. `wait_for_active_shards` Does Not Replace Refresh

`wait_for_active_shards` specifies how many shard copies must be active before a write operation proceeds as requested. It does not by itself make a document searchable, nor does it replace all replication/durability guarantees in infrastructure failure scenarios.

The `_shards` response helps track replication of the write to shard copies; configuring timeouts and acknowledgments does not guarantee all replicas will always succeed regardless of subsequent failures. Inspect `_shards.failed` and related indicators during operations.

## 8. Auto-Generated IDs, Duplicates, and Idempotency Rules

### 8.1. `POST /index/_doc` Generates a New ID

~~~http
POST /products_ops_demo/_doc
{
  "product_id": "P-600",
  "name": "Insulated bottle",
  "price_vnd": 220000
}
~~~

Elasticsearch automatically generates an `_id`. This is a reasonable choice for events without a preexisting business ID or standalone documents. However, if the client resends the same body after a timeout, the second request typically creates a **different ID**, resulting in two documents with `product_id=P-600`.

**Consequence:** Do not use auto-generated IDs for data that requires deduplication by a business key, unless the pipeline has an independent deduplication mechanism.

### 8.2. Choosing Meaningful Business IDs

Several strategies:

- **Product read model:** use the product ID as `_id` so workers can easily overwrite the full state.
- **Event log:** use an immutable event ID as `_id`; the Create API helps detect duplicate processing.
- **Multi-tenant:** combine tenant + business ID into a stable ID, or use designed partitioning/routing. Both access control and per-tenant uniqueness must be protected.
- **Multi-version data:** if each version must be stored as its own document, use an ID combining entity ID and version; if only the current state is stored, use a stable entity ID and control versions.

Choosing an ID should consider length, reconstructability from events, avoiding exposing sensitive information, and API limits. **Do not use internal Lucene document IDs** as durable business keys: they are not the same as Elasticsearch's `_id` and can change during segment merges.

### 8.3. Create-if-Absent Does Not Replace Unique Constraints on the Source

Suppose two documents have:

~~~text
_id=P-700, email=demo@example.invalid
_id=P-701, email=demo@example.invalid
~~~

If `email` is not the ID used in the Create API, both can still be created. Elasticsearch does not automatically enforce uniqueness across arbitrary fields. For accounts, orders, payments, and transactional data requiring strict constraints, a **transactional database or a trusted locking/business validation mechanism** must remain authoritative.

## 9. Conditions Beyond a Simple ID

### 9.1. Mapping and Dynamic Fields

The Index/Create API still goes through the target's mapping. A body with a wrong type, invalid field, or violation of `dynamic: strict` can cause the request to fail.

Example of an explicit mapping:

~~~http
PUT /products_ops_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "price_vnd": { "type": "long" },
      "status": { "type": "keyword" },
      "source_version": { "type": "long" }
    }
  }
}
~~~

If an Index API call sends only `price_vnd` for an existing ID, the mapping above **does not automatically require** the remaining fields to be present. `dynamic: strict` blocks undeclared fields, but it does not turn every field into `required`. Validating document completeness is the responsibility of the document-building/API layer.

If an index is not created beforehand, some configurations may allow **auto-create index** on write. In production, proactively manage index templates, mappings, and auto-creation policies to prevent a typo in an index name from creating an unintended index.

### 9.2. Aliases and Write Targets

Applications can write through an **index alias**:

~~~http
POST /_aliases
{
  "actions": [
    {
      "add": {
        "index": "products_ops_demo",
        "alias": "products_ops_write",
        "is_write_index": true
      }
    }
  ]
}
~~~

Then:

~~~http
PUT /products_ops_write/_create/P-800
{
  "product_id": "P-800",
  "name": "Coffee bag",
  "price_vnd": 130000,
  "status": "active"
}
~~~

The physical target is determined by the alias, while create/replace rules still depend on the operation. If an alias points to multiple indices, **one write index** must be configured. You can use `require_alias=true` on appropriate requests to prevent writing directly to a physical index name or accidentally creating an index due to a typo in the alias name.

**Important:** The same `_id` can coexist across two index versions. During an alias switch, a Create API call targeting v2 can create that ID in v2 even if the ID already exists in v1, because uniqueness does not span across two indices. Therefore, if the business requires uniqueness across the entire migration lifecycle, enforce it at the source and pipeline.

### 9.3. Custom Routing Must Be Consistent

If documents are written with `routing=tenant_a`:

~~~http
PUT /products_ops_demo/_doc/P-900?routing=tenant_a
{
  "product_id": "P-900",
  "name": "Product of tenant A",
  "price_vnd": 350000,
  "status": "active"
}
~~~

Matching routing must be used for GET/update/delete by ID or subsequent writes on the same entity. The same `_id` with different routing may be processed on a different shard; thus **create-if-absent only has meaning within the scope of the routing/target actually used** and does not prove uniqueness by business key across all shards if the application uses routing inconsistently.

Do not arbitrarily add `routing` to requests for a system that previously wrote data under a different rule. When changing a routing key, design a reindex and verified read/write path transition.

### 9.4. Data Streams Favor Create-Only

Time-series or log data is typically managed with a **data stream**. When indexing a document into a data stream, the operation must use **`op_type=create`** semantics and the document generally requires `@timestamp` according to the matching template/data stream mapping.

Illustrative example once an `app-events` data stream is properly configured:

~~~http
POST /app-events/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "event_id": "evt-123",
  "message": "request completed"
}
~~~

The `POST` form without a specified ID generates a new ID and uses create semantics. When specifying an explicit ID, use the appropriate create operation:

~~~http
PUT /app-events/_create/evt-124
{
  "@timestamp": "2026-11-29T10:01:00Z",
  "event_id": "evt-124",
  "message": "request completed"
}
~~~

Do not use the default Index API to **overwrite an existing document via the data stream name**. Certain ID-based edits/deletes may need to target the exact backing index using supported APIs. A data stream is not simply a renamed regular index; managing backing indices, rollovers, and lifecycle policies should be studied separately.

### 9.5. Security and Data Sources

A successful write request depends on permissions on the index/alias/data stream and whether auto-creation is permitted when the target does not exist. **Create-only** privileges do not automatically grant overwrite permissions; appropriate privileges to index/update must be granted deliberately.

Do not place administrative Elasticsearch credentials directly in a frontend. Enforce tenant permissions, `product_id` and `status` constraints, and replacement authorization in a trusted backend. An alias filter is not a security boundary for all document APIs; proper data access control requires dedicated authorization policies.


## 10. REST API Lab: Same ID, Three Different Write Behaviors

This lab uses requests formatted for **Kibana Dev Tools Console**. The environment requires an account with permissions to create indices, create documents, overwrite, update, and search. If `products_ops_demo` or the alias `products_ops_write` already exists in your environment, pick different names; **do not delete indices containing real data** to run the exercises.

### Step 1 — Create an Index with an Explicit Mapping

~~~http
PUT /products_ops_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "price_vnd": { "type": "long" },
      "status": { "type": "keyword" },
      "source_version": { "type": "long" }
    }
  }
}
~~~

If the index already exists, the creation request returns an error instead of automatically deleting/recreating it. The purpose of `dynamic: strict` is to catch unexpected fields, **not** to force every document to contain all five fields.

### Step 2 — Index API Creates a New Document

~~~http
PUT /products_ops_demo/_doc/P-100?refresh=wait_for
{
  "product_id": "P-100",
  "name": "Coffee grinder",
  "price_vnd": 850000,
  "status": "active",
  "source_version": 1
}
~~~

Expected response includes:

~~~json
{
  "_index": "products_ops_demo",
  "_id": "P-100",
  "result": "created",
  "_version": 1
}
~~~

This is an **abbreviated illustrative response**. Actual Elasticsearch responses also return `_seq_no`, `_primary_term`, and `_shards`. When the creation request succeeds, the HTTP status is usually `201`.

Verify:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

Observe all five fields in `_source`.

### Step 3 — Resend the Index API with the Same ID but Missing JSON Fields

~~~http
PUT /products_ops_demo/_doc/P-100?refresh=wait_for
{
  "price_vnd": 790000
}
~~~

Expect `result: updated`, HTTP `200`, and after the write, `_source` **only contains**:

~~~json
{
  "price_vnd": 790000
}
~~~

Verify directly:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

This is the most important step in the lab: the Index API **does not merge JSON field by field**. Because `product_id`, `name`, `status`, and `source_version` were omitted in the second write, they no longer exist in the new source.

### Step 4 — Restore the Full Document

~~~http
PUT /products_ops_demo/_doc/P-100?refresh=wait_for
{
  "product_id": "P-100",
  "name": "Coffee grinder",
  "price_vnd": 790000,
  "status": "active",
  "source_version": 2
}
~~~

Read back and confirm all fields are present. In a real system, the backend should build a **complete, normalized, latest** copy from the authoritative source rather than arbitrarily sending an old document read earlier.

### Step 5 — Test the Create API on a Non-Existent ID

~~~http
PUT /products_ops_demo/_create/P-200?refresh=wait_for
{
  "product_id": "P-200",
  "name": "Roasted coffee beans",
  "price_vnd": 160000,
  "status": "active",
  "source_version": 1
}
~~~

Expect `result: created`; GET confirms the document exists.

### Step 6 — Resend the Create API with the Same ID

~~~http
PUT /products_ops_demo/_create/P-200
{
  "product_id": "P-200",
  "name": "Roasted coffee beans",
  "price_vnd": 130000,
  "status": "inactive",
  "source_version": 2
}
~~~

Expect **HTTP 409** and error type `version_conflict_engine_exception`. After the error:

~~~http
GET /products_ops_demo/_doc/P-200
~~~

The old content still retains `price_vnd=160000`, `status=active`, `source_version=1`. **Do not use the body of the failed request** to infer what value is stored in the index.

### Step 7 — Use `op_type=create` on the Index API

~~~http
PUT /products_ops_demo/_doc/P-201?op_type=create&refresh=wait_for
{
  "product_id": "P-201",
  "name": "Stainless steel phin",
  "price_vnd": 89000,
  "status": "active",
  "source_version": 1
}
~~~

The first request succeeds. Resending the **exact same** request with ID `P-201` returns **409**, just like the Create API in the previous step.

### Step 8 — Update API Edits One Field While Keeping Others

~~~http
POST /products_ops_demo/_update/P-200?refresh=wait_for
{
  "doc": {
    "price_vnd": 150000
  }
}
~~~

Read back:

~~~http
GET /products_ops_demo/_doc/P-200
~~~

Expect `price_vnd` to become `150000`, while `product_id`, `name`, `status`, and `source_version` remain intact. This is a different contract from the Index API in Step 3.

### Step 9 — Observe Optimistic Concurrency

1. Call `GET /products_ops_demo/_doc/P-200`.
2. Record the **`_seq_no` and `_primary_term` from the actual response**, for example `12` and `1` (values are illustrative only).
3. Before the conditional write, let another request modify the document:

~~~http
POST /products_ops_demo/_update/P-200?refresh=wait_for
{
  "doc": {
    "status": "inactive"
  }
}
~~~

4. Now attempt the Index API using the old tokens; **replace the numbers in the URL with the tokens captured in step 2**:

~~~http
PUT /products_ops_demo/_doc/P-200?if_seq_no=12&if_primary_term=1
{
  "product_id": "P-200",
  "name": "Roasted coffee beans",
  "price_vnd": 150000,
  "status": "active",
  "source_version": 3
}
~~~

Expect `409` if the document was indeed modified after the GET and the old tokens no longer match. Then read back to verify that `status=inactive` was not overwritten by the stale version.

If the request does not trigger the expected conflict, double-check the captured tokens, the order of operations, and whether the document actually changed before sending the conditional request.

### Step 10 — Auto-Generated IDs and Business Duplicate Risk

~~~http
POST /products_ops_demo/_doc?refresh=wait_for
{
  "product_id": "P-300",
  "name": "Insulated mug",
  "price_vnd": 230000,
  "status": "active",
  "source_version": 1
}
~~~

Record the returned `_id`. Run the exact same request again and record the second `_id`. Normally the two IDs differ, even though both have `product_id=P-300` in `_source`.

Query by keyword field:

~~~http
GET /products_ops_demo/_search
{
  "query": {
    "term": {
      "product_id": "P-300"
    }
  }
}
~~~

Expect to see **two separate documents**, because `_id` was generated independently. This is why data requiring business-level deduplication should use a deterministic ID or source-side protection.

### Step 11 — Comparing GET by ID with Search Visibility

~~~http
PUT /products_ops_demo/_create/P-400
{
  "product_id": "P-400",
  "name": "Coffee notebook",
  "price_vnd": 110000,
  "status": "active",
  "source_version": 1
}
~~~

Do not add `refresh` to the request above. Immediately call:

~~~http
GET /products_ops_demo/_doc/P-400
~~~

~~~http
GET /products_ops_demo/_search
{
  "query": {
    "term": {
      "product_id": "P-400"
    }
  }
}
~~~

GET by ID can see the change right away, whereas search depends on refresh; if the shard happens to have refreshed already, search can also see it immediately. This is **not a test guaranteeing search will always return empty**, but an observation of the difference in mechanisms.

You can trigger a manual refresh **in the lab** and check again:

~~~http
POST /products_ops_demo/_refresh
~~~

Do not put `_refresh` into every production application request.

### Step 12 — Verify Final Result

~~~http
GET /products_ops_demo/_count
~~~

The expected count (if you only ran the exact lab operations in a fresh index) is `6` documents: `P-100`, `P-200`, `P-201`, two auto-generated IDs with `product_id=P-300`, and `P-400`. Overwrites/updates **do not increase the live document count**, whereas the two auto-generated IDs **do**.

To inspect by ID:

~~~http
GET /products_ops_demo/_doc/P-100
~~~

~~~http
GET /products_ops_demo/_doc/P-200
~~~

~~~http
GET /products_ops_demo/_doc/P-201
~~~

Do not delete a shared index after the lab. If using a dedicated practice cluster and you have verified the exact data scope, you may clean up according to that environment's procedures.

## 11. Common Mistakes and How to Handle Them

### 11.1. Accidental Overwrite Losing Fields

**Symptom:** after a price update request, `_source` is missing `name` or `status`.

**Cause:** using the Index API while sending only part of the document.

**Fix:** use the Update API for partial updates, or assemble the fullest latest source copy according to the source version and issue an Index API call with concurrency control. Do not rely on a field "still being in the mapping" to assume it still exists in the document.

### 11.2. Retrying `409` Infinitely

**Symptom:** Create API calls with the same ID repeatedly return 409.

**Cause:** the contract is "create only if absent"; retrying cannot turn an existing document into a new one.

**Fix:** read the document by ID/routing, check the idempotency key, compare payload/source, and return an appropriate conflict. If the business logic truly requires an update, intentionally change the **operation** rather than bypassing the create-only check.

### 11.3. Retrying Auto-ID POST Creates Multiple Documents

**Symptom:** multiple hits share the same business ID but have different `_id` values.

**Cause:** each request without an `_id` causes Elasticsearch to generate a new ID.

**Fix:** use a deterministic key for deduplication or a reproducible event ID. For already duplicated data, follow an inspection and cleanup process based on the authoritative source; do not randomly delete by hit order.

### 11.4. `_id` Exists, Yet GET Returns Not Found

**Possible causes:** client called the wrong index/alias, wrong routing, document was already deleted, or reading from a different store.

**Fix:** check `_index` from the write response, alias write target, routing used during indexing, permissions, and change history. Do not rely solely on search to verify a custom-routed ID; provide the exact routing.

### 11.5. Write Succeeds, Yet Search Does Not See It

**Cause:** not refreshed yet.

**Fix:** wait for the appropriate refresh or use `refresh=wait_for` if the workflow requires searching immediately after writing. Do not force `refresh=true` in bulk without a valid justification and benchmarking.

### 11.6. Index Created Unintentionally

**Cause:** typo in the target name while auto-create index is enabled, or dynamic mapping created fields/types differently than intended.

**Fix:** proactively create indices/templates/mappings, use managed write aliases and consider `require_alias=true`, configure an appropriate auto-creation policy, and log the actual index from the response.

### 11.7. Mismatch Between Document ID and Business Field

**Symptom:** `_id=P-800` while `_source.product_id=P-801`.

**Cause:** Elasticsearch does not enforce equality between these two values.

**Fix:** have the backend/pipeline build the document from a single trusted source ID; validate URL ID and body before writing. Do not treat a `keyword` mapping as a unique constraint.

### 11.8. Duplicate Document IDs in Multi-Index Flows or Mismatched Routing

**Cause:** IDs are only independent per index, and inconsistent routing can break lookup/replacement expectations.

**Fix:** define stable index aliases and shard keys; during migration, verify uniqueness against the business source rather than relying solely on a Create API check at the current target.

### 11.9. Treating Concurrency Version Conflicts as Network Errors

**Symptom:** requests with `if_seq_no`/`if_primary_term` return 409.

**Cause:** another writer modified the document; not necessarily a cluster failure.

**Fix:** re-read and resolve the conflict per policy. Retries must be based on the **latest state**, rather than resending the stale version without resolving write logic.

### 11.10. Ignoring Per-Item Errors When Moving to Bulk API

When processing many documents, the Bulk API provides `index` and `create` actions with corresponding semantics. A bulk request can have an **overall successful HTTP request while individual items fail** (for instance, a `create` action with a duplicate ID returning 409).

When adapting the lab to `_bulk`, inspect `errors` and `items[*].status`/`items[*].error`, log failed IDs/actions, and retry conditionally. Do not treat a Bulk API HTTP 200 as proof that every document was created.

## 12. Designing APIs for Java/Spring Data Elasticsearch Applications

### 12.1. Separating Write Contracts at the Service Layer

A product API can split behaviors as follows:

| Business Need | Contract | Elasticsearch Operation |
|---|---|---|
| Create a product with a unique ID | Create only; duplicate ID is a conflict | Create API / `op_type=create` |
| Rebuild search document from authoritative source | Write latest complete state | Index API + version/ordering |
| Edit price from internal admin UI | Edit only authorized fields | Update API or update source of truth and emit event |
| Record immutable events | Create new, deduplicate by event ID | Create API with deterministic ID |
| Ingest logs without client-supplied IDs | Append document | `POST /_doc` auto ID |
| Batch synchronization | Write each document per policy | Bulk `index`/`create` and check item errors |

In the Java API Client, indexing, creating, and updating are distinct APIs (method names and option syntax depend on client version). With Spring Data Elasticsearch, verify the entity ID mapping, repository save semantics, and the actual REST operation emitted; **a method named `save` does not by itself guarantee create-only**. If business logic must strictly prevent overwrites, use the appropriate API/option and write tests for 409.

### 12.2. Do Not Let Clients Arbitrary Control `_id` and Write Privileges

The backend should obtain a trusted identity/tenant, verify create/edit permissions, construct a deterministic `_id`, and set the proper alias/routing. If the frontend can send the entire `_source` directly to Elasticsearch, a client could alter status, tenant, or data it does not own, regardless of whether `_create` or `_doc` is used.

Clearly distinguish:

- **Validation:** required fields, types, business ID, and edit permissions.
- **Concurrency:** source version or `if_seq_no`/`if_primary_term`.
- **Search consistency:** refresh/lag and read-back rules.
- **Durability:** authoritative source, event pipeline, snapshots/recovery.
- **Observability:** error logs by action/ID, conflict rates, lag, payload validation failures.

Calling an Elasticsearch API with valid syntax is necessary, but not sufficient to guarantee business correctness.

## 13. Practice Exercises with Answers

### Exercise 1 — What Remains After a Second Index?

Initially:

~~~json
{
  "name": "Espresso machine",
  "price_vnd": 1200000,
  "status": "active"
}
~~~

Send:

~~~http
PUT /products_ops_demo/_doc/X-1
{
  "price_vnd": 1100000
}
~~~

**Question:** Does `_source` still contain `name` and `status` after the request?

**Answer:** No; if the index operation succeeds, the source is replaced with the new body. To edit a single field, use the Update API with `doc` or construct a full new document.

### Exercise 2 — Create with Duplicate ID

`X-2` already exists. A client sends `PUT /products_ops_demo/_create/X-2` with different JSON.

**Question:** Does it overwrite? Which HTTP status should be checked?

**Answer:** It does not overwrite; typically HTTP 409. The application should handle the conflict per business rules rather than silently falling back to the Index API just to suppress the error.

### Exercise 3 — Retrying After Timeout

A client creates an order with `_id=ORDER-100` using the Create API, but hits a network timeout before receiving a response. It resends the exact same request and receives 409.

**Question:** Is it certain that the first request wrote the exact intended order?

**Answer:** Not from 409 alone. The ID might exist from the first request or from another source; perform a GET with the right routing, verify owner/payload/idempotency key, and reconcile against the authoritative source.

### Exercise 4 — Two Writers Editing the Same Document

A and B both read a document. B finishes writing an update, and A calls the Index API with its stale copy.

**Question:** What is the risk and how do you avoid it?

**Answer:** Lost update; use version/`if_seq_no` + `if_primary_term`, business merge rules, or ordered writes from the authoritative source. When tokens mismatch, handle 409 instead of retrying blindly.

### Exercise 5 — Auto-Generated IDs and Deduplication

Two `POST /products_ops_demo/_doc` calls with the same `product_id=SKU-123`.

**Question:** Did the second document overwrite the first?

**Answer:** Normally no. Elasticsearch generates a new ID per request; two documents can share the same business ID. To deduplicate, use a stable key or a deduplication mechanism at a trusted layer.

### Exercise 6 — Search and GET Differ Immediately After a Write

After a successful Index API call, GET by ID returns the document, while `_search` has no hit yet.

**Question:** Does this necessarily mean the write failed?

**Answer:** No. Search depends on refresh; use `refresh=wait_for` in workflows requiring immediate searchability, or wait for periodic refresh. Also check permissions, index/alias, and routing if the condition persists.

### Exercise 7 — Choosing an API by Scenario

Classify each need:

1. Create an event with a unique event ID; if it already exists, skip after verifying content.
2. A worker reads a complete snapshot from the database and needs to replace the latest search document.
3. Edit the `status` field of an existing document while keeping other fields.
4. Ingest append-only logs into a data stream.
5. Import a new order that must not overwrite when order IDs collide.

**Suggested answers:** (1) Create; (2) Index + version/ordering; (3) Update; (4) appropriate create operation on the data stream; (5) Create combined with uniqueness enforcement in the business source.

## 14. Quick Decision Checklist

Before sending a write request, answer:

| Question | Desired Condition |
|---|---|
| Who generates `_id`? | Auto-generated ID or deliberately chosen stable business key |
| What if the ID already exists? | Replace completely, reject, or update partially |
| Does the body have all fields? | Index API sends full source; Update API uses `doc` for partial updates |
| Are there multiple writers? | Concurrency control/version/ordering in place |
| Will there be retries? | Idempotency key, conflict handling, and result verification |
| What is the actual target index? | Correct alias/write index, not writing to an accidental auto-created index |
| Is custom routing used? | Consistent routing key for writes and ID-based operations |
| Is the mapping defined? | Valid types/fields, avoiding unintended schema creation |
| Is immediate search after write needed? | Appropriate refresh policy, avoiding forcing refresh too frequently |
| Using a data stream? | Create-only on the stream and valid `@timestamp` |
| Are write permissions proper? | Backend checks tenant, owner, and editable fields |
| What to do when an operation fails? | Decide based on HTTP status, error type, and response content; do not retry blindly |

## 15. Key Takeaways

- **Index API** with an ID and default `op_type=index` is a **create-or-replace** operation. If the document already exists, the new body replaces the **entire source**, not a JSON merge.
- **Create API** or `op_type=create` is **create-if-absent**. With an existing ID, the operation **does not overwrite** and returns **409 Conflict**.
- **Update API** with `doc`/script serves partial updates; it has different semantics and must also handle concurrency.
- **`POST /index/_doc`** without specifying an ID generates a new ID; retries can produce business-duplicate documents.
- **`if_seq_no`/`if_primary_term`** help prevent lost updates when multiple writers modify a document concurrently.
- **Refresh** controls when a write becomes visible to search; it is not synonymous with GET by ID or durability.
- **Routing, aliases, mappings, data streams, and authorization** alter write scope and preconditions, so they must be designed alongside the API contract.

When you clearly understand which operation **creates new**, which **replaces**, and which **partially updates**, you can build safer document write flows, handle retries properly, and avoid silent data loss in your search index.

## Official References

- [Elasticsearch — Create or update a document in an index (Index API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elasticsearch — Create a new document in an index (Create API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Elasticsearch — Update a document (Update API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Elasticsearch — Retrieve a document (Get API)](https://www.elastic.co/docs/api/elasticsearch/operation/operation-get)
- [Elasticsearch — Refresh parameter and near-real-time visibility](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elasticsearch — Bulk API: index/create actions](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Elasticsearch — Set up a data stream](https://www.elastic.co/docs/manage-data/data-store/data-streams/set-up-data-stream)
