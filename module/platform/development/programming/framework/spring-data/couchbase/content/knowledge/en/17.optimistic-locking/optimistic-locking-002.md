# Mapping CAS to the `@Version` Property in Spring Data Couchbase

## 1. Goal: Use Document Versions to Prevent Overwriting Newer Data

In Spring Data Couchbase, a Java entity represents a document stored in a **bucket/scope/collection**. The field annotated with `@Id` holds the **document ID**, while the field annotated with **`@Version`** tells Spring Data that the entity should apply **optimistic locking** on writes.

Couchbase manages **CAS (Compare-And-Swap)** — the token of the document version at the time of reading. When Spring Data maps CAS to a `@Version` property, the application can detect scenarios such as:

- Workers A and B both read a document at an older version.
- A edits and saves first, creating a new version.
- B still holds an entity read before A's change.
- B tries to save the stale entity: the CAS-checked update must be rejected rather than silently overwriting A.

For example, a course with a title and tuition price:

```text
Document ID: course::acme::java-101

T0: title="Java Fundamentals", price=499000, CAS=c0
T1: A changes title="Java Basics" and saves with CAS=c0 -> success, CAS=c1
T2: B changes price=399000 from version c0 and saves with CAS=c0 -> conflict
```

If B is not rejected, B's old body could revert `title` back to `"Java Fundamentals"`, causing a **lost update**. Using `@Version` enables the mapping layer to reject that condition and force the application to resolve the conflict according to business rules.

### Expected Outcomes

Learners will be able to declare `@Version` from the right package, distinguish CAS from business revision numbers, describe the version lifecycle when loading/saving entities, enforce update control for APIs using `ETag`/`If-Match`, handle optimistic locking errors, design non-destructive retries, and test concurrent operations across repositories, `CouchbaseTemplate`, the SDK, and the Reactive API.

## 2. CAS Is Metadata, Not an Application Edit Counter

**CAS** in Couchbase is a **server-managed 64-bit** token used to verify whether a document version is still current at write time. The structure and numeric value of the token are not a business contract.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant C as Couchbase
    A->>C: GET document K
    C-->>A: body v0 + CAS c0
    B->>C: GET document K
    C-->>B: body v0 + CAS c0
    A->>C: REPLACE K, body A, if CAS=c0
    C-->>A: OK, CAS c1
    B->>C: REPLACE K, body B, if CAS=c0
    C-->>B: CAS mismatch; do not overwrite
```

With Spring Data Couchbase, `@Version` is the **mapping bridge** between the CAS token and the Java object. The framework reads the token alongside the document, places it into the version property, and uses it when executing the corresponding conditional update operation.

| Concept | Where It Lives | Purpose |
| --- | --- | --- |
| `@Id` | Entity property mapping the document ID | Identifies which document to access |
| CAS | Document version metadata in Couchbase | Confirms the read snapshot is still current |
| `@Version` | Annotation on a Spring Data entity property | Connects optimistic locking to entity mapping |
| `schemaVersion` | Custom business field if needed | Manages JSON structural schema versions |
| `revisionNumber` | Custom business field if needed | Counts/orders history per application conventions |
| `updatedAt` | Business field | Tracks update time; does not replace CAS |

CAS does not increment sequentially as 1, 2, 3. Do not write `version++`, do not use `CAS_A > CAS_B` to infer which data is newer between two documents, and do not treat the difference between CAS values as an edit count.

**Note on the JSON body:** CAS is metadata managed by Couchbase, not a `"version"` field that a client can simply include in the JSON body to trigger optimistic locking. If the system needs to query or store business version history, define a separate field with its own contract.

## 3. Importing the Right `@Version` and Declaring the Entity

Use **`org.springframework.data.annotation.Version`** — do not confuse it with the JPA annotation or an annotation of the same name from another library.

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class CourseDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String courseCode;
    private String displayTitle;
    private Instant updatedAt;

    protected CourseDocument() {
        // For the mapping mechanism.
    }

    public CourseDocument(String id,
                          String tenantId,
                          String courseCode,
                          String displayTitle) {
        this.id = id;
        this.tenantId = tenantId;
        this.courseCode = courseCode;
        this.displayTitle = displayTitle;
        this.updatedAt = Instant.now();
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getDisplayTitle() {
        return displayTitle;
    }

    public void rename(String nextTitle) {
        if (nextTitle == null || nextTitle.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.displayTitle = nextTitle;
        this.updatedAt = Instant.now();
    }
}
```

Intentional design points:

1. `id` and `version` have no public setters: callers cannot arbitrarily alter identity or version.
2. The `version` property has type **`Long`**: a common choice for representing CAS and expressing the unversioned state via `null`.
3. The `rename` method modifies only business content. CAS is managed by the framework; do not mutate it with Java arithmetic.
4. `@Version` does not grant tenant access by itself. The service must verify permissions before modifying data.
5. The entity maps consistently to the **correct collection**; bucket/scope/collection configuration in a specific project must match the deployment environment.

### 3.1. Can Primitive `long` Be Used?

Spring Data versions may support appropriate primitive/wrapper types for the version property, but **`Long`** is usually clearer regarding the entity lifecycle:

- New unsaved entity: `version == null` indicates no token has been read yet.
- Entity after save/load: holds the CAS token from Couchbase.
- Entity copied/rebuilt with a builder: avoid accidentally setting `version = null` for an update.

With primitive `long`, the default value `0` is easily mistaken for an application-managed "initial version". Do not rely on guesswork; verify new-entity detection behavior for the exact Spring Data version in use, especially when an entity implements `Persistable` or has custom `isNew()` rules.

### 3.2. Why Not Use `@jakarta.persistence.Version`?

`jakarta.persistence.Version` belongs to JPA and follows the contract of relational persistence providers. In this material, use:

```java
import org.springframework.data.annotation.Version;
```

Likewise, `@Document` must come from Spring Data Couchbase. A project using both JPA and Couchbase should inspect exact imports rather than relying on annotation short names.

## 4. Mapping Lifecycle: CAS ↔ `@Version`

For an entity properly managed by Spring Data Couchbase, the overall lifecycle is:

```mermaid
flowchart TD
    A["Create new CourseDocument: version=null"] --> B["Repository/Template initial write"]
    B --> C["Couchbase stores document and assigns CAS c0"]
    C --> D["Resulting entity has @Version reflecting c0"]
    D --> E["Reload via findById: body + CAS c0"]
    E --> F["Modify business properties"]
    F --> G["Save with CAS c0 condition"]
    G -->|Matches| H["Success: CAS c1, version updated"]
    G -->|Mismatch| I["Optimistic locking failure"]
    I --> J["Re-read or report conflict"]
```

Distinguish the **creation lifecycle** from the **update lifecycle**:

- **Creation:** no document CAS exists yet because the document has not been persisted. The framework selects the create operation based on mapping metadata and new-entity detection.
- **Read:** the document version's CAS token is mapped into the `@Version` field.
- **Update:** the write operation uses the read token to ensure the version has not been altered by another writer.
- **Successful update:** the new CAS is returned from Couchbase and the entity's version property is synchronized according to the mapping contract.
- **Conflict:** updates must not be silently lost. Spring Data raises an optimistic locking failure; the application decides the next step.

The key rule is **never reconstruct an entity from request data and assume it holds the right CAS**. A new entity with the same `@Id` as an existing document but missing `@Version` is not a valid snapshot of the document the user just viewed.

### 4.1. Do Not Treat a Read Entity as a "Lock" Held Until Save

CAS does not lock the document for the interval between `findById` and `save`. If a user keeps an edit page open for 15 minutes, others can still update the document. The write submitted by the user with the stale page will need the appropriate version token to detect the conflict.

CAS is checked only when the conditional operation executes. This makes optimistic locking lighter than holding long-lived locks, while requiring the application to prepare an error/merge policy for concurrent edits.

### 4.2. Continue Working Only with the Returned Instance

When using an entity save API, work with the **returned entity** or reload if you need the current token:

```java
CourseDocument draft = new CourseDocument(
    "course::acme::java-101",
    "acme",
    "java-101",
    "Java Fundamentals"
);

CourseDocument saved = courseRepository.save(draft);

Long observedVersion = saved.getVersion();
```

This example assumes `courseRepository` is initialized and the ID does not yet exist in the target collection. Exact object-mapping contracts may differ for immutable entities, constructor mapping, or template APIs; do not assume the input instance is **guaranteed** to be mutated in place. Use the returned instance and run integration tests against your deployed version.

**Do not generate CAS using a UUID or timestamp.** That value must come from a save or read confirmed by Couchbase.

## 5. Repository: Read Two Copies, Only One Update Succeeds

Declaring the repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseRepository
        extends CouchbaseRepository<CourseDocument, String> {
}
```

To observe `@Version` in action, imagine two workers performing reads **before any update occurs**:

```java
String key = "course::acme::java-101";

CourseDocument copyA =
    courseRepository.findById(key).orElseThrow();
CourseDocument copyB =
    courseRepository.findById(key).orElseThrow();

// Both reads observe the same CAS version c0.
Long versionA = copyA.getVersion();
Long versionB = copyB.getVersion();

copyA.rename("Java Basics");
CourseDocument savedA = courseRepository.save(copyA);
// A's operation succeeds if there is no other contention.

copyB.rename("Java Introduction");
// B uses a stale version: saving must trigger an optimistic lock conflict.
courseRepository.save(copyB);
```

This is an **illustrative scenario**, not a complete test method: a real test must catch the expected exception and verify the final document still contains A's update.

In a properly configured Spring Data Couchbase version, optimistic locking failures typically belong to the **`org.springframework.dao.OptimisticLockingFailureException`** hierarchy. The direct SDK can throw other CAS errors such as `CasMismatchException`. The service layer must distinguish them instead of catching `Exception` and retrying everything.

### 5.1. Is Saving a New Document an `insert-if-absent` Operation?

Do not conflate **creating a new document** with optimistic locking on an existing document:

- `@Version` solves **writing based on a previously read document version**.
- Creating a resource only when the key does not exist is an **insert-if-absent** requirement, which needs guaranteed creation semantics.
- Idempotency when a POST request is retried is a **request-logic** problem, not merely a document CAS issue.

How `save` behaves for a new entity depends on new-entity detection and the mapping API; do not treat `save` as sole proof for all uniqueness constraints under concurrency. When you must guarantee no overwrite occurs, use the appropriate insert API and handle document-already-exists errors.

## 6. Service: Handle Conflicts Instead of Swallowing Exceptions

A service updating a course title:

```java
import java.util.NoSuchElementException;
import org.springframework.dao.OptimisticLockingFailureException;

public final class CourseService {
    private final CourseRepository repository;

    public CourseService(CourseRepository repository) {
        this.repository = repository;
    }

    public CourseDocument rename(String authorizedDocumentId,
                                 String nextTitle) {
        CourseDocument loaded = repository.findById(
            authorizedDocumentId
        ).orElseThrow(() ->
            new NoSuchElementException("Course does not exist"));

        loaded.rename(nextTitle);

        try {
            return repository.save(loaded);
        } catch (OptimisticLockingFailureException conflict) {
            // Do not silently overwrite with the stale version.
            throw new IllegalStateException(
                "Course was modified concurrently; please reload before saving",
                conflict);
        }
    }
}
```

This example focuses strictly on versioning. In a real application:

1. Check tenant access and edit permissions before writing.
2. Validate input payload.
3. Distinguish CAS conflict errors from missing documents, expired TTLs, timeouts, or validation errors.
4. Have the API layer map conflicts to an appropriate status, typically `409 Conflict` when the resource was modified concurrently.
5. If a user edits based on a previously viewed snapshot, include a **version token from the client**; do not simply read the latest version in the service and write.

The last point is crucial: having each request call `findById` for the **latest** document and then `save` prevents a race between **two steps within that same request**, but **does not** stop a user submitting an old form from overwriting changes made **before** the request began.

## 7. Difference Between Two HTTP Update Patterns

### 7.1. Pattern A: The Server Reads the Current Version on Its Own

```text
GET /courses/java-101 -> user sees old title at 09:00
Someone else edits title at 09:10
PUT /courses/java-101 -> server reads latest version at 09:20
                      -> silently writes old form's title
```

If the controller does not receive any version information from the client, the server may read the current CAS at 09:20 and save successfully. Here **CAS technically works correctly**, yet fails to protect the intent "only edit the version I saw at 09:00".

### 7.2. Pattern B: The Client Sends the Version Token It Observed

A stronger design:

1. The GET API returns the body along with an **opaque version token**, such as an HTTP `ETag`.
2. The client retains that token until the user clicks Save.
3. PUT/PATCH sends the token via `If-Match` or an equivalent request field.
4. The server checks that the client-supplied token matches the version being used as the base.
5. The write still uses the read snapshot's CAS to guard against races occurring **after the check**.
6. If the token does not match, return a precondition error, typically `412 Precondition Failed`; if the precondition is omitted when required by the API, you can return `428 Precondition Required`.

```http
GET /api/courses/java-101

HTTP/1.1 200 OK
ETag: "opaque-cas-token"
Content-Type: application/json

{"courseId":"java-101","title":"Java Fundamentals"}
```

```http
PUT /api/courses/java-101
If-Match: "opaque-cas-token"
Content-Type: application/json

{"title":"Java Advanced"}
```

The string `"opaque-cas-token"` here is a **placeholder**, not a standard CAS encoding automatically provided by Spring Data or Couchbase. The application must define the token format and safe matching logic. Do not treat CAS as an auth key or secret; **authorization is still mandatory**.

### 7.3. Pseudocode Example: Compare Observed Version, Then Save with `@Version`

```java
public CourseDocument renameIfUnchanged(
        String authorizedDocumentId,
        long expectedCasFromIfMatch,
        String nextTitle) {

    CourseDocument loaded =
        courseRepository.findById(authorizedDocumentId).orElseThrow();

    Long currentCas = loaded.getVersion();

    if (currentCas == null ||
        currentCas.longValue() != expectedCasFromIfMatch) {
        // The HTTP layer can return 412 Precondition Failed.
        throw new IllegalStateException(
            "The version seen by the client is no longer current");
    }

    loaded.rename(nextTitle);

    // If another writer modifies between the if check and save, @Version/CAS
    // continues to block updates from the stale version.
    return courseRepository.save(loaded);
}
```

This example assumes the HTTP token has already been parsed, syntax-validated, and decoded into a 64-bit CAS per the application contract. Because CAS is a 64-bit bit-pattern, unsigned formatting may be needed over HTTP; never pass CAS through a JavaScript number where precision loss can occur and still trust it remains intact. An opaque string is a safer choice.

**Do not** immediately re-read the entity upon detecting a mismatch and silently use the new version to force-save the client's payload. Doing so defeats the very purpose of checking the version the user saw.

## 8. The Version Property Is Not a Client-Editable Field

A DTO may express only the intent to change data:

```java
public record RenameCourseRequest(String title) {
}
```

The version token can travel via the `If-Match` header or an explicit request field; do not expose the `CourseDocument` entity with `@Version` for clients to overwrite directly and bind straight into `save`.

Anti-patterns:

```java
// 1. Construct a new entity from the PUT body without CAS.
CourseDocument detached = new CourseDocument(
    incomingId, tenantId, courseCode, incomingTitle);
courseRepository.save(detached);

// 2. Attempt to manually increment the @Version field.
long guessedNext = oldVersion + 1L;

// 3. Fetch the latest version's CAS and ignore the token the client saw.
CourseDocument latest = courseRepository.findById(id).orElseThrow();
latest.rename(incomingTitle);
courseRepository.save(latest);
```

The flaw in snippet 1 is that the new entity **does not carry the version snapshot** from the earlier GET. Calling `save` may branch into create/replace logic or fail depending on mapping; do not use this as a conditional update. Snippet 2 is wrong because CAS is not an application-incremented sequence. Snippet 3 may be valid for a command designed as "apply immediately to the latest version", but is **wrong** if the API promises to protect against overwriting the version the client viewed.

For immutable entities, copying an entity must **preserve the observed version** if you intend to update from that snapshot. If a copy constructor or builder drops the version field, optimistic locking loses the basis needed to guard against stale writes.

## 9. `@Version` Differs from Business State Enforcement

CAS answers only one question:

> Has the document I based my edit on **been modified** since it was read?

CAS does **not** answer questions such as:

- Is an order allowed to transition from `CANCELLED` to `PAID`?
- Would inventory stock become negative after subtraction?
- Is event `completedLesson=7` older than event `completedLesson=8`?
- Has this same payment webhook already been processed earlier?
- Did both the Order and Inventory documents succeed together?

Therefore, a safe update flow typically follows:

```text
Read entity + @Version/CAS
     |
Check permissions and business rules on the read snapshot
     |
Compute intentional changes
     |
Save with CAS
     |-- Success: business rules valid at the checked version
     |-- Conflict: re-read and re-evaluate rules or return error
```

If you want to advance `completedLessons` from 7 to 8, do not retry by loading the latest version and **hard-writing 8** when the latest version may already be 9. You might apply `max(current, incoming)` if that matches the business rule; for balances, reward points, or inventory, enforce separate invariants and idempotency checks.

## 10. Handling the Right Type of Optimistic Locking Error

When a repository operation on an entity with `@Version` hits a conflict, Spring Data can raise an exception in the **`OptimisticLockingFailureException`** family. When using the Couchbase Java SDK directly with CAS, the canonical error is **`CasMismatchException`**.

Errors commonly confused with each other:

| Situation | Interpretation | Handling |
| --- | --- | --- |
| Current CAS differs from entity's read token | Optimistic locking conflict | Re-read/merge or return 409/412 |
| Document missing at update time | May have been deleted, TTL-expired, or wrong key/collection | Distinguish 404 from races or TTL policy |
| Insert encounters existing key | Creation contention | Verify identity; do not blindly overwrite |
| SDK timeout after write command | **Unknown** whether server committed | Read/reconcile state; avoid blind writes |
| Invalid payload | Validation error | Do not retry as a CAS conflict |
| Wrong tenant or missing permission | Authorization error | Never auto-escalate privileges |
| Document in another collection despite same ID | Repository/template misconfiguration | Check bucket/scope/collection |
| Transaction abort | May stem from conflict or transaction rules | Handle per transaction API; do not reuse stale entity |

**Do not catch every exception and simply call `save(staleEntity)` again.** When CAS mismatches, the same object holding the old token will keep failing. If a network error occurred after commit, retrying unconditionally can overwrite newer updates.

When asking the client to resolve a conflict, return a clear error code and minimal information — never leak another tenant's body data.

## 11. When to Retry vs. When to Report a Conflict

Retry strategy depends on **business intent**.

### 11.1. Updates That Can Be Safely Recomputed

For example, "set display title to X" may be safely reapplied onto a newer version if no conflicting governance rule applies. A sensible retry loop:

1. Load the latest entity along with its CAS.
2. Check permissions and business preconditions.
3. Compute the update on the new entity.
4. Call `save`.
5. On an optimistic conflict, retry **at most** a small number of times with backoff if the use case permits.
6. After the retry threshold, return an error for the caller to decide.

```java
import org.springframework.dao.OptimisticLockingFailureException;

public CourseDocument renameWithBoundedRetry(String authorizedDocumentId,
                                             String nextTitle) {
    final int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        CourseDocument latest =
            courseRepository.findById(authorizedDocumentId).orElseThrow();

        // Must check business invariants on the newly read version.
        latest.rename(nextTitle);

        try {
            return courseRepository.save(latest);
        } catch (OptimisticLockingFailureException conflict) {
            if (attempt == maxAttempts) {
                throw conflict;
            }
            // Production: bounded backoff/jitter if contention is high.
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
```

**Do not use this retry function verbatim** for requests tied to an old ETag, money transfers, inventory deductions, or transformations where reapplying could override another writer's intent. For edit forms verifying the client's version, it is usually right to **return 412 instead of silently bypassing the conflict**.

### 11.2. Updates That Should Not Retry Automatically

Examples where you should consider reporting a conflict or requesting reconfirmation:

- Two administrators editing **the same price** with different proposals.
- A user editing a record whose legal terms just changed.
- A client submitting an old snapshot intending to overwrite the entire document.
- An inventory deduction bounded by available quantity; you must recheck the newer version and guard against duplicate deductions from HTTP retries.
- An external command such as sending email, charging payment, or emitting events; CAS alone does not stop duplicate external side effects.

## 12. Do `CouchbaseTemplate` and Direct SDK Calls Automatically Use `@Version`?

Spring Data Couchbase exposes several APIs: repositories, `CouchbaseTemplate`, entity mapping operations, and the Couchbase Java SDK. What matters is **whether the write path actually translates the version token into a CAS condition**.

### 12.1. Repository and Entity Operations

A repository operating on an entity with `@Version` is the standard way to leverage Spring Data's optimistic locking.

When using `CouchbaseTemplate` or the fluent API, if an operation goes through **supported entity mapping and optimistic locking**, it can leverage that metadata. However, do not assume **every** template method, query/update, or custom operation checks `@Version` automatically. Consult the API documentation for your exact version and verify with integration tests.

### 12.2. Direct Java SDK

The Couchbase SDK operates on keys and payloads; it does not scan Spring Data `@Version` annotations on Java classes. To protect a `replace`, pass CAS explicitly:

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class DirectCasUpdate {
    private final Collection collection;

    public DirectCasUpdate(Collection collection) {
        this.collection = collection;
    }

    public long changeTitle(String key, String nextTitle) {
        GetResult observed = collection.get(key);
        JsonObject body = observed.contentAsObject();
        body.put("displayTitle", nextTitle);

        try {
            MutationResult result = collection.replace(
                key,
                body,
                replaceOptions().cas(observed.cas()));
            return result.cas(); // New CAS.
        } catch (CasMismatchException mismatch) {
            throw new IllegalStateException(
                "Document changed before write", mismatch);
        }
    }
}
```

This standalone SDK example assumes the document is a JSON object. The direct SDK path **does not automatically apply Spring Data mapping**; if repositories also read/write the same document, ensure JSON structure, entity type metadata, expiry, and collection are handled compatibly.

### 12.3. SQL++ and Other Writers

A SQL++ `UPDATE` statement, an ETL job, KV SDK calls, or another service can modify a document and change its CAS. An entity loaded from a repository before that change still holds the old token and will detect a conflict when saved via the optimistic locking path.

However, the `@Version` condition is **not automatically injected** into arbitrary SQL++ `UPDATE` queries written by the application. Similarly, an unconditional `collection.upsert(key, body)` can overwrite data regardless of `@Version` on a Java entity elsewhere.

**Operational rule:** maintain an explicit inventory of all write paths targeting the same collection and each path's concurrency policy; when multiple write paths exist, optimistic locking is only effective if every critical path respects the data invariants.

## 13. Reactive Repositories: `@Version` Means the Same Thing

With `ReactiveCouchbaseRepository`, the reactive flow syntax changes, but the mapping concept remains identical: the loaded entity's version reflects CAS, and mapped saves can enforce that token.

```java
import java.util.NoSuchElementException;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveCourseRepository
        extends ReactiveCouchbaseRepository<CourseDocument, String> {
}

public final class ReactiveCourseService {
    private final ReactiveCourseRepository repository;

    public ReactiveCourseService(ReactiveCourseRepository repository) {
        this.repository = repository;
    }

    public Mono<CourseDocument> rename(String id, String nextTitle) {
        return repository.findById(id)
            .switchIfEmpty(Mono.error(
                new NoSuchElementException("Course does not exist")))
            .flatMap(course -> {
                course.rename(nextTitle);
                return repository.save(course);
            });
    }
}
```

In real APIs, validate tenant authorization before or inside the pipeline using the appropriate security context. When an optimistic conflict occurs, the publisher emits an error signal; the HTTP or orchestration layer must handle it intentionally.

### 13.1. Risks When Adding `retryWhen(...)`

Do not wrap a publisher containing side effects in an unconditional retry without understanding which parts re-run:

- Retrying only `repository.save(staleEntity)` keeps the old token and keeps failing.
- Retrying **the full read → check → write** chain fetches the new CAS, but you must verify the command can be safely reapplied.
- If the code generates new UUIDs, sends emails, or charges payments in a resubscribed chain, retrying can duplicate non-DB side effects.
- If the API enforces `If-Match` against the version the user saw, re-reading and "accepting the new CAS" **violates the requirement**.

Reactive programming does not automatically grant transactions or idempotency; it only changes the asynchronous programming model.

## 14. Immutable Entities, Constructor Binding, and Version Mapping

Some projects use immutable entities, Java records, or Kotlin data classes. The `@Version` property still stores CAS, though mapping may need suitable constructors or copy methods so the framework can attach the new token to the object.

Example immutable data flow:

```text
CourseSnapshot {
    id,
    version,
    tenantId,
    title
}

snapshot v0 + change -> snapshot v0' (preserving version v0)
save(snapshot v0')   -> saved snapshot carries CAS v1
```

Key considerations:

- Copying an entity to update its title **must not reset version** to `null`.
- Never alter the token to force an update past a conflict.
- After `save`, use the returned object (or reload) to obtain the new version.
- When using Lombok builders, Jackson, MapStruct, record constructors, or Kotlin `copy`, verify that `@Version` is preserved properly.
- Adopt immutable entities only after verifying that mapping and constructor binding work as expected in your Spring Data Couchbase version.

Separating **API DTOs** from **persistence entities** becomes even more important when entities carry CAS tokens; prevent clients from arbitrarily binding the `version` field directly.

## 15. When a Document Is Deleted, Expires via TTL, or Is Recreated with the Same ID

CAS does not guarantee a document exists forever.

Suppose:

```text
T0: repository.findById(K) -> entity e, version=c0
T1: document K expires via TTL or is deleted
T2: repository.save(e) -> depending on API, may report not-found/conflict
```

If another process recreates a document under the same key `K` after `T1`, that may be **a new business lifecycle**. Never treat an old CAS as perpetual update authority for a reused ID. Define policies for detecting deletion, recreation, and identity continuity.

Furthermore, updating the body with a KV command can affect expiry depending on the operation and options. Optimistic locking protects only the **version**; it does not automatically ensure **TTL** is preserved or extended as the business intends.

| Mechanism | Primary Guarantee | Does Not Guarantee |
| --- | --- | --- |
| `@Version` / CAS | Detects that the document version changed | Document never expires or gets deleted |
| `@Id` | Identifies a document within a collection | Key can never be recreated |
| TTL | Lifetime per policy | Request deduplication or keeping updates alive |
| CAS on `remove` | Deletes only the matching version if supported | Multi-document delete transaction |
| Insert-if-absent | Does not overwrite an ID present at insert time | Business uniqueness across multiple IDs |

**Do not use CAS as a timestamp or historical version number.** For audit trails and recovery, maintain a dedicated audit/event log or version history.

## 16. No Multi-Document Transactions Just Because `@Version` Is Used

Suppose we transfer reward points:

```text
wallet-A.balance -= 100
wallet-B.balance += 100
```

Both entities have `@Version`. That does **not** guarantee both `save` calls succeed together:

```text
save(wallet-A) -> succeeds, new CAS
save(wallet-B) -> conflict/timeout
=> cross-document state may be inconsistent
```

When multiple documents must change within a single atomic boundary, consider **Couchbase distributed transactions** via supported APIs or a stateful compensating/idempotent workflow.

Do not assume JPA's `@Transactional` automatically coordinates Couchbase operations either. When using Spring Data transaction integration, verify the transaction manager, participating scope, and exact library version.

CAS is also distinct from **durability**: it verifies whether the version is still valid to write, not how many replicas have acknowledged the write or the protection level against node failure. Configure durability separately per your SLA.

## 17. Common `@Version` Implementation Mistakes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Stale entity still overwrites data | Missing `@Version` or write path bypasses mapping | Inspect entity and all writers |
| `version` is always `null` on returned DTO | DTO drops field or entity was newly constructed | Separate snapshot entity from DTO; expose explicit version tokens |
| `save` on request-constructed entity behaves unexpectedly | Lost CAS due to mapping or new-entity detection | Load real entity, preserve version, or use proper conditional API |
| Frequent conflicts | Hot document, many writers using stale CAS | Reduce contention, revisit data model, use bounded retries |
| Stale client still overwrites others | Server reads latest before PUT without comparing client version | Use `ETag`/`If-Match` or optimistic token from viewed snapshot |
| SQL++ `UPDATE` "ignores `@Version`" | Annotation belongs to Spring Data mapping | Design explicit concurrency conditions for queries; check CAS |
| SDK `upsert` overwrites repository changes | Unconditional write | Use `replace` with CAS or unify the update path |
| Repeated version failures in retry loop | Reusing stale entity/old CAS | Re-read and re-evaluate business intent |
| CAS from another document used on current key | Mixed snapshots/keys | Never share tokens across documents |
| Update fails with not-found after TTL | Document expired | Distinguish expiry from conflict |
| Added `@Version` but test fails to reproduce conflict | Reads did not share same version or ran sequentially | Read both A and B before writing A |
| Transaction performs external updates | Misunderstood transaction scope | Design outbox/downstream idempotency |
| Changed entity ID and called `save` | Confused `@Version` with renaming | Use an ID migration workflow instead of mutating the ID field |

### 17.1. When Do You Need Stronger Coordination?

If a document is contended by hundreds of writers per second, adding `@Version` may simply cause more requests to fail. Analyze the workload:

- Can a **hot document be split** into multiple aggregates?
- Can the operation use an **atomic counter** or suitable SDK mutation?
- Can events be **batched** or serialized per document ID?
- Is a transaction or external coordinator required?
- Can the requirement shift from "write full snapshot" to "append events/patches" while preserving invariants?

The goal is not forcing every update to succeed via retries, but **keeping data accurate with acceptable performance**.

## 18. Integration Testing: Proving CAS Mapping Works

For optimistic locking, unit tests alone cannot confirm Couchbase CAS is mapped end to end. Write at least one integration test that genuinely performs two reads of the same version followed by two writes.

### 18.1. JUnit 5 Example with Repository

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class CourseVersionIntegrationTest {

    private final CourseRepository courseRepository;

    CourseVersionIntegrationTest(CourseRepository courseRepository) {
        this.courseRepository = courseRepository;
    }

    @Test
    void staleEntityMustNotOverwriteNewerUpdate() {
        String id = "course::acme::test-cas-001";

        // Arrange in an isolated test environment, ensuring the ID does not yet exist.
        CourseDocument initial = courseRepository.save(
            new CourseDocument(id, "acme", "test-cas-001", "V0"));

        assertNotNull(initial.getVersion());

        CourseDocument a = courseRepository.findById(id).orElseThrow();
        CourseDocument b = courseRepository.findById(id).orElseThrow();

        assertEquals(a.getVersion(), b.getVersion());

        a.rename("Version A");
        CourseDocument savedA = courseRepository.save(a);

        assertNotNull(savedA.getVersion());

        b.rename("Version B");
        assertThrows(
            OptimisticLockingFailureException.class,
            () -> courseRepository.save(b));

        CourseDocument finalState =
            courseRepository.findById(id).orElseThrow();

        assertEquals("Version A", finalState.getDisplayTitle());
    }
}
```

This is an **illustrative skeleton**, not a standalone runnable test class: real fixtures need Spring test configuration, repository injection, clean data setup, and cleanup. Exact exception classes and mapping behavior may vary by Spring Data version; use the appropriate exception class when running tests.

### 18.2. Testing with the Direct SDK

An independent test should:

1. Call `collection.get(key)` twice, observing the same CAS `c0` on both.
2. Call `replace(key, bodyA, cas=c0)` and confirm success.
3. Assert `replace(key, bodyB, cas=c0)` throws `CasMismatchException`.
4. Read the final document and confirm A's change was preserved.
5. Verify the new CAS differs from the old token — **do not** assert it equals `c0 + 1`.

Combining SDK tests with repository tests catches cases where a write path skips CAS or a mapper drops the version.

### 18.3. Recommended Test Matrix

| Test Case | Expectation |
| --- | --- |
| New entity before save | Version has not yet been assigned by Couchbase |
| Successful save of new entity | Version/CAS populated by mapping |
| Two reads of same key before write | Hold identical version tokens |
| Save A then save stale B | B is rejected; A is preserved |
| B re-reads and merges per business rules | Write succeeds with new CAS |
| SDK `replace` with stale CAS | Receives CAS mismatch |
| SDK `upsert` without CAS | Test demonstrates it can break the optimistic locking contract |
| Stale DTO/ETag sent on PUT | Rejected with 412/409 per contract |
| Current DTO/ETag sent on PUT | Succeeds if no concurrent race occurs |
| Document deleted between read and write | Intentional not-found/optimistic failure handling |
| Document expires via TTL | Entity is not recreated when API requires update-only |
| Multiple services/collections | Versions are not mixed across documents/collections |
| Reactive retry | No duplicated side effects; reads new CAS when appropriate |
| Two-document workflow | Uses transaction or consistency policy, not just two `@Version` fields |
| Many contending writers | Bounded retries and conflict metrics |

## 19. Case Study Exercise: Editing Tuition Fees

A training system stores `CourseDocument` with:

```text
ID:      course::acme::spring-couchbase
Title:   Advanced Spring Data Couchbase
Price:   990000
Version: CAS c0
```

Two administrators open the edit page at 09:00.

- A updates `title` and saves successfully at 09:05; the document now has CAS `c1`.
- B updates `price` on a form still showing the 09:00 data and sends PUT at 09:10.
- Another service updates course metadata using the SDK.

**Questions:**

1. If B's PUT **does not send a version token**, does having the service call `findById` for the latest document and then `save` protect the snapshot B viewed?
2. If B sends `If-Match` representing `c0`, how should the server respond when the document is currently at `c1`?
3. If A and B edited **two different fields**, should every case be auto-merged?
4. If the SDK service uses an unconditional `upsert`, does it automatically enforce the Java entity's `@Version`?
5. If a Course has another tuition fee document that must update simultaneously, does the Course's CAS ensure both succeed together?
6. If the Course expires via TTL before B saves, how does not-found differ from a CAS mismatch?

**Solution hints:** omitting the snapshot version from B fails to protect what B viewed at 09:00. If `If-Match=c0` while the current document is `c1`, reject with a precondition error (e.g., HTTP 412) instead of silently using `c1` to save stale payload data. A merge UI can be offered if business rules permit, but conflicts must be evaluated and A's change preserved. SDK `upsert` does not read Spring Data annotations. When updating multiple documents, consider an appropriate transaction or workflow. TTL expiration can make the document disappear, requiring explicit not-found handling.

## 20. Production Checklist for Using `@Version`

1. Did you import the right `org.springframework.data.annotation.Version`?
2. Does the entity have a stable `@Id` and an appropriate version property, such as `Long`?
3. Do you avoid manually incrementing CAS or treating it as a sequence/timestamp?
4. Does the controller prevent clients from arbitrarily binding the version onto persistence entities?
5. For form-based edit APIs, do you include the version token the client saw, such as `ETag`/`If-Match`?
6. Do you compare the client's token against the current version **before** mutating the body, while also relying on CAS at write time?
7. Do updated entity instances preserve the CAS read from Couchbase, with builders/copy methods never clearing the version?
8. After `save`, do you use the returned entity or reload to get the new CAS?
9. Are optimistic locking errors distinguished from not-found, TTL, timeout, duplicate insert, and permission errors?
10. Do retries re-read, recheck business rules, cap attempts, and avoid repeating side effects?
11. Are any writers using SDK `upsert` or SQL++ `UPDATE` bypassing optimistic locking accounted for?
12. Do repositories, `CouchbaseTemplate`, and the Reactive API share consistent bucket/scope/collection configuration?
13. For counters/inventory, have you considered atomic operations and contention instead of unbounded retries?
14. For multiple documents, do you use transactions or another consistency workflow?
15. For events/payments/emails, do you have separate idempotency/outbox/reconciliation?
16. Are TTL/expiry policies and deleted/recreated-same-ID cases handled?
17. Are metrics tracked for CAS conflicts, retry counts, and write latency on hot documents?
18. Are there integration tests for two stale reads, direct SDK CAS, and stale ETags?
19. Are tenant isolation and write permissions enforced independently of ID or CAS tokens?
20. Have you verified actual behavior against your exact Spring Data Couchbase and Couchbase Java SDK versions?

## References

- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS via `GetResult.cas()`, `replace`, `remove`, and write options.
- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): entity mapping, optimistic locking, repositories, and templates.
- [Spring Data Commons — Optimistic Locking](https://docs.spring.io/spring-data/commons/reference/): `@Version` model and persistence contracts.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction boundaries across multiple documents.

## Conclusion

In Spring Data Couchbase, **`@Version` is the bridge between an entity property and a Couchbase document's CAS**. When an entity is read, it carries the version token; when updated through a mapping path with optimistic locking, that token enables the server to detect stale snapshots and reject overwrites. Distinguish creation from update lifecycles, preserve versions when copying entities, handle optimistic locking errors explicitly, and pass a token representing **the version the client actually viewed** when an API promises to prevent lost updates from UI edits. While `@Version` is highly effective, it protects only **a single document's version**; creation idempotency, multi-document transactions, TTL, durability, tenant permissions, and external side effects still require dedicated design.
