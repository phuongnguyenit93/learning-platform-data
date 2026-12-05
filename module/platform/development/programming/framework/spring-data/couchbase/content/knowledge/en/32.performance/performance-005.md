# Replacing Full-Document Updates with Sub-Document Operations When Appropriate

## 1. The Problem: Changing One Field Yet Sending the Entire Document

An order in Couchbase holds status, customer details, line items, shipping address, promotions, and activity history. An endpoint only needs to set status to `SHIPPED` or increment a view counter. If the service always performs:

~~~text
KV GET full document
    -> deserialize JSON / map entity
    -> change one field
    -> serialize full document
    -> KV REPLACE full document
~~~

then JSON size, conversion CPU, bandwidth, and write contention can far exceed the actual work required. For an 80 KiB document, updating a single integer or short string should not require the client to send all 80 KiB back.

**Sub-document operations** in Couchbase let you read or modify specific JSON paths through the **KV Data service** instead of the Query service. `mutateIn` combines multiple path edits on **the same document** into a single atomic mutation; `lookupIn` reads only selected paths when needed.

The lesson **"Replacing Full-Document Updates with Sub-Document Operations When Appropriate"** belongs to the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module. The module scope covers building a Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries; and designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability.

**Learning outcomes:**

1. Know when `mutateIn` fits better than `get + replace` or `repository.save`.
2. Use path-level `upsert`, `replace`, `insert`, `remove`, `increment`, and array operations.
3. Understand **multi-path atomicity within one document**, spec limits, and how it differs from transactions.
4. Distinguish path-level semantics from document-level `StoreSemantics`.
5. Use CAS when write decisions depend on previously read state; prevent lost updates and races.
6. Preserve TTL via `preserveExpiry(true)` or set appropriate deadlines without silently resurrecting expired documents.
7. Integrate SDK KV operations with Spring Data without breaking schemas, converters, or `@Version`.
8. Use reactive/async APIs with bounded concurrency, proper retries, and idempotency.
9. Benchmark latency, bytes, index maintenance, error rates, and correctness before optimizing.

Examples follow Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, Couchbase Java SDK 3.x, and Couchbase Server 7.x+ when using `preserveExpiry(true)`. Exact APIs and behaviors depend on exact versions; specialized examples must be verified with integration tests against your target server.

## 2. A Sample Document for Reference

Bucket/scope/collection:

~~~text
Bucket: commerce
Scope: sales
Collection: orders
Document ID: order::O-2026-001
~~~

JSON:

~~~json
{
  "docType": "order",
  "customerId": "u-42",
  "status": "PAID",
  "total": 150000,
  "updatedAtEpochMs": 1795582800000,
  "shipping": {
    "city": "Ho Chi Minh City",
    "method": "STANDARD"
  },
  "metrics": {
    "viewCount": 41
  },
  "statusHistory": [
    {"status": "CREATED", "at": "2026-11-25T09:00:00Z"},
    {"status": "PAID", "at": "2026-11-25T09:10:00Z"}
  ],
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1}
  ]
}
~~~

Possible changes:

| Business Operation | Portion to Modify | Sub-Document Suitability |
| --- | --- | --- |
| Update `shipping.city` | Single scalar | Suitable if few invariants change |
| Increment `metrics.viewCount` | Single counter | `increment` is a strong candidate |
| Mark `status = SHIPPED` | Single field, but a state transition | Use CAS and validate business rules |
| Write `status` + `updatedAt` | Two paths | Single `mutateIn` with multiple specs |
| Append history event | Array append | Suitable if array growth is bounded |
| Replace entire `items` and totals | Multiple coupled fields | Consider full replace/CAS or transaction per semantics |
| Overhaul JSON model | Most of content | Full-document update is usually clearer |
| Update order and separate inventory doc | Multiple documents | Sub-document is **not sufficient** for multi-doc transactions |

## 3. Distinguishing Full-Document from Sub-Document

~~~mermaid
flowchart TD
    A["Write change request"] --> B{"How much JSON changes?"}
    B -- "Most content" --> C["Full replace / repository.save"]
    B -- "A few paths" --> D{"Depends on prior state?"}
    D -- "No, independent update" --> E["SDK mutateIn"]
    D -- "Yes, invariant/state transition" --> F["Read state + CAS mutateIn"]
    F --> G{"Involves multiple documents?"}
    G -- "Yes" --> H["Transaction / saga / outbox"]
    G -- "No" --> E
    E --> I["Test TTL, mapping, errors, and benchmark"]
    C --> I
    H --> I
~~~

### 3.1. Achievable Benefits

- Client sends **changed paths and values** instead of re-serializing large JSON.
- Avoids a full GET when the mutation does not depend on previous content.
- Combines multiple path edits on the same document into **one operation**.
- Prevents overwriting unrelated JSON sections with a stale client copy.
- Can reduce transferred bytes, serialization/mapping CPU, and latency on hot paths.

### 3.2. What Must Not Be Assumed

Sub-document operations **do not guarantee** the server only writes exact delta bytes to disk, do not eliminate index maintenance costs, do not automatically solve every race condition, and are not automatically faster for every workload. Measure actual effects on KV latency, server CPU, mutation throughput, and index maintenance.

## 4. Java SDK 3.x: Open Collection in the Right Keyspace

In Spring Boot, reuse the Spring Data-managed SDK client:

~~~java
import com.couchbase.client.java.Collection;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;

public final class OrderKvAccess {

    private final Collection orders;

    public OrderKvAccess(CouchbaseClientFactory factory) {
        this.orders = factory.getBucket()
                .scope("sales")
                .collection("orders");
    }

    public Collection collection() {
        return orders;
    }
}
~~~

Register this helper as a bean or construct it from application configuration. The `commerce` bucket must be configured and the scope/collection must exist. Reuse the `Collection` handle; **never call `Cluster.connect()` and `disconnect()` per request**.

Spring Boot connection properties, RBAC, and TLS still require environment-specific configuration. A document key only has meaning inside the exact bucket/scope/collection.

## 5. Full Version: GET Then REPLACE

Before optimizing, inspect the existing path:

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;
import java.time.Instant;

String id = "order::O-2026-001";

GetResult current = orders.get(id);
var json = current.contentAsObject();

json.put("shipping",
        json.getObject("shipping")
                .put("city", "Da Nang"));
json.put("updatedAtEpochMs", Instant.now().toEpochMilli());

orders.replace(
        id,
        json,
        ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true)
);
~~~

When it succeeds, `replace` sends back the **entire modified JSON**; for large documents, read, serialization, and transfer costs can be substantial. CAS prevents lost updates but also means the operation may need retries if another writer edits the same document.

**Illustrative snippet:** production requires input validation, authorized update checks, timeouts/retries, and null handling for `shipping`. `preserveExpiry(true)` on Server 7.0+ must be verified in your environment.

## 6. Replacing with `mutateIn` on Two Paths

Java SDK 3.x:

~~~java
import java.time.Instant;
import java.util.List;

import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.StoreSemantics;

String id = "order::O-2026-001";
long updatedAt = Instant.now().toEpochMilli();

MutateInResult result = orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace(
                        "shipping.city", "Da Nang"),
                MutateInSpec.upsert(
                        "updatedAtEpochMs", updatedAt)
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
);

long newCas = result.cas();
~~~

Meaning:

1. `replace("shipping.city", ...)` requires the path to exist.
2. `upsert("updatedAtEpochMs", ...)` adds or replaces the leaf field when its parent exists.
3. All specs inside the same `mutateIn` execute as **one atomic mutation on the document**.
4. `StoreSemantics.REPLACE` requires the **root document to already exist**; it is distinct from path-level `replace`.
5. `preserveExpiry(true)` preserves existing TTL metadata on supporting servers.
6. `result.cas()` returns the post-mutation version token for subsequent use if needed.

The service avoids downloading the full JSON on this path. However, schema validation, business authorization, and mapping compatibility remain the service's responsibility.

## 7. Atomicity of Multiple Specs

Suppose you want to update `status` and timestamp together:

~~~java
orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace("status", "PACKED"),
                MutateInSpec.upsert(
                        "updatedAtEpochMs",
                        Instant.now().toEpochMilli())
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
);
~~~

If one path operation fails, **the entire sub-document mutation is rejected**—you will never end up with `status` updated while `updatedAtEpochMs` failed within the same call.

This is atomicity **within a single document**. It does not turn a `mutateIn` call into a multi-document transaction spanning `order`, `inventory`, and `payment` keys.

### 7.1. Spec Count Limit

The Couchbase sub-document API supports **at most 16 operations per call** per current SDK documentation. If you need to edit dozens or hundreds of fields, revisit your data model or consider a full-document mutation.

**Do not split 20 specs into two `mutateIn` calls and assume all 20 remain a single transaction.** Two separate calls can succeed or fail independently.

### 7.2. One Call Does Not Mean "Conflict-Free"

Atomicity prevents partial updates **inside a single call**. Two clients can still overwrite `status` concurrently, or one client can overwrite full JSON while another mutates a path. Concurrency and ordering must still be designed explicitly.

## 8. Path-Level Spec Operations to Distinguish

| Spec | Meaning | Behavior at Leaf Field |
| --- | --- | --- |
| `MutateInSpec.replace(path, value)` | Replace existing field | Errors if path does not exist |
| `MutateInSpec.insert(path, value)` | Add new field | Errors if field already exists |
| `MutateInSpec.upsert(path, value)` | Add or replace | Does not require leaf field to exist |
| `MutateInSpec.remove(path)` | Delete field | Errors if path does not exist |
| `MutateInSpec.increment(path, delta)` | Add integer | Uses atomic counter; type/range constraints apply |
| `MutateInSpec.decrement(path, delta)` | Subtract integer | Similar type/range constraints |
| `MutateInSpec.arrayAppend(path, values)` | Append to end of array | Path must be an array or use appropriate creation option |
| `MutateInSpec.arrayPrepend(path, values)` | Prepend to start of array | Check array type/size |
| `MutateInSpec.arrayAddUnique(path, value)` | Add scalar if absent | JSON type and ordering constraints apply |

Choose the spec matching your **business contract**; do not default to `upsert` everywhere just because it fails less often.

## 9. Path-Level `replace`/`upsert` vs. Document-Level `UPSERT`

A common confusion:

~~~java
MutateInSpec.upsert("shipping.city", "Da Nang");
~~~

This call specifies **upserting the JSON path**, and **does not automatically create the root document if the key does not exist**.

Document-level semantics are configured separately:

~~~java
MutateInOptions.mutateInOptions()
        .storeSemantics(StoreSemantics.REPLACE);
~~~

Comparison table:

| Level | Value | Meaning |
| --- | --- | --- |
| Document-level | `StoreSemantics.REPLACE` | Only update an existing root document |
| Document-level | `StoreSemantics.INSERT` | Only create a new root document |
| Document-level | `StoreSemantics.UPSERT` | Allow creating or updating the root document |
| Path-level | `MutateInSpec.insert` | Leaf field must not exist yet |
| Path-level | `MutateInSpec.replace` | Leaf field must already exist |
| Path-level | `MutateInSpec.upsert` | Leaf field may or may not exist |

For existing orders, use `StoreSemantics.REPLACE` to avoid accidentally **resurrecting an expired document**. For genuinely new documents, design an explicit creation API and test schema/TTL behavior.

## 10. Nested Paths and `createPath()`

Suppose the JSON contains:

~~~json
{"shipping":{"city":"Ha Noi"}}
~~~

This spec:

~~~java
MutateInSpec.upsert(
        "shipping.method", "EXPRESS");
~~~

can add `method` because parent `shipping` already exists.

If `shipping` does not exist yet, mutating `shipping.method` throws `PathNotFoundException`. When business logic intentionally allows creating missing parent objects:

~~~java
MutateInSpec.upsert(
        "shipping.method", "EXPRESS")
        .createPath();
~~~

**Do not enable `createPath()` unconditionally:** a typo like `shiping.method` will silently create a malformed branch that is hard to spot. Define path constants, schema validation, and integration tests.

### 10.1. If the Parent Field Has the Wrong Type

If `shipping` is a string instead of an object, mutating `shipping.city` fails with a path/type mismatch error. Never catch all errors and recreate the document; distinguish legacy schemas, bad data, and concurrent writers.

## 11. `insert` to Guard Field Existence

A use case needing to record an approval timestamp **only the first time** can use:

~~~java
orders.mutateIn(
        id,
        List.of(MutateInSpec.insert(
                "approval.acceptedAt", acceptedAt)),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
);
~~~

`insert` fails if the field already exists, helping detect duplicate writes. **Yet this alone is not sufficient for business validation**: you still need to check order status, user permissions, deadlines, and side effects per contract.

If parent `approval` does not exist yet, initialize the parent structure or use `createPath()` intentionally.

### 11.1. When Is `upsert` Dangerous?

If you intend to record `consumedAt` strictly once but use `upsert`, a retried request can overwrite the existing timestamp. When business rules require once-only semantics, use a validated state transition, CAS, and idempotency—not just a field assignment.

## 12. `remove` to Clean Up Legacy Fields

~~~java
orders.mutateIn(
        id,
        List.of(MutateInSpec.remove(
                "legacyShipmentReference")),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
);
~~~

`remove(path)` deletes a JSON field, not the whole document.

If the field was already removed or never existed, path removal throws `PathNotFoundException`. If a migration needs idempotent cleanup, define how missing paths are reconciled instead of blindly swallowing all exceptions as success.

**Data privacy note:** removing a field from the live document does not immediately scrub those bytes from backups, replicas, or downstream systems; data retention requires separate policies.

## 13. In-Document Counters with `increment`

Example incrementing a view counter:

~~~java
import com.couchbase.client.java.kv.MutateInResult;

MutateInResult updated = orders.mutateIn(
        id,
        List.of(
                MutateInSpec.increment(
                        "metrics.viewCount", 1)
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
);

Long count = updated.contentAs(0, Long.class);
~~~

`increment` executes the arithmetic on the server, avoiding the race:

~~~text
GET viewCount=41
A computes 42
B also computes 42
A replaces with 42
B replaces with 42
=> One increment is lost
~~~

For an independent counter, subdocument `increment` is a better fit than full-document GET/replace.

### 13.1. Limitations and Business Decisions

- Counters must be numeric integers within server bounds.
- If the field does not exist yet, the SDK/server can create it per semantics; if a parent object is missing, `createPath()` or initialization is needed.
- Never treat `increment` as idempotent. Retrying after an ambiguous timeout can **double-count**.
- If a counter ties to permissions or billing, use an idempotency key or event log rather than unconditional increments.
- A hot key can still experience high contention/load even without read-modify-write lost updates.

### 13.2. Why Not Always Use CAS for Counters?

CAS prevents stale-version overwrites, whereas a standalone `increment` works atomically without first reading CAS. If a business invariant depends on **multiple fields** or state, use conditional logic and CAS. Do not add GET + CAS to every counter if it unnecessarily reintroduces round trips.

## 14. Array Append and Document Growth Risk

Appending an event:

~~~java
import com.couchbase.client.java.json.JsonObject;

JsonObject event = JsonObject.create()
        .put("status", "PACKED")
        .put("at", "2026-11-25T10:30:00Z");

orders.mutateIn(
        id,
        List.of(
                MutateInSpec.arrayAppend(
                        "statusHistory", List.of(event))
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
);
~~~

`arrayAppend` requires a valid array path and sends **only the new element** rather than resending the whole array or document.

**However:** an unbounded history array can turn an order into a huge, hot document. If audit history grows heavily, consider storing events as separate documents or using an event stream/outbox to avoid unbounded document growth.

### 14.1. Append Is Not Idempotent

Appending the same event twice inserts two elements unless deduplication exists. On an ambiguous timeout, do not retry blindly expecting Couchbase to deduplicate. Use stable event IDs and business-layer deduplication.

### 14.2. Array Positions Can Shift

`arrayInsert("items[1]", ...)` and index-based edits are sensitive to concurrent appends, removals, or inserts by other writers. If item position carries business meaning, use CAS and version checks. Avoid positional array indexes as durable identifiers when data mutates frequently.

## 15. `arrayAddUnique` Is Not a General Unique Constraint for Objects

The SDK supports adding a unique scalar into an array in certain cases:

~~~java
orders.mutateIn(
        id,
        List.of(
                MutateInSpec.arrayAddUnique(
                        "labels", "priority")
        )
);
~~~

If the value is already present, the call returns a path-exists error. It has restrictions for JSON floats, objects, and arrays; never treat it as a general-purpose unique index for domain objects.

Element ordering in a "unique set" is not reliable for event ordering. If business logic requires ordered events, use array append or separate event records with a different strategy.

## 16. Multiple Specs on One Document vs. Parallel Operations

Compare:

~~~java
// One mutateIn: multiple specs on one document.
orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace("status", "PACKED"),
                MutateInSpec.upsert("updatedAtEpochMs", now),
                MutateInSpec.increment("metrics.updateCount", 1)
        )
);
~~~

versus:

~~~java
// Three independent calls: NO shared atomicity.
orders.mutateIn(
        id, List.of(MutateInSpec.replace("status", "PACKED")));
orders.mutateIn(
        id, List.of(MutateInSpec.upsert("updatedAtEpochMs", now)));
orders.mutateIn(
        id, List.of(MutateInSpec.increment("metrics.updateCount", 1)));
~~~

If the second call fails, final state becomes inconsistent. Combine edits that **must happen together** into a single `mutateIn` when spec limits and schema allow.

Do not mistake `flatMap` over multiple `mutateIn` calls for an "atomic batch"; Reactor emissions do not form a transaction merely by living in the same publisher.

## 17. Path-Level Atomicity Is Not Enough for State Transitions

Suppose an order can only transition from `PAID` to `PACKED`. This call:

~~~java
orders.mutateIn(
        id,
        List.of(MutateInSpec.replace(
                "status", "PACKED"))
);
~~~

overwrites the existing field **without knowing whether the prior value was `PAID`, `CANCELLED`, or `SHIPPED`**. That is a business-logic bug if transitions are only valid from `PAID`.

Read the state first and apply CAS or a transaction:

~~~mermaid
flowchart TD
    A["GET / lookupIn status + CAS"] --> B{"status = PAID?"}
    B -- "No" --> C["Reject invalid transition"]
    B -- "Yes" --> D["mutateIn status + updatedAt with CAS"]
    D --> E{"Mutation succeeded?"}
    E -- "Yes" --> F["Transition accepted"]
    E -- "CAS mismatch" --> G["Re-read + validate + bounded retry"]
    E -- "Not found/expired" --> H["Reject or handle per contract"]
~~~

Atomicity guarantees paths inside the mutation are never half-applied; **CAS** guarantees the mutation applies only to the exact document version you validated.

## 18. `lookupIn` + CAS + `mutateIn`

A skeleton example:

~~~java
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import java.time.Instant;
import java.util.List;

String id = "order::O-2026-001";

LookupInResult initial = orders.lookupIn(
        id,
        List.of(
                LookupInSpec.get("status"),
                LookupInSpec.get("customerId")
        )
);

String currentStatus = initial.contentAs(0, String.class);
String ownerId = initial.contentAs(1, String.class);

if (!"PAID".equals(currentStatus)) {
    throw new IllegalStateException("Invalid order transition");
}

authorizeOwner(ownerId, authenticatedUserId);

orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace("status", "PACKED"),
                MutateInSpec.upsert(
                        "updatedAtEpochMs",
                        Instant.now().toEpochMilli())
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .cas(initial.cas())
                .preserveExpiry(true)
);
~~~

`authorizeOwner` and `authenticatedUserId` come from the service layer. This illustrates the mechanism; retries and external side effects are omitted.

If another writer edits the document between `lookupIn` and `mutateIn`, CAS mismatch signals you to re-read and re-validate. **Never drop CAS and retry with a blind replace**, as that breaks the state machine.

### 18.1. Is Reading a Few Fields Enough to Validate?

If business logic must verify `status`, `paymentConfirmed`, `shippingMethod`, and `fraudHold`, read all relevant fields or enforce another invariant mechanism. Over-narrowing `lookupIn` can omit critical validation checks.

## 19. CAS Mismatch and Proper Retry Loops

A sound handling loop:

1. Read required content and CAS.
2. Validate authorization and state transition.
3. Build mutation specs for that exact version.
4. Send `mutateIn(...).cas(readCas)`.
5. On CAS mismatch, **re-read** because content has changed.
6. Re-validate all business conditions; retry up to a bounded limit if still valid.
7. On not-found or expired, never fall back automatically to UPSERT.
8. On ambiguous timeout, **reconcile state** before retrying if the mutation is not idempotent.

CAS changes even if another writer modifies an unrelated path. This is a trade-off: optimistic locking protects document versions, while hot documents with many concurrent writers can experience contention.

Neither "always use CAS" nor "never use CAS" is universally right. Choose based on each mutation's invariants.

## 20. Independent Update Paths: When Is GET Unnecessary?

A mutation like:

~~~java
orders.mutateIn(
        id,
        List.of(
                MutateInSpec.upsert(
                        "metrics.lastViewedAtEpochMs", now)
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
);
~~~

can be appropriate when:

- The endpoint already verified authorization via another trusted source.
- The last-viewed field does not depend on other fields in the document.
- There is no condition like "only update if current status is X."
- Last-write-wins semantics are acceptable.
- TTL/expiry is handled properly (e.g., preserved if required).

If an update depends on previously read state, never drop GET/CAS just to shave a round trip. Classify each business path individually.

## 21. TTL on `mutateIn`: A Critical Pitfall

**Never assume a sub-document mutation preserves expiry by default.** In Couchbase Java SDK 3.x, `MutateInOptions.preserveExpiry` defaults to `false` per API docs; without explicitly preserving or setting expiry, a mutation can reset or alter the deadline according to bucket/collection `maxTTL` and operation semantics.

For OTPs, hard-deadline sessions, reservations, or ephemeral data, modifying one field **must not unintentionally extend or wipe out TTL**.

Correct example for a document that must keep its deadline:

~~~java
orders.mutateIn(
        id,
        List.of(
                MutateInSpec.upsert("status", "PACKED")
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
);
~~~

`preserveExpiry(true)` requires Couchbase Server 7.0+ for the corresponding API. On older versions, evaluate reading expiry and re-applying `expiry(Instant)` carefully with CAS and race awareness.

### 21.1. Assigning a New Deadline When Business Rules Explicitly Permit

A shopping cart whose TTL refreshes on valid edits can use:

~~~java
carts.mutateIn(
        cartId,
        List.of(
                MutateInSpec.upsert("lastEditedAt", nowString)
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .expiry(java.time.Duration.ofMinutes(30))
);
~~~

This assumes `carts` is an SDK `Collection` pointing to the carts keyspace, while `cartId` and `nowString` are provided by the service. When TTL has a hard deadline, use `expiry(Instant)` or cap duration to the hard deadline—never refresh unconditionally.

### 21.2. `maxTTL` and CAS

Server `maxTTL` can enforce a default or upper-bound lifetime. `preserveExpiry` does not make a document immortal or exempt from policy. When a fixed deadline matters, inspect expiry metadata and test end-to-end on the exact target collection and server version.

## 22. Verify Expiry Metadata on the Server

The SDK can request expiry metadata:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var read = orders.get(
        id,
        GetOptions.getOptions().withExpiry(true)
);

var expiry = read.expiryTime();
~~~

An integration test should:

1. Create a test document with a 60-second TTL or future deadline.
2. Read expiry metadata before the mutation.
3. Run `mutateIn` with `preserveExpiry(true)`.
4. Read expiry metadata after the mutation.
5. Assert expiry did not shift beyond clock-resolution tolerance.
6. Assert the modified path content updated properly.
7. Verify the mutation does not resurrect the document after expiry.

Asserting only `status == PACKED` misses TTL-reset bugs; asserting only expiry misses broken path updates.

## 23. Classifying Sub-Document Errors Properly

| Error / Signal | Common Cause | Action |
| --- | --- | --- |
| `DocumentNotFoundException` | Root document missing, deleted/expired, wrong keyspace | Do not auto-UPSERT during an update |
| `PathNotFoundException` | Field or parent path missing | Verify schema/migration |
| `PathExistsException` | `insert` hit existing field or unique append conflict | Distinguish duplicate request |
| `PathMismatchException` | Path/object/array type mismatch | Check schema version |
| `CasMismatchException` | Concurrent writer updated document | Re-read, validate, bounded retry |
| Ambiguous timeout | Server may have applied mutation | Reconcile / check idempotency |
| Auth/RBAC error | Missing collection permissions | Do not treat as missing path |
| Durability error | Selected durability guarantee not met | Handle outcome per SDK contract |

Never catch `Exception` and treat a mutation as succeeded or convert it into a 404. Distinguish business errors, schema mismatches, concurrency races, and infrastructure outages so monitoring and HTTP responses reflect the true cause.

### 23.1. What If One Spec Fails?

In a **multi-spec `mutateIn`**, if one path mutation fails, **the entire mutation is logically rolled back** on the document. While this guarantee is fundamental, still test it: assert that unaffected fields remain untouched after intentionally submitting one invalid path.

## 24. Retries: Idempotent vs. Non-Idempotent Mutations Differ

Some repeated mutations produce the same state:

~~~java
MutateInSpec.upsert("shipping.city", "Da Nang");
~~~

Even so, claiming "retries are always safe" requires checking timeouts, CAS, TTL, and side effects.

Mutations that are typically **non-idempotent**:

~~~java
MutateInSpec.increment("metrics.viewCount", 1);
MutateInSpec.arrayAppend("statusHistory", List.of(event));
~~~

If a request times out after the server already executed the increment or append, retrying can create a second increment or duplicate event.

Design accordingly:

- Stable operation/request IDs.
- State machines, consumed flags, or deduplication records with appropriate deadlines.
- Re-reading state on ambiguous mutations.
- Never configure unbounded retries in WebFlux `retryWhen`.
- When external side effects exist (email, inventory, payment), enforce idempotency/outbox at the appropriate layer.

## 25. `mutateIn` Is Not a Multi-Document Transaction

Shipping an order may require:

~~~text
order::O-2026-001   -> status=SHIPPED
inventory::SKU-A    -> reserved -= 2
shipment::S-001     -> created
~~~

A single `mutateIn` operates on **one document key**. You cannot bundle those three documents into one multi-path mutation by combining specs.

If multi-document atomicity is required, evaluate **Couchbase Transactions** within supported scopes and versions. Across external systems, use saga, outbox, and idempotency patterns per contract. Never advertise "sub-document atomicity" as guaranteeing both payment and inventory commit together.

### 25.1. Transaction Cost vs. Performance Targets

A multi-document transaction typically costs more than a single `mutateIn`. Yet if business correctness demands atomicity, dropping transactions for throughput compromises data integrity. Benchmarks must hold the correctness contract constant.

## 26. Spring Data Entity Mapping and `@Version`

Entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String customerId;
    private String status;
    private Long total;
    private Long updatedAtEpochMs;

    protected OrderDocument() { }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Long getTotal() { return total; }
    public Long getUpdatedAtEpochMs() { return updatedAtEpochMs; }
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
~~~

`repository.save(entity)` uses `@Version` via the mapper for optimistic locking. However, **direct SDK `Collection.mutateIn` does not read `@Version` annotations or invoke Spring Data lifecycle callbacks**.

### 26.1. Two Writers Using Two Different Paths

~~~text
Writer A: repository.findById -> entity version CAS c1
Writer B: SDK mutateIn status -> CAS c2
Writer A: repository.save(entity with CAS c1) -> conflict
~~~

This is healthy behavior when optimistic locking is active, preventing Writer A from clobbering Writer B's update.

**Never "fix" conflicts by deleting `@Version`.** Clarify field ownership, mutation rules, reload/retry handling, and when the SDK path is used.

## 27. Spring Data Repositories Do Not Automatically Turn `save` into Sub-Document Edits

A service doing:

~~~java
OrderDocument order = repository.findById(id)
        .orElseThrow();

order.changeStatus("PACKED");
repository.save(order);
~~~

still performs entity load + save according to your Spring Data release's mapping and repository behavior. **Do not assume `repository.save` automatically diffs "only status changed" and sends `mutateIn`.**

To use sub-document updates inside a Spring Data service, design a **custom repository fragment** or a **KV gateway** wrapping the Spring-managed SDK handle:

~~~java
public interface OrderPatchGateway {
    long patchShippingCity(
            String documentId,
            String city);
}
~~~

Implementation:

~~~java
import java.util.List;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.StoreSemantics;

public final class SdkOrderPatchGateway
        implements OrderPatchGateway {

    private final Collection orders;

    public SdkOrderPatchGateway(Collection orders) {
        this.orders = orders;
    }

    @Override
    public long patchShippingCity(String id, String city) {
        validateCity(city);

        var result = orders.mutateIn(
                id,
                List.of(
                        MutateInSpec.replace(
                                "shipping.city", city)
                ),
                MutateInOptions.mutateInOptions()
                        .storeSemantics(StoreSemantics.REPLACE)
                        .preserveExpiry(true)
        );

        return result.cas();
    }

    private void validateCity(String city) {
        if (city == null || city.isBlank()) {
            throw new IllegalArgumentException(
                    "Shipping city is required");
        }
    }
}
~~~

This code still needs authorization and business invariant checks; the method returns the resulting CAS for the service to use if needed. If `shipping.city` depends on order status, use lookup + CAS as shown earlier rather than a blind update.

## 28. Mapped JSON Field Names May Differ from Java Properties

Spring Data may configure:

~~~java
import org.springframework.data.couchbase.core.mapping.Field;

@Field("shipping_address")
private ShippingAddress shippingAddress;
~~~

When calling SDK sub-document operations, paths must match the **JSON stored in Couchbase**, not the Java property name:

~~~text
Java: shippingAddress.city
JSON: shipping_address.city
~~~

Using the wrong path causes path-not-found errors or creates duplicate fields when using `upsert`/`createPath`.

If custom converters serialize money, enums, timestamps, or type metadata, raw SDK JSON writes must adhere to that exact format. Inspect real documents saved by the repository and verify path mappings before migrating code to the SDK.

## 29. Lifecycle Hooks, Auditing, and Validation May Not Run

Spring Data provides auditing annotations, entity callbacks/converters, and Bean Validation where configured. A direct SDK `mutateIn` call **does not automatically run those Java hooks**.

For instance, if the application expects `updatedAt` to be maintained by Spring Data auditing, switching from `repository.save` to `mutateIn("status")` without updating the timestamp breaks business consistency.

Solutions:

- Include `updatedAtEpochMs` as a spec in the same `mutateIn`.
- Validate inputs in the service/gateway before calling the SDK.
- Keep permissions and audit events in the business layer.
- If complex lifecycle side effects exist, consider keeping `repository.save` or explicitly moving that logic to the service.
- Integration test both write paths to catch discrepancies.

Sub-document operations optimize **data access**, not replace the business domain layer.

## 30. Indexes and SQL++ Are Still Affected by Sub-Document Mutations

Editing one path with `mutateIn` does not mean the Index service can skip index maintenance. If `status` is indexed:

~~~sql
CREATE INDEX ix_orders_status_created
ON `commerce`.`sales`.`orders` (
    status,
    updatedAtEpochMs DESC
);
~~~

then mutating `status` or `updatedAtEpochMs` still triggers index maintenance, affecting mutation throughput and query visibility.

**Never claim "`mutateIn` only writes a few bytes to disk or skips index updates."** The SDK sends smaller paths and values, yet the server still handles document storage, indexing, and durability per engine and version.

### 30.1. Read-After-Write via the Query Service

After `mutateIn` succeeds, a KV GET by key and a secondary-index SQL++ query can observe the update at different times depending on scan consistency:

- KV reads by key do not wait on GSI.
- SQL++ `NOT_BOUNDED` may not reflect the new mutation yet.
- `REQUEST_PLUS` or mutation-state consistency (where supported) waits for required index freshness at the cost of query latency.

Keep consistency contracts identical in before/after benchmarks.

## 31. Durability and Timeouts for Sub-Document Mutations

`MutateInOptions` supports durability settings in Java SDK 3.x. When business rules require stronger write guarantees than default:

~~~java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

var result = orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace("status", "PACKED")
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
                .preserveExpiry(true)
                .durability(DurabilityLevel.MAJORITY)
);
~~~

The chosen durability level must match cluster topology, latency SLOs, and business needs. Never compare `mutateIn` with no durability against a full replace with strict durability and attribute the entire difference to sub-document efficiency.

**An SDK timeout is not document TTL.** When a mutation times out—especially with an ambiguous outcome—the server may already have applied the edit. Design retries around idempotency.

## 32. Async and Reactive APIs

The Java SDK supports blocking, async (`CompletableFuture`), and reactive (`Mono`) APIs. Reactive mutation example:

~~~java
import java.util.List;
import reactor.core.publisher.Mono;
import com.couchbase.client.java.kv.MutateInResult;

Mono<MutateInResult> patch =
        orders.reactive().mutateIn(
                id,
                List.of(
                        MutateInSpec.upsert(
                                "metrics.lastViewedAtEpochMs", now)
                ),
                MutateInOptions.mutateInOptions()
                        .storeSemantics(StoreSemantics.REPLACE)
                        .preserveExpiry(true)
        );
~~~

Creating the `Mono` variable `patch` does not execute anything; the operation runs only when the publisher is subscribed to in the pipeline.

Reactive execution does not speed up how fast the server processes a single `mutateIn`; its value lies in managing I/O, threads, and workload concurrency.

### 32.1. Never Call `block()` on a WebFlux Event Loop

Do not turn a reactive pipeline blocking with `patch.block()` inside a WebFlux handler. When you need the result, compose with `map`/`flatMap`/`then` and handle error signals properly.

## 33. Bounded Concurrency Across Multiple Document Keys

When patching 100 independent documents:

~~~java
import reactor.core.publisher.Flux;

Flux<Long> newCasValues =
        Flux.fromIterable(documentIds)
                .flatMap(
                        documentId -> orders.reactive()
                                .mutateIn(
                                        documentId,
                                        List.of(
                                                MutateInSpec.upsert(
                                                        "batchProcessed", true)
                                        ),
                                        MutateInOptions.mutateInOptions()
                                                .storeSemantics(
                                                        StoreSemantics.REPLACE)
                                                .preserveExpiry(true)
                                )
                                .map(result -> result.cas()),
                        8
                );
~~~

`flatMap(..., 8)` bounds concurrency within **one pipeline**; still monitor total in-flight operations across all instances and concurrent requests. Do not treat 8 as a universal magic number.

Mutations across **multiple document keys** in this example succeed or fail independently—**there is no batch-wide transaction**. If all-or-nothing semantics are needed, evaluate transactions or an appropriate state-machine/outbox design.

### 33.1. `flatMap` and Ordering

`flatMap` does not preserve input order in its output. If order matters, use an order-preserving operator and weigh the throughput trade-off. Concurrent mutations targeting **the same key** can also land in an unexpected order.

## 34. Proper Benchmarking: Fewer Bytes Do Not Guarantee Lower p99

Compare options under the same business contract:

~~~text
A. GET full JSON -> edit shipping.city -> REPLACE + CAS
B. LOOKUP_IN when checks needed -> MUTATE_IN paths + CAS
C. Direct MUTATE_IN when update is independent
~~~

Measure:

| Metric | A | B | C |
| --- | --- | --- | --- |
| Round trips | Measure | Measure | Measure |
| Request bytes | Measure | Measure | Measure |
| Response bytes | Measure | Measure | Measure |
| KV p50/p95/p99 | Measure | Measure | Measure |
| Business goodput/s | Measure | Measure | Measure |
| CAS conflicts | Measure | Measure | Measure |
| Unexpected errors/timeouts | Measure | Measure | Measure |
| Data service CPU/disk | Measure | Measure | Measure |
| Index maintenance | Measure | Measure | Measure |
| GC/allocations | Measure | Measure | Measure |
| TTL preservation | Assert | Assert | Assert |
| Correct state transition | Assert | Assert | Assert |

Do not compare Option A (with CAS) against Option C (without state checks) and call them equivalent work. When state transitions require validation, benchmark B against A under the same contract.

### 34.1. Document Size Drives the Benefit

Likely outcomes:

- 1 KiB document, 500-byte update: subdoc path/options overhead may leave little gain.
- 200 KiB document, 20-byte update: substantial savings in bandwidth and serialization.
- Large document where indexes or disk are the bottleneck: reducing client bytes does not guarantee server p99 drops proportionally.

Test across realistic size distributions and hot/cold key mixes close to production.

## 35. Formula for Estimating Payload Reduction

Suppose a full replace sends `S_full` body bytes, while `mutateIn` sends `S_patch` path/value bytes. Estimated logical request body reduction is:

~~~text
Reduction = 1 - (S_patch / S_full)
~~~

Hypothetical example:

~~~text
S_full  = 100 KiB
S_patch =   1 KiB

Reduction ≈ 99% logical request body
~~~

This is a **body-only estimate**; it excludes protocol/TLS headers, retries, request framing, response bytes, and server internal I/O. Never claim a 99% body reduction equals a 99% latency reduction.

If the full-update path requires a preceding GET, include the full-JSON GET response in the comparison and note the round-trip count. Measure end-to-end latency, not just bytes.

## 36. Integration Test: Patch Two Fields, Preserve Everything Else

A solid test should:

1. Create a unique test key in the test collection.
2. Save a document containing `shipping.city`, `total`, `items`, `statusHistory`, and TTL.
3. Read body and expiry metadata before mutation.
4. Run `mutateIn` updating `shipping.city` and `updatedAtEpochMs`.
5. Read the document after mutation.
6. Assert both paths updated.
7. Assert all other fields remained intact.
8. Assert expiry metadata follows policy.
9. Clean up only the test key.

Sample assertions:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

var after = orders.get(id).contentAsObject();

assertThat(after.getObject("shipping")
        .getString("city")).isEqualTo("Da Nang");

assertThat(after.getLong("total"))
        .isEqualTo(150000L);

assertThat(after.getArray("items").size())
        .isEqualTo(2);
~~~

This is an **assertion snippet** within an existing fixture, not a standalone test class. Test CAS read-back and expiry via dedicated metadata APIs.

## 37. Testing Multi-Spec Atomicity When One Path Fails

Arrange a document containing:

~~~json
{
  "status": "PAID",
  "shipping": {"city": "Ha Noi"},
  "updatedAtEpochMs": 1000
}
~~~

Act:

~~~java
orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace("status", "PACKED"),
                MutateInSpec.replace(
                        "shipping.nonexistent.deepField",
                        "something")
        ),
        MutateInOptions.mutateInOptions()
                .storeSemantics(StoreSemantics.REPLACE)
);
~~~

The test expects the mutation to fail on the invalid path, then runs GET and asserts `status` is still `PAID` and the timestamp is unchanged. Never just assert the exception and skip checking for partial writes.

### 37.1. Error Tests Must Assert the Right Exception Type

If a test expects a path error yet the cluster times out, do not conflate them. Assert the specific SDK exception for your version so infrastructure failures still fail the test.

## 38. Reproducible CAS Conflict Test

Do not call `Thread.sleep(17)` hoping to trigger a race:

1. GET/`lookupIn` the document and capture CAS `c1`.
2. Writer B executes `mutateIn` on a valid field, advancing CAS to `c2`.
3. Writer A attempts `mutateIn` with `.cas(c1)`.
4. Assert `CasMismatchException` (or the SDK's corresponding error).
5. Re-read and verify Writer B's edit persisted.
6. If the service implements retries, test re-reading and re-validating state.

Logic illustration:

~~~java
var first = orders.lookupIn(
        id,
        List.of(LookupInSpec.get("status"))
);

orders.mutateIn(
        id,
        List.of(
                MutateInSpec.upsert("updatedAtEpochMs", 2000L)
        )
);

// With stale CAS, the next mutation must conflict.
orders.mutateIn(
        id,
        List.of(
                MutateInSpec.replace("status", "PACKED")
        ),
        MutateInOptions.mutateInOptions()
                .cas(first.cas())
);
~~~

The final call is **expected to throw**; wrap it with `assertThrows` in JUnit. Ensure test document setup, cleanup, and schema are in place before running.

## 39. Testing Retries and Idempotency

Two tests you should not skip:

- **Scalar upsert:** retry with the same value and a fixed deadline; verify no extra side effects occur and TTL does not drift.
- **Increment / array append:** simulate an ambiguous timeout and retry; verify the service reconciles/enforces idempotency without double-incrementing or inserting duplicates when business rules allow only once.

One approach is mocking the gateway to throw a timeout after updating state in a test fake, then verifying service recovery logic. Run fault-injection integration tests separately so CI does not become flaky.

## 40. Load Testing Across Multiple Traffic Levels

Run before/after tests under identical conditions:

- Document sizes of 2 KiB, 50 KiB, and 200 KiB, or the production size distribution.
- Uniform key popularity and hot-key mixes.
- Small, medium, and many-field updates.
- Concurrency 1, 8, 32, and realistic requests/sec.
- Mixed read/write workload with indexes on mutated fields.
- Identical TLS, consistency/durability, TTL, and retry policies.
- Identical client count, JVM heap/GC, and cluster topology.

Measure p95/p99, goodput, bytes, CPU/GC, CAS conflicts, and error rates. If sub-document mutations are faster for 1 request yet drive up index or CPU load at scale, investigate rather than generalizing.

## 41. Cases Where You Should Not Switch to Sub-Document

| Situation | Reason |
| --- | --- |
| Changing nearly the whole JSON | Full replace is simpler and may not cost more |
| Need to validate the entire aggregate | Read + CAS / full entity can be clearer |
| Many tightly coupled changes | 16-spec limit, complex business invariants |
| Multiple documents must change atomically | Requires transaction / saga / outbox |
| Entity uses complex converters | Raw SDK paths can easily break mapping |
| Mandatory lifecycle hooks/auditing | Direct SDK bypasses Spring Data callbacks |
| Small payloads, low traffic | Gains may not justify added complexity |
| Unstable index/positional array mutations | Needs CAS and schema redesign |
| Unsolved non-idempotent retry cases | Increments/appends risk duplication |
| Rapidly evolving schema versions | Path-level code is brittle without migrations |
| Hot documents with heavy contention | May need data modeling or sharding |
| Updating many docs via SQL++ predicates | `mutateIn` requires keys, cannot search sets |

Do not treat sub-document operations as a blanket replacement for `repository.save` everywhere. They are an optimization for **selective access patterns, stable schemas, and well-understood contracts**.

## 42. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `mutateIn` returns not-found | Wrong key, expired TTL, wrong collection | Check keyspace; do not auto-UPSERT |
| `replace("x.y")` fails | Path does not exist yet | Check schema or use intentional `upsert` |
| `upsert("x.y")` fails missing parent | Parent `x` does not exist | Initialize parent or use `createPath` |
| Path mismatch | Parent is scalar/array of wrong type | Schema migration / validation |
| Duplicate fields after SDK patch | Java property differs from mapped JSON field | Check `@Field` and converters |
| TTL reset after patch | Expiry not preserved | Use `preserveExpiry(true)` and test metadata |
| Counter incremented twice | Retried after ambiguous timeout | Add idempotency / reconciliation |
| Duplicate events in array | Non-idempotent append | Event IDs / dedupe; no blind retries |
| Status changed from forbidden state | Blind field replace | Read state + CAS |
| High CAS conflict rate | Many writers on same doc | Bounded retry or data redesign |
| Repo save fails after SDK patch | CAS changed | Reload entity and re-validate |
| Query misses new status | Index consistency lag | Check SQL++ scan consistency |
| Index write load did not drop | Indexed field still mutated | Measure index maintenance |
| Client bytes fell but p99 did not | Bottleneck elsewhere on server/network | Trace and benchmark |
| Reactive mutation never executes | Publisher never subscribed | Compose/subscribe properly |
| Batch updated only part of docs | Each key is independent | Use transaction or per-item results |
| Audit timestamp missing | Direct SDK skipped callbacks | Add spec/logic in gateway |
| Removing path crashes service | Path did not exist | Handle missing path explicitly |
| 17 specs rejected | Exceeds subdoc operation limit | Restructure model or use full replace |

## 43. Practice Scenario

An application has:

~~~text
commerce.sales.orders
commerce.checkout.carts
commerce.auth.otp_challenges
commerce.inventory.stock
~~~

Requirements:

1. Update only `shipping.city` on an 80 KiB order.
2. Increment only `metrics.viewCount`.
3. Write `status` and `updatedAt` in a single operation.
4. Transition an order from PAID to PACKED; forbid transitioning from CANCELLED.
5. Append shipping history events to a potentially long array.
6. Decrement OTP `attemptsRemaining` without extending the deadline.
7. Update `item[2]` while multiple users concurrently edit a cart.
8. Mark an order SHIPPED and decrement inventory in a separate document.
9. Reactive batch patch of 200 orders by key.
10. Migrate an endpoint from `repository.save` to SDK `mutateIn` without breaking converters.
11. A mutation times out after an increment: should the client retry immediately?
12. An index on `status` sees 1,000 updates/s: will subdoc definitely lower Index CPU?
13. A document is missing `shipping`: should you enable `createPath` or fail?
14. Collection has `maxTTL` of 10 minutes, order requires 1-hour lifetime: what must the patch watch out for?
15. Dataset has tiny 512-byte JSON documents: should all saves default to `mutateIn`?

**Guidance:**

- Case 1: `mutateIn(replace path)` with schema and permission checks.
- Case 2: `increment`, distinguishing retries and idempotency.
- Case 3: multiple specs in one `mutateIn`.
- Case 4: `lookupIn + CAS + mutateIn`, re-checking state after conflict.
- Case 5: `arrayAppend` with bounded size/dedupe or separate event documents.
- Case 6: fixed deadline, `preserveExpiry(true)`, CAS if counter/state constraints apply.
- Case 7: array positions suffer races; consider stable item IDs and CAS.
- Case 8: transaction/saga/outbox, not subdoc alone.
- Case 9: bounded `flatMap` with per-key outcomes.
- Case 10: verify `@Field`, `@Version`, lifecycle hooks, TTL, and serialization.
- Case 11: never blind-retry non-idempotent mutations.
- Case 12: index maintenance still occurs.
- Case 13: depends on schema contract; do not always auto-create.
- Case 14: check effective server `maxTTL` and expiry metadata.
- Case 15: benchmark alongside correctness; avoid over-engineering.

## 44. Production Checklist

- [ ] Identified the exact portion of JSON that truly needs updating.
- [ ] Verified document ID and bucket/scope/collection.
- [ ] Benchmarked full replace vs. `mutateIn` on realistic data sizes.
- [ ] Checked business paths requiring state transitions.
- [ ] Grouped related paths into one call where appropriate.
- [ ] Stayed within SDK/server spec-count limits per call.
- [ ] Distinguished path `upsert/replace/insert` from document `StoreSemantics`.
- [ ] Avoided document upsert for updates targeting expired documents.
- [ ] JSON paths match `@Field`/converters and persisted schema.
- [ ] Enabled `createPath()` only where business rules allow.
- [ ] Clear error handling for missing paths, array/type mismatches, and missing parents.
- [ ] Counters adhere to integer ranges and semantics.
- [ ] Array appends bounded; duplicate/ordering issues handled.
- [ ] Once-only/status transitions protected with CAS or equivalent.
- [ ] CAS conflict retries bounded and re-validate business conditions.
- [ ] Timeout retries distinguish idempotent vs. non-idempotent mutations.
- [ ] Direct SDK calls do not silently skip Spring Data auditing/callbacks/validation.
- [ ] Entity `@Version` and raw SDK CAS interactions clearly coordinated.
- [ ] TTL preserved or updated per policy, never silently reset.
- [ ] Server `maxTTL` verified in the exact target collection.
- [ ] Integration tests verify expiry metadata before and after patch.
- [ ] Atomicity tests confirm one failing spec prevents other specs from writing.
- [ ] Tests cover CAS mismatch and concurrent independent paths.
- [ ] Cross-path invariants tested, especially status and timestamps.
- [ ] Sub-document mutations are never treated as multi-key transactions.
- [ ] Authorization and tenant validation preserved.
- [ ] Durability/consistency held constant when comparing performance.
- [ ] SQL++/index visibility checked per requirements.
- [ ] Reactive publishers subscribed properly without blocking event loops.
- [ ] Batch mutations bound concurrency and handle partial failures.
- [ ] Metrics track KV p50/p95/p99 latency, throughput, and error rates.
- [ ] Logical payload/wire bytes and Data/Index service load measured.
- [ ] Never assumed server disk writes scale linearly with patch bytes.
- [ ] Rollback/migration plan ready when switching from `repository.save` to SDK.

## 45. Summary

**Sub-document `mutateIn`** is an effective optimization when the application **already knows the document key** and only needs to update a few JSON paths. It eliminates full-document GET/serialize/REPLACE cycles, combines multiple path edits **atomically within one document**, supports atomic counters and array operations, and trims hot-path bandwidth.

However, **atomicity does not replace CAS**, and CAS does not replace multi-document transactions. Root-document `StoreSemantics` differs from JSON path `upsert`; TTL can change unless `preserveExpiry` is configured properly; and direct SDK calls do not automatically invoke Spring Data converters, `@Version`, or lifecycle callbacks.

When deciding to replace `repository.save` or `Collection.replace` with `mutateIn`, start from the **business contract**, verify schema/CAS/TTL, design idempotency, and measure real workloads for **latency, bytes, throughput, index/write costs, and errors**. An optimization is only worthwhile when measured gains outweigh added complexity while preserving data correctness.
