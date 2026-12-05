# `OptimisticLockingFailureException` and How to Respond to the Caller in Spring Data Couchbase

## 1. Context: A Write Conflict Is an Expected Outcome to Handle, Not Just a Technical Error

In Spring Data Couchbase, an entity may be read and updated concurrently by multiple requests or workers. **Optimistic locking** uses Couchbase **CAS (Compare-And-Swap)** to detect when the version a writer intends to overwrite has changed.

When using an entity annotated with `@Version` through a supported Spring Data path, an attempt by an older version to overwrite a newer version can raise an exception in the **`org.springframework.dao.OptimisticLockingFailureException`** family.

For example, two administrators concurrently edit a course:

```text
09:00   Admin A reads Course K, version=c0
09:00   Admin B reads Course K, version=c0
09:02   Admin A changes title and saves with c0
        -> success; document receives CAS c1
09:04   Admin B changes price from snapshot c0 and saves with c0
        -> conflict: current CAS is already c1
```

If the system ignored the conflict and used `upsert` or fetched the latest version to force-save B, B's write could overwrite the title A just changed. Therefore:

> **An optimistic locking failure signals that an assumption about data state is no longer true.** The application must decide whether the caller should reload, reconcile changes, retry in a controlled way, or receive a conflict response.

This article focuses on **how to classify, catch, translate, and respond to** optimistic locking errors across repository, service, REST API, and reactive layers — while clarifying when to choose HTTP `409 Conflict`, `412 Precondition Failed`, `428 Precondition Required`, or other status codes.

## 2. Understanding What Leads to `OptimisticLockingFailureException`

### 2.1. `@Version` Links the Entity to CAS

Couchbase manages a CAS token for each document version. When Spring Data Couchbase reads a document via supported mapping, that token is assigned to the version property:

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
    private String displayTitle;
    private int tuitionAmount;

    protected CourseDocument() {}

    public CourseDocument(String id, String tenantId,
                          String courseCode, String title, int tuitionAmount) {
        this.id = id;
        this.tenantId = tenantId;
        this.courseCode = courseCode;
        this.displayTitle = title;
        this.tuitionAmount = tuitionAmount;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getDisplayTitle() { return displayTitle; }
    public int getTuitionAmount() { return tuitionAmount; }
    public Long getVersion() { return version; }

    public void rename(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid course title");
        }
        this.displayTitle = title;
    }

    public void changeTuition(int amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Tuition amount cannot be negative");
        }
        this.tuitionAmount = amount;
    }
}
```

Here, `@Version` must be imported from **`org.springframework.data.annotation.Version`**. It maps Couchbase's CAS, **not an application-incremented revision counter** and not JPA's `@jakarta.persistence.Version`.

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CourseRepository
        extends CouchbaseRepository<CourseDocument, String> {
}
```

A new entity with `version == null` has no saved CAS yet. An entity loaded from the repository carries its version from Couchbase. When updating a loaded entity, the optimistic-locking-enabled mapping path uses that CAS as the write condition.

### 2.2. Two Copies with the Same CAS: Only the First Valid Update Writes

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Spring Data Repository
    participant C as Couchbase
    A->>R: findById(K)
    R->>C: get(K)
    C-->>A: body v0, CAS=c0
    B->>R: findById(K)
    R->>C: get(K)
    C-->>B: body v0, CAS=c0
    A->>R: save(entityA, version=c0)
    R->>C: replace(K, bodyA, CAS=c0)
    C-->>A: success, CAS=c1
    B->>R: save(entityB, version=c0)
    R->>C: replace(K, bodyB, CAS=c0)
    C-->>R: CAS mismatch
    R-->>B: OptimisticLockingFailureException
```

This diagram illustrates the typical error category; **the exact exception class depends on the API and library version**. The direct Couchbase Java SDK normally uses `CasMismatchException` for CAS mismatches on mutations, while Spring Data translates errors into Spring's exception hierarchy.

### 2.3. Why Is This Exception a Protective Mechanism?

If B were not rejected, the body from its stale snapshot could wipe out one or more of A's updates. Raising an optimistic locking failure at the right time preserves the newer version and delegates the **merge vs. overwrite** decision to the layer with full business context.

Distinguish carefully:

- **Write rejected due to version conflict:** the CAS-checked write was not applied to the current version.
- **HTTP request outcome unknown due to timeout:** you cannot infer whether the server committed or not.
- **Document deleted or TTL expired:** the document is no longer present to replace; this is not necessarily a CAS mismatch.
- **Insufficient access permissions:** not a version conflict.

Never collapse all of these cases into the same error code or the same retry policy.

## 3. Distinguishing Three Error Layers: Couchbase SDK, Spring Data, and API

An application typically spans these layers:

```text
HTTP Controller
      |
Application Service
      |
Spring Data Repository / CouchbaseTemplate
      |
Couchbase Java SDK and Couchbase Server
```

Errors at each layer share related semantics without necessarily sharing the same class.

| Source | Typical Error Type | Meaning |
| --- | --- | --- |
| Couchbase Java SDK, CAS mutation | `CasMismatchException` | CAS token sent by client no longer matches |
| Spring Data, optimistic locking | `OptimisticLockingFailureException` or subtype | Entity holding a stale version cannot be saved |
| Couchbase Java SDK, create document | `DocumentExistsException` | Target document ID already exists |
| Couchbase Java SDK, update/delete | `DocumentNotFoundException` | Document no longer exists at target key |
| Conditional HTTP API with `If-Match` | `412 Precondition Failed` | Version supplied as precondition by client no longer matches |
| Command API without HTTP precondition | `409 Conflict` | Cannot complete because current state conflicts with intent |
| API requiring `If-Match` when omitted | `428 Precondition Required` | Client must supply a version precondition |

**Note:** This is a semantic correlation table, **not a mandatory one-to-one mapping from every exception to a status code**. An exception from a repository may be translated into a domain error by the application service before reaching the controller. Choosing `409` vs. `412` depends on **whether the HTTP contract requires a specific version precondition**.

### 3.1. `OptimisticLockingFailureException` Belongs to Spring DAO

Key import:

```java
import org.springframework.dao.OptimisticLockingFailureException;
```

This is an exception in the Spring DAO hierarchy. Different versions and operational paths may use subtypes or different translations. When handling it at the service/REST boundary, catch a type suited to your chosen execution path and verify the actual thrown exception with integration tests.

Do not assume every `save` failure is optimistic locking. For example, having an existing `@Id` with `@Version == null` routes versioned `save` into **insert**, producing a duplicate-key error rather than a stale CAS error. Nor do SQL++ `UPDATE` statements or direct SDK `upsert` calls inspect `@Version`.

## 4. Which HTTP Status Code Should You Return on Conflict?

A well-designed API should not return a generic `500 Internal Server Error` for every optimistic locking conflict. Conflicts happen during normal concurrency, and callers can take clear recovery actions.

### 4.1. Decision Table

| API Situation | Typically Appropriate Response | Suggested Caller Action |
| --- | --- | --- |
| Client sent `If-Match` representing a stale version | **412 Precondition Failed** | Re-GET, compare changes, resend with new precondition if still desired |
| Client omitted `If-Match` on an endpoint requiring it | **428 Precondition Required** | GET the resource and include `If-Match` |
| Internal RMW command hit CAS conflict without client precondition | **409 Conflict** | Safe retry or ask user to resolve, per business rules |
| Two creates target the same key and overwrite is forbidden | **409 Conflict** (or other create contract) | Check ID/intent; do not blindly upsert |
| Insufficient quantity after reloading | **409 Conflict** or documented domain error | Adjust request / choose another option |
| Document deleted / TTL expired | **404 Not Found** or dedicated lifecycle rule | Do not auto-recreate when update-only |
| Invalid request payload | **400 Bad Request** or **422 Unprocessable Content** per contract | Fix input data |
| Invalid token or access rights | **401`/`403` per auth mechanism | Authenticate or request permission; do not leak data |
| Couchbase temporarily unavailable | **503 Service Unavailable** or appropriate infra error | Retry with backoff and idempotency per policy |
| Write timed out, commit unknown | Transient error per API; **do not assume uncommitted** | Reconcile via operation ID / re-read before replaying effects |

These are **API design recommendations**, not rules enforced by Couchbase itself. The application layer needs to know which command a request is executing, whether the client sent a version precondition, and whether automatic retries are permitted.

### 4.2. How Do `409 Conflict` and `412 Precondition Failed` Differ?

**409 Conflict** indicates the request clashes with the resource's current state under application rules — for example, a worker tries to transition an enrollment from `CANCELLED` to `ACTIVE` when the current state forbids it.

**412 Precondition Failed** applies when an **HTTP precondition** such as `If-Match` is not met — for example, the browser says "only update if the resource is still the version I saw when opening the page", and the resource has since changed.

For an endpoint requiring `If-Match`:

- Mismatch right at check time: return **412**.
- Matched at check time, then another writer intervened before save: **a CAS mismatch may also be translated to 412** under that contract, because the client's version precondition was no longer true at write time.
- Precondition matched, yet business logic rejects due to invalid state: return **409** with a specific domain error code.

Never turn a 412 conflict into 500 just because the underlying exception came from the database.

### 4.3. When to Use `428 Precondition Required`?

When a PUT/PATCH endpoint requires clients to send a version precondition, a missing `If-Match` header should be rejected explicitly:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
```

This prevents older clients from submitting stale form data unaware that versioning is required. Conversely, if an endpoint is intentionally designed for unconditional updates, do not enforce 428 on every request.

## 5. Returning Structured Errors via Problem Details

A response containing only `"OptimisticLockingFailureException"` is unhelpful to users and may expose internal details. Return a stable message, a machine-readable error code, and actionable guidance.

Example for `409`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
```

```json
{
  "type": "about:blank",
  "title": "Data has changed",
  "status": 409,
  "detail": "The document was updated by another request. Please reload before saving.",
  "code": "DOCUMENT_VERSION_CONFLICT"
}
```

Example for `412`:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
```

```json
{
  "type": "about:blank",
  "title": "Version no longer valid",
  "status": 412,
  "detail": "The viewed version is no longer the current version of the document.",
  "code": "STALE_RESOURCE_VERSION"
}
```

`type`, `title`, `status`, and `detail` belong to HTTP Problem Details; `code` is an application-defined extension. Never put stack traces, cluster details, secret bucket/collection names, or another tenant's payload into `detail`.

### 5.1. A Good Response Helps the Caller Decide

Clients can rely on:

- **HTTP status:** distinguishes conflict, version precondition failure, auth errors, or infrastructure failures.
- **Stable `code`:** such as `STALE_RESOURCE_VERSION` or `OUT_OF_STOCK` to drive UI flows.
- **Clear message:** tells users to reload or compare changes.
- **Correlation/request ID:** helps operations trace logs; ensure the value conforms to security policy.
- **New version details:** include only if the caller is authorized to read and the API genuinely needs it; embedding the new snapshot in errors is not mandatory.

There is no need to expose the raw 64-bit numeric CAS in the error body. CAS is not a secret, yet unnecessarily leaking internal metadata complicates the contract and increases information exposure.

## 6. REST Controller Advice: Centralized Handling of Optimistic Locking Errors

With Spring Framework 6 / Spring Boot 3, you can use `ProblemDetail` and `@RestControllerAdvice`. The example below separates general optimistic locking conflicts from API precondition failures.

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiConflictExceptionHandler {

    @ExceptionHandler(OptimisticLockingFailureException.class)
    public ResponseEntity<ProblemDetail> optimisticConflict(
            OptimisticLockingFailureException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "The document was modified concurrently. Please reload and retry when appropriate.");
        problem.setTitle("Data has changed");
        problem.setProperty("code", "DOCUMENT_VERSION_CONFLICT");

        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

    @ExceptionHandler(StaleResourceVersionException.class)
    public ResponseEntity<ProblemDetail> stalePrecondition(
            StaleResourceVersionException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.PRECONDITION_FAILED,
            "The document version supplied by the caller is no longer valid.");
        problem.setTitle("Version precondition failed");
        problem.setProperty("code", "STALE_RESOURCE_VERSION");

        return ResponseEntity.status(HttpStatus.PRECONDITION_FAILED)
            .body(problem);
    }

    @ExceptionHandler(VersionRequiredException.class)
    public ResponseEntity<ProblemDetail> missingPrecondition(
            VersionRequiredException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.PRECONDITION_REQUIRED,
            "Update request must include If-Match from a prior read.");
        problem.setTitle("Missing version precondition");
        problem.setProperty("code", "VERSION_PRECONDITION_REQUIRED");

        return ResponseEntity.status(HttpStatus.PRECONDITION_REQUIRED)
            .body(problem);
    }
}

class StaleResourceVersionException extends RuntimeException {
    StaleResourceVersionException() {
        super("Stale version");
    }
}

class VersionRequiredException extends RuntimeException {
    VersionRequiredException() {
        super("Missing If-Match");
    }
}
```

This handler shows **two distinct response paths**:

1. If `OptimisticLockingFailureException` reaches the general handler, return **409**.
2. If a service is executing an endpoint requiring `If-Match`, the service can translate the version failure into **`StaleResourceVersionException`** so the handler returns **412**.

Do not let generic advice guess whether the client sent `If-Match` by inspecting exception message strings. The application layer must know which contract is being executed.

**The domain exception classes in the snippet are illustrative only.** Real applications can place them in a dedicated package, add sanitized `requestId`/logging, and define mapping rules for `404`, `400`, and `503`.

### 6.1. Do Not Catch Too Broadly

Anti-pattern:

```java
try {
    repository.save(entity);
} catch (Exception ex) {
    throw new RuntimeException("Save failed, please try again");
}
```

This lumps normal concurrency conflicts together with network failures, missing permissions, invalid data, and program bugs. If an outer handler turns that into `500`, the client has no idea whether to reload or fix input.

Instead:

- Catch **expected exception types** at the right boundary.
- Preserve the cause exception so internal logs can diagnose it.
- Translate to domain errors when request context is needed.
- Let unknown failures flow through appropriate 5xx/infrastructure handling.
- Never turn every error into an automatic retry.

## 7. Read–Modify–Write Service: Translating Errors by Semantics

A simple service renaming a course based on the latest version:

```java
import java.util.NoSuchElementException;
import org.springframework.dao.OptimisticLockingFailureException;

public final class CourseService {
    private final CourseRepository repository;

    public CourseService(CourseRepository repository) {
        this.repository = repository;
    }

    public CourseDocument renameOnLatest(
            String authorizedDocumentId,
            String title) {

        CourseDocument loaded = repository.findById(
            authorizedDocumentId
        ).orElseThrow(() -> new NoSuchElementException("Course not found"));

        // Example assumes the calling layer already verified permission for the course's tenant.
        loaded.rename(title);

        try {
            return repository.save(loaded);
        } catch (OptimisticLockingFailureException conflict) {
            // For endpoints not using If-Match:
            // allow the shared advice to return 409 Conflict.
            throw conflict;
        }
    }
}
```

The `catch ... throw conflict` itself can be omitted if the service needs no extra logging or metrics. It is written out here to highlight **never using a stale entity for an unconditional overwrite**.

This represents **a single attempt** from the latest state within the request. It catches a writer interleaving between `findById` and `save`, yet **does not protect** the version a user opened earlier in a UI.

### 7.1. Why Can a Request Have a "Valid CAS" Yet Still Overwrite an Old Form?

```text
09:00: Client GET Course, receives version c0
09:05: Another admin saves version c1
09:30: Client PUTs payload built from version c0
09:30: Service reads latest c1 then writes with c1
        -> can succeed even though the user never saw c1
```

Here, CAS protects only the **09:30 read-to-write** window. Because the request did not carry the token of `c0` that the user actually saw, the server has no way of knowing the client is submitting from a stale snapshot.

To prevent lost updates from UIs, the API needs a **conditional write** contract.

## 8. `ETag`/`If-Match`: Returning `412` for the Version the Client Viewed

An API can return an **`ETag`** representing the document version on GET, then require PUT/PATCH to send it back via **`If-Match`**.

```http
GET /api/courses/course::acme::java-101

HTTP/1.1 200 OK
ETag: "cas-2f9a"
Content-Type: application/json

{"courseId":"java-101","displayTitle":"Java Fundamentals"}
```

The client sends:

```http
PUT /api/courses/course::acme::java-101/title
If-Match: "cas-2f9a"
Content-Type: application/json

{"displayTitle":"Java Basics"}
```

The ETag above is a **format illustration**, not a real CAS from a cluster. In implementation, encode the 64-bit CAS into a **stable opaque string**; avoid passing it through JavaScript numbers that can lose precision. The URL example uses the document ID directly to match the controller's `id` parameter; production APIs can use a public code and resolve it to the document ID under the authenticated tenant, preventing callers from dictating key namespaces.

A sound sequence:

1. Authenticate the caller and determine the allowed tenant and document ID.
2. Verify `If-Match` is present, syntactically valid, and supported.
3. Read the current entity along with its CAS.
4. Compare the current ETag with the token sent by the client.
5. On mismatch, return **412** without mutating data.
6. On match, apply business changes onto the newly read entity.
7. Call `save` with that entity's CAS.
8. If another writer intervenes before step 7 and triggers `OptimisticLockingFailureException`, return **412** under the same contract.
9. On successful save, return the new ETag for the newly saved version.

### 8.1. Why Still Use CAS Even After Checking `If-Match`?

Because a race window still exists:

```text
T0: Server reads c0; client's If-Match is c0 -> match
T1: Another worker writes document -> CAS changes to c1
T2: Server saves based on c0
```

If step T2 omits CAS, the check at T0 becomes meaningless: a worker can slip in **after the version comparison and before the write**. Spring Data's `@Version` blocks that stale save whenever the save path supports optimistic locking.

### 8.2. A Simplified ETag Codec for 64-bit CAS

The code below defines an API that **supports only a single strong ETag** in `If-Match`, without tag lists or `*`. In full HTTP semantics, `If-Match` can hold multiple tags; if you need to support that, use a proper parser instead of simplified string matching.

```java
import java.util.regex.Pattern;

public final class CasEtags {
    private static final Pattern SINGLE_STRONG_TAG =
        Pattern.compile("\"cas-[0-9a-f]{1,16}\"");

    private CasEtags() {}

    public static String encode(Long cas) {
        if (cas == null) {
            throw new IllegalStateException("Document does not have a saved CAS yet");
        }

        return "\"cas-" + Long.toUnsignedString(cas.longValue(), 16) + "\"";
    }

    public static boolean isSupportedIfMatch(String header) {
        return header != null && SINGLE_STRONG_TAG.matcher(header).matches();
    }

    public static boolean matches(String header, Long currentCas) {
        return isSupportedIfMatch(header)
            && encode(currentCas).equals(header);
    }
}
```

Never infer numeric growth or ordering from CAS. `Long.toUnsignedString(..., 16)` preserves the **64-bit bit-pattern** as text. If the API changes response representations, the ETag must also adhere to HTTP semantics for the chosen representation.

**Security warning:** An ETag is not an authentication credential. Knowing an ETag does not grant permission to edit a document. Always verify tenant/resource authorization before using a token to read or write.

### 8.3. Service Returning 412 Even When Conflict Occurs Between Check and Save

```java
import java.util.NoSuchElementException;
import org.springframework.dao.OptimisticLockingFailureException;

public final class ConditionalCourseService {
    private final CourseRepository repository;

    public ConditionalCourseService(CourseRepository repository) {
        this.repository = repository;
    }

    public CourseDocument renameIfUnchanged(
            String authorizedDocumentId,
            String ifMatch,
            String title) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new VersionRequiredException();
        }

        if (!CasEtags.isSupportedIfMatch(ifMatch)) {
            throw new IllegalArgumentException(
                "If-Match is not in a format supported by the API");
        }

        CourseDocument current = repository.findById(
            authorizedDocumentId
        ).orElseThrow(() -> new NoSuchElementException("Course does not exist"));

        // Operation permissions must be checked against current's tenant.
        if (!CasEtags.matches(ifMatch, current.getVersion())) {
            throw new StaleResourceVersionException();
        }

        current.rename(title);

        try {
            return repository.save(current);
        } catch (OptimisticLockingFailureException conflict) {
            // Another writer wrote after the If-Match check.
            throw new StaleResourceVersionException();
        }
    }
}
```

This service illustrates concurrency logic and assumes `authorizedDocumentId` has already passed authentication/authorization; in production, verify permissions before reading/exposing outcomes or apply an appropriate masking policy. `IllegalArgumentException` needs an input-error handler such as `400 Bad Request`; `NoSuchElementException` needs a `404` contract or suitable handling.

### 8.4. Controller Returning the New ETag After Saving

A minimal controller using an initialized service:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/courses")
public class CourseController {
    private final ConditionalCourseService service;

    public CourseController(ConditionalCourseService service) {
        this.service = service;
    }

    @PutMapping("/{id}/title")
    public ResponseEntity<CourseTitleResponse> rename(
            @PathVariable String id,
            @RequestHeader(name = HttpHeaders.IF_MATCH, required = false)
            String ifMatch,
            @RequestBody RenameTitleRequest body) {

        CourseDocument saved =
            service.renameIfUnchanged(id, ifMatch, body.title());

        return ResponseEntity.ok()
            .header(HttpHeaders.ETAG, CasEtags.encode(saved.getVersion()))
            .body(new CourseTitleResponse(
                saved.getId(), saved.getDisplayTitle()));
    }

    public record RenameTitleRequest(String title) {}
    public record CourseTitleResponse(String id, String title) {}
}
```

This is a **conditional endpoint pattern**; production needs a GET service returning the ETag, tenant controls, validation, and full error handlers. Adding controller code does not eliminate the need to verify mapping/version behavior in integration tests.

Sending `If-Match` on a dedicated title-update endpoint is a contract choice; the endpoint can be PUT or PATCH provided its semantics are clearly defined.

## 9. Why Can't Every Optimistic Conflict Be Solved by Retrying?

An update from a stale snapshot may carry an **intent that is no longer valid**. After a conflict, simply re-reading and applying the same payload can break invariants.

### 9.1. Cases Where You Should Return a Conflict to the User

Two administrators concurrently adjust **tuition**:

```text
Current course: tuition = 1,000,000
A proposes 900,000
B proposes 800,000
A saves first -> 900,000
B saves from stale snapshot -> conflict
```

If the server silently reads the new price and force-writes `800,000`, A's intent is overwritten without B ever knowing. For UIs editing critical data, return **412/409 with reload instructions** so B can decide whether to lower `900,000` to `800,000`.

### 9.2. Cases Where Retrying Inside the Service Can Work

A worker processes a command **defined as safe to reapply** onto the latest state — for example, adding a tag to a tag set, where it can re-read and add the tag only if absent according to business rules.

Correct retry:

```text
Read latest version + CAS
   -> recheck preconditions/authorization
   -> compute changes from the new version
   -> save with CAS
   -> if conflict, may retry within bounds
```

Wrong retry:

```text
Read body v0 + CAS c0
   -> save with c0 -> conflict
   -> save same body v0, CAS c0 again
   -> conflict / or swap to upsert to force write
```

Never replace `save(staleEntity)` with `upsert` to "fix the error", because that disables optimistic locking.

### 9.3. Bounded Retry

```java
import org.springframework.dao.OptimisticLockingFailureException;

public CourseDocument renameWithBoundedRetry(
        String authorizedDocumentId,
        String nextTitle) {

    final int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        CourseDocument fresh = repository.findById(
            authorizedDocumentId
        ).orElseThrow();

        // Only suitable if business rules permit applying onto the latest version.
        fresh.rename(nextTitle);

        try {
            return repository.save(fresh);
        } catch (OptimisticLockingFailureException conflict) {
            if (attempt == maxAttempts) {
                throw conflict;
            }
            // Production: consider backoff/jitter and time bounds.
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
```

This assumes it sits inside a service with a `repository` field. It only **illustrates retrying a command that does not enforce `If-Match` for an old snapshot**. Never drop this function into an API that promises "never overwrite when an old form is submitted", because the retry bypasses the version the client viewed.

Nor should you use this retry loop verbatim for deducting money, adding points, sending emails, or creating orders. Those use cases require dedicated idempotency and invariant checks.

## 10. Retrying After a Timeout Differs from Retrying After a CAS Conflict

A CAS mismatch shows the server rejected the write because the version no longer matched. A **timeout** does not tell you whether the mutation succeeded or failed:

```text
T0: Client sends replace with CAS c0
T1: Couchbase may write successfully, assigning CAS c1
T2: Response lost in transit
T3: Client receives timeout
```

If the client immediately retries with a new ID or repeats external side effects, it can duplicate data. If it retries with the same CAS `c0`, it can hit a mismatch precisely because **the earlier write actually succeeded**.

How to handle uncertain outcomes:

1. Keep a stable **business operation ID / idempotency key**.
2. Query durable state to determine whether the previous mutation was applied.
3. Compare data and business markers rather than relying solely on CAS having changed.
4. Re-execute only unfinished work when confirmed safe.
5. For payments, emails, or external events, use dedicated idempotency or outbox/reconciliation.

**Never infer "CAS mismatch after a timeout means the original request failed"**, nor infer "the document matches my payload, so my request must have written it" if multiple writers can produce identical payloads.

## 11. Avoiding Confusion Between Optimistic Conflicts and Other Errors

A handler should separate root causes:

| Situation | Likely Error / Symptom | What Not to Do |
| --- | --- | --- |
| Entity holds stale CAS | `OptimisticLockingFailureException` | Blindly `upsert` to force the write |
| SDK `replace` uses stale CAS | `CasMismatchException` | Retry infinitely with old snapshot |
| Document deleted / expired | `DocumentNotFoundException` or mapped error | Recreate automatically when update-only |
| New entity whose ID already exists | `DocumentExistsException` or Spring equivalent | Treat as stale update and blindly replace |
| Timeout with unknown commit | Timeout exception | Assume it was not written |
| Wrong tenant or scope | Permission / not-found | Escalate privileges or probe other tenant keys |
| Invalid business transition | Domain error like `CANNOT_REOPEN_CANCELLED_ORDER` | Re-call `save` without changing state |
| Transaction conflict | Transaction abort/retry per API | Use single-document CAS to infer whole transaction |
| Malformed data | Validation error | Retry as a concurrency conflict |

**Never base logic solely on exception message text**; use exception classes, data-access layer contracts, and request context. If mixing Spring Data and direct SDK calls, provide proper error translation for each write path.

### 11.1. `@Version` Does Not Automatically Protect Every Writer

If another service calls:

```java
collection.upsert(documentId, jsonBody);
```

the direct Couchbase Java SDK does not inspect `@Version` on this service's Java entity. It can overwrite the document and produce a new CAS; an in-flight Spring Data request holding the old CAS will hit an optimistic conflict, yet the direct `upsert` **is not blocked by the annotation**.

Likewise, a SQL++ `UPDATE` statement does not automatically inject a version predicate just because an application entity carries `@Version`.

Therefore, inventory every write path: repositories, `CouchbaseTemplate`, KV SDK, SQL++, background jobs, migrations, and reactive APIs.

## 12. Reactive API: Propagate Errors to Callers Without Hiding the Cause

With `ReactiveCouchbaseRepository`, an optimistic locking failure propagates as an **error signal** in the publisher rather than an exception thrown synchronously when constructing the `Mono`.

```java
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

    public Mono<CourseDocument> renameOnce(String id, String title) {
        return repository.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Course does not exist")))
            .flatMap(course -> {
                course.rename(title);
                return repository.save(course);
            });
    }
}
```

This example focuses strictly on the read–modify–write pipeline; production must distinguish not-found from validation errors and enforce tenant authorization.

### 12.1. Mapping Errors by Type in Reactor

```java
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;

public Mono<CourseDocument> renameWithDomainError(
        String id, String title) {

    return repository.findById(id)
        .switchIfEmpty(Mono.error(
            new IllegalArgumentException("Course does not exist")))
        .flatMap(course -> {
            course.rename(title);
            return repository.save(course);
        })
        .onErrorMap(
            OptimisticLockingFailureException.class,
            error -> new ConcurrentCourseUpdateException(error));
}

class ConcurrentCourseUpdateException extends RuntimeException {
    ConcurrentCourseUpdateException(Throwable cause) {
        super("Course was modified concurrently", cause);
    }
}
```

A `@RestControllerAdvice` can map `ConcurrentCourseUpdateException` to `409`; for endpoints requiring `If-Match`, map it to `412` per contract.

Avoid patterns like:

```java
.onErrorResume(error -> repository.save(staleEntity))
```

when that reuses a stale entity/version. A new subscription can replay the pipeline; carefully control which segments retry and which side effects might re-run.

### 12.2. Retry Scope in Reactive Pipelines Matters

Wrapping only `save(staleEntity)` in a retry keeps reusing the old CAS. Wrapping **the entire `findById` → process → `save`** sequence fetches a fresh CAS, yet still requires rechecking business preconditions and idempotency.

If the API enforces user-supplied `If-Match`, **never auto-retry by accepting the newer CAS**. The caller needs to know the version they edited has changed.

## 13. `CouchbaseTemplate` and Spring Data Repositories: Verify the Actual Exception Path

Repositories and `CouchbaseTemplate` belong to the same Spring Data ecosystem, yet not every template operation shares identical semantics:

- **Repository `save` on a `@Version` entity:** supported mapping paths use CAS and raise optimistic locking failures when stale.
- **Template entity operations:** may support CAS/optimistic locking depending on the method; check the exact overload and version.
- **Direct SDK `replace(..., cas=...)`:** reports via SDK exceptions such as `CasMismatchException`.
- **Unconditional SDK `upsert`:** does not trigger Spring Data optimistic locking.
- **SQL++ `UPDATE`:** needs its own concurrent update policy; it does not inherit `@Version`.

In particular, an entity with `version == null` and an entity with a stale CAS **are not in the same state**. Under documented Couchbase `save` paths, `null`/`0` routes to **insert**, whereas an assigned version routes to **replace**. If a new entity collides with an existing key, the error may be a **duplicate key** error rather than an optimistic conflict.

Never write a handler that turns every `DocumentExistsException` into "document modified concurrently" without considering creation semantics.

## 14. CAS, TTL, and Missing Documents

A document with a TTL can disappear after the service reads it and before it writes:

```text
T0: findById(K) -> body, CAS=c0
T1: K expires
T2: save(entity c0) -> may hit not-found/optimistic failure depending on API path
```

Clarify:

1. Is this document allowed to expire, or is it primary permanent data?
2. Is an update-only API allowed to recreate the document if it vanished?
3. If recreated under the same ID, does it still represent the same business identity?
4. Could stale jobs or clients still send mutations to an expired document?

**Do not** reset `version` to `null` to turn an update into an insert unless a **business-approved** recreation workflow with idempotency control explicitly allows it.

When a CAS `replace` succeeds, also inspect the operation's expiry and durability policy separately. CAS protects only the version; it does not promise TTL was preserved or that the mutation replicated to nodes per desired durability.

## 15. Multi-Document Conflicts Are Not Solved by an Exception Handler

Suppose course registration requires updating:

```text
course-capacity::acme::java-101.remainingSeats -= 1
enrollment::acme::enr-901 = created
```

CAS on the capacity document protects decrementing seats against lost updates, but cannot guarantee the enrollment document is created **in the same commit**. If creating the enrollment fails, state is left halfway done.

When multiple documents require atomicity, consider **Couchbase distributed ACID transactions** for supported operations and collections, or a stateful workflow with compensation. If emails or payments are involved, Couchbase transactions **do not** automatically cover those external side effects.

Returning an HTTP `409` communicates a conflict, yet **does not fix inconsistent data**. The application must enforce data integrity before returning an error code to the caller.

### 15.1. Conflicts Are Not Deadlocks or Write Skew

- **Lost update:** a writer overwrites an older version of the same document; CAS detects this.
- **Write skew:** two transactions read a cross-document invariant and modify different documents, potentially breaking the invariant even though every single document's CAS matched.
- **Hot document:** many writers contend on one key, causing high CAS conflict rates; contention reduction may be needed.
- **Multi-document transaction failure:** handle per the transaction API's retry/commit contract.

Never try to solve every category of failure by cranking the CAS retry limit up indefinitely.

## 16. User Experience During Version Conflicts

A purely technical "409" error is not enough. The UI should support intentional recovery flows.

### 16.1. Document Editing Pages

Upon receiving `412`, the UI can:

1. Preserve the user's unsaved form input in local UI memory.
2. Fetch the latest version if authorized to read.
3. Highlight differences between **what the user saw**, **the current server version**, and **what they want to save**.
4. Let the user adjust their edits and submit a new request with the new ETag.
5. Never silently resubmit the old payload with the new ETag without explicit confirmation or clear merge rules.

Example user message:

> This course was updated by someone else. Your edits are still preserved; please review the latest version before saving.

There is no need to expose "CAS mismatch" or Java exception class names to end users.

### 16.2. Mobile / Offline Clients

An offline app may hold a local copy for hours or days. Conflicts are normal operations, not system outages.

Design for:

- Storing the version token alongside offline cached data.
- Publishing merge policies per entity type.
- Queuing granular field-level intents when safe rather than sending stale full snapshots.
- Supporting conflict resolution when two users edit the same field.
- Using operation IDs / idempotency for create commands when reconnecting.

### 16.3. Backend Workers

An event-processing worker has no human user to inspect a 409. Instead:

- Classify whether the event can be safely reapplied onto newer state.
- Retry within bounds using backoff/jitter when valid.
- Route irreconcilable events to a dead-letter queue or manual review queue.
- Ensure stale events never move business state backward.
- Separate normal contention conflicts from payload or permission errors.

## 17. Testing Behavior from Repository to HTTP

Good tests prove both **data correctness** and **contract-compliant status codes**.

### 17.1. Stale Entity Integration Test

The test below is illustrative; a real fixture must inject the repository, seed clean data, and clean up afterward.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class CourseOptimisticLockingTest {

    private CourseRepository repository;

    @Test
    void staleSnapshotMustNotOverwrite() {
        String id = "course::test::java-101";

        repository.save(new CourseDocument(
            id, "test", "java-101", "Java Fundamentals", 900000));

        CourseDocument a = repository.findById(id).orElseThrow();
        CourseDocument b = repository.findById(id).orElseThrow();

        assertEquals(a.getVersion(), b.getVersion());

        a.rename("Java Basics");
        repository.save(a);

        b.changeTuition(800000);

        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(b));

        CourseDocument current =
            repository.findById(id).orElseThrow();

        assertEquals("Java Basics", current.getDisplayTitle());
        assertEquals(900000, current.getTuitionAmount());
    }
}
```

Both A and B must be read **before** A writes; if B reads after A saves, B gets the new CAS and no stale snapshot is created.

### 17.2. Testing HTTP Responses with `If-Match`

An API test scenario:

1. GET Course, receiving body and ETag `E0`.
2. Update the same document via another writer so CAS changes to `E1`.
3. PUT with `If-Match: E0` and the stale payload.
4. Expect **412**, with error body containing `code=STALE_RESOURCE_VERSION`.
5. GET again and verify the second writer's data **was not overwritten**.
6. PUT with `If-Match: E1` and the user-adjusted payload.
7. Expect success and a new ETag.

If `If-Match` is omitted on an endpoint requiring it, test **428**. If the token is malformed, test **400**. For command endpoints not using `If-Match`, verify optimistic conflicts map to **409** per policy.

### 17.3. Testing Races After the ETag Check

Do not test only ETags that are already stale before the service starts. Add a timing-controlled test:

```text
Request A: reads CAS c0, compares If-Match=c0 -> match
Request B: writes and commits -> CAS c1
Request A: saves entity carrying c0 -> OptimisticLockingFailureException
API A: returns 412, does not overwrite B
```

This proves that ETag comparison **and** CAS at mutation time work together to protect the request.

### 17.4. Recommended Test Matrix

| Test Case | Expectation |
| --- | --- |
| Two repository readers sharing CAS | Second writer does not overwrite |
| Stale `@Version` entity | Spring optimistic failure caught properly |
| SDK stale CAS | `CasMismatchException` classified accurately |
| Missing `If-Match` on required endpoint | `428` |
| Malformed `If-Match` | `400` or documented error |
| Stale `If-Match` | `412`, no mutation |
| Valid `If-Match` with race after check | `412`, stale request does not mutate |
| Domain conflict even when version matches | `409` or appropriate domain error |
| New entity colliding on ID | Duplicate error; does not become blind update |
| Document deleted / TTL expired | Classified not-found / optimistic failure |
| Timeout with unknown commit | Reconciled / idempotent |
| Retry of `save(staleEntity)` only | Test catches broken retry logic |
| Retry re-reads yet violates invariant | Must return business conflict |
| Reactive error signal | `onErrorMap`/handler preserves semantics |
| Another SQL++/SDK writer modifies document | Repository's stale snapshot is rejected |
| User lacks tenant permission | Never leaks another tenant's body or ETag |
| Multiple writers on one hot key | Retry limits and metrics verified |
| Multiple documents in workflow | Transaction/compensation verified |

### 17.5. Testing the Exception Handler with Spring MVC

When using MockMvc, assert on the error code and status rather than comparing the exact human-readable message character by character, since display wording may evolve:

```java
// MockMvc pseudocode; requires controller/service mocks and real test setup.
mockMvc.perform(
        put("/api/courses/course::acme::java-101/title")
            .header("If-Match", "\"cas-1a2b\"")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Java Basics\"}")
    )
    .andExpect(status().isPreconditionFailed())
    .andExpect(jsonPath("$.code").value("STALE_RESOURCE_VERSION"));
```

This is *pseudocode*; `"cas-1a2b"` merely illustrates a **syntactically valid** ETag under the hex codec in Section 8, not a CAS retrieved from a test database. Real tests should obtain the old ETag via a real GET, update the document through another writer, and resend the old token to prove **`412` occurs due to a stale version**, not malformed syntax.

## 18. Observability, Logging, and Operations

Optimistic locking conflicts are normal in concurrent systems, yet abnormally high rates degrade user experience and throughput.

Track at minimum:

- Counts of `OptimisticLockingFailureException` by operation and document type.
- Counts of `CasMismatchException` from direct SDK paths.
- Rates of HTTP `409`, `412`, and `428` per endpoint.
- Retried request counts, average attempt counts, and rate hitting max retries.
- Time between read and write: the wider the RMW window, the higher the conflict probability.
- Hot document keys receiving concentrated updates.
- Timeouts / ambiguous mutations requiring reconciliation.
- TTL/not-found errors and stale workers still targeting moved/expired documents.
- Rate of clients sending stale ETags or omitting `If-Match`.
- Unreconcilable conflicts routed to manual handling.

### 18.1. How to Log Both Usefully and Safely

Internal logs can capture:

```text
event=optimistic_lock_conflict
operation=course.rename
errorCode=DOCUMENT_VERSION_CONFLICT
tenantScope=<internal-approved-reference>
requestId=<correlation-id>
attempt=2
```

Never log raw bodies with sensitive data, credentials, payment fields, or stack traces in public responses. Avoid logging document IDs containing emails/PII unnecessarily; hash or redact per policy.

An occasional `409` is not necessarily an operational incident. Base alerts on **abnormal rates and real impact**, not single exception occurrences.

### 18.2. When Conflicts Spike, Change the Design Instead of Retrying Forever

If multiple workers repeatedly contend on one document:

- Shorten the window between read and write.
- Use sub-document operations or atomic counters when semantics fit.
- Split aggregates/hot keys if fields do not need to update in the same document.
- Queue/serialize mutations per document ID where feasible.
- Consider transactions for cross-document invariants.
- Add backoff and jitter to valid retries.
- Avoid external network calls between read and write when unnecessary.

Never rely solely on raising retry counts; that triggers retry storms and worsens contention.

## 19. Case Study Exercise: Editing a Course from Web and Mobile

A training platform stores:

```text
Document ID: course::acme::spring-data-couchbase
Title:       Spring Data Couchbase
Tuition:     990000
CAS:         c0
```

Three actors operate concurrently:

- Web Admin A calls GET at 09:00, receiving an ETag representing `c0`.
- Mobile Admin B calls GET at 09:00, also receiving `c0`.
- Worker C updates a metadata field via the SDK at 09:02.
- Web A sends PUT for `title` at 09:03 with `If-Match=c0`.
- Mobile B sends PUT for `tuition` at 09:05 **without sending `If-Match`**.

**Questions:**

1. Why must A's request not silently overwrite C's metadata just because A only wanted to edit `title`?
2. If the current CAS is no longer `c0`, what status code should an `If-Match`-enforcing API return?
3. If B's endpoint requires `If-Match`, what status code should B receive?
4. If SDK writer C uses an unconditional `upsert`, does the Course entity's `@Version` in Spring Data automatically guard C's write?
5. If A and B edit two independent fields, can they merge? What business preconditions must be checked?
6. If A's PUT response times out after a successful mutation, can you conclude A did not save?
7. Which metrics reveal that clients are holding stale data or that a document is too hot?

**Hints:** A must compare its viewed ETag against current CAS; on mismatch return `412`, preserving the newer data. Missing precondition from B can return `428` if required by the API. Direct SDK writers do not enforce Spring Data annotations unless they explicitly use CAS. Merging should occur only if business rules allow, after re-reading and protecting the new version on write. Timeouts require reconciliation instead of guessing. Monitor `409`/`412`/`428`, retry counts, RMW windows, and hot keys.

## 20. Pre-Production Checklist for Handling Optimistic Locking Errors

1. Does the entity use the right `@Version` from Spring Data, with repository/template configured properly?
2. Do you treat `OptimisticLockingFailureException` as a version conflict rather than every possible `save` error?
3. Do direct SDK paths catch/map `CasMismatchException` separately?
4. Are duplicate keys, document not-found, TTL expirations, and ambiguous timeouts distinguished?
5. Have endpoints explicitly chosen **`409` vs. `412`** depending on whether `If-Match` is used?
6. Do precondition-required APIs return `428` when the client omits the token?
7. Do Problem Details include stable error codes and actionable messages without leaking internals?
8. For form UIs, does the client preserve the ETag of **the version actually viewed**?
9. Does the server check the client token and still enforce CAS at mutation time to close the race window after comparison?
10. On `412`, does the UI keep the user's input and assist with reload/merge?
11. Do you avoid turning conflicts into `upsert` or manually editing `@Version`?
12. Do retries apply only to safe commands, re-reading and rechecking invariants?
13. Are retries bounded with backoff and metrics, avoiding duplicated non-DB side effects?
14. Do POST/non-idempotent commands use stable idempotency keys or operation IDs?
15. Are transactions or consistency workflows used when updating multiple documents?
16. Is tenant authorization verified before exposing state or ETags?
17. Are reactive error signals handled properly without resubscription duplicating effects?
18. Are there integration tests for two snapshots sharing CAS and HTTP `409`/`412`/`428` responses?
19. Are timeouts, deletes/TTL, interleaved SDK/SQL++ writers, and rollback/reconciliation tested?
20. Are dashboards tracking conflict rates, latency, hot keys, and client retry behavior?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): `@Version` mapping, repositories, templates, optimistic locking, and reactive operations.
- [Spring Data Commons Reference](https://docs.spring.io/spring-data/commons/reference/): entity lifecycle and optimistic locking.
- [Spring Framework — ProblemDetail](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): returning HTTP errors using Problem Details.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS, `replace`, mutation errors, and write options.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): handling atomicity across multiple documents in one business flow.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of `409 Conflict`, `412 Precondition Failed`, and `If-Match`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error format.

## Conclusion

**`OptimisticLockingFailureException` is the signal that protects data from being overwritten by a stale Couchbase version.** In Spring Data Couchbase, `@Version` maps CAS and allows entity save paths to catch conflicts when two writers read and edit the same document concurrently. Proper handling is neither swallowing the exception, manually incrementing CAS, nor forcing writes with `upsert`, but **responding according to the caller's contract**: `409 Conflict` for standard command conflicts, `412 Precondition Failed` when the client's `If-Match` no longer matches, and `428 Precondition Required` when the API requires a version token and the client omitted it. Retry only when business rules permit, always re-read and recheck conditions on the newer version, and add idempotency, transactions, TTL policies, concurrency tests, and operational observability where needed.
