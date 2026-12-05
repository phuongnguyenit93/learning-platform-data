# Combining CAS and Durability Requirements with Partial Updates

## 1. From Updating One JSON Field to Correctness in a Distributed System

In the **SPRING_DATA_COUCHBASE** module, the data access layer is built with Spring Data using document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection selection, indexes, TTL, CAS, transactions, and reactive APIs. The Couchbase Java SDK provides `Collection.lookupIn` and `Collection.mutateIn` to read/edit **specific JSON paths** without fetching and rewriting the whole document.

Even a small update can carry major consequences. For example, an operator transitions an order from `READY` to `SHIPPED`, recording a tracking code and a history event. Two questions must be answered at once:

1. **Are we editing the exact document version we validated?** This is the **CAS — Compare-And-Swap** problem.
2. **Once success is reported, how strongly has the mutation been persisted/replicated?** This is the **durability** problem.

Neither guarantee replaces the other:

- CAS detects whether the document changed since the prior read, preventing business decisions made on a stale snapshot.
- Durability requires Couchbase Server to reach a specified replication/persistence level before returning success.
- A multi-spec `mutateIn` provides **single-document atomicity**, with or without CAS or durability.
- A mutation using both CAS and durability still **does not become a transaction across multiple document keys**, does not automatically make retries exactly-once, and does not force SQL++ GSIs to observe the data immediately.

This lesson explains how to combine both mechanisms properly in the Java SDK, align them with Spring Data, handle errors/timeouts, and design executable integration tests on an appropriate Couchbase environment.

### Learning Outcomes

After this lesson, you will be able to:

1. Capture CAS from `LookupInResult` and pass it into `MutateInOptions.cas(...)`.
2. Distinguish the opaque CAS token from `schema_version`, timestamps, and application-managed Java version numbers.
3. Choose the right `DurabilityLevel` based on replication/persistence requirements and cluster topology.
4. Set both CAS **and** durability on a single `mutateIn`, including multi-spec requests.
5. Understand CAS mismatch errors, impossible durability writes, ambiguous timeouts, and proper retry workflows.
6. Handle non-idempotent operations such as `increment` and `arrayAppend`.
7. Avoid breaking TTL/expiry when patching JSON paths.
8. Coordinate with `@Version`, `CouchbaseTemplate.mutateInById`, repositories, and reactive APIs.
9. Design tests for concurrency, atomicity, failure injection, durability, and query consistency.

## 2. Sample Document and Business Invariant

Suppose bucket `shop`, scope `sales`, collection `orders` stores document key `order::1001`:

```json
{
  "_class": "order-document",
  "schema_version": 2,
  "customer_id": "customer::42",
  "shipping": {
    "status": "READY",
    "carrier": "VN-EXPRESS",
    "tracking_code": null,
    "last_operation_id": ""
  },
  "stats": {
    "status_transitions": 3,
    "views": 215
  },
  "history": [
    {
      "event_id": "evt::1001::ready",
      "type": "STATUS_CHANGED",
      "status": "READY",
      "at": "2026-11-20T10:00:00Z"
    }
  ]
}
```

Document key, CAS, and expiry are Couchbase metadata; CAS does not appear inside the sample JSON body. `schema_version` is an application-defined field, **distinct** from Couchbase CAS.

The `markShipped` use case requires:

- Allowing only the `READY → SHIPPED` transition.
- A valid tracking code and an authorized actor.
- Updating `shipping.status`, `tracking_code`, and `last_operation_id`, incrementing `status_transitions`, and appending to `history` **in one mutation**.
- Preventing stale-snapshot writes if another writer modified the document during checks.
- Ensuring the mutation meets the chosen durability level whenever the API reports success.

### 2.1. Why Are Both Requirements Needed?

With CAS alone, the server can acknowledge success at default durability without waiting for replicas or disk as business rules require.

With durability alone, two clients can both submit durably replicated mutations without respecting the initial `status` precondition. You would **very durably** persist an invalid state change.

Using multiple requests instead of one `mutateIn` applies CAS and durability to each call individually **without giving joint atomicity** to the whole workflow.

## 3. Four Distinct Concepts

| Concept | Core Question | Scope |
| --- | --- | --- |
| Atomicity | Do multiple JSON path specs commit together? | **One** `mutateIn` on **one document**. |
| CAS | Is the document still at the version that was read? | Compare-And-Swap across the **entire document**. |
| Durability | How strongly did the server replicate/persist the mutation before reporting success? | One mutation per durability/bucket config. |
| Query consistency | Do SQL++ queries through indexes observe the newly written mutation yet? | Query service/GSI; independent of CAS/durability. |

Two other properties often confused with these are:

- **Idempotency:** does retrying a command cause double effects?
- **Multi-document transactions:** do multiple document keys coordinate commit/rollback?

You cannot use `durability(MAJORITY)` instead of CAS, CAS instead of idempotency, or single-key `mutateIn` instead of a transaction spanning order and inventory.

```mermaid
flowchart TD
    A["Service: markShipped(orderId, operationId)"] --> B["lookupIn: status + lastOperationId + CAS"]
    B --> C{"Rules and operationId valid?"}
    C -->|"No"| D["Do not write; return conflict or already processed"]
    C -->|"Yes"| E["mutateIn: multiple specs + CAS + DurabilityLevel"]
    E --> F{"Outcome"}
    F -->|"Success"| G["Atomic mutation; durability satisfied"]
    F -->|"CAS mismatch"| H["Re-read and re-evaluate"]
    F -->|"Clear spec error"| I["No partial mutation committed"]
    F -->|"Ambiguous/timeout"| J["Never retry blindly; reconcile operationId and body"]
```

## 4. Initializing the SDK Collection Against the Right Target

Assume `Cluster` is configured securely via Spring application setup and reused long-term.

```java
import java.util.List;
import java.time.Duration;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.LookupInSpec;
import com.couchbase.client.java.kv.LookupInResult;
import com.couchbase.client.java.kv.MutateInSpec;
import com.couchbase.client.java.kv.MutateInOptions;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.core.msg.kv.DurabilityLevel;

Collection orders = cluster.bucket("shop")
    .scope("sales")
    .collection("orders");

String orderId = "order::1001";
```

`Collection` here is Couchbase SDK `com.couchbase.client.java.Collection`, not `java.util.Collection`. Collection routing must match `CouchbaseRepository` or `CouchbaseTemplate` if both read/write this entity.

Never open and close a `Cluster` per HTTP request. In multi-tenant services, selecting bucket/scope/collection must follow tested authorization and routing policies.

### 4.1. Core Method Surface

```java
LookupInResult snapshot =
    orders.lookupIn(orderId, List.of(
        LookupInSpec.get("shipping.status")
    ));

MutateInResult changed = orders.mutateIn(
    orderId,
    List.of(MutateInSpec.replace(
        "shipping.status", "SHIPPED")),
    MutateInOptions.mutateInOptions()
        .cas(snapshot.cas())
        .durability(DurabilityLevel.MAJORITY)
);
```

This snippet shows **CAS and durability configured inside the same `MutateInOptions`**. In real business logic, validate status and preconditions from the snapshot before mutating; passing CAS without validating rules does not automatically make logic right.

## 5. What Is CAS?

**CAS — Compare-And-Swap** is a version token for a Couchbase document. The server returns CAS alongside read or write results. When a client supplies a prior CAS on a mutation, the server permits the mutation only if the document still holds that version.

Example:

1. Client A runs `lookupIn` on the document at CAS `C1`.
2. Client B updates `stats.views`, changing CAS to `C2`.
3. Client A sends `mutateIn` with `.cas(C1)`.
4. The server detects the version mismatch and rejects with CAS mismatch without committing Client A's specs.

This prevents A from writing based on pre-B state.

### 5.1. CAS Is an Opaque Token

The Java SDK represents CAS as a `long`, yet you **must never**:

- Increment CAS via `cas + 1`.
- Use `cas > previousCas` to infer business ordering.
- Equate CAS with timestamps, revision counters, `schema_version`, or `@Version` from another system.
- Predict the next CAS value.
- Compare CAS values across two different documents as a global logical clock.

Treat CAS strictly as a server-issued token and echo that exact token back in conditional mutations.

### 5.2. CAS Is Document-Wide Version Metadata

CAS is **not a per-field lock on `shipping.status`**. Any successful mutation on the document—even incrementing `stats.views` or modifying related metadata—changes CAS.

This protects a consistent snapshot, at the cost of higher conflict rates if high-frequency counters and critical workflows share one hot document.

## 6. Reading Values and CAS in One `lookupIn`

Because business rules depend on `shipping.status` and `last_operation_id`, fetch them in one request:

```java
LookupInResult snapshot = orders.lookupIn(
    "order::1001",
    List.of(
        LookupInSpec.get("shipping.status"),
        LookupInSpec.get("shipping.last_operation_id"),
        LookupInSpec.get("shipping.tracking_code")
    )
);

String status =
    snapshot.contentAs(0, String.class);
String previousOperation =
    snapshot.contentAs(1, String.class);
String previousTracking =
    snapshot.contentAs(2, String.class);
long expectedCas = snapshot.cas();
```

In the sample JSON, `last_operation_id` is an empty string and `tracking_code` is JSON null. Depending on the serializer, `contentAs(2,String.class)` returns Java null; test this behavior against your actual dependency.

Specs inside the same `lookupIn` run against **the same document version**, not three reads at three different moments. `snapshot.cas()` corresponds to that exact version.

### 6.1. Spec Index vs. Array Index

`contentAs(1, String.class)` reads the **second spec** in `List.of(...)`. It does not refer to array path `history[1]`. If you reorder specs, update decoding indexes accordingly; use named index constants for longer spec lists.

### 6.2. MISSING Differs from NULL

- `LookupInSpec.get("shipping.tracking_code")` reads an existing path holding JSON null.
- If `shipping.tracking_code` is **MISSING**, `get` throws `PathNotFound` when reading content.
- `LookupInSpec.exists(path)` checks optional fields without fetching their values.
- A wrong-type parent is distinct from a missing path.

Never catch all of these errors and invent default values, which can mask schema drift.

## 7. Using CAS to Protect Conditional State Transitions

Validate domain rules in the application layer before writing:

```java
if (!"READY".equals(status)) {
    throw new IllegalStateException(
        "Order status no longer allows shipping");
}

if (trackingCode == null || trackingCode.isBlank()) {
    throw new IllegalArgumentException(
        "Tracking code is required");
}
```

`trackingCode` represents validated input from the business request. Add actor authorization and operation ID checks as well, since JSON mutations have no idea who is allowed to change `shipping.status`.

### 7.1. Why Checking Beforehand Is Not Enough

Between `lookupIn` and `mutateIn`, another client can cancel the order, switch the carrier, or overwrite the status. That is a **time-of-check to time-of-use (TOCTOU)** race.

If you send `MutateInSpec.replace(...)` without CAS, your mutation can succeed against the newer version even though `READY` no longer holds. Pass `.cas(snapshot.cas())` to catch concurrent changes.

## 8. What Durability Is and What It Is Not

In Couchbase's architecture, a mutation is processed on the active node owning that vBucket, and Couchbase Server handles replication and persistence across the topology.

The default setting **without enhanced durability** allows the server to acknowledge success from the active node without waiting for extra client-requested replication or persistence steps.

When `DurabilityLevel` is specified, Couchbase Server performs a **Durable Write / SyncWrite** at the requested level. A durable mutation returns success only after that level is satisfied; stronger durability can raise latency and reduce availability during node or replica failures.

**Never treat durability as:**

- A guarantee that SQL++ queries immediately see the mutation via GSI.
- A guarantee that data stays alive if you delete the document or its TTL expires.
- A guarantee that a command runs only once on retries.
- A guarantee that business rules were validated before writing.
- A guarantee of atomicity across mutations on multiple document keys.

A multi-spec `mutateIn` is already atomic **within one document** even without enhanced durability. Durability adds guarantees around replication and persistence.

## 9. Java SDK `DurabilityLevel` Options

The Java SDK uses `com.couchbase.client.core.msg.kv.DurabilityLevel`.

| Java Enum | Success Condition | Short Explanation |
| --- | --- | --- |
| `NONE` | No enhanced durability requested on the SDK call | Active node may acknowledge after in-memory processing per default semantics. |
| `MAJORITY` | Mutation resides in memory on a **majority** of Data Service nodes for that vBucket | Waits for majority replication, not disk persistence. |
| `MAJORITY_AND_PERSIST_TO_ACTIVE` | Majority in memory **and** persisted to disk on the active node | Adds active-node disk durability. |
| `PERSIST_TO_MAJORITY` | Mutation persisted to disk on a **majority** of relevant nodes | Strongest persistence requirement; typically highest latency. |

"Majority" depends on **the configured replica count for the bucket and the vBucket topology**, not an arbitrary count of unrelated nodes.

### 9.1. `MAJORITY` Does Not Mean Persist-to-Disk

```java
MutateInOptions options = MutateInOptions.mutateInOptions()
    .durability(DurabilityLevel.MAJORITY);
```

This requests in-memory replication to a majority. If policy requires proof of disk persistence, choose a level with `PERSIST` and verify your storage engine/topology supports it.

### 9.2. `MAJORITY_AND_PERSIST_TO_ACTIVE`

```java
MutateInOptions options = MutateInOptions.mutateInOptions()
    .durability(
        DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE);
```

In addition to majority memory replication, the active node must flush the mutation to disk. Stronger than `MAJORITY`, yet differs from `PERSIST_TO_MAJORITY` in how many nodes persist.

### 9.3. `PERSIST_TO_MAJORITY`

```java
MutateInOptions options = MutateInOptions.mutateInOptions()
    .durability(DurabilityLevel.PERSIST_TO_MAJORITY);
```

This requires disk persistence across a majority. It can significantly increase latency in some workloads; never enable it blindly on every view counter just to feel "safest" when SLAs do not require it.

### 9.4. Bucket Minimum Durability

Couchbase Server lets you configure a **minimum durability level** on a bucket. When both client and bucket specify durability, the effective level is the **stronger** of the two per server policy. Passing `durability(NONE)` from the SDK does not downgrade the bucket's enforced minimum.

Document both the SDK configuration **and** the bucket configuration in runbooks; reading Java code alone may not show the effective durability.

## 10. Topology, Replica Count, and Satisfying Durability

Calling `durability(MAJORITY)` cannot conjure replica nodes out of thin air.

Conceptual overview:

| Bucket Configuration | Relevant Majority | What to Watch |
| --- | --- | --- |
| 0 replicas | 1 node | Majority is met by one node, yet there is zero replica redundancy. |
| 1 replica | 2 nodes (active + replica) | If one replica node is unavailable, durable writes can fail to reach majority. |
| 2 replicas | 2 of 3 copies | Majority spans the full set of vBucket copies. |
| Ephemeral bucket | Supports `MAJORITY` per server docs | Do not pick disk-persistence levels incompatible with the engine. |

The numbers above illustrate majority tables in Couchbase Server documentation; in real deployments, check your server version, supported replicas, vBucket/failover state, and bucket type.

### 10.1. Choose Durability by Data Criticality, Not Habit

- View/click stats where tiny loss on a crash is acceptable: consider default or lower-cost options.
- Critical order states: `MAJORITY` or higher persistence per operational requirements.
- Records requiring survival across disk/node failures: evaluate `MAJORITY_AND_PERSIST_TO_ACTIVE` or `PERSIST_TO_MAJORITY`.
- Ephemeral buckets: avoid unsupported disk-persistence options.

There is no one-size-fits-all recommendation. Base decisions on RPO/RTO, latency SLAs, cluster topology, and domain semantics.

## 11. Combining CAS and Durability in **One** `mutateIn`

This is the core pattern of the lesson.

```java
import com.couchbase.client.core.msg.kv.DurabilityLevel;

MutateInOptions options = MutateInOptions.mutateInOptions()
    .cas(expectedCas)
    .durability(DurabilityLevel.MAJORITY)
    .timeout(Duration.ofSeconds(5));

MutateInResult result = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", trackingCode)
    ),
    options
);

long newCas = result.cas();
```

Key properties here:

- CAS enforces that the document still matches the checked version.
- Both JSON path mutations belong to **one atomic request**.
- Durability applies to **the entire document mutation**, not only the first spec.
- `timeout(...)` bounds client wait time per SDK options; it **never turns a timeout into proof the mutation did not occur**.
- `newCas` is the **post-write** CAS when the mutation reports success.

### 11.1. Not Two Independent Writes

Wrong way to preserve joint atomicity:

```java
// Two different requests — no joint atomicity:
orders.mutateIn(orderId, List.of(
    MutateInSpec.replace("shipping.status", "SHIPPED")
), options);

orders.mutateIn(orderId, List.of(
    MutateInSpec.upsert(
        "shipping.tracking_code", trackingCode)
), MutateInOptions.mutateInOptions()
    .durability(DurabilityLevel.MAJORITY));
```

Even though both calls set `durability(MAJORITY)`, there is a gap between the two writes; the first can succeed while the second fails. Notice the second request **passes no CAS**, since the first call's CAS invalidated the earlier value; any conditional step would have to re-read and re-evaluate before using a new CAS. Never rely on two calls like this for workflow atomicity.

### 11.2. Do Not Build a Spec List and Loop Over Separate Calls

Holding a `List<MutateInSpec>` proves nothing about atomicity if an adapter loops and executes each spec in a separate `mutateIn`. Code reviews and integration tests must verify **one single call** carries all specs.

## 12. Complete Example: Transitioning an Order to SHIPPED

Now we combine event and counter updates with CAS + durability.

### 12.1. Step A — Read Snapshot

```java
LookupInResult snapshot = orders.lookupIn(
    orderId,
    List.of(
        LookupInSpec.get("shipping.status"),
        LookupInSpec.get("shipping.last_operation_id")
    )
);

String oldStatus = snapshot.contentAs(0, String.class);
String lastOperation =
    snapshot.contentAs(1, String.class);
long cas = snapshot.cas();
```

### 12.2. Step B — Validate Preconditions

```java
String operationId = "ship::1001::request-001";
String trackingCode = "VN123456";

if (operationId.equals(lastOperation)) {
    // Marker from an earlier request was already seen.
    // Reconcile fields/events per policy before
    // returning "already completed", without incrementing the counter again.
    return;
}

if (!"READY".equals(oldStatus)) {
    throw new IllegalStateException(
        "Order is not in READY state");
}

if (trackingCode.isBlank()) {
    throw new IllegalArgumentException(
        "Invalid tracking code");
}
```

This snippet is an illustrative method body, not a complete Java class method. Actor authorization, tracking format, event ID, and status/carrier relationships still need validation in the domain service.

### 12.3. Step C — Construct the Event JSON

```java
JsonObject event = JsonObject.create()
    .put("event_id", operationId)
    .put("type", "SHIPPED")
    .put("tracking_code", trackingCode)
    .put("at", "2026-11-25T09:00:00Z");
```

### 12.4. Step D — Send **One** Durable Conditional Mutation

```java
MutateInResult changed = orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.upsert(
            "shipping.tracking_code", trackingCode),
        MutateInSpec.replace(
            "shipping.last_operation_id", operationId),
        MutateInSpec.increment(
            "stats.status_transitions", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event))
    ),
    MutateInOptions.mutateInOptions()
        .cas(cas)
        .durability(
            DurabilityLevel.MAJORITY_AND_PERSIST_TO_ACTIVE)
        .timeout(Duration.ofSeconds(10))
);

long afterCas = changed.cas();
long transitions = changed.contentAs(3, Long.class);
```

Notice **`contentAs(3, Long.class)`** reads the output of the fourth spec (`increment`). This is the **spec index**, not an array index like `history[3]`.

### 12.5. What Does the Updated Record Contain?

When the request succeeds:

- `shipping.status = "SHIPPED"`.
- `shipping.tracking_code = "VN123456"`.
- `shipping.last_operation_id` holds the operation ID.
- `stats.status_transitions` incremented once **for that request**.
- `history` received the new event.
- All changes belong to **one atomic mutation on the document key**.
- The server satisfied the requested durability level (or a stronger bucket minimum if configured).

One thing **not** yet guaranteed solely by the code above: system-wide exactly-once command execution, because lost responses on retries or overwriting the single marker by another request must be handled explicitly.

## 13. Outcome Matrix for Mutations with CAS and Durability

| Scenario | Do the Specs Commit? | Handling Strategy |
| --- | --- | --- |
| CAS matches, specs valid, durability met | Yes, atomically | Read `MutateInResult` and new CAS; proceed as success. |
| CAS mismatch | Mutation based on stale CAS is rejected | Re-read snapshot and re-evaluate rules. |
| One spec has invalid path/type | Multi-spec mutation does not partially commit | Fix schema/mapping or input data. |
| Unauthorized on collection | Mutation forbidden | Fix authorization/RBAC; do not retry indefinitely. |
| Durability impossible on topology | Server cannot meet requested level | Inspect topology, bucket, and errors; never silently downgrade. |
| Network/timeout during durable write | **Unknown** whether committed or not | Readback, operation ID, reconciliation; no blind retry. |
| Server committed, success response lost | Client observes timeout | Reconcile state before resending non-idempotent specs. |

Never write `catch (Exception) { retrySameMutation(); }`. Each failure category requires a distinct policy.

## 14. CAS Mismatch: Protecting Snapshots Without Blocking Every Concurrent Write

Two clients can append independent events without running `lookupIn` first. Couchbase executes separate server-side operations on the same document safely without causing lost updates.

When a write decision depends on a read value, however, CAS plays a crucial role.

### 14.1. Race Scenario

```text
A reads shipping.status = READY, CAS = C1
B changes status = CANCELLED, CAS becomes C2
A sends replace status = SHIPPED with CAS = C1
Server rejects A (CAS mismatch)
```

Without CAS, A overwrites `SHIPPED` after B, even though `CANCELLED` forbids that transition.

### 14.2. An Unrelated Change Also Changes CAS

```text
A reads READY, CAS = C1
B increments stats.views -> CAS = C2
A sends SHIPPED with CAS = C1
A hits a conflict, even though shipping.status is still READY
```

This is a **document-level conflict**, not a server bug. A can re-read, confirm status is still `READY`, and retry with the new CAS. Still, if view increments fire continuously, conflict rates climb.

### 14.3. Avoiding Unnecessary Contention

If an order document holds an extremely hot view counter, consider:

- Splitting `stats.views` into a separate document when eventual consistency is acceptable.
- Recording view events or batching aggregates instead of mutating on every view.
- Using CAS only when rules actually depend on a snapshot.
- Keeping core order transitions on a document with lower write contention.
- Measuring CAS mismatch rates before changing schemas.

Splitting keys sacrifices shared atomicity between core order fields and the view counter; accept that trade-off intentionally or redesign invariants.

## 15. Retrying CAS Properly

On CAS mismatch:

1. Re-read relevant fields and CAS in one `lookupIn`.
2. Check whether the operation ID was already applied.
3. Verify the current status still permits the transition.
4. If needed, rebuild the event, indexes/values, and mutation specs from the new snapshot.
5. Write with the new CAS, bounding attempts and backoff.
6. Return a conflict or escalate to business handling if state is no longer valid.

**Never** grab a new CAS and resend **the exact same stale business decision** without re-evaluating.

### 15.1. Bounded Retry Pseudocode

```text
for attempt in 1..MAX_ATTEMPTS:
    snapshot = lookupIn(status, last_operation_id)
    if last_operation_id == my_operation_id:
        verify persisted state, return already-applied
    if status != READY:
        return business-conflict

    try:
        mutateIn(specs, cas=snapshot.cas, durability=MAJORITY)
        return success
    catch CAS_MISMATCH:
        backoff_and_re-read

return concurrent-update-conflict
```

This pseudocode **retries only clear CAS mismatches**. Timeouts and ambiguous durability errors require separate handling because the mutation may already have happened. External side effects require idempotency, transactions, or an outbox.

### 15.2. Is CAS a Pessimistic Lock?

No. CAS is **optimistic concurrency**: clients read, evaluate, and attempt writes while the server catches version changes. Couchbase also provides get-and-lock / explicit locking for other scenarios, yet locking is not the default for every update since locks increase contention and latency.

## 16. Why Does Durability Not Solve CAS Conflicts?

Two high-durability mutations can still execute **against two different versions**.

```text
Client A: reads READY at C1
Client B: writes CANCELLED with PERSIST_TO_MAJORITY -> succeeds, CAS C2
Client A: writes SHIPPED with PERSIST_TO_MAJORITY, without CAS
```

If A omits CAS, the server accepts and durably persists A's mutation, leaving an illegal `SHIPPED` state after `CANCELLED`.

**Durability answers "how strongly was this persisted," not "should this change be allowed."**

Combining both in one request achieves:

- CAS verifies the version.
- Specs update atomically on the document.
- The server waits for the required durability level before acknowledging success.

## 17. Pending Durable Writes: Another Operational State

With SyncWrite, the server may hold a mutation in a **pending** state while waiting for replication/persistence. While pending, other clients must not see an uncommitted mutation as finalized; competing mutations on the same key may encounter **SYNC_WRITE_IN_PROGRESS** or an equivalent retryable error handled by SDK policy.

Consequences:

- Latency rises when replicas are slow or disks are saturated.
- New requests on the same hot key may stall or hit retryable errors.
- A failover or rebalance while pending can yield ambiguous outcomes.
- Arbitrarily cranking up timeouts will not fix an unhealthy topology—it only makes clients wait longer.
- Monitoring must separate CAS conflicts, impossible durability, and write-in-progress errors.

Never assume a pending request already succeeded; nor should you downgrade to `NONE` to "clear pending writes" without business approval of reduced durability guarantees.

## 18. Timeouts and Ambiguous Outcomes: The Riskiest Failure Mode

A durable mutation can hit:

1. Client sends CAS + multi-spec mutation.
2. Server applies, replicates, and persists per protocol.
3. The success response is lost on the wire.
4. Client hits a timeout.

From the client's perspective, **you cannot assume** the mutation never ran just because no response arrived.

The Couchbase Java SDK distinguishes timeouts such as `AmbiguousTimeoutException` and `UnambiguousTimeoutException`, plus durability errors such as `DurabilityAmbiguousException` depending on scenario/version. Check exact exception types, causes, and error contexts against your dependency; never assume every timeout is unambiguous.

### 18.1. Three Conclusions You Must Never Conflate

| Observed Result | Valid Conclusion |
| --- | --- |
| API returns `MutateInResult` | Server confirmed the mutation under the effective durability policy. |
| API throws clear CAS mismatch | That request's mutation at that CAS was rejected; re-read. |
| API throws ambiguous timeout/durability error | Unknown whether mutation committed; must reconcile. |

Timeouts can also happen before the request is processed. The key is **separating known outcomes from unknown outcomes** instead of guessing.

### 18.2. Never Blindly Retry `increment` and `arrayAppend`

If a mutation contains:

```java
List.of(
    MutateInSpec.increment(
        "stats.status_transitions", 1),
    MutateInSpec.arrayAppend(
        "history", List.of(event))
)
```

and the response is lost, resending can:

- Increment the counter twice.
- Append a duplicate event.
- Corrupt audits or reports.
- Break downstream workflows.

High durability does not make those two specs idempotent.

## 19. Idempotency Markers Inside the Same Document

A common pattern embeds `operationId` inside the document **in the same atomic mutation** as internal side effects:

```java
String operationId = "ship::1001::request-001";

orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.replace(
            "shipping.last_operation_id", operationId),
        MutateInSpec.increment(
            "stats.status_transitions", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event))
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
        .durability(DurabilityLevel.MAJORITY)
);
```

Thanks to atomicity, whenever the marker is written by a successful request, the counter and history from that request were written too.

### 19.1. A Single Marker Field Is Insufficient for Long-Term Exactly-Once

If `last_operation_id` keeps only the most recent command, another command overwrites it. A delayed retry of the older command will no longer see its own ID, risking double execution unless business rules prevent it.

When strong deduplication is required:

- Maintain a bounded marker/log structure retaining enough operation IDs.
- Or create an event document keyed by operation ID to enforce uniqueness.
- When marker and payload live in **two documents**, use transactions or reconciliation, since one `mutateIn` is never atomic across two keys.
- Enforce authorization, retention, schema version, and auditing.
- Re-read state to distinguish "applied," "not applied," and "undetermined."

Never claim CAS + durability alone guarantees exactly-once execution for HTTP requests, message consumers, or external payments.

## 20. Reconciling State After an Ambiguous Write

A readback flow:

```java
LookupInResult verification = orders.lookupIn(
    orderId,
    List.of(
        LookupInSpec.get("shipping.status"),
        LookupInSpec.get("shipping.last_operation_id"),
        LookupInSpec.get("shipping.tracking_code")
    )
);

String state = verification.contentAs(0, String.class);
String marker = verification.contentAs(1, String.class);
String savedTracking =
    verification.contentAs(2, String.class);
```

If the marker matches `operationId`, status/tracking match, and the contract guarantees the marker is written **together** with counter/event, you have strong evidence the command applied. Still, full certainty requires considering marker overwrites, newer document versions, failover, and event-retention rules.

If the marker **does not match**, do not assume the command never ran; another command may have overwritten the marker. Follow business reconciliation logic next.

### 20.1. Readback Does Not Replace Durability

Reading updated JSON on the active node after a timeout **does not prove** the prior request satisfied `PERSIST_TO_MAJORITY`. You may be observing another write or an unpersisted version. To verify durability SLAs, rely on server confirmation or protocol-aware verification rather than a single `lookupIn`.

## 21. Classifying Errors When Combining CAS and Durability

| Error Category | General Meaning | Handling Approach |
| --- | --- | --- |
| `CasMismatchException` | Document version does not match expected CAS | Re-read all conditions; bounded retry. |
| `PathNotFoundException` | JSON path missing when operation requires existence | Check schema/contract; do not blindly CAS-retry. |
| `PathExistsException` | Insert on an existing field | Check business conflict or idempotency state. |
| `PathMismatchException` | Parent/path has wrong JSON type | Migration or fix producer. |
| Durability impossible/unavailable | Topology/bucket cannot satisfy requested durability | Inspect cluster/replicas/engine; never silently downgrade. |
| Durability ambiguous | Server could not confirm durable write outcome | State verification, idempotency, reconciliation. |
| `AmbiguousTimeoutException` | Outcome may already have occurred | Never blindly retry non-idempotent specs. |
| `UnambiguousTimeoutException` | SDK knows that request caused no side effect | May retry per policy after checking context. |
| SyncWrite in progress | Another durable mutation is pending on this key | Bounded retry/backoff; inspect topology/latency. |
| Permission/authentication | Insufficient permissions on collection | Fix RBAC/authorization; do not lower durability. |
| Serializer/validation | Non-JSON-compatible or domain-invalid input | Fix contract; do not retry infrastructure. |

Exact exception names and wrapping depend on SDK/server version and sync/async/reactive mode. In integration tests, inspect causes and error contexts rather than catching a single broad exception class.

### 21.1. Category-Based Error Handling Pattern

```text
CAS_MISMATCH:
    read latest document -> re-evaluate domain -> bounded retry

INVALID_PATH / INVALID_TYPE / PERMISSION:
    stop; report contract or authorization error

DURABILITY_IMPOSSIBLE:
    alert operations; do not silently use NONE

AMBIGUOUS_TIMEOUT / DURABILITY_AMBIGUOUS:
    readback + operation-id reconciliation
    retry only with a proven safe strategy

SUCCESS:
    expose result and new CAS
```

This is architectural pseudocode, not a Java exception classifier signature. Build typed error translation in your adapter, especially when raw SDK calls coexist with Spring `DataAccessException`.

## 22. Deadlines and Timeouts: Set by SLA, Not Guesswork

```java
MutateInOptions options = MutateInOptions.mutateInOptions()
    .cas(expectedCas)
    .durability(DurabilityLevel.PERSIST_TO_MAJORITY)
    .timeout(Duration.ofSeconds(10));
```

Notes:

- Multi-node disk persistence takes longer than memory replication.
- Too-short timeouts produce frequent ambiguous outcomes, inflating reconciliation load.
- Too-long timeouts can push request chains/HTTP latency past SLAs.
- The server applies its own SyncWrite timeout; client and server timeouts do not always match.
- You can enforce an end-to-end application deadline, yet cancelling a `Mono` or future never guarantees the server has not already processed the mutation.

Base settings on real benchmarks: p95/p99 durable latency, topology, disk I/O, replica availability, and error rates. No single constant fits every deployment.

## 23. TTL/Expiry: Another Metadata Field Not to Overlook

When patching JSON with CAS/durability, keep the expiry policy explicit. `MutateInOptions` supports:

- `expiry(Duration)` or `expiry(Instant)` to set expiry.
- `preserveExpiry(true)` to retain existing expiry on supporting Couchbase Servers (per Javadoc, Server 7.0+).

### 23.1. Setting CAS, Durability, and Preserve Expiry Together

```java
MutateInOptions options = MutateInOptions.mutateInOptions()
    .cas(expectedCas)
    .durability(DurabilityLevel.MAJORITY)
    .preserveExpiry(true)
    .timeout(Duration.ofSeconds(5));

orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    ),
    options
);
```

In this scenario, the goal is **not altering the existing expiration timestamp**. Never assume patch APIs preserve expiry automatically without specifying the option.

### 23.2. Setting a New Expiry Is a Different Policy

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.upsert(
            "shipping.tracking_code", trackingCode)
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
        .durability(DurabilityLevel.MAJORITY)
        .expiry(Duration.ofDays(30))
);
```

This is purely a syntax example. **Never apply a 30-day TTL to long-lived order records** if retention policy forbids it. Document expiration deletes the entire order, not only the tracking field.

### 23.3. Durability Does Not Prevent Planned Expiry

Even if a mutation achieves `PERSIST_TO_MAJORITY`, the document still expires and gets deleted when its TTL elapses. Durability and retention solve two orthogonal problems.

## 24. Integrating with `CouchbaseTemplate` in Spring Data

In Spring Data Couchbase versions supporting `mutateInById` (documented from 5.1 onward), Template supports these path operations:

- `withInsertPaths`.
- `withUpsertPaths`.
- `withReplacePaths`.
- `withRemovePaths`.

Template provides `withCasProvided()` to supply CAS from `@Version` during mutations.

### 24.1. Entity with `@Version`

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

    // Getters, setters, constructors, and domain validation.
}
```

This entity is a minimal model; real fields must reflect the order contract and `Shipping` mapping. CAS inside `@Version` must come from an actual prior read, never a guessed number.

### 24.2. Template Mutation with CAS

```java
// patch has @Id and validated shipping.status.
// patch.setVersion(casFromPreviouslyReadEntity);

couchbaseTemplate.mutateInById(OrderDocument.class)
    .withReplacePaths("shipping.status")
    .withCasProvided()
    .one(patch);
```

Per the Spring Data reference, Template Sub-document mutations **do not send CAS by default**; `withCasProvided()` signals intent to send the entity's version. Behavior when version is missing or stale must be tested against your resolved dependencies.

### 24.3. Template Durability

The Spring Data fluent API supports durability options, such as `withDurability(DurabilityLevel.MAJORITY)` on supporting operations/versions. When you need to **combine durability with CAS for a Sub-document mutation**, verify the fluent interface signatures/Javadoc for your exact Spring Data version before finalizing the chain. In documented APIs, `withCasProvided()` returns the paths-step group; therefore call `withDurability` **before** `withReplacePaths` and `withCasProvided` to avoid compile-time errors from fluent return types.

Technical-intent example:

```java
// Verify at compile time against your active version:
couchbaseTemplate.mutateInById(OrderDocument.class)
    .withDurability(DurabilityLevel.MAJORITY)
    .withReplacePaths("shipping.status")
    .withCasProvided()
    .one(patch);
```

If fluent types or overloads in your dependency do not allow chaining exactly like this, use `withOptions(...)` if supported in Javadoc, or use SDK `Collection.mutateIn` with explicit `MutateInOptions`. **Never split into two separate mutations just to pass CAS and durability**, as doing so breaks joint workflow atomicity.

### 24.4. Important Boundary with the Java SDK

Raw `Collection.mutateIn`:

- Takes **document key** and raw JSON path specs.
- Does not read `@Version` from a Java entity automatically.
- Does not invoke Spring Data auditing callbacks, Bean Validation, or domain methods.
- Does not perform `@Field` renaming or custom converters.
- Requires the application to supply CAS and `DurabilityLevel` explicitly.

Template:

- Takes entity type, property paths, and entity values.
- Integrates Spring Data mapping per version and operation.
- Exposes only a documented subset of Sub-document mutations.
- Should not be assumed to have fluent equivalents for every SDK `arrayAppend`/`increment`/`lookupIn` method.

When a mutation combines `status` + `counter` + `history.append` in **one atomic request**, the SDK is the clear choice if your Template version does not expose all required specs.

## 25. `@Version`, Full-Entity Save, and Raw SDK Writing to One Document

Suppose:

1. Service A reads `OrderDocument` via repository at CAS `C1`.
2. Service B uses SDK `mutateIn` to increment `stats.views` with stronger durability; CAS becomes `C2`.
3. Service A calls `repository.save(orderAtC1)`.

If `@Version` optimistic locking is configured properly, step 3 rejects the stale entity as a conflict. This is **data-protection behavior**, not a bug to swallow and overwrite blindly.

If entity versioning/locking is omitted, a full-document save can overwrite fields updated by the SDK after Service A's read.

### 25.1. CAS Does Not Carry Durability Across Other Saves

Service B's SDK mutation using `durability(PERSIST_TO_MAJORITY)` does not apply that durability policy to Service A's repository save. Each mutation uses the effective durability from its own options, `@Document`, or bucket minimum.

Never assume the whole application shares one durability level just because one adapter uses a high level.

### 25.2. Document Mapping Is a Storage Contract

If Java property `trackingCode` maps to `tracking_code` via `@Field`, the SDK path must be `shipping.tracking_code` matching stored JSON. A CAS/durable update to **the wrong JSON path** will durably persist a field invisible to entity readers.

Durability is not schema validation.

## 26. Async and Reactive: Guarantees Stay Intact, Signals Change

The Couchbase SDK offers async `CompletableFuture` and reactive `Mono`. These options change how I/O is awaited and composed, **not CAS or durability semantics**.

### 26.1. `CompletableFuture`

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<MutateInResult> future =
    orders.async().mutateIn(
        orderId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED")
        ),
        MutateInOptions.mutateInOptions()
            .cas(expectedCas)
            .durability(DurabilityLevel.MAJORITY)
    );

CompletableFuture<Long> casFuture =
    future.thenApply(MutateInResult::cas);
```

When a future completes exceptionally, unwrap `CompletionException` to distinguish CAS mismatches, timeouts, and durability errors. Never use `exceptionally` to return a fake success and ignore mutation reconciliation.

### 26.2. Reactive SDK

```java
import reactor.core.publisher.Mono;

Mono<MutateInResult> mutation = orders.reactive()
    .mutateIn(
        orderId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED")
        ),
        MutateInOptions.mutateInOptions()
            .cas(expectedCas)
            .durability(DurabilityLevel.MAJORITY)
    );
```

Publishers must be subscribed/verified for I/O to happen. A `Mono` completing normally confirms the SDK received acknowledgment under the durability policy; if the publisher errors, classify the failure before retrying.

### 26.3. Reactive Lookup Followed by CAS-Guarded Mutate

```java
Mono<MutateInResult> conditional = orders.reactive()
    .lookupIn(
        orderId,
        List.of(LookupInSpec.get("shipping.status"))
    )
    .flatMap(snapshot -> {
        String current =
            snapshot.contentAs(0, String.class);

        if (!"READY".equals(current)) {
            return Mono.error(
                new IllegalStateException(
                    "Invalid shipping transition"));
        }

        return orders.reactive().mutateIn(
            orderId,
            List.of(MutateInSpec.replace(
                "shipping.status", "SHIPPED")),
            MutateInOptions.mutateInOptions()
                .cas(snapshot.cas())
                .durability(DurabilityLevel.MAJORITY)
        );
    });
```

`flatMap` does not eliminate races between the two operations; **CAS does**. If you also want to append an event and increment a counter on the transition, include all specs in that same `mutateIn` inside `flatMap`.

### 26.4. Never Use Unconditional Reactive Retries

Applying `retry(3)` to the entire pipeline can re-run `increment` or `arrayAppend` after an ambiguous outcome. Retry only proven safe failure categories and operations: CAS mismatches require re-reading domain state, and ambiguous durability requires reconciling idempotency markers.

## 27. Multi-Spec Atomicity with Durability

A mutation can bundle multiple operations:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.replace(
            "shipping.last_operation_id", operationId),
        MutateInSpec.increment(
            "stats.status_transitions", 1),
        MutateInSpec.arrayAppend(
            "history", List.of(event))
    ),
    MutateInOptions.mutateInOptions()
        .cas(expectedCas)
        .durability(DurabilityLevel.MAJORITY)
);
```

If one spec fails with `PathNotFound` or `PathMismatch`, **the entire `mutateIn` does not commit**; the server never commits the counter while rejecting status in the same request. That is Sub-document atomicity, not an extra effect of durability.

Per Java SDK docs, each `lookupIn`/`mutateIn` accepts at most **16 specs**. Splitting a >16-spec request into two calls breaks joint atomicity even if both pass CAS and durability individually.

### 27.1. Distinguishing Spec Errors from Ambiguous Durability

- Clearly rejected invalid spec: nothing partially committed.
- Clear CAS mismatch: none of that request's edits committed.
- Timeout / ambiguous durability: client does not yet know final state; never treat an exception alone as "spec rolled back."

This distinction is essential when writing error handlers and operational logs.

## 28. CAS Is Not Needed for Every Server-Side Operation

If an application simply increments an independent view counter:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.increment(
            "stats.views", 1)
    ),
    MutateInOptions.mutateInOptions()
        .durability(DurabilityLevel.MAJORITY)
);
```

A server-side increment handles concurrent requests without clients reading the old value, avoiding read–modify–write lost updates. Adding CAS to every increment can introduce needless contention.

However, if the condition is "only increment views while `order.status=READY`" or "only deduct stock when sufficient quantity remains," check conditions and use CAS or transactions. Durability on `increment` does not validate those rules.

### 28.1. Hot-Key Contention

If every view increment uses strong durability, throughput and latency on hot documents suffer from pending SyncWrites. Choose durability according to data value rather than copying order-transition durability onto analytics counters.

## 29. CAS, Durability, and Multi-Document Transactions

A `mutateIn` modifies only one document key. When a business workflow must also:

- Deduct inventory in `inventory::BOOK-01`.
- Create shipment `shipment::1001`.
- Update payment `payment::1001`.
- Emit events to a service outside Couchbase.

CAS + durability on `order::1001` **does not** make those other keys atomic.

### 29.1. When Transactions Are Needed

If an action is valid only when multiple documents commit together, evaluate Couchbase distributed ACID transactions for your SDK/server version. Transactions manage commits, timeouts, and ambiguous outcomes with dedicated mechanisms—not by placing multiple `mutateIn` calls in one Java method.

### 29.2. When Outbox/Reconciliation Is Needed

When external services cannot join a transaction:

1. Record the order transition and an outbox/marker state in one atomic mutation when the model allows.
2. Have a consumer read the event and execute side effects keyed by operation ID.
3. Enforce idempotency keys on downstream services.
4. Implement bounded retries, reconciliation, and monitoring.
5. Never report "shipped" merely because the JSON status flipped without business confirmation from the carrier.

Durability protects the Couchbase record per contract, not once-only delivery of emails or HTTP callbacks.

## 30. SQL++ and GSI Consistency Do Not Depend on CAS/Durability

After `mutateIn` updates `shipping.status`, the Query service can use a Global Secondary Index (GSI) to find orders:

```sql
SELECT META(o).id AS orderId,
       o.shipping.status,
       o.shipping.tracking_code
FROM `shop`.`sales`.`orders` AS o
WHERE o.shipping.status = "SHIPPED";
```

Illustrative index:

```sql
CREATE INDEX ix_orders_shipping_status
ON `shop`.`sales`.`orders`(
    shipping.status,
    shipping.tracking_code
);
```

A mutation reaching `PERSIST_TO_MAJORITY` does not mean every GSI index replica has updated instantaneously. Query consistency is an independent choice; when tests need read-after-write, use an appropriate scan consistency (such as `REQUEST_PLUS`), trading off latency.

Debug in order:

1. Run `lookupIn` directly by key to inspect the KV body.
2. Verify field names, types, and schema version.
3. Check GSI index status, predicates, and query consistency.
4. Run `EXPLAIN` for the query plan.
5. Never blame CAS/durability for indexing lag when the mutation succeeded.

## 31. Operational Logging, Tracing, and Metrics

A gateway managing CAS + durability must observe both correctness and performance.

| Metric/Log | Purpose |
| --- | --- |
| `mutateIn` success/error counts by durability level | Tracks which levels workloads use and error rates. |
| CAS mismatch rate | Surfaces contention and retry loops. |
| Ambiguous timeout/durability outcomes | Surfaces reconciliation volume. |
| SyncWrite in progress / durability impossible | Pinpoints topology, replica, or disk issues. |
| p50/p95/p99 durable mutation latency | Evaluates SLAs and appropriate timeouts. |
| Operation ID / request correlation ID | Traces retries and duplicate commands. |
| Schema/path errors | Catches V1/V2 data and type mismatches. |
| TTL anomalies | Ensures retention remains intact after patches. |
| Query lag / index consistency | Separates GSI lag from KV mutations. |
| Specs per request | Tracks proximity to the 16-spec limit. |
| Hot-document conflicts | Guides splitting counters/events out of aggregates. |

Never log full customer records, tracking secrets, or raw JSON bodies unnecessarily. Log document keys per security policy, operation IDs, whitelisted paths, error categories, and timings. In multi-tenant setups, ensure logs do not leak sensitive identifiers.

## 32. Security and Domain Checks Must Not Be Skipped

An SDK call like:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            userProvidedPath, userProvidedValue)
    ),
    options
);
```

is dangerous if controllers let clients pick arbitrary paths. CAS and durability **do not restrict which fields can be edited**: an attacker can durably persist invalid values into `total_minor`, `roles`, `_class`, or `shipping.status` if the service lacks authorization checks.

A typed adapter should expose business methods such as:

```java
public interface OrderShippingStore {
    void markShipped(
        String orderId,
        String trackingCode,
        String operationId
    );
}
```

Inside the implementation:

- Authorize the actor against the order/tenant.
- Validate transitions and tracking codes.
- Whitelist JSON paths in code.
- Read the snapshot and CAS.
- Send one `mutateIn` with policy-approved durability.
- Classify CAS mismatches and ambiguous results.
- Reconcile operation IDs for retries.
- Emit permitted audits and metrics.

Couchbase RBAC governs database access; application-layer domain authorization governs per-field and per-workflow permissions.

## 33. Integration Testing: Setup and Fixtures

To verify CAS and durability, unit tests mocking `Collection` are insufficient. You need a real Couchbase environment to observe CAS, durable writes, TTL, errors, and topology behavior.

Fixture key `order::subdoc::test-008` in an isolated test collection:

```java
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;

String testId = "order::subdoc::test-008";

JsonObject original = JsonObject.create()
    .put("shipping", JsonObject.create()
        .put("status", "READY")
        .put("carrier", "VN-EXPRESS")
        .put("tracking_code", "")
        .put("last_operation_id", ""))
    .put("stats", JsonObject.create()
        .put("status_transitions", 3)
        .put("views", 215))
    .put("history", JsonArray.from(
        JsonObject.create()
            .put("event_id", "evt::ready")
            .put("status", "READY")))
    .put("schema_version", 2);

orders.insert(testId, original);
```

Ensure the key does not exist yet or use a unique key per test. Never run these tests against production; if your test bucket has a different minimum durability or topology from production, document those differences accurately.

## 34. Testing Success with CAS and `MAJORITY`

Read snapshot:

```java
LookupInResult before = orders.lookupIn(
    testId,
    List.of(
        LookupInSpec.get("shipping.status")
    )
);

String status = before.contentAs(0, String.class);
assert "READY".equals(status);
```

Mutation:

```java
MutateInResult changed = orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.replace(
            "shipping.last_operation_id", "test-op-001")
    ),
    MutateInOptions.mutateInOptions()
        .cas(before.cas())
        .durability(DurabilityLevel.MAJORITY)
);

long updatedCas = changed.cas();
assert updatedCas != 0L;
```

Read back via KV and assert the updated status and marker. Never assert `updatedCas > before.cas()`, because CAS is an opaque token with no monotonic ordering contract applications may rely on.

### 34.1. Preconditions for a Valid Test Run

- Cluster topology satisfies `MAJORITY`.
- RBAC permits mutations.
- SDK/server versions are compatible and bucket minimum durability does not impose unexpected stricter constraints.
- Test setup and cleanup are isolated.

A "durable write succeeded" test does not prove behavior during node crashes or disk failures; those require separate fault-injection tests.

## 35. Testing Stale CAS: Another Writer Edits the Document

On a fresh fixture:

```java
LookupInResult a = orders.lookupIn(
    testId,
    List.of(LookupInSpec.get("shipping.status"))
);

orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.increment("stats.views", 1)
    )
);

// A tries to update with stale CAS:
orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    ),
    MutateInOptions.mutateInOptions()
        .cas(a.cas())
        .durability(DurabilityLevel.MAJORITY)
);
```

The final call is expected to throw a CAS mismatch. Catch the exception class returned by your SDK version, re-read, and assert `shipping.status` remains in its pre-A state.

Note: `a.cas()` was captured **before** the view increment; CAS mismatch occurs even though status did not change.

## 36. Testing Atomic Failure with Durability

On a fixture where `shipping.status` already exists, send two specs in one request:

```java
orders.mutateIn(
    testId,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED"),
        MutateInSpec.insert(
            "shipping.status", "DUPLICATE")
    ),
    MutateInOptions.mutateInOptions()
        .durability(DurabilityLevel.MAJORITY)
);
```

`insert` on an existing path fails. After catching the exception, re-read `shipping.status` and assert the request **did not partially commit**.

Durability does not make the first `replace` succeed independently when a later spec fails. This tests multi-spec atomicity combined with durability on the request.

## 37. Testing Durability Levels and Topologies

A test matrix must reflect bucket types and replica configurations:

| Scenario | Expectation |
| --- | --- |
| Suitable bucket, replicas available, `MAJORITY` | Mutation succeeds once majority is reached. |
| Suitable bucket, `MAJORITY_AND_PERSIST_TO_ACTIVE` | Succeeds after majority memory and active disk persistence. |
| Suitable bucket, `PERSIST_TO_MAJORITY` | Succeeds after majority disk persistence. |
| Ephemeral bucket with disk persistence level | Surfaces unsupported/impossible error per server/version. |
| Required replica/node unavailable | Durable write times out or reports impossible/ambiguous depending on case. |
| Bucket min durability stronger than SDK request | Server enforces the stronger minimum policy. |
| Pending SyncWrite on hot key | Concurrent operations may observe in-progress/retryable errors. |
| Failover/rebalance while pending | Can produce ambiguous outcomes requiring reconciliation. |

Never break production clusters for fault injection. Use an isolated test environment with administrative access, synthetic data, and a topology recovery plan.

### 37.1. What Do Latency Benchmarks Mean?

Measure identical workloads across `NONE`, `MAJORITY`, and persistence levels; inspect p50/p95/p99. Results depend on disks, replica counts, bucket types, contention, and payload sizes. Never claim `PERSIST_TO_MAJORITY` always adds a single fixed millisecond penalty.

## 38. Testing Ambiguous Outcomes and Idempotency

Real network timeouts are hard to reproduce deterministically in unit tests; combine fault injection in test environments with an adapter test double simulating "server committed, client lost response."

Sequence:

1. Generate unique operation ID `test-op-001`.
2. Read status/marker + CAS.
3. Send mutation with status/marker/counter/event, CAS, and durability.
4. Simulate lost response after the server may have committed.
5. Ensure the handler **does not retry immediately**.
6. Call `lookupIn` to check marker, status, and event ID per contract.
7. If already applied, do not re-increment or re-append.
8. If undetermined, return a reconciliation-needed status instead of claiming failure.

### 38.1. Why Not Test by Retrying Directly?

`increment` and `arrayAppend` have non-idempotent side effects. Calling them twice on the same fixture is not a valid test of "whether the server deduplicates automatically," because the server does not enforce operation-ID uniqueness by default.

Idempotency protection belongs in domain/application design, sometimes requiring transactions.

## 39. Reactive Integration Tests

Use `reactor-test` when available in your project:

```java
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Mono<MutateInResult> mutation =
    orders.reactive().mutateIn(
        testId,
        List.of(
            MutateInSpec.replace(
                "shipping.status", "SHIPPED")
        ),
        MutateInOptions.mutateInOptions()
            .cas(expectedCas)
            .durability(DurabilityLevel.MAJORITY)
    );

StepVerifier.create(mutation)
    .assertNext(result -> {
        assert result.cas() != 0L;
    })
    .verifyComplete();
```

The test uses a lambda block because Java `assert` is a statement rather than an expression. Structure your test setup so `expectedCas` comes from the current snapshot. For error tests, use `expectErrorSatisfies` to check CAS/ambiguous classification rather than swallowing exceptions.

### 39.1. Do Not Duplicate Mutations by Subscribing Twice

A cold `Mono` executes the mutation once per subscription. Never build a publisher containing `increment`, subscribe in two places, and wonder why the counter increased twice. Compose and subscribe deliberately; protect business commands with idempotency.

## 40. Comprehensive Test Matrix

| Group | Test | Expectation |
| --- | --- | --- |
| CAS | Fresh snapshot, matching CAS | Mutation succeeds per policy. |
| CAS | Stale snapshot | Does not write; reports conflict. |
| CAS | Writer edits unrelated field | Still triggers document-wide CAS mismatch. |
| CAS | Passing `schema_version` as CAS | Not treated as valid CAS. |
| Atomicity | Valid multi-spec | All JSON paths update together. |
| Atomicity | One invalid spec | No partial commit. |
| Durability | `MAJORITY` | Majority memory satisfied. |
| Durability | `MAJORITY_AND_PERSIST_TO_ACTIVE` | Active disk persistence + majority memory. |
| Durability | `PERSIST_TO_MAJORITY` | Majority disk persistence. |
| Durability | Bucket minimum stronger than request | Stronger minimum enforced. |
| Durability | Ephemeral + persistence level | Does not silently succeed at unsupported level. |
| Durability | Replica down | Appropriate error/timeout per topology; no silent downgrade. |
| Durability | Pending SyncWrite | Bounded retry/backoff strategy applies. |
| Timeout | Response lost after commit | Outcome treated as ambiguous. |
| Idempotency | Retry with same operation ID | No double increment/append per application policy. |
| Expiry | `preserveExpiry(true)` on supporting server | TTL retained per policy. |
| Expiry | `expiry(Duration)` | TTL intentionally updated per policy. |
| Spring Data | `@Version` + `withCasProvided()` | CAS sent per framework contract. |
| Interop | SDK patch then stale repository save | Optimistic locking catches conflict if configured. |
| Mapping | `@Field` renames JSON key | SDK path uses stored JSON name. |
| SQL++ | Durable KV mutate then immediate query | Distinguishes GSI consistency lag. |
| Async | Exceptional future | Unwraps cause; never swallows ambiguous outcome. |
| Reactive | Mono success/error | Subscribed and verified; no blind auto-retry. |
| Security | Client selects sensitive path | Service rejects before mutating. |
| Multi-doc | Order + inventory | Never assume single `mutateIn` spans multiple keys atomically. |

## 41. Hands-on Exercises

### Exercise 1 — Observing CAS from `lookupIn`

Create a document with `shipping.status="READY"`. Read two paths in one `lookupIn` and record CAS. Mutate another field and re-read CAS; explain why CAS must never be compared as a monotonically increasing sequence number.

### Exercise 2 — CAS Mismatch

Client A reads snapshot, Client B changes status to `CANCELLED`, and Client A attempts to update to `SHIPPED` with the stale CAS. Confirm A is rejected. Implement a retry loop that re-checks domain state.

### Exercise 3 — Comparing Three Durability Levels

On a test cluster supporting the topology, issue equivalent mutations with `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, and `PERSIST_TO_MAJORITY`. Measure latency and observe differences. Never extrapolate a single-run measurement into a production SLA.

### Exercise 4 — CAS + Durability in One Request

Write a `mutateIn` updating `shipping.status`, `tracking_code`, and `last_operation_id`, passing `.cas(expectedCas)` and `.durability(MAJORITY)`. Read back the raw JSON and new CAS.

### Exercise 5 — Atomicity When One Spec Fails

Build a multi-spec containing `replace` and `insert` on an existing field. Send with durability. Catch the error and assert all fields remain untouched; distinguish spec errors from ambiguous timeouts.

### Exercise 6 — Ambiguous Outcomes and Idempotency

Append an event and increment a counter in one mutation alongside an operation ID. Simulate a lost response; build a handler checking the marker/event ID before retrying. Explain when a single `last_operation_id` marker is no longer enough.

### Exercise 7 — TTL

Create a test document with an expiry, then run CAS + `preserveExpiry(true)`. Compare against a test setting `expiry(Duration)`. Check server version compatibility before relying on preserve expiry.

### Exercise 8 — Replica Availability

In an authorized test environment, reduce replica availability and attempt a durable write; observe timeout/impossible/ambiguous errors and service policy. Never automatically downgrade business durability requirements to `NONE` during outages.

### Exercise 9 — Spring Data Template

Define an entity with `@Version`, read it via repository to obtain CAS, and patch a field via `mutateInById` with `withCasProvided()`. Check durability APIs in your resolved Spring Data version and compare with the raw SDK.

### Exercise 10 — Raw SDK and Stale Entities

Read an entity via repository, use a durable SDK patch to modify a field, then try saving the stale entity. Verify optimistic locking and the risk of lost updates if `@Version` is omitted.

### Exercise 11 — Reactive and Errors

Implement a `Mono` lookup → conditional mutate with CAS + durability; verify with `StepVerifier`. Test CAS mismatch and simulate ambiguous outcomes without attaching unconditional `retry(3)`.

### Exercise 12 — SQL++ Consistency

Create a GSI on `shipping.status`, perform a durable KV update, and query immediately afterward. Compare KV readback with SQL++ across different consistency settings, using `EXPLAIN` to inspect the index.

### Self-Check Questions

1. Which two distinct questions do CAS and durability answer?
2. Is a multi-spec `mutateIn` atomic even when `DurabilityLevel.NONE` is used?
3. Why is CAS an opaque token that must not be incremented or compared for ordering?
4. Does CAS apply to a single JSON field or the entire document?
5. At what point is `LookupInResult.cas()` captured?
6. Why must status and CAS be read in the same snapshot?
7. If another writer only increments views, can a shipping workflow encounter a CAS conflict?
8. Is `MutateInOptions.cas(...)` checked on the client or on the server?
9. Does `MAJORITY` require memory replication or disk persistence?
10. How do `MAJORITY_AND_PERSIST_TO_ACTIVE` and `PERSIST_TO_MAJORITY` differ?
11. Does `DurabilityLevel.NONE` override a bucket's minimum durability?
12. Why does replica count affect whether a SyncWrite succeeds?
13. Can you request disk-persistence levels on an Ephemeral bucket?
14. While a durable write is pending, what can another mutation on the same key encounter?
15. Why does a timeout not prove a request failed to commit?
16. How do `AmbiguousTimeoutException` and `CasMismatchException` differ in retry strategy?
17. Why can retrying `increment`/`arrayAppend` cause double side effects?
18. What does a `last_operation_id` marker help with, and what are its limits?
19. How do you distinguish idempotency from durability?
20. When is CAS mismatch a signal to re-read domain state rather than retry the same specs?
21. How do CAS and `schema_version` differ?
22. Does durability replace transactions across multiple document keys?
23. Does high durability force SQL++ GSIs to see mutations immediately?
24. From which Couchbase Server version does `preserveExpiry(true)` require support per Javadoc?
25. Why can a durable mutation still be deleted later by TTL?
26. How is `@Version` used in Spring Data repositories?
27. What does `withCasProvided()` require on the patch entity?
28. Does the raw SDK automatically read CAS from `@Version` or invoke custom converters?
29. Why must clients never pick arbitrary raw JSON paths?
30. When should you prefer a full-entity save over a CAS-guarded partial patch?
31. Does a `Mono` with CAS/durability guarantee exactly-once if subscribed twice?
32. Which pattern helps protect business goals when external services cannot join a transaction?
33. Which metrics should you monitor to detect durability bottlenecks?
34. What must a regression test check after a multi-spec failure?
35. Why must durability never be silently downgraded during node outages?
36. When should hot counters be split out of an order document to reduce CAS conflicts?

## 42. References

- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, multi-spec atomicity, CAS, and concurrency.
- [Couchbase Java SDK — Concurrent Document Mutations](https://docs.couchbase.com/java-sdk/current/howtos/concurrent-document-mutations.html): opaque CAS, optimistic locking, and conditional updates.
- [Couchbase Java SDK — Data Modelling, Durability, and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): Durable Writes and majority/persistence levels.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS/durability applied to KV mutations.
- [Couchbase Java SDK — MutateInOptions Javadoc](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/MutateInOptions.html): `cas`, `durability`, `expiry`, `preserveExpiry`, `timeout`.
- [Couchbase JVM Core IO — DurabilityLevel Javadoc](https://docs.couchbase.com/sdk-api/couchbase-core-io/com/couchbase/client/core/msg/kv/DurabilityLevel.html): `NONE`, `MAJORITY`, `MAJORITY_AND_PERSIST_TO_ACTIVE`, `PERSIST_TO_MAJORITY` enum values.
- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): replica counts, bucket minimums, SyncWrite lifecycle, and ambiguous outcomes.
- [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): ambiguous/unambiguous timeouts and exception classification.
- [Couchbase Java SDK — Durability & Failure](https://docs.couchbase.com/java-sdk/current/concept-docs/durability-replication-failure-considerations.html): failover, rebalance, and ambiguity.
- [Spring Data Couchbase — Template & Direct Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `mutateInById` and `withCasProvided()`.
- [Spring Data Couchbase — Mapping Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version`, `@Field`, and entity mapping.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): GSI, indexing, and query visibility.
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): solutions when multiple document keys require atomicity.

> **Conclusion:** For partial updates, **CAS** guards decisions based on the document version you read; **durability** requires the server to confirm replication/persistence per SLA. Put both into **the same `MutateInOptions` of a single `mutateIn`**, combined with validation and atomic multi-spec updates when a business action spans multiple fields. On CAS mismatch, re-read and re-evaluate; on ambiguous timeouts, reconcile operation IDs before retrying. High durability never replaces idempotency, TTL policies, Spring Data mapping, query consistency, or multi-document transactions.
