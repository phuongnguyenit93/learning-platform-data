# CAS Is the Document Version Token in Spring Data Couchbase

## 1. The Lost Update Problem When Multiple Processes Write Concurrently

Suppose an online learning platform stores a progress document:

```json
{
  "tenantId": "acme",
  "learnerId": "learner-17",
  "courseId": "java-101",
  "completedLessons": 6,
  "lastActivity": "lesson-6"
}
```

The document has ID `progress::acme::learner-17::java-101`. Two workers read it concurrently when `completedLessons = 6`:

- Worker A receives the lesson-7 completion event and prepares to write `completedLessons = 7`.
- Worker B processes an older request and prepares to write `completedLessons = 6` with another recently updated property.

If both write the entire document without version control, the last write can **overwrite newer data**. This is a *lost update* problem, not an issue of Couchbase generating duplicate document keys.

**CAS (Compare-And-Swap)** is Couchbase's core mechanism for handling this kind of contention via **optimistic locking**. Instead of locking the document up front and holding the lock while the user operates on it, the application reads a **version token**, works on the read data, and asks the server to accept the update only if the document **has not changed** since that read.

This article explains CAS in its role as a **document version token**, how to read and use it in the Couchbase Java SDK and Spring Data Couchbase, how to respond to conflicts, and its limitations with TTL, transactions, SQL++ queries, and the Reactive API.

## 2. What Is CAS?

Every Couchbase document can be accessed with a server-managed **CAS value**. CAS is a **64-bit** value used as a version stamp of the document at the time of observation. When a document is modified by a write operation, the CAS token of the new version changes; the application can use the previously read token to request a conditional write operation.

Think of it in three steps:

1. **Read:** fetch the document and its current CAS, say `CAS = c0`.
2. **Modify:** prepare new content based on that data.
3. **Compare-and-swap:** send the new content with the condition "only write if the current CAS is still `c0`".

If no other writer has replaced the protected version, the server allows the write and returns a **new CAS** (for example `c1`). If the document has already moved to a different CAS, the server rejects the conditional operation; the application must decide whether to re-read, merge changes, or report a conflict.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Couchbase KV
    A->>C: get(key)
    C-->>A: body v0, CAS=c0
    B->>C: get(key)
    C-->>B: body v0, CAS=c0
    A->>C: replace(key, bodyA, cas=c0)
    C-->>A: success, CAS=c1
    B->>C: replace(key, bodyB, cas=c0)
    C-->>B: failure: CAS mismatch
    B->>C: get(key) if policy allows retry
    C-->>B: bodyA, CAS=c1
```

**CAS protects one version of a single document during a single write operation**, not an automatic transaction spanning multiple documents, multiple systems, or an entire business workflow.

### 2.1. What Matters About the Nature of the Token?

| Property | Accurate Understanding | Misconception to Avoid |
| --- | --- | --- |
| Width | 64-bit value managed by Couchbase | An application-generated UUID string |
| Scope | Tied to the version of a specific document | A global counter across the entire bucket/cluster |
| Purpose | Compare whether a version is still valid at write time | Used to calculate document age or sort history |
| On read | `get` returns the body and the observed CAS token | Reading a document automatically locks it |
| On update | Use the old CAS to validate the write operation | Incrementing CAS manually with `cas + 1` in Java |
| On success | Mutation returns the CAS of the newly written version | Can keep reusing the old CAS forever |
| On conflict | Must resolve according to business rules | Retrying infinitely with old content will eventually be right |
| On delete/expire | The document may no longer exist | CAS guarantees the key exists forever |

CAS is an **opaque token**: you do not need to and should not infer meaning from its numeric value. Do not use `c1 > c0` to determine which event is newer, do not treat the difference between CAS values as an update count, and do not use CAS as a business timestamp.

### 2.2. How Does CAS Differ from Other Types of "Version"?

- **Document ID:** identifies *which document*. For example `order::acme::order-123`. CAS identifies *the version of that document*.
- **`@Version` in Spring Data Couchbase:** a Java field so Spring Data integrates optimistic locking using CAS. It is not an arbitrary counter managed by the application.
- **`schemaVersion` in JSON:** marks the data format such as v1/v2 for migration; `schemaVersion` may remain unchanged across thousands of writes.
- **`businessRevision`:** an application-defined business edit count if needed for auditing; it does not replace CAS.
- **Timestamp:** the business or server recording time; it can be stored in the body and used for reporting, but it is not a token for detecting lost updates.

In Spring Data Couchbase, CAS is **document metadata**, not a mandatory JSON body property named `cas`. Simply storing a JSON field `"cas": 42` without attaching the CAS option to the KV command will not make Couchbase treat it as a conditional update.

## 3. Why Is It Called *Optimistic* Locking?

Optimistic locking is based on the assumption that **most updates do not contend with one another**. The application does not hold a long-lived lock while the user edits data:

```text
Read body + CAS
      |
      v
Business processing / user edits
      |
      v
Write with observed CAS
      |
      +-- CAS still matches --> accept
      |
      +-- CAS changed --------> conflict, handle per policy
```

This approach fits documents that are updated infrequently or when users can be notified "the data has changed, please reload". It avoids needing to maintain locks over the long interval between reading and writing.

**However, CAS does not queue every writer in line.** If 1,000 workers update a single "hot" document concurrently, many operations can fail with conflicts; you must re-evaluate the data model, atomic command types, contention level, and retry strategy.

### 3.1. Quick Comparison with Pessimistic Locking

| Criterion | Optimistic Locking with CAS | Pessimistic Locking |
| --- | --- | --- |
| At read time | No lock needs to be held | May acquire a lock before updating |
| At write time | Checks version right at write time | Relies on still holding a valid lock |
| Conflict | A writer may be rejected and reprocessed | Other writers may have to wait or be rejected |
| Complexity | Simple for a single document, needs a retry policy | Requires managing locks, timeouts, leases |
| Suitable scenarios | Low-contention updates, UI editing data | Certain high-contention workflows needing strict coordination |
| Limitations | Does not automatically span multiple documents | Locks do not automatically create cross-system transactions |

The Couchbase SDK also offers KV-level locking for special needs, but **CAS is not the same as calling get-and-lock**. This article focuses solely on CAS as a version-check condition.

## 4. Reading CAS in the Couchbase Java SDK

The Couchbase Java SDK lets you obtain CAS from a `get` result:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

public class CasReader {
    private final Collection collection;

    public CasReader(Collection collection) {
        this.collection = collection;
    }

    public void show(String key) {
        GetResult found = collection.get(key);
        JsonObject body = found.contentAsObject();

        long observedCas = found.cas();

        System.out.println("status = " + body.getString("status"));
        System.out.println(
            "CAS = " + Long.toUnsignedString(observedCas));
    }
}
```

In the Java SDK, CAS is represented as a `long`. Printing with `Long.toUnsignedString(...)` displays the full 64-bit bit-pattern as an unsigned number; the application **does not need to add, subtract, or compare ordering on that value**.

`found.cas()` represents the version **at the exact time the body was read**. Reading the body in one call and taking the CAS from another read makes write behavior hard to reason about and prone to false rejections.

> The example assumes the collection holds a JSON object. If storing binary or another structure, read the body with the appropriate API instead of `contentAsObject()`.

### 4.1. Document CAS Is Not Chosen by the User

Do not write code like:

```java
long myCas = 1L;            // Not an application-assigned version.
long guessedNext = myCas + 1; // Not how a new CAS is generated.
```

Couchbase returns the current token. The client passes back **the exact observed token** when a conditional write is needed. After a successful mutation, the server returns a different token for the new version.

If an external API wants to send a "version" to prevent browser overwrites, CAS can be mapped to an HTTP token such as ETag/If-Match under the API contract, provided encoding/decoding is consistent, 64-bit values are handled properly, and access control is checked independently. CAS is not an authentication secret.

## 5. Replacing a Document with a CAS Condition

Suppose a user edits the display name in a profile. The client reads the document, changes the field, and calls `replace` with CAS:

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class ProfileUpdater {
    private final Collection collection;

    public ProfileUpdater(Collection collection) {
        this.collection = collection;
    }

    public long changeDisplayName(String key, String name) {
        GetResult loaded = collection.get(key);
        JsonObject edited = loaded.contentAsObject();
        edited.put("displayName", name);

        try {
            MutationResult written = collection.replace(
                key,
                edited,
                replaceOptions().cas(loaded.cas()));

            return written.cas(); // New CAS after successful write.
        } catch (CasMismatchException conflict) {
            throw new IllegalStateException(
                "Profile was updated by another process; please reload",
                conflict);
        }
    }
}
```

Here:

1. `collection.get(key)` retrieves the body and CAS `c0`.
2. `replaceOptions().cas(loaded.cas())` instructs Couchbase to replace the document only if CAS is still `c0`.
3. On success, `MutationResult.cas()` provides the CAS of the new version.
4. When the document changed before the replace, the SDK may throw `CasMismatchException`.
5. When the document was deleted or expired between read and write, the operation may report **document not found**, not necessarily a CAS mismatch.

**This is a single write attempt**, with no automatic merge and no automatic retry. The snippet intentionally highlights the CAS condition; production code must also validate the tenant, check fields, verify write permissions, handle timeouts, and satisfy business policies.

### 5.1. Why Not Use `upsert` to "Make Sure the Update Goes Through"?

`upsert` can write a document when the key does not exist or replace the content when the key already exists. Using `upsert` unconditionally where optimistic locking is needed allows a slow writer to overwrite newer content without detecting the conflict.

`replace` can be paired with a CAS condition to require **the exact version**; `insert` serves create-if-absent, and `remove` can use CAS when you want to delete **the exact version** that was read.

| Purpose | Suitable KV Operation | Key Point to Remember |
| --- | --- | --- |
| Create when key does not exist yet | `insert(key, body)` | Does not overwrite an existing document |
| Update a known document | `replace(key, newBody, cas=observed)` | Detects that another writer modified it |
| Delete the exact observed version | `remove(key, cas=observed)` | Avoids blindly deleting a newly modified document |
| Unconditional write | `upsert` or write without CAS when appropriate | Must not be confused with optimistic locking |
| Update requiring multi-document computation | Transaction when appropriate | Single-document CAS is not enough |

Not every `replace` call automatically protects against lost updates: **you must pass the right CAS** or use a mapping layer that actually implements optimistic locking.

### 5.2. Deleting with CAS

Example of deleting only the inspected version:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public void deleteObservedVersion(Collection collection, String key) {
    GetResult found = collection.get(key);

    // Business layer must check permissions and deletion conditions here.

    collection.remove(
        key,
        removeOptions().cas(found.cas()));
}
```

If someone updates the document after the read, the conditional delete is rejected rather than deleting content the caller never saw. If the document is already gone, handle not-found explicitly per the API contract; do not treat every not-found as "delete succeeded" if the operation has side effects that require reconciliation.

## 6. Illustrating Two Writers and the Lost Update Bug

Suppose a product is stored as:

```json
{
  "sku": "SKU-101",
  "name": "Keyboard",
  "price": 500000,
  "stock": 10
}
```

Two workers read version `c0`:

| Time | Worker A | Worker B | Couchbase |
| --- | --- | --- | --- |
| T0 | Reads `stock=10`, CAS `c0` | Reads `price=500000`, CAS `c0` | Body v0 |
| T1 | Prepares `stock=9` | Prepares `price=480000` | Unchanged |
| T2 | `replace(..., cas=c0)` succeeds | Has not written yet | A's body, CAS `c1` |
| T3 | Done | `replace(..., cas=c0)` fails | Still A's body |
| T4 | — | Re-reads body/`c1` and decides how to apply price change | Both intents can be preserved |

If B omits CAS and overwrites the entire body read at T0, `stock=10` could come back, causing a **lost update**. CAS makes the conflict explicit.

**Do not assume both changes can always be merged automatically.** If A and B both adjust the price under different rules, a retail application may ask a user to resolve the conflict instead of picking the last write automatically.

### 6.1. CAS Is Not an Atomic Increment/Decrement Operation

The `get → update stock → replace with CAS` pattern can work under low contention if retried properly and invariants are checked. However, for high-write-frequency counters, you may need:

- Couchbase's **atomic counter** API when the data is modeled appropriately.
- **Sub-document mutation** operations when updating only part of the JSON and the semantics fit.
- Sharding hot data or batching events to reduce the number of writers contending on one document.
- Transactions when the transformation depends on conditions across multiple documents.

CAS tells you the version changed; it **does not add or subtract quantities by itself**, cannot replace checking `stock >= quantity`, and does not guarantee every subtraction remains valid on retry.

## 7. Spring Data Couchbase Integrates CAS via `@Version`

Spring Data Couchbase provides optimistic locking when an entity has a field annotated with **`@Version`**. For Couchbase, this field maps the document's CAS.

Example:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class StudentProfileDocument {

    @Id
    private String id;

    private String tenantId;
    private String displayName;
    private Instant updatedAt;

    @Version
    private Long version;

    protected StudentProfileDocument() {}

    public StudentProfileDocument(String id,
                                  String tenantId,
                                  String displayName) {
        this.id = id;
        this.tenantId = tenantId;
        this.displayName = displayName;
        this.updatedAt = Instant.now();
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String nextName) {
        this.displayName = nextName;
        this.updatedAt = Instant.now();
    }
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface StudentProfileRepository
        extends CouchbaseRepository<StudentProfileDocument, String> {
}
```

Update flow:

```java
public final class StudentProfileService {
    private final StudentProfileRepository repository;

    public StudentProfileService(StudentProfileRepository repository) {
        this.repository = repository;
    }

    public StudentProfileDocument rename(
            String authorizedProfileId,
            String nextName) {

        StudentProfileDocument current =
            repository.findById(authorizedProfileId).orElseThrow();

        current.rename(nextName);

        // Spring Data uses the entity's @Version/CAS information
        // to enforce optimistic locking when saving through the appropriate path.
        return repository.save(current);
    }
}
```

Here the caller must already be authenticated and authorized for `authorizedProfileId`. Exact mapping and exception details depend on the version of Spring Data Couchbase in use; write integration tests against your actual configuration.

If the document is modified by another request after `findById`, a `save` along the version-controlled path should **not silently overwrite**. Spring Data typically throws an exception in the **`OptimisticLockingFailureException`** hierarchy; the API layer should map conflicts to an appropriate response, such as HTTP `409 Conflict`, after classifying the error properly.

### 7.1. `@Version` and CAS Are Not User-Editable JSON Fields

Do not manually increment the `version` field:

```java
// Anti-pattern:
profile.setVersion(profile.getVersion() + 1L);
```

`@Version` is for Spring Data to manage the version/CAS during entity mapping. It is not a client-chosen "business revision number". When saving a new document or reloading a document, the framework manages version information according to its mapping contract.

If you need to display change history to users or store a sequential `revisionNumber`, define a separate business field and design its increment rules. Do not derive sequential revisions from CAS.

### 7.2. When Does `@Version` Actually Protect the Write Path?

This mechanism must go through a **mapping API that supports optimistic locking**. A direct SDK call such as:

```java
collection.upsert(key, jsonBody);
```

does not inspect the Java entity's `@Version`, because the SDK takes a key and body directly; it does not run Spring Data entity mapping. Likewise, a SQL++ `UPDATE` statement or an ETL job can write to the document and change its CAS; an older Spring Data writer will detect a CAS mismatch on a later write, but **that SQL++ statement does not automatically inherit the repository's `@Version` check**.

If a project mixes `CouchbaseRepository`, `CouchbaseTemplate`, and the SDK, explicitly document which paths use CAS and which perform unconditional writes. Never see `@Version` on an entity and assume **every writer** is protected.

### 7.3. An Entity Loaded from a Repository vs. a Newly Constructed DTO

A request DTO containing only `id` and edited fields does not automatically carry the **CAS matching the version the user saw**. If a controller constructs a new entity with `@Version = null` and calls `save`, the application risks taking the wrong create/update path or failing depending on mapping behavior.

For a UI that must prevent overwriting newer versions:

1. Return an **opaque version token** to the client on read.
2. Have the client send that token back with the edit request, for example via `If-Match`.
3. The server **must not silently read the latest CAS and pretend the client accepted the newer version**.
4. The server compares the version the client saw with the version being written and applies the appropriate CAS condition.
5. On conflict, return a response so the client can reload or perform an intentional merge.

**A CAS token is not an access permission.** Before reading or writing, the service layer must still verify tenant ownership and user permissions.

## 8. Distinguishing CAS Conflicts from Other Errors

Applications should have a response policy per failure type rather than catching every error and retrying the same way.

| Situation | Possible Symptom | Meaning | Handling Approach |
| --- | --- | --- | --- |
| CAS differs from read version | `CasMismatchException` (SDK) or corresponding optimistic locking exception | Another writer changed the document | Re-read/merge or report conflict |
| Document deleted/expired | `DocumentNotFoundException` or not-found error | Document no longer exists at the key | Per contract: return not-found, check TTL or delete workflow |
| Target key already exists on create | `DocumentExistsException` | A document already occupies the ID | Distinguish valid retry from create conflict |
| Network/timeout error | Timeout or ambiguous write outcome | Unknown whether server committed | Re-read to verify; do not write blindly |
| Insufficient permissions | Authorization error | Caller is not allowed to act | Do not automatically retry with higher privileges |
| Invalid input data | Validation error | Unrelated to CAS | Return input error |
| Multi-document conflict | Transaction error/abort | Cannot assume all steps committed | Retry transaction per corresponding guidelines |

When coding against the Java SDK, `CasMismatchException` is the canonical error for a mutation whose CAS no longer matches. With Spring Data, the exception layer may translate it into a Spring exception; catch and map the exact type thrown by your actual library version.

**Do not interpret every timeout as a CAS conflict.** A write timeout can happen after the server has already committed the write; resending the old payload with an unconditional operation can overwrite newer data.

## 9. Retrying CAS: Re-read and Re-apply the *Intent*, Not the *Old Snapshot*

In a concurrent system, retries are normal. But a correct retry algorithm must preserve business invariants.

### 9.1. Two Different Retry Patterns

**Wrong pattern: reusing the old CAS and body**

```text
read body v0, CAS=c0
replace with CAS=c0 -> mismatch
replace body v0 again with CAS=c0 -> mismatch
... infinite loop
```

The CAS is already stale, so retrying the same request without re-reading usually accomplishes nothing.

**Principled pattern: re-read and compute from intent**

```text
Read latest document + new CAS
   -> check business preconditions
   -> compute changes on the new body
   -> replace with the newly read CAS
   -> if conflict: consider re-reading, cap retry attempts
```

If a user sets `displayName = "Lan Anh"`, the system can reapply the request onto the newer content **if no other business conflict rules apply**. However, if the request is "deduct 2 units from inventory" or "transfer money", you must check inventory/balance preconditions and idempotency; if the event was already processed earlier, do not apply it a second time.

### 9.2. Bounded Retry Example for a Simple Update

The code below illustrates a short retry loop for changing a display name; it deliberately does **not** send emails or call external systems inside the retry loop:

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class ProfileRetryWriter {
    private final Collection collection;

    public ProfileRetryWriter(Collection collection) {
        this.collection = collection;
    }

    public void renameWithBoundedRetry(String key, String newName) {
        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            GetResult loaded = collection.get(key);
            JsonObject updated = loaded.contentAsObject();

            // Each attempt computes changes on the NEWLY read version.
            updated.put("displayName", newName);

            try {
                collection.replace(
                    key,
                    updated,
                    replaceOptions().cas(loaded.cas()));
                return;
            } catch (CasMismatchException conflict) {
                if (attempt == maxAttempts) {
                    throw new IllegalStateException(
                        "Update repeatedly contended", conflict);
                }
                // Production: bounded backoff/jitter if needed.
            }
        }
    }
}
```

This code is only suitable for simple operations that can be **safely reapplied**. Do not use it verbatim for history-dependent rules, moderated price updates, balance deductions, or creating new resources.

In high-contention environments, a bounded number of retries with backoff/jitter is usually better than a tight continuous loop. Measure the CAS conflict rate before choosing attempt limits and wait durations.

### 9.3. A Conflict Can Be the Right Signal

An edit request submitted from a web page that has been open for 30 minutes should probably **be rejected** when another staff member just updated the record. Instead of silently re-reading and overwriting, the UI should let the user compare the old and new versions and decide.

**Retrying is not an end in itself.** The goal is to preserve business intent and prevent lost updates.

## 10. CAS with Creation and Idempotency

CAS solves the case where **an already-read document risks being overwritten**. It is not the sole solution for creation operations.

Suppose two requests both want to create:

```text
cart::acme::customer-17
```

If the requirement is "create only one active cart":

- Use KV `insert` to create only if absent.
- If `DocumentExistsException` is thrown, read the existing document and decide whether to reuse it or report a conflict.
- When updating the cart, use CAS to avoid losing changes from concurrent operations.

Conversely, if each request generates a new `orderId = UUID.randomUUID()`, two duplicate requests can create **two documents with different IDs** with no CAS conflict. To prevent business-level duplicate creation, you must use an idempotency key or uniqueness constraints per contract.

| Problem | Appropriate Tool |
| --- | --- |
| Create exactly one document for a known ID | `insert-if-absent` |
| Update a document without overwriting a newer version | CAS / `@Version` |
| Same HTTP request submitted twice | Idempotency key and stable business ID |
| Uniqueness by email/SKU | Appropriate business constraint / reservation mechanism |
| Two documents must change together | Transaction or consistent workflow |
| Side effects via payment/email | Downstream idempotency, outbox, reconciliation |

Do not confuse `@Version` with full-request deduplication. A document with safe CAS handling can still have a business duplicate created under another ID by a different handler.

## 11. Is CAS Affected by TTL and Delete/Recreate?

TTL (*time-to-live*) governs how long a document exists. A document can expire after it is read and before it is written:

```text
T0: get(key) -> body, CAS=c0
T1: document expires and is no longer retrievable
T2: replace(key, ..., cas=c0) -> document not found
```

The application must not assume that CAS `c0` guarantees the document still exists at write time. When TTL expires or the document is deleted, `replace` on the old ID can fail with **not found**.

If another process creates a new document with the **same ID** after the old document expires, treat it as a new document lifecycle. Do not rely on an old CAS to verify entity continuity or treat the CAS token as a historical ID. If IDs must never be reused, you need a business constraint more durable than TTL.

### 11.1. Updates Can Accidentally Change Expiry

When using certain KV write commands, check how the operation handles expiry. If business policy requires keeping the previous expiration time, the SDK offers preserve-expiry options on supported operations; configure and test this for your SDK version.

**CAS and expiry are two distinct metadata dimensions**:

- CAS: checks the version to prevent overwrites.
- Expiry: determines how long the document lives.

A successful CAS-conditional operation **does not prove by itself** that TTL was preserved as intended. Likewise, do not use an expiry timestamp as CAS or vice versa.

### 11.2. A New Mutation Produces a New CAS

With the Java SDK, a successful write typically returns `MutationResult.cas()`. If you immediately need to perform a subsequent conditional write on the **same document**, use the new CAS or re-read depending on the business flow; do not keep using the previous version's CAS.

CAS is not a tool for inferring "how many times it was edited", "which lesson finished first", or "which document is newer across the system". If auditing or ordering is needed, store business fields and implement an appropriate history mechanism.

## 12. Does CAS Span Multiple Documents?

No. A CAS condition checks the version of **the document being operated on**.

Suppose we transfer 100 reward points from document A to document B:

```text
A.points = 500
B.points = 200

Requirement:
A.points -= 100
B.points += 100
```

Two separate `replace(..., cas=...)` calls can lead to:

```text
Replace A succeeds
Replace B fails or times out
=> A has points deducted, B has not received points
```

A's CAS cannot ensure that B is also updated. You need **Couchbase distributed transactions** when the use case and API support them, or a workflow/saga/outbox pattern with controlled compensation.

Inside an appropriate transaction, Couchbase manages conflicts and multi-document commits, but you must not assume every repository/SDK call outside the transaction context participates automatically. Also avoid placing non-database side effects inside a transaction callback that can be retried without idempotency.

### 12.1. CAS and Durability Are Not the Same Either

CAS answers "does the observed version still match so the write can proceed?". **Durability** answers "to what degree has the write been confirmed durable under the deployment policy?". A CAS-protected update still needs the right durability level if the business requires protection against data loss on node failure.

Do not interpret CAS as confirmation that data has replicated everywhere or achieved a specific durability guarantee. Durability options are a separate write and infrastructure decision.

### 12.2. CAS Does Not Replace Access Control

Even if a client guesses a document key and CAS, it still **must not have permission to edit** without authentication and authorization. In multi-tenant systems, verify tenant permissions before accessing the collection; a tenant prefix in the key is only a naming convention, not a security mechanism.

## 13. CAS in the Reactive API

When using the Couchbase Java SDK Reactive API, the idea is unchanged: **read the body and CAS, then write with that exact CAS**. Example of a single update attempt:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class ReactiveProfileUpdater {
    private final Collection collection;

    public ReactiveProfileUpdater(Collection collection) {
        this.collection = collection;
    }

    public Mono<Long> renameOnce(String key, String newName) {
        return collection.reactive().get(key)
            .flatMap(loaded -> {
                JsonObject edited = loaded.contentAsObject();
                edited.put("displayName", newName);

                return collection.reactive().replace(
                        key,
                        edited,
                        replaceOptions().cas(loaded.cas()))
                    .map(MutationResult::cas);
            });
    }
}
```

This snippet does not retry automatically. If you add `retryWhen(...)`, distinguish which errors are retryable, limit attempts, and ensure **each retry reads the current version and recomputes the change**. In Reactor, where you place the retry operator determines whether only the stale mutation repeats or the read step also repeats.

A publisher can be resubscribed; do not generate new UUIDs or emit external side effects inside a branch that may re-execute without idempotency. CAS prevents overwriting **one document**, not duplicate payments, emails, or resources created under another key.

### 13.1. Reactive Repositories and `@Version`

When using `ReactiveCouchbaseRepository` with an entity having `@Version`, the appropriate entity save path can also leverage Spring Data optimistic locking. Conflict reactions can be handled in the pipeline, but **do not automatically turn every conflict into a retry** if the business requires users to resolve concurrent edits.

Between blocking repositories, reactive repositories, `CouchbaseTemplate`, and the direct SDK, the API choices differ; **the CAS rule is the same**: the token must belong to the version being updated, and the writer must actually pass/enforce that condition.

## 14. When Should You Not Rely on CAS Alone?

| Problem | What Does CAS Help With? | What Else Is Needed? |
| --- | --- | --- |
| Two people editing a profile | Detects overwrites from a stale version | Conflict/merge UI, version token |
| Two workers updating progress | Blocks blind last-write-wins | Merge rules, bounded retry |
| Very high-traffic inventory | Detects contention | Counters, atomic sub-document ops, model reducing hot keys |
| Duplicate order creation on timeout | Protects updates to existing orders | Idempotency key and create-if-absent |
| Transferring points between accounts | Protects each individual document | Transaction or multi-document consistency workflow |
| Changing a document's key | Detects if source changed after copy | Migration/cutover/alias workflow |
| Document with TTL | Detects version while document exists | Expiry policy and not-found handling |
| Updates via SQL++ | New CAS can cause older KV writers to fail | Queries must have their own concurrency policy |
| Sending email on update | Does not prevent resends outside Couchbase | Outbox/downstream idempotency |
| Auditing or viewing history | Does not store full history | Separate event log/audit records |

## 15. Integration Scenario with HTTP ETag/If-Match

An admin application allows editing course details. Two users may open the edit page at the same time. One design returns a version token on GET, then requires PUT/PATCH to send back the token that was read.

```http
GET /api/courses/course-42

HTTP/1.1 200 OK
ETag: "v-opaque-c0"
Content-Type: application/json

{"courseId":"course-42","title":"Java Fundamentals"}
```

Later:

```http
PUT /api/courses/course-42
If-Match: "v-opaque-c0"
Content-Type: application/json

{"title":"Java Basics"}
```

This is a **conceptual model**. The string `v-opaque-c0` only illustrates an ETag token; it is not a real numeric CAS or a mandatory SDK format. The application must define safe token mapping, verify permissions, bound payloads, pass the verified CAS into the write operation, and handle the outcome:

- **Version still matches:** allow the edit, return a new ETag.
- **Version has changed:** return a precondition error, typically `412 Precondition Failed` under HTTP semantics.
- **Document does not exist:** handle `404 Not Found` or the appropriate rule; do not silently upsert if the API is update-only.
- **Missing `If-Match` when required:** reject per contract, for example `428 Precondition Required`.

**Subtle mistake:** the controller reads the latest document from Couchbase and uses that fresh CAS for `replace`, ignoring the token sent by the client. Doing so lets someone editing an old form overwrite the newer version; lost-update protection for **the version the user actually saw** is defeated.

Do not treat providing a CAS as proof of permission to edit. Authorization must still be verified independently.

## 16. Testing CAS and Optimistic Locking

Alongside unit tests for business transformations, you should have **integration tests against Couchbase** because CAS conflicts depend on real document state and real write paths.

### 16.1. Two Requests Sharing the Same CAS

Core test procedure:

1. Create a source document with a deterministic key.
2. Read it **twice**, saving `GetResult A` and `GetResult B` before any writer writes.
3. Have A execute `replace(key, bodyA, cas=A.cas())` and succeed.
4. Have B execute `replace(key, bodyB, cas=B.cas())` and assert it is rejected for stale CAS.
5. Re-read the body and verify A's data was not overwritten by B.
6. If B needs to merge, read the new CAS, apply merge rules, and retry in a controlled way.

Do not write a test where B reads **after** A has already written, because B would then get the new CAS and succeed legitimately; the test would fail to reproduce the conflict under verification.

### 16.2. Testing `@Version` with a Repository

```java
// Pseudocode for an integration test; assumes the repository is configured.
StudentProfileDocument a =
    repository.findById(profileId).orElseThrow();
StudentProfileDocument b =
    repository.findById(profileId).orElseThrow();

a.rename("Update A");
repository.save(a);

b.rename("Update B");
// Expect saving b to be rejected because the version is stale.
// Specific assertion should check the exception for the Spring Data version in use.
repository.save(b);
```

In real tests, use `assertThrows` or Reactor `StepVerifier` as appropriate for your chosen API, and also verify the final state in Couchbase. If code runs across multiple services, ensure at least one test covers the SDK path and one covers the repository path to confirm no writer is accidentally performing unconditional writes.

### 16.3. Key Test Matrix

| Case | Expected Result |
| --- | --- |
| Read then replace with matching CAS | Succeeds, receives new CAS |
| Two readers with same CAS, one writer writes first | Second writer is rejected |
| `replace` without CAS on a protected path | Test/review catches misconfiguration |
| `remove` with stale CAS | Does not delete the newer version |
| Document deleted between read and write | Not-found is detected |
| Document expires via TTL between read and write | Not-found or new lifecycle handled |
| Two documents with different IDs | Each document's CAS is handled independently |
| Repo with `@Version` | Stale entity does not overwrite newer version |
| SDK job using `upsert` outside repository | Test flags potential break in optimistic locking assumption |
| Retry after CAS mismatch | Re-reads and reapplies changes |
| Retry after timeout with unknown commit | Verifies state instead of blind write |
| Two users edit the same field | Clear conflict policy applied |
| Two users edit different fields | Controlled merge, not assumed safe blindly |
| Transaction updating two documents | Both changes are atomic per supported API |
| Update with TTL | Expiry preserved/updated per policy |

## 17. Case Study Exercise: Learning Progress

A school stores a document:

```text
key = progress::acme::learner-17::java-101
```

Body:

```json
{
  "tenantId": "acme",
  "learnerId": "learner-17",
  "courseId": "java-101",
  "completedLessons": 8,
  "lastActivity": "lesson-8"
}
```

Two workers process concurrently:

- Worker A writes `completedLessons = 9` after confirming lesson 9.
- Worker B updates `lastActivity` from an older event.
- Both read CAS `c0` before either worker wrote.

**Questions:**

1. If A writes first with `cas=c0`, what happens when B writes with `cas=c0`?
2. If B retries, may it reuse the exact old body?
3. If `completedLessons` may only increase, what business condition must be checked when B re-reads?
4. If the document just hit its TTL, is `CasMismatchException` the only error that can occur?
5. If a separate `CourseSummary` document must also be updated, is CAS on the progress document enough?

**Hint:** A creates a new version; B gets a conflict due to stale CAS. B must re-read, preserve `completedLessons = 9`, and only apply the `lastActivity` change if the new event is valid by business timestamp/sequence. Never roll progress backward during a retry. When a document expires, not-found may occur. For synchronized updates across two documents, use a transaction or appropriate consistent workflow rather than relying on a single document's CAS.

## 18. Pre-Production Checklist

1. Have you clearly identified the document ID, collection, and every writer that can modify the same document?
2. Do you treat CAS as an **opaque 64-bit version token**, not a timestamp or counter?
3. Does the SDK path take the CAS from the same read as the body and pass it via `replaceOptions().cas(...)`?
4. Are CAS mismatch, document not found, timeout, duplicate key, and permission errors handled distinctly?
5. When using Spring Data, does the entity have `@Version` and do write paths go through mapping that supports optimistic locking?
6. Are there any writers using unconditional `upsert` or SQL++ `UPDATE` that mutate the document outside the contract?
7. Does the retry flow **re-read and recompute business intent** instead of endlessly repeating the old payload?
8. Are retry limits and backoff configured when a document experiences repeated contention?
9. For editing UIs, do you enforce the version **the client actually saw** (`ETag`/`If-Match` or equivalent)?
10. Do quantity additions/subtractions check invariants and idempotency rather than relying solely on CAS?
11. Have you considered atomic counters/sub-document ops or splitting hot documents under high contention?
12. With TTL, are expired documents handled and is expiry preserved/updated per policy?
13. For multiple documents, do you use transactions or compensating workflows instead of per-key CAS alone?
14. For external side effects, is there an outbox or downstream idempotency when retries can repeat?
15. Are CAS conflict rates, retry counts, latency, and optimistic locking errors monitored?
16. Are there integration tests for two readers with the same CAS, Spring Data `@Version`, and the SDK path?
17. Are tenant permissions checked before accepting a CAS or updating by document ID?
18. Have you verified the exact Spring Data Couchbase and Couchbase Java SDK versions and APIs in use?

## References

- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): reading documents, CAS, `replace`, `remove`, and write options.
- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): `@Id`, `@Version` mapping, repositories, and templates.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactions when changes span multiple documents.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): query behavior and update statements for non-KV data access paths.

## Conclusion

**CAS is the version token of a Couchbase document**, allowing the server to reject writes based on a stale version. In the Java SDK, the common flow is **`get → extract CAS → modify body → replace/remove with CAS`**; in Spring Data Couchbase, `@Version` integrates this concept into entities and repositories. CAS solves *lost updates* for **a single document**, but it does not replace idempotency on creation, multi-document atomicity, authorization, write durability, or handling side effects outside Couchbase. To build consistent applications, treat CAS as a server-managed opaque token, resolve conflicts by re-reading and applying business rules, and test deletions, TTL expiration, timeouts, and concurrent updates.
