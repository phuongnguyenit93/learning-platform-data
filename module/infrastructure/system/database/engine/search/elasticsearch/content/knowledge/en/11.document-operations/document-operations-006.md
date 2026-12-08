# `_seq_no`, `_primary_term`, and Optimistic Concurrency Control in Elasticsearch

When multiple users or processes concurrently edit the same document, a late request can accidentally overwrite the result of an earlier one. Because Elasticsearch is a distributed system, replication between primary shards and replicas, failovers, queue processing, and retries make client-side wall-clock order insufficient to tell which version is newest. The two metadata fields **`_seq_no`** and **`_primary_term`** let an application verify that a document **has not been modified by anyone else since it was read** before writing an update.

This lesson belongs to the **Document Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It is essential when indexing and modifying documents in Java/Spring Boot, and connects to mappings, Query DSL, refresh, shard replication, performance, security, backups, and consistent search design.

After this lesson, you will be able to:

1. Explain lost updates, optimistic concurrency control (OCC), `_seq_no`, and `_primary_term`.
2. Use the Get API and Search API to fetch **version tokens**, then send Index/Update/Delete requests with `if_seq_no` and `if_primary_term`.
3. Reproduce an HTTP **409** conflict in practice and distinguish conflict errors from mapping, auth, or shard-unavailable errors.
4. Choose a conflict resolution policy: inform the user, re-read/merge, bounded retry, script-based update, or idempotency design.
5. Understand how Update API's `retry_on_conflict` differs from client retries, external versioning, and `_update_by_query`/`_bulk` operations.
6. Apply OCC in Java/Spring Data Elasticsearch applications without mistaking it for multi-document transactions.

> **Version scope:** Examples use standard REST APIs in Elasticsearch 8.19/9.x and assume the index supports sequence numbers. Starting in Elasticsearch 9.4+ and certain Serverless deployments, an experimental `index.disable_sequence_numbers` setting exists; if enabled, OCC operations via `if_seq_no`/`if_primary_term` are unavailable. Always verify the configuration and documentation of your cluster.

## 1. Real-World Problem: Lost Update

Suppose an index holds a course profile:

```json
{
  "course_id": "java-core",
  "title": "Java Core",
  "description": "Foundational Java programming",
  "status": "DRAFT",
  "editor": "system"
}
```

Two users open the editing UI at the same time:

```text
Time           User A                              User B
-----------    ---------------------------------   ----------------------------------
t0             GET course                          GET course
               title="Java Core"                   title="Java Core"
               status="DRAFT"                      status="DRAFT"

t1             Changes title to "Java Foundations"

t2                                                 Changes status to "PUBLISHED"

t3             Writes full document                (has not written yet)

t4                                                 Writes full document from old copy

Final state without control:
title="Java Core"   <-- User A's change was overwritten!
status="PUBLISHED"
```

This is a **lost update**: both clients acted validly on the data they saw, but B's request was built from a stale copy and replaced the entire document right after A updated it.

Some systems intentionally use **last write wins**, such as telemetry statuses where only the latest value matters. However, for lesson content, inventory counts, access permissions, or workflow states, losing an update is a serious business bug.

### 1.1. Three Different Approaches

| Strategy | How It Works | When Appropriate | Risk |
|---|---|---|---|
| **Last write wins** | Latest write is accepted without checking the read snapshot | Data that can be safely overwritten without merging | Lost update |
| **Optimistic concurrency control (OCC)** | Read tokens; write only if document has not changed | Multiple users/processes edit the same document and conflicts are relatively infrequent | Must handle HTTP 409 and business resolution |
| **Server-side scripted updates** | Execute transformation on current values inside Update API | Incrementing counters, appending elements, or deterministic single-field rules | Retries/idempotency and invariants still require design |

OCC does not lock the document while a user keeps a form open. It works via **compare-and-set**: at commit time, the server compares the client-supplied tokens against the current version; on mismatch, it rejects rather than silently overwriting.

## 2. Meaning of `_seq_no` and `_primary_term`

### 2.1. `_seq_no`: Operation Sequence on the Primary Shard

Each document write handled by a primary shard is assigned a **sequence number**. Sequence numbers increase in operation order on the shard so Elasticsearch knows which update is newer and prevents an older operation from overwriting a newer one if replicated changes arrive out of order.

Points to remember:

- `_seq_no` is a **shard-scoped operation sequence number**, **not** a per-document edit counter.
- Two consecutive edits to the same document can receive sequence numbers far apart because the shard also processes operations for other documents.
- `_seq_no` should not be used as a business ID, cluster-wide timestamp order, or a contiguous per-document counter.
- It appears in Index/Get/Update/Delete responses and, when requested, in individual search hits.

### 2.2. `_primary_term`: Leadership Generation of the Primary Shard

`_primary_term` is an integer representing the **primary shard generation**. When Elasticsearch elects/promotes a new primary after a failure or role change, the shard's primary term increments. This distinguishes operations belonging to an older primary generation from the new generation.

Points to remember:

- Not every document edit increments `_primary_term`.
- Many documents on the same shard share the same primary term while having different sequence numbers.
- After failover, the new primary term serves as a critical guard when late operations from a former primary appear.
- `_primary_term` is not the replica count, not `_version`, and not "the Nth edit of this document".

### 2.3. Why Must Both Be Used Together?

The **(`_seq_no`, `_primary_term`) pair** is used by Elasticsearch to identify the exact modification state a client read and enforce **write only if unchanged**.

```text
                      CLIENT A
                        |
     GET /courses/_doc/java-core
                        |
              Receive _source + tokens
               (_seq_no = S,
                _primary_term = T)
                        |
         Edit and send PUT/POST/DELETE
      if_seq_no=S & if_primary_term=T
                        |
                        v
                   PRIMARY SHARD
                        |
              +---------+---------+
              |                   |
        Tokens match         Tokens are stale
              |                   |
        Write update       HTTP 409 Conflict
        New tokens         No overwrite
              |                   |
              v                   v
       Return result    Application decides:
                        re-read, merge, or error
```

At write execution time, if the current document's metadata does not match the condition, Elasticsearch returns **HTTP 409** with a version conflict error. This mechanism protects **a single document**; it does not perform atomic transactions across multiple documents, indices, or external systems.

### 2.4. Comparison with `_version`

| Metadata | What Does It Mean? | Common Usage |
|---|---|---|
| `_seq_no` | Operation order on the shard; may have gaps per document | Modern OCC, replication |
| `_primary_term` | Primary shard generation; tied to failover/shard leadership | Combined with `_seq_no` for OCC |
| `_version` | Document version, usable for internal/external versioning per API | Integrating external versioned systems, tracking versions |
| `_id` | Document identifier within an index | Get/Index/Update/Delete; **does not** by itself prevent lost updates |
| `_index` | Concrete index holding the document | Distinguishing storage location, important during alias switches |

Elasticsearch still supports cases using `version` and `version_type=external`. However, when an application wants "update only if the document is still as read", **`if_seq_no` combined with `if_primary_term`** is the officially recommended OCC approach. Do not treat `_version` as an alias for `_seq_no`.

## 3. Which APIs Return OCC Tokens?

### 3.1. Get API — Primary Choice When ID Is Known

```http
GET /courses/_doc/java-core
```

**Illustrative** response:

```json
{
  "_index": "courses",
  "_id": "java-core",
  "_version": 4,
  "_seq_no": 18,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "course_id": "java-core",
    "title": "Java Core",
    "description": "Foundational Java programming",
    "status": "DRAFT",
    "editor": "system"
  }
}
```

The numbers `18` and `2` are illustrative only; **never hard-code them** in applications. `GET /{index}/_doc/{id}` runs in **real-time mode by default**, seeing acknowledged writes even before `_search` refreshes. This is helpful for read-modify-write loops. When using custom routing, Get/Update/Delete must supply consistent routing to reach the right shard.

### 3.2. Search API — Requires Enabling `seq_no_primary_term`

```http
GET /courses/_search?seq_no_primary_term=true
{
  "query": {
    "term": {
      "status": "DRAFT"
    }
  },
  "size": 10
}
```

When this parameter is enabled, each hit can include `_seq_no` and `_primary_term` corresponding to the document's modification. Without enabling it, do not assume they will always appear in search hits.

**Important distinction:** Search is **near-real-time**; if a document was just modified and the index has not refreshed, search results may not yet reflect the latest copy. In workflows editing a single document with a known `_id`, using the Get API to fetch the latest state is clearer. Even if tokens fetched from Search are stale, OCC will still reject the write with 409, though UX may force a re-read.

## 4. Three Write APIs Supporting OCC Conditions

| API | Purpose | How to Attach OCC Tokens |
|---|---|---|
| `PUT /{index}/_doc/{id}` | Index/replace entire document by ID | `?if_seq_no=S&if_primary_term=T` |
| `POST /{index}/_update/{id}` | Partial update or run script on current `_source` | `?if_seq_no=S&if_primary_term=T` |
| `DELETE /{index}/_doc/{id}` | Delete document if state still matches read | `?if_seq_no=S&if_primary_term=T` |

S and T are the **actual numbers** received from Get/Search/write responses. Pass **both** to express a valid condition rather than sending a single token and expecting Elasticsearch to infer the other.

### 4.1. Index API: Whole-Document Replacement

```http
PUT /courses/_doc/java-core?if_seq_no=18&if_primary_term=2
{
  "course_id": "java-core",
  "title": "Java Foundations",
  "description": "Foundational Java programming",
  "status": "DRAFT",
  "editor": "alice"
}
```

**Run the example above only if an actual Get returned exactly 18 and 2.** If your tokens differ, update the URL per your actual response. With the Index API, the JSON body becomes the **entire new `_source`**; old fields omitted from the body will be lost even when OCC succeeds. OCC prevents overwriting **someone else's newer edit**, not your own application sending an incomplete document.

### 4.2. Update API: Partial Update

```http
POST /courses/_update/java-core?if_seq_no=18&if_primary_term=2
{
  "doc": {
    "title": "Java Foundations",
    "editor": "alice"
  }
}
```

If the condition still holds, `_update` merges the partial `doc` into the existing source instead of requiring you to send the whole document. Internally, however, the Update API still **retrieves the document, applies changes, and reindexes the result**; it is not an in-place edit on a Lucene index cell. `_source` must be available for the Update API.

### 4.3. Delete API: Conditional Delete

```http
DELETE /courses/_doc/java-core?if_seq_no=18&if_primary_term=2
```

Deletes only if the document still matches the tokens. For moderation screens or approval workflows, this avoids accidentally deleting a record someone else just edited. Because this is a **destructive document operation**, the snippet here illustrates syntax only; the lab below uses a separate ID specifically for deletion.

## 5. Main Lab: Two Clients Concurrently Editing One Document

**Environment:** Kibana Dev Tools → Console, Elasticsearch 8.19/9.x, an account with permissions to create indices, write, read, and delete documents in a **dedicated lab index**. The lab intentionally triggers HTTP 409 errors; that is the **expected result**, not a lesson failure. Do not run against production indices.

### Step 1 — Create Index and Initial Data

```http
PUT /occ_lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "course_id": {"type": "keyword"},
      "title": {"type": "text"},
      "description": {"type": "text"},
      "status": {"type": "keyword"},
      "editor": {"type": "keyword"},
      "revision_note": {"type": "keyword"}
    }
  }
}

PUT /occ_lab/_doc/course-1?refresh=wait_for
{
  "course_id": "course-1",
  "title": "Java Core",
  "description": "Foundational Java programming",
  "status": "DRAFT",
  "editor": "system",
  "revision_note": "initial"
}
```

The document creation response includes `result: "created"`, `_seq_no`, `_primary_term`, and `_version`. These numbers depend on cluster state and operation order. In a single-primary lab, the first `_seq_no` is often 0, yet **never assume** that value.

`number_of_replicas: 0` is only for running a single-node lab without unassigned replicas; production requires proper fault tolerance and backups.

### Step 2 — Both Client A and Client B Read

```http
GET /occ_lab/_doc/course-1
```

Suppose the response is:

```json
{
  "_index": "occ_lab",
  "_id": "course-1",
  "_version": 1,
  "_seq_no": 0,
  "_primary_term": 1,
  "found": true,
  "_source": {
    "course_id": "course-1",
    "title": "Java Core",
    "description": "Foundational Java programming",
    "status": "DRAFT",
    "editor": "system",
    "revision_note": "initial"
  }
}
```

**This is only an example.** Record **S = your actual `_seq_no` value** and **T = your actual `_primary_term` value** from your own response. Assume both A and B received the same S and T.

### Step 3 — Client A Writes an Update with the Initial Tokens

In the URL below, **replace `<S>` and `<T>` with the numbers you just read**, e.g. `0` and `1` if those match your cluster:

```http
POST /occ_lab/_update/course-1?if_seq_no=<S>&if_primary_term=<T>
{
  "doc": {
    "title": "Java Foundations",
    "editor": "alice",
    "revision_note": "client-A"
  }
}
```

This is a **template to substitute values manually**, not a literal runnable request. When the tokens match, A succeeds with `result: "updated"`; the server returns **new** tokens. Read back:

```http
GET /occ_lab/_doc/course-1
```

Now `title` is "Java Foundations"; `status` is still `DRAFT`. `_seq_no` increments, while `_primary_term` stays the same absent a primary failover. Record the new tokens **S2, T2**.

### Step 4 — Client B Writes Using the **Stale Tokens S, T**

B still holds the old snapshot and wants to change `status`:

```http
POST /occ_lab/_update/course-1?if_seq_no=<S>&if_primary_term=<T>
{
  "doc": {
    "status": "PUBLISHED",
    "editor": "bob",
    "revision_note": "client-B-stale"
  }
}
```

Notice it still uses **S, T from step 2**, not S2, T2. Elasticsearch must reject it with **HTTP 409** and an error like `version_conflict_engine_exception` because A already modified the document. Illustrative response:

```json
{
  "error": {
    "type": "version_conflict_engine_exception",
    "reason": "version conflict, required seqNo [0], primary term [1] ..."
  },
  "status": 409
}
```

The actual `reason` string varies by version and shard state; do not write a parser relying on exact wording. The expected outcome is that **B does not overwrite A's change**.

### Step 5 — B Resolves the Conflict Deliberately

B must decide per business rules: is `status=PUBLISHED` still valid after A changed the title? Suppose yes.

1. B runs `GET /occ_lab/_doc/course-1` to read the current version.
2. B compares against its old snapshot to identify which fields changed and whether approval criteria still hold.
3. B applies the `status` patch onto the new copy **after the user or business rule approves**.
4. B sends the request with the new tokens **S2, T2**.
5. If 409 occurs again, bound retry attempts, report the conflict, or ask the user to reload.

```http
POST /occ_lab/_update/course-1?if_seq_no=<S2>&if_primary_term=<T2>
{
  "doc": {
    "status": "PUBLISHED",
    "editor": "bob",
    "revision_note": "client-B-merged"
  }
}
```

If no other concurrent edit intervened, the response succeeds. Verify:

```http
GET /occ_lab/_doc/course-1
```

Expected result: A's `title` is preserved and B's `status` is applied. OCC provides the foundation for **informed merge decisions**, rather than automatically deciding which field wins.

### Step 6 — Try Conditional Delete on a Separate Document

```http
PUT /occ_lab/_doc/temp-1?refresh=wait_for
{
  "course_id": "temp-1",
  "title": "Temporary document",
  "description": "Used for testing delete",
  "status": "DRAFT",
  "editor": "system",
  "revision_note": "temp"
}

GET /occ_lab/_doc/temp-1
```

Record S3, T3 from Get. Then:

```http
DELETE /occ_lab/_doc/temp-1?if_seq_no=<S3>&if_primary_term=<T3>
```

If no intervening write occurred, the delete succeeds. If someone else just modified `temp-1`, the delete is rejected with 409. With custom routing, remember to pass the same `routing` used at creation.

### Step 7 — Clean Up the Lab Index

```http
DELETE /occ_lab
```

Delete only the index you created for the lesson once you no longer need the data. **Do not** run this command on production or shared resources.

## 6. `retry_on_conflict` Differs from CAS and Client Retries

The Update API has a `retry_on_conflict` parameter, for example:

```http
POST /occ_lab/_update/course-1?retry_on_conflict=3
{
  "doc": {
    "editor": "automation"
  }
}
```

In this example, if the Update API encounters an internal conflict while reading/modifying/indexing the document, Elasticsearch can **re-read the current version and re-attempt the update** up to the configured limit. The default is 0. It is useful when a simple update can be safely re-applied onto the latest source without breaking business logic.

**Key differences:**

| Method | Can Elasticsearch Automatically Re-Read/Re-Evaluate Update? | Intended For |
|---|---|---|
| `if_seq_no` + `if_primary_term` | Accepts only when the **specific** tokens match; stale tokens get 409 | Writes tied to a snapshot the client inspected |
| Update API `retry_on_conflict` | Can retry the update server-side on internal conflict | Partial updates/scripts safe to apply onto the latest source |
| Client retries same CAS request after HTTP 409 | **Useless** if keeping the stale tokens | Must re-GET, merge/recompute, and use new tokens |
| Client retries after timeout/network error | Depends on whether the request was applied and is idempotent | Requires explicit retry + idempotency policy |

Do not use `retry_on_conflict=10` as a blanket fix when **two users edit the same form**: it never asks users about conflicting intents. If B sends a partial `doc` holding an old value for the exact field A just edited, retrying can effectively cause **last write wins** on that field.

### 6.1. Scripted Updates: Avoid Client-Side GET-Then-Write Loops for Additions

When multiple events increment a counter, avoid having each client GET count and then PUT count+1 from a stale snapshot:

```http
POST /occ_lab/_update/course-1?retry_on_conflict=3
{
  "script": {
    "source": "ctx._source.view_count = (ctx._source.view_count == null ? 0 : ctx._source.view_count) + params.inc",
    "lang": "painless",
    "params": {
      "inc": 1
    }
  }
}
```

Since `view_count` was not declared in the lab mapping, Elasticsearch may dynamically map this number as numeric depending on settings; in production, **declare mappings explicitly** and keep types consistent upfront. The script runs against the current source during the update and can re-run during internal retries. This prevents lost updates caused by reading a count client-side and writing back a stale value.

**Idempotency warning:** a `+1` increment is **not idempotent** if the client resends the same event after the server applied the previous request yet the response was lost. `retry_on_conflict` does not provide exactly-once guarantees for duplicate events. When exact counts are required for tasks or billing, design **event IDs**, deduplication, or transactional/outbox patterns at the authoritative source rather than relying on retries.

### 6.2. `detect_noop`

`_update` defaults to `detect_noop: true` for partial updates: if a patch changes no values, the API may return `result: "noop"`. `noop` indicates no change was written, **not** proof that the original request was never received. Do not assume sequence numbers always increment after every `_update` call.

## 7. Index API, Update API, and Conditional Creation

| Need | Appropriate API | Watch Out For |
|---|---|---|
| **Create exactly once** by ID | `PUT /{index}/_create/{id}` or `PUT /{index}/_doc/{id}?op_type=create` | If ID exists, conflicts; avoids a GET-before-create race |
| Write/overwrite **entire** source | `PUT /{index}/_doc/{id}` | Without OCC, can overwrite concurrent edits |
| Overwrite only if matching read snapshot | Index API + `if_seq_no`/`if_primary_term` | Server validates before replacing source |
| Update a few fields | `POST /{index}/_update/{id}` with `doc` | Partial merge, internally reindexes; requires `_source` |
| Increment counter from current value | `_update` with Painless script | Consider `retry_on_conflict` and event idempotency |
| Delete if matching reviewed snapshot | Delete API + token pair | Returns 409 if recently edited instead of silently deleting |
| Submit multiple operations | `POST /_bulk` | Each item can succeed or fail independently |

### 7.1. Creating a New Document with `op_type=create`

If two clients simultaneously create `course-2`, one `_create` request succeeds while the other receives a conflict instead of overwriting. This prevents **duplicate IDs** when "create only if absent" is required.

```http
PUT /occ_lab/_create/course-2
{
  "course_id": "course-2",
  "title": "Spring Boot Basics",
  "description": "Introduction to Spring Boot",
  "status": "DRAFT",
  "editor": "system",
  "revision_note": "created"
}
```

Repeating the exact same request raises a conflict if the document still exists. This is an **existence** check, different from checking **a read snapshot** via `if_seq_no`/`if_primary_term`. In data streams, direct index operations normally permit **create** only; updates/deletes must target the appropriate backing index per API rules.

### 7.2. `refresh` Does Not Replace OCC

Elasticsearch distinguishes:

- **Write success/acknowledgement:** the write is accepted, and the response contains new tokens.
- **Search visibility:** the document becomes visible to `_search` after refresh (near-real-time).
- **Real-time Get:** Get by ID can observe changes before a search refresh by default.
- **Concurrent write protection:** `if_seq_no`/`if_primary_term` preconditions.

`refresh=wait_for` waits for search visibility, yet **does not prevent lost updates** if a client overwrites without tokens. Conversely, OCC works properly even if Search does not immediately see the new version right after a write. Do not conflate visibility/consistency settings with replica count or snapshot durability.

## 8. OCC in the Bulk API and Update by Query

### 8.1. Bulk API: Per-Item Control

Bulk accepts **NDJSON** (newline-delimited JSON): each metadata line specifies an operation, followed by a source/update payload line if required. You can specify `if_seq_no`/`if_primary_term` in the metadata of each applicable action.

**Illustrative** example combining Index and Update:

```http
POST /_bulk
{"index":{"_index":"occ_lab","_id":"course-1","if_seq_no":12,"if_primary_term":1}}
{"course_id":"course-1","title":"Advanced Java","description":"Deep dive","status":"DRAFT","editor":"bulk","revision_note":"bulk-index"}
{"update":{"_index":"occ_lab","_id":"course-2","if_seq_no":13,"if_primary_term":1}}
{"doc":{"editor":"bulk"}}
```

**Numbers `12/1` and `13/1` are examples only; supply real tokens from each document if running.** The Bulk response includes an overall `errors` flag and detailed `items`. HTTP 200 for the **overall bulk** does not guarantee every item succeeded; one item can return `status:409` while another succeeds. Applications must classify and handle outcomes **per item**.

For bulk `update`, metadata also supports `retry_on_conflict`. Do not blindly enable retries on updates meant to preserve a user's snapshot. For bulk index/delete, verify version-specific conditional attributes and permissions.

### 8.2. Update by Query: Snapshot Conflicts When Scanning Many Documents

`POST /{index}/_update_by_query` queries matching documents, captures an initial snapshot, and updates in batches. If a document changes after the snapshot was taken, updating that document can hit a version conflict.

```http
POST /occ_lab/_update_by_query?conflicts=proceed&wait_for_completion=true
{
  "query": {
    "term": {
      "status": "DRAFT"
    }
  },
  "script": {
    "source": "ctx._source.revision_note = params.note",
    "lang": "painless",
    "params": {
      "note": "batch-reviewed"
    }
  }
}
```

`conflicts=proceed` means **count and skip conflicted documents and continue processing others**, not force-overwrite or auto-merge. The response contains `version_conflicts`, `updated`, and `failures`. Even if a later batch fails, documents already updated successfully are **not rolled back together**. This is not a multi-document transaction.

With `conflicts=abort` (the default), the task stops on a version conflict per API rules. Previously completed operations keep their results. Report conflict rates and decide whether to rerun on the remaining missing documents.

### 8.3. Delete by Query and Reindex

`_delete_by_query` and `_reindex` also handle conflicts and batched outcomes, though with different goals. `_delete_by_query` removes documents matching a query; scope targets carefully. `_reindex` copies data from source to destination and has its own external versioning options.

Do not assume `conflicts=proceed` makes every task safe; it can **skip actively edited records**, leaving incomplete results. When migrating mappings, analyzers, or vector fields, verify document counts, data consistency, and writes arriving during reindexing before switching aliases.

## 9. External Versioning: A Different Use Case from Elasticsearch OCC Tokens

A system with an **authoritative source database** where Elasticsearch is just a search index may want to use **source-assigned revisions/sequences** to discard out-of-order events. For example, the DB emits events version 7 and 8; due to network delays, event 8 reaches Elasticsearch before event 7. Without protection, late event 7 would overwrite newer data.

The Index API supports:

```http
PUT /occ_lab/_doc/course-3?version=8&version_type=external
{
  "course_id": "course-3",
  "title": "Java version 8",
  "description": "Synced from database",
  "status": "PUBLISHED",
  "editor": "db-sync",
  "revision_note": "source-rev-8"
}
```

With `version_type=external`, Elasticsearch accepts the write only if the supplied version is **strictly greater than** the document's current version (or if the document does not yet exist per API rules). When revision 7 arrives later, it is rejected with a conflict.

```http
PUT /occ_lab/_doc/course-3?version=7&version_type=external
{
  "course_id": "course-3",
  "title": "Java version 7",
  "description": "Stale data",
  "status": "DRAFT",
  "editor": "db-sync",
  "revision_note": "source-rev-7"
}
```

**Expected:** 409 because version 7 is lower than stored version 8. The source must maintain monotonically increasing versions **per document**. External versioning cannot be mixed arbitrarily with another direct writer that does not follow the same revision convention.

| Aspect | OCC `if_seq_no`/`if_primary_term` | `version_type=external` |
|---|---|---|
| Who generates the token/version? | Elasticsearch | External source (DB, CDC, event log…) |
| Primary purpose | Verify document has not changed since read | Reject stale snapshots/events arriving out of order |
| Requires prior GET? | Typically yes to obtain tokens | Not required if source already supplies the version |
| Success condition | Token pair matches current document | New version is **strictly greater** than current version |
| Works for all Update API scripts? | Token pair supports the Update API | External versioning is primarily for Index/Bulk index per API contract; not normally used on `_update` |
| Needs delete and recreation management? | Yes, per current document state | Yes, must manage source tombstones/versions and delete retention window |

`external_gte` allows versions **greater than or equal to** the stored version, yet Elastic's documentation warns that misuse can cause **data loss**: two different payloads sharing the same version can overwrite each other. Use it only when idempotency conditions and data sources are strictly verified.

## 10. Failures, Failovers, and Guarantee Boundaries

### 10.1. Why Does Primary Term Matter in a Distributed Cluster?

```text
Client X ----> Primary P (term T) ----> Replica R
                  |
               Node fails
                  v
              Replica R promoted
              as new primary (term T+1)
                  |
Client Y ----> New primary ----> writes next operation
```

When the primary changes, the new term distinguishes primary generations. A request bearing stale tokens from a document version prior to failover will not blindly apply onto a document modified in the new generation. Elasticsearch pairs `_seq_no` and `_primary_term` to prevent stale updates.

**Do not use `_primary_term` as proof of which node is primary** or the exact timestamp a node failed; it is internal metadata of the operation version. Term numbers can exceed 1 in long-lived labs or after failovers, so never guess values.

### 10.2. What OCC Protects and What It Does Not Protect

OCC **detects stale writes on a single document** when valid tokens and metadata are supplied. It does not:

- Lock the document until the user clicks Save.
- Guarantee every HTTP request runs **exactly once** when retried after a dropped connection.
- Provide ACID transactions across multiple documents, indices, databases, message queues, or external APIs.
- Automatically enforce **business invariants** like "never sell beyond available stock" across multiple documents.
- Replace authorization, TLS, backups/snapshots, replicas, and restore testing.
- Guarantee `_search` immediately sees the new document before a refresh.
- Automatically merge conflicting edits on the same field.

A pattern like "read A, read B, then update both if a condition holds" requires coordination outside Elasticsearch if the invariant must be **atomic** across two resources. For financial/order data, keeping a transactional database as source of truth and Elasticsearch as a read model is generally easier to reason about.

### 10.3. Index Aliases and Custom Routing

OCC token pairs are meaningful within **the scope of a concrete document**. If an application reads from an alias pointing to `courses-v1` and the alias switches to `courses-v2` before the write, never assume the old tokens are safe for the new index. Concrete index name, ID, and routing (if used) should be tied to the read snapshot. During alias migrations, applications need rules for handling in-flight requests or re-reading from the target index before writing.

If custom routing was used at index time, Get/Update/Delete must pass **the exact same routing**; otherwise, requests can hit the wrong shard or return 404, breaking OCC. Do not interpret a routing-induced 404 as proof that the document does not exist anywhere.

## 11. Strategies for Handling HTTP 409 in Java/Spring Boot

When an application REST API handles a save request, it can implement this workflow:

```text
GET /courses/{id} from Elasticsearch
        |
 Return form + tokens (seqNo, primaryTerm)
        |
 User edits data
        |
 PUT /api/courses/{id} with tokens
        |
 Backend validates permissions + body
        |
 Send Update/Index with token pair
        |
  +-----+---------------------------+
  |                                 |
Success                           HTTP 409
  |                                 |
Return new doc/tokens       GET latest copy, diff changes
                                    |
                       +------------+-------------+
                       |                          |
                 Auto-mergeable per rules   Same field/intent conflict
                       |                          |
                 Retry with new tokens      Return 409 to frontend
                       |                    with current data
                       v                          |
                    Success                  User decides
```

### 11.1. Request Data to Carry

Example application-defined REST DTO:

```json
{
  "title": "Java Foundations",
  "status": "DRAFT",
  "expectedSeqNo": 18,
  "expectedPrimaryTerm": 2
}
```

The two `expected*` fields are **application concurrency-control metadata**, not fields to store inside `_source`. The backend must verify edit permissions, field values, and user identity. Never let users arbitrarily overwrite `editor`/`owner` fields simply by sending them in the body. OCC is not an authentication/authorization layer.

### 11.2. Java API Client: Get Then Conditional Update

Java example using the **Elasticsearch Java API Client** (omitting client initialization, dependencies, and the `Course` class):

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;

GetResponse<Course> current = client.get(
    g -> g.index("occ_lab").id("course-1"),
    Course.class
);

if (!current.found()) {
    throw new IllegalStateException("Course not found");
}

long seqNo = current.seqNo();
long primaryTerm = current.primaryTerm();

try {
    UpdateResponse<Course> updated = client.update(
        u -> u.index("occ_lab")
              .id("course-1")
              .ifSeqNo(seqNo)
              .ifPrimaryTerm(primaryTerm)
              .doc(new CoursePatch("Java Foundations")),
        Course.class
    );
    // Use updated.seqNo()/updated.primaryTerm() if further updates follow.
} catch (ElasticsearchException e) {
    if (e.status() == 409) {
        // Re-read, compare changes, report conflict or merge per business rules.
    } else {
        throw e;
    }
}
```

**Items to check when compiling:** API getters, nullable metadata handling, and `CoursePatch` serialization can vary by client version; this snippet illustrates the concept and is **not a standalone program**. In a real system, when a form submits tokens read **when the page was previously rendered**, the backend must pass the frontend's tokens rather than **unconditionally re-GETting right before Update to grab fresh tokens**, which would defeat stale-form detection.

Maintain two distinct flows:

1. **On opening the form:** GET source + tokens and send them to the user.
2. **On saving:** pass the form's tokens in the conditional Update; on 409, return a conflict/merge prompt **instead of swapping in new tokens and overwriting**.

### 11.3. Spring Data Elasticsearch

With Spring Data Elasticsearch, you can use `ElasticsearchOperations`, metadata/versioning classes, or call the Java API Client directly for operations needing exact `if_seq_no`/`if_primary_term` parameters. Exact APIs depend on your Spring Data release train and Elasticsearch version, so write integration tests rather than assuming `@Version` behaves identically to the token-pair mechanism in every detail.

If the application uses `@Version` and Spring Data's optimistic locking, distinguish the **framework's version abstraction** from Elasticsearch's REST API tokens. When preserving a form against a Get API snapshot, verify that your ORM/SDK passes the exact preconditions you expect.

An application controller can return HTTP **409 Conflict** with a well-designed body:

```json
{
  "code": "COURSE_CONCURRENT_MODIFICATION",
  "message": "The document was updated by someone else.",
  "current": {
    "title": "Java Foundations",
    "status": "DRAFT"
  }
}
```

Never forward raw internal Elasticsearch error strings exposing infrastructure or sensitive data to end users. Return only current data the authenticated user is permitted to view.

### 11.4. Bounded Retries

If automatically retrying after a conflict because business rules allow auto-merging:

- Cap retries (e.g., 2–3 attempts depending on workload).
- On each attempt, **re-read**, re-validate business rules, obtain fresh tokens, and build a new request.
- Measure and log conflict rates, retry counts, p95/p99 latency, and final failures.
- When conflicts persist, return state for user resolution instead of retrying forever.
- For retries due to HTTP 429/503/network timeouts, classify separately and check **idempotency**; do not lump all errors under version conflicts.

## 12. Monitoring and Troubleshooting

| Symptom | Possible Interpretation | Investigation Step |
|---|---|---|
| `HTTP 409` + `version_conflict_engine_exception` | Sent tokens or version no longer match current state | GET with exact index/ID/routing; compare tokens and changed source |
| `HTTP 404` from GET/Update/Delete | No document at target index/shard or wrong routing/alias | Verify ID, index alias, backing index, custom routing, and permissions |
| `HTTP 400` from mapping/script | Invalid payload, mapping, or Painless script | Read `error.type`/`error.reason`; verify fields/types |
| `HTTP 401/403` | Unauthenticated or lacking read/write/delete privileges | Check API key, roles, and index privileges |
| `HTTP 429` or high queues/rejections | Cluster resource limits hit or too many concurrent requests | Monitor thread pools, heap/CPU/I/O; apply appropriate backoff |
| Update succeeded yet Search doesn't see change | Not refreshed yet; real-time Get may see it immediately | Check Get and refresh interval; `refresh=wait_for` when genuinely needed |
| Bulk HTTP 200 yet some documents unchanged | Item-level 409/400/429 | Inspect `errors` and `items[*].status/error`; selectively retry |
| `_update_by_query` reports `version_conflicts > 0` | Documents edited during batch execution | Check `conflicts`, log skipped count; rerun per strategy |
| Term differs from before after failover | Primary leadership generation changed | Read fresh tokens; check shard health and write permissions |
| OCC params rejected despite valid syntax | Index may have sequence numbers disabled in versions supporting that option | Check `index.disable_sequence_numbers` and version/deployment |
| Script retry incremented counter twice | Prior request succeeded yet response was lost; client resent | Design event IDs/deduplication/idempotent commands |
| Old tokens from alias applied to another index | Alias switched while user held form open | Bind tokens to concrete index/epoch; re-read after migration |

### 12.1. Distinguishing HTTP 409 from Infrastructure Failures

409 reflects a **version/state conflict** in OCC-enabled APIs. It is not necessarily a "cluster failure"—the server may be operating normally and rejecting stale writes as designed. Conversely, 503 or shard-unavailable errors are availability incidents and must not be turned into "retry with fresh tokens" at the expense of consistency.

Track these metrics:

| Metric | Why It Is Useful |
|---|---|
| OCC conflict rate | Are many users/workers editing the same ID concurrently? |
| Retries per update | Is there persistent contention or a flawed retry loop? |
| Bulk item failures by status | Are item conflicts slipping by unnoticed despite Bulk HTTP 200? |
| p95/p99 request latency | Are retries and conflicts slowing down saves? |
| Document write QPS by ID/domain | Is a hot document creating a bottleneck? |
| Node search/index thread pool rejections | Is the cluster overloaded beyond logical conflicts? |
| Source DB versions | Are events arriving out of order, replayed, or duplicating IDs? |

Elasticsearch provides observability APIs:

```http
GET /_cluster/health
GET /_cat/shards/occ_lab?v=true
GET /occ_lab/_stats
GET /_nodes/stats/indices,thread_pool
```

These APIs aid diagnostics; they **do not replace** application logs recording expected tokens, masked/hashed document IDs, 409 occurrences, and retry decisions. Avoid logging raw `_source` payloads containing personal data.

## 13. Common Misconceptions to Avoid

1. **"`_seq_no` is a per-document edit counter."** False: it is a **primary-shard-scoped** operation sequence number, so it is not contiguous per document.
2. **"Only `_seq_no` is needed, not `_primary_term`."** Incomplete: OCC relies on the **token pair**; term distinguishes primary generations.
3. **"`_primary_term` increments after every write."** False: it tracks primary shard generations and normally changes only on leadership changes.
4. **"With `refresh=wait_for`, updates cannot be lost."** False: refresh only affects search visibility and does not validate read snapshots.
5. **"`retry_on_conflict` auto-merges all user conflicts."** False: it retries server-side update logic without understanding business intent.
6. **"`_update` edits in place so it cannot conflict."** False: update internally reads source and reindexes the result; conflicts can occur.
7. **"Bulk returning HTTP 200 means every item succeeded."** False: inspect `errors` and each item's outcome.
8. **"Always GETting the latest document right before writing counts as OCC."** False if the user's snapshot was already stale: validate the tokens **from when the user read the data**.
9. **"OCC guarantees requests execute only once."** False: it does not solve exactly-once semantics when a client retries after a timeout.
10. **"OCC guarantees atomicity across two documents."** False: preconditions apply per document, not as a multi-resource transaction.
11. **"Tokens from index v1 can be applied to index v2 after an alias switch."** Unsafe; tokens must correspond to the exact logical document read.
12. **"Every Elasticsearch 9.x index necessarily has sequence numbers."** No longer true in versions/deployments supporting `index.disable_sequence_numbers`.

## 14. Self-Check Exercises

**Question 1.** Two clients read `_seq_no=7`, `_primary_term=1`. A writes successfully and the server returns `_seq_no=8`. What happens when B writes using 7/1?  
*Answer:* B receives HTTP 409 due to stale tokens. B must re-read, resolve the conflict, and send the new tokens if still valid.

**Question 2.** An index has one shard. Document A is updated at `_seq_no=20`; between two updates to A, three operations run on document B. Will A's next update necessarily get `_seq_no=21`?  
*Answer:* No. Sequence numbers apply to **shard-wide** operations and can jump across multiple numbers between two edits of A.

**Question 3.** Why can't `_primary_term` alone detect two concurrent editors when no failover occurs?  
*Answer:* Term can remain unchanged across thousands of shard operations; `_seq_no` is also required.

**Question 4.** A backend receives a form with stale tokens, yet before writing it calls GET for fresh tokens and discards the form's tokens. Does OCC still protect edits shown on the user's screen?  
*Answer:* Not for the form's intent. The backend must check against the snapshot from when the user read the data, or perform explicit merging/validation.

**Question 5.** When should you use `retry_on_conflict`?  
*Answer:* When the Update API logic can safely re-apply onto a newer source and the outcome remains valid—such as certain counter increment scripts; never as a substitute for user decisions in form conflicts.

**Question 6.** Is incrementing `view_count += 1` via script safe if a client resends the event due to a lost response?  
*Answer:* Not automatically. Event idempotency/deduplication is needed to prevent double increments.

**Question 7.** A Bulk request with 100 items returns HTTP 200 and `errors=true`. Can you assume all 100 items succeeded?  
*Answer:* No. Inspect each `items[*].status`/`error`; handle 409 separately from infrastructure errors.

**Question 8.** A database emits event version 10 then 9 to Elasticsearch out of order. Which mechanism prevents event 9 from overwriting event 10?  
*Answer:* External versioning with monotonically increasing source versions and the Index API.

**Question 9.** If `_search` does not yet show an update while GET by ID already sees it, is OCC broken?  
*Answer:* No. That is normal refresh/near-real-time search lag versus real-time Get.

**Question 10.** An operation must update two documents simultaneously so that either both succeed or neither changes. Does Elasticsearch OCC satisfy this directly?  
*Answer:* No. You need transactional/coordination architecture in the appropriate system.

## 15. Official References

1. [Elasticsearch — Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control).
2. [Get document API — real-time reads and `_seq_no`/`_primary_term` metadata](https://www.elastic.co/docs/api/elasticsearch/operation/operation-get).
3. [Index API — conditional indexing and external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index).
4. [Update API — partial update, script, `retry_on_conflict`, conditional update](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update).
5. [Delete API — conditional deletion](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete).
6. [Search API — `seq_no_primary_term=true`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search).
7. [Bulk API — NDJSON, conditional metadata, item errors](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk).
8. [Update by Query API — snapshots, version conflicts, `conflicts=proceed`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query).
9. [Delete by Query API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete-by-query) and [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex).
10. [General index settings — `index.disable_sequence_numbers` in newer versions](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules).
11. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) and [Spring Data Elasticsearch Reference](https://docs.spring.io/spring-data/elasticsearch/reference/).
12. [Elasticsearch security privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges).
13. [Near real-time search and refresh](https://www.elastic.co/docs/manage-data/data-store/near-real-time-search).

**Conclusion:** When users or multiple workers concurrently modify documents, retain **the token pair from read time**, pass it via `if_seq_no`/`if_primary_term`, and handle 409 according to business logic. Use `retry_on_conflict` for safely retryable server-side mutations and `external versioning` when an external source manages event order. Never use any of these mechanisms as a replacement for multi-resource transactions or request-level idempotency.
