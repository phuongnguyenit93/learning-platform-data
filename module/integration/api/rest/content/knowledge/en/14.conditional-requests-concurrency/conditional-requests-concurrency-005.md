# If-Unmodified-Since and Time Precision Limitations

> **Module:** INTEGRATION_API_REST — learn REST API design grounded in resources, URIs, HTTP methods and status codes with clear data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.  
> **Chapter:** Conditionals and Concurrency.  
> **Focus:** Use `If-Unmodified-Since` to require that **a resource has not changed since a timestamp**, understand the one-second precision limitation of HTTP dates, and choose `If-Match` with strong ETags when reliable *lost update* prevention is required.

## 1. Problem: Two Users Updating the Same Resource

A REST API manages product content. Two employees concurrently open product details:

```http
GET /api/products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

The server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Last-Modified: Wed, 18 Nov 2026 09:00:00 GMT
ETag: "product-42-v7"
Cache-Control: private, no-cache

{
  "id": 42,
  "name": "Bàn phím",
  "price": 1200000,
  "description": "Phiên bản tiêu chuẩn"
}
```

User A changes the name. User B changes the price on a form still holding old details. If both send PUT with **full data** and the server overwrites unconditionally, the later request can wipe out the earlier request's edit. This is a **lost update**.

One way to reduce risk is for the client to state:

> "Apply this change only if the resource **has not been modified after the timestamp I observed**."

The HTTP header for that intent is **`If-Unmodified-Since`**.

```http
PATCH /api/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT

{"price":1150000}
```

If the server knows the current representation was modified after 09:00:00, it skips the update and returns **`412 Precondition Failed`**. However, if multiple updates happen within **the same second**, a date header may fail to distinguish versions.

After this lesson, you will be able to:

1. Explain the syntax, condition, and responses of `If-Unmodified-Since` per HTTP.
2. Read success and failure examples for PUT/PATCH/DELETE.
3. Distinguish `If-Unmodified-Since` from `If-Modified-Since`, `If-Match`, and `If-None-Match`.
4. Analyze *lost update* bugs caused by HTTP-date expressing precision only down to seconds.
5. Understand **why strong ETag + If-Match is preferable** for strict concurrency control.
6. Place precondition checks directly alongside writes, bound to database transactions/versions.
7. Design status codes, Problem Details, OpenAPI specs, and tests in Java/Spring.

## 2. Semantics of If-Unmodified-Since

### 2.1. Syntax

The request header looks like:

```http
If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT
```

The value is an **HTTP-date**, normally formatted as IMF-fixdate in the GMT timezone. It tells the server to proceed only if the selected representation of the resource **has no modification later than the stated timestamp**.

For a request eligible for normal processing, if the selected representation has a `Last-Modified` date **later than** the date in `If-Unmodified-Since`, the precondition evaluates to **false**. The server does not execute the requested method and typically returns **`412 Precondition Failed`**.

Conversely, if the last-modified date is **not later than** the client's timestamp, the time condition holds. The server may continue processing the request, yet must still check authentication, authorization, validation, and other business rules.

### 2.2. Satisfying the Precondition Does Not Guarantee Success

Even when `If-Unmodified-Since` passes, a PATCH request can still fail:

- `401`: missing or invalid authentication credentials.
- `403`: user lacks permission to modify the resource.
- `404`: resource does not exist within visible scope.
- `400`/`415`: malformed request or unsupported media type.
- `409`: business state conflict.
- `422`: content understood but unprocessable per published constraints.
- `5xx`: server or dependency failure.

**A precondition is an extra gate, not a bypass around other rules.** Never assume possessing an old timestamp entitles a client to edit a resource.

### 2.3. Where Is a Conditional Request Used?

`If-Unmodified-Since` is particularly useful when a client **writes data**: PUT, PATCH, DELETE. It is also an HTTP precondition that can appear on other requests, though on GET/HEAD it is not the standard cache revalidation mechanism.

Distinguish clearly:

- `If-Modified-Since`: "If modified **after** this time, send new content"; typically used on GET/HEAD and can yield **304**.
- `If-Unmodified-Since`: "Proceed only if **not modified after** this time"; when unmet, typically **412**.
- `If-Match`: "Proceed only if current validator **strongly matches ETag**"; typically used to prevent version overwrites.
- `If-None-Match`: "Proceed only if no validator matches"; on GET/HEAD may yield **304**, whereas on writes failure typically yields **412**.

## 3. PATCH Example: From Last-Modified to a 412 Response

### Step 1 — Client Reads a Version

```http
GET /api/products/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Last-Modified: Wed, 18 Nov 2026 09:00:00 GMT
ETag: "product-42-v7"

{"id":42,"name":"Bàn phím","price":1200000}
```

The client stores `Last-Modified` **verbatim as a header string** for updates. Avoid converting it to local time or custom frontend date strings.

### Step 2 — Someone Else Updates First

Admin B updates the product name at 09:02:15 UTC. The server commits the new version and the current representation now has:

```http
Last-Modified: Wed, 18 Nov 2026 09:02:15 GMT
ETag: "product-42-v8"
```

### Step 3 — Client A Sends Changes Based on the Old Read

```http
PATCH /api/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT
Authorization: Bearer <access-token>

{"price":1150000}
```

The server compares the current representation's modification time: 09:02:15 is **after** 09:00:00. The precondition fails; the server **does not change the price**.

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/resource-precondition-failed",
  "title": "Update precondition is no longer valid",
  "status": 412,
  "detail": "The resource has changed. Please reload and review before saving."
}
```

`type` is an example API Problem Type; `application/problem+json` per RFC 9457 clearly describes the error. Returning the full current content inside the 412 error is not required, especially if it contains restricted data.

### Step 4 — Client Resolves the Conflict

The client should:

1. Reload the resource via GET to obtain the latest version and new validator.
2. Compare the user's intended changes against the committed changes.
3. Let the user confirm the merge or adjust if necessary.
4. Send a new request carrying the precondition from the newly read version.

**Never automatically swap the header to the new timestamp and replay the old payload** if doing so might overwrite another person's edits. Concurrency preconditions are valuable precisely because they expose situations requiring a merge decision, not because they "create extra work" for the frontend.

### 3.1. Flow Diagram

```mermaid
sequenceDiagram
    participant A as User A
    participant API as REST API
    participant B as User B
    A->>API: GET /products/42
    API-->>A: 200 Last-Modified 09:00:00
    B->>API: PATCH rename
    API-->>B: 200/204, new version 09:02:15
    A->>API: PATCH change price + If-Unmodified-Since 09:00:00
    API-->>A: 412 Precondition Failed
    Note over A,API: A re-reads new version and decides merge
```

## 4. Last-Modified and HTTP Date Precision

### 4.1. HTTP-Date Expresses Time Only to the Second

Typical date headers:

```http
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT
If-Unmodified-Since: Wed, 18 Nov 2026 10:00:00 GMT
```

There is no millisecond or microsecond component. Meanwhile, databases or runtimes can store:

```text
2026-11-18T10:00:00.100Z
2026-11-18T10:00:00.875Z
```

When formatted as an HTTP-date with one-second precision, both timestamps appear as **10:00:00 GMT**. The 775 ms difference vanishes when the client only retains the header.

### 4.2. Lost Update Within the Same Second

Suppose:

| Real Time | Event | DB Version | HTTP Last-Modified |
|---|---|---:|---|
| 10:00:00.100 | Client A GETs | v7 | 10:00:00 GMT |
| 10:00:00.500 | Client B PATCHes and commits | v8 | 10:00:00 GMT |
| 10:00:00.900 | Client A sends PUT with old time | v8 before check | `If-Unmodified-Since: 10:00:00 GMT` |

In the final step, if the server also evaluates modification time at second resolution, representation v8 has a modification time **not after 10:00:00 per HTTP-date**. The precondition can pass even though v8 **already differs from v7**.

Client A sends the full state based on v7; the server can replace v8's data and **lose B's edit**.

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as API + DB
    participant B as Client B
    A->>S: 10:00:00.100 GET
    S-->>A: v7, Last-Modified 10:00:00
    B->>S: 10:00:00.500 PATCH
    S-->>B: v8, Last-Modified 10:00:00
    A->>S: 10:00:00.900 PUT + If-Unmodified-Since 10:00:00
    Note over S: Second-level comparison: dates still equal
    S-->>A: Possibly 2xx; overwrites v8
    Note over A,S: Lost update without other version control
```

This is a **fundamental limitation** of timestamps as concurrency validators. HTTP-dates cannot distinguish updates closer than one second apart. Never claim `If-Unmodified-Since` alone guarantees zero lost updates on fast-write systems.

### 4.3. Why Not Simply Compare Milliseconds in the Database?

One idea is to check:

```text
db.updatedAt (10:00:00.500) > If-Unmodified-Since (10:00:00.000)
=> 412
```

This raw comparison causes a **false conflict** even when the resource never changed since client A's GET at 10:00:00.100: the data when the client read it already had timestamp 10:00:00.100, which is greater than the truncated header value 10:00:00.000.

An HTTP-date cannot tell whether the client read at 10:00:00.100 or 10:00:00.900. Comparing milliseconds against a truncated timestamp does not recover the lost sub-second precision. If supporting time-based preconditions, choose rounding and comparison semantics consistent with the emitted validator; if stricter guarantees are needed, **use strong ETag/If-Match**.

### 4.4. One Second Is Never an Absolute Safety Margin

Even when most updates are more than one second apart, risks remain:

- Concurrent requests during peak traffic can commit within the same second.
- Background jobs or event consumers can edit the same resource.
- A retried transaction can commit immediately after another transaction.
- Clocks across nodes can skew if `updatedAt` is generated by individual application instances.
- Imported/backfilled data may carry timestamps unrelated to commit time.
- A representation update might forget to bump `updatedAt` due to a mapping bug.

Do not assess risk merely by "users rarely hit save twice." Examine **every write source**, including admin UIs, webhooks, background workers, and integration services.

## 5. Strong ETag and If-Match: The Preferred Solution Against Lost Updates

### 5.1. Mechanism

If GET returns a strong ETag for the representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"
Last-Modified: Wed, 18 Nov 2026 10:00:00 GMT

{"id":42,"name":"Bàn phím","price":1200000}
```

Client sends:

```http
PATCH /api/products/42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "product-42-v7"

{"price":1150000}
```

If the server has already moved to v8 — **even just milliseconds later** — `If-Match: "product-42-v7"` fails to match the current strong validator; the precondition fails and the server returns **412** before writing.

### 5.2. Strong and Weak ETags Are Not Arbitrarily Interchangeable

| Validator | Syntax | Use with If-Match Against Overwrites? |
|---|---|---|
| Strong ETag | `ETag: "product-42-v7"` | Yes, **if** validator is genuinely strong and properly maintained |
| Weak ETag | `ETag: W/"product-42-v7"` | **Does not** match under `If-Match` strong comparison |
| Last-Modified | `Last-Modified: ... GMT` | Usable with `If-Unmodified-Since` but has one-second granularity limits |
| Internal DB version | `version = 7` | Useful for atomic compare-and-swap; must map properly to HTTP validator |

A **strong ETag** carries byte-level representation semantics, not simply omitting `W/`. If the server compresses, changes serialization, picks a language variant, adds fields, or mutates data without updating the tag properly, the "strong" label becomes unreliable.

A monotonic revision consistent with **all representation-affecting changes** can be a sound basis for generating validators. Account for variants and byte generation. For concurrent writes across instances, the DB version must be updated atomically on write.

### 5.3. When a Request Contains Both If-Match and If-Unmodified-Since

Example:

```http
PATCH /api/products/42 HTTP/1.1
If-Match: "product-42-v8"
If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT
Content-Type: application/merge-patch+json

{"price":1150000}
```

Per HTTP semantics, when **`If-Match`** is present, the server **ignores `If-Unmodified-Since`** when evaluating preconditions. `If-Match` takes precedence because it is the more exact validator. Carrying both mainly aids compatibility with legacy components that do not understand `If-Match`.

This means: if the current ETag v8 matches, an older date header **must not cause the request to automatically receive 412**. Never implement "must pass both ETag and timestamp" if that violates HTTP precedence.

### 5.4. If-Match: * and Existence

`If-Match: *` requires the resource to have a current representation before executing the operation. It **does not** guarantee a specific version. For lost updates, clients should use a **specific strong ETag** rather than a wildcard.

`If-None-Match: *` typically serves the inverse intent: create at the URI only if no current representation exists. When the condition fails on PUT, the typical response is `412`. Never confuse the two wildcards.

## 6. Comparison Table of Common Preconditions

| Header | Intent | Common Methods | When Condition Fails / Matches |
|---|---|---|---|
| `If-Unmodified-Since` | Process only if not modified after known date | PUT/PATCH/DELETE | `412 Precondition Failed` |
| `If-Match` | Process only if current strong validator matches | PUT/PATCH/DELETE | `412 Precondition Failed` |
| `If-Modified-Since` | Re-download only if modified after known date | GET/HEAD | `304 Not Modified` when unchanged |
| `If-None-Match` | GET/HEAD: revalidate; write: guard "does not match" | GET/HEAD or PUT | GET/HEAD: `304` on match; other methods: `412` on match |
| `If-Range` | Conditionally serve partial or full representation | GET with Range | If validator fails, handle Range as appropriate full GET |

**Bottom line:** `304` means the client/cache can reuse a stored copy for eligible conditional GET/HEAD requests. `412` means a precondition failed and the requested operation **was not performed** along the normal failure path. Never return 304 for PUT/PATCH just because a timestamp has not changed.

### 6.1. Precedence Rules to Remember

Key principles from HTTP precondition evaluation order:

1. Servers evaluate applicable preconditions only after basic request checks, including authentication, permissions, and resource eligibility.
2. **If-Match takes precedence over If-Unmodified-Since**; if `If-Match` is present, ignore this time condition.
3. In conditional GET/HEAD, **If-None-Match takes precedence over If-Modified-Since**.
4. If a state-changing precondition fails, the server normally returns **412** and performs no change.
5. If `If-Unmodified-Since` has invalid date syntax, the recipient must **ignore the malformed date field**; do not interpret it as "day 0" or an arbitrary timestamp.
6. Never use a validator from the wrong variant (e.g., English JSON) to decide the state of another variant.

A service may encounter multiple preconditions on the same request. If implementing the full precondition algorithm yourself, check directly against RFC 9110 instead of writing unordered `if` statements.

## 7. Invalid HTTP Dates, Future Dates, and Clock Skew

### 7.1. Invalid Dates

Example:

```http
If-Unmodified-Since: yesterday-at-noon
```

This is not a valid HTTP-date. Per HTTP, the server must **ignore an invalid date precondition**, rather than guessing yesterday in the server's timezone.

If the API enforces a policy **requiring a valid precondition**, after ignoring the invalid date it can reject the operation per that policy, e.g., `428 Precondition Required` if no usable precondition remains. Document the contract clearly and never pretend an invalid header succeeded evaluation.

### 7.2. Future Dates

A client can send a timestamp far in the future:

```http
If-Unmodified-Since: Thu, 31 Dec 2099 00:00:00 GMT
```

If the current year is before 2099, the resource was almost certainly **not modified after that date**, so the condition evaluates to true even if the client never read the current copy. This demonstrates:

**`If-Unmodified-Since` is not proof that the client genuinely holds the latest data.** The server cannot infer a prior read solely from a client-sent timestamp string. If an application needs strict lost-update protection, mandate **strong ETag + If-Match** instead of treating `If-Unmodified-Since` as universally strong enough.

Security must always rest on authorization and data controls, never on client-supplied dates.

### 7.3. Multiple Nodes and Clock Skew

Suppose application nodes A and B have clocks differing by 500 ms; both call `Instant.now()` to populate `updatedAt`. Data committed later can bear an **earlier** timestamp if written by the slower-clock node. Any "compare newer `updatedAt`" logic becomes unreliable.

Solutions:

- Prefer monotonic versions and atomic DB update locks when strong concurrency is needed.
- For metadata timestamps, derive them from an authoritative, consistent source, typically close to DB write/commit time.
- Synchronize system clocks, but **never rely on NTP as a guarantee of zero clock skew**.
- Use ETags computed consistently from state/version and response variants.
- Test DB column precision, UTC conversion, HTTP-date serialization, and timezones.
- Audit data imports, migrations, background jobs, and updates bypassing the main service.

### 7.4. DB Timestamp Precision Cannot Fix HTTP-Date Limits

A DB can store microseconds, yet when emitting `Last-Modified` via HTTP-date, sub-second digits are still truncated. High DB precision aids auditing and log ordering; it **does not** let `If-Unmodified-Since` carry microseconds.

If clients need to send back a validator distinguishing every revision, use **ETag** or a version contract with equivalent checks, rather than trying to cram milliseconds into non-standard HTTP-date values.

## 8. Processing Order: Security, Preconditions, Validation, and Atomic Writes

A sound pipeline for PATCH:

```mermaid
flowchart TD
    R["PATCH /products/42"] --> A["Authentication + Authorization<br/>by tenant/resource"]
    A --> OK{"Request permitted?"}
    OK -->|No| E["401/403/404 per policy"]
    OK -->|Yes| S["Read current representation/version"]
    S --> C{"If-Match present?"}
    C -->|Yes| M["Evaluate strong ETag;<br/>ignore If-Unmodified-Since"]
    C -->|No| T["Evaluate If-Unmodified-Since<br/>if valid and supported"]
    M --> P{"Precondition passes?"}
    T --> P
    P -->|No| FAIL["412; do not execute update"]
    P -->|Yes| V["Apply patch and validate<br/>final state"]
    V --> W["Write with version/CAS<br/>in transaction"]
    W --> DONE{"Commit succeeded?"}
    DONE -->|Yes| SUCCESS["Appropriate 200/204"]
    DONE -->|No: version conflict| CONFLICT["Map concurrency error properly;<br/>usually 412 on stale precondition"]
```

This diagram simplifies HTTP parsing and non-precondition errors. A real application must verify method, content type, JSON, permissions, domain state, and prerequisites according to framework logic.

### 8.1. Avoiding Non-Atomic Two-Step Check-Then-Write

**Error-prone:**

```text
resource = repository.findById(id)
if (resource.lastModified <= requestDate):
    repository.save(patch(resource))
```

Between read and write, another transaction can commit. Two parallel requests can both see the condition pass and overwrite each other.

**An atomic protection layer is needed**, such as:

- JPA/Hibernate `@Version` to detect two transactions modifying the same old version.
- `UPDATE ... WHERE id = ? AND version = ?` in the database, checking updated row count.
- Pessimistic/serializable transaction locking when appropriate for workload and risk.
- A command model controlling versions and invariants aligned with transaction boundaries.

**However, note:** optimistic locking only catches transactions **basing their writes on the same internal read version**. If request A committed before request B started, and B holds a stale `If-Unmodified-Since` falling in the same second so it still matches, B reads the **new version** from the DB and can write successfully. `@Version` cannot detect that B relied on stale UI data when timestamps fail to separate the two revisions. Thus for preventing lost updates across multi-request read-write sessions, **strong ETag/If-Match is the superior mechanism**.

### 8.2. PUT, PATCH, and DELETE All Require Correctness Checks

- PUT typically replaces resource state; using a stale payload carries high overwrite risk.
- PATCH sends per-field changes, yet conflicts still occur on shared fields or cross-field invariants.
- A stale client's DELETE can remove a resource someone just updated; `If-Match`/`If-Unmodified-Since` lets the client express expected preconditions.
- For external side effects like payments, emails, or events, preconditions must be checked **before creating side effects**, or idempotency/outbox/transactional design is needed to avoid partial execution.

## 9. Is If-Unmodified-Since Idempotent?

**Idempotency is a property of the method/intended effect**, not merely the time header.

- PUT has HTTP idempotent semantics. Sending the same PUT multiple times must not intend to produce additional business effects on the target state.
- PATCH is not idempotent by default; patch format and operations determine repeated effects.
- DELETE is idempotent regarding the resource, though responses on repeat calls may differ.
- `If-Unmodified-Since` only attaches a time condition to a request; it **does not** turn a quantity-incrementing PATCH into an idempotent operation.
- An idempotency key helps the server recognize **retries of the same intent**, whereas ETag/`If-Unmodified-Since` controls **conditional versions**. The two mechanisms complement each other.

Non-idempotent PATCH example:

```http
PATCH /api/inventory/42 HTTP/1.1
Content-Type: application/json
If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT

{"operation":"increment","quantity":1}
```

If the timestamp does not change across two calls in the same second, both PATCHes can be accepted and increment `quantity` twice. Preventing duplicate effects on retries requires an idempotency contract and dedicated result/request-ID storage, not solely `If-Unmodified-Since`.

## 10. Designing Precondition Response Statuses

| Scenario | Typically Appropriate HTTP Status | Notes |
|---|---|---|
| PATCH/PUT succeeds, returns new representation | `200 OK` | Response body per contract |
| PATCH/PUT succeeds, no body | `204 No Content` | No body |
| PUT creates at client-chosen URI when allowed | `201 Created` | Only if resource was actually created |
| `If-Unmodified-Since` fails | `412 Precondition Failed` | Do not execute write |
| `If-Match` fails | `412 Precondition Failed` | Prevent overwriting from stale version |
| API mandates precondition but client omits usable condition | `428 Precondition Required` | Origin policy; `If-Match` recommended |
| Resource absent or hidden per policy | `404 Not Found` | Do not "guess" modification date of absent resource |
| Caller lacks permission | `401/403` or `404` per policy | Do not leak unauthorized validators |
| Business state disallows operation | `409 Conflict` | Distinct from HTTP precondition failure |
| Syntactically valid body violates business data rules | `422 Unprocessable Content` (or 400 per contract) | Requires consistent error policy |
| Unsupported Content-Type | `415 Unsupported Media Type` | Especially important for PATCH |
| Unexpected server failure | `500/503` per cause | Never fabricate a fake 412 |

`412` represents a **failed HTTP precondition**; `409` represents another business state conflict. Do not lump every "cannot update" error into 409.

### 10.1. 412 with Problem Details

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/precondition-failed",
  "title": "Update precondition invalid",
  "status": 412,
  "detail": "The resource has been modified after the requested timestamp."
}
```

Do not expose raw database timestamps, other users' permissions, or internal details if the caller is unauthorized to view them. If the client needs conflict details, let it reload the resource via GET after authorization.

### 10.2. 428 When Enforcing Version Control

Example API requiring a strong ETag:

```http
PATCH /api/products/42 HTTP/1.1
Content-Type: application/merge-patch+json

{"price":1150000}
```

If `If-Match` is omitted and the API forbids unconditioned writes:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/strong-validator-required",
  "title": "Version precondition required",
  "status": 428,
  "detail": "Fetch the current version and resend with If-Match."
}
```

This is a critical choice: if the application must guarantee stale edits never overwrite, **do not treat `If-Unmodified-Since` as equivalent to a strong ETag just because the client lacks `If-Match`**. A date fallback for legacy clients may be supported, but it must be documented as weaker protection with its risks assessed separately.

### 10.3. Returning ETag After PUT Requires HTTP Standard Care

RFC 9110 places specific constraints on validators in **successful PUT responses**: the origin must not send validator fields like `ETag` or `Last-Modified` if the representation in the PUT was transformed before storage rather than stored without transformation and the validator reflects the new representation per those rules.

For example, if an API accepts abbreviated input and populates/computes server-managed fields, do not casually attach the new GET representation's ETag onto a `204` after PUT when the request body was transformed. Clients can **re-GET** to fetch the new representation and validator.

With PATCH, the API may return a validator for the new representation if accurate and consistent with PATCH semantics, though body/ETag tests and differences from PUT must still be verified. Never assume every 2xx write response can emit an ETag regardless of content transformation.

## 11. Java/Spring API Design: Where Does Time Belong?

### 11.1. Entity Using Version and Timestamp

JPA entity example:

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "products")
public class ProductEntity {

    @Id
    private Long id;

    @Version
    private long lockVersion;

    @Column(nullable = false)
    private Instant updatedAt;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private long priceInMinorUnits;

    // Getters/setters and business logic omitted.
}
```

`@Version` detects concurrent writes across JPA transactions. `updatedAt` stores time metadata. The two address related but **distinct** needs:

- `lockVersion`: internal counter supporting optimistic locking.
- `updatedAt`: timestamp convertible to `Last-Modified` as an HTTP-date.
- `ETag`: validator of the **HTTP representation**, which can be derived from revision if all representation-relevant changes are reflected accurately.

Never assume `@Version` always protects data if another job writes directly via SQL without updating version.

### 11.2. GET Providing Last-Modified and ETag

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/products")
public class ProductReadController {

    private final ProductQueryService service;

    public ProductReadController(ProductQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public ResponseEntity<ProductView> get(@PathVariable long id) {
        // Real service must check auth/tenant/authorization.
        ProductSnapshot item = service.findVisible(id);

        return ResponseEntity.ok()
                .eTag(item.strongEtag())
                .lastModified(item.updatedAt().toEpochMilli())
                .body(item.view());
    }
}
```

`ProductQueryService`, `ProductSnapshot`, and `ProductView` are assumed existing types. `strongEtag()` must produce a true strong validator matching the representation, not merely wrap quotes around an inconsistently updated version.

### 11.3. PATCH Controller Accepting Conditional Headers

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/products")
public class ProductWriteController {

    private final ProductCommandService service;

    public ProductWriteController(ProductCommandService service) {
        this.service = service;
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json"
    )
    public ResponseEntity<Void> patch(
            @PathVariable long id,
            @RequestHeader(
                name = HttpHeaders.IF_MATCH,
                required = false
            ) String ifMatch,
            @RequestHeader(
                name = HttpHeaders.IF_UNMODIFIED_SINCE,
                required = false
            ) String ifUnmodifiedSince,
            @RequestBody JsonNode mergePatch) {

        // Service evaluates HTTP preconditions and applies patch
        // alongside transaction + optimistic locking.
        UpdatedProduct updated = service.patch(
                id, ifMatch, ifUnmodifiedSince, mergePatch);

        return ResponseEntity.noContent()
                .eTag(updated.strongEtag())
                .lastModified(updated.updatedAt().toEpochMilli())
                .build();
    }
}
```

The example uses **PATCH** to illustrate emitting validators on the response. If using PUT, apply the additional constraints on post-PUT validators from Section 10.3. The controller does not yet process RFC 7396 JSON Merge Patch bodies; that belongs in `ProductCommandService` or a proven JSON Merge Patch library.

### 11.4. Service: Prioritizing If-Match and Comparing Time as Fallback

Persistence-framework-independent pseudocode:

```text
function updateProduct(request, authenticatedUser):
    assertAuthenticated(authenticatedUser)
    assertCanModifyProduct(authenticatedUser, request.productId)

    transaction:
        current = loadCurrentProductWithVersion(request.productId)
        if not found:
            return 404 (or 404 hiding resource per policy)

        if request.If-Match is present:
            // Ignore If-Unmodified-Since when If-Match is present.
            if not strongEtagMatches(request.If-Match, current):
                return 412

        else if request.If-Unmodified-Since is valid HTTP-date:
            currentHttpDate = truncateLastModifiedToSeconds(current.updatedAt)
            if currentHttpDate > request.If-Unmodified-Since:
                return 412

        else:
            // This API requires a precondition; invalid dates are ignored.
            return 428

        result = applyMergePatch(current, request.body)
        validateResultAndPermissions(result)
        persistUsingOptimisticLockOrCAS(current.version, result)

    return 204 with consistent metadata
```

**This is only an illustrative algorithm**, not the complete RFC 9110 precondition evaluation sequence. Requests carrying `If-None-Match` or other conditions, or using JSON Patch, must account for corresponding rules. The time condition must align with the `Last-Modified` emitted by the server.

### 11.5. Analyzing Remaining Gaps in the Time Fallback

When a client sends only `If-Unmodified-Since`, the service compares HTTP-dates at second granularity, so a gap persists:

```text
GET v7    at 10:00:00.100 -> Last-Modified 10:00:00
PATCH B   at 10:00:00.700 -> v8, Last-Modified 10:00:00
PATCH A   at 10:00:00.900 -> If-Unmodified-Since 10:00:00
-> Date condition can pass even though A relied on v7
```

Database `@Version` protects against two concurrent transactions writing the same version **while their transactions overlap**. If transaction B already committed before A started, A reads version v8 and can update to v9 because the second-level timestamp still passes. **Therefore this fallback cannot replace `If-Match` with the strong ETag the client actually read.**

### 11.6. Parsing HTTP-Date: Never Improvise

Example parsing the **common IMF-fixdate format** in Java:

```java
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class HttpDateParsing {

    private HttpDateParsing() {}

    public static Optional<Instant> parseImfFixdate(String value) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }
        try {
            return Optional.of(
                ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME
                ).toInstant()
            );
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
```

**Technical note:** this is a simple example for one common date format. HTTP recognizes several legacy date syntaxes for compatibility; production parsers should use an RFC 9110-compliant framework/library HTTP-date implementation and test behavior across supported forms. If the header is invalid, the HTTP rule is to **ignore the malformed date precondition**, not coerce it to epoch or shift timezones arbitrarily.

Never compare using the application machine's `LocalDateTime.now()` without timezone context. `Instant` or an explicit UTC timestamp is preferable, though precision when formatted as HTTP-date remains one second.

## 12. Databases and Concurrency: Avoiding Check-Then-Write Races

### 12.1. Optimistic Locking with Version

If clients A and B both read version 7 **inside write transactions**, and both attempt to UPDATE:

```sql
UPDATE products
SET name = :name,
    price_minor = :priceMinor,
    lock_version = lock_version + 1
WHERE id = :id
  AND lock_version = :expectedVersion;
```

Only one transaction can successfully update version 7 if the database guarantees atomic updates. The other sees 0 affected rows and must handle the conflict cleanly.

However, if a stale request slips through because **the date was truncated to seconds** and the service reads the new version after the other transaction already committed, the in-transaction version check will not detect that the client used stale data. Never treat DB optimistic locking as proof that a time-based HTTP precondition is exact.

### 12.2. Protecting Data Across Multiple Tables

A PATCH might update:

- Product details.
- Price history records.
- Moderation status.
- Events sent to a queue.

If the precondition fails, **no business side effect may be written**. If it succeeds, related changes require transactions or appropriate consistency mechanisms. With an outbox, write state and outbox records in the same transaction so needed events are not lost; consumers still must handle duplicates.

For payments or external system side effects, add idempotency, reconciliation, timeout handling, and recovery. **`If-Unmodified-Since` is not a distributed transaction.**

### 12.3. Where Is the Timestamp Updated?

If `updatedAt` is set in Java:

```text
entity.updatedAt = Instant.now()
```

consider:

- Do all write paths update the timestamp?
- How long before commit is it generated?
- Can DB triggers or batch imports write delayed or backdated values?
- Do multiple nodes have skewed clocks?
- When a transaction rolls back, could an uncommitted timestamp be exposed?
- Does HTTP-date serialization round identically across all nodes?

When emitting HTTP `Last-Modified`, base it on **committed** changes to the representation, never on response render time, which would fabricate a "new modification" on every GET.

## 13. OpenAPI: Publishing Preconditions and Limitations

A contract must tell clients which headers the endpoint supports and whether the policy is **mandatory or optional**.

OpenAPI 3.0.3 example for a PATCH accepting `If-Match` while supporting `If-Unmodified-Since` for legacy clients; in a system requiring strict concurrency, you can **mandate `If-Match`** and omit the date fallback.

```yaml
openapi: 3.0.3
info:
  title: Product API
  version: 1.0.0
paths:
  /api/products/{id}:
    patch:
      summary: Conditionally partially update product
      description: >
        Prefers If-Match with a strong ETag. If-Unmodified-Since
        is a compatibility mechanism with one-second resolution only
        and does not guarantee preventing all lost updates.
        When both are present, If-Unmodified-Since is ignored.
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
        - name: If-Match
          in: header
          required: false
          description: Strong ETag from the latest GET
          schema:
            type: string
        - name: If-Unmodified-Since
          in: header
          required: false
          description: >
            HTTP-date from Last-Modified of the read representation.
            Use only when API allows time-based fallback.
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              description: JSON Merge Patch per RFC 7396
              additionalProperties: true
      responses:
        '204':
          description: Updated, no response body
          headers:
            ETag:
              schema:
                type: string
            Last-Modified:
              schema:
                type: string
        '400':
          description: Malformed request syntax
        '401':
          description: Unauthenticated
        '403':
          description: Insufficient permissions
        '404':
          description: Resource does not exist or is hidden
        '409':
          description: Business state conflict
        '412':
          description: If-Match or If-Unmodified-Since failed
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: {type: string}
                  title: {type: string}
                  status: {type: integer}
                  detail: {type: string}
        '415':
          description: Unsupported media type
        '422':
          description: Post-patch state invalid
        '428':
          description: Missing precondition mandated by API
```

**Contract notes:**

- If API policy states "updates lacking a strong ETag are rejected," declare and document `If-Match` as **required**, and consider **not** supporting the date fallback.
- When allowing either header, OpenAPI 3.0 has limitations expressing **"at least one of these two"** at the parameter level; explain it in prose and add contract tests.
- JSON Merge Patch uses `application/merge-patch+json` and must not be processed as an arbitrary JSON object once advertised.
- `412` does not require Problem Details per RFC; that is an API error contract choice.
- 204 has no body. Response validators after PATCH must accurately reflect the new representation if emitted by the server.

## 14. Protocol Testing with curl

### 14.1. Fetch Validators

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/api/products/42'
```

Sample response:

```http
HTTP/2 200
etag: "product-42-v7"
last-modified: Wed, 18 Nov 2026 09:00:00 GMT
content-type: application/json

{"id":42,"name":"Bàn phím","price":1200000}
```

### 14.2. PATCH with If-Unmodified-Since

```bash
curl -i -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT' \
  --data '{"price":1150000}' \
  'https://api.example.com/api/products/42'
```

If there is no modification newer than the timestamp, the request can succeed (e.g., 204). If the resource was modified after the timestamp, expect 412 and **no write**.

### 14.3. PATCH with Strong ETag

```bash
curl -i -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "product-42-v7"' \
  --data '{"price":1150000}' \
  'https://api.example.com/api/products/42'
```

If the current ETag is v8, the request must fail precondition 412. The client can then GET to view the new version.

### 14.4. Both Headers Present, ETag Wins

```bash
curl -i -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "product-42-v8"' \
  -H 'If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT' \
  --data '{"price":1150000}' \
  'https://api.example.com/api/products/42'
```

If the current ETag is v8 and other business rules pass, the server **must not use the old date to reject** once `If-Match` is accepted. If the ETag mismatches, return 412 even if the date appears valid.

Do not treat `curl` as an automatic HTTP cache: the examples send headers manually to observe protocol behavior. Data, credentials, and URLs are illustrative; real tests require a test environment and valid tokens.

## 15. Testing Concurrency and Time Limitations

### 15.1. Contract Test Matrix

| Test ID | Scenario | Outcome to Verify |
|---|---|---|
| COND-01 | GET current resource | Has `Last-Modified`, strong ETag matching representation |
| COND-02 | PATCH with IUS earlier than modification time | 412, **DB unchanged** |
| COND-03 | PATCH with IUS equal to current `Last-Modified` | Time condition passes; final result depends on validation/permissions |
| COND-04 | PATCH with matching `If-Match` | Write succeeds per condition and transaction |
| COND-05 | PATCH with stale `If-Match` | 412, no write |
| COND-06 | Both headers: valid `If-Match`, old IUS | IUS ignored; no 412 solely from date |
| COND-07 | Both headers: stale `If-Match`, fresh IUS | 412 due to `If-Match` |
| COND-08 | Malformed IUS, no other condition | Date ignored; 428 if API requires valid precondition |
| COND-09 | Future IUS | Note limitation: date does not prove client read latest version |
| COND-10 | Two commits within one second | Test shows IUS may fail to distinguish revisions while strong ETag distinguishes them |
| COND-11 | Two transactions sharing DB version | Optimistic lock/CAS prevents silent overwrites |
| COND-12 | Client sends weak ETag with `If-Match` | Fails strong comparison |
| COND-13 | PUT/PATCH/DELETE precondition fails | No data change, no business audit, no outbox/side effects |
| COND-14 | Unauthorized user knowing validator | No privilege escalation, no sensitive metadata leaked |
| COND-15 | Resource deleted before PATCH | Status per policy, no out-of-contract resurrection |
| COND-16 | `Last-Modified` emitted by different nodes | Consistent timestamp/representation per policy, no clock-skew bugs |
| COND-17 | Date values with timezones/legacy syntax | Parser follows published HTTP-date policy |
| COND-18 | 204 response | No body, accurate validators if present |
| COND-19 | Concurrent requests modifying multiple fields | No partial commits or out-of-policy lost updates |
| COND-20 | Derived data or background job updates | Validator reflects representation changes |

### 15.2. Same-Second Test: Cannot Simulate Only Across Different Days

To demonstrate timestamp limits, the fixture must control **sub-second** timestamps:

```text
v7.updatedAt = 2026-11-18T10:00:00.100Z
GET -> "Wed, 18 Nov 2026 10:00:00 GMT"

v8.updatedAt = 2026-11-18T10:00:00.800Z
GET -> "Wed, 18 Nov 2026 10:00:00 GMT"

Client A sends:
If-Unmodified-Since: Wed, 18 Nov 2026 10:00:00 GMT

Because v7 and v8 share the same HTTP-date timestamp,
IUS cannot detect that A relied on v7.
```

Separately test `If-Match: "product-42-v7"` when the DB is already at v8, and assert **412**. This shows the limitation comes not from sloppy coding, but from truncating version data to one-second resolution.

### 15.3. MockMvc: Checking Status Codes, Bodies, and Side Effects

The sample test below assumes controller/service exist, fixtures are stable, and security context is valid. **This is not output from an executed test run.**

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class ProductConditionalWriteTest {

    @Autowired
    MockMvc mvc;

    @Test
    void outdatedIfUnmodifiedSinceReturns412() throws Exception {
        // Fixture: product has Last-Modified 09:02:15 GMT.
        mvc.perform(patch("/api/products/42")
                .contentType("application/merge-patch+json")
                .header(HttpHeaders.IF_UNMODIFIED_SINCE,
                        "Wed, 18 Nov 2026 09:00:00 GMT")
                .content("{\"price\":1150000}"))
            .andExpect(status().isPreconditionFailed());
        // Integration test should verify DB price remains unchanged.
    }

    @Test
    void oldIfMatchWinsOverNewerDate() throws Exception {
        // Fixture: current strong ETag is product-42-v8.
        mvc.perform(patch("/api/products/42")
                .contentType("application/merge-patch+json")
                .header(HttpHeaders.IF_MATCH, "\"product-42-v7\"")
                .header(HttpHeaders.IF_UNMODIFIED_SINCE,
                        "Thu, 31 Dec 2099 00:00:00 GMT")
                .content("{\"price\":1150000}"))
            .andExpect(status().isPreconditionFailed());
    }

    @Test
    void absentPreconditionCanRequire428() throws Exception {
        // Valid only if API sets a policy always requiring preconditions.
        mvc.perform(patch("/api/products/42")
                .contentType("application/merge-patch+json")
                .content("{\"price\":1150000}"))
            .andExpect(status().isPreconditionRequired());
    }
}
```

To prove preconditions completely, tests should assert **DB state, audit events, outbox events, and post-failure version**. Status 412 alone is insufficient if a trigger or another service still ran a side effect.

### 15.4. Real Transaction Testing

Beyond MockMvc, write integration tests with multiple independent transactions or Testcontainers against a real DB:

1. Starting from the same initial version, run two competing updates synchronized by a barrier.
2. Confirm optimistic locking permits at most one update on the same version when writes overlap.
3. Run the **sequential-but-same-second** scenario: B commits first, A starts afterward on stale UI data.
4. Confirm `If-Unmodified-Since` fails to distinguish v7/v8 in the same second under the described conditions.
5. Use `If-Match` to confirm stale versions are rejected.
6. Verify that on transaction rollback, no event/email/side effect originates from the rejected request.

Do not craft a "same-second" test by calling `Thread.sleep(1000)` and hoping timestamps align. Use a **controllable clock**, fixture timestamps, and transaction barriers for deterministic repeatability.

## 16. Security and Observability of Conditional Updates

### 16.1. Never Disclose Another Tenant's Version

Even if a client knows the ID or ETag of another tenant's product, the server must verify permissions for the current principal and resource policy before disclosing version state. A 412 response or overly detailed message can become an existence/update oracle for unauthorized data.

Rules:

- Derive tenant from authenticated identity, never from date headers.
- Never treat `If-Unmodified-Since` or `ETag` as an authorization token.
- Preserve consistent 401/403/404 policies to prevent info leakage.
- Scope Problem Details `detail` to the recipient's permissions.
- Never log bearer tokens, sensitive request bodies, or ETags containing personal information.

### 16.2. Metrics to Monitor

| Metric | Purpose |
|---|---|
| `412` rate by endpoint and client version | Detect contention, stale UIs, or bad retries |
| `428` rate | Which clients omit mandatory validators? |
| Ratio of `If-Match` vs. `If-Unmodified-Since` | Track client migration to stronger concurrency |
| Sub-second updates to the same resource | Assess timestamp collision risk |
| DB optimistic lock conflicts | Detect write contention and transaction pressure |
| Time elapsed from GET to PATCH | How long is the stale-read window? |
| Updates without version/`updatedAt` bump | Locate write paths bypassing services |
| Retry rate after 412 | Are clients blindly overwriting after errors? |
| Reported lost updates or state mismatches | Reconcile HTTP mechanisms with business correctness |

Seeing zero 412s **does not prove zero lost updates**. If stale requests within the same second are accepted, 412 counts stay low while data is still overwritten. Test the right races and measure business invariants.

## 17. Common Anti-Patterns

### 17.1. Treating Last-Modified as a Unique Version Distinguishing Every Update

Second-resolution timestamps cannot distinguish back-to-back commits. When high correctness is needed, use strong ETag/`If-Match` and atomic DB version checks.

### 17.2. Comparing Milliseconds Against a Second-Truncated Header

Raw comparison falsely treats even the freshly read version as "modified after timestamp." Lost milliseconds cannot be recovered. Apply proper validator semantics; choose ETag when high precision is required.

### 17.3. Evaluating If-Unmodified-Since Before If-Match

Requests carrying both must prioritize `If-Match`; if code returns 412 due to a stale IUS despite a valid ETag, it violates HTTP precondition precedence.

### 17.4. Returning 304 for PATCH

`304` belongs to conditional GET/HEAD, never replacing `412` when a write precondition fails. Never return error JSON inside 304.

### 17.5. Checking Preconditions Without Protecting the Write

Two requests can both pass the check and overwrite each other. Transactions/CAS/JPA versions are needed — and remember version checks cannot rescue stale clients when IUS falls in the same second.

### 17.6. Using Future Timestamps to Bypass Preconditions

A client can supply a far-future date, making the time condition trivially pass. If the contract demands lost-update prevention, mandate strong `If-Match` instead of trusting client dates.

### 17.7. Letting Background Jobs Skip Version Updates

The REST service checks ETags while a SQL job updates data without incrementing version, leaving stale ETag v7 appearing valid after representation changes. All write paths must adhere to the versioning strategy.

### 17.8. Using Weak ETags with If-Match

`If-Match` uses strong comparison. `W/"v7"` does not become strong because the server manually stripped the prefix in a string comparison.

### 17.9. Retrying Non-Idempotent PATCH After Timeout

A client increments inventory twice because it did not know whether the first request committed. `If-Unmodified-Since` is only a time condition; proper idempotency and transaction state mechanisms are required.

### 17.10. Leaking Data Through 412

A response says "Tenant B's resource was updated at 10:35 by user X" to an unauthorized caller. Authenticate, authorize, and restrict details before evaluating preconditions.

### 17.11. Trusting Each Pod's Clock as a Shared Source of Truth

Clock skew can invert timestamp ordering. Use DB/commit-side monotonic versions and synchronized time sources, never treating NTP as an absolute guarantee.

### 17.12. Claiming "Zero Lost Updates" from One Sequential Test

A test where v7 is minutes older than v8 and receives 412 is necessary but insufficient. You must test same-second commits, concurrent requests, out-of-band job updates, and PUT/PATCH/DELETE methods.

## 18. Practice Exercises

### Exercise A — Evaluate Date Precondition Outcomes

GET returns:

```http
Last-Modified: Wed, 18 Nov 2026 09:00:00 GMT
ETag: "order-42-v7"
```

Determine the time precondition result for each request (assuming valid permissions, valid date where applicable, and no other conditions):

1. `If-Unmodified-Since: Wed, 18 Nov 2026 08:59:59 GMT`.
2. `If-Unmodified-Since: Wed, 18 Nov 2026 09:00:00 GMT`.
3. `If-Unmodified-Since: Wed, 18 Nov 2026 09:00:01 GMT`.
4. `If-Unmodified-Since: some-date-string`.
5. Same old `If-Unmodified-Since` plus `If-Match: "order-42-v7"`.

Explain why cases with dates later than `Last-Modified` **do not prove the client knows the latest state**.

### Exercise B — Sub-Second Lost Update Analysis

A resource has:

```text
v7 commit: 10:00:00.100
v8 commit: 10:00:00.750
HTTP Last-Modified for both: 10:00:00 GMT
```

Client A GETs v7, client B commits v8, then A sends PUT with `If-Unmodified-Since: 10:00:00 GMT`.

1. Why can IUS not distinguish v7 from v8?
2. What can happen to B's edit if A PUTs the full old representation?
3. Why does increasing `updatedAt` precision in the database not solve this by itself?
4. If GET returned `ETag: "v7"` and the server is now `"v8"`, what will `If-Match` produce?
5. Which races does JPA `@Version` detect, and which issue does it not solve directly?

### Exercise C — Designing an API with a Strong-Validator Policy

For `PATCH /api/products/{id}`:

- GET returns strong ETag and `Last-Modified`.
- Updates are allowed only if `If-Match` is sent.
- Missing header returns 428.
- Stale strong ETag returns 412.
- Business-invalid JSON Merge Patch body returns 422.
- Unauthorized users must not learn the current version.

Write the controller/service, OpenAPI spec, and at least six tests. Explain why the API may still emit `Last-Modified` to support caching while **refusing IUS as a substitute write precondition**.

### Exercise D — Handling Legacy Client Migration

An older mobile app only understands `Last-Modified`/`If-Unmodified-Since`. New web clients use `ETag`/`If-Match`.

Propose a migration roadmap:

1. Inventory write endpoints and client versions.
2. Measure same-second multi-update risk.
3. Emit accurate per-representation strong ETags.
4. Instrument 412/428 metrics and submitted validator types.
5. Roll out SDK/new clients using `If-Match`.
6. Decide when to retire the date fallback or restrict it to low-risk resources.
7. Prepare user conflict-resolution workflows.

### Exercise E — Review Code with a Race

```java
Product product = repository.findById(id).orElseThrow();
if (!product.getUpdatedAt().isAfter(ifUnmodifiedSince)) {
    product.setPrice(request.price());
    repository.save(product);
}
```

Identify:

- Does it fail due to timestamp precision?
- Is the `if` check atomic with `save`?
- What happens with same-second requests?
- When is authorization checked if the user lacks permission?
- If `If-Match` is also present, what must the evaluation order be?
- What must be added to the database and HTTP contract to reduce lost-update risk?

## 19. Pre-Production Review Checklist

- [ ] API clearly explains `If-Unmodified-Since` is a time-based precondition, not an absolute guarantee against lost updates.
- [ ] HTTP-dates are emitted/parsed per standard; no custom timestamp strings replace HTTP-date headers.
- [ ] Second-level precision is understood and same-second dual changes are accounted for.
- [ ] Where strong concurrency is needed, API prefers strong ETag + `If-Match`.
- [ ] Weak ETags are never treated as strong for `If-Match`.
- [ ] When both `If-Match` and `If-Unmodified-Since` appear, the time condition is ignored.
- [ ] Invalid IUS dates are ignored per HTTP semantics; mandatory precondition policies are documented.
- [ ] When a write precondition fails, return 412 and execute no changes or side effects.
- [ ] When the API requires a precondition and none is usable, return 428 per contract.
- [ ] Distinguish 409 business conflicts, 412 preconditions, 428 missing preconditions, and 401/403/404 permissions/existence.
- [ ] Authentication/authorization execute before revealing versions or proceeding with writes.
- [ ] Transactions/versions/CAS protect concurrent updates, and rollback effects are verified.
- [ ] All write paths (UI, jobs, webhooks, SQL migrations) maintain version/`updatedAt` properly.
- [ ] `Last-Modified` reflects committed representation changes, with consistent UTC/second conversion across instances.
- [ ] Strong ETags accurately reflect representations and variants; never strip `W/` arbitrarily.
- [ ] PUT/PATCH idempotency and retries/side effects are handled per contract.
- [ ] OpenAPI documents headers, precedence rules, response codes, and timestamp limits.
- [ ] Tests cover same-second writes, concurrent transactions, stale ETags, invalid/future dates, and access control.
- [ ] Dashboards track 412/428, IUS fallback usage, and lost-update incidents.
- [ ] For successful PUTs, response validators comply with standard rules if the server transforms the request representation.

## 20. Takeaways

**`If-Unmodified-Since`** lets a client require that the selected representation **was not modified after a known timestamp**. Failing the condition normally yields **`412 Precondition Failed`**, and no modification occurs. When a request contains both `If-Match` and `If-Unmodified-Since`, **`If-Match` takes precedence** and the time precondition is ignored.

**Most critical limitation:** `Last-Modified`/`If-Unmodified-Since` uses HTTP-date with **one-second** precision. Two commits within the same second can share the same date header, leaving stale clients undetected. High precision in the database cannot recover information lost in the HTTP-date; in-transaction optimistic locking also cannot detect sequential stale reads when the date precondition still matches.

For resources requiring **strict lost-update protection**, use **strong ETag + If-Match**, combined with transactions/CAS/`@Version`, authentication/authorization, clear 412/428 error handling, and concurrent write tests. That is how to build REST APIs with consistent, reliable, and operable update contracts.
