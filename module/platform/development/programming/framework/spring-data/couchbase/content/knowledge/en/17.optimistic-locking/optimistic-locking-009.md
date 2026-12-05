# Concurrent Updates Across Repository, Template, and Direct SDK Code in Spring Data Couchbase

## 1. The Problem: Three Write Paths Touching the Same Document

A Spring Data Couchbase application often has multiple data-access paths. REST services call `CouchbaseRepository`; an internal job uses `CouchbaseTemplate`; meanwhile, a high-throughput worker calls the Couchbase Java SDK directly. When all of them update the same document, they contend over the same document version.

Consider a course capacity document:

```text
Bucket:      learning
Scope:       training
Collection:  capacity
Document ID: capacity::acme::java-101
```

Initial content:

```json
{
  "tenantId": "acme",
  "courseCode": "java-101",
  "title": "Java Fundamentals",
  "status": "OPEN",
  "remainingSeats": 2,
  "updatedBy": "system"
}
```

Three concurrent tasks:

- **A — Repository:** deducts one seat when a learner enrolls.
- **B — Template:** closes registration for the course.
- **C — SDK:** updates the course title.

If each worker reads an older version, modifies one property, and writes **the full JSON**, a later writer can revert fields modified earlier by another worker. That is a **lost update**.

Key takeaway:

> CAS is a shared version token managed by Couchbase. Spring Data uses `@Version` to map CAS onto entities, yet **SDK code does not automatically read that annotation**. Every write path must explicitly choose whether to enforce a CAS condition.

A Repository with `@Version` cannot prevent an SDK writer using unconditional `upsert` from overwriting later. Conversely, the Repository can still detect that data was modified by the SDK when it attempts to save a stale entity.

### After This Lesson, You Will Be Able To

1. Describe how Repository, Template, SDK, and SQL++ interact on shared documents.
2. Enforce CAS on a single document across Spring Data and the Couchbase Java SDK.
3. Distinguish CAS-checked `replace`, unguarded `replace`, and `upsert`.
4. Avoid stripping fields and metadata when the SDK replaces full JSON bodies.
5. Verify matching bucket/scope/collection, entity mapping, TTL, and error types.
6. Design retries, reactive flows, transactions, idempotency, and integration tests for mixed writers.

## 2. First Confirm You Are Targeting the Exact Same Physical Document

The same ID string across two collections does not refer to the same document. Identity spans:

```text
cluster + bucket + scope + collection + document ID
```

SDK example opening a collection:

```java
import com.couchbase.client.java.Bucket;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.Scope;

public final class CapacityCollectionProvider {
    private final Cluster cluster;

    public CapacityCollectionProvider(Cluster cluster) {
        this.cluster = cluster;
    }

    public Collection get() {
        Bucket bucket = cluster.bucket("learning");
        Scope scope = bucket.scope("training");
        return scope.collection("capacity");
    }
}
```

Repositories may rely on defaults or collection annotations/configuration; Templates also select keyspaces per API and configuration. Always verify:

| Reader/Writer | Keyspace | Same Document `K`? |
| --- | --- | --- |
| Repository | `learning.training.capacity` | Yes if `ID=K` |
| Template | `learning.training.capacity` | Yes if `ID=K` |
| SDK | `learning.training.capacity` | Yes if `ID=K` |
| SDK | `learning.training.audit` | No, different collection |
| SDK | `learning._default._default` | No, different scope/collection |
| SQL++ | Pointing to wrong bucket | No, even with identical ID |

Keyspace names in examples come from static configuration, never raw client input. Tenant isolation must also be verified independently of the ID.

### 2.1. CAS Is Not a Global Lock

Couchbase manages CAS per **document version inside the target collection**. A CAS token is not a cluster-wide transaction ID or interchangeable between two keys.

Never use document A's CAS to update B, increment CAS manually, or derive timestamps or mutation counts from CAS values.

## 3. Core Mechanics of CAS and `@Version`

On `GET`:

```text
GET K -> JSON body version v0 + CAS c0
```

A conditional mutation:

```text
REPLACE K, new body, CAS=c0
     ├─ server still holds c0 -> success, assigns CAS c1
     └─ server changed CAS  -> rejected, newer version not overwritten
```

In a Spring Data entity:

```java
import org.springframework.data.annotation.Version;

@Version
private Long version;
```

The framework reads CAS metadata and maps it into `version` on supported paths. When saving a versioned entity, optimistic locking uses that token as the write condition.

In the direct SDK:

```java
GetResult observed = collection.get(key);
long observedCas = observed.cas();
```

The SDK has the token only because your code extracts it. To enforce it, pass CAS into mutation options such as `replaceOptions().cas(observedCas)`.

| Write Path | Where Does CAS Come From? | Guards Against Stale Writes Automatically? |
| --- | --- | --- |
| Repository `save` on `@Version` entity | Metadata mapped into entity | Yes along supported mapping paths |
| Template entity `save` with `@Version` | Entity metadata if mapping applies | Must verify exact overload/version |
| SDK `replace` with `cas(...)` | `GetResult.cas()` | Yes for that document |
| SDK `replace` without CAS | No CAS sent | No |
| SDK `upsert` | No CAS sent | No |
| Hand-written SQL++ `UPDATE` | Query predicates | Does not inherit Java `@Version` |

**One CAS-enforcing writer only guards its own mutation.** It does not force other writers to follow the same rule.

## 4. Versioned Spring Data Entity

Complete entity example for all update flows:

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
    private Instant updatedAt;

    protected CourseCapacityDocument() {
        // For the mapping mechanism.
    }

    public CourseCapacityDocument(
            String id, String tenantId, String courseCode,
            String title, int initialSeats) {
        if (initialSeats < 0) {
            throw new IllegalArgumentException("initialSeats must be >= 0");
        }

        this.id = id;
        this.tenantId = tenantId;
        this.courseCode = courseCode;
        this.title = title;
        this.status = "OPEN";
        this.remainingSeats = initialSeats;
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getTenantId() { return tenantId; }
    public String getCourseCode() { return courseCode; }
    public String getTitle() { return title; }
    public String getStatus() { return status; }
    public int getRemainingSeats() { return remainingSeats; }

    public void rename(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = title;
        this.updatedAt = Instant.now();
    }

    public void closeRegistration() {
        this.status = "CLOSED";
        this.updatedAt = Instant.now();
    }

    public void reserve(int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }
        if (!"OPEN".equals(status)) {
            throw new IllegalStateException("Registration is closed");
        }
        if (remainingSeats < units) {
            throw new IllegalStateException("Not enough seats");
        }

        remainingSeats -= units;
        updatedAt = Instant.now();
    }
}
```

`@Id` and `@Version` are imported from Spring Data Commons; `@Document` comes from Spring Data Couchbase. Do not use `@jakarta.persistence.Version` when mapping Couchbase CAS.

Domain methods enforce business preconditions; CAS protects **the version on which those preconditions were checked**. Both complement each other.

### 4.1. CAS Lives in Metadata, Not in a Body Field

Do not add a JSON field:

```json
{"version": 12}
```

and expect SDK `upsert` to check that version. Couchbase stores CAS in document metadata. Spring Data maps that metadata into the entity, which differs from a business field in JSON.

### 4.2. New Entities with Empty Versions

Under Spring Data Couchbase's versioned save contract, `null` or `0` selects the `insert` branch, whereas an existing version token takes `replace`. Thus, a newly instantiated entity built from an HTTP body carrying the right ID yet missing CAS **is not** a safe snapshot for updating.

Never "resolve" a conflict by setting `version` to `null` and resaving.

## 5. Repository: Read–Modify–Write with `@Version`

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseCapacityRepository
        extends CouchbaseRepository<CourseCapacityDocument, String> {
}
```

Sample service method:

```java
public CourseCapacityDocument reserveOnce(
        String authorizedId, int units) {
    CourseCapacityDocument current =
        repository.findById(authorizedId).orElseThrow();

    current.reserve(units);
    return repository.save(current);
}
```

This assumes `repository` is injected, the caller is authorized for the tenant, and mapping targets the right collection. During a versioned save, if the document changed since `GET`, Spring Data can throw `org.springframework.dao.OptimisticLockingFailureException`.

### 5.1. Do Not Reconstruct Persistence Entities from DTOs

```java
// Anti-pattern: this is a new object carrying no saved CAS.
CourseCapacityDocument detached = new CourseCapacityDocument(
    id, "acme", "java-101", "Java Advanced", 2);

repository.save(detached);
```

Even though `id` matches an existing document, `version` is `null`. Never treat saving a detached entity as updating from an observed version.

### 5.2. Use the Returned Entity After `save`

```java
CourseCapacityDocument before =
    repository.findById(id).orElseThrow();

before.rename("Java Basics");

CourseCapacityDocument saved = repository.save(before);
Long currentVersion = saved.getVersion();
```

Do not assume immutable entities are mutated in place; use the returned entity or re-`GET` to obtain the fresh token.

## 6. Template: Shared Mapping, Yet You Must Verify the Operation Path

`CouchbaseTemplate` and `CouchbaseOperations` support entity-mapped operations. Example:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public final class TemplateCourseWriter {
    private final CouchbaseTemplate template;

    public TemplateCourseWriter(CouchbaseTemplate template) {
        this.template = template;
    }

    public CourseCapacityDocument closeLoaded(
            CourseCapacityDocument loaded) {
        if (loaded.getVersion() == null) {
            throw new IllegalArgumentException(
                "Saved entity must carry a CAS token");
        }

        loaded.closeRegistration();
        return template.save(loaded);
    }
}
```

When Template goes through an optimistic-locking-enabled entity save, `@Version` metadata guards the read snapshot. **However, Template exposes many overloads and fluent chains**; never assume every one of them checks CAS.

A custom query/update, partial mutation, or Template `upsert` path can have different semantics from entity `save`. Check the Javadoc for your exact overload and dependency version, and prove it with integration tests.

### 6.1. Can Repository `GET` + Template `SAVE` Work Together?

```java
CourseCapacityDocument loaded =
    repository.findById(id).orElseThrow();

loaded.closeRegistration();

CourseCapacityDocument saved = template.save(loaded);
```

Conceptually, both APIs can share the same entity and CAS if configured with the same mapping and collection. Verify this explicitly:

1. Repository loads the right ID and CAS.
2. Another SDK writer modifies the document and produces a new CAS.
3. Template saves the stale entity.
4. Confirm the newer update is not overwritten.
5. Inspect the actual exception and final body.

If the test fails, inspect the overload, converter, version type, template configuration, scope/collection, and entity materialization.

### 6.2. Do Not Assume Every Template Operation Matches `save`

| Template Path | Questions to Ask |
| --- | --- |
| `save(entity)` | Does it enforce `@Version` and pick the right `insert`/`replace` branch? |
| Fluent insert/upsert/replace | Does it accept CAS? How does it handle existence conditions? |
| Query update | Does the query carry a version predicate? |
| Sub-document operation | How are paths and CAS protected? |
| Batch write | Partial failure or atomic transaction? |
| Remove/delete | Deletes by ID or exact observed version? |

A method name never substitutes for a verified contract.

## 7. SDK: Passing CAS Directly into `replace`

The Couchbase Java SDK has no awareness of Spring Data annotations. SDK code needing optimistic locking must pass CAS explicitly:

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class SdkCourseWriter {
    private final Collection collection;

    public SdkCourseWriter(Collection collection) {
        this.collection = collection;
    }

    public long renameOnce(String key, String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }

        GetResult observed = collection.get(key);
        JsonObject body = observed.contentAsObject();
        body.put("title", title);

        try {
            MutationResult result = collection.replace(
                key, body,
                replaceOptions().cas(observed.cas()));

            return result.cas();
        } catch (CasMismatchException conflict) {
            throw new IllegalStateException(
                "Course changed during update",
                conflict);
        }
    }
}
```

Here `GetResult.cas()` and the body come from **the same version**. If a Repository or Template writer updates between `GET` and `replace`, CAS mismatches and the SDK refuses to overwrite.

### 7.1. Unconditional `upsert` Is a Different Contract

```java
GetResult stale = collection.get(key);
JsonObject body = stale.contentAsObject();

// Another worker may write here.
body.put("title", "Java Advanced");

// Not passing observed CAS:
collection.upsert(key, body);
```

This command overwrites whatever is currently stored, ignoring the stale snapshot. It does not enforce Spring Data's `@Version`.

Similarly:

```java
collection.replace(key, body);
```

replaces an existing document **without checking CAS**. The condition "document exists" differs from "version has not changed".

### 7.2. Mistake: Old Body with New CAS

```java
GetResult first = collection.get(key);
JsonObject bodyOld = first.contentAsObject();

// Meanwhile another writer updates the document.
GetResult latest = collection.get(key);

// Wrong: new CAS does not make old body current.
collection.replace(
    key, bodyOld,
    replaceOptions().cas(latest.cas()));
```

Even though the new CAS is valid, it guards **a body never validated against the newer version**. When the server accepts it, the other writer's changes are lost.

**Rule:** the read body, business validation, and mutation CAS must all come from the exact same snapshot.

## 8. Three Critical Interleavings Across Writers

### 8.1. SDK `upsert` First, Repository `save` Second

```mermaid
sequenceDiagram
    participant R as Repository
    participant S as SDK
    participant C as Couchbase
    R->>C: GET K
    C-->>R: body v0, CAS c0
    S->>C: UPSERT K (title=V1, no CAS)
    C-->>S: Success, CAS c1
    R->>C: SAVE body from v0, @Version c0
    C-->>R: CAS mismatch
    Note over R,C: Repository detects stale snapshot
```

The Repository is rejected and the SDK's update is preserved. Yet this **does not prove the SDK is protected** — only that the Repository used CAS.

### 8.2. Repository `save` First, Unguarded SDK `replace` Second

```mermaid
sequenceDiagram
    participant R as Repository
    participant S as SDK
    participant C as Couchbase
    S->>C: GET K
    C-->>S: title=V0, seats=2, CAS c0
    R->>C: GET K
    C-->>R: title=V0, seats=2, CAS c0
    R->>C: SAVE seats=1, CAS c0
    C-->>R: Success, CAS c1
    S->>C: REPLACE title=V1, seats=2, no CAS
    C-->>S: Success, CAS c2
    Note over R,C: seats reverts to 2, losing Repository's update
```

**This is the most dangerous scenario:** the Repository behaved properly, yet the SDK writer still caused a lost update because it omitted CAS.

Had the SDK passed `CAS c0`, the final mutation would have failed after the Repository produced `c1`. The SDK would then re-read and recompute per business intent.

### 8.3. Repository Reads, SDK Intervenes, Template Writes

```text
T0  Repository findById(K)        -> entity version=c0
T1  SDK replace(K, cas=c0)       -> succeeds, CAS=c1
T2  Template save(entity c0)     -> must be rejected if operation uses CAS
```

This is the minimal test proving Template and Repository share the same optimistic locking contract. If Template overwrites the SDK's newer version, investigate the operation path and configuration.

## 9. Writing Whole-Document JSON Can Drop Fields and Metadata

A Spring Data entity often has many fields and may include entity-type metadata in the JSON body depending on mapping. If the SDK constructs a brand-new JSON object:

```java
JsonObject replacement = JsonObject.create()
    .put("title", "Java Basics")
    .put("remainingSeats", 1);

collection.replace(key, replacement);
```

fields like `tenantId`, `courseCode`, `status`, `updatedAt`, or the type discriminator can vanish. **Even with a valid CAS**, an incomplete payload still corrupts data.

### 9.1. Have the SDK Read the Real Body and Modify Only Needed Fields

```java
GetResult observed = collection.get(key);
JsonObject fullBody = observed.contentAsObject();

fullBody.put("title", "Java Advanced");

collection.replace(
    key, fullBody,
    replaceOptions().cas(observed.cas()));
```

This preserves existing fields far better than building a new JSON object from scratch. Still verify permissions, domain invariants, expiry, and which fields the SDK is permitted to touch.

### 9.2. Query Projections Carry the Same Risk

If a custom SQL++/Repository query selects only a few fields, that result is not a complete snapshot for a whole-document `save`. Keeping CAS alone **does not guarantee the body is complete**.

For Spring Data entity queries, use a mapping-supported selection such as `#{#n1ql.selectEntity}` per your version and test `@Id`/`@Version`. When a query only finds candidates, a cleaner flow is query IDs → KV `GET` fresh body/CAS → revalidate → mutate.

## 10. Business Rules Must Be Enforced Uniformly

CAS answers **is the read version still current at write time?**. It does not know that dropping seats below zero or reopening a closed class is illegal.

For example, Repository uses `current.reserve(1)` checking:

```java
if (!"OPEN".equals(status)) {
    throw new IllegalStateException("Registration is closed");
}
if (remainingSeats < units) {
    throw new IllegalStateException("Not enough seats");
}
```

An SDK writer cannot skip those two checks simply because it passes CAS properly. If the SDK decrements the numeric field without checking `status`, it executes an invalid business mutation on a completely valid snapshot.

| Rule | Repository | Template | SDK |
| --- | --- | --- | --- |
| Reserve only when `OPEN` | Domain method | Must run equivalent domain rule | Must run equivalent check |
| Non-negative seats | Inside entity | Depends on path | Inside KV handler |
| Tenant check | Service/security | Service/security | Service/security |
| CAS protection | `@Version` where mapping applies | Depends on operation | Explicit `cas(...)` |
| Duplicate request guard | Separate idempotency | Separate idempotency | Separate idempotency |

Writers should share application/domain policies or a testable contract rather than letting each service reinvent checks.

## 11. Classify Mutation Contracts Clearly

A mixed system should distinguish:

1. **Create-if-absent:** create only if the key does not exist; use appropriate `insert` and handle duplicates.
2. **Update-if-version-matches:** update the read snapshot; pass CAS on mutation.
3. **Apply-on-latest:** read fresh, revalidate, write with CAS; may retry full cycle if domain allows.
4. **Unconditional overwrite:** intentional last-write-wins; use only where overwrites are acceptable and audited.

Never use one generic `upsert` for every command. Never use a detached entity with a null version to masquerade as a conditional update.

### 11.1. Questions When Adding a New Writer

- Are the keyspace, key, and tenant right?
- Is this an `insert`, conditional `replace`, or intentional overwrite?
- Which snapshot is the caller relying on?
- Where is CAS read and enforced?
- Does the body preserve fields and metadata needed by other writers?
- Does the mutation alter TTL?
- How are conflicts, duplicates, not-found, and timeouts handled distinctly?
- Do retries preserve a logical operation ID?
- Are multiple documents or external side effects involved?

## 12. Shared Policy Summary

```mermaid
flowchart TD
    A["Receive command from any writer"] --> B{"Mutation type?"}
    B -->|Create new| C["INSERT if key does not exist"]
    B -->|Snapshot update| D["GET body + CAS of same version"]
    B -->|Intentional overwrite| E["Dedicated auth/audit policy"]
    D --> F["Verify tenant + domain invariants"]
    F --> G["Compute new body"]
    G --> H["Conditional replace/save with CAS"]
    H -->|Success| I["New CAS + result"]
    H -->|Conflict| J{"May reapply intent?"}
    J -->|Yes| K["Re-read, revalidate, bounded retry"]
    J -->|No| L["Return 409/412 per contract"]
    K --> D
```

In practice, each adapter expresses API calls differently. **Keep semantics consistent** across adapters even when their implementations differ.

## 13. Classifying Errors at Adapter Boundaries

An optimistic conflict appears under different exception classes depending on the API:

| Call Path | Typical Error | Common Meaning | Handling |
| --- | --- | --- | --- |
| Repository `save` versioned entity | `OptimisticLockingFailureException` or subtype | Entity read from stale version | Re-read/merge or return conflict |
| Template entity `save` with optimistic locking | Spring DAO exception per translation | Version no longer matches | Check exact exception and preserve newer data |
| SDK `replace` with CAS | `CasMismatchException` | Supplied CAS no longer matches | Re-evaluate on newer version or return conflict |
| SDK `insert` key collision | `DocumentExistsException` | Creation contention | Check identity/idempotency |
| SDK `replace` on missing key | `DocumentNotFoundException` | Deleted, TTL expired, or wrong keyspace | Not-found/expiry policy |
| SDK mutation timeout | Timeout possibly with unknown commit | Cannot assume uncommitted | Reconciliation |
| SQL++ query/update failure | Query-specific exception | May be syntax, index, auth, or timeout | Never treat all errors as CAS conflicts |
| Invalid business rule | Domain exception | Command disallowed in current state | Do not retry as optimistic conflict |

Spring import:

```java
import org.springframework.dao.OptimisticLockingFailureException;
```

SDK imports:

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.DocumentNotFoundException;
```

Never catch `Exception` and blindly retry or switch to `upsert`. Timeouts, permission denials, and domain errors must not be handled like stale CAS.

### 13.1. Normalizing Errors in the Application Layer

An application can define a shared domain error:

```java
public final class ConcurrentDocumentChange
        extends RuntimeException {
    public ConcurrentDocumentChange(String operation, Throwable cause) {
        super("Document changed during " + operation, cause);
    }
}
```

Individual adapters can translate `OptimisticLockingFailureException` or `CasMismatchException` into this error while keeping the root cause and never misclassifying `DocumentNotFoundException`.

### 13.2. Return `409` or `412`?

Depends on the caller's contract:

- **`409 Conflict`:** normal command rejected because state changed, or valid retries exhausted.
- **`412 Precondition Failed`:** client supplied a stale `If-Match` for a conditional update.
- **`428 Precondition Required`:** endpoint requires `If-Match` and client omitted it.
- **`404 Not Found`:** document no longer exists per API contract.
- **`403 Forbidden`** or appropriate masking policy: missing tenant permission.

Neither Spring Data nor the Couchbase SDK picks HTTP status codes; the controller/application translates errors according to request semantics.

## 14. Retries Must Repeat the Entire Read–Validate–Modify–Write Cycle

When Repository or SDK hits a CAS conflict, repeating **only the write with the old entity** fails to fix anything. Instead:

```text
fresh read (body + CAS)
  -> check permissions + domain invariants
  -> compute changes from fresh body
  -> write with newly read CAS
  -> conflict?
       |-- budget remains and command can reapply -> return to read
       |-- no -> return error / escalate
```

Blocking repository example (inside a service with a `repository` field):

```java
import org.springframework.dao.OptimisticLockingFailureException;

public CourseCapacityDocument reserveWithRetry(
        String authorizedId, int units) {

    final int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        CourseCapacityDocument current =
            repository.findById(authorizedId).orElseThrow();

        // Rules are rechecked on EVERY attempt.
        current.reserve(units);

        try {
            return repository.save(current);
        } catch (OptimisticLockingFailureException conflict) {
            if (attempt == maxAttempts) {
                throw conflict;
            }
            // Production: backoff/jitter and overall deadline.
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
```

The SDK counterpart must re-`GET` and recompute content with the fresh CAS. Never attach a new CAS onto an old body just to make a write pass.

### 14.1. Cases Where Auto-Retry Must Not Be Used

For example, two administrators editing the same price or title from an open form. If the server grabs the new CAS and writes the old form's payload, it overwrites changes the user never saw.

For **"edit only the version I viewed"** commands, reject and ask the caller to reconcile. For **"apply onto the latest state"** commands, retry when domain invariants allow.

### 14.2. Retry Budgets

A hot document can cause hundreds of workers to fight over CAS continuously:

- Cap total attempts (including the initial attempt).
- Enforce an overall deadline per SLA.
- Use backoff/jitter to avoid retry storms.
- Stop when business rules no longer hold.
- Track optimistic conflict rates and budget exhaustion.

Never turn conflicts into `while(true)` loops or infinite retries. Under heavy load, split aggregates, serialize by key, or use dedicated atomic operations where domain rules fit.

## 15. HTTP `ETag`/`If-Match`: Preserve the Version the Client Saw

Even when a Repository reads and saves with CAS within **a single HTTP request**, it can still overwrite a user's expectations if it ignores the version the client viewed earlier:

```text
09:00 Client GET Course -> version c0
09:05 SDK worker updates Course -> version c1
09:10 Client PUTs payload from c0
09:10 Server reads Course c1 then saves with c1 -> may succeed
```

That final save is safe against races **inside the 09:10 request**, yet violates **"do not overwrite edits made after the user opened the form"**.

The API should return a strong ETag on `GET`:

```http
GET /api/courses/java-101
HTTP/1.1 200 OK
ETag: "opaque-cas-token"
Content-Type: application/json

{"courseCode":"java-101","title":"Java Fundamentals"}
```

And require the client to send:

```http
PATCH /api/courses/java-101
If-Match: "opaque-cas-token"
Content-Type: application/json

{"title":"Java Advanced"}
```

The ETag here is a placeholder. Encode 64-bit CAS into an opaque string rather than a JSON number or JavaScript Number that can lose precision.

Workflow:

1. Authenticate and verify tenant authorization.
2. Validate the `If-Match` token.
3. Read the current entity with its CAS.
4. Compare current version against the client's viewed token.
5. On mismatch: return `412`; **never silently grab the new CAS to overwrite**.
6. On match: apply domain command and save with CAS.
7. If a writer intervenes between comparison and save, return the stale precondition error per contract too.

CAS/ETag is not an auth credential. Callers holding a token must still be authorized.

## 16. Reactive Repository and Reactive SDK

In the Reactive API, races still exist; the difference is that publishers express async execution and errors travel as error signals.

### 16.1. Reactive Repository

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

    public Mono<CourseCapacityDocument> reserveOnce(String id, int units) {
        return repository.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Document does not exist")))
            .flatMap(current -> {
                current.reserve(units);
                return repository.save(current);
            });
    }
}
```

When mapping and the operation support `@Version`, the save publisher emits an optimistic conflict signal on stale CAS.

### 16.2. Reactive KV SDK with CAS

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class ReactiveSdkRenameService {
    private final Collection collection;

    public ReactiveSdkRenameService(Collection collection) {
        this.collection = collection;
    }

    public Mono<Long> renameOnce(String id, String title) {
        return collection.reactive().get(id)
            .flatMap(observed -> {
                JsonObject body = observed.contentAsObject();
                body.put("title", title);

                return collection.reactive().replace(
                        id, body,
                        replaceOptions().cas(observed.cas()))
                    .map(result -> result.cas());
            });
    }
}
```

The reactive SDK path knows nothing about `@Version`; passing CAS in options remains your code's responsibility.

### 16.3. Retries Must Resubscribe the Full `GET–CHECK–SAVE` Sequence

Illustrative method inside `ReactiveCapacityService`:

```java
import java.time.Duration;
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<CourseCapacityDocument> reserveWithRetry(
        String id, int units) {

    return Mono.defer(() -> reserveOnce(id, units))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(25))
                .filter(OptimisticLockingFailureException.class::isInstance)
                .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure()));
}
```

Here, two extra retries allow up to three total subscriptions. Retrying the entire flow fetches a fresh snapshot. **Never** retry only `repository.save(staleEntity)`.

With the reactive SDK, filter `CasMismatchException` instead of Spring DAO exceptions, or normalize errors in adapters so orchestration shares one contract.

Never send emails, generate new business IDs, or charge payments inside a resubscribable publisher without idempotency.

## 17. SQL++ `UPDATE` and Indexes: A Fourth Writer That Does Not Inherit `@Version`

A batch job may write via SQL++:

```sql
UPDATE `learning`.`training`.`capacity` AS c
SET c.status = "CLOSED"
WHERE c.tenantId = $tenantId
  AND c.courseCode = $courseCode;
```

This is a **separate mutation path**. A `@Version` annotation on a Java class never injects CAS predicates into arbitrary SQL++ `UPDATE` statements.

If a query updates the document between a Repository `GET` and `SAVE`, the Repository's CAS becomes stale. Meanwhile, verify the SQL++ writer separately:

- Does it apply tight enough business predicates?
- How many documents does it affect?
- Does it need version-specific predicates or transactions?
- Is it idempotent if the request/job retries?
- Does it target the exact same keyspace as Repository/Template?

### 17.1. Query Consistency Is Not a Lock

SQL++ queries use indexes and scan consistency options. Even with a mode ensuring the query sees prior mutations, another writer can still alter the document **after the query returns**.

Never treat `SELECT` then `UPDATE` or `REQUEST_PLUS` as a replacement for CAS. When you know the ID and need single-document optimistic locking, KV `GET` + `replace(cas)` is usually clearer.

### 17.2. Projections Missing CAS or Fields

A custom query selecting a few properties works well for display DTOs, yet must not be treated as a full persistence entity for whole-document saves. When using repository `@Query` returning entities, ensure ID/CAS map via a convention like `#{#n1ql.selectEntity}` for your version, and confirm with integration tests.

Saving a partial body as a whole document wipes out fields **even when CAS matches**.

## 18. TTL, Expiry, and Durability When Mixing Write Paths

A document with a TTL can expire between `GET` and `SAVE`:

```text
T0 Repository GET K -> CAS c0
T1 K expires via TTL
T2 SDK/Template/Repository REPLACE K -> not found or appropriate error
```

Do not set `version=null` and call `save` to recreate it when the command is update-only. A document deleted and recreated under the same ID starts a new business lifecycle.

CAS protects only the **version**; it does not preserve expiry. Depending on the method and options, SDK replacements can alter or reset TTL; check **preserve expiry** options per API and version when needed, and test Spring Data's behavior separately.

Durability is also independent of CAS. A CAS match does not guarantee replication/durability levels or multi-document transactions.

## 19. Transactions: Multiple Documents Are Not Protected by One CAS

A registration may require:

```text
capacity::acme::java-101.remainingSeats -= 1
enrollment::acme::reg-101 = CREATED
outbox::acme::reg-101 = PENDING
```

If Repository saves `capacity` while SDK `insert` of `enrollment` fails, state becomes inconsistent. Even if every document has CAS, **two or three separate mutations are not automatically atomic**.

When simultaneous commit is needed, consider Couchbase distributed ACID transactions with supported APIs and collections. Never assume every SDK call joins a transaction just because it sits inside a `@Transactional` method.

When workflows cross external payment, email, or object storage systems, use stateful workflows/state machines, outboxes, compensation, and downstream idempotency. Single-document CAS cannot stop write skew or invariants spanning multiple documents.

## 20. Ambiguous-Commit Timeouts: Retries Can Cause Double Effects

Suppose an SDK writer deducts a seat with CAS and the server commits, yet the response is lost:

```text
T0 SDK GET K -> seats=2, CAS c0
T1 SDK REPLACE seats=1, CAS c0
T2 Server may commit, assigning CAS c1
T3 Response lost, SDK sees timeout
T4 SDK re-reads K and deducts 1 again -> may deduct twice
```

Unlike a confirmed CAS mismatch, **a timeout does not prove the mutation failed to commit**. Nor does hitting a CAS mismatch on retrying `c0` prove this writer succeeded, since another writer could have updated the document.

Maintain a durable logical operation identity, such as:

```text
reservationId = reg-2026-00091
capacityId    = capacity::acme::java-101
enrollmentId  = enrollment::acme::reg-2026-00091
```

Look up the outcome by reservation ID / idempotency record and reconcile before proceeding. Never generate a fresh UUID on every HTTP retry for the same intent.

**CAS solves stale document versions; idempotency solves duplicate requests; transactions solve multi-document commits.** None of the three replaces the other two.

## 21. Integration Tests: All Three Write Paths Must Prove One Shared Contract

Mocked unit tests verify Java logic, yet cannot prove Couchbase enforced CAS or Template mapped versions properly. Write real integration tests against a test cluster/collection matching production dependencies.

### 21.1. Test A — Repository Writes First; Stale SDK CAS Must Be Rejected

```java
import static org.junit.jupiter.api.Assertions.*;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import org.junit.jupiter.api.Test;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

class RepositoryAndSdkContractTest {
    // Real fixture must inject repository, SDK Collection, and handle cleanup.
    private CourseCapacityRepository repository;
    private Collection sdkCollection;

    @Test
    void sdkStaleCasCannotOverwriteRepository() {
        String key = "capacity::test::cross-a";

        repository.save(new CourseCapacityDocument(
            key, "test", "cross-a", "V0", 2));

        GetResult sdkObserved = sdkCollection.get(key);
        CourseCapacityDocument fromRepository =
            repository.findById(key).orElseThrow();

        fromRepository.reserve(1);
        repository.save(fromRepository);

        JsonObject oldBody = sdkObserved.contentAsObject();
        oldBody.put("title", "V1");

        assertThrows(CasMismatchException.class,
            () -> sdkCollection.replace(
                key, oldBody,
                replaceOptions().cas(sdkObserved.cas())));

        assertEquals(1,
            sdkCollection.get(key)
                .contentAsObject().getInt("remainingSeats"));
    }
}
```

This is an **integration test skeleton**, not standalone runnable: it needs Spring/Couchbase fixtures, cleanup, and isolated IDs. The core point: SDK reads old CAS, Repository writes first, SDK cannot overwrite the newer body.

### 21.2. Test B — SDK Writes First; Stale Repository Save Must Be Rejected

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

class SdkThenRepositoryContractTest {
    private CourseCapacityRepository repository;
    private com.couchbase.client.java.Collection sdkCollection;

    @Test
    void repositoryStaleVersionCannotOverwriteSdk() {
        String key = "capacity::test::cross-b";

        repository.save(new CourseCapacityDocument(
            key, "test", "cross-b", "V0", 2));

        CourseCapacityDocument stale =
            repository.findById(key).orElseThrow();

        var sdkRead = sdkCollection.get(key);
        var body = sdkRead.contentAsObject();
        body.put("title", "V1");

        sdkCollection.replace(key, body,
            replaceOptions().cas(sdkRead.cas()));

        stale.reserve(1);

        assertThrows(OptimisticLockingFailureException.class,
            () -> repository.save(stale));

        var current = sdkCollection.get(key).contentAsObject();
        assertEquals("V1", current.getString("title"));
        assertEquals(2, current.getInt("remainingSeats"));
    }
}
```

When Spring Data enforces CAS properly, the Repository hits an optimistic conflict and the SDK's body is preserved. The exception may be a specific subtype; verify against your actual dependency.

### 21.3. Test C — Repository Read, SDK Update, Template Stale Save

A third fixture should:

1. Create `K`.
2. Repository `GET` entity at version `c0`.
3. SDK `GET` and `replace` `K` with CAS `c0`, advancing to `c1`.
4. Template `save(entity c0)`.
5. Confirm that when the Template operation supports optimistic locking, the stale write is rejected.
6. Re-`GET` `K` and verify body `c1` remains intact.

Illustrative assertion:

```java
assertThrows(
    OptimisticLockingFailureException.class,
    () -> template.save(staleEntity));
```

Prepare both variables in the fixture. If the test fails to match expectations, **do not simply delete the assertion**; inspect the Template overload, version mapping, keyspace, converter, and exception translation.

### 21.4. Test D — Control Test Showing Unguarded SDK Overwrites

Strictly on a **test collection**, create a control test:

1. SDK `GET` `K` -> body `v0`.
2. Repository `GET` `K` -> entity `v0`.
3. Repository updates and saves `v1`.
4. SDK calls `replace(key, bodyV0)` without CAS.
5. `GET` `K` and observe fields reverted back to `v0`.

This proves an unguarded writer breaks the shared contract — **not** code to copy into production.

### 21.5. Regression Test Matrix

| Reader | Intervening Writer | Final Writer | What to Verify |
| --- | --- | --- | --- |
| Repository `c0` | SDK with CAS → `c1` | Repository `save` `c0` | Stale write blocked |
| SDK `c0` | Repository → `c1` | SDK `replace(cas c0)` | SDK CAS mismatch |
| Repository `c0` | SDK → `c1` | Template `save` entity `c0` | Template stale write blocked if operation supports it |
| Template entity `c0` | Repository → `c1` | Template `save` `c0` | No overwrite |
| SDK `c0` | Repository → `c1` | SDK `replace` without CAS | Control test showing lost update |
| Repository `c0` | SQL++ `UPDATE` | Repository `save` `c0` | Stale version blocked |
| DTO query projection | SDK update | DTO turned into entity | No whole-document save from DTO |
| SDK `c0` | TTL expired | SDK CAS `replace` | Not-found / expiry policy |
| Same ID, different collection | Writer in A | Reader in B | Not treated as the same document |
| Reactive Repository `c0` | SDK update `c1` | Reactive `save` `c0` | Error signal emitted |
| HTTP timeout after mutation | May have committed | Client retry | No duplicate business effect |
| Multiple documents | One step fails | Another step succeeds | Transaction/reconciliation verified |

**Never assert exceptions alone.** Always re-read the final document to confirm newer writer fields survived.

## 22. Observability and Operations

Monitor both write mechanics and business outcomes:

- `OptimisticLockingFailureException` counts per Repository/Template operation.
- `CasMismatchException` counts per SDK writer.
- Counts of writers using unguarded `upsert`/`replace` on sensitive collections.
- Read-to-write latency and hot document keys.
- Retry counts, retry exhaustion, backoff durations, and timeouts.
- Errors caused by missing version metadata in custom queries or entity mapping.
- Wrong collection/tenant accesses or dropped fields after SDK `replace`.
- TTL, expiry, not-found, and ambiguous-outcome counts.
- Idempotency hit rates and duplicate logical operations.
- Business invariants: non-negative seats, zero backward transitions, zero lost enrollments.

Example internal log:

```text
event=optimistic_conflict
writer=capacity-sdk
operation=capacity.rename
errorCode=CONCURRENT_DOCUMENT_CHANGE
collection=training.capacity
attempt=2
requestId=<correlation-id>
```

Never log raw bodies with PII/credentials; never treat numeric CAS values as mutation counts or timestamps.

If conflicts spike, check first whether an SDK writer is upserting without CAS, a batch job is replacing whole bodies from stale snapshots, or read–write windows are too long. Under high contention, shorten the window, throttle concurrency, split aggregates, or adopt domain-appropriate atomic operations.

## 23. Case Study Exercise: Repository, Template, and SDK Updating a Course Together

Initial document:

```text
ID:             capacity::acme::java-101
title:          Java Fundamentals
status:         OPEN
remainingSeats: 2
CAS:            c0
```

Three tasks:

- A: Repository holds entity `c0` and reserves one seat.
- B: Template holds entity `c0` and closes registration.
- C: SDK holds JSON body `c0` and updates the title.

**Questions:**

1. If A saves first, what must happen when B saves `c0` assuming Template supports CAS?
2. If C executes an unconditional `upsert` after A, how can `remainingSeats` go wrong?
3. If C switches to `replace(cas=c0)`, does it prevent overwriting A?
4. May C fetch `c1` from a fresh read and pair it with C's old JSON body `c0`?
5. If C constructs a brand-new JSON holding only `title`, what happens to `status` and Spring Data metadata?
6. Does the same document ID in a different collection share the same CAS?
7. If A's reservation request times out after committing, what can go wrong on retry?
8. If deducting capacity and creating an enrollment live in two documents, is single-document CAS enough?
9. If an HTTP PUT from a stale form sends `If-Match=c0`, may the server swap to `c1` to save?
10. Which integration tests lock down the contract across all three writers?

**Hints:** Template saving `c0` must not overwrite once CAS moved to `c1` if the operation supports optimistic locking. Unguarded SDK `upsert` can revert `remainingSeats` to `2`, wiping out A's update. SDK `replace` with `c0` is rejected. Pairing a stale body with a fresh CAS remains dangerous. Raw SDK `replace` must preserve fields and type metadata. Timeouts need idempotency, and capacity–enrollment workflows need transactions or consistent coordination.

## 24. Production Checklist

1. Have you inventoried every Repository, Template, SDK, SQL++, and reactive writer hitting the collection?
2. Do all writers target the exact same bucket/scope/collection/ID and tenant?
3. Does the entity use `@Version` from the right package without manual CAS increments?
4. Do Repository queries and loads preserve ID and CAS before `save`?
5. Has Template `save`/versioning been proven via integration tests?
6. Have you distinguished Template entity `save` from fluent `upsert`/`replace`/query operations?
7. Do SDK reads and replaces pass `replaceOptions().cas(observed.cas())`?
8. Have all unguarded SDK `upsert`/`replace` calls been eliminated outside intentional overwrites?
9. Do body and CAS come from the exact same validated snapshot?
10. Do SDK writers preserve fields and type metadata needed by Spring Data?
11. Are domain rules and authorization enforced uniformly across writers?
12. Are create-if-absent, update-if-version, and overwrite contracts clearly separated?
13. Are Spring optimistic failures and SDK CAS mismatches distinguished?
14. Are duplicates, not-found, TTL, permissions, business errors, and timeouts separated?
15. Do retries re-read the full cycle and recheck invariants?
16. Do retries enforce attempt budgets, deadlines, backoff, and jitter?
17. Do stale-form APIs enforce `If-Match` without overriding stale client versions?
18. Do logical operations carry a stable idempotency key across retries?
19. Are side effects prevented from repeating in reactive/transaction retries?
20. Are expiry and durability policies explicitly set per write path?
21. Do multi-document workflows use transactions or consistent coordination?
22. Do SQL++ `UPDATE` writers enforce concurrency predicates and affected-row checks?
23. Are there integration tests for `R→SDK`, `SDK→R`, and `R→Template` interleavings?
24. Are partial SDK JSONs, wrong collections, TTL, and ambiguous timeouts tested?
25. Are dashboards tracking conflicts, hot keys, retries, and business invariants?
26. Are mutation contracts documented so future writers do not break existing ones?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): entity mapping, repositories, templates, optimistic locking, and reactive support.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): entity operations and Template paths.
- [Spring Data Couchbase — Repository Queries](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository-queries.html): custom queries, mapping, and projections.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GetResult.cas()`, CAS `replace`, `upsert`, exceptions, and expiry.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): partial mutations and conditional options.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): cross-document atomicity.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `SELECT`/`UPDATE`, query predicates, and keyspaces.

## Conclusion

**CAS is Couchbase's shared version metadata; `@Version` is how Spring Data maps that token onto entities.** When Repository, `CouchbaseTemplate`, and the SDK update the same document, lost updates are prevented only when **every critical write path honors the same conditional update contract**. A Repository can detect when the SDK changed a version, yet an unguarded SDK writer running afterward can still overwrite the Repository. Standardize keyspaces, business invariants, paired body/CAS snapshots, final-mutation optimistic locking, error classification, and retry policies — and design idempotency, TTL, transactions, reactive flows, and metadata preservation per API path. **Integration tests covering concurrent interleavings across all three writers are your strongest real-world proof that the concurrency contract holds.**
