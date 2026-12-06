# Mapping Data-Layer Optimistic Locking to HTTP Preconditions

> **Chapter:** Conditionals and Concurrency  
> **Module:** `INTEGRATION_API_REST` — learn REST API design grounded in resources, URIs, HTTP methods and status codes with clear data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

A REST API can validate input correctly, authenticate successfully, and return `200 OK`, yet still **lose another user's update**. The bug occurs when two clients read the same resource and later submit edits based on **two copies that are no longer consistent**.

At the data layer, **optimistic locking** solves this by writing only if the current version matches the version read earlier. At the HTTP boundary, **conditional requests** express the same intent: "Perform this change only if the resource representation still matches the condition I sent." This lesson shows how to connect both mechanisms into **one safe end-to-end contract**, from `GET` and `ETag`, through `If-Match`, to `UPDATE ... WHERE version = ?` or `@Version`, and returning appropriate status codes.

**Core message:** returning `412 Precondition Failed` properly is not enough if the server checks the ETag and then writes to the database non-atomically. Conversely, having `@Version` in an ORM does not automatically make the API compliant with HTTP semantics.

## Learning Objectives

After this lesson, you will be able to:

1. Explain lost updates, optimistic locking, version columns, ETags, and HTTP preconditions, distinguishing their roles.
2. Design the cycle `GET` → receive strong `ETag` → `PATCH/PUT/DELETE` with `If-Match` → database CAS → status response.
3. Choose `412` for failed preconditions, `428` for missing required preconditions, and `409` for business state conflicts, along with key contract nuances.
4. Map Spring Data JPA `@Version` or SQL compare-and-swap into HTTP validators without introducing race gaps.
5. Recognize limitations of `If-Match: *`, weak ETags, timestamp validators, HTTP methods, caching/content negotiation, and background job updates.
6. Handle deleted/recreated resources, multi-system updates, and client retries after timeouts.
7. Write OpenAPI specs, Problem Details, and integration/concurrency tests proving **zero lost updates**, not merely matching status codes.

## 1. Lost Update: The Problem to Solve

Suppose `/api/documents/42` currently contains:

```http
GET /api/documents/42 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-42-v7"

{
  "id": 42,
  "title": "Bản nháp",
  "body": "Nội dung ban đầu",
  "status": "DRAFT"
}
```

Clients A and B both receive version `v7`. A changes `title` to "Đã rà soát", while B edits the same field to "Đã chuẩn bị". If the backend follows "read row → set attributes → save" without version protection, the later edit can **overwrite** the earlier edit.

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant API as REST API
    participant DB as Database
    participant B as Client B

    A->>API: GET /documents/42
    API-->>A: 200, ETag "doc-42-v7"
    B->>API: GET /documents/42
    API-->>B: 200, ETag "doc-42-v7"

    A->>API: PATCH, If-Match: "doc-42-v7"
    API->>DB: UPDATE ... WHERE version=7
    DB-->>API: 1 row updated, version=8
    API-->>A: 204 No Content

    B->>API: PATCH, If-Match: "doc-42-v7"
    API->>DB: UPDATE ... WHERE version=7
    DB-->>API: 0 rows updated
    API-->>B: 412 Precondition Failed

    B->>API: GET /documents/42
    API-->>B: 200, ETag "doc-42-v8"
```

Instead of overwriting, B learns that its update precondition **no longer holds**. B must inspect the new state, decide whether to reconcile or cancel, and only then retry with the new ETag.

**Distinguishing three terms:**

- **Lost update:** a newer write unintentionally replaces data modified by another client.
- **Optimistic locking:** allows readers to proceed without long-held locks, checking version **at commit/write time**; on mismatch, one side fails.
- **HTTP conditional request:** client sends headers expressing a condition on **the current representation of the request target**; the server performs the operation only if the precondition evaluates true.

An optimistic locking failure is an **expected outcome under contention**, not necessarily a server bug. A bug occurs when a conflict that should have been detected instead overwrites data or misreports status to the client.

## 2. Two Layers of the Same Contract

| Component | Semantics | Example | What It **Does Not Guarantee Alone** |
| --- | --- | --- | --- |
| **Database version** | Marker indicating whether data was updated since read. | `documents.version = 7`. | HTTP clients do not automatically know versions or comparison rules. |
| **Optimistic CAS** | Writes only if the database version condition still holds. | `UPDATE ... WHERE id=42 AND version=7`. | Does not define HTTP status codes or headers for clients. |
| **ETag** | Validator of the **selected representation** of an HTTP resource. | `ETag: "doc-42-v7"`. | Does not automatically check or block writes. |
| **If-Match** | Precondition: execute only when current ETag strongly matches a supplied tag. | `If-Match: "doc-42-v7"`. | Cannot replace atomic DB writes. |
| **412** | A supplied precondition evaluated to false. | Client sends stale tag. | Does not explain domain causes beyond the precondition. |
| **428** | Server requires an appropriate precondition, and client omitted it. | Missing `If-Match` on a mandatory API. | Not a generic code for missing JSON fields. |

When designing, establish a **consistent mapping rule**:

```text
GET Representation          HTTP Conditional Write           Database
-----------------------     ---------------------------      ---------------------
document(id=42, version=7)  If-Match: "doc-42-v7"            WHERE id=42 AND version=7
document(id=42, version=8)  If-Match: "doc-42-v8"            WHERE id=42 AND version=8
```

Here ETag uses `version` **only if** the server ensures every change affecting the representation updates `version`, and the token truly satisfies **strong validator** requirements. Do not treat "ETag equals version number" as universal truth for every endpoint, content variant, or cache setup.

## 3. ETag Is a Representation Validator, Not Merely an ORM Field

Per HTTP semantics, `ETag` is an **entity-tag** formatted as a double-quoted string. Example:

```http
ETag: "doc-42-v7"
ETag: W/"doc-42-v7"
```

The first line is a **strong ETag**; the second is a **weak ETag** (prefixed with `W/`).

### 3.1 Strong ETags Fit If-Match

`If-Match` uses **strong comparison**. If the current ETag is `"doc-42-v7"`, header `If-Match: W/"doc-42-v7"` **does not strongly match**, even though the quoted text is identical. An API preventing lost updates should emit reliable strong ETags and require clients to send them back.

Clients should treat ETags as **opaque tokens**:

- Store verbatim `"doc-42-v7"`, including double quotes.
- Return verbatim in `If-Match`.
- Never guess `"v8"` is the next version or alter the string to force success.
- Never reuse tags from another resource or a representation not equivalent to the request target.

### 3.2 When Can a Version Generate a Strong ETag?

A simple mapping is:

```text
ETag = quoted("doc-" + documentId + "-v" + documentVersion)
```

It protects content only under these conditions:

1. **Every write path** modifying meaningful representation data **increments version**: web APIs, background jobs, batches, direct SQL, and other services.
2. Versions are never reused for **different content** within the validator's scope. If an ID can be deleted, recreated, and reset to version 1, include an **incarnation/generation identifier** or non-colliding token design.
3. No dynamic/computed external fields alter the body while the token stays unchanged, e.g., per-request `lastViewedAt`, user name joined from another table, or personalized representations.
4. Content negotiation, encodings, or other variants producing **different representation data** receive matching validators. ETag must reflect the exact selected representation, not just one table row.
5. Clients never rely on the token as authorization or decode secrets from it.

If those guarantees cannot hold, derive strong ETags from **normalized bytes of the selected representation** or use a composite generation key/version. The trade-off is hashing overhead, so design carefully to avoid excessive cost.

### 3.3 HTTP Caching and Data Versioning Have Distinct Goals

- `If-None-Match` on `GET` is a **cache revalidation** mechanism typically yielding `304 Not Modified` when validators match per applicable rules.
- `If-Match` on mutating requests is a **conditional write control** mechanism.
- `@Version` guards writes inside the ORM/database.

The same token can serve both conditional reads and conditional writes when meeting both sets of semantics; yet the three mechanisms retain **distinct responsibilities**.

## 4. Defining the HTTP Cycle: GET → If-Match → PATCH

### Step 1 — Client Reads the Resource

```http
GET /api/documents/42 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-42-v7"
Cache-Control: private, no-store

{"id":42,"title":"Bản nháp","body":"Nội dung ban đầu","status":"DRAFT"}
```

Suppose the API allows updating only `title` via `PATCH` using JSON Merge Patch (`application/merge-patch+json`).

### Step 2 — Client Sends Precondition with Changes

```http
PATCH /api/documents/42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "doc-42-v7"

{"title":"Đã rà soát"}
```

If the current representation still matches the tag, the server performs a CAS write and may return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

This example chooses `204` **without body and without emitting a new ETag**; clients can re-`GET` to obtain the post-update representation and validator. On `PATCH`, other APIs may return `200` with the new representation if clearly specified and the validator truly matches that representation.

### Step 3 — If the ETag Is Stale, Do Not Write

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-etag",
  "title": "Precondition failed",
  "status": 412,
  "detail": "The document changed. Reload and review it before retrying.",
  "code": "STALE_RESOURCE_VERSION"
}
```

This message is **not an instruction for the client to merely swap the `If-Match` string and replay old content**. To avoid lost updates, clients must read and diff changes before deciding.

### Step 4 — If Precondition Is Missing on a Mandatory Endpoint

```http
PATCH /api/documents/42 HTTP/1.1
Content-Type: application/merge-patch+json

{"title":"Đã rà soát"}
```

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/if-match-required",
  "title": "Precondition required",
  "status": 428,
  "detail": "Fetch the current resource ETag and send it in If-Match.",
  "code": "IF_MATCH_REQUIRED"
}
```

`428 Precondition Required` is defined in RFC 6585. **428 responses MUST NOT be stored in caches** per the standard; adding `Cache-Control: no-store` makes that policy explicit.

## 5. When to Return 412, 428, 409, and 404?

Three cases are often confused:

- **428:** server requires conditional writes, and client **omitted the mandatory precondition**.
- **412:** client supplied a conditional header, and **the HTTP precondition evaluated to false**.
- **409:** precondition (if any) passed, yet the operation conflicts with **current business state**.
- **404:** resource does not exist or cannot be disclosed per contract in the relevant context.

| Scenario | Suggested Response | Key Point |
| --- | --- | --- |
| `PATCH` omits `If-Match` in an API requiring a specific version. | **428** | Missing API-mandated precondition. |
| `PATCH` sends `If-Match: "doc-42-v7"`, current is v8. | **412** | Condition failed, no data modified. |
| `PATCH` sends matching `If-Match`, yet targets a `LOCKED` uneditable document. | **409** | State/business rule conflict. |
| Create-if-absent `PUT` sends `If-None-Match: *`, resource exists. | **412** | "Does not exist" precondition is false. |
| `PATCH` sends `If-Match`, yet resource was deleted. | **412** if precondition is evaluated against target lacking representation; **404** may be returned when request would already fail as nonexistent per HTTP processing/precondition order. | Never lump every delete race into one hardcoded code. |
| `PATCH` sends valid ETag, yet body validation lacks a required field. | **400/422** depending on schema/contract. | Input checks can fail independently of conditions. |
| Lacks permission to view/edit document. | **401/403**, or `404` to hide existence. | Security and HTTP processing precedence still apply. |
| `If-Match: W/"doc-42-v7"` while current strong ETag is `"doc-42-v7"`. | **412** if header is evaluated. | Weak tag fails strong comparison. |
| `If-Match: *` while target exists. | **Existence condition passes** per HTTP. | **Insufficient** to verify "the version I read"; endpoint needs explicit policy if mandating versions. |
| Client reuses idempotency key with a different payload. | **409** in many idempotency contracts. | Not optimistic locking via `If-Match`. |

A `412` response normally means the method **was not executed**. HTTP permits certain `2xx` exceptions when the server **verifies the client's requested change has already been applied** (e.g., retry after lost response); that is a strictly bounded exception, not license to return success whenever an ETag is stale. For typical APIs, the straightforward default is `412`, guiding the client to re-read.

**Check ordering is not blindly "missing `If-Match` always yields 428 before every error"**: per HTTP, servers may skip preconditions if the request already fails on method, permissions, or other grounds. Gateways or security filters may also intercept before the application runs. Preserve the original error's HTTP status when appropriate.

## 6. If-Match Applies to the HTTP Request Target

A frequent mistake is confusing **which resource is being tested**. In:

```http
PATCH /api/documents/42 HTTP/1.1
If-Match: "doc-42-v7"
```

`If-Match` applies to **the selected representation of `/api/documents/42`**, not arbitrarily to another row, a separate command resource, or the entire database.

If designing `POST /api/documents/42/publish`, an ETag fetched from `GET /api/documents/42` **does not automatically** act as a validator for `/api/documents/42/publish`. To apply a document precondition to a separate command URL, define the target resource semantics and condition mechanism explicitly, or consider expressing the state transition on the document URI itself using an appropriate `PATCH`.

### Related Headers

| Header | Core Meaning | When Appropriate | When Unmet / Matched |
| --- | --- | --- | --- |
| `If-Match: "tag"` | Current selected representation must strongly match a tag. | Updates/deletes with optimistic concurrency. | Typically `412`. |
| `If-Match: *` | Current selected representation must exist. | Existence check, **not** read-version check. | `412` when evaluated false. |
| `If-None-Match: *` | Execute only if no current representation **exists**. | `PUT` creating at client-chosen URI without overwrite. | `412` if already exists. |
| `If-None-Match: "tag"` | Condition does not match under **weak comparison**. | Cache validation for `GET`/`HEAD`. | `304` for `GET/HEAD`; `412` for other methods. |
| `If-Unmodified-Since` | Resource unmodified since specified timestamp. | Systems lacking reliable ETags; weaker precision. | `412` when evaluated false. |

`If-Match` should generally be preferred over `If-Unmodified-Since` to avoid low-resolution timestamp issues. When `If-Match` is present, `If-Unmodified-Since` **must be ignored** in standard precondition precedence. If both `If-Match` and `If-None-Match` appear, the server follows HTTP semantics evaluation order rather than picking whichever is convenient.

### Should an API Accept `If-Match: *`?

An endpoint needing **to prevent overwriting stale versions** can establish a policy "must supply a **specific strong entity-tag**," rejecting `*` as a version condition. Document clearly in OpenAPI:

- `If-Match: *` is valid HTTP syntax yet **does not meet the endpoint's specific version-control requirement**.
- Distinguish **syntactically valid header violating endpoint policy** from **malformed header syntax**; standardize status/error codes, such as `400 INVALID_VERSION_PRECONDITION` for the application's policy restriction.
- A generic implementation supporting full HTTP conditional requests must handle **ETag lists**, `*`, and standard strong comparison rather than calling `String.equals` naively.

Avoid returning `412` solely because the server rejects `If-Match: *` when existence **actually evaluates true**; that case is an endpoint policy/contract restriction rather than a "failed precondition."

## 7. Atomic Writes: The Real Optimistic Lock Lives in the Database

**Unsafe** design:

```java
Document doc = repository.findById(id).orElseThrow();
if (!requestEtag.equals(tagFor(doc.getVersion()))) {
    throw new PreconditionFailedException();
}
doc.setTitle(request.title());
repository.saveWithoutVersionCheck(doc); // Can overwrite another request.
```

Two concurrent requests can both read version 7, both pass the condition, and then write without rechecking at commit.

### SQL Compare-and-Swap

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant
  AND version = :expected_version;
```

- **1 row updated:** version condition held **at write time**.
- **0 rows updated:** target does not exist in authorized scope, version changed (or an extra guard failed). Never treat as success.
- **More than 1 row:** schema/design bug; `id` and `tenant_id` must uniquely identify the target resource.

Incrementing `version` must reside **inside the same atomic statement/transaction** as the data change. If multiple related tables are updated in the same operation, manage transactions/constraints and consistency boundaries accordingly.

```mermaid
flowchart LR
    A["HTTP PATCH with If-Match"] --> B["Check syntax<br/>and permissions"]
    B --> C["Decode validator<br/>to expected version"]
    C --> D["UPDATE ... WHERE<br/>version=expected"]
    D --> E{"Rows affected?"}
    E -- "1" --> F["Commit succeeded"]
    F --> G["Appropriate 204 / 200"]
    E -- "0" --> H["Classify stale,<br/>not-found, or guard"]
    H --> I["412 / 404 / 409<br/>per semantics"]
```

**Never re-read the version and write unconditionally** after getting 0 rows. An "automatic retry with the new version" defeats lost-update protection.

### Deletions, Recreations, and Races Classifying 0 Rows

Suppose a request carries tag v7 while the document was deleted prior to the write. `UPDATE` affects 0 rows. You can check existence to return `404` or `412` per contract and condition semantics, yet a post-`UPDATE` lookup query can also hit a **race** if concurrent delete/create operations occur.

To classify **precisely at a point in time**, consider transaction locks, isolation levels, existence constraints, tombstones/generation tokens, or explicit resolution strategies. Even if exact status varies under a race, **the invariant to uphold is never writing against a mismatched version** and never leaking unauthorized resources.

### When the DB Auto-Increments Versions

Some systems use JPA `@Version`; others use DB `xmin`/row versions or manually incremented columns. Never assume a specific DB engine's internal metadata makes a durable public validator across backups/restores, migrations, and provider changes. Design public tokens stably for compatibility and security.

## 8. Spring Data JPA: `@Version` and Pre-Commit Comparison

In JPA, optimistic locking commonly uses `@Version`:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "documents")
public class DocumentEntity {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "title", nullable = false)
    private String title;

    @Column(name = "body", nullable = false)
    private String body;

    @Enumerated(EnumType.STRING)
    private DocumentStatus status;

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public Long getVersion() { return version; }
    public String getTitle() { return title; }
    public String getBody() { return body; }
    public DocumentStatus getStatus() { return status; }
    public void setTitle(String title) { this.title = title; }
}

enum DocumentStatus { DRAFT, LOCKED, PUBLISHED }
```

A service-layer flow:

```java
@Transactional
public void renameDocument(long tenantId, long id,
                           long expectedVersion, String newTitle) {
    DocumentEntity entity =
        repository.findByIdAndTenantId(id, tenantId)
            .orElseThrow(DocumentNotFoundException::new);

    if (entity.getVersion() != expectedVersion) {
        throw new StaleEtagException();
    }

    if (entity.getStatus() != DocumentStatus.DRAFT) {
        throw new DocumentStateConflictException();
    }

    entity.setTitle(newTitle);
    repository.flush(); // Force ORM to execute version-checked update before method exits.
}
```

Under contention, even if two requests **both read version 7 and pass the initial check**, at most one can commit. The JPA provider normally issues a version-conditional update; the losing transaction receives an optimistic locking exception such as `OptimisticLockException` or its Spring abstraction.

**Exception mapping depends on the HTTP contract:**

- If the request carried `If-Match` as a mandatory precondition, an optimistic locking failure caused by the version changing mid-write normally maps to **`412 Precondition Failed`**.
- If a domain operation independent of HTTP preconditions hits a state conflict, **`409 Conflict`** may fit.
- Do not habitually catch every `OptimisticLockException` as `409` when it actually represents a failed `If-Match`.

**Limitation:** version only protects updates participating in the version-check mechanism. Native SQL, bulk JPQL updates, database jobs, or other services can **bypass** `@Version` logic unless designed accordingly. Inventory **every write path**, not just Spring MVC endpoints.

### Never Catch a Conflict and Continue Using a Failed Transaction

Once JPA throws an optimistic locking exception, the transaction may already be marked rollback-only. Never catch the exception inside the same transaction and try saving again with the new version to "succeed." Let rollback complete, propagate the exception to the HTTP boundary to return an error, or start a new transaction **only after a valid business/client retry decision**.

## 9. Spring Boot with JDBC CAS: End-to-End Single-Endpoint Example

The next example uses **Spring Boot 3 / Spring Framework 6**, MVC, and `JdbcTemplate` to show the atomic condition clearly. For brevity, it covers **PATCH modifying only `title`** via JSON Merge Patch, leaving other fields untouched. Illustrative code omits standard imports, security tests, datasource config, and advanced HTTP syntax edge cases.

### 9.1 DTOs and ETag Policy

```java
record DocumentView(long id, String title, String body, String status) {}
record TitlePatch(String title) {}

// Uses an example API-specific strong ETag.
// Production must ensure the token accurately represents the selected representation.
final class DocumentTags {
    private DocumentTags() {}

    static String strongTag(long id, long version) {
        return "\"doc-" + id + "-v" + version + "\"";
    }

    static long parseSpecificTag(long id, String header) {
        String prefix = "\"doc-" + id + "-v";

        // Example policy: supports only one specific strong tag, no *.
        // Full RFC implementation needs a parser for tag lists and strong comparison.
        if (header.equals("*")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "A specific version tag is required");
        }
        if (header.startsWith("W/")) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED, "Weak tag does not match");
        }
        if (!header.startsWith(prefix) || !header.endsWith("\"")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid or unsupported If-Match syntax");
        }

        String digits = header.substring(prefix.length(), header.length() - 1);
        try {
            long version = Long.parseLong(digits);
            if (version < 0) throw new NumberFormatException();
            return version;
        } catch (NumberFormatException ex) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid resource version");
        }
    }
}
```

**This is an intentionally restricted parser**, not a complete RFC 9110 precondition implementation. In production, a reliable HTTP framework/parser should handle entity-tag lists, header structure, `*`, and variants. For syntactically valid headers rejected by endpoint policy, document the chosen status; this example uses `400`. Never compare weak ETags by raw string stripping and treat them as strong matches.

### 9.2 Controller Serving ETag and Requiring If-Match

```java
@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final DocumentService service;
    private final AuthorizedTenantResolver tenants;

    DocumentController(DocumentService service, AuthorizedTenantResolver tenants) {
        this.service = service;
        this.tenants = tenants;
    }

    @GetMapping("/{id}")
    ResponseEntity<DocumentView> get(@PathVariable long id) {
        long tenantId = tenants.requireAuthorizedTenant();
        DocumentRow doc = service.get(tenantId, id);
        return ResponseEntity.ok()
            .header(HttpHeaders.ETAG, DocumentTags.strongTag(id, doc.version()))
            .cacheControl(CacheControl.noStore())
            .body(new DocumentView(
                doc.id(), doc.title(), doc.body(), doc.status()));
    }

    @PatchMapping(
        value = "/{id}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<Void> rename(
            @PathVariable long id,
            @RequestHeader(name = HttpHeaders.IF_MATCH, required = false)
                String ifMatch,
            @RequestBody TitlePatch input) {
        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED, "If-Match is required");
        }
        if (input.title() == null || input.title().isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "title must not be blank");
        }

        long tenantId = tenants.requireAuthorizedTenant();
        long expectedVersion = DocumentTags.parseSpecificTag(id, ifMatch);

        service.renameIfVersionMatches(
            tenantId, id, expectedVersion, input.title());

        // Simplified: client re-GETs to retrieve the new representation and ETag.
        return ResponseEntity.noContent().build();
    }
}

// Interface supplied by the application's security infrastructure.
interface AuthorizedTenantResolver {
    long requireAuthorizedTenant();
}
```

`TitlePatch` permits updating only `title` and rejects null/blank in this example. JSON Merge Patch assigns specific semantics to `null` (property removal); when adopting that standard, align schema and rules forbidding deletion of mandatory fields. Never label arbitrary PATCH bodies as Merge Patch without obeying its published semantics.

**Check-order note:** the example illustrates only the happy/main path. Production must coordinate auth/security filters, routing, parsing/validation, HTTP precondition evaluation, and Spring error handlers. Never enforce `428` blindly ahead of failures where the request must fail with `401`, `403`, `405`, or `415`.

### 9.3 Service Using Conditional Update

```java
record DocumentRow(long id, String title, String body,
                   String status, long version) {}

@Service
class DocumentService {
    private final JdbcTemplate jdbc;

    DocumentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    DocumentRow get(long tenantId, long id) {
        var rows = jdbc.query(
            "SELECT id, title, body, status, version " +
            "FROM documents WHERE id = ? AND tenant_id = ?",
            (rs, n) -> new DocumentRow(
                rs.getLong("id"), rs.getString("title"),
                rs.getString("body"), rs.getString("status"),
                rs.getLong("version")),
            id, tenantId
        );
        if (rows.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return rows.get(0);
    }

    @Transactional
    void renameIfVersionMatches(
            long tenantId, long id, long expectedVersion, String newTitle) {

        // Atomic CAS: version must match at UPDATE time, not merely at GET time.
        int updated = jdbc.update(
            "UPDATE documents " +
            "SET title = ?, version = version + 1 " +
            "WHERE id = ? AND tenant_id = ? AND version = ?",
            newTitle, id, tenantId, expectedVersion
        );

        if (updated == 1) {
            return;
        }

        // Illustrative classification only; a delete/recreate race can happen between queries.
        // Transactions/isolation/tombstones must be designed if strict accuracy is needed.
        boolean exists = Boolean.TRUE.equals(jdbc.queryForObject(
            "SELECT EXISTS (SELECT 1 FROM documents " +
            "WHERE id = ? AND tenant_id = ?)",
            Boolean.class, id, tenantId));

        if (!exists) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        throw new ResponseStatusException(
            HttpStatus.PRECONDITION_FAILED, "Stale resource version");
    }
}
```

The example needs Spring imports such as `HttpHeaders`, `HttpStatus`, `CacheControl`, `ResponseEntity`, `JdbcTemplate`, `@Service`, `@Transactional`, `ResponseStatusException`, and MVC annotations. In a real application, decouple domain exceptions from HTTP statuses so services remain reusable independent of Spring Web.

**Protections to maintain:** `tenant_id` comes from the verified security context, not arbitrary parameters; the CAS predicate resides inside SQL; never return new content/ETags before transaction commit. If another service updates the row directly without bumping `version`, this example **no longer protects** as expected.

### 9.4 Problem Details and Error Handling

Errors can be standardized using `application/problem+json` (RFC 9457):

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Precondition failed",
  "status": 412,
  "detail": "Document version is no longer current.",
  "code": "STALE_ETAG"
}
```

`400` for policy-unsupported headers, `404` for undisclosed targets, `409` for business state blocking edits, `428` for missing preconditions, and `412` for stale tags need **stable application error codes**, instead of clients parsing `detail` strings. Extension fields like `code` and `traceId` must never leak titles or content belonging to other tenants.

## 10. Beyond One Row: States, Guards, and Business Integrity

Optimistic versioning prevents overwriting one row, yet does not automatically enforce **multi-row invariants**. Suppose a document can be approved only when `status=DRAFT` and at least one eligible approver exists.

SQL can add a status guard:

```sql
UPDATE documents
SET status = 'APPROVED',
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'DRAFT';
```

If `updated=0`, at least three possibilities exist:

- Row does not exist/no permission → `404` or appropriate auth error.
- Version changed → `412` when `If-Match` is the HTTP precondition.
- Version still matches yet status is no longer eligible → `409` per domain contract.

To distinguish accurately under high contention, use appropriate transaction isolation/locking and consistent reads; a separate `SELECT` can see state change between checks.

**Invariants spanning multiple entities**, such as "two people cannot both hold the same seat," also require unique constraints, transactions, locking/serializable isolation, or an appropriate reservation model. Two rows with separate versions cannot stop **write skew** when each transaction modifies a different row while the condition depends on the combined state.

### When Events and External Systems Are Involved

A successful DB version increment does not mean events were durably published. When publishing events after document acceptance, consider a **transactional outbox**: in one transaction update the document + insert into outbox, then have a worker publish with at-least-once delivery and idempotent consumers. Avoid performing un-rollbackable side effects **before CAS succeeds**.

```mermaid
flowchart TD
    A["HTTP request with If-Match"] --> B["Transaction"]
    B --> C["CAS UPDATE documents<br/>version → version+1"]
    C --> D{"1 row affected?"}
    D -- "No" --> X["Rollback / 412<br/>or classified error"]
    D -- "Yes" --> E["INSERT outbox event"]
    E --> F["Commit"]
    F --> G["Outbox worker publishes"]
    G --> H["Idempotent consumer"]
```

If business logic involves payments, messages sent to payment gateways, and client retries, **ETag does not replace an idempotency key**. Version conditions protect resource state, whereas idempotency handles **a logical operation being resent**.

## 11. PUT, PATCH, DELETE, and Create-If-Absent

### PUT Replacing Entirely

`PUT` typically expresses **replacing the state of the target resource** with the submitted representation. If the API allows `PUT /api/documents/42` with `If-Match`, define mutable/immutable fields and keep input representations, validators, and persistence logic semantically consistent.

```http
PUT /api/documents/42 HTTP/1.1
Content-Type: application/json
If-Match: "doc-42-v7"

{"id":42,"title":"Tài liệu mới","body":"Nội dung mới","status":"DRAFT"}
```

If the service **transforms the representation before saving** in ways violating HTTP standard conditions, do not arbitrarily emit a new ETag in the successful `PUT` response. When needed, return `204` and instruct clients to re-`GET`. The server must enforce CAS across **the entire replacement**, never partially updating and reporting success.

### PATCH Modifying Partially

`PATCH` expresses a partial modification; the method **is not defined as idempotent by HTTP by default**, though clients can make it safer via preconditions and careful patch design. A `PATCH` under the same ETag can succeed once and receive `412` when retried with the old ETag. That does not mean the first attempt failed.

### Conditional DELETE

```http
DELETE /api/documents/42 HTTP/1.1
If-Match: "doc-42-v7"
```

Enforce the version condition when deleting:

```sql
DELETE FROM documents
WHERE id = :id
  AND tenant_id = :tenant
  AND version = :expected_version;
```

If the row is deleted, return `204`. If the tag is stale and the row still exists, `412` is appropriate. If the row was already deleted, apply documented HTTP precondition semantics, authorization, and `404/204` rules. **`DELETE` idempotency** does not require every invocation to return the same status.

### Creating at a URI Only If Absent

This is a different use case from `If-Match`:

```http
PUT /api/documents/client-chosen-id HTTP/1.1
Content-Type: application/json
If-None-Match: *

{"title":"Mới","body":"Nội dung"}
```

- If no representation exists and creation succeeds, return `201 Created` per contract.
- If a representation exists and `If-None-Match: *` evaluates false, return **`412 Precondition Failed`**.
- The DB still needs a **unique constraint**/transaction to guard concurrent creation requests; never SELECT then INSERT.
- If the server requires preconditions and the request omits one, return `428` per policy.

`If-None-Match: *` means **create-if-absent**, not a way to fetch the current version.

## 12. Client Retries, Timeouts, and Idempotency: Avoiding "Succeeded Yet Errored"

A common scenario:

1. Client sends `PATCH` with `If-Match: "doc-42-v7"`.
2. Database updates to v8 and server commits.
3. `204` response is lost due to network failure.
4. Client retries the exact same request with ETag v7.
5. Server sees v8 and typically returns `412`.

The client **must not deduce that the first update failed** solely from `412` on the retry. It must `GET` current state and verify whether its desired change took effect.

### Should Clients Auto-Retry with the New ETag?

No, not without inspecting the new content. Swapping `If-Match` from v7 to v8 and resending the old JSON can **validly overwrite** someone else's just-made edit. That is a client-level lost update.

Handling suggestions:

- **409:** recognize state conflict, potentially offer another action; never retry blindly.
- **412:** read latest, diff or merge safely, let user/business rules decide.
- **428:** fetch validator and send conditional request.
- **Network timeout / 5xx:** verify committed outcome via GET or operation ID; retry conditionally with bounded attempts/backoff.
- **Non-repeatable side-effecting tasks** such as payments: require an **idempotency key** and stored outcome/deduplication per contract; optimistic versioning alone is insufficient.

Idempotent domain commands can combine `If-Match` and idempotency keys, provided both headers have separate definitions. Even for naturally idempotent HTTP methods like `PUT`, retries can return different statuses once preconditions cease to hold; idempotency refers to **repeated execution effects**, not identical responses.

## 13. Authorization, Tenant Isolation, and Not Leaking State

An API with optimistic locking can still leak information through statuses, ETags, Problem Details, or caches.

### Security Checklist

- **Authenticate and authorize** before revealing resource details; check permissions on both `GET` and `PATCH/PUT/DELETE`.
- **Tenant scope** must live inside CAS and read queries; never check tenant only in the controller and then update by global ID.
- To hide resource existence, apply `404` policy consistently; never let `412` or `409` confirm a resource exists in another tenant.
- Keep PII and secrets out of ETags, including trivially reversible encoded tokens.
- For personalized representations, scope validators/caches per user and media type; consider `Cache-Control: private`/`no-store`.
- Avoid logging raw `Authorization` headers, sensitive content, or full request bodies on stale updates.
- Bound ETag header sizes and counts per parser policy; block oversized request header abuse at the gateway if needed.

### Note on HTTP Statuses

A request lacking edit permission on a document can receive `403`, even when the ETag is also stale; `412` is not a tool "for clients to probe whether a document exists." Only return `412` when the precondition was **genuinely evaluated** in a valid HTTP context.

## 14. OpenAPI Spec for Optimistic Conditional Updates

Client SDKs need to know **where to get ETags** and **how to send them back**. Abbreviated OpenAPI excerpt:

```yaml
paths:
  /api/documents/{id}:
    get:
      summary: Get document and its entity tag
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: integer, format: int64 }
      responses:
        '200':
          description: Current document representation
          headers:
            ETag:
              description: Strong validator for this representation
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/DocumentView'
        '404':
          description: Resource not found or not disclosed
    patch:
      summary: Update document title conditionally
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: integer, format: int64 }
        - name: If-Match
          in: header
          required: true
          description: >
            A current, specific strong ETag from GET of this document.
            This endpoint does not accept wildcard * as a version validator.
          schema: { type: string }
          example: '"doc-42-v7"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              required: [title]
              properties:
                title: { type: string, minLength: 1 }
      responses:
        '204':
          description: Document updated; GET to retrieve a new ETag
        '400':
          description: Invalid request or unsupported If-Match policy
        '401':
          description: Authentication required
        '403':
          description: Forbidden
        '404':
          description: Resource not found or not disclosed
        '409':
          description: Business state conflict
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '412':
          description: HTTP precondition was false
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '428':
          description: Specific If-Match precondition required
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
components:
  schemas:
    DocumentView:
      type: object
      properties:
        id: { type: integer, format: int64 }
        title: { type: string }
        body: { type: string }
        status: { type: string }
    ApiProblem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }
```

This excerpt **is not a standalone API specification**: it still needs OpenAPI version, `securitySchemes`, schemas for other operations, auth, examples, and response headers. Document `If-Match` semantics alongside the schema: clients must understand ETags are opaque, vary by representation, and require **reviewing changes** after `412`.

## 15. Testing Both HTTP and the Database Thoroughly

Unit tests mocking a service to throw `StaleVersionException` and asserting the controller returns `412` are insufficient. Integration tests with a **real database** and multiple concurrent threads/transactions are needed to prove **two writes cannot both succeed on the same version**.

### Test Matrix

| Test | Setup | Action | Expectation |
| --- | --- | --- | --- |
| T01 — GET issues validator | Document version 7. | `GET /documents/42`. | `200`, valid strong ETag, representation matches version. |
| T02 — missing precondition | Endpoint requires `If-Match`. | `PATCH` omitting header. | `428`; DB unchanged. |
| T03 — matching tag | Row v7. | `PATCH` with ETag v7. | `204`, DB advances to v8, new title. |
| T04 — stale tag | Row v8. | `PATCH` with ETag v7. | `412`, DB stays v8. |
| T05 — two concurrent writes | Both requests hold v7. | Two near-simultaneous `PATCH`es with ETag v7. | Only one commits, the other gets `412`; version +1. |
| T06 — weak ETag | Current strong ETag v7. | `If-Match: W/"doc-42-v7"`. | Fails strong match; typically `412`, no write. |
| T07 — If-Match * | Row exists, policy requires specific version. | `PATCH` with `If-Match: *`. | Rejected **per published policy**, not treated as version match. |
| T08 — ETag from other resource | Tag of document 43 sent to 42. | `PATCH /documents/42`. | Document 42 untouched; error per policy/header handling. |
| T09 — malformed tag | Header not a valid entity-tag. | `PATCH`. | `400` per parser/contract. |
| T10 — unauthorized | Token from another tenant. | `PATCH` with known ETag. | `403/404` per policy; no state leaked, no write. |
| T11 — domain conflict | Document `LOCKED`, matching tag. | `PATCH title`. | `409`, version and content preserved. |
| T12 — concurrent delete | One client deletes while another edits. | `DELETE` and `PATCH` with same tag. | Only valid effect per commit/condition; no improper row resurrection. |
| T13 — retry after lost response | First PATCH commits, response lost. | Retry with old ETag. | Typically `412`; GET reveals current state, no further overwrite. |
| T14 — background job | Job updates title/status and increments version. | PATCH using pre-job tag. | `412`; all write paths participate in versioning. |
| T15 — bulk/native update | Direct update outside ORM. | Modify representation then GET/PATCH. | Validator must change; never bypass version. |
| T16 — create-if-absent | URI already exists. | `PUT` with `If-None-Match: *`. | `412`; unique constraint prevents duplicates. |
| T17 — caching/negotiation | Document has two distinct representations. | `GET` with differing `Accept` headers. | Validators/`Vary` and preconditions match actual representation. |
| T18 — unexpected DB error | Database unavailable. | Valid `PATCH`. | Classify as server error properly; never label every transaction error `412`. |

### Concurrency Test Pattern with JUnit and HTTP Client

```java
// Pseudocode: requires fixture, client, and ExecutorService from test harness.
String initialTag = getDocumentEtag(42); // e.g., "doc-42-v7"

CountDownLatch start = new CountDownLatch(1);

Callable<HttpResult> first = () -> {
    start.await();
    return patchTitle(42, "Title A", initialTag);
};
Callable<HttpResult> second = () -> {
    start.await();
    return patchTitle(42, "Title B", initialTag);
};

var results = runInParallel(first, second, start);

assertThat(results.stream().filter(r -> r.status() == 204).count())
    .isEqualTo(1);
assertThat(results.stream().filter(r -> r.status() == 412).count())
    .isEqualTo(1);

DocumentSnapshot current = getDocument(42);
assertThat(current.version()).isEqualTo(8);
assertThat(current.title()).isIn("Title A", "Title B");
```

**Important when testing:** send two real requests to the backend sharing the same database and **synchronize timing** so the race can happen. Tests checking only output without inspecting final row/version fail to prove zero data loss. If tests occasionally execute sequentially, repeat in controlled loops or place a barrier right before CAS in test instrumentation, rather than inserting random sleeps and claiming proof.

### Analyzing 0-Affected-Rows Cases

To write thorough tests, create dedicated fixtures for **stale tag**, **deleted resource**, **domain status conflict**, and **unauthorized tenant**; inspect statuses, row counts, audits, and absence of unintended events/side effects. If every case returns `412`, the API may be masking permission errors or losing business details.

## 16. What to Measure in Production

Systems with concurrent editors naturally generate **intentional** conflicts. Good observability distinguishes normal behavior from UI or backend bugs.

| Metric | Why Needed | Abnormal Signal |
| --- | --- | --- |
| `http_requests_total{route,status}` | Ratio of `412`/`428`/`409` per endpoint. | Spike in `428` after deploying a client missing the header. |
| `conditional_write_conflicts_total` | Measures CAS failure frequency. | Sudden surge after UI or traffic change. |
| `optimistic_lock_exception_total` | Tracks JPA/ORM contention exceptions. | Very high or appearing where unexpected. |
| `etag_missing_total` | Tracks GET responses missing contract-required validators. | Clients unable to use conditional updates. |
| `write_retry_total` | Separates network, stale-tag, and business retries. | Infinite retries with the same ETag or storm during downstream outage. |
| `http_request_duration_seconds` by route | Measures cost of GET, PATCH, and CAS. | Rising p95/p99 under lock contention or DB overload. |
| `domain_transition_conflicts_total` | Tracks real state conflicts. | UI repeatedly offering actions that are no longer valid. |

Never put document IDs, tokens, emails, or arbitrary tenant IDs into high-cardinality metric labels. Record corresponding details in controlled logs/traces with correlation IDs and redaction.

A high `412` rate does not automatically mean the system is "broken"; it can prove the server is **successfully preventing lost updates**. However, if users frequently hit `412` because clients hold stale data for hours, improve refresh UX, merging, or change notifications.

## 17. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking ETag in controller then calling unconditional `save()`. | Race between check and write; lost updates. | SQL CAS or JPA `@Version` actually enforced at commit. |
| Adding `@Version` without issuing ETag/requiring `If-Match`. | Server detects conflicts only inside overlapping transactions; clients lack stale-read protection. | Standardize GET validators and conditional writes. |
| Mapping every optimistic lock exception to `409`. | Clients cannot tell HTTP precondition failed. | `412` for `If-Match` failures, `409` for appropriate domain conflicts. |
| Returning `412` when `If-Match` is omitted. | No precondition evaluated false. | `428` when API mandates preconditions, per HTTP semantics. |
| Accepting `If-Match: *` as "same version." | Any update on an existing resource can overwrite. | Mandate specific strong tag or document policy limits. |
| Accepting weak ETag in `If-Match` via naive string check. | Violates strong comparison. | Standards-compliant parser and strong validators. |
| Building ETag from a version not incremented by background jobs. | Stale validator still looks valid after body changes. | Increment version across all write paths or revise ETag strategy. |
| Reusing ETags after deleting and recreating same ID. | ABA: old tag matches new resource. | Generation/UUID, monotonic versions, and tombstone policies. |
| Using `If-Match` on action sub-URI with ETag from another URI without defining semantics. | Validates wrong request target. | Bind precondition to target representation or define explicit action contract. |
| Auto-retrying `412` by swapping to the new ETag. | Overwrites others' changes with stale data. | GET, diff/merge, ask user/business rule to decide. |
| Treating any DB error as `412`. | Masks infrastructure errors, breaks retry behavior. | Map only genuine stale/version conditions; return 5xx for other server errors. |
| Omitting authorization checks inside CAS. | Cross-tenant writes or existence leaks. | Tenant/owner predicates in queries and security boundaries. |
| Assuming single-row CAS protects multi-row invariants. | Write skew, broken global rules. | Constraints/transactions/isolation/locking or dedicated workflows. |
| Testing only controller status handlers, skipping real DB concurrency. | Correct status codes while data still suffers lost updates. | Create real races; assert final version and state. |

## 18. Practice Exercise: Upgrading a Project Profile Editing API

You are tasked with implementing `/api/projects/{id}`. Each project has `id`, `name`, `description`, `state`, and `version`. Two managers can edit a project concurrently; when `state=ARCHIVED`, edits are forbidden. Background jobs update `description`, and the API requires clients to send a strong `If-Match` on every `PATCH`/`DELETE`.

**Initial state:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "project-77-v15"

{"id":77,"name":"Phoenix","description":"Bản thảo","state":"ACTIVE"}
```

### Part A — HTTP Contract Design

1. Write the `PATCH` request changing `name` with `If-Match: "project-77-v15"`.
2. Write the success response using `204 No Content`; explain how the client gets the new ETag.
3. If `If-Match` is omitted, choose the status code and `application/problem+json` body.
4. If a background job incremented version to 16, choose the status when a client still sends tag v15.
5. If current version matches yet `state=ARCHIVED`, which status is appropriate?
6. If the client sends `If-Match: *`, explain why existence alone does not prove version; state an explicit policy.
7. If the client retries PATCH after a timeout when the first attempt committed, what must it do before retrying further?

### Part B — Data Preservation

Write SQL CAS for renaming `name`:

```sql
UPDATE projects
SET name = :name,
    version = version + 1
WHERE id = :id
  AND tenant_id = :authorized_tenant
  AND version = :expected_version
  AND state = 'ACTIVE';
```

Explain `updated=1` vs. `updated=0`, how to classify `404/412/409` on failure, and how to ensure every background job **never forgets to increment version**. If multiple related tables belong to a project, describe the transactions and extra invariants to protect.

### Part C — Java/Spring and Testing

1. Add `@Version` to the entity and describe the exception when two transactions contend.
2. Have the controller pass `If-Match` into the service; return `204` only after transaction commit succeeds.
3. Write an integration test with two requests sharing tag v15: one succeeds, one returns `412`, final row is v16.
4. Write a conditional `DELETE` test and a test where the project is archived after the client fetched its ETag.
5. Write a cross-tenant test with a known ETag: zero project disclosure, zero writes.
6. Write a test where a background job modifies `description` and the client PATCHes with the stale ETag.

### Suggested Answers

| Case | Response / Behavior |
| --- | --- |
| Missing mandatory precondition | **`428 Precondition Required`**; instruct client to GET strong ETag. |
| Tag mismatches after background job update | **`412 Precondition Failed`**; do not write, review latest data. |
| Matching tag yet project `ARCHIVED` | **`409 Conflict`** per the exercise's state machine. |
| Matching tag, project `ACTIVE`, CAS updates 1 row | **`204`**; version increments 15 → 16, subsequent GET issues new ETag. |
| Two competing requests sharing version 15 | One commits, one **`412`**; zero lost updates. |
| Sending `If-Match: *` | Existence condition may hold, yet **does not guard stale versions**; endpoint requires specific strong tag. |
| Retry after lost response | GET/verify applied outcome; never blindly swap to new ETag and overwrite. |
| Cross-tenant caller knowing ETag | Cannot write/disclose data; `403/404` per security policy. |

### Self-Evaluation Criteria

A solution meets requirements when it:

- Distinguishes **HTTP validators** from **ORM/database versions**, linking them with sound rules.
- Enforces CAS at commit time rather than replacing CAS with controller checks.
- Uses `412` for stale conditions, `428` for missing required headers, and `409` for state conflicts.
- Never treats weak ETags or `If-Match: *` as specific version validators.
- Protects authorization, background job updates, transactions, and retry/idempotency.
- Includes at least one concurrency integration test proving final state/version correctness, not merely response statuses.

**Conclusion:** Optimistic locking maintains correctness **in the storage layer**; HTTP preconditions let clients and servers **explicitly agree on write conditions**. Safe design requires both: emitting accurate representation validators, requiring `If-Match` appropriately, executing atomic compare-and-swap, returning meaningful statuses, and giving clients a path to re-read and resolve conflicts. Skipping any link in this chain can make a system look concurrency-safe while still losing data.
