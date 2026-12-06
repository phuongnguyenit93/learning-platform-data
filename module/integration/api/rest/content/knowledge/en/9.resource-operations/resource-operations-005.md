# Verifying Atomicity When Applying Patches

## 1. Context: PATCH updates partially, yet must never persist halfway

In REST APIs, clients often only want to change a few attributes of a resource: updating a shipping address, an order note, or account settings. The `PATCH` method allows sending a **patch document** rather than resending the entire resource representation. However, "updating a resource partially" **does not mean executing only part of the request's operations when an error occurs**.

Under HTTP PATCH semantics defined in **RFC 5789**, the server **must apply the entire set of changes in a PATCH atomically**: either all changes succeed, or none are applied. During processing, the server must never expose a partially updated representation of the resource. If the patch document cannot be applied in full, the request must fail and the resource must remain in its pre-request state.

This lesson belongs to the **Resource Operations** chapter of the `INTEGRATION_API_REST` module: designing resources, URIs, HTTP methods, status codes, and data contracts; practicing error handling, idempotency, OpenAPI, and REST API testing with Java/Spring or equivalent technologies.

After this lesson, learners will be able to:

- Explain **atomicity of a PATCH request** and distinguish it from updating a subset of fields.
- Analyze JSON Patch `add`, `remove`, `replace`, `move`, `copy`, and `test` operations, especially failures mid-sequence.
- Design read-check-modify-write workflows with transactions and version preconditions to prevent lost updates.
- Choose appropriate HTTP status codes for malformed patches, unsupported media types, unapplicable patches, conflicts, and unmet `If-Match` preconditions.
- Write tests proving **no data is modified or events emitted** when any step of a PATCH fails.
- Recognize transaction boundaries when an operation spans multiple services, databases, and external systems.

## 2. Exact definitions: "partial update" and "atomic application"

Consider a stored order resource:

```json
{
  "id": "ord-42",
  "status": "DRAFT",
  "shippingAddress": {
    "city": "Hanoi",
    "street": "1 Tran Phu"
  },
  "note": "Morning delivery",
  "version": 7
}
```

The client wants to change `shippingAddress.city` and `note`, leaving all other fields intact. A PATCH can contain two consecutive operations:

```http
PATCH /orders/ord-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json
If-Match: "order-42-v7"

[
  {"op":"replace","path":"/shippingAddress/city","value":"Da Nang"},
  {"op":"replace","path":"/note","value":"Deliver after 17:00"}
]
```

When both operations are valid, the expected outcome is:

```json
{
  "id": "ord-42",
  "status": "DRAFT",
  "shippingAddress": {
    "city": "Da Nang",
    "street": "1 Tran Phu"
  },
  "note": "Deliver after 17:00",
  "version": 8
}
```

Suppose the first operation updates the city in memory, while the second fails because the path does not exist. The server **must not commit the new city** and then return an error for the second operation. The entire resource must preserve its initial values, including the version number. In a contract that emits an `OrderUpdated` event, no "city updated" event may be emitted for the aborted transaction either.

| Term | Meaning | Mandatory? |
| --- | --- | --- |
| Partial update | Client describes only a subset of changes to a resource | Common purpose of PATCH |
| Atomic application | Either the entire change set applies, or the whole request fails | **HTTP PATCH requirement** |
| Business consistency | Resulting data satisfies domain invariants | Must be guaranteed by the system per contract |
| Concurrency control | Prevents/resolves overwriting updates from multiple clients | Needed when operations depend on a prior version |
| Idempotency | Sending the same request multiple times has the same effect as once | PATCH is **not guaranteed idempotent by default** |
| Distributed transaction | Atomic changes across multiple independent resources/systems | Not automatically provided simply by using PATCH |

A `PATCH` can be idempotent if the change logic supports it, or non-idempotent. For instance, `add` on an array can produce different results when repeated. Atomicity and idempotency are **two distinct properties**.

## 3. Patch formats to recognize

`PATCH` is an HTTP method; the semantics of the body depend on the **specific media type of the patch document**. Two common formats:

| Media type | Representation | Characteristics | Best suited for |
| --- | --- | --- | --- |
| `application/json-patch+json` | Array of operations with `op`, `path`, sometimes `from`, `value`; RFC 6902 | Ordered execution; supports `test` and JSON Pointer paths | Targeted edits and checking conditions inside the patch |
| `application/merge-patch+json` | JSON resembling a subset of the resource; RFC 7396 | Object fields merge, `null` deletes a member; arrays replace as a whole | Simple field updates using a merge-style document |

JSON Merge Patch example:

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-42-v7"

{
  "shippingAddress": {"city":"Da Nang"},
  "note":"Deliver after 17:00"
}
```

Merge Patch **has no standard `test` operation**. To ensure the resource has not changed since it was read, use HTTP `If-Match` or a suitable concurrency mechanism. In Merge Patch, `null` deletes an object property, making it unsuitable for expressing "set a property to JSON null"; arrays are replaced wholesale, with no standard command to append a single element.

Endpoints should advertise supported media types, for example:

```http
OPTIONS /orders/ord-42 HTTP/1.1
Host: api.example.test

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json
```

`Accept-Patch` advertises supported patch media types (RFC 5789). If an endpoint accepts only JSON Patch and a client sends `Content-Type: application/json` or `application/merge-patch+json`, the proper response is **415 Unsupported Media Type** per that contract. Valid JSON alone does not establish an acceptable patch media type.

## 4. JSON Patch: operation order is part of the contract

RFC 6902 defines JSON Patch as **an array of operations evaluated sequentially**. Each operation acts on the document state produced by preceding successful operations. When any operation fails, evaluation must halt; HTTP PATCH atomicity requires committing zero partial effects.

| Operation | Meaning | Key details |
| --- | --- | --- |
| `add` | Adds or replaces a value on an object member; inserts into an array at a valid index | Index `-` denotes the end of an array when used with `add` |
| `remove` | Removes a value at a path | Target path must exist; otherwise fails |
| `replace` | Replaces a value at a path | Target must exist beforehand |
| `move` | Moves a value from `from` to `path` | `from` must exist; cannot move a node into one of its own descendants |
| `copy` | Copies a value from `from` to `path` | Source must exist; must restrict allowed paths |
| `test` | Checks whether the value at path equals an expected value | Fails if unequal; useful for optimistic conditions |

`path` uses **JSON Pointer** syntax (RFC 6901): for instance `/items/0/quantity`. In member names, `~` is escaped as `~0` and `/` as `~1`. Never split paths naively on `/` while ignoring escaping; use a vetted standard library and restrict editable paths.

### 4.1. Using `test` as a pre-modification condition

Suppose before updating, the API requires the order to still be `DRAFT`:

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "order-42-v7"

[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/note","value":"Address confirmed"}
]
```

If `status` is not `DRAFT`, `test` fails and `replace` is not committed. `test` by itself does not stop another client from modifying the resource **after the check and before commit**. End-to-end protection requires a transaction with locking, optimistic version checks, or an equivalent mechanism.

### 4.2. Failure late in the sequence must still roll back earlier operations

Suppose the body is:

```json
[
  {"op":"replace","path":"/shippingAddress/city","value":"Da Nang"},
  {"op":"test","path":"/status","value":"CONFIRMED"},
  {"op":"replace","path":"/note","value":"Deliver after 17:00"}
]
```

Starting from `DRAFT`:

1. Operation 1 produces an intermediate in-memory state: city becomes "Da Nang".
2. Operation 2 checks `status == CONFIRMED` and **fails**.
3. Operation 3 **is not executed**.
4. The server returns an error; persisted state remains city "Hanoi", note "Morning delivery", version 7.

**This is a critical test case.** If the API returns an error yet a subsequent GET reveals city "Da Nang", the implementation violated atomicity despite returning a plausible HTTP error code.

### 4.3. Why you should never read JSON Patch and write to the DB per operation

A dangerous implementation:

```text
for each operation in patch:
    validate(operation)
    UPDATE database immediately
    COMMIT

    // Second operation fails: first operation is already committed!
```

Each SQL statement may be atomic, yet **a multi-operation PATCH request is non-atomic** if committed step by step. Safe approaches are:

- Apply all operations to an **in-memory copy of the data**, verify invariants, and commit in a single transaction; or
- Wrap the entire read-check-write in **one DB transaction**, ensuring rollback if any operation fails while preventing conflicting concurrent writes; or
- Combine both: build a candidate in memory, validate, and write once in a transaction, which works cleanly for many APIs.

No single strategy fits every database, yet **the transaction boundary must encompass all observable changes of the request**.

## 5. Success and failure path diagram

```mermaid
flowchart TD
    A["PATCH /resource/{id}"] --> B{"Media type supported?"}
    B -- "No" --> C["415 Unsupported Media Type"]
    B -- "Yes" --> D{"Patch document syntactically valid?"}
    D -- "No" --> E["400 Bad Request"]
    D -- "Yes" --> F["Open transaction, read with concurrency control"]
    F --> G{"If-Match matches?"}
    G -- "No" --> H["412 Precondition Failed, rollback"]
    G -- "Yes" --> I["Create candidate from copy"]
    I --> J{"All operations apply cleanly?"}
    J -- "No" --> K["Rollback, 409/422 error per contract"]
    J -- "Yes" --> L{"Final data satisfies invariants & write auth?"}
    L -- "No" --> K
    L -- "Yes" --> M["Persist + outbox in same transaction"]
    M --> N{"Commit succeeds?"}
    N -- "No" --> O["Rollback / appropriate system error"]
    N -- "Yes" --> P["200 OK or 204 No Content; new ETag"]
```

The flow illustrates the methodology. Authentication/authorization, resource lookup, body size limits, and rate limits may terminate the request before starting a transaction. Whether operation errors return 409 or 422 should be standardized in the contract; there is no universal rule forcing every JSON Patch error to return one exact code.

## 6. HTTP status codes and error contract

Codes related to PATCH should be distinguished by **root cause**:

| Situation | Suggested status | Reason |
| --- | --- | --- |
| Unparseable JSON Patch body / malformed patch document | **400 Bad Request** | Unable to construct a valid patch document |
| Sending `application/json` to an endpoint accepting only `application/json-patch+json` | **415 Unsupported Media Type** | Unsupported media type |
| Submitted `If-Match` does not match current ETag | **412 Precondition Failed** | HTTP precondition failed |
| Endpoint requires version precondition and client omitted `If-Match` | **428 Precondition Required** when enforced by policy | Server requires conditional request |
| Resource ID absent or hidden per access policy | **404 Not Found** where appropriate | Target resource not found |
| `test` operation failed because resource state changed | **409 Conflict** often appropriate | Conflicts with current state |
| Syntactically valid patch whose operation cannot be processed semantically | **422 Unprocessable Content** can be appropriate | Cannot apply a syntactically understood patch |
| Domain-forbidden field edit (e.g., modifying `id`, paid amount) | **422**, **403**, or another clearly documented code | Distinguishes invalid data from unauthorized access |
| Final-state business validation failed | **422** or **409** depending on cause | Invalid data or state conflict |
| Server/DB failure during commit | Appropriate **5xx**, e.g., 500/503 | Do not blame server failures on the client |
| Patch succeeded, no representation returned | **204 No Content** | May return new ETag |
| Patch succeeded, new representation returned | **200 OK** | Body describes post-update resource |

When `PATCH` creates a new resource if supported and allowed by contract, `201 Created` can fit. Do not assume every `PATCH` returns 204. If a JSON Patch body contains `replace` on a missing path, that is an operation error; standardize on 409 vs. 422 and test it.

### Problem Details for an unapplicable PATCH

RFC 9457 defines Problem Details, typically with `Content-Type: application/problem+json`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/patch-test-failed",
  "title": "Patch precondition no longer holds",
  "status": 409,
  "detail": "A test operation in the patch failed; the resource was not modified.",
  "instance": "/orders/ord-42",
  "operationIndex": 1,
  "code": "patch_test_failed"
}
```

`operationIndex` and `code` are **API extension properties**, not mandatory RFC 9457 fields. Never echo sensitive field values or the entire patch body in errors. If a request is rejected due to stale `If-Match`, return `412` rather than substituting `409`.

## 7. Handling concurrent updates with ETag and If-Match

Atomicity of a single PATCH **does not prevent lost updates between two separate requests**. For example:

1. Clients A and B both GET the resource at version 7.
2. A sends PATCH to edit `note`; B sends PATCH to edit `shippingAddress`.
3. If either request reads an older snapshot and overwrites the full representation, one client's update can be lost even though each individual PATCH is atomic.

A common safe pattern is **conditional PATCH** with strong ETags:

```http
GET /orders/ord-42 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"

{"id":"ord-42","status":"DRAFT","note":"Morning delivery"}
```

The client attaches the ETag from the read version:

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "order-42-v7"

[
  {"op":"replace","path":"/note","value":"Deliver after 17:00"}
]
```

If successful, the server can return:

```http
HTTP/1.1 204 No Content
ETag: "order-42-v8"
```

Client B sending a PATCH with the stale ETag receives **412 Precondition Failed**. B must re-GET the resource, merge changes if appropriate, and resend the patch with the new version. Never retry infinitely with the same stale `If-Match`.

**ETag notes:** `If-Match` uses **strong** comparison. A value like `"order-42-v7"` is a valid strong ETag in a design only if every change to the protected representation updates the version and the same ETag is never reused for byte-different representations within its scope. With customized representations, varying `Accept` formats, or changes that do not increment the version, design an accurate validator instead of blindly appending a version number. Never use weak ETags (prefixed with `W/`) as `If-Match` conditions to prevent overwrites.

### Separate roles of `test` and `If-Match`

| Mechanism | Verification scope | Key detail |
| --- | --- | --- |
| `test` in JSON Patch | Value at a path inside the document being patched | Field-level expectation; must apply within the same transaction |
| `If-Match` | Resource representation per HTTP entity tag | Prevents writing on top of an already modified resource version |
| DB lock / optimistic version check | Persisted state modified inside transaction | Closes race window between read, check, and write |

Both conditions complement each other. For example, a client uses `If-Match` for the overall resource and `test` to say "update note only if status is still DRAFT." Never check `If-Match` **outside** the transaction and then read/write the DB without locking or re-checking the version.

## 8. Designing atomicity at the application and database layers

Treat the entire PATCH process as a *unit of work*:

```text
1. Authenticate, authorize, and validate media type
2. Parse the entire patch document
3. Enforce operation count limits, depth limits, and editable path allowlists
4. BEGIN TRANSACTION
5. Read latest state with lock or version protection
6. Compare If-Match; on mismatch -> fail and ROLLBACK
7. Clone editable representation
8. Sequentially apply all operations to the clone
9. Validate schema, business invariants, and write permissions
10. Persist final state + new version + outbox event in same transaction
11. COMMIT
12. Return 200/204 with matching ETag
```

**Key point:** all data modifications commit as one unit, even across multiple tables participating in the same DB transaction. If a JSON Patch engine already mutated a managed ORM entity before failing, the transaction must still roll back. Operating on a clone avoids leaking intermediate states on shared objects; the DB transaction protects persisted state.

### Simple SQL example for conditional updates

If the request only edits note and address, use a transaction and version check:

```sql
BEGIN;

-- Locked read inside a transaction.
SELECT version, status, note, shipping_city
FROM orders
WHERE id = :order_id
FOR UPDATE;

-- Application validates If-Match and all patch operations.
-- If any condition fails: ROLLBACK.

UPDATE orders
SET note = :new_note,
    shipping_city = :new_city,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;

-- Verify exactly one row updated; otherwise ROLLBACK.
-- Insert outbox_event in the same transaction if emitting events.

COMMIT;
```

If the database supports conditional updates via `WHERE version = ?`, checking affected row count protects the version directly at the DB level. Never run a `SELECT` outside a transaction followed by an unconditional `UPDATE`: another client can write in between. For multiple tables, design lock ordering, transaction isolation, and update order to prevent deadlocks and protect invariants.

### Transaction boundaries and external side effects

Suppose PATCH updates the address and immediately calls a shipping service:

```text
DB transaction:
  UPDATE order -> COMMIT
Then:
  call Shipment API -> fails
```

A DB transaction **cannot roll back an already dispatched external call**. If the API claims both effects are atomic, this design fails the contract. A common alternative:

1. Have PATCH update only **the authoritative state owned by the service** within one transaction.
2. Write an event to a **transactional outbox** in that same transaction.
3. A worker dispatches the event to the shipping service with an idempotency key, retries, and reconciliation.
4. API documentation clearly describes the external task as **asynchronous / eventually consistent** with trackable status.

An outbox keeps DB changes and event-emission intent inside the **same local transaction**, yet **does not turn remote effects into an atomic transaction**. If the contract truly requires simultaneous atomicity across multiple data stores, use a supported distributed transaction mechanism or adjust business/contract boundaries; sagas with compensating actions are a different model, not equivalent to atomic rollback.

## 9. Java/Spring practice: wrapping the entire PATCH in a transaction

Suppose the REST API allows editing `note` and `shippingAddress.city` of a `DRAFT` order. The orders table has a `version` column incrementing on every change to the ETag-protected representation. The web layer receives JSON Patch, while the application layer applies the patch and persists to the DB.

### 9.1. Controller accepting the right media type

```java
// Spring MVC; imports and DTOs abbreviated for brevity.
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderPatchService service;

    OrderController(OrderPatchService service) {
        this.service = service;
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/json-patch+json"
    )
    ResponseEntity<Void> patchOrder(
            @PathVariable UUID id,
            @RequestHeader("If-Match") String ifMatch,
            @RequestBody JsonNode operations) {
        String newEtag = service.apply(id, ifMatch, operations);
        return ResponseEntity.noContent()
            .eTag(newEtag)
            .build();
    }
}
```

Spring enforces `consumes`, while `JsonNode` only guarantees the body parses as JSON: it **does not automatically validate** that it is a valid JSON Patch array. The service layer must validate the operation list, paths, write permissions, and semantics. By default, Spring may treat a missing `If-Match` as 400; if the API requires 428, add a dedicated handler for missing preconditions.

### 9.2. Repository reading with a lock

```java
interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select o from OrderEntity o where o.id = :id")
    Optional<OrderEntity> findForUpdate(@Param("id") UUID id);
}
```

Row locking prevents two transactions from modifying the record simultaneously along this path during processing. Account for transaction isolation, lock timeouts, and whether other write paths respect the same mechanism. Optimistic locking is also fine as long as the version check is enforced at write time.

### 9.3. Service applying all operations before persisting

```java
// Design sketch, not a standalone app with all imports/classes.
@Service
class OrderPatchService {
    private final OrderRepository orders;
    private final PatchEngine patchEngine;
    private final OrderValidator validator;
    private final OutboxRepository outbox;

    // Constructor injection omitted.

    @Transactional
    public String apply(UUID id, String ifMatch, JsonNode operations) {
        // Validate shape, op count limits, and per-operation permissions.
        // /status may only be read via "test", never modified directly.
        patchEngine.validateDocumentAndAllowedPaths(
            operations,
            Set.of("/note", "/shippingAddress/city"), // write paths
            Set.of("/note", "/shippingAddress/city", "/status") // test paths
        );

        OrderEntity order = orders.findForUpdate(id)
            .orElseThrow(OrderNotFoundException::new);

        String currentEtag = etagFrom(order); // strong validator, per contract
        if (!currentEtag.equals(ifMatch)) {
            throw new PreconditionFailedException();
        }
        if (!order.getStatus().equals("DRAFT")) {
            throw new OrderStateConflictException();
        }

        // Public snapshot includes /status to support "test", yet only fields
        // in the write allowlist may be written back.
        ObjectNode original = order.toPatchableJson();
        JsonNode candidate = patchEngine.applyAll(
            operations, original.deepCopy()
        ); // Failure at any operation -> throws exception.

        OrderChanges changes = validator.validateAndConvert(candidate);
        order.applyAllowedChanges(changes);

        // Persist outbox in the same transaction; do not call remote APIs here.
        outbox.save(OrderChangedEvent.forOrder(order.getId()));

        // Requires flush or mechanism to obtain the new version after UPDATE;
        // this example represents that step with a contractual method.
        orders.flush();
        return etagFrom(order);
    }
}
```

**Must be completed for production:** `PatchEngine`, `OrderValidator`, exception types, JPA mappings, ETag logic, per-user authorization, unique/optimistic lock errors, and rollback configuration. This code is an intentional sketch highlighting **transaction boundaries**. ORM configuration must ensure `@Version` or manual versioning actually increments when data changes; otherwise the ETag returned after `flush()` may not reflect the new version.

By default, Spring's `@Transactional` rolls back on unchecked exceptions (and Errors), **not by default on all checked exceptions**. If a patch library throws a checked exception that you catch and turn into an error response inside the transaction, the transaction could commit unexpectedly. Translate errors into unchecked domain exceptions or configure `rollbackFor` properly, and never swallow errors before the transaction completes.

To prevent *mass assignment* vulnerabilities, **never** apply arbitrary JSON Patch operations across all fields of a JPA entity. Allow only explicitly defined paths and validate data types and business invariants. `test` checks on sensitive fields also need authorization: never let true/false `test` responses act as an oracle leaking fields the caller cannot read.

### 9.4. Separating syntax, precondition, and business errors

A `@RestControllerAdvice` can map exceptions:

```java
@RestControllerAdvice
class PatchProblemHandler {
    @ExceptionHandler(PreconditionFailedException.class)
    ResponseEntity<ProblemDetail> stale() {
        ProblemDetail body = ProblemDetail.forStatus(
            HttpStatus.PRECONDITION_FAILED);
        body.setTitle("Resource version has changed");
        return ResponseEntity.status(412).body(body);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> conflict() {
        ProblemDetail body = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        body.setTitle("Cannot modify order in current state");
        return ResponseEntity.status(409).body(body);
    }
}
```

The example illustrates only two exceptions. A complete contract must handle malformed patches, unsupported media types, `test` failures, invalid paths, validation errors, and DB errors without leaking stack traces. When returning `ProblemDetail`, standardize `type`, `title`, `status`, `detail`, and `application/problem+json` per RFC 9457.

## 10. Testing to prove atomicity, not just status codes

Merely asserting `status = 409` or `422` is **not enough**. You must verify the persisted DB state after a failed request by **re-GETting the resource from the authoritative source**, checking version/ETag, events/outbox, and side effects.

### 10.1. Mandatory test matrix

| Test case | Condition / patch | Expected HTTP | Expected DB state / side effects |
| --- | --- | --- | --- |
| Single op succeeds | Valid `replace /note` | 204 or 200 | Note updated, version increments once |
| Multiple ops succeed | `replace city` then `replace note` | 204 or 200 | Both change together; one logical update |
| Middle op fails | Op 1 edits city; op 2 `test` fails; op 3 edits note | 409 per contract | **City and note unchanged; ETag unchanged; no outbox** |
| Missing path | Op 1 succeeds; op 2 `remove /unknown` | 422/409 per contract | **Nothing committed** |
| Syntax error | Unparseable JSON patch body | 400 | Unchanged |
| Wrong media type | `Content-Type: application/json` | 415 | Unchanged |
| Final data violates business invariant | Valid city; note exceeds max length | 422 | Both city and note unchanged |
| Stale ETag | Mismatched `If-Match` | 412 | Unchanged; no events |
| Missing required precondition | No `If-Match` | 428 if mandated by contract | Unchanged |
| DB disconnect / commit failure | Inject failure inside transaction | Appropriate 5xx | Transaction rolls back per DB behavior; reconcile |
| Concurrent updates | Two PATCHes with same initial ETag | One succeeds, one gets 412 (in this model) | No lost update |
| Unauthorized user | Modifies disallowed attribute | 403/422 per contract | Unchanged |
| Retry after timeout | Request may have committed while client missed reply | Depends on actual state and precondition | Must not create duplicate side effects; client reconciles |

409/422 tests must match **the API's specific policy**. Values in the table reflect sample implementation choices, not a single universal status code for all operation errors.

### 10.2. Pseudocode for the most important integration test

```java
@Test
void failedSecondOperationDoesNotCommitFirstOperation() {
    UUID id = seedDraftOrder("Hanoi", "Morning delivery");
    String oldEtag = getOrder(id).etag();
    long oldOutboxCount = countOutboxEvents(id);

    String patch = """
        [
          {"op":"replace","path":"/shippingAddress/city","value":"Da Nang"},
          {"op":"test","path":"/status","value":"CONFIRMED"},
          {"op":"replace","path":"/note","value":"Deliver after 17:00"}
        ]
        """;

    patchOrder(id, patch, oldEtag)
        .expectStatus(409);  // Conflict convention of the sample API.

    OrderSnapshot current = getOrder(id);
    assertEquals("Hanoi", current.city());
    assertEquals("Morning delivery", current.note());
    assertEquals(oldEtag, current.etag());
    assertEquals(oldOutboxCount, countOutboxEvents(id));
}
```

This is **JUnit-style pseudocode**, using project-defined helpers `seedDraftOrder`, `getOrder`, `patchOrder`, and `countOutboxEvents`. Tests must send HTTP calls to the real application and re-read the DB through a fresh transaction or GET API to avoid reading cached persistence-context state. Checking the outbox catches bugs where data rolled back yet the system still emitted an event.

### 10.3. Concurrency contention tests

Seed an order at ETag `"order-42-v7"`. Launch two concurrent requests carrying the same `If-Match` and different valid operations. With proper locking or optimistic concurrency:

- Exactly **one** request commits based on version 7.
- The other request receives the defined precondition or conflict error; in the sample model, `412`.
- Final GET matches **the one** successful request, with no "half-merged" state from both requests.
- Version increments and outbox count match only the committed request.

Do not build concurrency tests relying on `Thread.sleep()` or guessing network timing; use barriers/latches, independent transactions, and final persisted-state assertions. When using `PESSIMISTIC_WRITE`, waiting requests may time out depending on configuration; tests should distinguish infrastructure lock timeouts from precondition errors.

### 10.4. Testing isolation from intermediate states

An advanced test: pause deterministically between operations inside an open transaction while reading the resource from another connection. Under the API's guaranteed isolation level, GET **must not see** a representation with only operation 1 applied. Do not rely on dirty reads; verify DB transaction settings, propagation, and isolation levels explicitly.

## 11. JSON Merge Patch must also be atomic

Merge Patch can modify multiple fields in **one** object, even without an explicit operation array:

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-42-v7"

{
  "shippingAddress": {"city":"Da Nang"},
  "note": "A note exceeding the maximum length allowed by the contract..."
}
```

If city is valid while note violates the length constraint, the entire PATCH must fail; city must remain unchanged. Implementations should build a **candidate document**, perform the full merge, validate the final state, and then commit in one transaction. For `{"note":null}`, Merge Patch means **deleting the `note` member** from the object per RFC 7396; if the domain forbids removal, reject the **entire** request. Never silently coerce it into an empty string unless documented in the contract.

When merge-patching arrays, a new array typically **replaces the entire array**, so editing one item in an order's list can lose data if the client relied on a stale snapshot. Use ETags, restrict writable fields, and consider JSON Patch or separate sub-resources when element-level edits are needed.

## 12. Patching across multiple resources: transaction limits

In some APIs, a single patch document may affect **multiple resources**. RFC 5789 requires the entire set of changes in a PATCH to apply atomically, so if a PATCH contract permits editing multiple related resources, the server must guarantee atomicity for that set, or redesign the operation/scope.

For example, an endpoint allowing simultaneous edits to `order` and `inventory` owned by two independent services. You cannot achieve atomicity by doing:

```text
PATCH request
  -> call Order Service (commits)
  -> call Inventory Service (fails)
  -> return 409, yet Order has already changed
```

If the endpoint promises that a single PATCH updates both systems atomically, this approach breaks the contract. Alternatives:

1. **Narrow the PATCH boundary:** patch only resources belonging to one owner and one transaction; cross-service workflows become a separate business operation.
2. **Same DB transaction:** if data shares a database and matches ownership boundaries, protect all updates in one transaction.
3. **Supported distributed transaction:** only when genuinely necessary, supported by the platform, and able to tolerate overhead, timeouts, and in-doubt states.
4. **Asynchronous workflow / Saga:** use an endpoint initiating an explicit stateful workflow, returning `202 Accepted` if appropriate and documenting eventual consistency; **never describe a saga as a completed atomic PATCH**.

The core point is that consumers must know **which unit of work is guaranteed atomic**. If an API only accepts PATCH on one resource, do not silently turn it into cross-service writes that return an error after partial commits.

## 13. Security when processing patch documents

Patches are especially prone to vulnerabilities when servers map JSON paths onto internal properties:

| Risk | Example | Control |
| --- | --- | --- |
| Mass assignment / editing forbidden fields | `replace /role "ADMIN"`, `replace /paid true` | Path allowlist plus resource- and field-level authorization |
| Probing via `test` | Guessing `/privateEmail` values to infer data | Allow `test` only on readable fields; limit error details |
| Unnormalized paths | `/a~1b` can reference a member named `a/b` | Use an RFC 6901-compliant JSON Pointer library |
| Excessive operations | Tens of thousands of `copy`/`move` ops exhausting CPU/RAM | Limit body size, operation count, depth, and timeouts |
| Unauthorized business state transition | Moving order state from `PAID` back to `DRAFT` | State machine, invariants, and domain authorization |
| Tenant boundary violation | Patching another tenant's resource via guessable ID | Authorization bound to resource ownership |
| Leaking exceptions and data | Error response returns raw JSON Patch with PII or stack trace | Safe Problem Details and redacted logs |

Authorization must check **both the current resource and all intended changes**, not merely validate the token at request entry. A `copy`/`move` operation can read from a source path and write to a destination; control both ends.

## 14. Performance, observability, and operations

Complex multi-operation PATCHes can hold DB locks for a long time. Limit operation counts and processing times, optimize candidate construction, avoid remote I/O inside transactions, and reduce deadlock risk. For large resources, loading and saving overhead can grow even for single-field edits; consider sub-resources or specialized domain operations.

Monitoring should include:

- PATCH rates by status (2xx, 400, 409, 412, 415, 422, 5xx) and stable error codes.
- Operations per request, parse-validate-transaction-commit latency, lock waits, and optimistic conflicts.
- Rollback counts, constraint violations, transaction timeouts, and outbox lag.
- Client retry rates, duplicate responses, and stale precondition occurrences.
- Business metrics: valid state transitions, processed external tasks, deduplicated events.

Propagate correlation/trace IDs across API, DB, and workers; avoid dumping full patch bodies containing customer data into metrics or uncontrolled logs. When a transaction fails, logs should capture **error type, safe operation index, and transaction outcome**, avoiding claims of a confirmed rollback if the transaction outcome became indeterminate due to a connection drop at commit time. When a client loses connection after the server may have committed, it should re-read state to determine the result.

## 15. OpenAPI template describing the PATCH contract

Concise example with JSON Patch media type, ETag precondition, and error responses:

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}:
    patch:
      summary: Atomically edit selected order fields
      description: >
        All operations must succeed or zero changes are persisted.
        If-Match is required and must use the representation's strong ETag.
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
        - in: header
          name: If-Match
          required: true
          schema: { type: string }
          description: Strong ETag returned from the latest GET
      requestBody:
        required: true
        content:
          application/json-patch+json:
            schema:
              type: array
              items:
                type: object
                required: [op, path]
                properties:
                  op:
                    type: string
                    enum: [add, remove, replace, move, copy, test]
                  path: { type: string }
                  from: { type: string }
                  value: {}
      responses:
        '204':
          description: Entire patch applied, no response body
          headers:
            ETag:
              description: New ETag of the resource
              schema: { type: string }
        '400': { description: Malformed patch document }
        '404': { description: Resource not found }
        '409': { description: Patch test or resource state conflict }
        '412': { description: If-Match no longer matches }
        '415': { description: Unsupported patch media type }
        '422': { description: Patch unprocessable per content rules }
        '428': { description: Required precondition missing }
```

This is an **illustrative schema**, not yet constraining per-operation differences (such as `value` for `add`/`replace`/`test`, or `from` for `move`/`copy`). Production specs should model operations with `oneOf`/per-operation schemas or reference RFC 6902, plus `application/problem+json` and detailed response examples. OpenAPI only documents; atomicity must still be enforced in code and DB.

## 16. Comprehensive practice exercise

You have an API `PATCH /profiles/me` allowing changes to `displayName`, `contact.city`, and `preferences.language`; changes to `id`, `roles`, and `emailVerified` are forbidden. Profiles have a `version` used as ETag. The server accepts `application/json-patch+json`.

### Task A — Predict outcomes

Initial profile:

```json
{
  "id": "usr-10",
  "displayName": "An",
  "roles": ["USER"],
  "contact": {"city": "Hanoi"},
  "preferences": {"language": "vi"},
  "version": 12
}
```

Evaluate the requests:

| Case | Patch | Expected outcome |
| --- | --- | --- |
| A1 | `replace /displayName` to `"Lan"` | Succeeds if ETag is 12 and user is authorized; version increments |
| A2 | `replace /contact/city` then `test /displayName == "Minh"` | Fails; city remains unchanged |
| A3 | `replace /roles/0` to `"ADMIN"` | Rejected before commit; no changes |
| A4 | `remove /unknownField` | Fails because target does not exist |
| A5 | `replace /preferences/language` with unsupported `"xx"` | 422 per validation rules; no changes |
| A6 | Two concurrent PATCHes with ETag 12 | One succeeds, one rejected by precondition per design |

### Task B — HTTP design

1. Write an example `GET /profiles/me` with `ETag: "profile-12"`.
2. Write a PATCH with **three** operations: `test`, `replace` displayName, `replace` city.
3. Write a 204 success response and a 409 or 422 Problem Details response when the last operation fails.
4. Show explicitly that the server preserves all values, the ETag, and events/outbox on failure.

### Task C — Transaction implementation

Using Java/Spring or equivalent:

1. Validate media type and JSON Patch document.
2. Read Profile with concurrency control and match `If-Match`.
3. Apply operations to a copy, validate path allowlists and business rules.
4. Commit all changes and outbox events in one transaction.
5. Map errors to appropriate HTTP statuses without swallowing exceptions and causing partial commits.

### Task D — Automated testing

Write integration tests for: second/third operation failing, wrong `If-Match`, disallowed path, validation failure, DB transaction rollback, and two competing requests. Each test must **re-GET from the authoritative source** and assert state, version/ETag, and outbox; mid-sequence failure tests specifically must prove the first operation was not persisted.

### Grading rubric (100 points)

| Criterion | Points |
| --- | ---: |
| Correct understanding of full-PATCH atomicity | 20 |
| Clear HTTP contract, media types, and statuses | 15 |
| Accurate JSON Patch evaluation and path validation | 15 |
| Safe transactions + concurrency / If-Match | 20 |
| Tests for mid-sequence errors and persisted state | 20 |
| Security, outbox, and observability | 10 |

## 17. Common mistakes

1. **Persisting each field as it updates:** violates the all-or-nothing requirement when a patch has multiple operations.
2. **Assuming PATCH is inherently idempotent:** repeated `add` on arrays can produce duplicate edits and conflicts.
3. **Testing only status codes:** fails to prove data stayed unchanged when a request failed.
4. **Using transactions yet catching errors and returning normally:** can commit unless the exception triggers rollback.
5. **Checking If-Match and then updating outside the transaction:** opens a race window causing lost updates.
6. **Using `test` alone as a concurrency mechanism:** without locking/version check at commit time, another client can still write in between.
7. **Calling external services inside a transaction assuming shared rollback:** DB transactions cannot undo dispatched HTTP calls.
8. **Allowing patches on any entity field:** mass assignment, privilege escalation, and broken business invariants.
9. **Using `Content-Type: application/json` for all patch types:** creates ambiguity between JSON Patch and Merge Patch semantics.
10. **Confusing 409, 412, and 422:** HTTP precondition failures differ from state conflicts and unprocessable content.

## 18. Self-check questions

1. If PATCH is a "partial update," why must it still guarantee "all-or-nothing" for the change set?
2. With a three-operation JSON Patch, if the second operation fails after the first modified an in-memory object, what must the persisted state and ETag be?
3. Why is one transaction **per operation** insufficient to guarantee atomicity of **one PATCH request**?
4. What conditions do JSON Patch `test` and HTTP `If-Match` check? Can one fully replace the other?
5. Why is PATCH not idempotent by default? Give an example with arrays.
6. With `application/merge-patch+json`, what does `null` mean? Why be careful if a field legitimately allows JSON null?
7. When should `415`, `400`, `409`, `412`, `422`, or `428` be returned during PATCH?
8. If the DB transaction commits yet the event-publishing worker fails, how does an outbox help and what limits remain?
9. If a PATCH touches two independent data services and the second fails after the first commits, can the server claim the PATCH is atomic?
10. Which test proves there is no *partial commit* when the third operation fails? Why check outbox and version?
11. Why must field allowlists and resource authorization be checked before applying JSON Pointer updates?
12. Can a client timing out after PATCH know for sure whether the server rolled back or committed? How should the client inspect state next?

**Key takeaway:** `PATCH` modifies only part of a resource's content, yet **all requested changes must be applied atomically**. Parse and validate the patch document, apply it to a copy, guard read-write with transactions and `If-Match`/versions, verify invariants before commit, and test mid-sequence failures by re-reading the DB, ETag, and outbox. For effects spanning beyond one transaction, design explicit consistency boundaries and never claim atomicity when the architecture cannot guarantee it.
