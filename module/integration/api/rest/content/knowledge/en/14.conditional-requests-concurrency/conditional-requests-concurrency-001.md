# The Lost Update Problem When Multiple Clients Edit a Resource Concurrently

> **Scope:** Lesson in the **INTEGRATION_API_REST** module, **Conditionals and Concurrency** chapter. Learners explore how multiple clients read and modify the same REST resource, why **lost updates** occur, how to use conditional requests (`ETag`, `If-Match`), appropriate HTTP status codes, and controlled update mechanisms using Java/Spring or equivalent technology. The lesson connects to URIs, resource representations, PATCH/PUT, OpenAPI, security, idempotency, caching, and API testing.

## 1. Opening Scenario: Two People Editing the Same Draft

A customer support agent (client A) and the order owner (client B) concurrently access order draft `ord_916`. The resource exposed at `GET /v1/order-drafts/ord_916` contains the following data:

~~~json
{
  "id": "ord_916",
  "shippingAddress": "12 Nguyễn Trãi",
  "deliveryNote": "Giao giờ hành chính",
  "status": "DRAFT"
}
~~~

Initially, both read the current version. Client A changes `shippingAddress`. Client B, based on the stale data, changes `deliveryNote` but sends back the **entire object**. If the server simply overwrites with the last received data without checking the version, B's operation can restore the old address, losing A's change.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant S as REST API / DB
    participant B as Client B
    A->>S: GET /order-drafts/ord_916
    S-->>A: 200: address=12, note=business hours
    B->>S: GET /order-drafts/ord_916
    S-->>B: 200: address=12, note=business hours
    A->>S: PUT address=58, note=business hours
    S-->>A: 200: update succeeded
    B->>S: PUT address=12, note=leave at door
    S-->>B: 200: update succeeded
    Note over S: A's address=58 value was overwritten with 12
~~~

A **lost update** is a situation in which a meaningful update that previously succeeded is overwritten by another update based on stale state, without the system detecting or properly handling the conflict.

Before diving into technical details, let us distinguish:

- Two people editing the same resource **does not necessarily** cause a lost update. If changes are applied atomically and do not conflict, the system can preserve both.
- A lost update is **not** simply "a request receiving an HTTP error." The most dangerous case is when both clients receive a success response, yet one change has vanished.
- `Last write wins` is a policy that may be chosen **if the product accepts losing prior changes**, rather than being an undocumented side effect of persistence.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Describe the timeline of a lost update in REST, even when individual HTTP requests are all valid.
2. Distinguish between optimistic concurrency control, pessimistic locking, last-write-wins, and idempotency.
3. Read and send a strong `ETag` with `If-Match` for conditional updates.
4. Choose the right status codes among `412 Precondition Failed`, `428 Precondition Required`, `409 Conflict`, `404`, `403`, and success statuses.
5. Ensure preconditions are checked **atomically with the write** using a database version/CAS or optimistic locking.
6. Design the client experience when data changes are detected, avoiding blind overwriting retries.
7. Implement a Java/Spring example, write an OpenAPI specification, and deterministically test two competing requests.

## 2. Why Are REST APIs Prone to Lost Updates?

HTTP allows multiple clients to send requests concurrently. Giving a resource its own URI does not mean the server automatically guards against **"reading at an old version and writing at a new version."**

A common execution path:

~~~text
T0: DB has draft {address=A0, note=N0, version=7}
T1: Client A GETs and remembers representation version 7
T2: Client B GETs and remembers representation version 7
T3: Client A PUTs {address=A1, note=N0}; DB becomes version 8
T4: Client B PUTs {address=A0, note=N1}; DB becomes version 9
T5: Client A thinks change A1 is still kept; in reality address=A0
~~~

Note: a single PUT's transaction **can be completely ACID** and still fail to prevent this bug. Each independent request commits validly; the issue is that the second operation was constructed from data read **before** the first change, and the system did not check the client's initial version.

### 2.1. The Scope of an HTTP Request Differs from an Editing Session

A client may keep a form open for several minutes while other clients continue editing data. Keeping a DB transaction open from the GET until the user clicks Save consumes connections, holds locks, and easily times out. A more common model is:

1. GET the resource, receiving a **validator** representing the version that was read.
2. The user edits on the client without holding DB locks across the session.
3. The client sends changes **accompanied by a version precondition**.
4. The server writes only if the current state still satisfies the precondition; otherwise, it **rejects the stale update**.

This is **optimistic concurrency control (OCC)** at the HTTP interface, which can be enforced using database optimistic locking/versioning.

### 2.2. Do PUT, PATCH, and POST Automatically Prevent Lost Updates?

| Method | Primary Semantics | Likelihood of Lost Update Without Preconditions |
|---|---|---|
| `PUT` | Replaces the target resource state according to the defined representation | **High** when the client sends full data from a stale read |
| `PATCH` | Applies a change according to a specific patch document | **Still possible** when the same field is edited or the patch depends on old data |
| `POST` | Processes the request according to target resource semantics | Possible if a command mutates competing data without checking state |
| `DELETE` | Requests deletion of the target resource | May delete a resource that changed since the client read it |
| `GET` | Reads the resource; not intended to mutate business state | Does not cause lost updates, but is the source of potentially stale representations |

PUT is **idempotent according to HTTP semantics** when the same request is applied repeatedly, but **idempotency does not mean safety against concurrency**. Sending the same PUT twice may bring the resource to the same desired state, while another client's PUT in between can still be overwritten.

### 2.3. How Lost Updates Differ from Other Concurrency Issues

| Issue | Example | Distinguishing Point |
|---|---|---|
| **Lost update** | Two people edit a draft; the earlier person's change disappears | Overwriting a change constructed from a stale read |
| **Dirty read** | Reading data from an uncommitted transaction | A DB transaction isolation issue |
| **Non-repeatable read** | The same transaction reads a row twice and gets different values | Changes between reads |
| **Write skew** | Two transactions update two different rows and jointly violate a cross-row invariant | Does not necessarily modify the same row |
| **Duplicate side effect** | Client retry creates two orders or charges twice | A repeated effect/idempotency issue, which can occur even without a lost update |
| **Stale read** | Client sees an old copy from a cache/replica | Stale data can lead to a lost update if the server does not check preconditions |

Do not rely on a single measure and claim it solves all the problems above. `If-Match` is well suited to prevent overwriting from a stale representation; cross-resource invariants still require transactions, isolation, constraints, or dedicated business coordination.

## 3. Four Update Control Strategies

### 3.1. Last-write-wins (LWW)

The server simply writes the latest request in processing order, unaware of which version the client relied upon.

**Pros:** simple, few conflict errors for the client to handle.

**Cons:** silent loss of changes; hard to investigate; if request order depends on network/queue/replica, "latest" does not mean "most correct." Only use when the business accepts losing updates and the UI design states this clearly.

### 3.2. Optimistic Concurrency with Version / ETag

Each representation has a validator. The client sends the validator back when making changes. If the resource has changed, the server does not write and returns **`412 Precondition Failed`** for an unsatisfied `If-Match`. The client can fetch the new version, compare, and decide.

**Well suited for:** CRUD APIs and resources edited infrequently, user forms, multi-session mobile clients, multi-instance APIs.

**Trade-offs:** the client must retain the validator and handle conflicts; the DB/backend must support atomic compare-and-write operations. Never just compare the ETag in a controller and then save unconditionally.

### 3.3. Pessimistic Locking

The server locks a row or resource within a short transaction so operations do not overlap. This fits high-contention DB processing sections, but **you should never hold a DB lock while a user edits a form**. Properly scoped locks can be combined with version checks at write time.

### 3.4. Semantic Merging (Merge / Commutative Operations)

If two changes are **truly independent**, the system can apply both according to clear rules. For example, one PATCH updates only `deliveryNote` and another PATCH updates only `shippingAddress`, with atomic per-column updates. However, two requests modifying the **same field** still conflict; even different fields can violate related invariants (such as address and shipping fee).

Do not assume every PATCH automatically "avoids lost updates." Choosing to merge or reject must be based on **domain semantics**, not merely different property names.

## 4. HTTP Validator: `ETag` as a Version Marker of a Representation

An `ETag` (entity tag) is a validator issued by the server so clients can identify a specific representation. It is an **opaque** value to the client: do not parse a version out of it, perform calculations on it, or infer a resource identifier from it.

~~~http
GET /v1/order-drafts/ord_916 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "draft-916-v7"
Cache-Control: private, no-store

{
  "id": "ord_916",
  "shippingAddress": "12 Nguyễn Trãi",
  "deliveryNote": "Giao giờ hành chính",
  "status": "DRAFT"
}
~~~

The client must store the exact validator string including quotes, such as `"draft-916-v7"`, to send back in `If-Match`. The value `draft-916-v7` is only illustrative; in practice the server may use a hash, version token, or other value. **Do not require the client to know how the ETag is generated.**

### 4.1. Strong ETag vs. Weak ETag

| Validator | Syntax | Meaning and Usage |
|---|---|---|
| **Strong ETag** | `ETag: "draft-916-v7"` | Represents a strong validator, usable for matching with `If-Match` |
| **Weak ETag** | `ETag: W/"draft-916-v7"` | Indicates weak equivalence per application semantics; does not satisfy `If-Match` strong matching |

HTTP defines `If-Match` to use **strong comparison**. Therefore:

~~~http
If-Match: "draft-916-v7"
~~~

can match a current strong ETag with the same value, whereas:

~~~http
If-Match: W/"draft-916-v7"
~~~

**must not** be considered a strong match with the corresponding strong ETag. An API supporting optimistic locking via `If-Match` should issue strong validators for editable representations.

### 4.2. When Is a Database Version Sufficient to Build a Strong ETag?

Using `@Version` in JPA is a good way to control concurrent writes, but **a version column is not automatically a valid strong ETag in every design**. Consider:

- Does the response contain only fields of a single entity whose version is updated whenever any of those fields change?
- Are there projections from other tables/partners, or data dependent on locale, formatting, or caller permissions?
- Can the JSON content change while the entity version **does not change**?
- Do different representations (language, encoding, media type) share the same ETag despite having different data?

To issue a true **strong validator**, the server must ensure the validator changes whenever the representation requiring strong comparison changes. You can use a hash of the actual representation or a version token that reflects **all dependencies** of the representation. If this cannot be guaranteed, do not label it strong merely because a version number exists; consider adjusting the representation or validator strategy.

**The code examples in the following sections** assume a single JSON representation of the draft, where every change affecting the representation increments the version in the same transaction and the ETag is stably constructed from the version. If the response also combines external data, the validator generation or resource design must be adjusted.

### 4.3. ETag Is Not an Authorization Token

An ETag may appear in caches, logs, or requests. It should not contain secrets, personal data, or internal information that could cause harm if exposed. A client possessing a valid ETag **does not mean** it has permission to modify the resource: the server must still authenticate and check tenant/owner, business state, and update permissions.

## 5. `If-Match`: Sending Changes Only If the Resource Still Matches

After GETting with ETag `"draft-916-v7"`, client A sends:

~~~http
PATCH /v1/order-drafts/ord_916 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "draft-916-v7"

{"shippingAddress":"58 Lê Lợi"}
~~~

The server verifies that the validator still matches the current representation. If it matches and the update succeeds:

~~~http
HTTP/1.1 204 No Content
ETag: "draft-916-v8"
Cache-Control: no-store
~~~

Here `204` is valid because the PATCH was processed successfully and the response has no body; the new ETag tells the client the validator of the post-update representation, **assuming the server issues validators properly**. The server can also return `200 OK` with the new representation and ETag.

Client B, still holding `"draft-916-v7"`, sends:

~~~http
PATCH /v1/order-drafts/ord_916 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "draft-916-v7"

{"deliveryNote":"Để trước cửa"}
~~~

The current ETag is now `"draft-916-v8"`, so the condition fails:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Resource has changed",
  "status": 412,
  "code": "STALE_EDIT",
  "detail": "The draft has changed. Please load the new version before saving."
}
~~~

**Correct outcome:** B's request **does not overwrite** A's new address. Client B can GET the draft again, display the diff, or reapply its own change onto the new version if the user confirms.

### 5.1. Timeline for Preventing Lost Updates

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant S as API
    participant DB as Database
    participant B as Client B
    A->>S: GET /drafts/ord_916
    S-->>A: 200 + ETag "v7"
    B->>S: GET /drafts/ord_916
    S-->>B: 200 + ETag "v7"
    A->>S: PATCH If-Match "v7"
    S->>DB: UPDATE ... WHERE version=7
    DB-->>S: affected rows = 1, version=8
    S-->>A: 204 + ETag "v8"
    B->>S: PATCH If-Match "v7"
    S->>DB: UPDATE ... WHERE version=7
    DB-->>S: affected rows = 0
    S-->>B: 412 Precondition Failed
    B->>S: GET /drafts/ord_916
    S-->>B: 200 + ETag "v8" + new data
~~~

In the diagram, `"v7"`/`"v8"` are just shorthand labels. The guarantee does not lie in the client flow diagram, but in the **atomic conditional UPDATE or equivalent optimistic locking**.

### 5.2. How Is the `If-Match` Condition Evaluated?

If a request includes `If-Match`, the server evaluates the validator against the **selected representation of the target resource** per HTTP semantics; for entity tags, strong comparison is used. The condition is true when at least one strong tag in the list matches the current tag; the wildcard `*` means a current representation of the resource exists, **not** "the version I just read is still current."

~~~http
If-Match: "v7", "v8"
If-Match: *
~~~

These are valid HTTP syntax in appropriate cases, but an API intended for lossless editing may **mandate accepting only a specific strong ETag** in its form-saving interface. `If-Match: *` is insufficient to prevent lost updates because it only requires the resource to currently exist. If you restrict syntax this way, document it and return an appropriate request error for unsupported values; never interpret `*` as the latest version.

### 5.3. Distinguishing `If-Match` and `If-None-Match`

| Header | Common Purpose | Matching Mode for ETag |
|---|---|---|
| `If-Match` | Modify only if the current validator matches; prevent lost updates | **Strong comparison** |
| `If-None-Match` | Conditional GET to avoid re-downloading body when cache is still valid; `*` can be used to create a resource only if absent | **Weak comparison** |

Conditional GET example:

~~~http
GET /v1/order-drafts/ord_916 HTTP/1.1
Host: api.example.test
If-None-Match: "draft-916-v8"
Authorization: Bearer <access-token>
~~~

If the matching representation has not changed and other conditions hold, the server can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "draft-916-v8"
Cache-Control: private, max-age=10
~~~

`304` pertains to cache validation for GET/HEAD requests, **not the outcome when `If-Match` fails on a PATCH**. For un-preconditioned changes, `If-None-Match: *` can guard a PUT with create-if-absent semantics, but that logic differs from "which version am I editing."

### 5.4. `Last-Modified` and `If-Unmodified-Since`

Another option is to use:

~~~http
Last-Modified: Wed, 18 Nov 2026 09:00:00 GMT
~~~

The client sends `If-Unmodified-Since` to modify only if the resource has not changed since the given timestamp. This approach suffers from **time resolution** issues, clock skew, and multiple updates within the same second; strong ETag/If-Match should be preferred for contended forms. Per HTTP condition evaluation precedence, if `If-Match` is present then `If-Unmodified-Since` is ignored for that precondition evaluation; do not combine them arbitrarily and alter standard semantics.

## 6. HTTP Status Codes: Which Error Matches Which Scenario?

| Scenario | Typically Appropriate Status | Notes |
|---|---|---|
| Current GET succeeds | `200 OK` + representation, ETag | Client stores validator |
| Conditional GET hits cache | `304 Not Modified` | Only applies under valid GET/HEAD conditions |
| Resource creation succeeds | `201 Created` + Location | When creating a new resource per contract |
| PATCH/PUT succeeds with body | `200 OK` | May return new ETag/representation |
| PATCH/PUT succeeds without body | `204 No Content` | Do not send a body in 204 |
| `If-Match` sent but does not match | **`412 Precondition Failed`** | Must not overwrite when condition is false; standard exception exists for previously completed requests as noted below |
| API requires conditional write, request omits precondition | **`428 Precondition Required`** | API policy mandates version checking |
| Cannot update due to **business state** | `409 Conflict` | E.g., draft already confirmed, address cannot be changed even with fresh validator |
| Invalid request body/syntax | `400 Bad Request` or `422 Unprocessable Content` per convention | Distinct from version conflict |
| Unauthenticated or unauthorized | `401` / `403` | Precondition does not replace authorization |
| Resource not found or not disclosed | `404 Not Found` | May hide existence per policy |
| Too many requests | `429 Too Many Requests` | Client backs off; do not treat 429 as a version conflict |
| Backend temporarily unavailable | `503 Service Unavailable` | Do not blindly retry unconditional writes |

**Precise note:** HTTP permits an exception when an `If-Match` condition is currently false but the server determines the state-changing request **already succeeded previously** (e.g., a duplicate request after a lost response) and returns a success status within protocol constraints. Do not turn this exception into a shortcut to "just write anyway if it doesn't match." This lesson's contract chooses the straightforward rule: a new stale edit receives `412`; retrying an old request must be designed separately with idempotency/deduplication if needed.

### 6.1. When to Return `428 Precondition Required`?

If an endpoint protects edits by version, a request without `If-Match`:

~~~http
PATCH /v1/order-drafts/ord_916 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access-token>

{"deliveryNote":"Để trước cửa"}
~~~

Response:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "code": "IF_MATCH_REQUIRED",
  "detail": "Please GET the resource and send the strong ETag using If-Match."
}
~~~

`428` indicates that **the server requires the request to be conditional**. `412` indicates that **the supplied precondition was not met**. Never swap the two statuses so the client can display the right remediation.

### 6.2. When to Return `409 Conflict`?

Even when the client sends the current ETag, business rules may block the edit. For example, the draft has already been confirmed as an order:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/draft-not-editable",
  "title": "Draft is no longer editable",
  "status": 409,
  "code": "DRAFT_NOT_EDITABLE",
  "detail": "The order has already been confirmed so the address cannot be changed via this operation."
}
~~~

If `If-Match` already mismatches from the start, the standard HTTP precondition outcome is `412` per evaluation order; once the precondition matches, the server still must evaluate business rules that may yield `409`. Do not leak unauthorized resource state or details merely to explain a conflict.

## 7. Critical Guarantee: Version Check Must Be Atomic with the Write

A controller written like this **is still wrong** without a synchronization mechanism:

~~~java
// ANTI-PATTERN: separate check and write, leaving a race window.
OrderDraft draft = repository.findById(id).orElseThrow();
if (!ifMatch.equals(makeEtag(draft.getVersion()))) {
    throw new StaleEditException();
}
// Another client can write between the check line and the save line.
draft.setDeliveryNote(request.note());
repository.save(draft);
~~~

Two concurrent requests can both read version 7, both pass the `if` check, and then overwrite each other. Non-atomic **check-then-act** is a TOCTOU (time-of-check to time-of-use) bug.

### 7.1. Compare-and-Swap Conditional Update

An illustration using SQL:

~~~sql
UPDATE order_drafts
SET delivery_note = :new_note,
    version = version + 1
WHERE public_id = :public_id
  AND tenant_id = :tenant_from_auth
  AND owner_id = :owner_from_auth
  AND version = :expected_version
  AND status = 'DRAFT';
~~~

The server checks the updated row count:

- **1 row:** precondition/version and business conditions in `WHERE` held; the transaction updated successfully.
- **0 rows:** the resource may have changed, been deleted, be outside permission scope, or no longer be `DRAFT`. The server needs an error classification policy that **does not leak unauthorized data**; do not automatically assume every case is a stale update.

Key point: the DB performs the version comparison and update in **one atomic operation**. Depending on the DB/transaction, ensure post-write reads, commit, triggers, outbox, and secondary mutations are organized consistently as well.

### 7.2. JPA Optimistic Locking

JPA can use:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class OrderDraftEntity {
    @Id
    private Long id;

    private String publicId;
    private String tenantId;
    private String ownerId;
    private String status;
    private String shippingAddress;
    private String deliveryNote;

    @Version
    private long version;

    // Getters/setters and mappings omitted for brevity.
}
~~~

Within a transaction, JPA uses the version to detect if the row changed between read and flush/commit. One of two competing operations may receive `OptimisticLockException` (or the corresponding Spring-translated exception). The server maps a **conditional write version conflict** to `412`, rather than returning a stack trace or `500` error to the client.

**Condition:** other write components must also respect version discipline; a native SQL update bypassing version or a batch job updating a column included in the representation without incrementing version can break the guarantee. Do not assume merely adding `@Version` to an entity automatically protects all other write paths in the system.

### 7.3. Distinguishing the Public Validator from the DB Lock

The client only knows the strong ETag such as `"draft-916-v7"`. The server can map it to version 7 or verify it against a representation fingerprint, but the client neither needs nor ought to know this implementation detail. On the backend:

~~~text
HTTP If-Match (opaque ETag)
       -> identify strong validator
       -> check representation version client read
       -> optimistic lock/CAS on actual data
       -> commit + generate new ETag
       -> return 200/204 or 412 on conflict
~~~

If multiple data sources contribute to building a representation, checking a single DB row is insufficient: design the version boundary to match the exposed resource or choose smaller resources/representations that can be consistently locked/validated.

## 8. PATCH and PUT: Choosing the Granularity of Change by Business Semantics

### 8.1. PUT Replacing a Representation Can Accidentally Restore Stale Fields

A full-replacement PUT typically carries fields the client read before editing:

~~~http
PUT /v1/order-drafts/ord_916 HTTP/1.1
Content-Type: application/json
If-Match: "draft-916-v7"

{
  "shippingAddress": "12 Nguyễn Trãi",
  "deliveryNote": "Để trước cửa"
}
~~~

If version 8 already contains address `58 Lê Lợi`, the server must reject with `412` rather than restoring `12 Nguyễn Trãi`. Furthermore, the API must define which fields belong to the **PUT-replaceable state**; do not let clients assign payment status, owner, or creation timestamp just because those appear in the GET JSON.

### 8.2. PATCH Reduces Payload Size but Does Not Automatically Solve Concurrency

JSON Merge Patch example:

~~~http
PATCH /v1/order-drafts/ord_916 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "draft-916-v7"

{"deliveryNote":"Để trước cửa"}
~~~

Only `deliveryNote` is requested to change. If client A edits `shippingAddress`, a minimal per-field patch could preserve both changes **if the domain allows it and the backend processes it atomically**. However:

- Two clients editing `deliveryNote` itself can still overwrite each other.
- Address and delivery note may have coupled invariants; applying each field independently is not always safe.
- JSON Merge Patch defines `null` as removing a field from an object; arrays are typically replaced wholesale, not merged element-by-element.
- JSON Patch (`application/json-patch+json`) uses a different operation-list format and can use `test` to express payload-level preconditions. That does not automatically replace resource-wide conditional request/versioning strategies.

For form-editing problems, using `If-Match` whether with PUT or PATCH lets the server block changes built on stale representations. If you want to automatically merge different fields, build explicit merge rules and prove business invariants remain valid.

### 8.3. Some Operations Should Be Dedicated Commands

For example, "confirm payment" or "cancel placed order" is not merely updating `status` via PATCH. Business commands have their own validation and invariants, and may involve idempotency and asynchronous processing. In such cases resource contention still must be resolved, yet clients should not be allowed to set arbitrary states directly.

## 9. Java/Spring: Reference Architecture Protecting Edit Operations

The example focuses on a draft resource with **one supported JSON representation**, where user-editable fields are `shippingAddress` and `deliveryNote`. To make replacement semantics clear, the endpoint uses `PUT` with a **full edit DTO**, not directly a JPA entity. Classes are illustrated in parts; to run as a real application you must configure Spring MVC, Validation, Security, database, repository, transactions, and exception handlers.

### 9.1. Defining DTOs Separate from Persistence

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ReplaceDraftRequest(
    @NotBlank @Size(max = 200) String shippingAddress,
    @Size(max = 500) String deliveryNote
) {}

public record DraftResponse(
    String id,
    String shippingAddress,
    String deliveryNote,
    String status
) {}

// DTO returned from application service along with validator.
// ETag is opaque at the HTTP layer; no need to expose a "version" field publicly.
public record VersionedDraft(
    DraftResponse response,
    String strongEtag
) {}
~~~

Fields `id`, `status`, `ownerId`, `tenantId`, `version`, and `internalNote` are **not** in the request DTO. The client cannot control them via PUT. If an API chooses PUT replacing the entire resource with a different representation, the contract must clearly publish which fields the client may modify and which values are server-controlled.

With this DTO, `deliveryNote == null` is defined as having no note in a **replacement request**; not "keep unchanged" as some mistakenly assume when using PATCH. When independent field changes are needed, design PATCH with an explicit media type while still enforcing preconditions.

### 9.2. HTTP Controller: GET Issues ETag, PUT Requires If-Match

~~~java
import java.security.Principal;
import jakarta.validation.Valid;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/order-drafts")
public class OrderDraftController {
    private final OrderDraftService drafts;

    public OrderDraftController(OrderDraftService drafts) {
        this.drafts = drafts;
    }

    @GetMapping("/{id}")
    public ResponseEntity<DraftResponse> read(
            @PathVariable String id, Principal principal) {
        VersionedDraft current =
            drafts.readAuthorized(principal.getName(), id);
        return ResponseEntity.ok()
            .eTag(current.strongEtag())
            .cacheControl(CacheControl.noStore())
            .body(current.response());
    }

    @PutMapping(path = "/{id}", consumes = "application/json")
    public ResponseEntity<DraftResponse> replace(
            @PathVariable String id,
            @RequestHeader(value = "If-Match", required = false)
                String ifMatch,
            @Valid @RequestBody ReplaceDraftRequest request,
            Principal principal) {
        if (ifMatch == null || ifMatch.isBlank()) {
            throw new MissingPreconditionException();
        }

        VersionedDraft updated = drafts.replaceAuthorized(
            principal.getName(), id, ifMatch, request);
        return ResponseEntity.ok()
            .eTag(updated.strongEtag())
            .cacheControl(CacheControl.noStore())
            .body(updated.response());
    }
}
~~~

The controller returns `200` + the new representation after PUT, whereas the PATCH example in Section 5 uses `204` without a body. Both are valid options depending on the contract; the new ETag must match the representation actually returned by the response.

`Principal` is only trustworthy after Spring Security has authenticated the request and bound the identity properly. If principal is absent, return `401` or handle accordingly; do not rely solely on parameter naming. Never use a client-submitted ID as proof of ownership.

### 9.3. Application Service Checking Version and Committing

The following snippet illustrates **two layers of protection**: comparing ETag before applying changes and JPA optimistic locking at flush/commit. Executing these steps must occur inside an appropriate transaction.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.transaction.Transactional;

public class OrderDraftService {
    private final OrderDraftRepository repository;
    private final DraftMapper mapper;
    private final EntityManager entityManager;

    public OrderDraftService(
            OrderDraftRepository repository,
            DraftMapper mapper,
            EntityManager entityManager) {
        this.repository = repository;
        this.mapper = mapper;
        this.entityManager = entityManager;
    }

    @Transactional
    public VersionedDraft replaceAuthorized(
            String authenticatedUser,
            String publicId,
            String ifMatch,
            ReplaceDraftRequest request) {
        // Lookup is already scoped by user/tenant; real method must enforce
        // proper policy and avoid leaking unauthorized resources.
        OrderDraftEntity entity = repository
            .findVisibleForWrite(authenticatedUser, publicId)
            .orElseThrow(ResourceNotFoundException::new);

        // HTTP precondition is compared against the current strong validator.
        // A full API should parse If-Match according to HTTP grammar.
        String currentTag = mapper.strongEtag(entity);
        if (!isSingleSupportedStrongTag(ifMatch)) {
            throw new InvalidPreconditionSyntaxException();
        }
        if (!currentTag.equals(ifMatch)) {
            throw new StaleDraftException();
        }
        if (!"DRAFT".equals(entity.getStatus())) {
            throw new DraftStateConflictException();
        }

        entity.setShippingAddress(request.shippingAddress());
        entity.setDeliveryNote(request.deliveryNote());

        // @Version detects whether another transaction has written
        // the same entity since the row was read.
        entityManager.flush();

        return new VersionedDraft(
            mapper.toResponse(entity),
            mapper.strongEtag(entity));
    }

    private static boolean isSingleSupportedStrongTag(String tag) {
        // Illustrative contract supports only a single specific strong tag.
        // Rejects wildcards, weak tags, or multi-tag lists.
        return tag != null
            && tag.matches("\"draft-[A-Za-z0-9_-]+-v[0-9]+\"");
    }

    @Transactional
    public VersionedDraft readAuthorized(
            String authenticatedUser, String publicId) {
        OrderDraftEntity entity = repository
            .findVisibleForRead(authenticatedUser, publicId)
            .orElseThrow(ResourceNotFoundException::new);
        return new VersionedDraft(
            mapper.toResponse(entity),
            mapper.strongEtag(entity));
    }
}
~~~

In this pattern, `OrderDraftRepository`, `DraftMapper`, and the exceptions are application interfaces/classes to be implemented. The entity from Section 7 is assumed to have the necessary getters/setters and `@Version`. If using `jakarta.transaction.Transactional` for reads, you may substitute `org.springframework.transaction.annotation.Transactional(readOnly = true)` for optimization when the project uses Spring transaction management.

**Be careful about atomicity:** `currentTag.equals(ifMatch)` only detects that the client is stale **at the time the service reads the row**. Two transactions can read the same version and both pass the comparison. At `flush()` or commit, `@Version` must cause **one transaction to fail**; if all write paths follow version discipline, "two PUTs both winning" cannot occur. If `@Version` is omitted or updates are done via unconditional native SQL, checking the ETag only in the application layer is insufficient.

### 9.4. An Illustrative ETag Mapper

~~~java
public final class DraftMapper {
    public DraftResponse toResponse(OrderDraftEntity e) {
        return new DraftResponse(
            e.getPublicId(),
            e.getShippingAddress(),
            e.getDeliveryNote(),
            e.getStatus());
    }

    public String strongEtag(OrderDraftEntity e) {
        // Valid only under the ASSUMPTION: every JSON representation change
        // increments version, with no other content variants.
        return "\"draft-" + e.getPublicId()
            + "-v" + e.getVersion() + "\"";
    }
}
~~~

The tag in the snippet includes the public ID (e.g., `"draft-ord_916-v7"`), whereas strings like `"draft-916-v7"` in the HTTP examples are standalone illustrative labels. In a real API, choose **one consistent ETag generation scheme** across GET, PUT, and PATCH. Do not use raw string concatenation with arbitrary IDs in production; restrict/encode values or use an appropriate HMAC/hash to ensure valid entity-tag syntax and avoid placing sensitive data in headers.

Do not copy this snippet and claim a strong ETag for a response composed from other services. When parts of the representation do not track `@Version`, you need a validator reflecting the entire response or a different resource model, as analyzed in Section 4.2.

### 9.5. Mapping Exceptions to 412, 428, and 409

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DraftProblemHandler {
    @ExceptionHandler(InvalidPreconditionSyntaxException.class)
    ProblemDetail invalidPrecondition() {
        return problem(
            HttpStatus.BAD_REQUEST,
            "INVALID_IF_MATCH", "Unsupported If-Match format");
    }

    @ExceptionHandler(MissingPreconditionException.class)
    ProblemDetail missingPrecondition() {
        return problem(
            HttpStatus.PRECONDITION_REQUIRED,
            "IF_MATCH_REQUIRED", "A strong If-Match is required");
    }

    @ExceptionHandler({
        StaleDraftException.class,
        ObjectOptimisticLockingFailureException.class
    })
    ProblemDetail staleEdit() {
        return problem(
            HttpStatus.PRECONDITION_FAILED,
            "STALE_EDIT", "Read the newest draft before saving");
    }

    @ExceptionHandler(DraftStateConflictException.class)
    ProblemDetail stateConflict() {
        return problem(
            HttpStatus.CONFLICT,
            "DRAFT_NOT_EDITABLE", "Draft state does not allow editing");
    }

    private ProblemDetail problem(
            HttpStatus status, String code, String detail) {
        ProblemDetail p = ProblemDetail.forStatus(status);
        p.setType(URI.create(
            "https://api.example.test/problems/" + code));
        p.setDetail(detail);
        p.setProperty("code", code);
        return p;
    }
}
~~~

The snippet above is illustrative only. When using Hibernate/JPA, an optimistic conflict may surface as a Jakarta exception or another variant; verify actual translation at the Spring/repository layer. Only convert **optimistic conflicts of a conditional write endpoint** to `412`; do not catch every `ObjectOptimisticLockingFailureException` across all use cases and declare them all failed HTTP preconditions. An application can define a dedicated exception and map it at a clear boundary.

If the mapper returns the entity after `flush()` while transaction commit or an external dependency action can still fail, do not send a success status before the corresponding commit boundary completes. With `@Transactional` on the service, the proxy normally finishes the transaction before the controller builds the response, but actual failure modes of the application must be tested.

### 9.6. Authentication, Tenant Scope, and Non-Leaking Errors

`findVisibleForRead`/`findVisibleForWrite` must enforce user and tenant policies. Do not let a client access another tenant's ID and infer from `412` what version the resource is at. The order of auth, authorization checks, and conditional write must be designed not to disclose unauthorized resource content.

If a user lacks permission, `403` or `404` may be used per existence-hiding policy. Do not return the current ETag and representation to an unauthorized caller merely to help them resolve a conflict. When receiving a strong `If-Match`, the server must still validate **business state** (`DRAFT` or not) and input validation.

## 10. Alternative Path: Using a Single Atomic UPDATE Statement

For very simple endpoints, it is not always necessary to load the whole entity and flush via an ORM. A conditional SQL update can be used:

~~~sql
UPDATE order_drafts
SET shipping_address = :new_address,
    delivery_note = :new_note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE public_id = :id
  AND tenant_id = :authorized_tenant
  AND owner_id = :authorized_user
  AND status = 'DRAFT'
  AND version = :expected_version;
~~~

Check the affected row count and handle accordingly:

~~~text
affectedRows = executeConditionalUpdate(...)
if affectedRows == 1:
    COMMIT
    return 200/204 + accurately determined new validator
else:
    check resource/permission/state per policy
    return appropriate 404/403/409/412 without overwriting
~~~

**Do not fabricate a new ETag by assuming the version is always right if the commit has not succeeded.** With databases supporting `RETURNING`, the new version can be obtained from the UPDATE statement; another option is re-reading within the same transaction or querying post-commit under appropriate consistency rules.

Distinguish clearly:

- **Expected version** is derived from the client's strong ETag.
- **Actual current version** should only be disclosed if the caller is authorized.
- **Business predicate** can block an update even when the version matches.
- **Infrastructure errors** during query/commit must map to appropriate HTTP errors, never conflated with `412`.

If a request creates a row and updates multiple tables/writes to an outbox, the compare-and-swap operation must lie inside a transaction ensuring all related business changes commit together. HTTP preconditions do not replace that transaction.

## 11. Client Behavior Upon Receiving 412: Do Not Auto-Overwrite

Client B receiving `412` should not immediately GET the latest ETag and re-send **the same old payload**. Doing so **nullifies** lost-update protection: the client merely fetches a fresh validator to overwrite someone else's just-committed data.

### 11.1. Conscious Handling Flow

~~~mermaid
flowchart TD
    A["GET resource + ETag"] --> B["User edits form"]
    B --> C["PUT/PATCH + If-Match"]
    C --> D{"HTTP status?"}
    D -- "200/204" --> E["Save succeeded; keep new ETag"]
    D -- "412" --> F["GET latest representation"]
    F --> G["Compare base, local changes, remote"]
    G --> H{"Can merge safely?"}
    H -- "No" --> I["Display conflict; user decides"]
    H -- "Yes, per domain rules" --> J["Build new payload from latest version"]
    I --> J
    J --> K["Resubmit with new ETag after confirmation"]
    K --> D
    D -- "428" --> L["Read ETag and send conditional request"]
    D -- "409" --> M["Explain state conflict; do not force write"]
    D -- "401/403/404" --> N["Handle auth/resource error"]
    D -- "429/503" --> O["Backoff per contract"]
~~~

This flow does not advise the client to automatically retry indefinitely. When a request has side effects beyond updating a row, separate idempotency, timeout, and retry conditions must be considered.

### 11.2. Comparing Three Versions During Conflict Resolution

A UI can retain:

- **Base:** the representation the user started editing (version 7).
- **Local:** the data the user changed relative to base.
- **Remote:** the latest representation on the server (version 8).

Example:

| Field | Base v7 | B's Local | A's Remote v8 | Suggestion |
|---|---|---|---|---|
| `shippingAddress` | 12 Nguyễn Trãi | 12 Nguyễn Trãi | 58 Lê Lợi | Keep remote, since B did not edit this field |
| `deliveryNote` | Giao giờ hành chính | Để trước cửa | Giao giờ hành chính | Can keep local if domain allows |

If the domain considers the two fields independent, they can be merged into the new address + new note and submitted with version 8. However, if both edited `shippingAddress`, or delivery note depends on the address, the client needs an explicit decision; never automatically treat B's update as "newer" and therefore right.

### 11.3. Offline Editing

A mobile app might hold a draft while offline. An hour later, the old validator no longer matches. `If-Match` remains valuable: it **detects** the conflict, though it does not guarantee automatic resolution. Offline design should store the base ETag/representation, edit timestamp, local changes, and merge policy. For real-time collaborative document systems, specialized models such as operational transformation or CRDTs may be needed; do not expect a single ETag to solve all merging.

## 12. Idempotency Differs from Concurrency Control

Two concepts are frequently conflated:

| Mechanism | Question Answered | Example |
|---|---|---|
| **`If-Match` / OCC** | "Am I editing the exact version I read?" | Prevent client B from overwriting A's change |
| **`Idempotency-Key`** | "I already sent this exact request; will a retry cause a second effect?" | Client loses POST order-creation response, yet retry does not create a second order |
| **Business constraint** | "Even with no duplicate request and a valid version, is the action legal?" | A shipped order cannot be cancelled directly |

### 12.1. When a PUT/PATCH Response Is Lost

A client sends `PUT` with `If-Match: "v7"`, the server commits version 8, but the response is lost. When the client retries the **exact same request** with `"v7"`, it may receive `412` because the precondition no longer matches. This **does not necessarily mean the first attempt failed**.

How to handle:

1. The client GETs the latest state and checks whether the resource reflects the intended change; note that another client may have acted afterward.
2. If the endpoint has an idempotency mechanism designed for side-effecting changes, use an appropriate request key and reconciliation data.
3. Do not drop `If-Match` on retry just to "make sure it succeeds this time."
4. Do not assume two invocations will return identical status codes: HTTP idempotency does not require identical responses.

### 12.2. When POST Commands Run Concurrently

Two clients concurrently calling `POST /orders/{id}/confirmations` could both send the same old ETag. If the business allows confirming only once, the backend still needs transactions, unique constraints, domain state, and/or idempotency. Do not replace business safeguards with "we already have an ETag," because a workflow may touch multiple resources and services.

## 13. Caching, Conditional GET, and Consistency

### 13.1. Cached Representations Can Still Be Stale

A client may receive a representation from cache with ETag `v7` while the origin already holds `v8`. This does not cause data loss if the server **always verifies `If-Match` at the origin/authoritative store** before writing. A `412` response instructs the client to refresh and merge.

A proxy must not decide on its own that a conditional PUT/PATCH succeeds merely because it holds a v7 cached entry. For APIs with authorized caches or read replicas, ensure conditional writes validate against **current committed state**, not a lagging replica.

### 13.2. Using ETag for Reads and Writes Are Related but Have Different Goals

| Scenario | Request Header | Typical Response | Goal |
|---|---|---|---|
| Initial GET | Unconditional | `200` + ETag | Obtain representation and validator |
| Cache-validating GET | `If-None-Match` | `304` or `200` | Reduce payload transfer when representation is unchanged |
| PUT/PATCH edit | `If-Match` | `200/204` or `412` | Prevent writing from a stale version |
| PUT create-if-absent | `If-None-Match: *` | `201` or `412` | Avoid overwriting an existing resource |

A resource can choose `Cache-Control: no-store` because it contains sensitive data while **still issuing `ETag` to support conditional writes**. Using ETag does not force a response to be cached. If an API uses `private, max-age=...`, privacy requirements, staleness tolerance, and appropriate refresh affordances must be considered.

### 13.3. ETag and Representation Variants

If the same URI serves JSON and XML, or JSON varying by language/permissions, representations with different content may require different validators. Do not share one strong ETag across all variants merely because they share a row version if they do not satisfy strong matching requirements.

When designing protection for PUT/PATCH, pick **a clear updatable representation** and a stable validator rule so clients know which ETag to return. If conditions cannot be accurately reconciled with resource logic, consider separate sub-resources, an aggregate version, or preconditions in a command-specific contract.

## 14. OpenAPI: Preconditions Must Be Published as Part of the Contract

An API documenting only "PUT updates draft" without mentioning the `If-Match` requirement leaves clients confused when they receive `428`. OpenAPI should describe:

- Resource URI and request schema.
- Required `If-Match` header and how to retrieve the strong ETag from GET.
- `200`/`204` responses accompanied by the new ETag.
- `412` when the current validator mismatches, `428` when the precondition is missing.
- `409` on domain conflict, `401/403/404` when unauthorized/missing.
- Problem Details and retry/refresh rules.

Abbreviated OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Order Draft API
  version: 1.0.0
paths:
  /v1/order-drafts/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema: {type: string}
    get:
      summary: Read draft and current strong ETag
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Authorized draft
          headers:
            ETag:
              required: true
              description: Strong validator of the draft representation
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Draft'
        '304':
          description: Representation unchanged on GET with If-None-Match
        '401':
          description: Authentication required
        '404':
          description: Draft not found or not disclosed
    put:
      summary: Conditionally replace editable fields of draft
      security:
        - bearerAuth: []
      parameters:
        - name: If-Match
          in: header
          required: true
          description: |
            Strong ETag retrieved from GET draft.
            This contract requires a specific strong validator,
            rejecting wildcards or multi-ETag lists.
          schema: {type: string}
          example: '"draft-ord_916-v7"'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ReplaceDraftRequest'
      responses:
        '200':
          description: Draft updated, returns new representation and ETag
          headers:
            ETag:
              required: true
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Draft'
        '400':
          description: Invalid request or unsupported precondition syntax
        '401':
          description: Authentication required
        '403':
          description: Forbidden
        '404':
          description: Draft not found or not disclosed
        '409':
          description: Domain state does not allow update
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '412':
          description: Stale or mismatched validator
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '428':
          description: Missing precondition per API policy
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Draft:
      type: object
      required: [id, shippingAddress, status]
      properties:
        id: {type: string}
        shippingAddress: {type: string}
        deliveryNote:
          type: [string, 'null']
        status:
          type: string
          enum: [DRAFT, CONFIRMED]
    ReplaceDraftRequest:
      type: object
      required: [shippingAddress]
      additionalProperties: false
      properties:
        shippingAddress:
          type: string
          minLength: 1
          maxLength: 200
        deliveryNote:
          type: [string, 'null']
          maxLength: 500
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
~~~

**Note:** OpenAPI `required: true` only documents the header requirement for clients/tooling; it does not automatically force the server to return `428`. The runtime must enforce it, and contract tests must verify it. Similarly, `additionalProperties: false` in the schema does not make Jackson reject unknown fields unless the runtime is configured accordingly.

OpenAPI allows describing multiple success codes such as `200` or `204`, but you should pick **one primary behavior** per endpoint to avoid confusing clients. For instance, here `200` + body + ETag is chosen when PUT succeeds; the PATCH response in Section 5 illustrates the `204` option.

## 15. Testing: Must Reproduce Race Conditions, Not Just Sequential Requests

If you only test:

~~~text
GET version 7
PUT If-Match version 7 => 200
PUT If-Match version 7 => 412
~~~

you have only verified that the server detects a **sequentially stale request**. You have not proved that two truly concurrent requests cannot both win in the gap between check and save. Both kinds of tests are required.

### 15.1. Contract Test Matrix

| Scenario | Expectation |
|---|---|
| Authorized GET draft | `200` and strong ETag, valid schema |
| GET with matching If-None-Match | `304` when condition valid, no body |
| PUT with valid strong ETag | `200` + new body, strong ETag changes |
| PATCH with valid strong ETag | `200/204` per contract, out-of-scope fields preserved |
| PUT without `If-Match` | `428`, DB unchanged |
| PUT with stale `If-Match` | `412`, DB unchanged |
| PUT with weak ETag | Must not count as strong match; error per contract |
| PUT with `If-Match: *` | Must not bypass the API's specific-version requirement |
| PUT with multiple ETags when API allows only one | Rejected per contract; do not silently pick the first tag |
| PUT with ETag from wrong resource | Write disallowed, unauthorized resource not leaked |
| GET after successful PATCH | Returns latest representation and ETag |
| Two competing PUTs with same ETag | Exactly one change wins, the other is blocked |
| Request with valid ETag on confirmed draft | `409` if domain forbids editing and precondition passed |
| Cross-tenant user knowing ID/ETag | `403` or `404`, no data read or written |
| Token revoked after GET | Must not allow PUT with old ETag once permission is gone |
| Client retry after lost response | Does not automatically create duplicate effects; retry rules documented |
| Native SQL update omitting version | Test detects unchanged validator or lost update |
| Two different service instances | OCC still works via DB, not relying on in-memory locks |
| Stale ETag returned by cache/replica | Conditional write at authoritative origin still blocks stale edit |
| Uneditable field in JSON | No mass assignment, proper validation message |

### 15.2. Periodic Testing with curl

Retrieve representation and ETag:

~~~bash
curl -i "https://api.example.test/v1/order-drafts/ord_916" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Accept: application/json"
~~~

Send conditional change (substituting the exact ETag received from the server):

~~~bash
curl -i -X PUT "https://api.example.test/v1/order-drafts/ord_916" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -H 'If-Match: "draft-ord_916-v7"' \
  -d '{"shippingAddress":"58 Lê Lợi","deliveryNote":"Giao giờ hành chính"}'
~~~

Resend the old ETag with different content to observe `412`:

~~~bash
curl -i -X PUT "https://api.example.test/v1/order-drafts/ord_916" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -H 'If-Match: "draft-ord_916-v7"' \
  -d '{"shippingAddress":"12 Nguyễn Trãi","deliveryNote":"Để trước cửa"}'
~~~

URLs, tokens, and ETags are **illustrative values**, not live endpoints. If running tests in Windows PowerShell, shell quoting/escaping rules may differ from bash examples. For a resource edited by someone else during testing, evaluate results against the actual version.

### 15.3. MockMvc Illustrating HTTP Preconditions

~~~java
// Illustrative assertions; requires @WebMvcTest, mocked service, principal,
// exception handler, and valid test data. Not a standalone class.

mockMvc.perform(get("/v1/order-drafts/ord_916"))
    .andExpect(status().isOk())
    .andExpect(header().exists("ETag"));

mockMvc.perform(put("/v1/order-drafts/ord_916")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"shippingAddress":"58 Lê Lợi","deliveryNote":"Giao giờ hành chính"}
            """))
    .andExpect(status().isPreconditionRequired());

mockMvc.perform(put("/v1/order-drafts/ord_916")
        .header("If-Match", "\"draft-ord_916-v7\"")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"shippingAddress":"12 Nguyễn Trãi","deliveryNote":"Để trước cửa"}
            """))
    .andExpect(status().isPreconditionFailed());
~~~

The mock service must be configured to throw the appropriate exception for stale requests. Controller tests alone do not prove DB CAS works; integration tests against real persistence are required. Tests must assert that **the DB did not change** on `412`, not merely inspect the status code.

### 15.4. Concurrency Test with a Synchronization Barrier

Integration test design:

~~~text
1. Prepare DB: draft ord_916 version 7, address=A0, note=N0.
2. Both client A and B GET the same strong ETag version 7.
3. Create two threads A/B; use a barrier so they send PUT concurrently.
4. A wants {address=A1, note=N0}; B wants {address=A0, note=N1}.
5. Collect both responses and final DB state.
6. Expect exactly one request succeeds (200), one receives 412.
7. DB must reflect the exact full payload of the winning request.
8. No invalid mixed state or lost version increment may occur.
~~~

A minimal Java concurrency test pattern (`sendPut` and fixtures must be implemented in a real integration test):

~~~java
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.assertEquals;

CountDownLatch ready = new CountDownLatch(2);
CountDownLatch fire = new CountDownLatch(1);

ExecutorService pool = Executors.newFixedThreadPool(2);
try {
    Future<Integer> a = pool.submit(() -> {
        ready.countDown();
        fire.await();
        return sendPut("A1", "N0", sharedEtag);
    });
    Future<Integer> b = pool.submit(() -> {
        ready.countDown();
        fire.await();
        return sendPut("A0", "N1", sharedEtag);
    });
    if (!ready.await(5, TimeUnit.SECONDS)) {
        throw new AssertionError("Workers not ready");
    }
    fire.countDown();
    Set<Integer> outcomes = Set.of(a.get(), b.get());
    assertEquals(Set.of(200, 412), outcomes);
} finally {
    pool.shutdownNow();
}
~~~

This snippet illustrates test synchronization logic and does not run standalone: `sendPut`, `sharedEtag`, database fixtures, and imports/test class must be provided. **A single concurrent run does not guarantee both transactions read the same version before writing**; to reproduce check-then-act bugs deterministically, integration tests should place a hook/barrier at the service/repository layer right after reading the version and before writing (in a controlled test environment), or run repeated stress tests on real concurrent infrastructure.

Also test "two edits on non-overlapping fields" according to the chosen merge policy. With the replacement PUT + `If-Match` endpoint in this lesson, only one request on the shared ETag is allowed to win; if you want both to merge successfully, that must be explicitly designed and tested behavior.

### 15.5. Fault Injection and Multi-Instance Testing

- API A and API B sharing one DB: both receive `If-Match` version 7; they must never both return success after two competing writes.
- Transaction A reads version 7, transaction B commits version 8 before A flushes: A must fail with an optimistic conflict and not commit.
- Native/batch update from another system alters exposed data: ETag/version must change or the update source must be blocked from breaking OCC.
- Connection lost after commit: the client must have a way to discover the real outcome rather than dropping the precondition to retry.
- Lagging read replica: a client might receive an old validator, yet the origin must not write based on that stale validator.
- Resource deleted/permission revoked between GET and PUT: write must fail, error per policy without leaking unauthorized data.
- Validation and domain checks must run inside the transaction/concurrency rules, not only in the UI.

## 16. Capstone Exercise: Two People Editing Delivery Information

**Context:** An API exposes `/v1/order-drafts/{id}` with shipping address, delivery note, delivery time slot, status, and internal version. Both the customer and a support agent may open the form simultaneously. The shipping address determines delivery zone and shipping fee; certain states forbid editing.

### 16.1. Requirements

1. **Draw the lost update timeline** when the customer changes the address and support changes the note, both sending full-data PUTs from the old version.
2. **Design the GET response** with a strong ETag and JSON not exposing internal fields. Explain why JPA `@Version` is only one component of the validator.
3. **Write a PUT or PATCH contract** with `If-Match`, a request DTO allowlist, and appropriate `200`/`204` responses.
4. **Define handling** for missing `If-Match` (`428`), stale ETag (`412`), confirmed draft (`409`), cross-tenant user (`403/404`), and invalid requests (`400/422`).
5. **Design an atomic write mechanism** using `@Version` or `UPDATE ... WHERE version = expected`; prove there is no race between check and write.
6. **Evaluate merging:** If address and note change independently, can they be merged? If the delivery slot depends on the address, how should that be handled?
7. **Design the UI handling for 412** using base/local/remote, with refresh/merge choices and no automatic overwrite.
8. **Write an OpenAPI spec** defining `ETag` in GET, required `If-Match` on writes, Problem Details, error codes, and security scheme.
9. **Write at least 12 tests** covering sequential requests, true concurrency, unauthorized access, domain errors, lost response, weak ETag, wildcard, stale cache, and native SQL.
10. **Propose observability:** metrics for conflict rate, latency, retries, post-merge save success rate, and alerts when two competing requests both succeed.

### 16.2. Expected Sample Output

**Initial GET:**

~~~http
HTTP/1.1 200 OK
ETag: "draft-ord_916-v7"
Content-Type: application/json

{
  "id": "ord_916",
  "shippingAddress": "12 Nguyễn Trãi",
  "deliveryNote": "Giao giờ hành chính",
  "deliverySlot": "MORNING",
  "status": "DRAFT"
}
~~~

**Client A changes address, sending valid condition:**

~~~http
PUT /v1/order-drafts/ord_916 HTTP/1.1
Content-Type: application/json
If-Match: "draft-ord_916-v7"

{
  "shippingAddress": "58 Lê Lợi",
  "deliveryNote": "Giao giờ hành chính",
  "deliverySlot": "MORNING"
}
~~~

**Server saves version 8 and responds:**

~~~http
HTTP/1.1 200 OK
ETag: "draft-ord_916-v8"
Content-Type: application/json

{
  "id": "ord_916",
  "shippingAddress": "58 Lê Lợi",
  "deliveryNote": "Giao giờ hành chính",
  "deliverySlot": "MORNING",
  "status": "DRAFT"
}
~~~

**Client B using ETag version 7 must be rejected:**

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Draft has changed",
  "status": 412,
  "code": "STALE_EDIT"
}
~~~

After `412`, client B loads the new version, identifies that A changed the address and B wants to change the note; B does not send a PUT containing the old address without user confirmation. If changing the address renders the morning slot invalid, the server must re-check the invariant upon receiving the merged payload — **merging does not automatically mean valid**.

### 16.3. Suggested Grading Rubric

| Criterion | Points |
|---|---:|
| Accurate explanation of lost update and timeline | 15 |
| Appropriate ETag/If-Match/HTTP status codes | 20 |
| Atomic write and version discipline in DB | 20 |
| DTO, validation, authorization, business invariants | 15 |
| UI handling of 412, merging, and retry/idempotency | 10 |
| OpenAPI and concurrency tests capable of catching bugs | 15 |
| Observability and operational notes | 5 |
| **Total** | **100** |

## 17. Common Anti-Patterns

| Anti-Pattern | Consequence | Alternative Design |
|---|---|---|
| Client PUTs the whole object from an old form without precondition | Overwrites others' changes | GET ETag, PUT/PATCH with If-Match |
| Controller compares ETag then repository saves without lock/version | Two requests both pass check before writing | CAS or JPA optimistic lock up to commit |
| Using weak ETag for `If-Match` | Does not satisfy strong comparison | Issue true strong validators |
| Treating `If-Match: *` as an immutable version | Only checks resource existence | Require specific strong ETag for edits |
| Using second-resolution DB timestamp as absolute version | Can miss back-to-back updates | Monotonic version/validator or appropriate fingerprint |
| Issuing ETag from one row while JSON pulls from other tables | Representation changes while validator stays unchanged | Validator reflects the entire representation |
| Catching every optimistic exception as 500 | Client cannot tell to refresh and resolve conflict | Map accurately to 412 on conditional writes |
| Using 409 for all stale If-Match cases | Conflates HTTP precondition with domain conflict | 412 for preconditions, 409 for business invariants |
| Locking only in memory of one API instance | Fails to protect contention across instances | Shared DB CAS/transactions |
| Native SQL updates fields without incrementing version | Stale ETag appears still valid | Align all write paths with version discipline |
| Client sees 412, fetches new ETag, and writes back old payload | Bypasses lost-update protection | Refresh, compare, merge consciously |
| Client modifies disallowed fields because DTO matches JPA entity | Mass assignment, unauthorized updates | DTO with editable fields only and domain checks |
| Treating ETag as write permission | Data leak, BOLA/IDOR | Resource- and tenant-scoped authn/authz |
| Only sequential tests, no race tests | Misses TOCTOU when two requests check together | Barrier tests, load/stress, and DB verification |
| Cache/replica decides write precondition | Overwrites based on stale data | Conditional write at authoritative source with proper consistency |

## 18. Checklist Before Publishing an Edit Endpoint

### HTTP Contract and Representation

- [ ] Stable resource URI, appropriate HTTP method, and request DTO.
- [ ] GET returns current representation with a true strong ETag if the API uses If-Match.
- [ ] PUT/PATCH clearly publishes editable fields and semantics of null/absent fields.
- [ ] Writes require `If-Match` per contract; missing returns 428, stale returns 412.
- [ ] `409` is reserved for domain conflicts after HTTP preconditions succeed.
- [ ] Success response returns the new ETag matching the representation or directs clients to GET again.

### Atomicity and Security

- [ ] ETag/version check is tied to an atomic update, not just an if-check in a controller.
- [ ] JPA `@Version` or CAS operates across all relevant write paths.
- [ ] Transactions/commits, locks, and outbox when needed do not expose partial results.
- [ ] Tenant/owner is verified from trusted identity, not taken from JSON.
- [ ] Authorization and business invariants are checked at write time.
- [ ] ETag contains no secrets; current version/resource is never leaked to unauthorized callers.

### Client, Testing, and Operations

- [ ] Client retains base representation + ETag, with UX for 412 and safe merging.
- [ ] Do not drop If-Match to retry; handle lost responses with reconciliation.
- [ ] OpenAPI defines ETag, If-Match, 412, 428, 409, and Problem Details.
- [ ] Tests cover missing/stale/weak ETag, wildcards, auth, and validation.
- [ ] Tests cover two truly competing requests, multi-instance setups, and native/batch writes.
- [ ] Metrics track conflict rate, retries, optimistic lock failures, and staleness.
- [ ] Cache/replicas do not bypass conditional writes at the authoritative data store.

## 19. Conclusion

**Lost updates are not a bug unique to PUT, PATCH, or JPA**; they occur when multiple clients update based on different versions and the server fails to detect or handle the conflict. The practical solution is usually **optimistic concurrency**: the server issues a strong `ETag` on GET, the client sends `If-Match` on writes, and the backend executes **a version check atomically bound to the update**.

When a precondition fails, the server returns `412 Precondition Failed` and **does not overwrite**. When the API mandates a precondition and the client omits it, use `428 Precondition Required`; when business state forbids the action despite a matching version, use `409 Conflict`. Document these rules in OpenAPI, combine them with authentication, authorization, validation, retry handling, and real concurrency testing so the API preserves edits across multiple users.
