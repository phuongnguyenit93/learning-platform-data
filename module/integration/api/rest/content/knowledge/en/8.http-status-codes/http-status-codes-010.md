# 409, 412, 428 for Conflicts and Conditional Requests

> **Chapter:** Status Codes  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs around resources, URIs, HTTP methods, and status codes; building clear data contracts, idempotency, caching, authentication, authorization, error handling, OpenAPI, and testing with Java/Spring or equivalent stacks.

In a multi-user REST API, write operations fail for more reasons than bad input. A client may update a resource based on stale state, two requests may race to create the same unique name, or an action may be valid only while an order is in a specific state. To let clients know **what happened and what to do next**, three codes—**`409 Conflict`**, **`412 Precondition Failed`**, and **`428 Precondition Required`**—must be carefully distinguished.

This lesson covers **HTTP contracts and concurrency control**, not just returning an integer. If the server returns the right status code yet updates the database with a non-atomic read-then-write, the system can still lose data via overwrites (lost updates).

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish resource state conflicts from failed HTTP preconditions and missing HTTP preconditions.
2. Choose `409`, `412`, or `428` for `POST`, `PUT`, `PATCH`, and `DELETE` operations per API contract.
3. Use `ETag` and `If-Match` for conditional updates to prevent overwriting newer versions.
4. Explain the roles of `If-None-Match: *`, `If-Unmodified-Since`, and the difference between strong and weak ETags.
5. Design atomic concurrency handling using versioned compare-and-swap in the database.
6. Build Spring APIs expressing conditions accurately and write tests for race conditions, replays, and business conflicts.
7. Explain client recovery flows, Problem Details authoring, and caveats around caching, idempotency, and security.

## 1. Core Scenario: Two Users Updating the Same Resource

Suppose the system has a resource:

```http
GET /api/documents/42 HTTP/1.1
Accept: application/json
```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-42-v7"

{"id":42,"title":"Contract A","status":"DRAFT"}
```

Both users A and B read the document at version `v7`. A changes the title to "Contract A — reviewed" and saves it as `v8`. B still sees `v7`, then submits an update "Contract A — B's edit". If the server blindly accepts B's request, A's edit gets overwritten without anyone noticing.

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant S as REST API
    participant DB as Database
    participant B as Client B
    A->>S: GET /documents/42
    S-->>A: 200 OK, ETag "doc-42-v7"
    B->>S: GET /documents/42
    S-->>B: 200 OK, ETag "doc-42-v7"
    A->>S: PUT, If-Match: "doc-42-v7"
    S->>DB: UPDATE WHERE id=42 AND version=7
    DB-->>S: 1 row, version=8
    S-->>A: 200 OK, ETag "doc-42-v8"
    B->>S: PUT, If-Match: "doc-42-v7"
    S->>DB: UPDATE WHERE id=42 AND version=7
    DB-->>S: 0 rows
    S-->>B: 412 Precondition Failed
```

On the second update, the condition "write only if the current representation still matches ETag v7" evaluated false. **`412` is the right answer**. If B omitted `If-Match` altogether and the server requires all mutations to be conditional, **`428` is the right answer**. If B tries to transition a `SHIPPED` order back to `DRAFT` against business rules, even with the right version, **`409` can be the right answer**.

## 2. Exact Meaning of Each Code

| Code | Standard Name | What Happened? | What Should the Client Do? |
| --- | --- | --- | --- |
| **409** | **Conflict** | The request conflicts with the **current state of the resource**; e.g., a unique name already exists, or a state transition is invalid right now. | Read conflict details, adjust the request or resolve state; resend only with needed changes. |
| **412** | **Precondition Failed** | One or more **conditions in HTTP request headers** evaluated to false, such as `If-Match` carrying an old ETag. | Re-read resource/ETag, compare changes, and decide whether to merge or discard before saving again. |
| **428** | **Precondition Required** | The server requires the request to include an **appropriate HTTP precondition** before proceeding; the client omitted it. | Fetch the current validator, attach a header such as `If-Match`, and resend conditionally. |

**Do not use the three codes interchangeably.** The deciding line is **whether an HTTP precondition exists and how it evaluated**, while separating business-state conflicts from validator mismatches.

- **`409`** is defined in HTTP Semantics (RFC 9110).
- **`412`** is the result of precondition evaluation in HTTP Semantics (RFC 9110).
- **`428`** is defined in RFC 6585 so servers can require conditional requests, especially to prevent lost updates.

### Simple Decision Tree for Write Operations

```mermaid
flowchart TD
    A["Receive write request<br/>POST / PUT / PATCH / DELETE"] --> B{"API requires an<br/>HTTP precondition?"}
    B -- "Yes, but missing" --> R428["428 Precondition Required"]
    B -- "No or present" --> C{"Precondition present<br/>to evaluate?"}
    C -- "Yes" --> D{"Precondition true?"}
    D -- "No" --> R412["412 Precondition Failed"]
    D -- "Yes" --> E{"Conflicts with current<br/>business state?"}
    C -- "No" --> E
    E -- "Yes" --> R409["409 Conflict"]
    E -- "No" --> F["Execute change with<br/>atomic check"]
    F --> G["2xx on success<br/>or appropriate error code"]
```

This diagram is a **simplified flow** after route, authentication, authorization, syntax, and content-type checks. HTTP defines precondition evaluation order and conditions; the server **is not obligated to evaluate preconditions on requests already failing for another reason**. For instance, a caller lacking edit permission may receive `403` even if `If-Match` is also stale.

## 3. `409 Conflict`: Conflict with Resource State

`409` applies when the server understands the request yet cannot fulfill it **in the resource's current state**. The client may be able to resolve the conflict and resubmit. Return enough information for users or integrating systems to determine next steps, without leaking data they are not authorized to see.

### Case A — Duplicate Unique Identifier on Creation

```http
POST /api/projects HTTP/1.1
Content-Type: application/json

{"slug":"billing","displayName":"Billing"}
```

If `slug=billing` already belongs to another project and the contract forbids duplicate creation:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/slug-conflict",
  "title": "Project slug already exists",
  "status": 409,
  "detail": "The slug 'billing' is already in use.",
  "code": "PROJECT_SLUG_CONFLICT"
}
```

Here no `If-Match` evaluated false. This is a **uniqueness constraint** on current system state, so `409` normally fits. Underneath, use a database **unique constraint** to prevent two concurrent requests from both passing existence checks before writing.

### Case B — Invalid State Transition

```http
POST /api/orders/900/cancel HTTP/1.1
Content-Type: application/json

{"reason":"CUSTOMER_REQUEST"}
```

If the order was already delivered and the system forbids cancelling in `DELIVERED` state:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Cancellation is unavailable for the current order state.",
  "code": "ORDER_STATE_CONFLICT"
}
```

The client can display the current status and permitted actions (e.g., request a return) instead of endlessly auto-retrying.

### When Should You Not Use `409`?

- **Missing required field, malformed JSON:** usually `400 Bad Request`.
- **Syntactically valid data violating content rules independent of current state:** `422 Unprocessable Content` per API contract, e.g., end date before start date. Some APIs use `400`; stay consistent.
- **Resource not found:** usually `404 Not Found`.
- **Insufficient permissions:** `401 Unauthorized` or `403 Forbidden` per authn/authz context.
- **`If-Match` precondition evaluated false:** use `412`; do not lump every version error into `409` just because two users edited concurrently.

Some APIs avoid HTTP conditional headers and accept `expectedVersion` in JSON, returning `409` if the business version mismatches. That is a **custom application-layer contract**; do not describe it as standard HTTP `If-Match`. Once conditional requests are adopted, reserve `412` for failed preconditions.

## 4. `412 Precondition Failed`: Conditional Header No Longer True

A client can ask the server to **execute an operation only while an HTTP precondition holds**. For updates, the most common condition is `If-Match`.

### Conditional Update Flow

**Step 1.** Client fetches resource and ETag:

```http
GET /api/documents/42 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-42-v7"

{"id":42,"title":"Contract A","status":"DRAFT"}
```

**Step 2.** Client updates using the ETag it holds:

```http
PUT /api/documents/42 HTTP/1.1
Content-Type: application/json
If-Match: "doc-42-v7"

{"title":"Contract A — revised","status":"DRAFT"}
```

If the resource is **still v7**, the server executes the change. The response can be `200 OK` with the new representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "doc-42-v8"

{"id":42,"title":"Contract A — revised","status":"DRAFT"}
```

Or `204 No Content` if the contract returns no body, optionally returning a new ETag when consistent with HTTP semantics for the method used. With `PUT`, **do not emit a validator in a success response if the representation was transformed before storage in a way violating HTTP requirements**; if needed, clients can `GET` again to obtain the exact ETag.

**Step 3.** If someone else updated it to v8 before the request arrived, ETag v7 no longer matches:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-resource-version",
  "title": "Resource version is no longer current",
  "status": 412,
  "detail": "Reload the resource and review changes before retrying.",
  "code": "STALE_ETAG"
}
```

A proper `412` **does not overwrite the resource**. The server should evaluate the condition and execute the write atomically to prevent race windows between checking and updating.

### Meaning of `If-Match`

`If-Match` accepts one or more **entity-tags** or `*` per HTTP syntax. Given an ETag list, the condition holds if any tag matches the selected representation's current ETag **using strong comparison**.

```http
If-Match: "doc-42-v7"
```

Read as: "Only perform this change if the resource's current representation is still at the version represented by this tag."

Two common pitfalls:

- `If-Match: *` only checks that a current representation exists; **it does not prove the client read a specific version**. If the goal is preventing lost updates, the API should require a specific validator when mutating resources.
- `If-Match` uses **strong ETag comparison**. Weak ETags like `W/"v7"` cannot satisfy a strong match; never emit weak ETags and then expect `If-Match` to guard overwrites via naive string matching.

ETags are **opaque** to clients: clients store and echo them verbatim without parsing version semantics. The server is responsible for generating, comparing, and rotating validators whenever representation content changes under required semantics.

## 5. `428 Precondition Required`: Server Mandates a Precondition

`428` is used when the server requires an operation to be conditional before proceeding. A common policy:

> For `PUT`, `PATCH`, and `DELETE` updating/deleting an existing resource, the client must send `If-Match` carrying a specific strong ETag obtained from a recent read.

Client sends `PATCH` without `If-Match`:

```http
PATCH /api/documents/42 HTTP/1.1
Content-Type: application/merge-patch+json

{"title":"Contract B"}
```

Server rejects it:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Conditional update required",
  "status": 428,
  "detail": "Fetch the document ETag and send it in the If-Match header.",
  "code": "IF_MATCH_REQUIRED"
}
```

Per RFC 6585, **428 responses must not be stored by caches**. Adding `Cache-Control: no-store` reinforces the intent not to cache the error response.

### Key Difference Between `428` and `412`

- **428:** client failed to provide a **required** condition (e.g., missing `If-Match`).
- **412:** client provided a condition and **that condition evaluated to false**.

A server can adopt a policy that "every `PUT` requires `If-Match`," though not every REST API is forced to use `428`. It is a **published precondition policy**, especially valuable for operations prone to lost updates.

If a request includes the header with **invalid syntax**—e.g., violating HTTP header grammar—returning `400` per contract and parser behavior is often appropriate. Never conflate malformed header syntax with `412`. When syntax is valid yet mismatches, it is `412`.

## 6. Comparing `If-Match`, `If-None-Match`, and Modification Time

Conditional requests take several forms. In this lesson, choosing the right condition for **operation semantics** is key.

| Header | Condition | Typical Case | Response If Condition Fails |
| --- | --- | --- | --- |
| `If-Match: "tag"` | Execute only if current ETag **strongly matches** a sent tag. | `PUT`/`PATCH`/`DELETE` with optimistic concurrency. | `412`. |
| `If-Match: *` | Execute only if a current representation exists for the resource. | Require existence, **without** checking a specific version. | `412` if no current representation exists, within precondition evaluation scope. |
| `If-None-Match: *` | Execute only if **no current representation exists**. | Create a resource via `PUT /resources/{id}` without overwriting. | `412` if it already exists. |
| `If-None-Match: "tag"` | Execute only if current ETag fails weak comparison. | `GET` for cache validation; certain other conditional writes. | `304 Not Modified` for `GET`/`HEAD`; `412` for other methods when false. |
| `If-Unmodified-Since` | Execute only if resource was not modified after given timestamp. | Fallback when no suitable ETag exists. | `412` when condition fails. |

**Prefer strong ETags over timestamps** when exact concurrency control is needed. `Last-Modified` typically has one-second resolution and may fail to distinguish two rapid changes within the same second; clock skew can also cause issues. `If-Unmodified-Since` is ignored when `If-Match` is present, per standard precondition precedence.

### Create Without Overwriting

Example where the client may choose the resource's URI:

```http
PUT /api/reports/monthly-2026-11 HTTP/1.1
Content-Type: application/json
If-None-Match: *

{"name":"November Report"}
```

- If the URI has no representation yet: server can create it and return `201 Created`.
- If the URI already has a representation: `If-None-Match: *` fails, return **`412 Precondition Failed`**.
- If header is missing and the API requires a condition for put-if-absent: return **`428 Precondition Required`**.

Do not swap `412` to `409` when an HTTP precondition **was supplied and evaluated false**, simply because both relate to "already exists."

### Strong vs. Weak ETags

```http
ETag: "doc-42-v7"
ETag: W/"doc-42-v7"
```

The first is a **strong validator**; the second is a **weak validator**. Weak ETags help in caching/semantically equivalent representations, yet cannot serve as strong comparison in `If-Match`.

If the server derives ETags from a DB `version`, ensure **every change affecting the returned representation** bumps `version` and never reuses misleading tokens. If one row has multiple representations (different formats, languages, content codings), ETags must obey validator semantics per representation. Do not merely prefix `v` onto a version number and claim it is a strong ETag across all responses.

## 7. Scenario Table: Which Code to Pick?

| Scenario | Usually Appropriate Code | Why? |
| --- | --- | --- |
| `PUT` edits document, server requires `If-Match` yet client omits it. | **428** | Missing mandatory precondition. |
| `PUT` has `If-Match: "v4"`, yet document is already v5. | **412** | Precondition header evaluated false. |
| `PUT` create-new has `If-None-Match: *`, yet URI already exists. | **412** | "Does not exist" condition evaluated false. |
| `POST /projects` uses a slug already claimed by another project, no HTTP condition. | **409** | Conflict with uniqueness/current state. |
| `POST /orders/{id}/cancel` when order is delivered and un-cancellable. | **409** | Resource lifecycle rule conflict. |
| `PATCH` has valid ETag yet requests an illegal state transition. | **409** | Version precondition passed, yet action invalid in current state. |
| `GET` with `If-None-Match` matching current ETag. | **304** | Cache-optimized conditional retrieval. |
| Invalid request JSON syntax. | **400** | Request syntax error, not a precondition. |
| Client lacks permission to edit resource. | **403** (or `401` if unauthenticated) | Access control handled before permitting edit. |
| Resource to edit does not exist and semantics do not create it. | **404** | Resource not found under current contract. |
| Valid `If-Match`, ETag mismatch. | **412** | Do not swap for `409` even though someone else edited it. |
| Client resends same idempotency key with different payload. | **409** in many idempotency contracts | Key reuse conflict; must be explicitly documented in API contract. |

This table guides decisions **under a specific API contract**. When multiple error conditions coincide, the server must apply HTTP semantics, precondition evaluation order, and appropriate permission/state checks; never unconditionally prioritize `428` or `409` over all other errors.

## 8. Correctness Lies in Atomic Database Updates

The following implementation is **unsafe** when two requests run concurrently:

```java
// Anti-pattern illustration: separate read-check-write, no locking / CAS.
Document doc = repository.findById(id);
if (doc.getVersion() != expectedVersion) {
    throw new PreconditionFailedException();
}
doc.setTitle(newTitle);
repository.save(doc); // Another request may have written between find and save.
```

Both requests can read version 7, pass the check, and overwrite each other sequentially. **`If-Match` in the controller cannot rescue non-atomic logic**.

### Using Compare-and-Swap (CAS) with Version

```sql
UPDATE documents
SET title = :title,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

- If **1 row** updated: this request held the right version and advanced it.
- If **0 rows** updated: the resource does not exist, or its version changed before this request wrote. Check existence to distinguish `404` vs `412` per contract, mindful of concurrent delete/recreate races and transaction isolation.
- If the operation touches multiple tables or emits events, design **transactions**, outboxes, and idempotency accordingly; updating `version` only guards data within that boundary.

In JPA systems, `@Version` enables optimistic locking. When catching `OptimisticLockException`/`ObjectOptimisticLockingFailureException`, handle it in the service layer and map according to **which HTTP precondition was requested**. Never blindly map every optimistic locking failure to `409` or `412` without inspecting the incoming contract.

### A Spring Boot Example with CAS

The example uses JDBC and versioned ETags for illustration; it assumes the entire document representation changes alongside `version`, with no dynamic content letting an old token stand for new content. Authentication, authorization, schema validation, auditing, and Problem Details must be added for production apps.

```java
// Spring MVC illustration; DTOs, mappers, and exception handlers
// are condensed to focus on conditional updates.

record DocumentDto(long id, String title, long version) {}
record PatchDocumentRequest(String title) {}

@RestController
@RequestMapping("/api/documents")
class DocumentController {
    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<DocumentDto> get(@PathVariable long id) {
        DocumentDto doc = service.get(id);
        return ResponseEntity.ok()
            .eTag(tagFor(doc.id(), doc.version()))
            .body(doc);
    }

    @PatchMapping("/{id}")
    ResponseEntity<DocumentDto> patch(
            @PathVariable long id,
            @RequestHeader(value = "If-Match", required = false) String ifMatch,
            @RequestBody PatchDocumentRequest body) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED,
                "Provide If-Match from a prior GET"
            );
        }

        // This sample API supports only one specific strong ETag.
        // A complete implementation must handle ETag list syntax
        // and If-Match: * per published HTTP contract.
        long expectedVersion = parseSpecificStrongTag(id, ifMatch);
        DocumentDto updated =
            service.patchIfVersionMatches(id, expectedVersion, body.title());

        return ResponseEntity.ok()
            .eTag(tagFor(updated.id(), updated.version()))
            .body(updated);
    }

    private static String tagFor(long id, long version) {
        return "\"doc-" + id + "-v" + version + "\"";
    }

    private static long parseSpecificStrongTag(long id, String header) {
        String prefix = "\"doc-" + id + "-v";
        if (!header.startsWith(prefix) || !header.endsWith("\"")) {
            // Malformed header => 400 per sample API policy.
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "Unsupported If-Match format");
        }
        String digits = header.substring(prefix.length(), header.length() - 1);
        try {
            return Long.parseLong(digits);
        } catch (NumberFormatException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "Invalid version in If-Match");
        }
    }
}

@Service
class DocumentService {
    private final JdbcTemplate jdbc;

    DocumentService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    DocumentDto get(long id) {
        var matches = jdbc.query(
            "SELECT id, title, version FROM documents WHERE id = ?",
            (rs, rowNum) -> new DocumentDto(
                rs.getLong("id"),
                rs.getString("title"),
                rs.getLong("version")
            ),
            id
        );
        if (matches.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return matches.get(0);
    }

    @Transactional
    DocumentDto patchIfVersionMatches(
            long id, long expectedVersion, String newTitle) {
        int rows = jdbc.update(
            "UPDATE documents SET title = ?, version = version + 1 " +
            "WHERE id = ? AND version = ?",
            newTitle, id, expectedVersion
        );

        if (rows == 0) {
            // Check existence to return 404 or 412 per contract.
            boolean exists = Boolean.TRUE.equals(jdbc.queryForObject(
                "SELECT EXISTS(SELECT 1 FROM documents WHERE id = ?)",
                Boolean.class,
                id
            ));
            if (!exists) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
            }
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_FAILED,
                "If-Match does not match current representation"
            );
        }

        return get(id);
    }
}
```

**Intentional limitations of the example:** `parseSpecificStrongTag` narrows `If-Match` to a single app-formatted ETag. HTTP allows entity-tag lists and `*`; production APIs should use a proper condition parser and define explicit policy for valid forms that do not provide desired version protection. Never present a minimal example as a full RFC implementation.

Also, the example assumes an ID/version-based ETag truly satisfies strong validator requirements for the returned representation; if the server transforms representations, varies serialization by options, or uses content negotiation, design ETags matching actual representations. Adding `@Transactional` does not automatically solve every race with deletes/creates or external data sources; test against your actual database and isolation level.

### Guarding DELETE Operations

```http
DELETE /api/documents/42 HTTP/1.1
If-Match: "doc-42-v8"
```

The server can run a version-checked delete:

```sql
DELETE FROM documents
WHERE id = :id
  AND version = :expected_version;
```

If a newer version exists, the condition fails and the client receives `412`. If the required header is missing, return `428`. For an already-deleted resource on repeated requests, define `404`/`204` in the contract and observe HTTP precondition evaluation order; `DELETE` idempotency **does not mean every call must return the same status**.

## 9. When Both Preconditions and Business Rules Apply

Suppose a client holds ETag v12 of order `900` and sends:

```http
PATCH /api/orders/900 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-900-v12"

{"status":"CANCELLED"}
```

Three distinct outcomes exist:

1. **Missing `If-Match`** in an API requiring preconditions -> `428`.
2. **`If-Match` mismatch** because order moved to v13 -> `412`. Client re-reads and decides whether to request cancellation.
3. **`If-Match` matches**, yet current status is `SHIPPED` and rules forbid transitioning to `CANCELLED` -> `409`. Client chooses a return or support flow instead of retrying the same payload.

A proper service checks business validity **against the same state being committed**. For instance, if `DRAFT` transitions to `SHIPPED` while a client checks, the server must ensure the update has an atomic state/version guard:

```sql
UPDATE orders
SET status = 'CANCELLED', version = version + 1
WHERE id = :id
  AND version = :expected_version
  AND status IN ('DRAFT', 'CONFIRMED');
```

When affected rows equal 0, distinguish **missing resource**, **version mismatch**, and **disallowed business state** per contract. In high-concurrency transactional systems, locking or consistent reads may be required to classify accurately. **Never** rely solely on an early controller state check followed by an unconditional update.

## 10. How Do 409/412/428 Relate to Idempotency?

**Idempotency** and **version preconditions** solve two related yet distinct problems:

- **`If-Match`** asks: "Is the current resource still at the version I read?" It prevents **overwriting concurrent edits**.
- **Idempotency key** asks: "Is this a retry of the **same logical operation**?" It prevents **re-executing business side effects** when the client missed the response.

Payment example:

```http
POST /api/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: pay-order-900-attempt-1

{"orderId":900,"amountMinor":125000}
```

If the network times out after the server creates the charge, the client resends **the same key and payload**. The API can return the stored outcome from the first attempt per contract. With the same key yet a different payload, some APIs return **`409 Conflict`** because the key represents the prior operation. Document key uniqueness scope, retention window, payload fingerprinting rules, and in-flight request handling.

A conditional `PUT` that succeeds and is later retried **with the old ETag** will typically receive `412` because the version incremented. That stays faithful to overwrite protection; it **does not prove** the first update failed. Clients can re-read to verify final state or combine separate idempotency mechanisms if the business needs to distinguish retries from new operations.

Never turn `409` into a "catch-all code for every retry." Retrying with backoff fits only when there is evidence of a transient conflict and duplicate-effect prevention. For `412`, blind retries with the old ETag will keep failing; **fetch the new state and reconcile differences**.

## 11. How Clients Should Handle Responses

### On 428

1. Read the required condition notice from the contract/Problem Details.
2. Send `GET` or `HEAD` (if supported) to obtain a valid ETag; ensure read permission exists.
3. Resubmit the write request with `If-Match` set to the fresh validator. Do not substitute `*` for a version ETag just to "get through" if the goal is preventing lost updates.

### On 412

1. **Do not automatically swap in the new ETag** and blindly overwrite with the same payload, as that still erases someone else's changes.
2. Re-fetch the current representation and compare against what the user started editing.
3. If field-level merging is safe, display diffs or apply business-approved merge rules.
4. If unmergeable conflicts exist, ask the user to keep, discard, or adjust.
5. Resubmit with the new ETag after deciding, and stay ready to handle a subsequent `412` if someone else edited in the meantime.

### On 409

1. Read `type`/`code` to identify the conflict: duplicate slug, invalid lifecycle transition, resource locked by another process, idempotency key reused with different payload, etc.
2. Retry only when the cause resolves naturally over time and the contract permits; enforce retry/backoff limits.
3. For non-transient conflicts, show clear info so the user picks a valid option.
4. Do not convert business conflicts into 500 or connection errors causing clients to retry endlessly.

**Access control note:** `409`/`412` error messages must never expose records, ETags, or resource owner details the client is unauthorized to see. When needed, return only neutral prose with a stable error code.

## 12. Standardizing Error Payloads with Problem Details

`application/problem+json` (RFC 9457) provides an interoperable structure across APIs. Common standard fields:

- `type`: URI identifying the problem type.
- `title`: short summary of the error type.
- `status`: advisory HTTP status reflecting the response status.
- `detail`: specific explanation for this occurrence.
- `instance`: URI identifying the specific error occurrence, if helpful.

Extensions like `code`, `traceId`, or `conflictingFields` can be added while avoiding sensitive data and keeping the contract stable.

Example `412`:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-etag",
  "title": "Precondition failed",
  "status": 412,
  "detail": "The document changed after it was retrieved.",
  "instance": "/errors/req-7d8c",
  "code": "STALE_ETAG",
  "traceId": "req-7d8c"
}
```

Example `428`:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/if-match-required",
  "title": "Precondition required",
  "status": 428,
  "detail": "Send a current, strong ETag in the If-Match header.",
  "code": "IF_MATCH_REQUIRED"
}
```

Example `409`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/state-conflict",
  "title": "Resource state conflict",
  "status": 409,
  "detail": "The order cannot be cancelled in its current state.",
  "code": "ORDER_STATE_CONFLICT",
  "allowedActions": ["REQUEST_RETURN"]
}
```

API contracts should define a **stable `code`**, while human-readable `detail` may be localized. Clients should never classify errors by matching `detail` strings.

## 13. OpenAPI Example for Conditional Updates

Endpoints should declare required headers and typical responses so client SDKs understand usage:

```yaml
paths:
  /api/documents/{id}:
    put:
      summary: Replace a document if its version is current
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: integer
            format: int64
        - in: header
          name: If-Match
          required: true
          description: >
            Strong ETag of the current representation obtained from GET.
            This API requires a specific version tag to prevent lost updates.
          schema:
            type: string
          example: '"doc-42-v7"'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [title, status]
              properties:
                title: { type: string }
                status: { type: string }
      responses:
        '200':
          description: Replaced successfully
          headers:
            ETag:
              schema: { type: string }
              description: Validator for the new representation
        '400':
          description: Malformed request or unsupported header syntax
        '401':
          description: Authentication required
        '403':
          description: Forbidden
        '404':
          description: Document not found
        '409':
          description: Business state conflict
        '412':
          description: If-Match precondition evaluated to false
        '428':
          description: If-Match precondition is required
```

This is an **illustrative OpenAPI snippet**, omitting `components` schemas, security schemes, and full error specs. In real implementations, link `409`/`412`/`428` responses to `application/problem+json` schemas and provide examples for each `code`.

Marking `If-Match` as `required: true` in OpenAPI is not enough; the server still must **enforce the requirement, evaluate the condition**, and perform atomic writes.

## 14. Testing the Three Codes and Concurrency Behavior

Do not verify only statuses in a mocked controller test. Test business rules and final database state.

| Test | Setup | Request | Expected Result |
| --- | --- | --- | --- |
| T1 — missing precondition | Document 42 exists, API requires `If-Match`. | `PUT` without `If-Match`. | **428**; database unchanged. |
| T2 — stale validator | Document currently v8. | `PUT` with `If-Match: "doc-42-v7"`. | **412**; database stays v8. |
| T3 — current validator | Document currently v8. | `PUT` with `If-Match: "doc-42-v8"`. | **2xx**, updated content and rotated ETag. |
| T4 — concurrent updates | Two requests both read v8 and try to write. | Two nearly simultaneous `PUT`s with ETag v8. | **One** commit succeeds, the other fails precondition; no lost update. |
| T5 — slug conflict | Slug already owned by another project. | `POST` creating same slug. | **409**, no duplicate record. |
| T6 — lifecycle conflict | Order currently `DELIVERED`. | Request `cancel`. | **409**, order does not transition improperly. |
| T7 — create-if-absent | URI already exists. | `PUT` with `If-None-Match: *`. | **412**; existing record not overwritten. |
| T8 — weak ETag | Resource has strong ETag `"doc-42-v8"`. | `PUT` with `If-Match: W/"doc-42-v8"`. | Must not count as strong match; no overwrite. |
| T9 — conditional DELETE | Document currently v8. | `DELETE` with ETag v7. | **412** if precondition evaluated against current representation; document remains. |
| T10 — read-only permission | Token cannot edit document. | `PUT` with any ETag. | **401/403** per contract; no data leaked. |
| T11 — idempotency key | One `POST payment` already executed. | Repeat same key and payload, then try different payload. | No duplicate charge; mismatched payload handled per conflict contract. |
| T12 — error responses | Trigger `409`, `412`, `428` respectively. | Inspect `Content-Type` and JSON. | Valid Problem Details, stable `code`, no PII leaked. |

### Concurrency Test Pseudocode

```java
// Integration test idea with a real database and synchronized requests.
// Not standalone runnable without fixture/executor setup.

String originalEtag = getEtag("/api/documents/42");

var gate = new CountDownLatch(1);
var tasks = List.of(
    () -> { gate.await(); return putDocument("Draft A", originalEtag); },
    () -> { gate.await(); return putDocument("Draft B", originalEtag); }
);

var results = runConcurrently(tasks, gate);

assertThat(results.stream().filter(r -> r.status() == 200).count())
    .isEqualTo(1);
assertThat(results.stream().filter(r -> r.status() == 412).count())
    .isEqualTo(1);

DocumentDto current = getDocument("/api/documents/42");
assertThat(current.version()).isEqualTo(originalVersion + 1);
// Final content matches exactly one of the two successful writes.
```

The key is **reading final state** and confirming no update was lost. Mocking the service to assert the controller returns `412` on ETag mismatch will never catch SQL race conditions.

### Test Edge Cases Too

- Replace strong ETag with weak ETag, ETag from another resource, malformed ETag, and `*`.
- Two requests colliding where one **deletes** and the other **updates**.
- Request timing out after DB commit; client resends with stale precondition.
- Record updated by a background worker rather than direct user edits.
- Whether proxies/API gateways strip the `If-Match` header.
- Same resource with differing response formats, e.g., JSON/compressed responses.
- Confirm `428` is never cached and missing-precondition errors are not counted as "success" in metrics.

## 15. Common Design Mistakes

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Returning `409` for all stale updates even when `If-Match` is present. | Clients cannot distinguish failed HTTP preconditions from business conflicts. | `412` when conditional header fails; `409` for state conflicts. |
| Returning `412` when `If-Match` is missing. | No precondition was supplied to evaluate false. | If API requires a precondition, return `428` with instructions to send the header. |
| Checking ETag only in controller, then calling `save()` unconditionally. | Both requests pass the check, causing lost updates. | CAS/optimistic lock in DB/transaction. |
| Using `If-Match: *` instead of a specific version. | Confirms existence only, failing to stop overwrites of newer edits. | Require specific strong ETag for version-protected mutations. |
| Comparing weak ETags as strong ETags. | Violates `If-Match` semantics, risking accepting stale state. | Enforce strong comparison per HTTP. |
| Returning unchanged ETag when content changed. | Clients assume resource is unchanged and write over stale data. | Tie validator to real representation and update on changes. |
| Client auto-retrying `412` immediately with the new ETag. | Overwrites someone else's edits without resolving conflicts. | Fetch, diff, merge, and confirm before retrying. |
| Using `409` for all invalid input data. | Unclear whether error is content validity or current state. | Separate `400`/`422`/`404`/`409` per contract. |
| Using `428` for any missing JSON field. | `428` concerns **HTTP preconditions**, not general validation. | Use `400`/`422` for missing data fields. |
| Returning `409` for DB deadlock transaction errors blindly. | Clients do not know whether to retry or change request; hard to operate. | Separate technical incidents from resource conflicts; define retry policy. |
| ETag embeds secrets or leaks unauthorized state. | Data leakage via headers/problem details. | Opaque validators, authz before detailed responses. |
| Omitting 428 and 412 from OpenAPI docs. | Clients do not know how to fetch/send ETags, causing unsafe retries. | Document header policy, examples, and responses explicitly. |

## 16. REST API Implementation Checklist

- [ ] Identify which resources risk lost updates and what conditional request policy applies.
- [ ] GET/HEAD return representation-accurate ETags; validators rotate on meaningful content changes.
- [ ] PUT/PATCH/DELETE needing overwrite protection require specific preconditions.
- [ ] Missing required precondition returns `428` and explains how to fetch and send the validator.
- [ ] Evaluated false HTTP precondition returns `412`; request never mutates data corrupting state.
- [ ] Precondition-independent conflicts such as uniqueness/lifecycle return `409` per contract.
- [ ] Do not confuse `If-Match` with `If-None-Match` or `If-Match: *`.
- [ ] Use atomic CAS/optimistic locking/transactions on the authoritative data source.
- [ ] Distinguish `404`, `400`, `422`, `401`, and `403` appropriately.
- [ ] Provide `application/problem+json` and stable app error codes without leaking sensitive data.
- [ ] Define client fetch/merge/retry workflows, avoiding blind `412` retries.
- [ ] Keep concurrency control separate from idempotency keys on side-effecting tasks.
- [ ] OpenAPI documents headers, requests/responses, and errors, backed by concurrent write integration tests.
- [ ] Monitor `409`/`412`/`428` rates by route and cause to spot client bugs or UX issues.
- [ ] Verify proxies/CDNs/API gateways preserve conditional headers and never cache `428` responses.

## 17. Comprehensive Practice Exercise

Design `/api/inventory/{sku}` for an inventory management system. Each SKU has `quantity` and `version`; warehouse staff can adjust quantities, while the ordering service continuously deducts stock. The backend requires `If-Match` on **all direct API edits**, and negative inventory is forbidden.

Initial state:

```http
HTTP/1.1 200 OK
ETag: "sku-A100-v15"
Content-Type: application/json

{"sku":"A100","quantity":8,"version":15}
```

Analyze:

1. A staff member sends `PATCH` reducing quantity to 6 **without** `If-Match`. Which code? What should the client do?
2. A staff member sends `If-Match: "sku-A100-v15"`, yet the ordering system already updated the SKU to v16. Which code? May the client automatically reuse the new ETag to write 6?
3. A staff member read v16 and requests changing quantity to `-2` with the right ETag. Should this be a validation error or conflict? What determines the choice?
4. Two clients both use `If-Match: "sku-A100-v16"` to write quantities 7 and 5. Write the CAS SQL; what are the two valid outcomes?
5. Add `PUT /api/inventory/new-sku` that creates a SKU only if it does not yet exist. Which header do you choose? What is returned if the SKU already exists?
6. Suppose an order reserved stock in another system while the inventory projection lags behind. How do you determine the **authoritative data source**, transaction principles, and consistency requirements to avoid overselling?

### Suggested Solutions

| Question | Approach |
| --- | --- |
| 1 | **`428`** for missing required precondition; client fetches the new ETag and resends once it understands current state. |
| 2 | **`412`** because `If-Match` no longer matches; must read the new quantity and re-evaluate the edit (especially when setting an absolute value). |
| 3 | If negative quantity is nonsensical input per invariant, `422` or `400` fits per validation contract. If the operation **deducts 10 from current quantity 8** causing a shortage, `409` fits due to inventory state conflict; the API must clearly distinguish "set quantity" from "decrement quantity." |
| 4 | `UPDATE inventory SET quantity=?, version=version+1 WHERE sku=? AND version=16`; one request succeeds, the other gets **`412`**. |
| 5 | `If-None-Match: *`; if the resource already exists and the condition fails -> **`412`**. |
| 6 | Must establish an authoritative write source, transactions/reservations, or proper anti-oversell mechanisms; a stale read table or cache cannot by itself guarantee accurate counts. |

**Academic conclusion:** `409` reports a **resource state conflict**, `412` reports a **supplied HTTP precondition evaluated false**, and `428` reports **the server requires an HTTP precondition that the client omitted**. Choosing the right status helps clients react properly, yet preserving data under concurrent requests also requires atomic version checks and writes.
