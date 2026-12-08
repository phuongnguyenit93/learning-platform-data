# Partial Updates, doc_as_upsert, and Scripted Upsert

## 1. Why Are Multiple Ways to Update a Document Needed?

A retail application uses Elasticsearch to search orders by status, aggregate revenue, and display results via Java/Spring Boot. After an order is created, the system sequentially receives events:

- The customer changes the shipping city.
- The payment team updates the order status to `paid`.
- The event processor increments the synchronization counter.
- An event may arrive before the order document appears in Elasticsearch.
- Multiple consumers may attempt to update the same document nearly simultaneously.

If every single-field change forced the application to read the entire document, edit JSON, and write it back via `PUT /_doc/{id}`, the risk of overwriting another worker's data would rise. Elasticsearch provides the **Update API**, allowing you to send only the fields to change or a script that executes directly on the shard holding the document.

Three concepts to distinguish:

1. **Partial update (`doc`):** updates selected fields of an **existing document**.
2. **`doc_as_upsert`:** uses `doc` itself to **create the document if absent**, or partially update it if present.
3. **`scripted_upsert`:** executes the script **both when the document does not exist yet and when it already exists**, with the ability to distinguish creation vs. update branches.

This lesson belongs to the **Document Operations** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. Understanding the Update API helps you build indexing pipelines, support Query DSL and aggregations on fresh data, prevent duplicate-write errors during synchronization, and choose the right operations in the Java API Client or Spring Data Elasticsearch.

### What Will You Be Able to Do After This Lesson?

- Call `POST /<index>/_update/<id>` properly and understand the read–modify–reindex mechanism.
- Distinguish `doc`, `upsert`, `doc_as_upsert`, `script`, and `scripted_upsert` by scenario.
- Write Painless scripts to increment counters, modify lists, remove fields, and handle creation branches.
- Recognize `noop`, `404`, `409`, mapping/script errors, and near-real-time limits.
- Control concurrency via `retry_on_conflict` or `if_seq_no`/`if_primary_term` without mistaking them for an exactly-once guarantee.
- Practice with REST, Bulk Update, and Java/Spring Boot examples.

## 2. How Does the Update API Work?

### 2.1. Syntax

```http
POST /<index-or-write-alias>/_update/<document-id>
{
  "doc": {
    "status": "paid"
  }
}
```

In this example:

- `POST` is the HTTP method for the Update API.
- `<index-or-write-alias>` is an index or an alias routing to **one writable index**.
- `_update` is the document update endpoint.
- `<document-id>` is the `_id` metadata; not a field named `id` inside `_source`.
- `doc` is the object containing the partial data to merge into the existing `_source`.

Do not confuse `POST /index/_update/id` with `PUT /index/_doc/id`: they have different semantics.

### 2.2. A "Partial Update" Is Not an In-Place Edit in Lucene

Elasticsearch performs the following logical steps on the shard holding the document:

```text
                 Update request
                       |
                       v
             Locate shard by ID/routing
                       |
                       v
              Read existing _source
                       |
                 +-----+------+
                 |            |
               doc          script
                 |            |
               merge      run Painless
                 |            |
                 +-----+------+
                       |
                 Detect noop?
                       |
              Index new version
                       |
            Replication / response
                       |
              Refresh when appropriate
                       |
               Search sees data
```

**An update does not edit a few bytes of a Lucene document in place.** Fundamentally, Elasticsearch must index a new version of the document after merging or running the script. The API performs the read–modify–index cycle close to the data, saving a GET/PUT round trip from the application and reducing some collision windows, but it does not turn the operation into a system-wide transaction.

The Update API requires `_source` to be available in a supported configuration; if an index disables `_source` in an incompatible way, normal update operations will not work as expected.

### 2.3. Comparison Table with the Index API

| Requirement | Example | When Document Exists | When Document Does Not Exist |
|---|---|---|---|
| Index API with ID | `PUT /orders/_doc/1` | Replaces document content with new body | Creates document |
| Partial Update | `POST /orders/_update/1` + `doc` | Merges sent fields | Typically returns `404 document_missing_exception` |
| Update + `doc_as_upsert` | `doc` and `doc_as_upsert: true` | Merges `doc` | Creates from `doc` itself |
| Update + `doc` and `upsert` | Two separate objects | Merges `doc` | Creates from `upsert` |
| Update + script | `script` | Runs script on existing `_source` | Typically errors without a matching upsert |
| Update + `script` and `upsert` | Script and initial document | Runs script | Defaults to creating from `upsert`; does not run script on create branch |
| `scripted_upsert: true` | `script` + `upsert` | Runs script | **Also runs script** in creation context |

Note: sending both `doc` and `script` in the same request does not "apply both" — Elasticsearch **ignores `doc`** when a script is present.

## 3. Setting Up a Practice Index

The commands below are for Kibana Dev Tools or a REST client on a **test environment**. Create a new `orders-update-lab` index so existing data is unaffected.

### Step 1 — Create an Explicit Mapping

```http
PUT /orders-update-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "quantity": {
        "type": "integer"
      },
      "event_count": {
        "type": "integer"
      },
      "total_vnd": {
        "type": "long"
      },
      "tags": {
        "type": "keyword"
      },
      "shipping": {
        "type": "object",
        "properties": {
          "city": {
            "type": "keyword"
          },
          "priority": {
            "type": "boolean"
          }
        }
      },
      "updated_at": {
        "type": "date"
      }
    }
  }
}
```

In a single-node lab, setting replicas to 0 lets primary shards reach green status. Production must choose shards/replicas according to fault-tolerance requirements. `dynamic: strict` catches unknown fields, yet **does not require every declared field to appear in every document**.

### Step 2 — Create the Base Document

```http
PUT /orders-update-lab/_doc/order-1001?refresh=wait_for
{
  "order_id": "order-1001",
  "customer_id": "customer-42",
  "status": "new",
  "quantity": 2,
  "event_count": 0,
  "total_vnd": 1490000,
  "tags": ["online", "first-time"],
  "shipping": {
    "city": "Ha Noi",
    "priority": false
  },
  "updated_at": "2026-11-29T08:00:00Z"
}
```

`refresh=wait_for` waits until the operation becomes visible to search at the appropriate refresh cycle. The lab uses this for easy verification; during high-volume ingestion, avoid forcing every request to wait for refresh if business rules do not demand it.

Check the initial state:

```http
GET /orders-update-lab/_doc/order-1001
```

In the response, `_id` is `order-1001` and `_source` holds the business payload; metadata such as `_seq_no` and `_primary_term` are assigned by Elasticsearch and will be used in the concurrency control section.

## 4. Partial Update Using `doc`

### 4.1. Send Only Changed Fields

```http
POST /orders-update-lab/_update/order-1001?refresh=wait_for
{
  "doc": {
    "status": "paid",
    "updated_at": "2026-11-29T08:30:00Z"
  }
}
```

After this command, `status` changes to `paid` and `updated_at` is updated, while `quantity`, `total_vnd`, `tags`, and `shipping` keep their previous values. This is the core difference compared to sending a partial document through the Index API.

### 4.2. Objects Are Merged, Arrays Are Typically Replaced

Suppose `shipping` is currently:

```json
{
  "city": "Ha Noi",
  "priority": false
}
```

Send:

```http
POST /orders-update-lab/_update/order-1001?refresh=wait_for
{
  "doc": {
    "shipping": {
      "city": "Da Nang"
    },
    "tags": ["priority"]
  }
}
```

Logical result of the affected fields:

```json
{
  "shipping": {
    "city": "Da Nang",
    "priority": false
  },
  "tags": ["priority"]
}
```

In a partial update, regular objects are recursively merged by key; however, **arrays are not merged element-by-element** like a relational structure — the `tags` array in this example is replaced. Do not assume sending `["priority"]` will automatically append to the old array while keeping `online` and `first-time`.

For arrays of objects or `nested` fields, design explicitly whether the operation **replaces the entire array** or **modifies a single element**. Conditional addition/removal of elements is usually better handled with a tested script.

### 4.3. Update Is Not HTTP PATCH

Elasticsearch uses `POST /_update`, not an HTTP `PATCH` endpoint following JSON Patch RFC 6902 or JSON Merge Patch RFC 7396. Do not send `add`/`replace`/`remove` operations in JSON Patch syntax expecting the Update API to interpret them.

`doc` is a **partial source document** that Elasticsearch merges using Update API semantics. If you need to delete a key from the document, use a script as shown in section 8; assigning `null` is not necessarily equivalent to removing the key from `_source`.

### 4.4. When the Document Does Not Exist Yet

```http
POST /orders-update-lab/_update/order-does-not-exist
{
  "doc": {
    "status": "paid"
  }
}
```

Without a target document or an upsert, Elasticsearch typically returns HTTP `404` with an error like `document_missing_exception`. This is useful behavior when business logic forbids an "order paid" event from creating an invalid order.

## 5. Detecting Unchanged Operations: `noop`

The Update API with `doc` typically enables `detect_noop` by default. If the sent patch makes no change to the stored data, Elasticsearch can skip re-indexing the document and return `result: "noop"`.

Once `status` is already `paid`, try:

```http
POST /orders-update-lab/_update/order-1001
{
  "doc": {
    "status": "paid"
  }
}
```

Illustrative response:

```json
{
  "_index": "orders-update-lab",
  "_id": "order-1001",
  "result": "noop"
}
```

This is an **abbreviated response**: the actual API also includes version metadata, sequence number, primary term, and shard info. Do not predict those numbers without running the request.

You can disable no-op detection:

```http
POST /orders-update-lab/_update/order-1001
{
  "doc": {
    "status": "paid"
  },
  "detect_noop": false
}
```

Normally you should keep `detect_noop: true` to avoid unnecessary re-indexing. When using scripts, do not assume every assignment of the same value exhibits the exact same no-op behavior as partial `doc`; if you want to skip an update, design explicit script logic per your API/version context.

**No-op is not proof of end-to-end idempotency.** If a request already caused side effects in another system, or a counter-increment event is delivered twice, the business outcome can still be duplicated.

## 6. Upsert: Update If Present, Create If Absent

*Upsert* combines *update* and *insert*. There are two common ways with `doc`:

1. Use `doc` and `upsert` as **two separate objects**.
2. Use `doc_as_upsert: true` to use `doc` itself as the initial data.

### 6.1. `doc` + `upsert`: Different Payloads for Each Branch

Example:

```http
POST /orders-update-lab/_update/order-1003?refresh=wait_for
{
  "doc": {
    "status": "paid",
    "updated_at": "2026-11-29T09:00:00Z"
  },
  "upsert": {
    "order_id": "order-1003",
    "customer_id": "customer-42",
    "status": "new",
    "quantity": 1,
    "event_count": 0,
    "total_vnd": 250000,
    "tags": ["recovered"],
    "updated_at": "2026-11-29T09:00:00Z"
  }
}
```

- **If `order-1003` already exists:** Elasticsearch merges `doc`, so `status` changes to `paid`.
- **If `order-1003` does not exist yet:** Elasticsearch creates it from `upsert`; in this example the initial status is `new`, **not `paid`**.

This is easy to misunderstand. The first call may return `created`, while subsequent calls update the document via the update branch. When using a single command for creation and updates, any difference between the two branches must reflect a genuine business requirement.

### 6.2. When Is a Separate `upsert` Needed?

- When a new document must contain all initialization fields, whereas patching an existing document only includes a few fields.
- When the default value upon creation differs from the value to update if the document already exists.
- When an event arrives before the record and the application **allows** creating a placeholder with a distinct initial state.

If mandatory data needed for a valid document is missing, it is better to return an error or hold the event in a queue/retry sync rather than creating an incomplete placeholder.

## 7. `doc_as_upsert`: Using the Same `doc` for Both Branches

### 7.1. Example

```http
POST /orders-update-lab/_update/order-1002?refresh=wait_for
{
  "doc": {
    "order_id": "order-1002",
    "customer_id": "customer-88",
    "status": "new",
    "quantity": 1,
    "event_count": 0,
    "total_vnd": 790000,
    "tags": ["online"],
    "updated_at": "2026-11-29T09:10:00Z"
  },
  "doc_as_upsert": true
}
```

If document `order-1002` does not exist, Elasticsearch creates it using the full `doc`. If it already exists, Elasticsearch merges the fields in `doc` into the existing document.

Conceptually, the request is close to:

```json
{
  "doc": {
    "status": "new"
  },
  "upsert": {
    "status": "new"
  }
}
```

The JSON snippet above **only illustrates both branches receiving values from `doc`**; it is not field-for-field equivalent to the full `order-1002` request above.

### 7.2. Why Is It Simple Yet Not Always Safe?

Suppose a consumer resends this request after the order has moved to `paid`. If `doc` still contains `"status": "new"`, the duplicate operation can **overwrite the newer status with the older status**. `doc_as_upsert` does not automatically detect late events, compare business versions, or guarantee update ordering.

In event-driven systems:

- Generate a deterministic `_id` to avoid creating multiple documents for the same entity.
- Ensure `doc` truly represents the current state, or verify the source version.
- If events can arrive out of order, use anti-stale-update protection such as source versioning, optimistic concurrency, or a script checking `event_version`.
- Do not mechanically apply `doc_as_upsert` to every event.

### 7.3. Important Limitation: Ingest Pipelines

The Update API documentation explicitly states: **using ingest pipelines with `doc_as_upsert` is not supported**. If the application relies on an ingest pipeline to normalize, add fields, or enrich new documents, design a separate create/index path accordingly, or choose an upsert approach supported by your deployed version after testing.

Do not assume that setting `default_pipeline` on an index causes `doc_as_upsert` to automatically pass through the pipeline like a regular Index API call. Flag this item on your pre-production checklist.

## 8. Scripted Updates with Painless

`script` is the right choice when the new change depends on the **existing values** of the document rather than simple field assignments.

### 8.1. Incrementing a Counter on the Shard Side

```http
POST /orders-update-lab/_update/order-1001?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
```

Inside the script:

- `ctx` is the context provided when Elasticsearch executes the Update API.
- `ctx._source` is the map of fields for the document being modified.
- `params.increment` receives a parameter from the request instead of interpolating values directly into the source string.
- The script runs within the scope of updating **a single document** on the corresponding shard.

If `event_count` does not exist yet or has an incompatible type, addition can fail. In real data, initialize the field explicitly on creation or guard with null checks.

Safer example when the field might be missing:

```http
POST /orders-update-lab/_update/order-1001
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.event_count == null) { ctx._source.event_count = 0; } ctx._source.event_count += params.increment;",
    "params": {
      "increment": 2
    }
  }
}
```

Avoid accepting arbitrary Painless code from clients. Services should own the script source or use controlled stored scripts, allowing callers to pass only validated parameters.

### 8.2. Adding an Element to an Array Without Duplicates

Suppose `tags` is a keyword array. To append a tag only once:

```http
POST /orders-update-lab/_update/order-1001
{
  "script": {
    "lang": "painless",
    "source": "if (ctx._source.tags == null) { ctx._source.tags = new ArrayList(); } if (!ctx._source.tags.contains(params.tag)) { ctx._source.tags.add(params.tag); }",
    "params": {
      "tag": "audit-checked"
    }
  }
}
```

Checking `contains` helps avoid duplicate tags, though for very large arrays this still scans the list. If data requires a large-scale unique set or key-based lookup, consider a different document model instead of an unbounded array.

### 8.3. Removing a Field from `_source`

```http
POST /orders-update-lab/_update/order-1001
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.shipping.remove('priority')"
  }
}
```

This script removes the `priority` key inside the `shipping` object of the document, if that object exists. The mapping for `shipping.priority` is **not removed** from the index just because one document no longer has that field. If `shipping` might be null/absent, production scripts should check before calling `remove`.

The Painless Update Context also lets you control the operation—such as skipping or deleting the document—via `ctx.op` where appropriate. This is a powerful capability: use it only with tested conditions, least-privilege access, and clear handling of business consequences.

### 8.4. `doc` and `script` Are Not Executed Sequentially

Avoid sending requests like:

```http
POST /orders-update-lab/_update/order-1001
{
  "doc": {
    "status": "shipped"
  },
  "script": {
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
```

When `script` is present, **`doc` is ignored**. If you want to both change `status` and increment the counter, perform both updates inside the same script, or split them into intentionally coordinated operations.

## 9. Regular Script + `upsert`: Script Does Not Run on Create

Suppose you want to increment a counter if the document exists, or initialize it if absent:

```http
POST /orders-update-lab/_update/order-2000?refresh=wait_for
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 3
    }
  },
  "upsert": {
    "order_id": "order-2000",
    "status": "new",
    "event_count": 0
  }
}
```

In this request:

- **Does not exist:** uses `upsert` and creates the document with `event_count: 0`; the script **does not run** under default behavior.
- **Already exists:** runs the script and increments `event_count` by 3.

This is a common source of bugs: developers think `upsert` only provides the starting document while the script always increments the counter, so they expect the new document to have `event_count: 3`. In reality, the default create branch behaves differently.

If the business rule requires **the initial creation to also add the first event's increment**, use `scripted_upsert: true`.

## 10. Scripted Upsert: Script Runs Even When Document Does Not Exist

### 10.1. Structure

```http
POST /<index>/_update/<id>
{
  "scripted_upsert": true,
  "script": {
    "lang": "painless",
    "source": "..."
  },
  "upsert": {}
}
```

`scripted_upsert` only applies when paired with a **script**. `upsert` provides the initial source when no document exists; it can be an empty object so the script populates all fields. In this context, the script can detect creation via `ctx.op == 'create'`.

### 10.2. Complete Example: Recording the First Event and Subsequent Events

```http
POST /orders-update-lab/_update/order-2001?refresh=wait_for
{
  "scripted_upsert": true,
  "script": {
    "lang": "painless",
    "source": """
      if (ctx.op == 'create') {
        ctx._source.order_id = params.order_id;
        ctx._source.status = 'new';
        ctx._source.event_count = params.increment;
      } else {
        ctx._source.event_count += params.increment;
      }
    """,
    "params": {
      "order_id": "order-2001",
      "increment": 3
    }
  },
  "upsert": {}
}
```

In Kibana Dev Tools, triple-quoted multiline strings like above are supported in console examples. When making raw HTTP JSON calls via Java/curl, **you must send valid JSON**, meaning escaped newlines or a single-line source; do not treat `"""` as standard JSON syntax.

On the first call, `order-2001` does not exist yet so `ctx.op == 'create'`. The script sets `event_count: 3` upon creation. On a second call with the same request, the document already exists and the script runs the `else` branch, increasing the total to 6.

```http
GET /orders-update-lab/_doc/order-2001
```

Expected after two successful calls:

```json
{
  "order_id": "order-2001",
  "status": "new",
  "event_count": 6
}
```

The JSON above shows an illustrative `_source`, not the full REST response.

**Important warning:** this is cumulative logic, so sending the same event a third time will keep incrementing it to 9. `scripted_upsert` does not automatically provide idempotency or exactly-once semantics for events.

### 10.3. Comparing the Branches in a Table

| Request | If Document Missing | If Document Has `event_count = 5` |
|---|---|---|
| `doc: {event_count: 3}` | Missing document error | Sets counter = 3 |
| `doc` + `doc_as_upsert: true` | Creates with counter = 3 | Sets counter = 3 |
| `script` add 3 + `upsert: {event_count: 0}` | Creates with counter = 0; script does not run | Script increases to 8 |
| `scripted_upsert: true` + script create 3/add 3 + `upsert: {}` | Creates with counter = 3 | Script increases to 8 |

Keep this distinction in mind when designing an event-synchronization consumer.

## 11. Handling Concurrent Writes: Optimistic Concurrency

### 11.1. Why Do Version Conflicts Occur?

Suppose two workers read the same document with `event_count = 5`:

```text
Time            Worker A                   Worker B
------------------------------------------------------------
T0              read counter=5            read counter=5
T1              wants +1                   wants +1
T2              writes new version         detects stale version
T3              succeeds                   409 or retry
```

The Update API avoids a client-side GET/PUT round trip, yet it can still encounter version contention when multiple operations update the same document.

### 11.2. `retry_on_conflict`

Example:

```http
POST /orders-update-lab/_update/order-1001?retry_on_conflict=3
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.event_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
```

`retry_on_conflict=3` lets Elasticsearch retry upon a version conflict, up to the specified limit. This works well for certain independent incremental updates, but:

- It does not guarantee every request ultimately succeeds; it can still return `409` after retries are exhausted.
- It does not stop **an HTTP client from resending the same business event** when a response is lost.
- It may be unsuitable for business rules requiring state validation or source version ordering.

### 11.3. `if_seq_no` and `if_primary_term`

Elasticsearch returns `_seq_no` and `_primary_term` in document metadata. Clients can use them to allow updates only when the document **has not been modified** since it was read.

```http
GET /orders-update-lab/_doc/order-1001
```

Suppose the actual response has `_seq_no = 12` and `_primary_term = 1`. The client can send:

```http
POST /orders-update-lab/_update/order-1001?if_seq_no=12&if_primary_term=1
{
  "doc": {
    "status": "shipped"
  }
}
```

**The numbers `12` and `1` are illustrative placeholders**, not fixed lab values. You must retrieve both from the metadata of the exact document/version you intend to update.

If another writer modified the document beforehand, Elasticsearch rejects the write instead of blindly overwriting. This is optimistic concurrency control (OCC). The application must decide whether to re-read, merge per business rules, report the conflict to the user, or route the event elsewhere; do not retry indefinitely.

### 11.4. OCC Differs from Idempotency

| Property | Question It Solves |
|---|---|
| OCC (`if_seq_no`/`if_primary_term`) | Has the document changed since the version I knew? |
| `retry_on_conflict` | Can an update be retried when internal contention occurs? |
| Stable `_id` | Do multiple creates/indexes of the same entity target one document? |
| Idempotency key or event ID | Has this exact **business event** already been applied? |
| Source sequence/version | Is this event newer or older than the current source state? |

For a counter, a `+1` script is **accurate per successful execution**, but that does not mean the event is applied exactly once across the pipeline. If event-level exactly-once processing is required, track applied event IDs/sequences or use a transactional outbox and deduplication at the appropriate layer.

## 12. Bulk Update for Multiple Documents

When syncing many documents, consider `_bulk` instead of sending individual HTTP requests. Bulk supports the `update` action with `doc`, `doc_as_upsert`, and scripts.

Example:

```http
POST /orders-update-lab/_bulk?refresh=wait_for
{"update":{"_id":"order-1001","retry_on_conflict":2}}
{"doc":{"status":"packed"}}
{"update":{"_id":"order-1005"}}
{"doc":{"order_id":"order-1005","status":"new","event_count":0},"doc_as_upsert":true}
{"update":{"_id":"order-2001"}}
{"script":{"source":"ctx._source.event_count += params.delta","params":{"delta":1}}}
```

Bulk bodies use **NDJSON**:

- Each action's metadata sits on one line.
- An `update` action has an additional body line containing `doc`/`script` and options.
- The last line of the request must end with a newline per format requirements.
- The HTTP client's `Content-Type` should be `application/x-ndjson`.

Each item can succeed or fail independently. **Bulk is not an all-or-nothing transaction.** Inspect the `errors` flag and each `items[].update.status/error`, not just the HTTP status of the whole batch.

For `409` in Bulk, retry strategies must consider the idempotency of each action. With a counter-increment script, retrying *an item that succeeded whose response was lost* can increment it a second time.

## 13. Routing, Aliases, Refresh, and Operational Limits

### 13.1. Custom Routing Must Be Consistent

If a document was originally written with `routing=tenant-a`, ID-based Update API calls must pass the same routing:

```http
POST /orders-update-lab/_update/order-1001?routing=tenant-a
{
  "doc": {
    "status": "paid"
  }
}
```

This is a **syntax example** and should not be run directly against the current lab because `order-1001` was created **without custom routing**. Sending different routing can hit the wrong shard, causing the document not to be found or unexpected behavior. In multi-tenant models, routing is a shard-selection mechanism, **not** an authentication or authorization mechanism.

### 13.2. Aliases for Writing

In production, applications should prefer a logical alias pointing to the active write index. When an alias points to multiple indices, a proper write index must be designated. For systems requiring clients to **write only through an alias**, `require_alias=true` can reject requests targeting a concrete index directly.

```http
POST /orders-write/_update/order-1001?require_alias=true
{
  "doc": {
    "status": "paid"
  }
}
```

This command assumes alias `orders-write` **is already configured**; it is not pre-created in the lab. Switching an alias target does not automatically sync data during reindexing/migration.

### 13.3. Refresh Is Not Durability or a Transaction

The Update API accepts the `refresh` parameter:

| Value | Meaning |
|---|---|
| `false` | Requests no special refresh; relies on the index's refresh schedule. |
| `wait_for` | Waits for an appropriate refresh so search can see the update when the request completes. |
| `true` | Immediately refreshes affected shards; can increase cost if used continuously. |

`GET /index/_doc/id` can reflect new data before `_search` sees it. Seeing `created`/`updated` in the response does not mean every search query across all connected systems immediately sees the change.

### 13.4. Permission Requirements and Data Controls

The Update API requires appropriate write permissions on the index/alias. However, Elasticsearch privileges do not validate business state rules such as:

- Is the user allowed to transition an order from `cancelled` back to `paid`?
- Is Tenant A allowed to edit an ID belonging to Tenant B?
- Is a consumer allowed to set `total_vnd` to a negative value?
- Is a stale event allowed to overwrite a newer status?

These rules must be enforced in the service or controlled scripts, combining authorization with least-privilege Elasticsearch permissions. Never let end users submit arbitrary Painless source to the cluster.

## 14. Integration in the Java API Client

Java applications should use typed APIs instead of manually concatenating HTTP URLs and JSON. The example below illustrates partial updates and `doc_as_upsert` using the Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import java.io.IOException;
import java.util.Map;

public class OrderSearchIndexWriter {
    private final ElasticsearchClient client;
    private static final String INDEX = "orders-update-lab";

    public OrderSearchIndexWriter(ElasticsearchClient client) {
        this.client = client;
    }

    public void markPaid(String orderId) throws IOException {
        Map<String, Object> patch = Map.of("status", "paid");
        UpdateResponse<Map> result = client.update(u -> u
                .index(INDEX)
                .id(orderId)
                .doc(patch)
                .refresh(Refresh.WaitFor),
            Map.class);
        System.out.println(result.result());
    }

    public void createOrMerge(String orderId) throws IOException {
        Map<String, Object> doc = Map.of(
            "order_id", orderId,
            "status", "new",
            "event_count", 0
        );
        client.update(u -> u
                .index(INDEX)
                .id(orderId)
                .doc(doc)
                .docAsUpsert(true),
            Map.class);
    }
}
```

The example uses `Map` to simplify the partial source; in production code, use schema-defined DTOs and validate state, source version, and required fields. Do not let `createOrMerge` from an old event overwrite a paid order back to `new`.

To run a scripted upsert with the Java API Client, build a `Script` with `source` and `params` and set `scriptedUpsert(true)` alongside `upsert` according to your client version's API. For complex logic, keep scripts or request builders inside a service covered by unit/integration tests; never construct script strings from user input.

### With Spring Data Elasticsearch

Spring Data Elasticsearch offers repositories and `ElasticsearchOperations` for reading and writing. If business logic only updates a few fields by ID, ensure the API performs a **partial update**, rather than accidentally calling `save(entity)` with a sparsely populated entity and overwriting the entire source.

A sound design approach:

1. The API service verifies the caller, tenant, and valid state transitions.
2. The repository fetches source data when needed by business logic, or receives versioned events.
3. The writer issues Update API calls via the Elasticsearch Java API Client, or the corresponding update API of your Spring Data version.
4. Handle `404`, `409`, `noop`, and update results.
5. Log/metric retries, stale events, and synchronization lag.

No JPA `@Transactional` annotation turns updating a relational database and Elasticsearch into **a distributed transaction**. If Elasticsearch serves as a search projection from a database, consider a transactional outbox, event versioning, and reconciliation mechanisms to maintain eventual consistency.

## 15. When Should You Choose Which Approach?

| Scenario | Preferred Choice | Reason |
|---|---|---|
| Change status on a document guaranteed to exist | `doc` | Simple; missing document errors instead of silently creating |
| Create or update with the **same data** | `doc_as_upsert` | Concise, though watch out for incomplete payloads and stale events |
| Create and update branches need **different values** | `doc` + `upsert` | Clearly expresses two distinct payloads |
| Increment counters, append tags, compute from current value | `script` | Expresses in-shard read–modify–write |
| Script must handle the **initial creation** as well | `scripted_upsert` | Supports `ctx.op == 'create'` and update branches |
| Replace entire document from authoritative source record | Index API `PUT /_doc/id` | Explicitly replaces source rather than merging |
| Update thousands of documents by ID | Bulk Update | Reduces HTTP overhead; still must handle per-item errors |
| Modify documents matching a query condition | `_update_by_query` | Not a substitute for ID-based updates; has distinct conflict and load mechanics |

Before choosing, ask: **Is the document guaranteed to exist? Is creating a placeholder valid? Is the update setting a value or applying a relative change? Can events arrive duplicated or late? Are ingest pipelines or routing involved?**

## 16. Common Errors and Diagnostics

| Symptom | Common Cause | Resolution |
|---|---|---|
| `404 document_missing_exception` | Sent only `doc` or `script` when document does not exist | Check ID/routing; enable upsert only when business rules allow creation |
| `409 version_conflict_engine_exception` | Concurrent writers or stale OCC tokens | Re-read and reconcile business logic; bounded retry if appropriate |
| Script `NullPointerException` or type error | Missing field, null, or mismatched type | Initialize fields, validate mapping, add null guards |
| Patch did not change state | `script` present so `doc` was ignored | Move all changes into the script or separate operations |
| Counter doubled after retry | Client/event processed twice, non-idempotent increment script | Use event IDs/versions and deduplicate at the proper layer |
| `doc_as_upsert` skipped ingest pipeline | Documented API limitation | Separate create/index path and test alternative ingest workflows |
| Unmapped field rejected | `dynamic: strict` or invalid field type | Fix payload or intentionally update mapping |
| Update succeeded but search doesn't see it | Not refreshed yet, or different index/alias | Check `GET`, `_search`, refresh policy, and alias |
| GET by ID misses while search finds it | Inconsistent custom routing | Pass the exact routing used at write time |
| `doc_as_upsert:true` overwrote newer document | Late-arriving event overwrote newer values | Guard with source version/OCC/script conditions |
| Updates are very slow on large documents | Every update must reprocess/reindex the document | Review source size, update frequency, and data modeling |

### Implementation Checklist

1. Clearly distinguish **Index API** vs. **Update API** for each data flow.
2. Updatable fields are allowlisted and validated.
3. Missing-document policy is explicit: error, create default, create from `doc`, or run script.
4. Handle late events, HTTP retries, and duplicates; do not rely on `_id` or `retry_on_conflict` for exactly-once guarantees.
5. Painless scripts use `params`, are version-controlled, and include null/type checks.
6. Index mappings, `_source`, aliases, and routing align with the operation.
7. `doc_as_upsert` does not depend on unsupported ingest pipelines.
8. Log `result`, distinguish `created`/`updated`/`noop`; monitor `404`/`409` and Bulk item failures.
9. Evaluate performance for large documents and high update rates.
10. Elasticsearch permissions are scoped appropriately; clients cannot execute arbitrary scripts or access out-of-scope indices.

## 17. Practice Exercises

### Exercise 1 — Predict `_source`

Initial document:

```json
{
  "status": "new",
  "tags": ["web", "campaign"],
  "shipping": {
    "city": "Ha Noi",
    "priority": false
  }
}
```

Run `doc` containing only `status:"paid"`, `tags:["vip"]`, and `shipping:{"city":"Da Nang"}`. Predict which fields are preserved, which are replaced, and why arrays behave differently from objects.

### Exercise 2 — Choosing an Upsert Mechanism

An `order_paid` event arrives before `order_created`:

1. If you send `doc: {"status":"paid"}`, what happens?
2. If you use `doc_as_upsert:true`, does the new document have enough business fields?
3. If you use `doc` + `upsert` with `status=new` in the create branch, does the first request actually record the paid event?
4. How should you hold the event, reload source state, or design a versioned scripted upsert to preserve business correctness?

### Exercise 3 — Counters and Deduplication

You send the same scripted upsert twice with `increment=3`. Why can the total become 6? Propose a way to attach an event ID/source sequence to detect already-applied events without storing an endlessly growing array of event IDs inside the document.

### Exercise 4 — Contention Between Two Writers

Two workers concurrently update `status` from `paid` to two different states. Compare the outcome of using `retry_on_conflict` vs. using `if_seq_no`/`if_primary_term` with a business state machine.

### Self-Check Questions

1. Why does a partial update still lead to reindexing the document in Lucene?
2. How does `doc_as_upsert` differ from `doc` + `upsert`?
3. Why does `scripted_upsert:true` need to check `ctx.op == 'create'`?
4. Why does sending both `doc` and `script` apply only one branch?
5. Does `detect_noop` guarantee an event is processed only once?
6. When should you use `retry_on_conflict` vs. OCC with `_seq_no`/`_primary_term`?
7. Why is updating an array not like adding a single element to a collection?
8. Why is `refresh=wait_for` not a transaction or commit on the source database?
9. Why must you inspect every item response in Bulk Update even if the HTTP status is successful?
10. What must you check before enabling `doc_as_upsert` in a system that uses ingest pipelines?

## 18. Official References

- [Update a document — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/update-document): partial update, `doc_as_upsert`, scripted upsert, `noop`, and script examples.
- [Update API — Elasticsearch REST API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update): `retry_on_conflict`, `if_seq_no`/`if_primary_term`, `refresh`, `routing`, and ingest pipeline limits.
- [Painless update context](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-update-context): `ctx` variables and document update operations.
- [Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk): Bulk Update, NDJSON, and per-item results.
- [Update by query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query): updating documents matching a query, distinct from ID-based updates.
- [Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): protecting updates with sequence numbers and primary terms.

**Remember:** `doc` is for partially editing an existing document; `doc_as_upsert` uses the same payload to create or merge; `scripted_upsert` runs Painless logic in **both the create and update branches**. Choose based on business semantics rather than shorter syntax. Whichever method you use, Elasticsearch still indexes a new document version; eventual consistency, event ordering, retries, authorization, and transactional boundaries with the source database remain the responsibility of the application design.
