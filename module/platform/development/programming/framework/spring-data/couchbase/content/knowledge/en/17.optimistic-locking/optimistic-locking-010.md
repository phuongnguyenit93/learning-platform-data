# Choosing CAS, Sub-Document Operations, or Transactions by Constraint in Spring Data Couchbase

## 1. The Design Problem: All Three Write Data, Yet Each Needs a Different Protection Level

In a training platform built on Spring Data Couchbase, three seemingly similar requirements arise:

1. **Edit a course title** without overwriting another administrator's update.
2. **Increment a course's view count** across many requests without reading and replacing the entire JSON body.
3. **Reserve a seat and create an enrollment record** so you never end up with a deducted seat and no enrollment.

All three write to Couchbase, yet their concurrency and atomicity constraints differ. You should not reach for one single API for every mutation.

| Requirement | Boundary to Protect | Usually Appropriate Choice |
| --- | --- | --- |
| Edit the exact read version of **one document** | Document version at mutation | **CAS** / Spring Data `@Version` |
| Update one or more paths **within the same document**, avoiding full-body writes | Document/path-level atomic mutation | **Sub-document operations**, paired with CAS if version preconditions apply |
| A business operation must mutate **multiple documents** in one commit | Multi-document transaction boundary | **Couchbase transactions** |
| Increment a counter independent of snapshot checks | Atomic increment on a single value | **Sub-document counter** or appropriate KV counter |
| Deduct inventory that must remain non-negative | Read and validate preconditions before write | **CAS + recomputation**, or transaction when paired with other records |
| Send an email after database update | Side effect outside Couchbase | **Outbox/idempotency**, never solved by CAS or transactions alone |

**Core principle:** CAS, sub-document operations, and transactions **are not three "progressively stronger" tiers of the same feature**. They address orthogonal dimensions:

- **CAS** is a version precondition on a single mutation.
- **Sub-document** reads/writes part of a document with single-document operation atomicity.
- **Transactions** coordinate atomic changes across multiple documents within supported boundaries.

They can **combine**. A `mutateIn` command can carry CAS; a transaction can read and modify multiple documents; and a transactional workflow still needs idempotency to guard against replayed requests.

### Lesson Goals

By the end of this lesson, you will be able to identify business constraints and choose the right API; implement examples with `CouchbaseRepository`, `CouchbaseTemplate`, and the Couchbase Java SDK; understand the limits of atomic sub-document counters; apply transactions when cross-document invariants require them; and design retries, idempotency, TTL/durability, and concurrency tests for production.

## 2. Identify Constraints Before Picking Technology

Before asking "should I use CAS or a transaction?", answer seven questions:

1. **How many documents must change?** One document or multiple documents?
2. **Where do the business invariants live?** In one field, across multiple fields of one document, or across multiple documents?
3. **What kind of transformation is it?** Increment/decrement, set a value, patch a path, transition state, or create/delete a resource?
4. **Must it honor a snapshot the user viewed?** If yes, require a client version precondition rather than simply reading latest on the server.
5. **Must each request apply logically at most once?** If yes, require an operation ID / idempotency.
6. **What are the contention and latency characteristics?** A hot key hammered by thousands of writers or an occasional edit form?
7. **Are there side effects outside Couchbase?** Email, payment, message broker, or object storage?

Example capacity document:

```text
Bucket:      learning
Scope:       training
Collection:  capacity
ID:          course-capacity::acme::java-101
```

```json
{
  "tenantId": "acme",
  "courseCode": "java-101",
  "status": "OPEN",
  "remainingSeats": 2,
  "reservedSeats": 0,
  "pageViews": 120,
  "title": "Java Fundamentals"
}
```

Required operations:

- Increment `pageViews` from 120 to 121: no need to load `title` and `remainingSeats` just to rewrite the whole document.
- Set `title = "Java Basics"` while an admin is editing: likely needs `@Version` and `If-Match`.
- Reserve one seat: must verify `status == OPEN` and `remainingSeats >= 1`.
- Reserve a seat and create `enrollment::acme::reg-17`: the invariant spans **two documents**.
- Send a registration confirmation email: lives **outside the database**, needing separate event dispatch and deduplication.

Never pick a sub-document counter solely because arithmetic decrement looks concise if the business forbids overbooking.

## 3. Selection Decision Tree

```mermaid
flowchart TD
    A["Have a command writing to Couchbase"] --> B{"Need atomic commit across multiple documents?"}
    B -->|Yes| T["Consider Couchbase transaction + idempotency"]
    B -->|No| C{"Change only paths/values in one document?"}
    C -->|Yes| D{"Does operation depend on a pre-read condition?"}
    D -->|No| E["Sub-document atomic mutation/counter"]
    D -->|Yes| F["Read same version + validate + mutateIn with CAS"]
    C -->|No| G{"Need to protect viewed snapshot?"}
    G -->|Yes| H["CAS/@Version, optionally paired with HTTP If-Match"]
    G -->|No| I["Consider update on latest state or intentional overwrite"]
    F --> J["Conflict -> revalidate or report error"]
    H --> J
    T --> K["Only DB ops join transaction; external side effects use outbox"]
```

This tree offers a **starting point**, not a substitute for evaluating your actual workload and the supported features of your Couchbase, Spring Data, and SDK versions.

### 3.1. Property Comparison Table

| Criterion | CAS + Whole-Document Replace | Sub-Document Mutation | Couchbase Transaction |
| --- | --- | --- | --- |
| Primary scope | One document | One document, one or more paths | Multiple documents |
| Read full body before mutation | Typically yes for RMW | Not required for simple counters/patches | Depends on logic and operations |
| Can include CAS | Yes | Yes, on APIs supporting the option | Transaction manages boundaries and conflicts itself |
| Atomically edit multiple paths in one document | Yes if full-body replace succeeds | Yes within one valid multi-spec request | Yes, though usually overkill for one document |
| Automatic stale-snapshot protection | When **CAS is actually passed** | Only when CAS is passed or atomic op semantics match | Per transaction contract |
| Cross-document condition checks | No | No | Can coordinate if all required ops join the transaction |
| Writes full JSON body | Yes | Not necessarily | Depends on mutations |
| Risk of duplicate business retries | Yes | Yes | Still exists at request/side-effect boundaries |
| Cost on hot keys | CAS conflicts can be high | Counters/patches may fit better | Transaction contention/overhead can be high |
| Replaces idempotency? | No | No | No |
| Replaces TTL/durability policies? | No | No | No |

## 4. Understanding CAS: A Version Precondition, Not a Long-Lived Lock

Couchbase stores a **CAS (Compare-And-Swap)** token per document version. On `GET`, the SDK returns the body and matching CAS. On a conditional mutation, the server compares the caller's CAS with the current CAS.

```text
GET K -> body v0, CAS=c0
REPLACE K, body v1, CAS=c0
        |
        +-- still c0 --> success, receives CAS=c1
        |
        +-- changed  --> CAS mismatch, newer version not overwritten
```

CAS is a 64-bit opaque token: **never increment `cas+1`, treat it as a business sequence, or treat it as a timestamp**. It belongs to a document inside a specific bucket/scope/collection. Key A's CAS cannot write key B.

```mermaid
sequenceDiagram
    participant A as Admin A
    participant B as Admin B
    participant C as Couchbase
    A->>C: GET course K
    C-->>A: title=Java Fundamentals, CAS c0
    B->>C: GET course K
    C-->>B: title=Java Fundamentals, CAS c0
    A->>C: REPLACE title=Java Basics, CAS c0
    C-->>A: OK, CAS c1
    B->>C: REPLACE title=Java Advanced, CAS c0
    C-->>B: CAS mismatch
    Note over B,C: B does not overwrite A's change
```

**CAS does not freeze the document after `GET`.** Any writer can write between read and edit. CAS simply ensures the final mutation detects a stale snapshot.

### 4.1. CAS Does Not Enforce Business Rules by Itself

If code computes `remainingSeats - 7` from `2`, CAS can still match and succeed without a version error, leaving stock at `-5` — violating business rules. Check `remainingSeats >= requested` **before** writing, and recheck on the fresh version after a conflict.

### 4.2. CAS Differs from Multi-Document Commits

A CAS mutation on `K` does not ensure a mutation on `K2` succeeded. Two separate `save` calls do not form a transaction, even if both entities carry `@Version`.

## 5. Spring Data Couchbase: Versioned Entity Using CAS

Create the example entity:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class CourseCapacityDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String courseCode;
    private String title;
    private String status;
    private int remainingSeats;
    private long pageViews;
    private Instant updatedAt;

    protected CourseCapacityDocument() {
        // For Spring Data mapping.
    }

    public CourseCapacityDocument(
            String id, String tenantId, String courseCode,
            String title, int seats) {
        if (seats < 0) {
            throw new IllegalArgumentException("Seats must be >= 0");
        }
        this.id = id;
        this.tenantId = tenantId;
        this.courseCode = courseCode;
        this.title = title;
        this.status = "OPEN";
        this.remainingSeats = seats;
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getTenantId() { return tenantId; }
    public int getRemainingSeats() { return remainingSeats; }
    public String getTitle() { return title; }

    public void rename(String nextTitle) {
        if (nextTitle == null || nextTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = nextTitle;
        this.updatedAt = Instant.now();
    }

    public void reserve(int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("Requested seats must be positive");
        }
        if (!"OPEN".equals(status)) {
            throw new IllegalStateException("Course registration is closed");
        }
        if (remainingSeats < units) {
            throw new IllegalStateException("Not enough seats");
        }
        remainingSeats -= units;
        updatedAt = Instant.now();
    }
}
```

Notes:

- `@Version` comes from **`org.springframework.data.annotation.Version`**, not JPA.
- `Long version` maps to CAS when using supported Spring Data Couchbase paths.
- CAS is metadata, **not a JSON `version` field inspected automatically by the SDK**.
- A new entity with null version is not a snapshot of an existing document.
- An entity read via supported mapping carries the current version for optimistic `save`.
- Never let clients increment, assign, or clear `version` to dodge conflicts.

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseCapacityRepository
        extends CouchbaseRepository<CourseCapacityDocument, String> {
}
```

### 5.1. Editing One Document with a Repository

```java
import org.springframework.dao.OptimisticLockingFailureException;

public final class CourseEditorService {
    private final CourseCapacityRepository repository;

    public CourseEditorService(CourseCapacityRepository repository) {
        this.repository = repository;
    }

    public CourseCapacityDocument renameOnce(String authorizedId,
                                             String title) {
        CourseCapacityDocument current =
            repository.findById(authorizedId).orElseThrow();

        current.rename(title);

        // If the entity is stale, save may throw
        // OptimisticLockingFailureException per Spring Data.
        return repository.save(current);
    }
}
```

Along a versioned mapping path, `save` uses the entity's CAS to protect the update. In real applications, the ID must be tenant-authorized and mapped to the right collection.

### 5.2. When Is Repository `save` a Good Choice?

- Simple aggregates normally loaded and persisted via Spring Data.
- Clear Java domain methods, validation, and object mapping are valuable.
- You want `@Version`-backed optimistic locking.
- Multiple fields of **one document** update together as a complete state.

Drawback when merely incrementing a small field: reading and rewriting the whole body can be unnecessary; an appropriate sub-document mutation can cut transfer size and avoid clobbering unrelated fields.

### 5.3. Never Construct a New Entity from a DTO and Call `save`

```java
// Anti-pattern: matching ID yet null version.
CourseCapacityDocument detached = new CourseCapacityDocument(
    "course-capacity::acme::java-101",
    "acme", "java-101", "Java Advanced", 2);

repository.save(detached);
```

This entity lacks the CAS of the read document. On a versioned `save` path, `null`/`0` routes to **insert** and can fail with a duplicate-key error — it is not a safe update. Never hide that error behind a blind `upsert`.

## 6. KV SDK: Direct Compare-and-Replace

With the Java SDK, write optimistic updates explicitly:

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CourseKvEditor {
    private final Collection collection;

    public CourseKvEditor(Collection collection) {
        this.collection = collection;
    }

    public long renameOnce(String key, String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }

        GetResult observed = collection.get(key);
        JsonObject body = observed.contentAsObject();

        body.put("title", title);

        MutationResult result = collection.replace(
            key, body,
            replaceOptions().cas(observed.cas()));

        return result.cas();
    }
}
```

`GetResult.cas()` must come from the exact body validated. If the SDK edits a body from an older `GET` while attaching CAS from a newer `GET`, the server accepts it and overwrites newer data — a dangerous anti-pattern.

### 6.1. What Happens Without CAS?

```java
collection.replace(key, staleJsonBody);
collection.upsert(key, staleJsonBody);
```

Without a CAS option, neither **protects stale snapshots**. `replace` requires the document to exist, while `upsert` can create or overwrite; both are different contracts from update-if-version-matches.

### 6.2. Choosing CAS When Business Rules Must Be Evaluated on a Snapshot

For seat reservations:

```java
public long reserveOnce(String key, int requested) {
    if (requested <= 0) {
        throw new IllegalArgumentException("requested must be positive");
    }

    GetResult observed = collection.get(key);
    JsonObject body = observed.contentAsObject();

    if (!"OPEN".equals(body.getString("status"))) {
        throw new IllegalStateException("Registration is closed");
    }

    int remaining = body.getInt("remainingSeats");
    if (remaining < requested) {
        throw new IllegalStateException("Not enough seats");
    }

    body.put("remainingSeats", remaining - requested);

    return collection.replace(
        key, body,
        replaceOptions().cas(observed.cas())).cas();
}
```

This method assumes it sits inside a service holding `collection`. If another writer intervenes, the SDK throws `CasMismatchException`. For commands permitting retries, **re-read, recheck preconditions, and recompute** — never resend the stale body.

### 6.3. CAS Can Trigger Conflicts Even When Two Workers Edit Different Fields

One worker edits only `title` while another increments `pageViews`, yet both use whole-document `replace`. Even though the fields seem unrelated, the **entire document's** CAS changes on any mutation, causing one worker to conflict.

That is why sub-document operations are worth considering for frequently updated fields — **while distinguishing path atomicity from business-invariant validation**.

## 7. What Are Sub-Document Operations?

The Couchbase Java SDK lets you operate on **one or more paths inside a JSON document** without transferring or rewriting the entire body:

- `lookupIn`: reads specific paths.
- `mutateIn`: applies operations such as `upsert`, `replace`, `insert`, `remove`, and `increment` on paths.
- A single `mutateIn` request with multiple specs executes as one **atomic mutation on one document** within supported API scope: if one spec fails, the other paths in that request are not left half-applied.

This atomicity applies to one operation on **a single document**, not a multi-key transaction.

### 7.1. Example: Incrementing `pageViews` Without Whole-Document Replace

```java
import java.util.List;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;

public final class ViewCounterService {
    private final Collection collection;

    public ViewCounterService(Collection collection) {
        this.collection = collection;
    }

    public long incrementViews(String documentId) {
        MutateInResult result = collection.mutateIn(
            documentId,
            List.of(MutateInSpec.increment("pageViews", 1)));

        return result.cas();
    }
}
```

Here the numeric path increment executes on the server. Two concurrent requests incrementing the same path do not need to read the old count on the client and perform a whole-document replace.

**However:** if a client or network resends the same "view" event after a timeout, the increment executes twice. Counter atomicity **does not provide idempotency**.

### 7.2. Preconditions to Check for Counters

- Does `pageViews` exist with the expected numeric type?
- If the path is missing or mistyped, which sub-document exception does the SDK raise?
- What are the initial-value and schema-migration rules?
- Are there bounds or overflow concerns?
- Must duplicate events be deduplicated?
- Must TTL/expiry be preserved after the mutation?
- Might another writer replace the entire body and wipe out the incremented counter?

Never assume a simple increment protects the whole aggregate against another worker calling `replace` without CAS.

## 8. Sub-Document with CAS: Small Partial Updates That Still Protect Preconditions

When path updates depend on a pre-read condition, you can:

1. `GET` the snapshot and CAS.
2. Check preconditions on the snapshot.
3. Send **one `mutateIn` containing multiple path operations**, paired with that snapshot's CAS.
4. On CAS mismatch, re-read and recheck per policy.

Example reserving a seat and updating an audit field in **the same document**:

```java
import java.util.List;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutateInResult;
import com.couchbase.client.java.kv.MutateInSpec;

import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;

public final class CapacitySubdocService {
    private final Collection collection;

    public CapacitySubdocService(Collection collection) {
        this.collection = collection;
    }

    public long reserveOnce(
            String key, int requested, String authorizedActor) {

        if (requested <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        GetResult observed = collection.get(key);
        JsonObject body = observed.contentAsObject();

        if (!"OPEN".equals(body.getString("status"))) {
            throw new IllegalStateException("Registration is closed");
        }

        int remaining = body.getInt("remainingSeats");
        if (remaining < requested) {
            throw new IllegalStateException("Not enough seats");
        }

        MutateInResult result = collection.mutateIn(
            key,
            List.of(
                MutateInSpec.replace(
                    "remainingSeats", remaining - requested),
                MutateInSpec.upsert(
                    "updatedBy", authorizedActor)
            ),
            mutateInOptions().cas(observed.cas()));

        return result.cas();
    }
}
```

How it works:

- Both paths update in **one atomic mutation** on document `K`.
- `remainingSeats` is calculated from the read and validated body.
- CAS is attached directly to `mutateIn`, blocking writers that modified the document after `GET`.
- A CAS conflict makes the service re-read and recompute the full cycle.
- Business rules are still enforced by the application — `mutateIn` does not know "must not go negative".

### 8.1. Why Not Simply Call `increment("remainingSeats", -1)`?

```java
collection.mutateIn(
    key,
    List.of(MutateInSpec.increment("remainingSeats", -1)));
```

This atomic subtraction prevents **lost increments/decrements** on that numeric field alone. Yet if `remainingSeats` starts at `0`, subtracting still drives it to `-1` per arithmetic semantics; it **does not know "do not oversell seats"**.

When the required rule is:

```text
status == OPEN
remainingSeats >= requested
```

you need a reliable conditional mechanism such as read/validate then `mutateIn(cas)`, or another verified transaction/atomic-predicate design. Never confuse **atomic arithmetic** with **atomic check-and-act**.

### 8.2. Multi-Spec Atomicity Is Not a Cross-Document Transaction

A `mutateIn` containing:

```java
List.of(
    MutateInSpec.increment("pageViews", 1),
    MutateInSpec.upsert("updatedBy", "worker-17")
);
```

applies both specs atomically **on one document**. You cannot add a spec to insert `enrollment::acme::reg-17` in a different document into this atomic operation.

### 8.3. When Is Sub-Document Simpler Than Whole-Body CAS?

- Incrementing `pageViews` or counters with suitable semantics.
- Changing one path independent of other paths' state.
- Updating two or three fields in the same document in one mutation.
- Avoiding transferring/serializing large JSON documents on the client.
- Reducing collisions where writers only need atomic path operations rather than full-body read-and-replace.

Never choose based on payload size alone: verify business-rule correctness, interactions with other writers, expiry, and idempotency.

## 9. Both CAS and Sub-Document Contend at the Whole-Document Level

A common misconception: "Sub-document only touches path A, so it doesn't affect path B's version."

In reality, a sub-document mutation still changes the **document's version**. If a Repository holds CAS `c0` and an SDK worker uses `mutateIn` on `pageViews`, CAS advances to `c1`; the Repository's subsequent `save` with `c0` hits an optimistic conflict. Usually that is **the right behavior**: Spring Data refuses to overwrite from a stale snapshot.

```mermaid
sequenceDiagram
    participant R as Repository
    participant S as SDK Sub-document
    participant C as Couchbase
    R->>C: GET K
    C-->>R: body v0, CAS c0
    S->>C: mutateIn increment(pageViews)
    C-->>S: OK, CAS c1
    R->>C: save whole entity, CAS c0
    C-->>R: Optimistic conflict
    Note over R,C: Subdoc mutation also changes K's CAS
```

### 9.1. Are Two Unguarded Sub-Document Writers Always Safe?

No. It depends on the **transformation**:

- Two increments on the same counter execute atomically on the server and both accumulate.
- Two `upsert("title", ...)` calls still behave as last-write-wins.
- One writer setting `status = CLOSED` and another deducting seats do not protect invariants without a shared guard.
- A whole-document `replace` without CAS from another worker can still wipe out prior sub-document edits.

Thus, "sub-document" does not automatically mean "all concurrent updates are safe".

## 10. Distinguishing Atomic Counters from Snapshot-Based Arithmetic

Compare two operations:

**Operation 1:**

```text
pageViews := pageViews + 1
```

When events are independent, addition can use an atomic counter. The client never needs the old value to compute the new value.

**Operation 2:**

```text
if remainingSeats >= requested and status=OPEN
    remainingSeats := remainingSeats - requested
else reject
```

Here the outcome depends on **conditions across multiple fields**. A negative increment does not guard those conditions.

| Property | `pageViews` | `remainingSeats` |
| --- | --- | --- |
| Can increment/decrement unconditionally? | Usually yes for analytics | No |
| Guarded by another field? | Usually no | `status=OPEN` |
| Non-negative bound? | Not in this example | Yes |
| Needs idempotency on event replay? | Yes if counting each view once | Yes for every reservation |
| Subdoc counter alone sufficient? | Potentially | No without guards |
| CAS + revalidation appropriate? | Possible, though unnecessary for simple counts | Yes |

A **KV binary counter** is another option for standalone counters, though it uses a different storage format and API from JSON sub-documents. Never quietly switch to binary counters if you still need a JSON document with other business fields.

## 11. Comparing Performance and Contention

CAS RMW typically requires at least one `GET` and one mutation. A simple sub-document update can require only one mutation; transactions add coordination metadata and follow transaction retry mechanics.

Yet **fewer round-trips never guarantee a more accurate system**.

| Scenario | Cost Risk | How to Evaluate |
| --- | --- | --- |
| Whole-document replace on large JSON | Transfers many bytes and body serialization | Sub-document if semantics fit |
| Many writers holding CAS on one key | CAS mismatches, retry storms | Shorten read–write window, subdoc counter, or serialize commands |
| Multi-spec sub-document | Each spec has path/type constraints | Test atomicity when one spec fails |
| Cross-document transaction | Coordination overhead, conflicts, retries | Use only when invariants require cross-document commit |
| Workflow with email/payment | DB transactions do not cover external effects | Outbox, saga, idempotency |
| Multi-document batch | Partial success and stale data | Small chunks or transactions when atomicity is needed |

### 11.1. Do Not Compare Latency by Command Count Alone

When choosing an approach, also measure:

- P50/P95/P99 latency and timeout rates.
- Documents per transaction/mutation.
- CAS mismatch or transaction conflict rates.
- Bytes read/written and query/index overhead.
- Average retry counts.
- Hot keys and hold time between read and write.
- Business correctness under concurrent tests.
- Cleanup/reconciliation cost after partial failures.

If a sub-document design is faster yet allows overbooking, it is a broken design — not an optimization.

## 12. When You Need Transactions: One Command Updating Multiple Documents

Suppose course registration must **simultaneously**:

1. Decrement `remainingSeats` in the capacity document.
2. Create an enrollment document with a deterministic ID.
3. Optionally record an outbox event so a worker sends an email after commit.

```text
capacity::acme::java-101
enrollment::acme::reg-17
outbox::acme::reg-17
```

With CAS on `capacity` alone, the following can occur:

```text
T0: CAS replace capacity succeeds, seats 2 -> 1
T1: SDK insert enrollment fails
T2: System deducted seat while enrollment is missing
```

One document's CAS **never spans** mutations on another document. A sub-document operation likewise updates paths on **only one key**.

When an invariant requires two or three documents to commit together, consider **Couchbase distributed ACID transactions**.

### 12.1. Illustrative Transaction Structure Using the Java SDK

Illustrative synchronous Couchbase Java SDK transaction example, assuming collections are configured and participate in transactions within supported scope:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

public final class EnrollmentTransactionService {
    private final Cluster cluster;
    private final Collection capacities;
    private final Collection enrollments;

    public EnrollmentTransactionService(
            Cluster cluster,
            Collection capacities,
            Collection enrollments) {
        this.cluster = cluster;
        this.capacities = capacities;
        this.enrollments = enrollments;
    }

    public void reserveAndCreateEnrollment(
            String capacityId,
            String enrollmentId,
            String trustedTenantId,
            String learnerId) {

        // enrollmentId/operationId is deterministically assigned externally.
        cluster.transactions().run(ctx -> {
            var observed = ctx.get(capacities, capacityId);
            JsonObject capacity = observed.contentAsObject();

            if (!trustedTenantId.equals(
                    capacity.getString("tenantId"))) {
                throw new SecurityException("Wrong tenant");
            }
            if (!"OPEN".equals(capacity.getString("status"))) {
                throw new IllegalStateException("Registration is closed");
            }

            int remaining = capacity.getInt("remainingSeats");
            if (remaining < 1) {
                throw new IllegalStateException("Not enough seats");
            }

            capacity.put("remainingSeats", remaining - 1);
            ctx.replace(observed, capacity);

            JsonObject enrollment = JsonObject.create()
                .put("tenantId", trustedTenantId)
                .put("learnerId", learnerId)
                .put("status", "CREATED");

            ctx.insert(enrollments, enrollmentId, enrollment);
        });
    }
}
```

**Scope of this snippet:** this is a synchronous transaction illustration explaining atomicity boundaries; verify methods, exceptions, configuration, transaction metadata/ATR, durability, and collection support for your actual SDK and cluster. It does not yet handle an enrollment already existing from a replayed request; add reconciliation/idempotency before deciding to create a new record.

When the transaction commits, participating changes commit together under transaction semantics instead of leaving "seat deducted while enrollment insert failed" as two separate mutations can.

### 12.2. Transaction Callbacks Can Re-Execute

Under transaction retry handling for conflicts or transient errors, the callback may run multiple times. Therefore:

- **Never send emails inside the callback.**
- **Never call payment gateways inside the callback** unless backed by explicit idempotency.
- **Never generate a fresh enrollment ID inside each callback execution** for the same logical request.
- **Never perform unconditional writes to external systems**.
- Revalidate all invariants from documents read inside the current transaction attempt.

Assign a stable operation ID before entering the transaction (e.g., `enrollment::acme::reg-17`); yet a stable key **does not automatically return prior results when a request retries**. Distinguish a duplicate from an earlier successful request from another request colliding on the same key.

### 12.3. Transactions Do Not Make Arbitrary Calls Transaction-Aware

A call like:

```java
collection.upsert(key, body);
```

invoked casually inside or around a transaction callback **does not join** the transaction. Operations requiring atomicity must use the proper transaction context/API or a supported transaction manager. Never attach `@Transactional` from another stack and assume arbitrary SDK calls are covered.

### 12.4. Transactions Do Not Cover External Systems

If post-commit work needs to:

```text
send email
publish Kafka message
charge payment
delete object in storage
```

a Couchbase transaction cannot commit or roll back alongside those external systems. An **outbox record** written inside the transaction lets an external worker process side effects post-commit using downstream idempotency and controlled retries.

## 13. Transactions vs. CAS on a Single Document

Using a transaction for a single simple document adds overhead without proportional benefit.

For example, changing a title:

```text
GET K
Check version/permission
REPLACE K if CAS matches
```

CAS or Repository `@Version` expresses intent far more cleanly than a transaction just to change a title.

For multi-field updates inside **the same document**:

```text
remainingSeats -= 1
reservedSeats += 1
updatedBy = admin
```

a multi-spec `mutateIn` with CAS suffices if all invariants reside inside that document and are properly validated. You do not need a multi-document transaction just to edit **three fields**.

However, if you must also create an enrollment or check conditions on another document, the business boundary now spans multiple documents.

### 13.1. Transactions Do Not Excuse Poor Data Design

A transaction coordinates commits, yet data must still enforce proper invariants:

- Never deduct seats when `CLOSED`.
- Never create two enrollments for one logical operation.
- Never bypass tenant isolation.
- Never target the wrong scope/collection.
- Never place external side effects inside retriable callbacks.

Evaluate isolation and conflict behavior for your actual Couchbase version. Never treat transactions as a substitute for domain modeling or idempotency.

## 14. Concurrent Schedules: Picking the Wrong Mechanism Causes Overbooking

Consider a class with one seat left:

```text
K: course-capacity::acme::java-101
status: OPEN
remainingSeats: 1
CAS: c0
```

Requests A and B both register for one seat.

### 14.1. Unguarded Sub-Document Decrement Alone

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Couchbase
    A->>C: mutateIn increment(remainingSeats, -1)
    C-->>A: OK, remainingSeats=0
    B->>C: mutateIn increment(remainingSeats, -1)
    C-->>B: OK, remainingSeats=-1
    Note over A,B: Two atomic decrements yet violating >=0 constraint
```

Both mutations are arithmetically atomic. Yet the result goes negative because **nothing guarded `remainingSeats >= requested`**. This proves an atomic mutation is not an atomic business decision.

### 14.2. Using `GET` + CAS + Revalidation

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Couchbase
    A->>C: GET K
    C-->>A: seats=1, CAS c0
    B->>C: GET K
    C-->>B: seats=1, CAS c0
    A->>C: mutateIn replace seats=0, CAS c0
    C-->>A: OK, CAS c1
    B->>C: mutateIn replace seats=0, CAS c0
    C-->>B: CAS mismatch
    B->>C: GET K (retry full cycle)
    C-->>B: seats=0, CAS c1
    B-->>B: Reject: not enough seats
```

Result: no overbooking. Yet if registration must also create an enrollment document, CAS on `capacity` alone **still cannot guarantee both documents commit together**.

### 14.3. Transaction: `capacity` and `enrollment` Commit Together

```mermaid
sequenceDiagram
    participant A as Request A
    participant T as Transaction
    participant C as Couchbase
    A->>T: reserve(operationId=reg-17)
    T->>C: get(capacity)
    C-->>T: seats=1
    T->>T: check OPEN and seats>=1
    T->>C: stage replace(capacity, seats=0)
    T->>C: stage insert(enrollment::reg-17)
    T->>C: commit transaction
    C-->>T: Commit or error/conflict per contract
    T-->>A: Logical operation result
```

Inside a transaction, participating operations coordinate within one commit boundary. The client must still reconcile if a post-commit response is lost, and avoid replaying the same business operation.

## 15. Choosing Technology When Multiple Writers Use Repository, Template, and SDK

A real application may have:

- Service A using `CouchbaseRepository.save(entity)`.
- Job B using `CouchbaseTemplate.save(entity)`.
- Service C using SDK `collection.mutateIn(...)`.
- Service D executing SQL++ `UPDATE`.

Even though an SDK subdoc mutation touches only one path, it changes the document's CAS. A Repository holding an older snapshot will hit an optimistic locking conflict on `save`.

### 15.1. Document-Wide CAS Is Not Partitioned by Path

```text
T0 Repository GET K -> body v0, CAS c0
T1 SDK mutateIn(pageViews += 1) -> CAS c1
T2 Repository SAVE K with @Version c0 -> conflict
```

This behavior is correct: the Repository refuses to overwrite the newer counter using an old body snapshot. If the Repository disabled CAS or the SDK upserted an old body later, the counter update could be lost.

### 15.2. Template Has Many Operational Paths

A `CouchbaseTemplate.save(entity)` on a `@Version` entity may run through entity mapping and optimistic locking. Never assume Template's fluent insert/upsert/replace/remove overloads or custom SQL++ calls share the same semantics. Verify:

| Write Path | Verification Questions |
| --- | --- |
| Repository `save` versioned entity | Does entity hold CAS and does the method enforce CAS? |
| Template `save` versioned entity | Do the overload and converter enforce `@Version` as expected? |
| SDK `replace(cas)` | Does CAS match the exact `GET`/body validated? |
| SDK `mutateIn` | Is CAS required? Which specs are atomic and which predicates were checked? |
| SDK `upsert` | Is this genuinely an intentional overwrite? |
| SQL++ `UPDATE` | Does it enforce business/version predicates and an affected-row policy? |

Maintain an explicit **mutation contract** for every critical command rather than a blanket claim that "the app has optimistic locking".

### 15.3. Inspect Body and Type Metadata

A raw SDK whole-document `replace` can strip:

- Domain fields unknown to the SDK writer.
- Spring Data entity-type metadata per mapping configuration.
- Timestamps, audit fields, and custom business version fields.
- TTL values when options/methods alter expiry.

Sub-document operations keep untouched paths intact by design, yet can still mutate a path in violation of domain rules. CAS protects versions — **it does not validate every JSON field**.

## 16. Handling Conflicts and Retries According to Your Choice

CAS mismatches, sub-document path errors, and transaction conflicts differ:

| Error Type | Typical Cause | Decision |
| --- | --- | --- |
| Spring `OptimisticLockingFailureException` | Entity version is stale | Re-read or return conflict |
| SDK `CasMismatchException` | Mutation CAS is stale | Re-read/recheck/recompute if command permits |
| Sub-document path not found | Schema/path mismatch; needs migration or default | Never blindly CAS-retry |
| Sub-document type mismatch | Path holds unexpected JSON type | Investigate data/schema |
| Sub-document path already exists on insert | Path-creation constraint violated | Handle duplicate/path rule |
| Transaction conflict/abort | Contending attempts or transaction conditions | Retry per transaction contract |
| Ambiguous-commit timeout | Request may already have applied | Reconcile / check idempotency |
| Domain invariant violated | Out of seats, `CLOSED` status | Reject on business grounds; never retry to force success |

### 16.1. CAS Retries Must Redo the Full Cycle

```java
import org.springframework.dao.OptimisticLockingFailureException;

public CourseCapacityDocument reserveWithBoundedRetry(
        String authorizedId, int units) {

    final int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        CourseCapacityDocument current =
            repository.findById(authorizedId).orElseThrow();

        // Recheck OPEN and seat count on EVERY attempt.
        current.reserve(units);

        try {
            return repository.save(current);
        } catch (OptimisticLockingFailureException conflict) {
            if (attempt == maxAttempts) {
                throw conflict;
            }
            // Production: backoff, jitter, and deadline.
        }
    }
    throw new IllegalStateException("Unreachable branch");
}
```

This method assumes it lives in a service with a `repository` field. This retry pattern fits only when the logical command is allowed to reapply onto newer state. Never route ambiguous-commit timeouts through this same retry branch.

### 16.2. Retrying Subdoc Increments Can Repeat Business Effects

Suppose `increment(pageViews, 1)` succeeded, yet the client lost the response. The client resends the request, and the server increments again. Atomicity on the first increment **cannot tell that the second increment is a replay**.

If *at-least-once* analytics suffices, that may be acceptable. If each event must count strictly once, add event IDs / idempotency or a suitable counter-aggregation design.

### 16.3. Transaction Retry Callbacks Can Re-Execute Logic

A transaction may re-run its attempt callback on retriable errors per SDK rules. Placing non-Couchbase actions (email/payment/event) inside the callback risks double execution. Instead, write an outbox record inside the transaction and dispatch afterward.

### 16.4. When to Stop Retrying?

- Business preconditions no longer hold.
- Attempt limit or overall time budget is exhausted.
- Non-retriable error such as permissions, bad input, or wrong schema.
- Client requested exact viewed-version protection via `If-Match`.
- Unclear whether a prior mutation committed and the operation ID has not been reconciled.

## 17. HTTP `ETag`/`If-Match`: CAS of the Snapshot the User Viewed

A title-editing API must distinguish two versions:

- **The version the user saw** when opening the form.
- **The version the server just fetched** when receiving PUT/PATCH.

If the server simply `GET`s fresh at write time, even with valid CAS, it can overwrite content from an old form unaware that someone else edited the course.

```http
GET /api/courses/java-101
HTTP/1.1 200 OK
ETag: "opaque-version"
Content-Type: application/json

{"title":"Java Fundamentals"}
```

The client sends:

```http
PATCH /api/courses/java-101
If-Match: "opaque-version"
Content-Type: application/json

{"title":"Java Advanced"}
```

Workflow:

1. Authenticate and resolve tenant/resource.
2. Parse the strong ETag from the client per contract.
3. `GET` current entity and CAS.
4. Compare client token with current version.
5. On mismatch: return `412 Precondition Failed`; never overwrite silently.
6. On match: apply the domain change.
7. Save with CAS to block writers intervening **after the ETag check**.
8. If CAS mismatches at step 7, return `412` under the conditional-update contract.

If the endpoint requires `If-Match` and the client omits it, return `428 Precondition Required`. For commands without an HTTP precondition, CAS conflicts typically map to `409 Conflict`.

**ETag is not an authorization token.** Encode 64-bit CAS as an opaque string to prevent precision loss through JavaScript Numbers.

### 17.1. Should a UI PATCH Use a Transaction?

Usually unnecessary when modifying one document, because CAS/`@Version` already protects the requested snapshot. Only if the PATCH must mutate related documents simultaneously under a shared invariant does a transaction become necessary.

## 18. Reactive API: Design Choices Remain Identical to Blocking

Reactive programming changes the I/O model and error propagation, not atomicity boundaries.

### 18.1. Reactive Repository with `@Version`

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveCapacityRepository
        extends ReactiveCouchbaseRepository<CourseCapacityDocument, String> {
}

public final class ReactiveCapacityService {
    private final ReactiveCapacityRepository repository;

    public ReactiveCapacityService(ReactiveCapacityRepository repository) {
        this.repository = repository;
    }

    public Mono<CourseCapacityDocument> reserveOnce(
            String id, int units) {

        return repository.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Capacity not found")))
            .flatMap(current -> {
                current.reserve(units);
                return repository.save(current);
            });
    }
}
```

The publisher emits `OptimisticLockingFailureException` when CAS is stale.

### 18.2. Reactive SDK Sub-Document

```java
import java.util.List;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInSpec;
import reactor.core.publisher.Mono;

public final class ReactiveCounterService {
    private final Collection collection;

    public ReactiveCounterService(Collection collection) {
        this.collection = collection;
    }

    public Mono<Long> incrementViews(String key) {
        return collection.reactive().mutateIn(
                key,
                List.of(MutateInSpec.increment("pageViews", 1)))
            .map(result -> result.cas());
    }
}
```

This example fits an increment requiring no snapshot check. If you need `status=OPEN` and `remainingSeats>=1`, do not use it verbatim without CAS preconditions.

### 18.3. Proper Retry Scope in Reactor

```java
import java.time.Duration;
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<CourseCapacityDocument> reserveWithRetry(
        String id, int units) {

    return Mono.defer(() -> reserveOnce(id, units))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(30))
                .filter(OptimisticLockingFailureException.class::isInstance)
                .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure()));
}
```

This assumes it sits in a service with `reserveOnce`. Retry wraps outside `GET–validate–save`, resubscribing the full cycle. Never retry only `save(staleEntity)`.

Nor should you use `retryWhen` to replay mutations after ambiguous-commit timeouts without idempotency/reconciliation.

### 18.4. Reactive Transactions

If your SDK/stack offers a reactive transaction API, every operation must use **the transaction-aware context** — never mix out-of-context publishers or KV calls assuming they commit together. Pick the transaction API suited to your version, and test retried callbacks and side effects just as with blocking code.

## 19. SQL++ `UPDATE` and Query Consistency Do Not Replace CAS

Couchbase supports SQL++ to search documents via fields and indexes, or execute mutations:

```sql
UPDATE `learning`.`training`.`capacity` AS c
SET c.status = "CLOSED"
WHERE c.tenantId = $tenantId
  AND c.courseCode = $courseCode;
```

`@Version` on a Java entity never injects a CAS condition into application-written `UPDATE` statements. If a SQL++ writer modifies a document, previously loaded Repository entities become stale; meanwhile, the SQL++ writer still needs its own concurrency policy.

### 19.1. Queries Find Candidates Only — They Do Not Lock State

```sql
SELECT RAW META(c).id
FROM `learning`.`training`.`capacity` AS c
WHERE c.tenantId = $tenantId
  AND c.status = "OPEN"
  AND c.remainingSeats > 0;
```

Results are candidates only. Between returning IDs and updating, state can change. Perform a KV `GET` close to write time for body + CAS, then revalidate preconditions.

`QueryScanConsistency.REQUEST_PLUS` addresses index visibility needs, yet **never locks documents after the query** and never creates a transaction.

### 19.2. Conditional SQL++ Mutations Must Be Verified Separately

To mutate conditionally via SQL++, understand query semantics, index consistency, affected document counts, concurrency predicates, and retry behavior in your exact Couchbase version. Never assume `UPDATE ... WHERE remainingSeats > 0` matches the semantics of a transactional enrollment workflow.

When you know a single document ID and want optimistic locking, KV + CAS is usually clearer to reason about and test.

## 20. TTL, Expiry, and Durability Are Orthogonal Decision Axes

Documents can carry TTLs. Between `GET` and mutation:

```text
T0 GET K -> CAS c0, expiry approaching
T1 TTL expires, document gone
T2 REPLACE K (CAS c0) -> not found or error per API
```

Never reset `@Version` to null to re-insert unless business rules authorize creating a new lifecycle.

### 20.1. Preserve Expiry

Depending on the SDK operation and options, mutations may reset or alter expiry. When business policy requires keeping TTL:

- Check preserve-expiry options on `replace` and `mutateIn`.
- Verify Spring Data mapping and template semantics.
- Test mutations near expiration time.
- Determine whether transactions must preserve expiry as a business rule.

Valid CAS **does not guarantee accurate TTL**.

### 20.2. Durability

Durability governs replication/persistence guarantees independently of CAS and sub-document path atomicity. For payments, enrollments, or durable records, pick durability settings matching cluster capacity and actual API support.

A CAS match does not mean replicas acknowledged the mutation; transactions also require explicit durability configuration rather than granting free guarantees.

### 20.3. Delete and Recreate Under the Same Key

If `K` is deleted and recreated under the same ID, business identity may differ despite the identical key. Stale requests must never use an old CAS or silent `upsert` to keep mutating a new lifecycle. Late events may need tombstones, operation IDs, or a state machine.

## 21. Idempotency and Ambiguous Commits: Needed by All Three Options

A request can succeed on Couchbase while the client misses the response. This happens with CAS `replace`, sub-document mutations, and transaction commits alike:

```text
Client -> Couchbase: mutation
Couchbase: may commit successfully
Network: response lost
Client: timeout with unknown result
```

If the client resends:

- **CAS replace:** old CAS may mismatch, yet does not prove who changed the document.
- **Subdoc increment:** may increment a second time.
- **Transaction:** may hit duplicate enrollment ID or changed state; logical outcome must be verified.
- **Email/payment:** may fire twice without idempotency.

### 21.1. Operation IDs Must Be Stable

```text
operationId  = register-2026-00017
capacityId   = course-capacity::acme::java-101
enrollmentId = enrollment::acme::register-2026-00017
```

An operation ID lets you look up a logical registration across retries. Stable IDs alone are only half the story: the server must still persist operation state/results and reconcile before replaying side effects.

### 21.2. Outbox and Downstream Events

A transaction can write `outbox::...` alongside the enrollment so an external worker dispatches emails/events post-commit. The worker must tolerate retries and deduplicate. Never send emails directly inside a retriable transaction callback.

## 22. Testing CAS: Two Snapshots and One Stale Write

An integration test must take both reads **before the first writer saves**.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class CapacityCasIntegrationTest {
    // Real test fixture must inject repository, seed clean key, and clean up.
    private CourseCapacityRepository repository;

    @Test
    void staleSaveCannotOverrideCurrentState() {
        String id = "capacity::test::cas-001";
        repository.save(new CourseCapacityDocument(
            id, "test", "cas-001", "Java Fundamentals", 2));

        CourseCapacityDocument a =
            repository.findById(id).orElseThrow();
        CourseCapacityDocument b =
            repository.findById(id).orElseThrow();

        assertEquals(a.getVersion(), b.getVersion());

        a.reserve(1);
        repository.save(a);

        b.rename("Java Advanced");

        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(b));

        CourseCapacityDocument latest =
            repository.findById(id).orElseThrow();
        assertEquals(1, latest.getRemainingSeats());
        assertEquals("Java Fundamentals", latest.getTitle());
    }
}
```

This is a test skeleton requiring an isolated test collection. Assert **final state**, not just exceptions. Never assert CAS incremented by `1`; CAS is opaque.

### 22.1. Tests for Atomic Multi-Spec Sub-Document Operations

A separate test suite should:

1. Seed a document with `remainingSeats=2` and valid `updatedBy`.
2. `GET` body + CAS `c0`.
3. Run `mutateIn` with two specs and CAS `c0`; verify both paths changed together.
4. Include a spec with an invalid path/type to observe the entire mutation failing with zero partial updates.
5. Have another writer advance CAS before mutation; verify stale CAS changes zero paths.
6. Verify expiry when using a preserve-expiry policy.
7. Send two concurrent increments; verify the counter increments twice absent timeouts/replays.
8. Test decrementing from `remainingSeats=0`: **domain validation must reject**; never rely on atomic decrement to self-check.

### 22.2. Illustrative Sub-Document CAS Race Test

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutateInSpec;

import static com.couchbase.client.java.kv.MutateInOptions.mutateInOptions;

class SubdocCasIntegrationTest {
    private Collection capacityCollection;

    @Test
    void staleSubdocMutationMustBeRejected() {
        String key = "capacity::test::subdoc-race-001";
        // Real fixture seeds document with pageViews=0.

        var oldRead = capacityCollection.get(key);

        // Another writer increments counter and changes K's CAS.
        capacityCollection.mutateIn(
            key, List.of(MutateInSpec.increment("pageViews", 1)));

        assertThrows(
            CasMismatchException.class,
            () -> capacityCollection.mutateIn(
                key,
                List.of(MutateInSpec.upsert("updatedBy", "worker-A")),
                mutateInOptions().cas(oldRead.cas())));
    }
}
```

This test needs setup and cleanup fixtures; it is not runnable standalone as shown. It proves `mutateIn` with CAS protects stale snapshots at the document level too.

### 22.3. Transaction Tests: Atomic Enrollment

Key cases:

- Capacity is 2: transaction deducts 1 and inserts enrollment cleanly.
- Capacity is 0: transaction neither creates an enrollment nor goes negative.
- Enrollment insert fails (duplicate/business rule): capacity is not left half-deducted per contract.
- Two concurrent transactions compete for the last seat: never two valid enrollments for one seat.
- Retry with same operation ID: neither creates a second enrollment nor deducts twice.
- Callback re-runs: never sends email or charges payment twice.
- Transaction fails/times out with unknown outcome: server reconciles operation record.
- An out-of-transaction KV SDK call interleaves: verify how cluster data visibility/consistency behaves.
- Cross-collection transaction: verify actual configuration, permissions, and limits.

**Correctness tests under concurrency are mandatory.** Unit tests mocking transaction contexts cannot prove multi-document commits are atomic.

## 23. Use-Case Selection Matrix

| Use Case | Preferred Choice | Why | Pitfall to Avoid |
| --- | --- | --- | --- |
| Edit Course title | Repository `@Version` or SDK CAS | Single document; prevent stale overwrites | Do not drop UI `If-Match` |
| Increment `pageViews` | Subdoc increment | Atomic addition on one field | Replays can double-count |
| Record `lastViewedAt` | Subdoc `upsert` per policy | Updates one path | Can be last-write-wins; define policy |
| Close registration + update `updatedBy` | Multi-spec subdoc + CAS or entity `save` | Fields in one document | Do not let writers slip between check and mutation |
| Deduct seat if available | CAS + revalidation | Guards status and non-negative bound | Blind subdoc decrement can go negative |
| Deduct seat + create enrollment | Transaction | Two documents must commit together | Transactions do not solve request replays |
| Delete course while checking enrollments | Transaction or coordinated state machine | Cross-document invariant | Course CAS does not guard new enrollments |
| Batch metadata sync | CAS / conditional patch per policy | Multiple contending writers | Upserting old body drops fields |
| User edits yesterday's form | `If-Match` + CAS | Protects viewed version | Never auto-retry with fresh CAS |
| Extremely hot counter | Counter/subdoc or sharded model | Cuts RMW contention | Check idempotency/overflow |
| Send tuition confirmation | DB transaction + outbox/downstream dedupe | DB and external effects have different boundaries | Never email inside retriable callback |

## 24. Operational Observability and Performance

Metrics to collect:

- Rates of `OptimisticLockingFailureException` and `CasMismatchException`.
- Sub-document path-not-found and type-mismatch error counts.
- Transaction conflicts, aborts, retries, and timeouts.
- P50/P95/P99 latency for CAS RMW, subdoc mutations, and transactions.
- Read-to-write window duration.
- Hot key distribution.
- Rate of unguarded `upsert`/`replace` writes on sensitive collections.
- Replay / idempotency hit rates and reconciliation success rates.
- TTL/not-found errors near expiration time.
- Business invariants: non-negative seats, zero duplicate enrollments, zero dropped fields.

Safe logging example:

```text
event=capacity_mutation
strategy=subdoc_with_cas
operation=capacity.reserve
requestId=<correlation-id>
attempt=2
outcome=CAS_MISMATCH
```

Never log payloads with PII or credentials. CAS can be logged internally per policy, yet never treat CAS values as counters or timestamps. When conflicts spike, look for hot keys, non-CAS writers, and wide read–write windows before raising retry counts.

## 25. Troubleshooting Wrong Choices

| Symptom | Common Cause | Investigation Path |
| --- | --- | --- |
| Negative seats despite atomic mutation | Unguarded subdoc decrement | Check domain invariants and CAS/transactions |
| Repository constantly hits optimistic conflicts after counter increments | Document CAS changed by subdoc writer | Check counter frequency; split document if needed |
| SDK `upsert` succeeds silently yet loses edits | No CAS | Unify update-if-version policy |
| `MutateIn` fails with path/type error | JSON schema differs from code assumptions | Inspect test data and mapping contracts |
| Capacity deducted without enrollment | Two independent mutations, no transaction | Transaction or compensating workflow |
| Email sent twice | Side effect inside callback/retry | Outbox and idempotency |
| Stale `If-Match` still succeeds | Server ignored client token or swapped to new CAS | Audit conditional API |
| Document missing after `GET` | TTL/delete or wrong keyspace | Check lifecycle and collection |
| Transaction retry generates multiple UUIDs | ID generated inside callback | Assign stable operation ID before transaction |
| Query sees `OPEN` yet mutation fails | Index lag/race or CAS conflict | Revalidate on KV `GET`; keep CAS |
| TTL altered unexpectedly after update | Mutation options/semantics | Test preserve expiry |
| Transaction runs yet external KV writes separately | Non-transaction-aware API used | Fix transaction scope and integration test |

## 26. Case Study Exercise: Designing Class Registration

The application has:

```text
capacity::acme::spring-data-couchbase
  status=OPEN
  remainingSeats=1
  pageViews=500

enrollment::acme::reg-101  (not created yet)
enrollment::acme::reg-102  (not created yet)
```

Requests A (`reg-101`) and B (`reg-102`) both register for the last seat; concurrently request C increments `pageViews` and Admin D edits `title`.

**Questions:**

1. Which mechanism should C use to increment `pageViews`? Does it prevent double-counting on client retries?
2. May A and B simply call `MutateInSpec.increment("remainingSeats", -1)`? Why or why not?
3. If capacity lives alone in one document without creating an enrollment yet, how do CAS + revalidation prevent overbooking?
4. When an enrollment must be created in the same commit, what should you choose?
5. If transaction A committed yet the response was lost, how does a replayed request determine the operation already finished?
6. If Admin D submits edits from an old form, what precondition is needed beyond server-fetched CAS at PUT time?
7. If SDK subdoc increments `pageViews` between Repository's `GET` and `save`, what happens to CAS?
8. If an SDK worker replaces an old body without CAS after the transaction, what can be lost?
9. When editing both `remainingSeats` and `updatedBy` in the same document, how does a CAS-checked multi-spec `mutateIn` help?
10. If the capacity document's TTL can expire between read and mutation, what policy is needed?
11. Name at least three integration tests proving seats are never double-deducted and enrollments are never duplicated.
12. Why is sending emails directly inside a transaction callback dangerous?

**Hints:** `pageViews` fits an atomic counter if event-counting semantics allow; `remainingSeats` requires a non-negative guard. CAS protects one document; a transaction is needed for capacity + enrollment. Stable operation IDs and outboxes support retries, `If-Match` protects viewed versions, and document CAS changes after subdoc mutations. Concurrency tests must assert final state, not just exceptions.

## 27. Pre-Production Decision Checklist

1. Have you clearly specified the business invariant to protect?
2. Does the invariant span one path, one document, or multiple documents?
3. Is the operation an increment/decrement, path patch, full-body replace, or insert/delete?
4. When editing one document, did you evaluate CAS or sub-document ops before reaching for transactions?
5. Is an atomic counter truly sufficient, or are non-negative/status guards needed?
6. Does multi-spec sub-document guarantee single-document atomicity in your API?
7. When calling `mutateIn` after `GET`/validation, is CAS passed into the mutation?
8. When using Repositories, is `@Version` from the right package and mapped from real CAS?
9. When using Templates, have optimistic-locking overloads been verified by integration tests?
10. When using the SDK, do body and CAS come from the same snapshot with no blind `upsert`?
11. With multiple writers, is a consistent concurrency contract agreed for every operation?
12. Is CAS actually enforced at the final mutation rather than only checked beforehand?
13. For long-open UI forms, does the API enforce strong `ETag`/`If-Match`?
14. Do CAS retries re-read, recheck, and recompute business logic?
15. Do subdoc counter retries avoid repeating logical events on timeouts?
16. Are transaction callbacks safe to re-run with zero external side effects?
17. Are operation IDs / idempotency keys stable across retries?
18. Does the transaction truly encompass every document needing atomic commit?
19. Do all transactional calls use the transaction-aware API rather than mixing out-of-context KV calls?
20. Are transactions/workflows in place for enrollments, orders, payment states, or cross-document tombstones?
21. For emails/payments, are outboxes, compensation, and downstream idempotency in place?
22. Have TTL and preserve-expiry semantics been verified on each mutation path?
23. Is durability configured per SLAs and actual cluster topology?
24. Do you avoid resetting CAS to "rescue" an expired or stale document?
25. Do SQL++ `UPDATE` writers have their own concurrency policy rather than assuming `@Version` applies?
26. Do reactive retries wrap the full re-read cycle rather than only saving a stale entity?
27. Are there tests with two snapshots triggering CAS conflicts properly?
28. Are multi-spec subdoc atomicity, schema/path errors, and non-negative values tested?
29. Are transaction commits/aborts, duplicate requests, and ambiguous timeouts tested?
30. Are mixed Repository/Template/SDK writes tested without losing metadata?
31. Are metrics tracking latency, hot keys, retries, error classes, and business invariants?
32. Are mutation contracts documented so new service authors pick the right API?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): entity mapping, `@Version`, repositories, templates, transactions, and reactive operations.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `replace`, CAS, mutation options, and SDK exceptions.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): `lookupIn`, `mutateIn`, multi-spec operations, path mutations, and counters.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction context, commits, retries, and limitations.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): SQL++ `SELECT`/`UPDATE` and query semantics.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): error signals, retries, and resubscription.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `ETag`, `If-Match`, `409`/`412`, and conditional requests.

## Conclusion

**Choose CAS, sub-document operations, or transactions according to invariant boundaries, not API habit.** For a single document needing stale-overwrite protection, use CAS/`@Version` with business revalidation; for paths within one document, sub-document mutations reduce whole-body writes and can pair with CAS; for changes that must commit together across multiple documents, use Couchbase transactions. An atomic counter does not automatically guarantee non-negative capacity; a transaction does not automatically make a request execute once; and CAS does not protect external side effects outside Couchbase. Before production, align policies across Repository, Template, and SDK, verify TTL/durability, handle ambiguous timeouts and idempotency, and **prove correctness with concurrent integration tests on real data**.
