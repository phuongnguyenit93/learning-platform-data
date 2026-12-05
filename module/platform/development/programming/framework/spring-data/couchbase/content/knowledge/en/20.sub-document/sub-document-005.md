# Combining Multiple Atomic Changes on the Same Document

## 1. The Problem: One Business Action Often Modifies Multiple Fields

In the **SPRING_DATA_COUCHBASE** module, applications manage Couchbase data through Spring Data document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. When only part of a JSON document needs updating, the Sub-document API lets you send small path-targeted operations. Yet an even more important capability than shrinking payload size is **combining multiple operations into a single atomic mutation on the same document**.

For example, when transitioning an order to shipped status for a carrier, the system must simultaneously:

1. Change `shipping.status` from `PREPARING` to `SHIPPED`.
2. Write `shipping.tracking_code`.
3. Increment `stats.status_transitions`.
4. Append an event to `history`.

If you send four **separate** write commands, the application can fail after the second call: the status is already `SHIPPED` with a tracking code, yet the counter and history remain un-updated. Another client could also read the document in the middle of those writes.

With a single `Collection.mutateIn(id, specs)` call, Couchbase executes **all specs in one atomic mutation scoped to a single document key**. When the request succeeds, the changes commit together. If any mutation spec fails, the request does not commit earlier edits.

**However, distinguish four separate guarantees:**

- **Atomicity:** a single `mutateIn` with multiple specs succeeds or fails as one mutation on the same document.
- **CAS / conditional update:** detects whether the document changed since the application read and validated the precondition.
- **Durability:** how strongly the mutation is persisted/replicated before reporting success.
- **Multi-document transaction:** coordinating changes across multiple document keys, which does not happen automatically just by using `mutateIn`.

This lesson clarifies how to implement, test, and operate these guarantees without attributing capabilities to the Sub-document API that it does not have.

### Learning Objectives

After this lesson, you will be able to:

1. Write a `mutateIn` containing multiple `MutateInSpec`s affecting different JSON paths.
2. Explain single-request atomicity and maximum spec limits.
3. Use `MutateInResult`, CAS, and error contexts to tell whether a mutation occurred.
4. Design conditional updates with `lookupIn` + CAS without confusing them with transactions.
5. Distinguish idempotent operations from `increment`/`arrayAppend`, which can double-apply on retries.
6. Apply expiry/durability, handle errors, and protect invariants.
7. Choose among the Java SDK, Spring Data `CouchbaseTemplate`, repositories, and multi-document transactions.
8. Write integration tests covering success, failure, concurrent writers, and timeout ambiguity.

## 2. Sample Document and Business Invariant

Suppose bucket `shop`, scope `sales`, collection `orders` holds document key `order::1001`:

```json
{
  "_class": "order-document",
  "schema_version": 2,
  "customer_id": "customer::42",
  "shipping": {
    "status": "PREPARING",
    "carrier": "VN-EXPRESS"
  },
  "stats": {
    "status_transitions": 1,
    "views": 24
  },
  "history": [
    {
      "event_id": "evt::created::1001",
      "status": "CREATED",
      "at": "2026-11-20T08:00:00Z"
    }
  ],
  "items": [
    {
      "line_id": "L1",
      "sku": "BOOK-01",
      "qty": 2
    }
  ],
  "currency": "VND",
  "total_minor": 150000
}
```

In this example, the shipping workflow invariant is:

> An order may transition from `PREPARING` to `SHIPPED` only if a valid tracking code is provided; upon success, a corresponding history record must exist and the transition counter must be incremented exactly once.

The four body changes should be treated as **one business action**. However, Couchbase does not automatically validate all of those conditions: the application must verify the prior status, required fields, and caller permissions before writing.

### 2.1. One Mutation Instead of Many Mutations

```mermaid
flowchart TD
    A["Order in PREPARING"] --> B["Application reads status + CAS"]
    B --> C{"Can transition to SHIPPED?"}
    C -->|"No"| D["Return domain error"]
    C -->|"Yes"| E["Single mutateIn with four specs + CAS"]
    E --> F{"Server response?"}
    F -->|"Success"| G["Status, tracking, counter, and history update together"]
    F -->|"Spec error / CAS mismatch"| H["Mutation not committed; handle error and re-read"]
    F -->|"Timeout with unknown outcome"| I["Re-read operation ID / state before retrying"]
```

Key takeaway: `mutateIn` handles **single-document write atomicity**, while status validation and idempotency remain the application's responsibility.

## 3. Preparing the Couchbase Java SDK Collection

Examples use Couchbase Java SDK 3.x. Assume `Cluster` is created by Spring application configuration with proper RBAC and managed lifecycle.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

Collection orders = cluster.bucket("shop")
    .scope("sales")
    .collection("orders");

String orderId = "order::1001";
```

`orders` is `com.couchbase.client.java.Collection`, not `java.util.Collection`.

- Key `order::1001` selects the target document.
- `shipping.status` and `history` are JSON paths inside the body.
- `Collection.mutateIn(...)` is a KV operation, not a SQL++ `UPDATE` query.
- The SDK does not automatically apply Spring Data `@Field` or `CouchbaseCustomConversions`.

Never create a new `Cluster` per request, never embed credentials in source code, and never assume the SDK points to the same collection as another Spring Data repository.

### 3.1. Imports for the Examples

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;
```

Several snippets below are **method bodies** assuming `orders` and `orderId` are in scope. To run standalone, add class declarations, dependency injection, test setup, and cleanup.

## 4. A Single `mutateIn` Combining Four Changes

Suppose the application has verified that:

- The document exists and is currently in `PREPARING`.
- The caller is authorized to execute the state transition.
- Tracking code `VN123456` and event ID `ship::1001::v1` are valid.
- The `history` array exists.
- The `stats.status_transitions` counter is an integer.
- No transition event with the same ID already exists.

After validation, you can send:

```java
JsonObject shippedEvent = JsonObject.create()
    .put("event_id", "ship::1001::v1")
    .put("status", "SHIPPED")
    .put("tracking_code", "VN123456")
    .put("at", "2026-11-25T09:00:00Z");

MutateInResult result = orders.mutateIn(
    "order::1001",
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456"),
        MutateInSpec.increment(
            "stats.status_transitions", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(shippedEvent))
    )
);

long casAfter = result.cas();
```

This code sends **one** mutation request containing **four specs**.

### 4.1. Meaning of Each Spec

| Spec | Action | Why Chosen? |
| --- | --- | --- |
| `replace("shipping.status", "SHIPPED")` | Replaces an existing field | Catches schema bugs if `shipping.status` is missing. |
| `upsert("shipping.tracking_code", "VN123456")` | Creates or replaces the tracking code field | Allows the tracking code not to exist beforehand. |
| `increment("stats.status_transitions", 1)` | Increments counter server-side | Avoids read + add + full-body replace. |
| `arrayAppend("history", List.of(event))` | Appends an object to history | Avoids downloading the whole array just to append. |

Java SDK 3.x signature note: `arrayAppend`/`arrayPrepend`/`arrayInsert` take a list of values (`List<?>`), so pass `List.of(shippedEvent)` rather than assuming a scalar overload.

### 4.2. Resulting Document on Success

For example, the affected fields become:

```json
{
  "shipping": {
    "status": "SHIPPED",
    "carrier": "VN-EXPRESS",
    "tracking_code": "VN123456"
  },
  "stats": {
    "status_transitions": 2,
    "views": 24
  },
  "history": [
    {
      "event_id": "evt::created::1001",
      "status": "CREATED",
      "at": "2026-11-20T08:00:00Z"
    },
    {
      "event_id": "ship::1001::v1",
      "status": "SHIPPED",
      "tracking_code": "VN123456",
      "at": "2026-11-25T09:00:00Z"
    }
  ]
}
```

Fields such as `stats.views`, `shipping.carrier`, and `items` were not resent as a full body. However, the application must still guard the schema and concurrent writers on the same document.

**What the snippet above does not yet guarantee:** if two requests concurrently attempt `PREPARING` → `SHIPPED`, both could append an event and increment the counter twice without CAS/idempotency checks. Atomicity **does not mean** a business action executes only once.

## 5. Why Does Single-Request Atomicity Matter?

### 5.1. Dangerous Scenario with Four Separate Calls

```java
orders.mutateIn(
    orderId,
    List.of(MutateInSpec.replace(
        "shipping.status", "SHIPPED"))
);

orders.mutateIn(
    orderId,
    List.of(MutateInSpec.upsert(
        "shipping.tracking_code", "VN123456"))
);

orders.mutateIn(
    orderId,
    List.of(MutateInSpec.increment(
        "stats.status_transitions", 1))
);

orders.mutateIn(
    orderId,
    List.of(MutateInSpec.arrayAppend(
        "history", List.of(shippedEvent)))
);
```

If a network failure happens after the second call, the document ends up with `SHIPPED` and a tracking code, yet no updated counter or history. Other requests can also observe that intermediate state between writes.

### 5.2. One Request with Multiple Specs

```java
orders.mutateIn(orderId, List.of(
    MutateInSpec.replace("shipping.status", "SHIPPED"),
    MutateInSpec.upsert(
        "shipping.tracking_code", "VN123456"),
    MutateInSpec.increment(
        "stats.status_transitions", 1),
    MutateInSpec.arrayAppend(
        "history", List.of(shippedEvent))
));
```

On success, all specs are applied **together** to one document. If any spec fails because a path is missing, has the wrong type, or unexpectedly already exists, **no partial commit** occurs for that request.

Do not equate atomicity with "no error can ever occur": the application can still receive an exception, and the server may reject the mutation if conditions are unmet or the backend fails. On timeouts, distinguish **unknown outcome** from a server-confirmed failure.

## 6. Multi-Spec Mutation Applies Atomically, Not as a Multi-Document Transaction

Couchbase Sub-document allows sending multiple specs, yet all of them share the same:

- Document key.
- Bucket, scope, and collection configured on the SDK `Collection`.
- Document CAS and expiry.
- Single atomic KV mutation.

| Approach | Atomicity Scope |
| --- | --- |
| One `mutateIn("order::1001", List.of(a,b,c))` | Single document `order::1001`. |
| Two consecutive `mutateIn` calls on the same key | Two independent mutations; no atomicity across requests. |
| One `mutateIn` + a subsequent `repository.save` | Two separate mutations; concurrency must be handled. |
| Two `mutateIn` calls on `order::1001` and `inventory::BOOK-01` | Two documents; no automatic transaction. |
| Couchbase Transaction spanning two mutations | Can provide multi-document atomicity per transaction contract. |
| One SQL++ UPDATE affecting many rows | Does not automatically provide strong multi-document transactions. |

The Sub-document API has no syntax to "mutate `order::1001` and `inventory::BOOK-01` inside one `mutateIn`." If an action must deduct inventory and update an order under a cross-document invariant, evaluate Couchbase transactions, conditional locks/updates, or an event-driven design with reconciliation.

### 6.1. Spec Limits

Per Couchbase Sub-document API / Java SDK 3.x documentation, a single request allows at most **16 specs**. Never pack 50 operations into one `mutateIn` expecting the SDK to split them into multiple requests while keeping atomicity. If you exceed the limit:

1. Check whether the document/schema can be redesigned or an object update intentionally grouped.
2. Split into independent operations **only when** business rules tolerate partial progress.
3. If partial progress is unacceptable, choose another consistency/transaction strategy instead of pretending separate requests remain atomic.

Path length, depth, body size, and type-compatibility limits must also be verified on your deployed SDK/server.

## 7. One Failing Spec Fails the Entire Mutation

Example intentionally sending a spec guaranteed to fail: `shipping.status` already exists, yet `insert` is used.

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456"),
        MutateInSpec.insert(
            "shipping.status", "SHIPPED"),
        MutateInSpec.increment(
            "stats.status_transitions", 1)
    )
);
```

`insert("shipping.status", ...)` fails because the path already exists. Even though `upsert` precedes it in the list, the server **does not commit** the tracking code separately when the multi-spec mutation is rejected.

### 7.1. Common Error Causes

| Error | Example | Expectation |
| --- | --- | --- |
| `PathExists` | `insert` on an existing field | Multi-spec request fails; does not overwrite. |
| `PathNotFound` | `replace` on a missing field | Does not create the field when contract requires it. |
| `PathMismatch` | `history` is an object while calling `arrayAppend` | Detects schema type mismatch. |
| Path invalid | Invalid syntax or invalid array index | Mutation is not committed. |
| Counter type mismatch | `stats.status_transitions` is a string | Does not arbitrarily coerce strings to numbers. |
| CAS mismatch | Document modified after client read | Does not commit mutation on stale version. |
| Missing document | Key `order::404` does not exist | Handle not found or intentional store semantics. |
| Unsupported JSON value | Non-serializable Java object | Fix serializer/contract; never guess data. |
| Durability unavailable | Cluster cannot satisfy durability level | Distinguish from validation/path errors. |

Exact exception/cause types depend on SDK version and unwrapping across sync, async, or reactive calls; test with your real dependency. `MultiMutationException` or error context may reveal the failing spec, yet applications should not hard-code a single exception name for every case.

### 7.2. How to Test Atomic Failure

Integration tests should:

1. Insert the initial fixture document.
2. Snapshot the fields about to be modified.
3. Send a multi-spec mutation containing one invalid spec.
4. Confirm the API throws/errors.
5. Re-read the document via KV `get`/`lookupIn`.
6. Assert **none of the changes** were partially committed.

Checking post-failure state is stronger than only asserting `assertThrows(...)`, because it directly verifies the central invariant of this lesson.

## 8. Spec Ordering and Overlapping Paths

A multi-spec list is **ordered**, yet you should not turn it into a complex migration script with subtle dependencies. For example:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.remove("shipping"),
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);
```

In this snippet, the second spec depends on a parent just removed. The request risks failing with path mismatch/not found. For deep structures, ordering and parent/child interactions can affect semantics and errors, so **never rely on untested assumptions** about how the server restructures JSON mid-request.

Recommendations:

- Prefer specs targeting **non-conflicting leaf paths** whenever possible.
- When replacing an entire object, perform a single validated object `replace` instead of mixing contradictory child edits in the same request.
- Avoid opposing operations on the same path (`insert` then `remove`; `remove` parent then `upsert` child) merely to save one request.
- For schema migrations, verify before/after JSON in integration tests and protect with CAS.

### 8.1. Creating Parent Paths When Needed

If `shipping.tracking` does not exist yet, writing `shipping.tracking.code` may require:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking.code", "VN123456")
            .createPath()
    )
);
```

`createPath()` creates intermediate JSON objects when appropriate. It **does not** convert an existing string/number parent into an object, and it is not a tool to resolve arbitrary V1/V2 schema differences.

Never enable `createPath()` blindly: a typo like `shipping.trakcing.code` will silently create a wrong JSON branch while the request succeeds.

## 9. Using `MutateInResult` Correctly

After a successful mutation:

```java
MutateInResult result = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.increment(
            "stats.status_transitions", 1)
    )
);

long newTransitions = result.contentAs(1, Long.class);
long newCas = result.cas();
```

Here the counter is the **second spec**, so `contentAs(1, Long.class)` retrieves the post-increment counter value.

`MutateInResult.contentAs(index, type)` uses the **spec index**, not a JSON array index. Do not expect an ordinary `replace` to return the field value like `lookupIn`.

`result.cas()` is the document's CAS **after the mutation**, useful for subsequent conditional writes tied to that version. It is not the application's schema version. Another mutation later will change CAS again.

### 9.1. Which Values Need Re-Reading?

- If the value was a literal you just sent and the request succeeded, the application already knows what it wrote.
- If you need the updated count, counter specs return the post-mutation value.
- If you must confirm unrelated fields stayed untouched, read raw JSON in tests.
- If you want to use the new state for another business decision, consider reading again by key/CAS rather than assuming no writer interleaved.

## 10. Atomicity Does Not Validate Business Conditions

A syntactically valid multi-spec request can still violate business rules:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "DELIVERED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", "")
    )
);
```

Couchbase updates both JSON paths **atomically**, yet has no knowledge that `DELIVERED` requires a non-empty tracking code or that the prior status had to be `SHIPPED`.

### 10.1. Three Layers Required in Every Use Case

1. **Authorization:** is the actor allowed to update this order in this tenant/collection?
2. **Domain validation:** are the prior status, new status, tracking code, event ID, and invariants valid?
3. **Atomic persistence:** send related updates in one `mutateIn`, accompanied by CAS when validation depends on a snapshot.

Without the second layer, atomicity only ensures that **multiple invalid edits** commit together.

### 10.2. Do Not Turn Sub-document into a Shortcut Bypassing Entity Callbacks

Spring Data repositories can leverage domain methods, Bean Validation, or entity callbacks/auditing. Raw Java SDK `mutateIn` **does not invoke** any of those. If a workflow needs domain-layer auditing, the service must add it explicitly or use a repository/template configured for that behavior.

## 11. `lookupIn` + CAS: Safe Conditional Updates

To transition only `PREPARING` → `SHIPPED`, the application must know the current status. `lookupIn` retrieves that single field and CAS without fetching the entire body.

```java
LookupInResult before = orders.lookupIn(
    orderId,
    List.of(
        LookupInSpec.get("shipping.status")
    )
);

String currentStatus =
    before.contentAs(0, String.class);

if (!"PREPARING".equals(currentStatus)) {
    throw new IllegalStateException(
        "Order is not ready to ship");
}

long expectedCas = before.cas();
```

Then send **all specs** with CAS:

```java
JsonObject event = JsonObject.create()
    .put("event_id", "ship::1001::v1")
    .put("status", "SHIPPED")
    .put("tracking_code", "VN123456")
    .put("at", "2026-11-25T09:00:00Z");

MutateInResult result = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456"),
        MutateInSpec.increment(
            "stats.status_transitions", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event))
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

If another writer updates the document after `lookupIn`, a CAS mismatch rejects the request rather than mutating based on stale state.

### 11.1. CAS Belongs to the Entire Document, Not Only `shipping.status`

Another writer merely incrementing `stats.views` changes CAS and can trigger a conflict on the shipping transition. That is the trade-off of optimistic concurrency: protecting **the full document snapshot**, occasionally requiring retries under hot-key contention.

If a workflow only increments an independent counter without depending on prior state, you may not need read + CAS for the counter. For conditional state transitions, however, CAS prevents overwriting from a stale snapshot.

### 11.2. CAS Retries Must Re-Check Domain Rules

Proper retry flow:

1. Catch `CasMismatchException` or equivalent error.
2. Re-read status and decision-relevant fields via `lookupIn`.
3. Check whether `status` is still `PREPARING` or already `SHIPPED`.
4. Check whether the event ID was already applied.
5. If still valid, build a new request with the fresh CAS.
6. Stop after bounded retries/backoff and return a conflict when state is no longer eligible.

Never swap only the old CAS for the new CAS and resend an `arrayAppend` or `increment` **without checking whether an earlier request or another writer already applied the mutation**.

## 12. Preventing Duplicate Updates When Requests Timeout

This bug is subtler than `PathNotFound`.

Suppose a client sends a multi-spec mutation, the server applies it, and the network response is lost. The client sees a timeout and cannot tell whether:

- The mutation never reached the server.
- The mutation was processed and failed.
- The mutation committed successfully and only the response was lost.

If you blindly retry **the same specs**:

- `replace("shipping.status","SHIPPED")` may run again, usually keeping the same value.
- `increment("stats.status_transitions",1)` can **increment a second time**.
- `arrayAppend("history",List.of(event))` can **append a duplicate event**.

An atomic request does not mean retrying that request gives exactly-once semantics.

### 12.1. Classifying Idempotency

| Operation | Is Retrying with Same Input Likely Idempotent? | Warning |
| --- | --- | --- |
| `replace("shipping.status","SHIPPED")` | Usually produces the same value | CAS, callbacks, auditing, and side effects still apply. |
| `upsert("shipping.tracking_code","VN123456")` | Usually same JSON value | Does not guarantee the application workflow runs only once. |
| `remove("shipping.optional_field")` | Not inherently idempotent | Second attempt may hit `PathNotFound`; handle per contract. |
| `insert("shipping.tracking_code",...)` | Second attempt fails due to existence | Can serve as a guard in a consistent design, though content must be verified. |
| `increment("stats.status_transitions",1)` | **No** | Two successful retries increment by two. |
| `arrayAppend("history",List.of(event))` | **No** | Retry can append a duplicate event. |
| `arrayAddUnique("tags",tag)` | Limits duplicate primitives per SDK semantics | Does not make other specs in the request exactly-once. |

### 12.2. Using an Operation ID and Same-Document Check

A simple pattern sets `shipping.last_transition_id` inside **the same multi-spec mutation**:

```java
String operationId = "ship::1001::v1";

orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.last_transition_id", operationId),
        MutateInSpec.increment(
            "stats.status_transitions", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event))
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

Because `last_transition_id` and counter/history belong to **the same atomic mutation**, after a timeout the application can read the status and marker to see whether the operation already applied. Still, a single marker field is **not enough** for every case:

- If subsequent operations overwrite `last_transition_id`, the older marker disappears.
- If two requests carrying the same operation ID check state before writing, CAS/conditional updates are needed to avoid races.
- If long-term proof of processing is needed, use a dedicated log/ledger event document with a deterministic key, though touching multiple documents requires transactions or a reconciliation strategy.
- Event IDs and markers must be deterministic, validated, and checked before permitting retries.

**Note:** a `mutateIn` with a marker and CAS does not automatically provide system-wide exactly-once execution, especially when the action also calls external shipping providers or writes multiple documents. It is one building block of an idempotency design.

### 12.3. Timeouts Should Be Recorded as “Outcome Unknown”

When the SDK reports a timeout or lost connection, the application should neither immediately declare "the mutation definitely failed" nor report "success" without proof. For sensitive operations:

1. Re-read the document by key.
2. Check the marker, event ID, state, and CAS.
3. Verify whether all intended effects are present.
4. Retry only if you can prove the operation did not run or the retry is idempotent.
5. Use `PENDING`/`UNKNOWN` workflow states and reconciliation when needed.

## 13. Does Document-Level Atomicity Solve Concurrency?

Two independent requests can still execute close together:

```text
Client A: PREPARING → SHIPPED, append event A
Client B: PREPARING → CANCELLED, append event B
```

Without CAS state checks, both multi-spec requests can execute sequentially—each atomic—resulting in an illegal business state transition (for example, `CANCELLED` after `SHIPPED`).

**Per-request atomicity does not enforce the application-level precondition “transition only if prior status equals X.”**

Options include:

- `lookupIn` + CAS as in Section 11.
- A mutation API with suitable conditional semantics if the framework/server offers the exact condition needed.
- Reading/writing the full entity with `@Version` via repository when the domain aggregate is needed.
- Couchbase transactions or another workflow architecture for multi-document invariants.

### 13.1. CAS Does Not Break Multi-Spec Atomicity

When sending a `mutateIn` with `cas(expectedCas)`, all specs still belong to **one mutation**. On CAS mismatch, the entire request is rejected before commit; the status spec is never rejected while the increment spec succeeds.

### 13.2. Hot Documents

If `stats.views` is incremented very frequently on the same document as `shipping.status`, every increment changes CAS and raises conflict rates on the shipping workflow. When this becomes a real bottleneck:

- Consider splitting the view counter into a separate document if eventual consistency is acceptable.
- Keep the shipping workflow on the aggregate with CAS.
- Weigh transaction/denormalization costs if multiple documents share invariants.
- Never split documents solely to avoid conflicts at the expense of breaking true atomicity requirements.

This is a data-modeling trade-off, not an API bug.

## 14. Array Operations in Multi-Spec: Subtle Pitfalls

In Java SDK 3.x:

```java
MutateInSpec.arrayAppend(
    "history", List.of(event))
```

appends one or more values to an existing array. Its semantics differ from:

```java
MutateInSpec.replace(
    "history", newHistoryArray)
```

The first appends on the server without resending the whole array. The second replaces the entire array value; if `newHistoryArray` was constructed from a stale snapshot, it can wipe out events added by another writer.

### 14.1. Array Elements Lack Stable Identity

`history[0]` is a position, not an event ID. If another writer inserts or removes at the front, indexes shift. When updating an object inside `items` by `line_id`, read the IDs and CAS or switch to a keyed-object / document-per-item model.

### 14.2. Unbounded Array Growth

Appending lots of history into one document makes the body grow steadily, increasing `get` cost, index maintenance, and risk of hitting document size limits or hot-key issues. For long-term audits, consider:

- Keeping only recent events on the aggregate while storing full history in separate documents.
- Keyed event documents by operation ID with dedicated uniqueness and retention policies.
- Writing event and order inside a transaction when multi-document atomicity is required.
- Using an outbox and reconciliation when eventual consistency applies.

An `arrayAppend` inside `mutateIn` does not replace an independently guaranteed audit/ledger system.

## 15. Which Changes Should Be Combined Into One Request?

Combine specs when they form **one logical change** and exposing only a subset of fields would leave an inconsistent state.

| Case | Combine? | Why |
| --- | --- | --- |
| Update status, tracking code, and a history record | Yes, when in the same document and required by invariants | Prevents status changing without tracking/history. |
| Increment views and likes from one single action | Possible, if sharing business meaning | Server updates in one mutation. |
| Add secondary address and switch default address ID | Yes, if in the same document | Avoids pointing default to a non-existent address. |
| Remove V1 field, create V2 field, and bump schema version | Possible, with migration/CAS tests | Prevents mixed schema between writes. |
| Update profile name and increment an unrelated metric | Optional / avoid forcing | Combining adds unnecessary CAS coupling/contention. |
| Update order and deduct inventory in another document | Cannot be solved by one `mutateIn` | Requires multi-document consistency. |
| Send email after updating order | Not a JSON mutation | Requires outbox/idempotency/external effect handling. |

Avoid combining specs just to "save a request" when operations belong to unrelated use cases. The more specs bundled into one mutation, the greater the chance one bad spec fails all of them, and unrelated fields become coupled via CAS.

## 16. TTL/Expiry with Multi-Spec Mutations

TTL is document metadata, **not** a JSON field like `shipping.expires_at`. A mutation can set a new expiry or request preserving the existing expiry via SDK options.

Example preserving existing expiry:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456")
    ),
    MutateInOptions.mutateInOptions()
        .preserveExpiry(true)
);
```

If business rules intentionally set a new TTL:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456")
    ),
    MutateInOptions.mutateInOptions()
        .expiry(Duration.ofHours(6))
);
```

The two policies serve different goals; do not mix `expiry` and `preserveExpiry` contradictorily. Verify exact behavior for your SDK/server version and bucket max TTL.

### 16.1. Do Not Accidentally Shorten Retention on Critical Records

Orders and reconciliation records may require long-term retention while sessions/caches use short expiries. Copy-pasting `expiry(Duration.ofHours(6))` from cache code into an order mutation could delete critical business records after 6 hours.

Expiry does not affect spec atomicity; it governs document **lifecycle**. Test TTL before and after mutations in an isolated environment.

## 17. Durability: A Different Guarantee from Atomicity

The Java SDK lets you choose mutation durability depending on cluster and version:

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

MutateInResult result = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456")
    ),
    MutateInOptions.mutateInOptions()
        .durability(DurabilityLevel.MAJORITY)
);
```

`MAJORITY` is an example of a durable write level when supported by the cluster. Stronger levels increase latency and can affect availability if the topology cannot satisfy them. Do not enable the strictest durability unconditionally when the workload does not require it.

| Guarantee | Question It Answers |
| --- | --- |
| Atomicity | Does one multi-spec `mutateIn` commit all changes in a single document together? |
| CAS | Has the document changed since the application read and checked preconditions? |
| Durability | How strongly is the mutation persisted/replicated before acknowledgment? |
| Query consistency | Do SQL++/GSI queries observe the mutation at query time? |
| Multi-document transaction | Must multiple documents commit as a single business unit? |
| Idempotency | Can retrying the same command be applied twice? |

Atomicity, durability, and idempotency are frequently confused in workflows with counters and array logs. They address **distinct failure modes**.

## 18. Reactive API: Still One Atomic Mutation, Asynchronous I/O

The Couchbase Java SDK exposes `reactive().mutateIn` via Project Reactor. Using `orders` declared earlier:

```java
import reactor.core.publisher.Mono;

Mono<MutateInResult> mutation =
    orders.reactive().mutateIn(
        orderId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED"),
            MutateInSpec.upsert(
                "shipping.tracking_code", "VN123456"),
            MutateInSpec.increment(
                "stats.status_transitions", 1)
        )
    );
```

Creating the `Mono` does not immediately execute the request; it must be subscribed to/verified according to the reactive lifecycle. Once executed, the server still applies the specs atomically **on the same document**.

### 18.1. Reactive Testing

```java
import reactor.test.StepVerifier;

StepVerifier.create(mutation)
    .assertNext(result -> {
        long count = result.contentAs(2, Long.class);
        assert count >= 1;
    })
    .verifyComplete();
```

The counter is the **third spec**, hence `contentAs(2, Long.class)`. In real tests, assert the exact expected fixture value (such as `2L`) rather than a loose inequality that can mask bugs.

### 18.2. Reactor Does Not Create Transactions Across Monos

Example:

```java
Mono<Void> flow = orders.reactive().mutateIn(
    "order::1001", orderSpecs
).then(
    inventory.reactive().mutateIn(
        "inventory::BOOK-01", inventorySpecs
    )
).then();
```

Chaining `then` only defines execution ordering between publishers. It **does not turn two mutations on two keys into a transaction**. If the first mutation succeeds and the second fails, no automatic rollback occurs. Multi-document consistency requires transactions or compensating events.

### 18.3. Never Block the Event Loop

Do not call blocking `orders.mutateIn(...)` on an event-loop thread just because it is wrapped in `Mono.fromCallable(...)` without proper schedulers. In reactive applications, prefer `orders.reactive().mutateIn(...)`. Choosing reactive does not alter JSON paths, CAS, or atomicity limits.

## 19. Async SDK with `CompletableFuture`

If the application uses `CompletableFuture` instead of Reactor:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<MutateInResult> future =
    orders.async().mutateIn(
        orderId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED"),
            MutateInSpec.upsert(
                "shipping.tracking_code", "VN123456")
        )
    );

CompletableFuture<Long> casFuture =
    future.thenApply(MutateInResult::cas);
```

`CompletableFuture` manages completion and error signals. It does not create transactions across futures; combining them with `allOf` or `thenCompose` does not create a joint commit when each future sends a separate KV mutation.

When a future fails, inspect the root cause (often wrapped in `CompletionException`) to distinguish CAS conflicts, path mismatches, timeouts, and permission errors rather than retrying everything identically.

## 20. Coordinating with Spring Data `CouchbaseTemplate`

Depending on version, Spring Data Couchbase offers a fluent mutation-by-ID API. Starting in Spring Data Couchbase 5.1, documentation describes `mutateInById` with path operations:

- `withInsertPaths(...)`
- `withUpsertPaths(...)`
- `withReplacePaths(...)`
- `withRemovePaths(...)`

Example for a matching entity:

```java
couchbaseTemplate.mutateInById(OrderDocument.class)
    .withReplacePaths("shipping.status")
    .withUpsertPaths("shipping.tracking_code")
    .one(orderPatch);
```

Here `orderPatch` is an entity carrying the ID and the property values Template needs to build the mutation. Exact API behavior, method chaining, and CAS usage must be **verified against your resolved Spring Data Couchbase version**.

### 20.1. Template Does Not Necessarily Expose Every SDK Spec

Do not assume fluent `withIncrementPaths`, `withArrayAppendPaths`, or `lookupInById` exist merely because the Java SDK supports those operations.

For combining **replace + upsert + increment + array append** as in our running example, Java SDK `Collection.mutateIn` is the clear choice when the current Template version does not expose all required specs. If you split them across Template and SDK in **two requests**, never claim all four changes remain jointly atomic.

**Rule:** if an invariant requires all four changes to apply atomically on one document, put them into **one request** that natively supports all four specs.

### 20.2. Spring Data Mapping Does Not Run Automatically in Raw SDK Calls

`OrderDocument` may use:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {

    @Id
    private String id;

    @Field("shipping")
    private Shipping shipping;

    @Version
    private Long version;

    // Other application fields/constructors/accessors.
}
```

SDK `mutateIn` does not automatically invoke:

- `@Field` to translate Java property names to JSON paths.
- `@TypeAlias` to map class discriminators.
- `CouchbaseCustomConversions` to encode value objects.
- Spring Data auditing callbacks or domain validation.
- `@Version` to read CAS from a Java entity.

When CAS is needed, the SDK must receive it via `MutateInOptions.cas(expectedCas)`. If repositories also modify the same document, `@Version` on the entity helps catch stale entities after an SDK mutation, provided it is tested for your version and config.

### 20.3. JSON Paths Must Match the Storage Contract

If the Java property is `trackingCode` with `@Field("tracking_code")`, the SDK path must be `shipping.tracking_code`. Mutating `shipping.trackingCode` can create a duplicate field or fail, and Spring Data readers will miss the intended value.

If a custom converter serializes an object as a string, you cannot call `replace("money.amountMinor",...)` when the stored JSON keeps `money` as a scalar. Combining specs does not fix a schema mismatch.

## 21. When Should You Use a Full-Entity Repository Instead of `mutateIn`?

For aggregates with complex domain methods, it can be simpler and safer to:

1. Load the full entity via repository.
2. Run validated domain methods.
3. Save with `@Version` optimistic locking.

For example, `order.ship(tracking)` may check line items, payment, cancellation, stock, carrier rules, and domain events. Multi-path subdocument is only a **write mechanism**, not a replacement for the domain model.

Still, full-entity saves can:

- Transfer more JSON over the wire.
- Incur higher serialization/deserialization cost.
- Risk lost updates if CAS is omitted.
- Overwrite unrelated fields from an old snapshot if concurrency is unguarded.

Choose based on aggregate size, update frequency, invariants, and error handling—not just lines of code.

## 22. When a Workflow Spans Multiple Documents

For example, transitioning to `SHIPPED` might also require:

- Deducting stock in `inventory::BOOK-01`.
- Adding a shipping record `shipment::1001`.
- Updating payment hold in `payment::1001`.

That involves at least four document keys. A single `mutateIn("order::1001",...)` only guarantees atomicity **inside the order document**.

### 22.1. Transactions

If all documents must commit or roll back as one unit, evaluate Couchbase transactions compatible with your SDK/framework/server, along with their overhead and version constraints. Transaction flows must be designed with the transaction API, not by placing multiple `mutateIn` calls inside one Java method.

### 22.2. Outbox and Eventual Consistency

When multiple services or external systems cannot share one transaction, you can use:

- An atomic state transition plus an outbox marker inside the order document.
- A worker consuming markers and applying side effects keyed by event ID.
- Idempotency keys for every consumer.
- Retries, reconciliation, and tracking states.
- Monitoring for stuck or duplicate operations.

Appending an event to `history` is useful, yet insufficient as a system-wide outbox without consumption, retention, and idempotency mechanisms.

## 23. SQL++ and GSI After Multi-Spec Mutations

Sub-document modifies the JSON body via KV. If SQL++ indexes cover `shipping.status` or `shipping.tracking_code`, the corresponding GSIs will update. However, a SQL++ query immediately after a mutation may not observe the update yet unless scan consistency requires read-after-write.

Example:

```sql
SELECT META(o).id AS orderId,
       o.shipping.status,
       o.shipping.tracking_code
FROM `shop`.`sales`.`orders` AS o
WHERE o.shipping.status = "SHIPPED";
```

Illustrative index:

```sql
CREATE INDEX ix_orders_ship_status
ON `shop`.`sales`.`orders`(
    shipping.status,
    shipping.tracking_code
);
```

Never use a SQL++ query missing a document as proof that `mutateIn` updated the wrong path. To debug:

1. Run `lookupIn` or KV `get` by key `order::1001`.
2. Inspect the modified raw JSON paths.
3. Run SQL++ with appropriate query consistency if immediate visibility is needed.
4. Inspect `EXPLAIN` to confirm which index/predicate the query uses.
5. Verify field names, types, enum values, and schema version.

### 23.1. `mutateIn` by Key Works Even Without GSI

`Collection.mutateIn(id, specs)` already knows the key and does not need secondary indexes to locate the document. Indexes only serve queries/reporting by field values. Still, the number of affected indexes influences post-mutation maintenance cost regardless of small Sub-document payloads.

## 24. Schema Evolution: Updating Multiple Fields Together

Suppose V1 is:

```json
{
  "shippingStatus": "PREPARING",
  "trackingCode": "VN123456",
  "schema_version": 1
}
```

V2 is:

```json
{
  "shipping": {
    "status": "PREPARING",
    "tracking_code": "VN123456"
  },
  "schema_version": 2
}
```

Migrating **one document** can use specs to create the new JSON structure, delete V1 fields, and bump `schema_version` in the same request. You still need to:

- Read V1 and its actual values.
- Distinguish missing, null, and broken schemas.
- Confirm parent `shipping` exists with the right type or handle creation.
- Supply CAS to prevent concurrent overwrites.
- Keep spec count within limits.
- Test spec ordering and parent-child conflicts.
- Verify raw JSON, repository readers, and SQL++ queries/indexes post-migration.

The snippet below **assumes** parent `shipping` already exists as an object, both V1 fields exist, and `schema_version` exists:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.status", oldStatus),
        MutateInSpec.upsert(
            "shipping.tracking_code", oldTracking),
        MutateInSpec.remove("shippingStatus"),
        MutateInSpec.remove("trackingCode"),
        MutateInSpec.replace(
            "schema_version", 2)
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
);
```

If `shipping` is missing, design `createPath()` and shape validation. If both V1 and V2 fields exist with conflicting values, never pick arbitrarily. If an expected V1 field is missing when calling `remove`, the entire mutation fails; establish a policy for historical data.

### 24.1. Atomic Migration in One Document Does Not Mean the Whole Collection Is Migrated

Each request converts one document; backfill finishes across documents at different times. During rollout, the collection contains mixed V1/V2 schemas. Queries and readers must tolerate the transition period or follow a structured rollout/backfill plan.

`schema_version` is an application field, not CAS. Updating `schema_version` inside a mutation does not replace CAS-based conditional writes.

## 25. Operational Observability and Performance

Sub-document cuts body transfer size when modifying a few paths, yet it is not guaranteed to beat full saves in every scenario.

Measure these metrics:

| Metric | Why It Matters |
| --- | --- |
| p50/p95/p99 `mutateIn` latency | Surfaces tail latency, durability, and hot-key impact. |
| Specs per request | Tracks mutation size relative to the 16-spec limit. |
| Request/response bytes | Quantifies payload savings. |
| CAS conflict rate | Measures whole-document contention. |
| Path errors and schema versions | Surfaces historical data or off-contract producers. |
| Ambiguous timeouts | Evaluates reconciliation, idempotency, and retry health. |
| Duplicate event IDs | Detects double-applied appends. |
| Counter anomalies | Detects double increments or out-of-range values. |
| TTL anomalies | Protects retention policies. |
| GSI query latency/visibility | Separates query consistency from KV mutations. |
| Durability failures | Monitors cluster topology and SLA health. |
| Reactive cancellations/errors | Prevents dropped publisher errors or unintended retries. |

Never log full bodies containing customer data or secrets. When diagnosing, log document ID, operation ID, **whitelisted paths**, error category, CAS/correlation ID, and schema version when appropriate.

### 25.1. If Conflicts Are Too High

You can split a hot document into separate documents with different lifecycles—for instance, order core vs. view counter. The trade-off is losing shared atomicity across those keys. Decide based on invariants and workload rather than blindly chasing "fewer CAS conflicts at any cost."

## 26. Security: Combining Specs Does Not Make Them Safer

An unrestricted API:

```java
// Do not ship to production if clients can pick arbitrary paths:
List<MutateInSpec> specs = userSuppliedSpecs;
orders.mutateIn(orderId, specs);
```

can allow clients to tamper with `total_minor`, `currency`, `_class`, `schema_version`, `shipping.status`, or authorization fields.

Replace it with a typed service/adapter:

```java
public interface ShippingTransitionStore {
    void markShipped(
        String orderId,
        String trackingCode,
        String operationId
    );
}
```

Inside the implementation:

1. Authenticate the actor and verify permissions on the order.
2. Validate tracking code and event ID.
3. Read state and CAS.
4. Check valid state transitions and idempotency.
5. Build a **fixed set of specs** for the use case.
6. Execute one `mutateIn` with CAS.
7. Handle conflicts/timeouts and record audit logs.

RBAC permissions on a collection control data-service access at the collection level; they do not distinguish an actor permitted to edit `shipping.status` from one forbidden to edit `total_minor`. Business-level authorization must live in the application.

## 27. Debugging Workflow When a Multi-Spec Update Fails

A practical checklist:

1. **Verify bucket/scope/collection and key**: which document was targeted?
2. **Read raw JSON** at parent paths: are `shipping`, `stats`, and `history` the expected types?
3. **Check spec index**: which spec is `replace`, `increment`, `arrayAppend`; which path failed?
4. **Confirm type/missing/null**: does the field actually match the contract?
5. **Inspect exception/cause/error context**: path not found, exists, mismatch, CAS, timeout, permissions, durability?
6. **Classify known vs. ambiguous outcomes**: never blindly retry side effects after timeouts.
7. **Inspect CAS and markers** if the workflow depends on state/version/idempotency.
8. **Check TTL** and durability options if configured.
9. **Compare with Spring Data mapping**: `@Field`, converters, and `@Version` when reading/writing via repositories.
10. **Compare SQL++/GSI with KV**: check consistency and indexes.
11. **Add a regression test** for the exact fixture and error case encountered.

### 27.1. Symptom Table

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Counter did not increment, status did not change either | Another spec failed, aborting the whole request | Inspect failing spec and raw body. |
| Status changed, history missing | Logic uses multiple requests instead of one `mutateIn` | Combine specs in one mutation on the same key. |
| State transitioned twice | Missing CAS/idempotency | Operation ID, readback, and conditional write. |
| Timeout retry created 2 events | `arrayAppend` is not idempotent | Read back marker/event IDs before retrying. |
| `arrayAppend` fails to compile | SDK version expects `List<?>` | Pass `List.of(event)` and verify Javadoc. |
| `history` is an object instead of an array | Path mismatch | Migrate/validate schema. |
| CAS conflict when only views changed | CAS covers the whole document | Re-read, retry conditionally, or split hot counter. |
| Unintended TTL reset | Mutation options/defaults unverified | Use `preserveExpiry` or explicit policy; test expiry. |
| SQL++ does not see new status | Query consistency / GSI lag | KV lookup, index status, scan consistency. |
| Repository reader fails after SDK patch | Bypassed Spring Data mapping/converters | Check JSON names/types and type hints. |
| Reactive result never arrives | Publisher not subscribed/verified | Test completion/errors with `StepVerifier`. |
| Two documents out of sync | Multi-spec atomicity is single-key only | Transactions/outbox/reconciliation. |

## 28. Automated Testing: Fixtures and Critical Cases

### 28.1. Creating a Fixture in a Test Collection

Use key `order::subdoc::test-005` without touching production data:

```java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String id = "order::subdoc::test-005";

JsonObject initial = JsonObject.create()
    .put("shipping", JsonObject.create()
        .put("status", "PREPARING")
        .put("carrier", "VN-EXPRESS"))
    .put("stats", JsonObject.create()
        .put("status_transitions", 1)
        .put("views", 24))
    .put("history", JsonArray.from(
        JsonObject.create()
            .put("event_id", "evt::created::1001")
            .put("status", "CREATED")))
    .put("schema_version", 2);

orders.insert(id, initial);
```

Test setup must ensure the key does not exist yet, or use a unique key per test and clean up afterward.

### 28.2. Testing Multi-Spec Success

```java
JsonObject event = JsonObject.create()
    .put("event_id", "ship::test::1")
    .put("status", "SHIPPED");

MutateInResult result = orders.mutateIn(
    id,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", "VN123456"),
        MutateInSpec.increment(
            "stats.status_transitions", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event))
    )
);

long newTransitions =
    result.contentAs(2, Long.class);

assert newTransitions == 2L;
```

Read back:

```java
LookupInResult after = orders.lookupIn(
    id,
    List.of(
        LookupInSpec.get("shipping.status"),
        LookupInSpec.get("shipping.tracking_code"),
        LookupInSpec.get("stats.status_transitions"),
        LookupInSpec.count("history"),
        LookupInSpec.get("stats.views")
    )
);

assert "SHIPPED".equals(
    after.contentAs(0, String.class));
assert "VN123456".equals(
    after.contentAs(1, String.class));
assert after.contentAs(2, Long.class) == 2L;
assert after.contentAs(3, Integer.class) == 2;
assert after.contentAs(4, Integer.class) == 24;
```

These statements belong inside a test method; include proper imports/setup, and pick `Integer.class` or `Long.class` matching your project's actual SDK serializer/number mapping.

### 28.3. Testing Rollback When One Spec Fails

Initialize a **fresh fixture in PREPARING status**, then:

```java
orders.mutateIn(
    id,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.insert(
            "shipping.status", "DUPLICATE"),
        MutateInSpec.increment(
            "stats.status_transitions", 1)
    )
);
```

This call is expected to fail because `insert` targets an existing field. After catching the exception in the test:

- `shipping.status` remains `PREPARING`.
- `stats.status_transitions` remains `1`.
- No new event was appended.

**Important:** do not run this test on the fixture already mutated to `SHIPPED` in `28.2` and assert initial state. Each test needs isolated setup or fixture reset between cases.

### 28.4. Testing Stale CAS

1. Request A calls `lookupIn` to get status and `casA`.
2. Request B mutates another path, changing CAS.
3. Request A sends the multi-spec mutation with `.cas(casA)`.
4. Confirm A hits a conflict and updates none of the specs.
5. Re-read, re-evaluate domain logic, and retry if eligible.

### 28.5. Testing Idempotency and Ambiguous Outcomes

- Send the same `operationId` twice under the use case logic.
- Confirm that if the first request completed, the second neither increments the counter nor appends the event again.
- Simulate a timeout/failure response post-mutation at the adapter/test-double layer; reconcile against the marker in Couchbase.
- Confirm retry behavior of `replace` differs semantically from `increment`/`arrayAppend`.
- Verify the operation ID storage policy: can another command overwrite the marker?

**Never** assume two identical SDK `mutateIn` calls are naturally idempotent; build deduplication logic in the application.

## 29. Minimum Test Matrix

| Group | Scenario | Expectation |
| --- | --- | --- |
| Success | 4 valid specs on one document | Status, tracking, counter, and history update together. |
| Atomic failure | One `insert` on existing path | Entire mutation fails to commit. |
| Path missing | `replace` on absent field | Does not create out-of-contract field. |
| Parent mismatch | `shipping` is a string | Mutation fails and data stays intact. |
| Counter invalid | `status_transitions` is a string | No out-of-policy coercion. |
| Array invalid | `history` is an object | Does not append as array. |
| Type mismatch | New event not JSON-compatible | Clear error; no partial write. |
| CAS | Snapshot edited by another writer | Conflict; no overwrite. |
| Concurrent state | SHIPPED vs CANCELLED | One transition rejected by rule/CAS. |
| Duplicate command | Same operation ID | No double increment/append. |
| Timeout ambiguity | Mutation may have committed | Readback before retrying. |
| TTL | Mutation preserves or intentionally changes expiry | Matches retention policy. |
| Durability | Supported level | Behavior matches topology and SLA. |
| Over limit | More specs than supported | No silent splitting that breaks atomicity. |
| Schema V1/V2 | Mixed fields | Atomic single-doc migration; compatible readers. |
| Spring Data | SDK mutation then entity read | JSON mapping and `@Version` intact. |
| SQL++ query | GSI after KV mutation | Distinguishes consistency from mutation failure. |
| Async | `CompletableFuture` error | Errors propagate/unwrap properly. |
| Reactive | `Mono` completion/error | Subscribed and signals verified. |
| Multiple docs | Order + inventory | Never claim joint atomicity; use dedicated design. |
| Authorization | Client modifies unwhitelisted field | Blocked before reaching SDK. |

## 30. Hands-on Exercises

### Exercise 1 — Comparing Four Requests vs. One Request

Use document `order::1001`. Update status, tracking, counter, and history using four separate `mutateIn` calls on one fixture. Intentionally make the third request fail and record the intermediate state. Repeat on a fresh fixture with **one `mutateIn` containing four specs**, observing atomicity.

### Exercise 2 — Analyzing a Single-Spec Failure

Make `history` an object instead of an array, then send a multi-spec mutation with `arrayAppend("history",...)`. Inspect the exception and verify none of the JSON was partially committed. Fix the schema and rerun. Explain why a catch-all error handler must not silently convert an object into an array.

### Exercise 3 — CAS During State Transitions

Read `shipping.status` and CAS while `PREPARING`. Client B changes status to `CANCELLED` before Client A sends its mutation. Verify CAS mismatch and confirm tracking/counter/history from A were not applied. Implement a retry that re-checks status rather than blindly retrying with the new CAS.

### Exercise 4 — Idempotency on Timeouts

Construct operation ID `ship::1001::v1`. Use a same-document marker and CAS to detect an already-applied command. Simulate a lost response; read back the marker/history and retry only when valid. Send two concurrent requests with the same operation ID to observe races.

### Exercise 5 — TTL and Durability

Create a test document with an expiry. Call mutation with `preserveExpiry(true)` and verify TTL. Use `expiry(Duration)` in a separate test to intentionally change TTL. Try `DurabilityLevel.MAJORITY` if supported by your cluster and measure latency.

### Exercise 6 — Template vs. SDK

In a Spring Data Couchbase version supporting `mutateInById`, create a two-path Template mutation (`withReplacePaths`/`withUpsertPaths`). Then explain why SDK `mutateIn` is needed if you must combine a counter and array append in **the same atomic mutation** when Template lacks those specs. Do not split into two calls and claim joint atomicity.

### Exercise 7 — Reactive Atomic Mutation

Use `orders.reactive().mutateIn` with three specs, verifying result and completion via `StepVerifier`. Inject a bad path in one spec and verify the error signal. Then compose two `Mono`s updating two different documents and explain why `then`/`zip` does not create a transaction.

### Exercise 8 — V1/V2 Migration

V1 uses `shippingStatus`/`trackingCode`; V2 uses `shipping.status`/`shipping.tracking_code`. Build a CAS-guarded multi-spec migration writing the new fields, deleting the old fields, and bumping `schema_version`. Test on valid V1, V1 with missing fields, wrong-type parent, and stale CAS; run a SQL++ audit for mixed schemas after backfill.

### Self-Check Questions

1. What does an atomic multi-spec `mutateIn` on **the same document** mean?
2. How does one request with four specs differ from four separate requests?
3. If the third spec fails, do the first two specs commit?
4. Why does atomicity not automatically enforce the `PREPARING → SHIPPED` precondition?
5. Why is `replace` suited to required fields while `upsert` suits optional fields?
6. When is `createPath()` appropriate, and when is it a sign of schema drift?
7. How does the 16-spec limit affect workflow design?
8. Why can a single multi-spec request not modify two document keys?
9. Which index does `MutateInResult.contentAs(2,Long.class)` read?
10. Why does `result.cas()` differ from `schema_version`?
11. Does CAS belong to a single field or the entire document?
12. When can a counter increment safely without a prior read?
13. Why does a conditional state transition require CAS when preceded by `lookupIn`?
14. After a CAS conflict, why must you not blindly retry with the old array path/index?
15. Why does a timeout not prove a mutation definitely failed?
16. Are `increment` and `arrayAppend` idempotent on retry?
17. What does storing an operation ID in the same document solve, and what does it leave unsolved?
18. How do `preserveExpiry` and `expiry` differ?
19. How do durability and query consistency differ from atomicity?
20. Does Spring Data `@Version` automatically attach CAS to raw SDK mutations?
21. Which sub-document mutation types does Template support in the verified versions?
22. Does a `Mono.then(...)` chaining two mutations on different keys create a transaction?
23. When should you pick a full-entity repository over a multi-spec SDK mutation?
24. Why can mutating JSON bodies via the SDK bypass auditing callbacks?
25. Does a SQL++ query missing the new status prove the multi-spec mutation failed?
26. Why must the `history` array not grow unboundedly inside a single document?
27. When should a workflow move to transactions or an outbox?
28. How do you design tests verifying both atomic success and atomic failure?

## 31. References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, spec types, atomicity, limits, and errors.
- [Couchbase Java SDK — MutateInSpec](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInSpec.html): `replace/upsert/insert/remove`, array/counter specs, and `createPath`.
- [Couchbase Java SDK — MutateInResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInResult.html): CAS and per-spec results.
- [Couchbase Java SDK — MutateInOptions](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInOptions.html): CAS, expiry, durability, and timeout.
- [Couchbase Java SDK — LookupInResult](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/LookupInResult.html): snapshot, `contentAs`, and CAS.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): optimistic concurrency and CAS.
- [Couchbase Java SDK — Durability](https://docs.couchbase.com/java-sdk/current/howtos/durability.html): durable writes and configuration levels.
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction concepts when multiple documents need consistency.
- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `mutateInById` in supported versions.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Field`, `@Id`, `@Version`, type hints.
- [Couchbase Server — SQL++ Data Modification](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): `UPDATE` and differences from KV mutations.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSI indexes on JSON paths.

> **Conclusion:** `Collection.mutateIn(id, List<MutateInSpec>)` lets you **combine multiple changes into a single atomic mutation on one Couchbase document**. It is a strong foundation for invariants spanning multiple JSON paths; yet ensuring business correctness also requires **validation, CAS when depending on snapshots, idempotency on retries, proper expiry/durability, and transactions or outbox patterns when crossing multiple documents**. Never confuse single-request atomicity with exactly-once execution, multi-document transactions, or query consistency.
