# Version-Controlled Deletion and Verifying API Semantics in Spring Data Couchbase

## 1. The Problem: A Delete Command Can Wipe Out a Version the Caller Never Saw

Suppose a training management system stores a course configuration under the document ID:

```text
course::acme::java-101
```

At the moment Administrator A opens the page, the content is:

```json
{
  "tenantId": "acme",
  "courseCode": "java-101",
  "title": "Java Fundamentals",
  "registrationOpen": false
}
```

While A is looking at the **Delete Course** button, Administrator B updates the document to add open-registration settings. A is still viewing the old version and clicks Delete. If the API takes only an ID and deletes whatever is currently at that key, the changes B just saved are deleted **without A ever knowing**.

```text
T0  A reads Course K: version=c0
T1  B edits Course K and saves: version=c1
T2  A clicks DELETE K based on c0
T3  Server deletes by key K, without comparing CAS
    -> version c1 just updated by B gets deleted
```

This is a **stale delete**: the caller requests deletion based on an outdated version, yet the system deletes the newer version. In the **Optimistic Locking** chapter, this is the symmetric counterpart to lost updates on `replace`.

This article explains **CAS-conditional deletion**, distinguishes `delete(entity)`, `deleteById(id)`, `CouchbaseTemplate`, the Java SDK, and SQL++, and shows how to **verify the actual deletion semantics of each API and library version** rather than inferring behavior solely from `@Version`.

> **Key message:** if the contract is "delete only the exact version the user saw", the CAS condition must be enforced at the **delete operation itself**. Checking the version beforehand and issuing an unconditional delete afterward is not enough.

## 2. Distinguishing ID, CAS, Delete Permission, and Business State

Four separate concerns are often conflated:

| Component | Question | What Does It Protect By Itself? |
| --- | --- | --- |
| **Document ID / `@Id`** | Which document should be deleted? | Identifies one key in a collection |
| **CAS / `@Version`** | Is the version the caller read still current? | Can block mutations based on stale snapshots |
| **Authorization** | Does the caller have permission to delete this tenant's resource? | Blocks unauthorized actions |
| **Business rule** | Is the resource eligible for deletion under domain rules? | Blocks deletion when enrollments/orders/dependencies exist |

For instance, `course::acme::java-101` remains the exact same **key** after B edits it, yet its CAS changed. Deleting by key alone does not distinguish which version A saw.

A safe deletion often must satisfy three conditions:

1. The caller is authenticated and authorized to delete resources in that tenant.
2. The resource is in a domain state permitting deletion (e.g., no active enrollments).
3. The current version is still the exact version the caller agreed to delete.

**CAS is not an authorization token.** Even if a caller knows both the ID and CAS, the server must still verify authorization. Likewise, one document's CAS does not prove dependent documents satisfy business rules.

### 2.1. "Delete by ID" Differs from "Delete Only the Viewed Version"

Delete API contracts vary:

- **Delete by identity:** "Ensure no resource exists at this key." The API may choose to delete by ID without a user-supplied version.
- **Delete observed version:** "Delete only if the resource is still the version I just viewed." The API needs a version condition such as CAS or `If-Match`.
- **Business cancellation:** "Cancel the course if no learners are enrolled." The API must check state/dependencies and may need transactions.
- **Soft delete:** "Mark as deleted while preserving history, audit, and recovery." This is a state-updating mutation, not physical document removal.

No single delete policy fits every use case. Your choice must follow the **business and API contract**, not merely a repository method name.

## 3. How Does CAS Work with Delete Operations?

Couchbase maintains a 64-bit CAS for a document's version. CAS is an **opaque token**, not a timestamp or an application-incremented counter.

With the Java SDK, a conditional delete workflow looks like:

```text
READ:  get(key) -> body v0, CAS c0
CHECK: verify permissions + business conditions
DELETE: remove(key, cas=c0)
        |
        +-- CAS is still c0 --> delete succeeds
        |
        +-- CAS is now c1  --> CAS mismatch, v1 is not deleted
        |
        +-- key is gone   --> not found or appropriate error
```

```mermaid
sequenceDiagram
    participant A as Admin A
    participant B as Admin B
    participant S as Service
    participant C as Couchbase KV
    A->>S: Request delete based on version c0
    S->>C: get(K)
    C-->>S: body and CAS c0
    B->>C: replace(K, bodyB, CAS=c0)
    C-->>B: Success, CAS c1
    S->>C: remove(K, CAS=c0)
    C-->>S: CAS mismatch
    S-->>A: Reject delete; reload required
    Note over C: B's body c1 is preserved
```

This is an **atomic check inside the `remove` operation** for a single document. It protects against writers intervening between read and delete.

### 3.1. Mistake: Checking Version First, Then Deleting Unconditionally

```text
T0: GET K, CAS=c0
T1: Server compares against client token: match
T2: Another worker edits K, CAS=c1
T3: Server DELETEs K without sending CAS
T4: Worker's version c1 is deleted
```

Step T1 verifies only **at read time**. A race window remains between T1 and T3.

Therefore, saying "I checked the version before calling delete" is **not enough** if the final delete command omits the CAS condition.

### 3.2. What Errors Can CAS Raise on Delete?

With the Couchbase Java SDK:

- `CasMismatchException`: the CAS condition for the mutation no longer matches, typically because the document changed.
- `DocumentNotFoundException`: the key no longer exists at operation time (deleted, TTL expired, or wrong collection).
- Timeouts / connection errors: the caller may be **unsure whether the server deleted the document**.
- Permission / validation errors: not version conflicts.

Exact Spring Data exception names may differ from the direct SDK due to exception translation. Never reuse a single catch block across API layers without testing.

## 4. Java SDK: Deleting the Exact Read Version with `RemoveOptions.cas`

The Couchbase Java SDK supports deleting a document with a CAS option. Use this as a baseline reference when evaluating higher-level APIs.

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public final class CourseDeleteKvService {
    private final Collection courses;

    public CourseDeleteKvService(Collection courses) {
        this.courses = courses;
    }

    public long deleteObservedVersion(
            String documentId,
            String authorizedTenantId) {

        GetResult observed = courses.get(documentId);
        JsonObject body = observed.contentAsObject();

        // Check data isolation within the same tenant.
        if (!authorizedTenantId.equals(body.getString("tenantId"))) {
            throw new SecurityException("Not authorized for document");
        }

        // Sample domain rule; real policies may be more complex.
        if (Boolean.TRUE.equals(body.getBoolean("registrationOpen"))) {
            throw new IllegalStateException(
                "Registration must be closed before deleting the course");
        }

        try {
            MutationResult deleted = courses.remove(
                documentId,
                removeOptions().cas(observed.cas()));

            return deleted.cas(); // Returned mutation token; not an ID.
        } catch (CasMismatchException conflict) {
            throw new IllegalStateException(
                "Course changed before it could be deleted",
                conflict);
        } catch (DocumentNotFoundException missing) {
            throw new IllegalStateException(
                "Course no longer exists at delete time",
                missing);
        }
    }
}
```

**Scope of this snippet:** it illustrates deleting against **the snapshot the service just read**, not deleting based on a version from an earlier web page load. If you must protect **the version the client viewed**, add an `If-Match` check against the current CAS and still pass CAS into `remove`. Section 8 implements that contract.

Key details:

1. `GetResult.cas()` retrieves the token matching the exact body validated above.
2. `removeOptions().cas(observed.cas())` attaches the CAS condition **to the delete command itself**.
3. If another writer alters the document after the read, `remove` will not delete the newer version.
4. If the document is missing, your policy must distinguish duplicate deletes, TTL expiration, and wrong ID/collection.
5. `MutationResult.cas()` is mutation metadata, not a "live document version" after deletion.

### 4.1. Never Use CAS from One Read with a Body Checked in Another

Anti-pattern:

```java
GetResult checked = courses.get(key);
validateBusinessRules(checked.contentAsObject());

// Another writer may modify data here.
GetResult latest = courses.get(key);

// Wrong: using new CAS to authorize deleting content checked in an older read.
courses.remove(key, removeOptions().cas(latest.cas()));
```

If `latest` is a newer version, the domain checks run on `checked` are no longer valid. The server will delete the newer version because the new CAS matches, even though business rules were never checked on that new body.

**Rule:** the body used to approve deletion and the CAS passed to `remove` must come from **the exact same checked version**.

### 4.2. Never Guess CAS Values

```java
long guessedCas = 1L;

// Not a valid way to use CAS:
courses.remove(key, removeOptions().cas(guessedCas));
```

Couchbase assigns tokens. Never treat CAS as a sequence number, compute `cas + 1`, or share CAS across documents. In the Java SDK, CAS is represented as `long`; when transporting via JSON/JavaScript, watch for 64-bit precision loss.

## 5. Unconditional Delete by ID Is a Different Contract

The Couchbase Java SDK also allows deleting without CAS:

```java
courses.remove(documentId);
```

Contractually, this says "delete **whatever is currently at this ID**"; it does not say "delete only if the document is still version `c0` that I read".

In some cases, deleting by ID is intentional:

- Clearing cache documents that can be regenerated.
- Cleaning up staging records where the caller has full authority.
- Enforcing "ensure key is absent" inside a coordinated, authorized job.

However, if others edit the resource concurrently, delete-by-ID can erase newer data. Document **unconditional deletion as an explicit design decision**, not an accidental consequence of calling the wrong overload.

### 5.1. `existsById → deleteById` Does Not Close the Race Window

```java
if (repository.existsById(id)) {
    repository.deleteById(id);
}
```

These two calls do not create a transaction or a CAS condition. Between `existsById` and `deleteById`, another writer can modify the resource. `existsById` only reports existence **at check time**.

When you need to delete an observed version, never substitute existence checks for CAS.

### 5.2. `findById → deleteById` May Not Be Enough Either

```java
CourseDocument loaded = repository.findById(id).orElseThrow();

// Assume permissions and business rules were checked here.
repository.deleteById(id);
```

Even though `loaded` carries `@Version`, `deleteById(id)` accepts only an ID; from its signature, **no caller CAS token is passed**. You must verify how the underlying implementation retrieves or applies versions. Never assume the `@Version` on `loaded` is automatically enforced by `deleteById`.

If policy mandates protecting **the exact version**, choose an API confirmed to invoke CAS-checked removal or write an explicit KV wrapper.

## 6. Spring Data Couchbase: Does `@Version` Automatically Guard `delete(entity)`?

Spring Data Couchbase maps CAS onto an entity field:

```java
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
    private String title;
    private boolean registrationOpen;
    private boolean deleted;

    protected CourseDocument() {}

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getTenantId() { return tenantId; }
    public boolean isRegistrationOpen() { return registrationOpen; }
    public boolean isDeleted() { return deleted; }

    public void rename(String nextTitle) {
        if (nextTitle == null || nextTitle.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = nextTitle;
    }

    public void markDeleted() {
        this.deleted = true;
    }
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseRepository
        extends CouchbaseRepository<CourseDocument, String> {
}
```

On supported optimistic-locking `save` paths, Spring Data uses `@Version` to guard against stale updates. **However, you must not assume every delete overload uses CAS identically.**

Commonly considered methods:

```java
repository.delete(entity);    // Takes an entity, which may carry a version.
repository.deleteById(id);    // Supplies only the ID.
repository.deleteAll(entities);
repository.deleteAllById(ids);
```

**Questions to verify against your running version:** which methods perform CAS-checked `remove`, which delete purely by ID, and which follow a different mutation path? Never treat the mere presence of `@Version` on the class as proof.

Some Spring Data optimistic locking docs describe versioned entity deletion, yet **the specific contract of Spring Data Couchbase and the implementation path you call determine actual behavior**. Check your dependency version's API/Javadoc and run **an integration test deleting a stale version** (see Section 14) instead of guessing.

### 6.1. Semantic Verification Comparison Table

| Call Path | Information Caller Passes | What Can You Expect? | How to Verify |
| --- | --- | --- | --- |
| `repository.delete(entity)` | ID and entity possibly carrying `@Version` | May enforce optimistic locking, but must be verified on your module/version | Load two copies, mutate via another writer, try deleting stale entity |
| `repository.deleteById(id)` | ID | Exposes no viewed CAS in signature; do not assume conditional delete | Run stale-delete race test; check whether document remains |
| `repository.deleteAll(entities)` | Collection of entities | May have per-entity handling differences | Test partial failure and stale entity behavior |
| `repository.deleteAllById(ids)` | Collection of IDs | Typically passes no per-entity viewed CAS | Test list where one document is concurrently modified |
| `CouchbaseTemplate` remove/entity ops | Varies by overload | Depends on call path, mapping, and SDK version | Read exact overload Javadoc + integration test |
| `collection.remove(key)` | ID | Deletes by ID without checking observed CAS | Test writer modifying body before remove |
| `collection.remove(key, removeOptions().cas(c0))` | ID + CAS | Conditional delete on `c0` | Assert stale CAS fails |
| SQL++ `DELETE` | Keyspace + query predicate | Does not read Java `@Version` automatically | Test query mutation and CAS outcome |

**This table is a verification plan**, not a claim that all repository versions behave identically. When conditional deletion matters, a **repeatable test** beats guessing from method names.

### 6.2. Exceptions to Catch in the Spring Data Layer

Along mapping paths supporting optimistic locking, operating on a stale entity may raise an exception in the family of:

```java
import org.springframework.dao.OptimisticLockingFailureException;
```

However, deleting by ID on some paths may skip entity CAS checks. In the SDK, `CasMismatchException` and `DocumentNotFoundException` mean different things. Verify exception translation for your version.

Never build one catch-all handler labeling "every delete failure is an optimistic conflict". Duplicate keys, missing documents, permission denials, validation errors, and timeouts each need separate classification.

## 7. `CouchbaseTemplate`, Repositories, SDK, and SQL++ Can Differ

Spring Data Couchbase exposes several document APIs:

- `CouchbaseRepository`: entity-mapped CRUD.
- `CouchbaseTemplate` / `CouchbaseOperations`: entity operations, fluent API, conditions, and mapping.
- Couchbase Java SDK KV: direct operations on `Collection` and keys.
- SQL++: keyspace/query operations with explicit predicates.
- Reactive API: asynchronous equivalent, which does not automatically change concurrent-delete rules.

A common pitfall is **mixing APIs without aligning the deletion contract**. A controller might load an entity via repository and then call SDK `remove(key)` without CAS, silently bypassing `@Version` at the final step.

### 7.1. Do Not Infer Delete Behavior from Save Behavior

Versioned `save` rules do not prove `deleteById` is conditional. Likewise, a template method named `remove` does not necessarily enforce CAS if that overload neither accepts nor inspects a version token.

Document every delete path in your system in a **contract table**:

```text
Operation: course.deleteIfUnchanged
Entry:     DELETE /api/courses/{courseCode}
Auth:      tenant + permission DELETE_COURSE
Precond:   strong If-Match from prior GET version
Store:     collection.remove(key, CAS)
Success:   204 No Content
Stale:     412 Precondition Failed
Missing:   404 Not Found (per illustrative policy)
Retry:     do not silently fetch new CAS to force delete
```

If a batch job is authorized for unconditional deletion, name and guard it distinctly — e.g., `purgeExpiredStagingById` — so it is never mistakenly used by a version-safe endpoint.

### 7.2. SQL++ `DELETE` Does Not Inherit `@Version`

Illustrative conditional delete query:

```sql
DELETE FROM `commerce`.`catalog`.`courses` AS c
WHERE c.tenantId = $tenantId
  AND c.courseCode = $courseCode
  AND c.archived = TRUE;
```

Parameters must be bound properly, especially `tenantId` from the authorized security context. However, this SQL++ statement **carries no CAS from the version the client read**. It does not pull `@Version` from the Java entity into the predicate.

If you use conditional SQL++ updates or deletes, verify expression capabilities, CAS metadata behavior, scan consistency, and mutation semantics in your exact Couchbase version. When you know a single key and need CAS, SDK KV `remove(key, cas=...)` expresses intent far more clearly.

Nor does a SQL++ query finding candidates for cleanup lock anything: between query completion and deletion, state can change.

## 8. HTTP `If-Match` and DELETE: Protecting the Version the Client Actually Viewed

An admin page calls GET on a course, and the server returns an ETag representing the body version:

```http
GET /api/courses/java-101

HTTP/1.1 200 OK
ETag: "cas-2f9a"
Content-Type: application/json

{"courseCode":"java-101","title":"Java Fundamentals"}
```

The client retains the ETag and sends it when deleting:

```http
DELETE /api/courses/java-101
If-Match: "cas-2f9a"
```

If the document is still at that version, the server may delete it. If the server has moved to another CAS, the request must not delete the newer version and should receive **412 Precondition Failed** under conditional HTTP semantics.

### 8.1. Why Not Just Re-GET on the Server and Delete?

Consider:

```text
GET at 09:00 -> client sees CAS c0
B edits at 09:05 -> CAS c1
DELETE at 09:10 -> server reads latest c1
                    and deletes using c1
```

If the server **ignores** the client's ETag, or the API omits version tokens, it can delete `c1` even though the user only confirmed deleting `c0`.

You must **compare the client's version token against the current version**, and then still pass CAS into `remove` to block races occurring **after the comparison**.

### 8.2. Response Codes to Distinguish

| Situation | Illustrative Outcome | Explanation |
| --- | --- | --- |
| CAS/`If-Match` matches and delete succeeds | `204 No Content` | No response body returned |
| Syntactically valid `If-Match` no longer matches | `412 Precondition Failed` | Version the client viewed is no longer current |
| API requires `If-Match` and it is missing | `428 Precondition Required` | Client must read the version first |
| `If-Match` format not supported by API | `400 Bad Request` | Syntax/contract error |
| Resource no longer exists | `404 Not Found` or repeat-delete policy | May be deleted/TTL-expired; do not assume CAS error |
| Business rule forbids deletion | `409 Conflict` or domain error | E.g., active enrollments remain |
| Caller lacks tenant access | `403` or `404` per security policy | Never leak another tenant's data |
| Mutation timeout, outcome unknown | Transient error per contract | Reconcile before concluding |
| Intentionally idempotent delete-by-ID | May return `204` once absence is ensured | Requires explicit policy for already-absent resources |

**There is no rigid rule** that `deleteById` must return `204`, repositories must raise `409`, or every not-found must return `404`. Standardize these choices in your **API contract**.

### 8.3. Strong ETag, Weak ETag, and `*`

HTTP `If-Match` uses **strong comparison**. A weak ETag such as `W/"..."` should not be accepted as a strong match.

HTTP also allows:

- Multiple ETags in a comma-separated `If-Match` list.
- `If-Match: *` representing a pure existence precondition.

A focused implementation may intentionally **support only a single strong ETag** and reject other forms. Just do not claim a simplified parser implements the entire HTTP specification.

`If-Match: *` expresses only existence — **it does not protect the version the user saw**. If your goal is version-specific deletion, require a specific strong token.

### 8.4. CAS Is 64-Bit; Never Pass It Through a JavaScript Number

The Java SDK represents CAS as a `long`. A 64-bit value can exceed JavaScript's safe integer range. Over HTTP, encode it as an **opaque string**, never a raw JSON number.

Furthermore, an ETag represents the version of the **representation** returned by the API. If the response aggregates data from multiple sources or varies outside Couchbase, do not automatically claim one document's CAS is a strong validator for the entire representation. Align the validator with what GET actually serves.

## 9. Example ETag Codec for CAS: Single Strong Token Only

The example below assumes the API uses `"cas-<hex>"` without lists or wildcards. It transmits the CAS bit-pattern without precision loss.

```java
import java.util.regex.Pattern;

public final class CasEtagCodec {
    private static final Pattern SINGLE_STRONG_ETAG =
        Pattern.compile("\"cas-[0-9a-f]{1,16}\"");

    private CasEtagCodec() {}

    public static String encode(long cas) {
        return "\"cas-" + Long.toUnsignedString(cas, 16) + "\"";
    }

    public static boolean supported(String ifMatch) {
        return ifMatch != null
            && SINGLE_STRONG_ETAG.matcher(ifMatch).matches();
    }

    public static long decode(String ifMatch) {
        if (!supported(ifMatch)) {
            throw new IllegalArgumentException(
                "If-Match must be a strong CAS ETag supported by the API");
        }

        // String format: "cas-<hex>"
        String hex = ifMatch.substring(5, ifMatch.length() - 1);
        return Long.parseUnsignedLong(hex, 16);
    }

    public static boolean matches(String ifMatch, long currentCas) {
        return supported(ifMatch)
            && decode(ifMatch) == currentCas;
    }
}
```

This codec is for an **explicit illustrative contract**, not a built-in Couchbase API. The ETag string includes the surrounding quotes as sent in the HTTP header.

**Never infer CAS via addition or ordering comparisons.** Use only equality on the bit-pattern. Tokens never replace authorization.

## 10. Service Deleting by Client Version and Enforcing CAS at the Final Step

A REST service receives an **authenticated** tenant, a validated course code, and an `If-Match` header. It then:

1. Checks `If-Match` presence and syntax.
2. Builds a safe document key within the authorized tenant.
3. Reads the current document.
4. Verifies permissions and business rules.
5. Compares the current CAS with the client's `If-Match`.
6. Calls `remove` with that verified CAS.
7. Translates any post-check CAS conflict into a precondition error.

### 10.1. Application-Defined Domain Exceptions

```java
public class StaleDeletePrecondition extends RuntimeException {
    public StaleDeletePrecondition() {
        super("Document version no longer matches");
    }
}

public class IfMatchRequired extends RuntimeException {
    public IfMatchRequired() {
        super("DELETE requires If-Match");
    }
}

public class InvalidIfMatch extends RuntimeException {
    public InvalidIfMatch() {
        super("Invalid If-Match format");
    }
}

public class CourseMissing extends RuntimeException {
    public CourseMissing() {
        super("Course not found");
    }
}

public class CourseCannotBeDeleted extends RuntimeException {
    public CourseCannotBeDeleted() {
        super("Course is not eligible for deletion");
    }
}
```

These are application exceptions defining the HTTP contract — not built-in SDK or Spring Data classes.

### 10.2. Service Example Using Conditional KV CAS

```java
import java.util.regex.Pattern;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public final class ConditionalCourseDeleteService {
    private static final Pattern COURSE_CODE =
        Pattern.compile("[a-z0-9][a-z0-9-]{0,63}");

    private final Collection courses;

    public ConditionalCourseDeleteService(Collection courses) {
        this.courses = courses;
    }

    public void deleteIfUnchanged(
            String trustedTenantId,
            String courseCode,
            String ifMatch) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new IfMatchRequired();
        }
        if (!CasEtagCodec.supported(ifMatch)) {
            throw new InvalidIfMatch();
        }
        if (!COURSE_CODE.matcher(courseCode).matches()) {
            throw new IllegalArgumentException("Invalid course code");
        }

        // trustedTenantId must come from auth context, not an arbitrary header.
        String documentId =
            "course::" + trustedTenantId + "::" + courseCode;

        GetResult found;
        try {
            found = courses.get(documentId);
        } catch (DocumentNotFoundException missing) {
            throw new CourseMissing();
        }

        JsonObject body = found.contentAsObject();

        if (!trustedTenantId.equals(body.getString("tenantId"))) {
            // Callers must never tamper with tenantId to bypass authorization.
            throw new SecurityException("Not authorized to delete document");
        }

        // In production, DELETE_COURSE permission must be verified separately.
        if (!CasEtagCodec.matches(ifMatch, found.cas())) {
            throw new StaleDeletePrecondition();
        }

        if (Boolean.TRUE.equals(body.getBoolean("registrationOpen"))) {
            throw new CourseCannotBeDeleted();
        }

        try {
            courses.remove(
                documentId,
                removeOptions().cas(found.cas()));
        } catch (CasMismatchException changedAfterRead) {
            // Another writer modified the document after the If-Match check.
            throw new StaleDeletePrecondition();
        } catch (DocumentNotFoundException goneAfterRead) {
            // Illustrative policy: resource has disappeared.
            throw new CourseMissing();
        }
    }
}
```

This code addresses **deleting a single document**. In real systems, checking "no enrollments remain" may involve **other documents**; the Course's CAS does not protect that cross-document condition. Use transactions or dedicated orchestration for that.

Authenticate and authorize the caller **before** reading or revealing resources. Using `trustedTenantId` shows the namespace must come from a trusted context, while enforcing specific delete permissions remains the security/application layer's responsibility.

### 10.3. Why Translate `CasMismatchException` into `412`?

Because this endpoint promises:

> "Delete only the version the client specified in `If-Match`."

If CAS matched during `get` and another writer modified the document before `remove`, the precondition was no longer true at **delete time**, so returning a precondition failure is accurate. Never fetch the new CAS and delete the newer version just to make the request "succeed".

When an endpoint **does not use `If-Match`** and instead executes a rule-based delete command against the latest state, a CAS conflict in the service may be returned as `409 Conflict` or retried in a controlled way. **The decision depends on the contract**, not solely on the exception class.

## 11. Controller and Problem Details: Actionable Responses

With Spring Framework 6 / Spring Boot 3, use `ProblemDetail` inside `@RestControllerAdvice`.

### 11.1. Illustrative Controller

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/courses")
public class CourseDeleteController {
    private final ConditionalCourseDeleteService service;

    public CourseDeleteController(ConditionalCourseDeleteService service) {
        this.service = service;
    }

    @DeleteMapping("/{courseCode}")
    public ResponseEntity<Void> delete(
            @PathVariable String courseCode,
            @RequestHeader(
                name = HttpHeaders.IF_MATCH,
                required = false) String ifMatch) {

        // Illustrative only: real implementations get tenant from authenticated principal.
        String authorizedTenantId = trustedTenantFromSecurityContext();

        service.deleteIfUnchanged(
            authorizedTenantId, courseCode, ifMatch);

        return ResponseEntity.noContent().build();
    }

    private String trustedTenantFromSecurityContext() {
        throw new UnsupportedOperationException(
            "Application must integrate real SecurityContext");
    }
}
```

This controller is a **guiding skeleton**, not runnable standalone: integrate a real security-context tenant lookup and authorization enforcement. Throwing `UnsupportedOperationException` intentionally avoids hardcoding a fake tenant someone might copy into production.

### 11.2. Consistent Exception Handler

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DeleteErrorAdvice {

    @ExceptionHandler(StaleDeletePrecondition.class)
    ResponseEntity<ProblemDetail> stale(StaleDeletePrecondition ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.PRECONDITION_FAILED,
            "The course has changed. Please reload before deleting.");
        p.setTitle("Version no longer valid");
        p.setProperty("code", "STALE_DELETE_VERSION");

        return ResponseEntity.status(HttpStatus.PRECONDITION_FAILED)
            .body(p);
    }

    @ExceptionHandler(IfMatchRequired.class)
    ResponseEntity<ProblemDetail> missingHeader(IfMatchRequired ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.PRECONDITION_REQUIRED,
            "Request must include a valid strong If-Match.");
        p.setProperty("code", "IF_MATCH_REQUIRED");

        return ResponseEntity.status(HttpStatus.PRECONDITION_REQUIRED)
            .body(p);
    }

    @ExceptionHandler(InvalidIfMatch.class)
    ResponseEntity<ProblemDetail> invalidHeader(InvalidIfMatch ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "If-Match is not in a format supported by the API.");
        p.setProperty("code", "INVALID_IF_MATCH");

        return ResponseEntity.badRequest().body(p);
    }

    @ExceptionHandler(CourseMissing.class)
    ResponseEntity<ProblemDetail> notFound(CourseMissing ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND, "Course no longer exists.");
        p.setProperty("code", "COURSE_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(p);
    }

    @ExceptionHandler(CourseCannotBeDeleted.class)
    ResponseEntity<ProblemDetail> businessConflict(
            CourseCannotBeDeleted ex) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Course does not meet conditions for deletion.");
        p.setProperty("code", "COURSE_DELETE_NOT_ALLOWED");

        return ResponseEntity.status(HttpStatus.CONFLICT).body(p);
    }
}
```

Real systems also handle validation, authorization, and infrastructure exceptions; `ProblemDetail` must never expose stack traces, cluster details, sensitive payloads, or another tenant's documents.

Example `412` response:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
```

```json
{
  "type": "about:blank",
  "title": "Version no longer valid",
  "status": 412,
  "detail": "The course has changed. Please reload before deleting.",
  "code": "STALE_DELETE_VERSION"
}
```

### 11.3. Do Not Leak Other Tenants' Resources

An API may intentionally return `404` instead of `403` to avoid confirming whether another tenant's resource exists. Whichever policy you choose, knowing `If-Match` must never let a caller bypass authorization.

Do not log sensitive raw bodies or return version details of cross-tenant documents.

## 12. Concurrent DELETEs and Repeated Deletions

Suppose two users both read `CAS=c0` and both issue a conditional delete:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant C as Couchbase
    A->>C: remove(K, CAS=c0)
    C-->>A: Success, K removed
    B->>C: remove(K, CAS=c0)
    C-->>B: Not found or outcome per API
```

After A deletes, B has no remaining document to delete. This differs from B editing the document and A issuing a stale delete, where the conflict is typically a **CAS mismatch**.

### 12.1. Is DELETE Idempotent Under HTTP?

In HTTP, `DELETE` has idempotent semantics regarding **its intended effect on resource state**: sending the same delete multiple times leaves the same end state ("resource no longer exists").

That does **not** require every response to be identical. For example:

```text
DELETE K attempt 1 -> 204 No Content
DELETE K attempt 2 -> 404 Not Found
```

can be a valid contract. Alternatively, an API may return `204` for both once absence is verified, depending on policy.

However, `DELETE` **does not guarantee "exactly once"** for emails, payments, audit events, or non-Couchbase side effects. Repeated deletes can trigger external tasks again unless designed with idempotency.

### 12.2. Should You Retry When Delete Success Is Uncertain?

A timeout after `remove` is an **ambiguous commit outcome**:

```text
T0: Client sends remove(K, CAS=c0)
T1: Server may delete successfully
T2: Response is lost
T3: Client receives timeout
```

If a subsequent `get(K)` returns not-found, the document might have been deleted by the earlier request, by another worker, or by TTL expiration. **You cannot conclude this exact request deleted it** from not-found alone, especially when side effects or audits exist.

An API concerned only with "resource absent" may treat not-found as goal achieved, yet critical workflows need an operation ID, audit marker/tombstone, or reconciliation to know who acted.

### 12.3. Do Not Recreate Documents to "Fix" Repeated Deletes

After deletion, assigning an old CAS onto a new entity does not resurrect the old version. If business rules allow recreating the same ID, that starts **a new lifecycle**. Enforce rules preventing stale events from deleting a subsequently recreated document.

## 13. Hard Delete, Soft Delete, and Tombstones

**Hard delete** physically removes the document from the collection via KV/query APIs. **Soft delete** updates a field such as `deleted = true` or `status = ARCHIVED`. A business **tombstone** is a record noting that a resource existed/was deleted to support auditing, synchronization, or preventing unwanted recreation.

| Option | Benefit | Limitation |
| --- | --- | --- |
| Hard delete | Frees storage; key is no longer retrievable | Hard to audit/recover without separate history |
| Soft delete | Recoverable; retains key and inline history | Queries must filter accurately; TTL/indexes must be managed |
| Separate tombstone | Detects duplicates/late events; supports retention | Extra document overhead; needs TTL/transaction policy |
| Archive collection | Separates active from historical data | Migration needs consistent workflow; not atomic by default |

### 13.1. Soft Delete Also Needs CAS

Example:

```java
CourseDocument course = repository.findById(key).orElseThrow();

// Domain method can set status=DELETED on a versioned entity.
course.markDeleted();

repository.save(course); // Requires @Version/CAS along a supported mapping path.
```

The entity shown in Section 6 has a `deleted` field and `markDeleted()` method. This remains **workflow pseudocode**; real applications must exclude soft-deleted records in queries, verify permissions, and enforce related rules.

Without CAS, a soft delete can overwrite newer edits from someone else just like any update. Moreover, if queries still return soft-deleted records, the API must decide whether edits on them are forbidden.

### 13.2. Hard Delete Plus Creating a Tombstone Is Not Automatically Atomic

Example sequence:

```text
remove(course K)
insert(tombstone::K)
```

If the first command succeeds and the second fails, the document is gone with no tombstone. When cross-document atomicity is required, consider supported Couchbase transactions or a recoverable workflow. Never claim the course's CAS guarantees the tombstone is written.

### 13.3. TTL and Reused Keys

A document with a TTL can expire between GET and `remove`. A job can also delete and recreate the same ID. The read CAS belongs to one observed version/lifecycle; **never use it as authority to delete all future lifecycles of that key**.

If the business forbids reusing course codes, enforce a separate durable constraint. Set tombstone or idempotency record TTLs longer than realistic retry and late-event windows.

## 14. Integration Testing: Never Guess `delete(entity)` vs. `deleteById(id)`

Because this article aims to **verify the semantics of the API in use**, write tests distinguishing conditional deletion from delete-by-ID. Run tests against your **exact Spring Data Couchbase/SDK versions and production-equivalent configuration**.

### 14.1. Baseline KV Test with CAS: Stale Delete Must Fail

Test setup:

1. Create document K with body `v0`.
2. `get(K)` to capture CAS `c0`.
3. Another writer executes `replace(K, v1, cas=c0)` successfully, getting `c1`.
4. Call `remove(K, cas=c0)`.
5. Expect `CasMismatchException`.
6. `get(K)` again and verify **`v1` still exists** and was not deleted.

Illustrative code:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import org.junit.jupiter.api.Test;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

class ConditionalDeleteKvIntegrationTest {
    private Collection courses; // Injected from test fixture.

    @Test
    void staleCasMustNotDeleteNewerDocument() {
        String key = "course::test::delete-race-001";

        courses.insert(
            key,
            JsonObject.create()
                .put("tenantId", "test")
                .put("title", "V0"));

        GetResult before = courses.get(key);

        JsonObject changed = before.contentAsObject();
        changed.put("title", "V1");

        courses.replace(
            key,
            changed,
            replaceOptions().cas(before.cas()));

        assertThrows(
            CasMismatchException.class,
            () -> courses.remove(
                key,
                removeOptions().cas(before.cas())));

        assertEquals(
            "V1",
            courses.get(key).contentAsObject().getString("title"));
    }
}
```

This is an **integration test skeleton**: inject `Collection` properly, use isolated keys, clean up safely, and handle setup/teardown. Run only on test collections — **never test deletes against production documents**.

### 14.2. Testing `repository.delete(entity)` with a Stale Entity

This is the most critical semantics-distinguishing test:

```java
// Pseudocode: must use real repository and Couchbase fixture.
CourseDocument stale = repository.findById(key).orElseThrow();

CourseDocument newest = repository.findById(key).orElseThrow();
// Another worker modifies newest and saves successfully:
newest.rename("New Title");
repository.save(newest);

// Now stale holds the old CAS.
repository.delete(stale);

// After the call, re-read the key to see exactly what happened.
```

Two outcomes to distinguish:

- If the operation rejects and preserves the new body: `delete(entity)` enforces version protection under your configuration.
- If the document is deleted: this path **must not be used as a version-specific delete** under current assumptions (or check configuration/annotations).

Do not hardcode an assumed assertion before verifying your library version. Once verified, pin dependencies, lock the contract in tests, and pick the API matching your requirements.

The `CourseDocument` in Section 6 includes `rename`. In an integration test, still seed the initial document, inject the repository, clean up, and assert the actual exception class.

### 14.3. Testing `repository.deleteById(id)` After a Mutation

Steps:

1. Create document K and read snapshot `c0` for the client.
2. Another writer updates the body to `v1`.
3. Service calls `deleteById(K)` without supplying the client's token.
4. Check whether document `v1` **still exists or is gone**.
5. If `v1` was deleted, document this as unconditional deletion requiring a separate policy.
6. Regardless of outcome, never assume the method uses `c0` since **it receives only the ID**.

The critical step is **having a writer modify the document between read and delete**. Simply creating and deleting sequentially does not test version protection.

### 14.4. API Matrix to Record in Your Test Suite

| API | Uncontended Test | Stale Version Test | Already-Deleted Key Test | Timeout Test |
| --- | --- | --- | --- | --- |
| SDK `remove(key, cas)` | Deletes exact version | Must not delete newer version | Not found per SDK | Outcome may be unknown |
| SDK `remove(key)` | Deletes by ID | Observe it can delete newer version | Not found per policy | Never guess commit |
| `repository.delete(entity)` | Deletes loaded entity | **Verify** stale-delete behavior | **Verify** exception | Reconciliation |
| `repository.deleteById(id)` | Deletes by ID | **Verify**; do not infer CAS from external snapshot | **Verify** | Reconciliation |
| `CouchbaseTemplate` remove overloads | Per overload contract | **Verify whether CAS applies** | **Verify** | Reconciliation |
| Reactive delete | Per publisher | **Verify along same API path** | Error signal | Cancellation/timeout |
| SQL++ `DELETE` | Per query predicate | **Does not use Java `@Version`** | Rows affected/query outcome | Query retry policy |

If your code includes batch delete methods, also test **one stale entity inside a batch**: does the entire batch fail, perform partial deletes, or process each entity independently? Never assume batch operations are atomic.

### 14.5. Testing HTTP DELETE with `If-Match`

A complete integration test should:

1. GET course and save ETag `E0`.
2. Send DELETE with `E0` while unchanged; expect `204` and resource gone.
3. Reset test data.
4. GET `E0`, then let another writer edit the document to `E1`.
5. Send DELETE with `E0`; expect **`412`**, and verify `E1` remains **intact**.
6. Send DELETE without `If-Match` when required; expect **`428`**.
7. Send a weak ETag or malformed token; expect syntax/contract error.
8. Test the race: another writer edits **after the server checks ETag and before `remove`**; CAS must block it.
9. Test resource deleted between GET and `remove`: respond not-found per policy without leaking data.
10. Test another tenant cannot delete by guessing key + ETag.

**The most important assertion is not the status code alone, but that the newer document still exists when a stale delete is rejected.**

## 15. Reactive API: Enforce Version Control at the Mutation, Not Just in the Pipeline

With the Reactive Couchbase Java SDK, the principle is the same:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public final class ReactiveCourseDeleteKvService {
    private final Collection courses;

    public ReactiveCourseDeleteKvService(Collection courses) {
        this.courses = courses;
    }

    public Mono<Void> removeIfNotChanged(
            String documentId,
            String authorizedTenantId,
            String ifMatch) {

        if (!CasEtagCodec.supported(ifMatch)) {
            return Mono.error(new InvalidIfMatch());
        }

        return courses.reactive().get(documentId)
            .flatMap(found -> {
                JsonObject body = found.contentAsObject();

                if (!authorizedTenantId.equals(
                        body.getString("tenantId"))) {
                    return Mono.error(
                        new SecurityException("Wrong tenant"));
                }

                if (!CasEtagCodec.matches(ifMatch, found.cas())) {
                    return Mono.error(
                        new StaleDeletePrecondition());
                }

                if (Boolean.TRUE.equals(
                        body.getBoolean("registrationOpen"))) {
                    return Mono.error(
                        new CourseCannotBeDeleted());
                }

                return courses.reactive().remove(
                        documentId,
                        removeOptions().cas(found.cas()))
                    .then();
            });
    }
}
```

This example returns `Mono<Void>` and assumes authentication ran upstream. Error signals can be translated via `onErrorMap` into domain errors; treat `CasMismatchException` as a stale precondition and `DocumentNotFoundException` per policy rather than mapping everything to `500`.

### 15.1. Why Not Auto-`retryWhen` on a Stale DELETE?

A publisher can be resubscribed. If a request specifies `If-Match=c0` and the document is already at `c1`, **you must not fetch `c1` and delete `c1`** to force success. That violates "delete only version `c0`".

For an internal command meaning "delete current version if rules still pass", retrying **the whole `get` → check → `remove(CAS)`** after conflict can be allowed, provided authorization and domain rules are revalidated on the new body on every attempt. That differs from a conditional DELETE endpoint honoring a client ETag.

### 15.2. Timeout and Cancellation of Reactive Publishers

Timeout or cancellation does not prove the mutation never reached the server. Never retry blindly using the latest CAS to delete. Where audits, events, or critical side effects exist, use operation IDs / idempotency and reconciliation.

## 16. Multi-Document Deletion and Transactions

A course may span multiple documents:

```text
course::acme::java-101
enrollment::acme::enr-001
enrollment::acme::enr-002
course-index::acme::java-101
```

Business invariant: **never delete a course while active enrollments exist**.

Suppose a service runs:

```text
T0: Query whether enrollments remain -> none found
T1: Another request creates a new enrollment
T2: Service deletes course with valid CAS
```

The Course's CAS still matches because the **enrollment document** was created independently. Result: the Course is deleted while an enrollment still references it.

This is no longer a **single-document** stale-delete problem; it is a **cross-document invariant**. Design for it using:

- Appropriate transactions for supported Couchbase operations within the same boundary.
- Aggregate-level reservation/locking logic preventing concurrent enrollment creation.
- A state machine: move Course to `DELETING` via CAS, block new enrollments, then clean up relations and finalize.
- Saga/compensation when external systems are involved.
- Outbox for post-delete events and downstream idempotency.

**Never** assume `@Version` on Course guards queries or writes on Enrollment.

### 16.1. A Transaction Does Not Cover External Services Outside Couchbase

If deleting a course requires:

1. Deleting the Couchbase document.
2. Removing files from object storage.
3. Sending notification emails.
4. Publishing messages.

No single CAS or Couchbase transaction commits external systems together. Use workflows supporting retries/compensation, auditing, and downstream idempotency.

### 16.2. Batch Delete and Consistency

When deleting a set of documents via `deleteAll` or SQL++ `DELETE`, **do not assume the whole batch deletes atomically** unless it explicitly runs inside a supported transaction. When one item is stale, define the policy: roll back everything, skip that item, or record per-item outcomes.

## 17. Retries, Recovery, and Late Events After Deletion

A delete may succeed while the client loses the connection before receiving `204`. On retry, the document is gone; if external side effects exist, running them a second time can be unsafe.

### 17.1. Distinguishing Two Retry Intents

**Idempotent absence:** the goal is simply ensuring the document does not exist. Seeing not-found on the second try counts as goal achieved per contract.

**Version-specific delete:** the goal is deleting **one specific version**. Once that version is gone, callers must not automatically delete a newly recreated document under the same ID.

Example:

```text
T0: Document K, CAS c0
T1: DELETE K with c0 succeeds
T2: Worker recreates document K in a new lifecycle
T3: Old DELETE retry arrives
```

An **unconditional ID delete** at T3 would erase the new version. By contrast, a command carrying the old CAS will not hold implicit authority to delete the new lifecycle.

### 17.2. Tombstones for Handling Late Events

If delete events arrive over a queue subject to delays or redelivery, consider storing:

```json
{
  "operationId": "delete-course-2026-17",
  "resourceId": "course::acme::java-101",
  "tenantId": "acme",
  "state": "COMPLETED",
  "deletedAt": "2026-11-25T09:00:00Z"
}
```

This record is **application domain data**, not CAS or Couchbase metadata. It identifies completed operations, supports audits, and prevents repeated side effects. Coordinate writing the tombstone with the hard delete if consistency guarantees are required.

Keep tombstone retention/TTL longer than the retry and late-event window required by the business.

## 18. Observability and Operational Safeguards

Systems with significant delete traffic should track dedicated metrics:

- Counts of unconditional ID-based DELETEs vs. CAS-conditional DELETEs.
- Counts of `CasMismatchException` / optimistic conflicts on deletes.
- Rates of HTTP `204`/`404`/`409`/`412`/`428` by endpoint.
- Duplicate delete event / idempotency hit counts.
- Post-mutation timeouts needing reconciliation.
- Recreations under the same ID and late-arriving events.
- TTL expirations within update/delete windows.
- Batch delete partial failures.
- Conflicts caused by SQL++/SDK/background jobs.
- Requests rejected due to authorization or business rules.

### 18.1. What Should Logs Contain?

Example log entry:

```text
event=conditional_delete_conflict
operation=course.delete
tenantScope=<approved-internal-ref>
requestId=<correlation-id>
errorCode=STALE_DELETE_VERSION
api=kv_remove_with_cas
```

Never log sensitive data or return stack traces or cluster paths in responses. Redact or hash document IDs if IDs contain PII; prefer correlation IDs for investigation.

### 18.2. Special Safeguards for Destructive Deletes

For critical documents such as contracts, payment accounts, or certificates, consider beyond CAS:

- Resource-level authorization, auditing, and step-up authentication where appropriate.
- Soft delete / retention rather than immediate hard delete.
- Approval workflows or a `DELETING` transitional state.
- Recovery policies and point-in-time backups per infrastructure capabilities.
- Operation ID persistence to aid reconciliation and curb accidental deletes after retries.

CAS **protects versions**; it does not replace data-protection policies against misguided business deletions.

## 19. Exercise: Deleting a Learner Account Right After Profile Edits

A SaaS system stores:

```text
ID: learner::acme::learner-17
Initial CAS: c0
Body: { active: false, certificates: [] }
```

Administrator A opens the page intending to delete the account. Meanwhile:

- Worker B issues a new certificate, updating the body and producing CAS `c1`.
- An older event carrying a `DELETE c0` command arrives late.
- A separate cleanup job calls `repository.deleteById(id)`.
- An authorized SDK service calls `collection.remove(id)`.

**Tasks:**

1. Draw a timeline where A and B act concurrently and state what `remove(id, cas=c0)` does when current CAS is `c1`.
2. Explain why `repository.deleteById(id)` must not be assumed to delete only the version A saw.
3. Design an integration test verifying `repository.delete(entity)` on your exact Spring Data version.
4. If the client sends `If-Match=c0`, what status code should the API return when the document is at `c1`?
5. If the first DELETE succeeded yet the response was lost, how should a retry avoid accidentally deleting a recreated document under the same ID?
6. If the rule "never delete a learner with certificates" reads separate certificate documents, is the Learner's CAS enough?
7. When history and recovery are needed, how do you choose between soft delete and tombstones?
8. List the tests and metrics needed before production rollout.

**Solution hints:** a stale CAS must not delete version `c1`; an `If-Match` endpoint returns `412`. `deleteById(id)` passes no client CAS, so its behavior must be explicitly verified rather than inferred from `@Version`. Cross-document dependencies need transactions or coordination. Safe retries preserve an operation ID and avoid deleting a new key lifecycle. Soft deletes/tombstones support audits and late events while requiring retention/TTL policies.

## 20. Pre-Deployment Checklist for Conditional Delete

1. Is it clearly documented whether the operation is **delete by ID** or **delete observed version only**?
2. Are document ID, CAS, authorization, and business rules distinguished?
3. Does the endpoint require `If-Match` when protecting the version the client saw?
4. Is strong ETag matching enforced without treating `If-Match: *` as version-specific?
5. Is the ETag safely encoded from the 64-bit CAS without precision loss?
6. After comparing ETags, does the final delete mutation still pass CAS?
7. In the SDK, is `removeOptions().cas(observed.cas())` used where required?
8. Do you avoid taking CAS from a new read to delete a body validated in an older read?
9. Has `repository.delete(entity)` been integration-tested with a stale entity?
10. Has `repository.deleteById(id)` been tested with a writer interleaving between read and delete?
11. Have `CouchbaseTemplate` remove overloads been checked against exact Javadoc/versions?
12. Does SQL++ `DELETE` have its own concurrency policy rather than assuming `@Version` applies?
13. Are CAS mismatch, not-found, TTL, permission, business conflict, and timeouts distinguished?
14. Are `204`/`404`/`409`/`412`/`428` and Problem Details standardized?
15. Do you avoid retrying stale `If-Match` DELETEs with the latest CAS?
16. Is there idempotency or an operation ID for repeated delete events and side effects?
17. Are stale delete events blocked from affecting documents recreated under the same ID?
18. Are transactions or state machines used when deletion depends on multiple documents?
19. Are soft delete, tombstone, retention, and restore policies defined for critical data?
20. Does an integration test verify **the newer document remains intact** when a stale delete is rejected?
21. Do reactive deletes handle error signals, cancellation, and timeouts cleanly?
22. Are dashboards tracking stale deletes, not-found, timeouts, duplicates, and hot keys?
23. Are dependency versions pinned and verified deletion contracts captured in the test suite?
24. Is tenant authorization checked prior to any resource access or response?

## References

- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `remove`, CAS, and mutation options.
- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): `@Id`, `@Version`, repositories, templates, and optimistic locking.
- [Spring Data Couchbase API Documentation](https://docs.spring.io/spring-data/couchbase/reference/api/java/): look up exact `delete`/`remove` overloads for your deployed dependency.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `DELETE` statements, query predicates, and metadata.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): atomicity when deletes/updates span multiple documents.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `DELETE`, strong `If-Match`, ETag, `412`, and idempotency.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error responses.

## Conclusion

**Deleting by document ID and deleting the exact viewed version are two different contracts.** In Spring Data Couchbase, `@Version` maps CAS for optimistic-locking-enabled entity paths, yet **you must never assume every `delete` overload or every SDK/SQL++ mutation checks CAS identically**. To protect users from stale deletes, the API must retain the version the client saw, verify `If-Match`, and issue a **CAS-conditional `remove` on the server**. For `repository.delete(entity)`, `deleteById(id)`, `CouchbaseTemplate`, or batch deletes, read the exact API contract and **prove behavior with integration tests where another writer mutates the document between read and delete**. Handle `204`/`404`/`409`/`412`/`428`, ambiguous timeouts, TTL, key reuse, authorization, multi-document transactions, and side-effect idempotency explicitly so deletes never destroy newer data.
