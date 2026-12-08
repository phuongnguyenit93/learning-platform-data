# Optimistic Concurrency Control and Handling Lost Updates

## 1. Why Concurrent Updates Can Lose Data

An Elasticsearch document can be read and updated by multiple requests at the same time. For example, two staff members open a product whose inventory count is 10. Both read the value 10. Staff A subtracts 2 and writes 8; staff B subtracts 3 based on the stale read and writes 7. The final value is 7, whereas the correct value should be 5.

This is a **lost update**: a valid change is overwritten by another change because both operations were computed from the same stale state.

**Optimistic concurrency control (OCC)** solves this by verifying that the document is still at the exact version the client read before accepting the write. If the document has changed, Elasticsearch rejects the stale request with a version conflict so the application can re-read, merge, or prompt the user to resolve it.

Elasticsearch supports OCC based on the sequence number and primary term pair. For read-modify-write flows, the client sends both values back via `if_seq_no` and `if_primary_term`.

### Learning Objectives

After this lesson, you will be able to:

1. Explain lost updates using a concurrent update scenario.
2. Distinguish pessimistic locking from optimistic concurrency control.
3. Understand the roles of `_seq_no` and `_primary_term`.
4. Retrieve concurrency tokens via the GET API or Search API.
5. Use `if_seq_no` and `if_primary_term` with index, update, and delete operations.
6. Recognize HTTP 409 version conflicts and handle them properly.
7. Distinguish client-side OCC from `retry_on_conflict`.
8. Use scripted updates for atomic transformations on a single document.
9. Inspect conflicts in the Bulk API and Update By Query.
10. Understand external versioning when synchronizing data from source systems.
11. Integrate OCC using the Elasticsearch Java API Client and Spring Data Elasticsearch.
12. Design retries, idempotency, and race-condition tests.

## 2. How Lost Updates Happen

Suppose the initial inventory document is:

```json
{
  "product_id": "keyboard-01",
  "stock": 10,
  "reserved": 0
}
```

Two clients read the same state:

- Client A wants to reduce `stock` by 2 units.
- Client B wants to reduce `stock` by 3 units.

If both read `stock = 10` and compute the new value in the application:

```mermaid
sequenceDiagram
    participant A as Client A
    participant ES as Elasticsearch
    participant B as Client B
    A->>ES: GET stock = 10
    B->>ES: GET stock = 10
    A->>A: Compute 10 - 2 = 8
    B->>B: Compute 10 - 3 = 7
    A->>ES: PUT stock = 8
    ES-->>A: Success
    B->>ES: PUT stock = 7
    ES-->>B: Success
    Note over ES: Final value = 7, A's update is lost
```

Both requests succeed because a plain write operation does not know that Client B computed its payload from an outdated snapshot. The last write overwrites the entire document.

### 2.1. Lost Updates vs. Duplicate Requests

A lost update occurs when two independent operations read the same version and overwrite each other's results.

A duplicate request occurs when a single operation is sent multiple times—for instance, the client times out even though the server already succeeded. OCC does not automatically prevent duplicate business operations. The application needs an idempotency key, event ID, or deduplication mechanism if repeating the action corrupts data.

### 2.2. Why Does Elasticsearch Need Concurrency Control?

Elasticsearch is a distributed system. The primary shard coordinates write operations and replicates results to copies. Replication requests can arrive at target nodes out of their original order. Elasticsearch needs metadata to establish operation ordering and prevent older changes from overwriting newer ones.

Sequence numbers and primary terms support both replication ordering and application-level OCC.

## 3. Pessimistic Locking vs. Optimistic Concurrency Control

Two common approaches:

| Criterion | Pessimistic locking | Optimistic concurrency control |
| --- | --- | --- |
| Assumption | Conflicts occur frequently | Conflicts are relatively infrequent |
| Approach | Lock the resource before editing | Write conditionally with the version that was read |
| Under contention | Other requests wait or block | Requests using stale versions are rejected |
| Cost | Holds locks and can reduce throughput | Holds no locks while users edit |
| Conflict handling | Coordinates exclusive access | Re-read, merge, retry, or notify user |
| Best fit | Workloads requiring explicit lock coordination | Multiple clients updating independent documents |

Elasticsearch does not provide relational-database-style transaction locks that hold a document locked while a user edits it. OCC fits read-modify-write models that do not keep connections or locks open for long periods.

### 3.1. OCC Does Not Lock Documents

The client reads a document and receives a concurrency token. On write, Elasticsearch compares the token against current metadata. If they match, the operation executes; if they differ, the request is rejected.

Two clients can read the same document simultaneously without blocking each other. Only a write using a stale token fails.

### 3.2. Conflicts Are Business Outcomes to Handle

HTTP 409 is not necessarily a system failure. It signals that the client's assumption about the document version no longer holds.

The application must decide whether to:

- Re-read and recompute the change.
- Merge fields if the two changes do not conflict semantically.
- Surface the conflict to the user so they can review and choose.
- Skip the operation if another request already applied the desired change.
- Enqueue the event for reprocessing if a retry workflow exists.

Do not retry indefinitely without bounds.

## 4. What Is a Sequence Number?

Each operation that modifies a document is assigned a sequence number (`_seq_no`) by the primary shard. Sequence numbers increase in the order of operations on the shard.

Example response when creating a document:

```http
PUT /products/_doc/1567
{
  "product": "r2d2",
  "details": "A resourceful astromech droid"
}
```

Illustrative response:

```json
{
  "_index": "products",
  "_id": "1567",
  "_version": 1,
  "_seq_no": 362,
  "_primary_term": 2,
  "result": "created"
}
```

`_seq_no` is the shard-level operation sequence number assigned by the primary shard. It is neither a cluster-wide counter nor an independent per-document counter.

### 4.1. Document Sequence Number

Elasticsearch records the sequence number of the last operation that modified each document. When reading a document, the client receives the sequence number corresponding to that document's most recent modification.

If the document is updated, the new operation receives a new sequence number. A client using the old token cannot overwrite the change that just occurred.

### 4.2. Sequence Number Is Not `_version`

`_version` is an internal document metadata version that typically starts at 1 and increments on updates or deletes. `_seq_no` belongs to operation ordering on the shard.

Do not use these two values interchangeably. For OCC per current Elasticsearch guidance, use the `_seq_no` and `_primary_term` pair.

## 5. What Is a Primary Term?

`_primary_term` is the generation number of the primary shard. This value increments when the primary shard is assigned to another node—for example, after the old primary fails and a replica is promoted.

Primary terms distinguish generations of the primary shard. They prevent an operation from an older primary generation from being treated as valid in a newer generation.

Example:

- The primary shard initially has term 1.
- A replica is promoted to become the new primary.
- The primary term increments to 2.
- New operations are coordinated under the new primary generation.

### 5.1. Why Are Both `seq_no` and `primary_term` Needed?

The sequence number captures operation order; the primary term identifies the primary generation that coordinated the operation.

Together, this pair identifies the exact last operation version of the document that the client read. When sending a conditional write, both values must be provided.

### 5.2. Never Increment Primary Term in Application Code

The application only reads and echoes back the values returned by Elasticsearch. Never compute a primary term yourself or maintain a separate counter assuming it matches shard metadata.

### 5.3. Prerequisite for Using OCC

OCC relies on sequence numbers. If an index is configured to disable sequence numbers via a version-specific setting, `if_seq_no` and `if_primary_term` will not be available. For standard indices, keep sequence numbers enabled by default and verify settings for your cluster version before altering consistency options.

## 6. Reading Concurrency Tokens

There are two common ways to retrieve the token.

### 6.1. GET API

GET by document ID returns `_seq_no` and `_primary_term`:

```http
GET /products/_doc/1567
```

Illustrative response:

```json
{
  "_index": "products",
  "_id": "1567",
  "_version": 1,
  "_seq_no": 362,
  "_primary_term": 2,
  "found": true,
  "_source": {
    "product": "r2d2",
    "details": "A resourceful astromech droid",
    "tags": []
  }
}
```

GET by ID is convenient when an application needs to load a single document for editing. Elasticsearch's GET API is real-time by default, so it does not wait for a refresh to read a recently completed write.

### 6.2. Search API

If an application searches for documents and allows editing results, enable the `seq_no_primary_term` parameter:

```http
POST /products/_search?seq_no_primary_term=true
{
  "query": {
    "term": {
      "product": "r2d2"
    }
  }
}
```

Each hit can contain:

```json
{
  "_index": "products",
  "_id": "1567",
  "_seq_no": 362,
  "_primary_term": 2,
  "_source": {
    "product": "r2d2",
    "details": "A resourceful astromech droid"
  }
}
```

Search is near-real-time and only sees refreshed data. The token in a search hit still detects changes occurring after the search snapshot. When reading the latest state of a specific document, GET by ID is generally preferable.

### 6.3. Keep the Token Paired with the Data

When returning a document to a frontend or another service for editing, keep the token pair attached to the payload. When the client submits changes, the server must send the exact token the client read.

Do not discard the token at the API layer and fetch a fresh token right before writing without checking the state the user edited. Doing so hides any conflict that occurred between reading and submitting the update.

## 7. Conditional Index with `if_seq_no` and `if_primary_term`

The Index API can execute a write only if the document still has the sequence number and primary term that were read.

Example:

```http
PUT /products/_doc/1567?if_seq_no=362&if_primary_term=2
{
  "product": "r2d2",
  "details": "A resourceful astromech droid",
  "tags": [
    "droid"
  ]
}
```

If the document is still at token pair 362/2, Elasticsearch accepts the operation. If another request has modified the document, Elasticsearch returns a version conflict with HTTP 409.

### 7.1. Index API Replaces the Entire `_source`

The Index API writes a new document source. If the request omits an existing field, that field is removed from the document after replacement.

Therefore, when using the Index API in an OCC flow, the application must assemble the complete document properly merged with the latest data.

If you only want to change a few fields, consider the Update API or a scripted update.

### 7.2. Both Conditions Are Required

Both `if_seq_no` and `if_primary_term` must be sent. Do not invent default values if the client lacks a token.

### 7.3. Successful Writes Return a New Token

A successful write response includes the new `_seq_no` and `_primary_term`. The client should update its stored token after saving so subsequent edits reference the current version.

## 8. Conditional Update for Partial Documents

The Update API also supports OCC conditions:

```http
POST /products/_update/1567?if_seq_no=362&if_primary_term=2
{
  "doc": {
    "details": "Updated product description"
  }
}
```

`doc` is a partial document merged into the current document. If the token is stale, the operation is rejected.

### 8.1. What Steps Does the Update API Perform?

The Update API:

1. Retrieves the current document on the shard.
2. Applies the partial document or runs the script.
3. Indexes the new result.

This saves an application round trip compared to GETting the source, modifying it client-side, and PUTting the entire source. However, the document must still be reindexed internally after the update.

### 8.2. Partial Updates Do Not Automatically Solve Every Business Conflict

If two requests update different fields, the Update API reduces the risk of one request overwriting the entire source of the other. But if two requests modify the same field, the application still has to decide which change wins.

For example, two requests set `status` to two different values. A partial update does not know which status is semantically valid.

## 9. Conditional Delete

The Delete API can ensure an application deletes a document only if it is still the version that was read.

```http
DELETE /products/_doc/1567?if_seq_no=362&if_primary_term=2
```

If the document changed after the read, the delete is rejected with HTTP 409.

This matters in admin UIs: a user opens a record to delete it, while in the meantime someone else updates its status or details. OCC prevents deleting based on a stale snapshot without an explicit decision.

## 10. Handling HTTP 409 Version Conflicts

When the token no longer matches, Elasticsearch returns a conflict error. The response may include error type `version_conflict_engine_exception` along with current sequence number/primary term details.

Abbreviated example response shape:

```json
{
  "error": {
    "type": "version_conflict_engine_exception",
    "reason": "current document has changed"
  },
  "status": 409
}
```

The exact `reason` text depends on the version and request context.

### 10.1. Conflict Handling Workflow

A read-modify-write flow should perform:

1. Receive HTTP 409.
2. Re-read the current document and token.
3. Compare the new data against the intended change.
4. Merge fields if business rules allow.
5. Recompute the change based on the latest state.
6. Send the conditional write with the new token.
7. Cap retries and log persistent conflicts.

### 10.2. Never Blindly Resend the Old Payload with a New Token

Suppose a client reads `stock = 10` and computes 7. Another client already changed `stock` to 8. If the first client merely fetches the new token and resends `stock = 7`, it still overwrites 8 and erases the other update's effect.

Re-reading must be paired with business recomputation. For subtracting 3 units, recompute from 8 to 5. For mergeable fields, perform an explicit merge. For fields that cannot be merged automatically, ask the user to choose.

### 10.3. Limiting Retries

Set a retry limit—such as 3–5 attempts depending on workload—combined with jittered backoff where needed. If a document is under constant contention, return a conflict or route to a queue instead of retrying endlessly.

## 11. Two Different Strategies: Client OCC vs. `retry_on_conflict`

Elasticsearch provides `retry_on_conflict` on the Update API. Understand how this differs from a client resending a stale payload.

| Mechanism | What it checks | On conflict | When to use |
| --- | --- | --- | --- |
| `if_seq_no` + `if_primary_term` | Compares against the token the client read | Returns 409 so the client re-reads and decides | UI edits, read-modify-write, updates verifying client assumptions |
| `retry_on_conflict` | Update operation collided concurrently while Elasticsearch processed it | Elasticsearch retries the update up to the configured limit | Scripts or partial updates that can be safely re-applied to the latest source |

`retry_on_conflict` defaults to 0. Increase it only when the update logic can be safely re-executed.

### 11.1. Internal Retry Is Not Business Merging

Elasticsearch can re-run a script on the latest source. It does not know which change a user wants to keep when two users edit the same field.

For instance, a script incrementing a counter can be re-run cleanly. A script setting `status` to `approved` does not resolve a conflict where another request already moved `status` to `rejected`.

### 11.2. Do Not Mix Both Mechanisms as an Automatic Fix

If a client sent a stale token to enforce compare-and-set, a conflict means the client's snapshot is no longer valid. Re-read and decide. If the goal is a server-side transformation that can be safely re-applied, use the Update API with an appropriate `retry_on_conflict`.

## 12. Scripted Updates for Atomic Transformations

For relative operations such as incrementing a counter, decrementing a quantity, or adding an item to a set, scripted updates are usually safer than having the client read the current number and write an absolute value.

Example incrementing likes:

```http
POST /articles/_update/article-42?retry_on_conflict=5
{
  "script": {
    "source": "ctx._source.likes += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

If a conflict occurs during execution, Elasticsearch can retry the update as configured. The script runs against the current source on the next attempt.

### 12.1. Why Is a Scripted Increment Better Than Client-Side Read-Modify-Write?

Suppose the counter is 10 and two requests each increment by 1.

- Client-side read-modify-write may leave both writing 11.
- Scripted updates running on the shard can apply the two increments sequentially, yielding 12.

### 12.2. Only Use Scripts with Clear Semantics

A script must describe a transformation based on current state. Do not use scripts to hide undefined or complex business rules.

For inventory deduction, the script must check sufficient stock and handle insufficient-inventory cases. If business rules require reserving stock across multiple documents or systems together, a broader orchestration workflow is required.

### 12.3. Internal Retries Do Not Prevent Duplicate Requests

If a client sends an increment request, times out before receiving the response, and resends the entire request, the counter may increment twice. `retry_on_conflict` only resolves internal execution conflicts; it does not recognize two HTTP requests as the same business event.

Use an event ID or idempotency key to detect duplicate requests.

## 13. External Versioning for Data from Source Systems

In some scenarios, the application has a trustworthy version from a source system—such as a relational database revision column, an event stream sequence number, or a monotonically increasing sync version.

Elasticsearch supports external versioning via `version` and `version_type`.

Example where the source sends version 42:

```http
PUT /products/_doc/1567?version=42&version_type=external
{
  "product": "r2d2",
  "price": 129.99,
  "source_revision": 42
}
```

With `version_type=external`, the operation is accepted only if the incoming version is strictly greater than the stored version, or the document does not yet exist.

### 13.1. What Does External Versioning Protect?

If an event for version 42 arrives before version 41, Elasticsearch already holds 42 and rejects the older event 41. This protects data from out-of-order event delivery.

### 13.2. Use `external_gte` Cautiously

`external_gte` accepts versions equal to or greater than the stored version. It can be useful in pipelines that retry the same source version, but if two different payloads share the same version, the later payload can overwrite the earlier one.

Use `external_gte` only when the source guarantees the same version always represents identical content. Otherwise, prefer `external` and handle duplicate events with explicit rules.

### 13.3. External Version Is Not `seq_no`/`primary_term`

| Metadata | Source | Purpose |
| --- | --- | --- |
| `_seq_no` | Elasticsearch primary shard | Shard-level operation order |
| `_primary_term` | Elasticsearch | Primary shard generation |
| Internal `_version` | Elasticsearch | Document's internal version |
| External version | Source system | Enforces source-defined update ordering |

Do not take a source database version and pass it to `if_seq_no`. The two mechanisms have different semantics.

## 14. Bulk API and Per-Item Conflicts

The Bulk API can submit many operations in one request. Each index, update, or delete action can carry its own OCC conditions.

Example of conditional document indexing:

```http
POST /_bulk
{"index":{"_index":"products","_id":"1567","if_seq_no":362,"if_primary_term":2}}
{"product":"r2d2","details":"Updated details"}
{"delete":{"_index":"products","_id":"1568","if_seq_no":55,"if_primary_term":3}}
```

The bulk response contains an `errors` flag and an `items` list in the exact order actions were sent.

### 14.1. HTTP 200 Does Not Mean Every Item Succeeded

The Bulk API can return HTTP 200 while certain items fail—for example, with a 409 conflict. The application must inspect:

- Whether `errors` is true.
- The status of each item.
- The `status` and error type of each action.
- The corresponding document ID and index.

### 14.2. Retry Only Conflicted Items

Do not resend the entire batch if only a few items conflicted. For each failed item:

1. Record the ID and stale token.
2. Re-read the document if needed.
3. Recompute the change.
4. Resend the item using the new token.
5. Leave succeeded items untouched to avoid duplicate side effects.

For update actions in the Bulk API, `retry_on_conflict` can be used when the update logic can be safely re-applied.

### 14.3. Controlling Event Order

If multiple events for the same document are placed into parallel batches, arrival order may not match business order. Consider partitioning by document ID, using external versioning, or enforcing ordering at the event consumer layer.

## 15. Update By Query and Version Conflicts

Update By Query takes a snapshot of the index/data stream when the request begins, then updates matching documents using internal versioning. If a document changes between snapshot creation and when its update executes, the operation can hit a version conflict.

Example:

```http
POST /products/_update_by_query?conflicts=proceed
{
  "query": {
    "term": {
      "status": "pending"
    }
  },
  "script": {
    "source": "ctx._source.status = 'archived'"
  }
}
```

### 15.1. `abort` vs. `proceed`

- `conflicts=abort`: stops on encountering a version conflict; this is the default.
- `conflicts=proceed`: continues processing remaining documents and counts encountered conflicts.

`proceed` neither merges conflicted documents nor retries their business logic automatically.

### 15.2. Succeeded Operations Are Not Rolled Back

Update By Query processes in batches. If one batch succeeds and an unrecoverable error occurs later, already completed updates remain committed. It is not an index-wide transaction.

### 15.3. Inspecting the Response

Check `version_conflicts`, `updated`, `noops`, `failures`, `batches`, `retries`, and `timed_out`. When using `conflicts=proceed`, have a process to handle skipped documents afterward.

## 16. Java API Client

The Elasticsearch Java API Client supports `ifSeqNo` and `ifPrimaryTerm` on index requests. The example below illustrates a read followed by a conditional index; adjust types and builders to fit your application's model.

```java
GetResponse<Product> current = client.get(
    g -> g.index("products").id("1567"),
    Product.class
);

Product updated = current.source();
updated.setDetails("Updated product description");

IndexResponse saved = client.index(
    i -> i.index("products")
          .id("1567")
          .ifSeqNo(current.seqNo())
          .ifPrimaryTerm(current.primaryTerm())
          .document(updated)
);
```

If another request modified the document between GET and index, Elasticsearch returns a conflict. The application must catch the exception corresponding to HTTP 409, re-read the document, merge, and retry within configured bounds.

### 16.1. Never Borrow a Token from Another Object

The token must belong to the exact document, index, and read from which the payload was built. Never reuse another document's token or cache tokens indefinitely.

### 16.2. Handling Conflicts at the Service Layer

A service method can read the document and token, apply the business command, send a conditional index, and on conflict re-read and decide whether to merge or return an error.

Do not automatically retry every exception. Mapping, authorization, or cluster-unavailable errors require different handling than version conflicts.

## 17. Spring Data Elasticsearch

Spring Data Elasticsearch provides the `SeqNoPrimaryTerm` record to support optimistic locking for full-update scenarios.

When an entity has a `SeqNoPrimaryTerm` field:

- The value is automatically populated when reading the entity via operations such as get or search.
- If the field holds a valid sequence number and primary term, those values are sent back when indexing the entity.
- If the token pair has changed, the index operation throws `OptimisticLockingFailureException`.
- This field is treated as transient and does not create a corresponding mapping field in Elasticsearch.

Example entity:

```java
@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    private String name;

    private String details;

    private SeqNoPrimaryTerm seqNoPrimaryTerm;

    // getters and setters
}
```

Example service:

```java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product updateDetails(String id, String details) {
        Product product = repository.findById(id)
            .orElseThrow(() -> new NoSuchElementException(id));

        product.setDetails(details);

        // SeqNoPrimaryTerm was populated by Spring Data on read.
        // If the document changed, save may throw
        // OptimisticLockingFailureException.
        return repository.save(product);
    }
}
```

Check exact package names and integration behavior against your version of Spring Data Elasticsearch. Ensure the entity is read from Elasticsearch before saving so the token is populated.

### 17.1. Catching `OptimisticLockingFailureException`

On conflict, the service layer can translate the exception into HTTP 409 for the API or execute a re-read/merge workflow. Never swallow the exception and report success to the user.

### 17.2. Full Updates vs. Partial Updates

`SeqNoPrimaryTerm` supports the flow of reading an entity and reindexing new content. When using partial update or scripted update APIs directly, check whether the API accepts token conditions or retry semantics as required.

## 18. Choosing a Strategy by Business Use Case

| Use case | Recommended strategy | Reason |
| --- | --- | --- |
| User profile editing | `if_seq_no` + `if_primary_term` | Prevents overwriting someone else's changes |
| Product description editing | OCC and field merging | Protects concurrent edits |
| View/like counter increments | Scripted update + `retry_on_conflict` | Relative transformation on latest state |
| Inventory deduction | Script with conditional check and idempotency key | Preserves quantity invariants |
| CDC sync from database | External versioning | Respects source revision order |
| Bulk import | Per-item bulk OCC or external version | Checks each item and ordering |
| Bulk updates by query | Update By Query + conflict handling | Tracks snapshot conflicts |
| Record deletion via UI | Conditional delete | Avoids deleting a modified version |

### 18.1. OCC Only Protects the Conditioned Document

OCC does not automatically enforce invariants spanning multiple documents. For example, transferring funds between two accounts requires updating two documents while keeping the total balance unchanged. Individual conditional writes on each document do not create an atomic transaction across them.

For multi-document invariants, consider storing the aggregate in a single document, using a transactional database as the source of truth, or building a workflow/saga with explicit state and compensation.

### 18.2. Technical Conflicts vs. Business Conflicts

An HTTP 409 tells you the token is stale. The application still has to determine whether two changes can be merged. Two clients editing independent fields can be merged; two clients simultaneously approving and rejecting a request require a business rule to resolve.

## 19. Idempotency and Safe Retries

Retries can occur at multiple layers:

- Internal Elasticsearch retries on version conflict.
- HTTP client retries due to timeout or network errors.
- Message consumer retries after a process restart.
- Users clicking a submit button multiple times.

Each layer has different causes.

### 19.1. Using Idempotency Keys

For business commands such as placing an order or reserving stock, generate a unique request/event ID. Record processed IDs or design event documents so an ID cannot be applied twice.

### 19.2. Distinguishing Timeouts from Conflicts

On a client timeout, you do not know whether the server processed the request. Re-read state or check the idempotency key before resending the command.

When the server returns 409 from OCC, you know the request was not applied under the stale token; re-read and handle against the new state.

### 19.3. Backoff and Load Limiting

When conflicts occur repeatedly on a hot document, immediate retries worsen contention. Use retry caps, jittered backoff, and track conflict rates. If a document becomes a hot spot, consider redesigning the data model or serializing operations through a command processor.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Omitting tokens on read-modify-write | Can overwrite newer changes | Use `if_seq_no` and `if_primary_term` |
| Sending only `if_seq_no` | Missing primary generation | Send both tokens |
| Using `_version` instead of `seq_no`/`primary_term` | Wrong versioning semantics | Use the proper OCC mechanism |
| Manually incrementing `primary_term` | Token no longer reflects the shard | Only use values returned by Elasticsearch |
| Resending stale payload after 409 | Can still overwrite newer changes | Re-read and recompute/merge |
| Using `retry_on_conflict` with unsafe logic | Script may re-apply incorrectly | Only retry transformations with clear semantics |
| Thinking `retry_on_conflict` blocks duplicate HTTP requests | Counters can increment twice | Use an idempotency key |
| Ignoring Bulk `items` | Per-document conflicts missed | Inspect `errors` and each item |
| Treating `conflicts=proceed` as auto-merge | Conflicted documents are skipped | Monitor `version_conflicts` and reprocess |
| Treating Update By Query as a transaction | Partial updates may remain committed | Design batch and failure handling |
| Using `external_gte` carelessly | Different payloads with same version overwrite each other | Only use when source guarantees identical payloads per version |
| Using per-document OCC for multi-document invariants | Does not guarantee business-wide atomicity | Use appropriate aggregates, workflows, or transactions |
| Retrying indefinitely | Amplifies load and never terminates | Cap retries, add backoff, monitor contention |
| Dropping the token after reading via Spring Data | Save skips version verification | Keep `SeqNoPrimaryTerm` on the entity |

## 21. Lab: Reproducing and Preventing Lost Updates

This lab uses a small index and two simulated clients.

### Exercise A — Create the Index and Document

```http
PUT /occ-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "stock": {
        "type": "integer"
      },
      "reserved": {
        "type": "integer"
      }
    }
  }
}

PUT /occ-lab/_doc/item-1
{
  "product_id": "item-1",
  "stock": 10,
  "reserved": 0
}
```

### Exercise B — Read the Same Version

Open two clients A and B. Both read the document:

```http
GET /occ-lab/_doc/item-1
```

Record `_seq_no` and `_primary_term`. Both clients must use this same token pair to simulate reading the same snapshot.

### Exercise C — Write from Client A

Suppose Client A wants to decrease `stock` by 2 units. Replace `SEQ_A` and `TERM_A` with the actual values just read:

```http
PUT /occ-lab/_doc/item-1?if_seq_no=SEQ_A&if_primary_term=TERM_A
{
  "product_id": "item-1",
  "stock": 8,
  "reserved": 0
}
```

Record the response and new token.

### Exercise D — Write from Client B Using the Stale Token

Client B wants to decrease `stock` by 3 units, still using the old token read in Exercise B:

```http
PUT /occ-lab/_doc/item-1?if_seq_no=SEQ_B&if_primary_term=TERM_B
{
  "product_id": "item-1",
  "stock": 7,
  "reserved": 0
}
```

This request must be rejected because Client A modified the document after the shared read. Observe HTTP 409.

### Exercise E — Re-read and Merge

Client B reads the latest document:

```http
GET /occ-lab/_doc/item-1
```

Recompute `stock` from the current value 8, subtracting 3 to get 5. Send a PUT with the newly read token. Verify the final value is 5.

### Exercise F — Test Scripted Increment

Create a counter:

```http
PUT /occ-lab/_doc/counter-1
{
  "count": 0
}
```

Send multiple scripted updates:

```http
POST /occ-lab/_update/counter-1?retry_on_conflict=5
{
  "script": {
    "source": "ctx._source.count += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

Run multiple concurrent requests and observe the result. To test true concurrency, use a client script or load test sending parallel requests; running sequentially in Dev Tools will not create a race condition.

### Exercise G — Test Conditional Delete

Read a document and save its token. Then update the document with another request. Attempt to delete using the old token and verify the conflict.

### Exercise H — Record Results

| Test | Results to record |
| --- | --- |
| Initial token of A/B | `seq_no`, `primary_term` |
| Conditional write by A | HTTP status, new token |
| Write by B with stale token | HTTP 409 |
| Re-read and merge by B | Final `stock` value |
| Concurrent scripted increments | Request count, final `count` |
| Stale conditional delete | HTTP status |
| Bulk item conflict | `errors` and item status |

Record actual responses from the cluster; do not assume fixed sequence numbers across runs.

## 22. Pre-Deployment Checklist

- [ ] Identified which operations risk lost updates.
- [ ] Selected conditional writes for read-modify-write flows.
- [ ] Read and retained both `_seq_no` and `_primary_term`.
- [ ] Used the exact token from the document and index that were read.
- [ ] Used GET when real-time reads by document ID are required.
- [ ] Enabled `seq_no_primary_term` on Search API calls when editing from search hits.
- [ ] Handled HTTP 409 separately from network, mapping, and authorization errors.
- [ ] On conflict, re-read and recomputed changes.
- [ ] Avoided retrying stale payloads with fresh tokens without merging.
- [ ] Used `retry_on_conflict` only for scripts/partial updates that can safely be re-applied.
- [ ] Designed idempotency keys for commands with side effects.
- [ ] Inspected every item in Bulk API responses.
- [ ] Monitored `version_conflicts` in Update By Query.
- [ ] Chose external versioning when the source provides reliable monotonic revisions.
- [ ] Avoided `external_gte` without guaranteeing identical payloads per version.
- [ ] Did not expect single-document OCC to create multi-document transactions.
- [ ] Configured retry limits and backoff.
- [ ] Measured conflict rates and identified hot documents.
- [ ] Verified API/client versions and Spring Data Elasticsearch support.

## 23. Self-Check Questions

1. What is a lost update?
2. Why can two clients read the same value and overwrite each other's results?
3. How does optimistic concurrency control differ from pessimistic locking?
4. Which component assigns sequence numbers?
5. Under what circumstances does the primary term change?
6. Why are both `_seq_no` and `_primary_term` required?
7. Which APIs return the token pair?
8. Which parameter does the Search API use to return tokens per hit?
9. What are `if_seq_no` and `if_primary_term` used for?
10. How does a conditional index differ from a partial update?
11. When does Elasticsearch return HTTP 409?
12. Why should you not resend the old payload after a conflict?
13. How does `retry_on_conflict` differ from client-side OCC?
14. Why are scripted increments suited to internal retries?
15. Does `retry_on_conflict` prevent duplicate HTTP requests?
16. How does the Bulk API express OCC per item?
17. Why must you check `errors` and `items` even when the HTTP status is 200?
18. How does Update By Query use snapshots and versioning?
19. Does `conflicts=proceed` automatically merge documents?
20. How does external versioning protect event ordering?
21. How do `external` and `external_gte` differ?
22. How does Spring Data Elasticsearch use `SeqNoPrimaryTerm`?
23. Why does single-document OCC not guarantee multi-document transactions?
24. How should retries and idempotency be designed?

**Remember:** Lost updates happen when clients write based on stale snapshots. Elasticsearch provides `_seq_no` and `_primary_term` for conditional writes using `if_seq_no` and `if_primary_term`. When tokens do not match, the request receives HTTP 409; the application must re-read and merge or ask for a business decision. `retry_on_conflict` suits update scripts that can safely re-execute, while external versioning fits sources with reliable revisions. Always inspect every Bulk item, design idempotency, and remember that OCC protects individual documents rather than creating multi-document transactions.

## References

- [Optimistic concurrency control — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Update a document — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Bulk API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Update By Query API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update-by-query)
- [Index API and external versioning — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [SeqNoPrimaryTerm — Spring Data Elasticsearch API](https://docs.spring.io/spring-data/elasticsearch/docs/current/api/org/springframework/data/elasticsearch/core/query/SeqNoPrimaryTerm.html)

Some builder names, exception types, and behaviors may vary across versions of the Elasticsearch Java API Client and Spring Data Elasticsearch. Check your project's dependencies before applying integration code.
