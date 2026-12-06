# PATCH is not idempotent by default

## 1. The problem: what happens when the same PATCH is sent twice?

Suppose an inventory management application has product P-100 with stock quantity 10. A device sends a request **PATCH increment stock by 3**; the server processes it successfully, but the connection drops before the response reaches the device. The device does not know whether the update was saved and resends the same request.

- If PATCH means **"set stock to 13"**, sending it twice usually still produces 13.
- If PATCH means **"add 3 to stock"**, sending it twice can raise the quantity to 16.

This is the difference between a **state-setting** operation and a **state-incrementing** operation. In **INTEGRATION_API_REST** design, this difference directly affects the API contract, how HTTP clients retry, data correctness, error handling, testing, and implementation in Java/Spring.

**PATCH is the method used to request partial modification of a resource. Under HTTP semantics, PATCH is not idempotent by default, even though individual PATCH requests can certainly be designed to be idempotent.**

### Learning outcomes

After this lesson, you can:

1. Explain HTTP idempotency and distinguish it from safe methods, identical status codes, or identical responses.
2. Analyze which PATCHes are idempotent and which are not, based on **update operation semantics** rather than just the method name.
3. Compare JSON Patch, JSON Merge Patch, and custom patch documents, especially for **replace**, **add**, and **increment** operations.
4. Use ETag and **If-Match** to avoid overwriting concurrent updates; understand the limits of conditional requests for retries.
5. Design idempotency keys when duplicate execution of a cumulative command must be prevented.
6. Define error codes, OpenAPI contracts, retry strategies, and tests for PATCH in a REST API.

## 2. What does idempotency mean in HTTP?

An operation is **idempotent** if executing it multiple times with the same parameters has an **intended effect on server state equivalent to executing it once**. For a state transformation F, this can be expressed as:

\[
F(F(s)) = F(s)
\]

This is a mental model to aid reasoning. In HTTP, one must examine the **intended effect of the method and request semantics**, without requiring every byte of every response or every system trace to be identical.

Examples:

- **Setting state:** F(s) = 13. Running it once or multiple times sets the value to 13.
- **Incrementing a value:** F(s) = s + 3. Once yields 13, twice yields 16: not idempotent.
- **Deleting a resource:** Deleting once or requesting deletion again leaves the resource absent. The first response may be 204 and the next 404; differing status codes do not negate **DELETE**'s idempotency.

### 2.1. Do not confuse idempotent with safe

A **safe** method is one where the client does not request a state change on the resource under method semantics. An **idempotent** method can still mutate a resource, provided repeating it causes no additional intended effect beyond running once.

| Method | Safe under HTTP semantics? | Idempotent under HTTP semantics? | Notes |
|---|---|---|---|
| GET | Yes | Yes | Retrieves resource representation; never use GET to trigger business updates |
| HEAD | Yes | Yes | Same purpose as GET, returns no response body |
| OPTIONS | Yes | Yes | Queries communication capabilities for a resource |
| PUT | No | Yes | Replaces or creates resource state per request content |
| DELETE | No | Yes | Requests removing resource binding; may return different code on repeat |
| POST | No | Not by default | Can be designed idempotent per specific API |
| **PATCH** | **No** | **Not by default** | Depends on patch document semantics and implementation |

Do not infer from idempotency that **no logs or audit entries may be generated**. The server may record every received request. Distinguish operational/observability side effects from the **business effect requested by the client**, such as deducting money, awarding points, issuing an order creation command, or emitting external events.

### 2.2. Why does idempotency matter on unreliable networks?

In distributed systems, a client can encounter a timeout even though the server committed successfully:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as REST API
    participant D as Database
    C->>S: PATCH increment stock +3
    S->>D: Update 10 to 13
    D-->>S: Commit succeeded
    Note over S,C: Connection lost before response reaches client
    C->>S: Retry same PATCH
    S->>D: If incremented again, 13 becomes 16
    S-->>C: 200 OK
```

The client **cannot deduce from a timeout** that the server did not execute the request. Because PATCH is not idempotent by default, HTTP clients and retry libraries **should not automatically repeat an arbitrary PATCH** without knowing a safety guarantee. Retrying may be valid if the specific PATCH contract guarantees idempotency or has an explicitly designed deduplication mechanism.

## 3. What does PATCH do under HTTP?

Under **RFC 5789**, PATCH applies a set of modification instructions to the resource identified by the request URI; it differs from PUT in that the request content is typically a **document describing changes**, not a full replacement representation of the resource.

Suppose we have the resource:

~~~json
{
  "id": "P-100",
  "name": "Ballpoint Pen",
  "price": 12000,
  "stock": 10,
  "tags": ["office"]
}
~~~

A PATCH may request renaming, repricing, adding array items, or incrementing stock. **You cannot tell whether PATCH is idempotent solely from the URI /products/P-100.** You must inspect **Content-Type**, the update document format, and the API's rules.

### 3.1. Important requirements of PATCH

- **Not safe:** PATCH intends to modify the resource.
- **Not idempotent by default:** the server can guarantee it only if the update document and processing logic are designed accordingly.
- **Atomic at patch document application level:** per RFC 5789, the server must apply the entire set of changes atomically; if the whole set cannot be applied, never leave the resource partially modified.
- **Preconditions and conflicts:** clients can send **If-Match** with a strong ETag to avoid applying changes to an unexpected version.
- **Media type determines interpretation:** JSON Patch, JSON Merge Patch, and custom formats have different semantics.
- **Capability discovery:** the server can advertise patch formats in the **Accept-Patch** header (e.g., on OPTIONS responses).

**Atomicity of a single patch document is not synonymous with idempotency.** An increment request can execute atomically and still increment twice when the client resends it.

### 3.2. Patch document formats to distinguish

| Format | Content-Type | Core idea |
|---|---|---|
| JSON Patch | application/json-patch+json | List of operations by JSON Pointer path: add, remove, replace, move, copy, test |
| JSON Merge Patch | application/merge-patch+json | Supplies an object describing fields to change; null means delete field in this format |
| API-custom | E.g., application/json | API defines custom commands such as increment, append, activate; must document semantics |

**JSON Patch has no standard increment operator.** A payload containing op = increment is an application-specific format, not standard JSON Patch per RFC 6902. Choosing an accurate Content-Type helps client and server interpret payloads consistently.

## 4. PATCHes that can be idempotent: updating to absolute values

### 4.1. JSON Merge Patch setting a fixed value

~~~http
PATCH /products/P-100 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{
  "price": 15000
}
~~~

If the server properly implements Merge Patch semantics for the **price** field, this request means **set price to 15,000**. Starting from an initial price of 12,000:

| Application count | Price afterward |
|---|---:|
| Initial | 12,000 |
| Call 1 | 15,000 |
| Call 2 | 15,000 |
| Call 3 | 15,000 |

This is an **idempotent PATCH request with respect to price state** if no extra logic changes the intended effect on each application.

For Merge Patch, a payload like:

~~~http
PATCH /profiles/u-7 HTTP/1.1
Content-Type: application/merge-patch+json

{"displayName": "Lan", "nickname": null}
~~~

Usually means **set displayName = Lan, delete the nickname field**; reapplying the same patch to the same state typically changes nothing further. However, **null does not represent "set JSON value null"** inside a Merge Patch object; it requests deleting the member. If the API needs to distinguish deleting a field from writing a null value, choose an appropriate contract/format.

### 4.2. JSON Patch replacing a fixed field

~~~http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op": "replace", "path": "/price", "value": 15000}
]
~~~

When path **/price** exists and update logic creates no new business effect on each run, repeating **replace** with the same value leads to the same state. Remember that JSON Patch **replace** requires the target path to exist; if deleted by someone else or changed by schema, the operation may error.

**Important caveat:** "Setting a fixed value" does not automatically ensure every business side effect is idempotent. For instance, if each PATCH with the same price still **issues a new billing charge** or **increments a business counter**, the API has a cumulative effect. Related workflows must be designed to avoid unintended duplicate effects.

## 5. Non-idempotent PATCH: increments, appends, and state-dependent operations

### 5.1. Quantity increment command

Suppose the API defines a custom way to update stock:

~~~http
PATCH /products/P-100/stock HTTP/1.1
Content-Type: application/json

{
  "operation": "increment",
  "amount": 3
}
~~~

Suppose initial state is 10 and each request is accepted:

| Time | Stock |
|---|---:|
| Initial | 10 |
| After first PATCH | 13 |
| After identical retry | 16 |
| After another retry | 19 |

This is a **non-idempotent PATCH**. Executing once versus three times has different business effects.

An inventory increment operation is not wrong from a business standpoint, but the API must clearly publish that it **is an increment command rather than a value assignment**. A deduplication contract is needed if clients may retry after timeouts.

### 5.2. JSON Patch appending to an array

~~~http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op": "add", "path": "/tags/-", "value": "sale"}
]
~~~

In JSON Patch, the **-** at the end of a JSON Pointer on an array denotes **appending to the end of the array**. If tags initially is:

~~~json
["office"]
~~~

After the first call:

~~~json
["office", "sale"]
~~~

After the second call:

~~~json
["office", "sale", "sale"]
~~~

Because JSON arrays allow duplicate elements, appending to the end of an array can be non-idempotent. Conversely, a JSON Patch **add** on an object member whose key already exists typically replaces the value at that key; **you cannot conclude every op = add is non-idempotent** without checking the target type and location.

### 5.3. Other operations to watch carefully

| Instruction / handler | What can happen when repeated? | Conclusion without knowing contract |
|---|---|---|
| replace /price to 15000 | Same value if path still exists | Usually idempotent on resource state |
| add /tags/- "sale" | Appends item again | Usually non-idempotent |
| add /metadata/owner "team-a" | Writes/overwrites same property | Can be idempotent |
| remove /nickname | First deletes; next may error because path is gone | Responses may differ; inspect intended effect |
| move /tasks/0 to /tasks/2 | Array order differs after first call; second acts on new items | Must not assume idempotent |
| test /version then replace | If version changed, next call may fail | Can avoid duplicate update, though state-dependent |
| Custom increment +3 | Adds again every time | Non-idempotent when applied multiple times |
| Custom set stock = 13 | Sets same value | Usually idempotent if no cumulative side effects |

**Idempotency does not mean retries always succeed with the same HTTP status.** If the second call is rejected due to a precondition or missing path, evaluate the **effect on the resource** and operation semantics rather than merely comparing 200/204/404/412 codes.

## 6. Concurrent updates: If-Match and strong ETag

Idempotency and **preventing overwrites of someone else's updates (lost updates)** are related yet distinct issues.

Suppose two clients both read a product when price = 12,000 and receive ETag **"product-v7"**. Client A wants to set price 15,000; client B wants to set price 14,000. If both send unconditional PATCHes, the later request can overwrite the earlier one unnoticed.

### 6.1. Conditional update sequence

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as API / Database
    A->>S: GET /products/P-100
    S-->>A: 200 OK, ETag "product-v7"
    B->>S: GET /products/P-100
    S-->>B: 200 OK, ETag "product-v7"
    A->>S: PATCH price=15000, If-Match "product-v7"
    S-->>A: 200 OK, ETag "product-v8"
    B->>S: PATCH price=14000, If-Match "product-v7"
    S-->>B: 412 Precondition Failed
```

A's request:

~~~http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "product-v7"

{"price": 15000}
~~~

The server applies the patch only if the current **strong validator** matches **If-Match**. After updating, the representation gets a new ETag, e.g., **"product-v8"**. B continues sending the stale ETag, so the server returns **412 Precondition Failed** without applying B's PATCH.

The system must perform version checking and data writing **atomically** or use optimistic concurrency control (e.g., version column + compare-and-swap/transaction). Reading the ETag first and updating in a separate step without concurrency locks/conditions still leaves a race condition.

### 6.2. Does If-Match make PATCH "idempotent"?

**If-Match can prevent the same change from applying multiple times against one version**:

- Call 1: ETag v7 matches, PATCH is applied, resource moves to v8.
- Retry of same request with If-Match v7: ETag no longer matches, server returns 412, no further change occurs.

However, **412 does not prove the client's own previous PATCH succeeded**. Another client might also have modified the resource between the two sends. Upon receiving 412 after a timeout, the client must re-fetch the resource, inspect business state, or use an idempotency key mechanism if it needs to retrieve the prior execution's outcome.

**If-Match solves resource-version preconditions. Idempotency keys solve identifying a resent business request.** The two mechanisms can be combined when needed.

### 6.3. Notes on ETag

- **ETag** is an opaque validator: clients do not deduce how it is computed and do not modify the quoted string.
- **If-Match** uses strong ETag comparison; a weak ETag like **W/"product-v7"** is unsuitable for protecting PATCHes requiring strong matching.
- A strong ETag must consistently represent the selected representation version; a version column suffices only if every relevant change to the representation updates that validator properly.
- If the API **requires** clients to send a precondition, it may return **428 Precondition Required** when omitted.
- Do not use **If-None-Match** as a direct substitute for concurrent update checks via **If-Match**.

## 7. Idempotency keys for PATCH with cumulative effects

When an API must support commands like incrementing stock, adding credit, or resending business transactions, one solution is having the client send **a key identifying the logical operation**. For example, the **Idempotency-Key** header, if supported and documented by the API:

~~~http
PATCH /products/P-100/stock HTTP/1.1
Content-Type: application/json
Idempotency-Key: 7794f08e-2b2a-438b-a2e7-90ac0f1889a4

{"operation": "increment", "amount": 3}
~~~

The client uses **the same key for retries of the same operation**, and uses a new key if the user genuinely wants to add 3 a second time.

### 7.1. Server-side deduplication design

An implementation must account for:

1. **Key scope:** typically bound to tenant or principal, method, and URI/operation semantics; avoid letting two users accidentally share a key and block each other.
2. **Request fingerprint:** store a hash of a suitably normalized payload plus parameters affecting business logic; if same key arrives with a different payload, return an error per contract.
3. **Processing state:** distinguish unseen, in-progress, completed, and failed requests; handle two requests with the same key arriving concurrently.
4. **Atomicity:** record the key and data effect in one transaction if in the same database; use outbox/transactional workflows if emitting events or calling external systems.
5. **Result:** store HTTP status and response/body to return consistently on retries, or provide a status-lookup endpoint.
6. **Key retention:** publish TTL, storage scope, limits, and how retries after TTL are handled.
7. **Security:** the key is a request identifier, not a credential; authentication, authorization, and cross-tenant guessing/hijacking protection remain mandatory.

Pseudocode flow:

~~~text
scope = (authenticatedTenant, HTTPMethod, canonicalResource)
fingerprint = hash(meaningfulRequestParameters)

begin transaction
    try insert (scope, idempotencyKey, fingerprint, state=IN_PROGRESS)

    if key already exists:
        if existing.fingerprint differs: reject as key reuse
        if existing.state == COMPLETED: return saved result
        else: return or wait per documented concurrency policy

    update product stock atomically (+3)
    save response and mark key COMPLETED
commit transaction

return saved response
~~~

Pseudocode only outlines the logic; a real implementation must ensure competing requests with the same key cannot both enter the update branch, transactions roll back on errors, and outcomes are stored appropriately. For payment or external-partner commands, **never claim end-to-end exactly-once execution** simply because a key table exists. Combine target-system idempotency, outboxes, correlation IDs, and reconciliation.

### 7.2. When both If-Match and Idempotency-Key are present

- **If-Match:** ensures the patch applies only to the data version accepted by the client.
- **Idempotency-Key:** identifies the logical request, avoiding re-executing cumulative commands on retry.
- **Authorization:** decides whether the client is permitted to modify the resource.
- **Transaction/outbox:** prevents data effects and event messages from ending up half-applied.

In practice, check ordering must be designed carefully: a retry with an already-completed key might need to **return the stored result** even if the current ETag has since changed, while still verifying a valid principal/tenant. Checking preconditions before deduplication can make the server return 412 instead of the original result. **Document the contract explicitly** and test this decision.

## 8. HTTP contract for PATCH: statuses, headers, and retries

A well-designed REST API makes **resource URI, Content-Type, preconditions, outcomes, and errors** explicit. Never leave clients guessing whether a PATCH is a value assignment, an addition, or a workflow trigger.

### 8.1. Common successes and errors

| HTTP code | When used | What the client should do |
|---|---|---|
| **200 OK** | PATCH succeeded and returns representation or result in body | Use new state and ETag if returned |
| **204 No Content** | PATCH succeeded without returning a body | Update cache per ETag if present; re-GET when needed |
| **400 Bad Request** | Invalid request/patch document syntax | Fix payload; do not retry verbatim |
| **401 Unauthorized** | Missing or invalid authentication credentials | Re-authenticate per protocol |
| **403 Forbidden** | Authenticated but lacks permission to edit field/resource | Do not retry while permissions remain unchanged |
| **404 Not Found** | Resource not found per API contract | Verify resource URI; do not assume PATCH auto-creates |
| **409 Conflict** | Business/resource state conflict not covered by a specific precondition | Read current state, resolve conflict |
| **412 Precondition Failed** | If-Match does not match current validator | Re-GET, consider merging/reconciling changes |
| **415 Unsupported Media Type** | API does not support the sent patch document type | Use a Content-Type published by the API |
| **422 Unprocessable Content** | Syntax understood, but patch violates semantics/validation | Fix patch content, e.g., negative price or invalid path |
| **428 Precondition Required** | Server requires If-Match or other precondition omitted by client | GET to obtain ETag, then send conditional request |
| **429 Too Many Requests** | Rate limit exceeded | Wait per Retry-After/backoff; retry only when semantically safe |
| **503 Service Unavailable** | Service temporarily unavailable | Retry only if safe, avoiding thundering herds |

Choosing 404, 409, or 422 for specific errors depends on **exact conditions and the API contract**. For example, a JSON Patch with a nonexistent path may be rejected because the instruction cannot be processed; status mapping must be consistent and documented.

**428** is defined for when the server requires conditional requests; **412** is the outcome when a sent precondition evaluates false. Do not arbitrarily substitute 409 for 412 when the true cause is a **mismatched If-Match**.

### 8.2. Example response with ETag

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-v8"

{
  "id": "P-100",
  "price": 15000,
  "stock": 10
}
~~~

If returning **204 No Content**, the response has no representation body; the client may use the ETag header if returned and the validator matches the resource. If the server supports multiple patch document types, it can advertise:

~~~http
OPTIONS /products/P-100 HTTP/1.1
Host: api.example.test

HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json
~~~

**Accept-Patch** tells clients which media types are permitted as patch documents. It is a response header for discovery; clients must still send the right **Content-Type** on PATCH. Do not confuse Accept-Patch with the **Accept** header requesting response format.

### 8.3. Retry rules for HTTP clients

| Scenario | Risk | Recommended behavior |
|---|---|---|
| Success response fully received | Low | Do not resend the same operation just to "be sure" |
| Timeout or connection drop after sending PATCH | Unknown whether server committed | Inspect state or retry only if patch is idempotent or uses an idempotency key |
| 502/503 or transient network error | Server/downstream may have partially processed | Bounded retries, backoff + jitter, verify idempotency first |
| 429 with Retry-After | Can overload system if retried immediately | Respect wait period and operation safety conditions |
| 412 when using If-Match | Client version stale or prior request modified resource | Re-GET, analyze changes; do not loop infinitely with same ETag |
| 409 | Business state in conflict | Resolve conflict or surface for user decision |
| 400/415/422 | Invalid payload or media type | Fix request; retrying verbatim is pointless |

When sending cumulative commands, **backoff only reduces load; it does not eliminate duplicate-business-effect risk**. Also enforce deadlines, retry caps, and correlation ID observability. Do not enable auto-retry on every PATCH just because a library supports it.

### 8.4. Caching notes

PATCH typically renders cached representations stale. Under HTTP caching rules and configuration, clients/gateways must perform appropriate invalidation for the modified resource. Do not deduce from idempotency that PATCH is automatically cacheable; **idempotency** and **cacheability** are two separate properties.

## 9. Practice with Java/Spring: conditional PATCH

The following example designs an endpoint changing **price** via absolute value assignment. The resource is a product, the URI identifies it, and the request contains only the permitted field. The API requires **If-Match** to prevent lost updates.

### 9.1. Request definition and controller

~~~java
@RestController
@RequestMapping("/products")
class ProductController {
    private final ProductService service;

    ProductController(ProductService service) {
        this.service = service;
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<ProductView> patchPrice(
            @PathVariable String id,
            @RequestHeader(name = "If-Match", required = false)
            String ifMatch,
            @RequestBody JsonNode patch) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED,
                "If-Match is required"
            );
        }

        // The Merge Patch subset supported at this endpoint
        // only allows setting price; deleting price is disallowed.
        if (!patch.isObject()
                || patch.size() != 1
                || !patch.hasNonNull("price")
                || !patch.get("price").isNumber()) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "Only a numeric price update is allowed"
            );
        }

        BigDecimal newPrice = patch.get("price").decimalValue();
        if (newPrice.signum() < 0) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "Price must be non-negative"
            );
        }

        UpdatedProduct updated =
            service.setPriceIfMatch(id, ifMatch, newPrice);

        return ResponseEntity.ok()
            .eTag(updated.strongEtag())
            .body(updated.view());
    }
}
~~~

This is an **illustrative pattern showing how Spring MVC/Jackson components fit together**, assuming classes ProductService, UpdatedProduct, ProductView, and corresponding error handling exist. Add imports, authentication/authorization, payload size checks, logging, and business limits before production use.

The endpoint chooses to support a **narrow subset** of Merge Patch: only setting price and rejecting deletion. This restriction must be documented in OpenAPI; if an API promises general Merge Patch support, implement full semantics rather than binding into an arbitrary DTO and guessing missing/null fields.

### 9.2. Mandatory service/repository responsibilities

The controller above **alone does not guarantee concurrency safety**. The service must run the following steps within a transaction:

~~~text
setPriceIfMatch(productId, ifMatch, newPrice):
    authenticate / authorize caller for product and field
    load product with its current version
    compute the current strong ETag for the representation

    if If-Match does not match:
        reject with 412 Precondition Failed

    if current price differs from newPrice:
        update price and increment resource version
    else:
        preserve the no-op result according to documented semantics

    atomically commit with optimistic version check
    if another transaction changed the version:
        reject appropriately (for this precondition, 412)

    return product representation and its new strong ETag
~~~

In JPA applications, **@Version** assists optimistic locking. When commit detects a conflict, map the error appropriately and ensure transaction rollback. In SQL, compare-and-swap can use a conditional update:

~~~sql
UPDATE products
SET price = :new_price,
    version = version + 1
WHERE id = :product_id
  AND version = :expected_version;
~~~

Check the **updated row count**: if 0, the resource may not exist or the version no longer matches; determine the cause per contract to return 404 or 412. This example uses version as an optimistic concurrency token; if the representation's ETag cannot map cleanly to a single version column, validator-checking logic must inspect the representation accurately.

**Never compare If-Match as an arbitrary string in real products.** This header has HTTP syntax for quoted ETags, validator lists, and the wildcard asterisk. Use an appropriate strong validator parser/matcher or tested utility; if the contract accepts only a single version strong ETag, reject unsupported forms explicitly.

### 9.3. Avoiding unnecessary events or timestamp updates

For a repeated PATCH setting price to 15,000 when price is already 15,000, business logic should normally recognize a **no-op**. If re-writing the same price bumps version, alters updatedAt, or emits a "price changed" event every time, the request can produce unintended new effects. These effects must be defined and tested rather than assuming value assignment alone guarantees whole-API idempotency.

With conditional If-Match updates, a retry carrying the old ETag usually gets 412 and causes no further change. That does not remove the need for no-op handling and distinguishing real changes on assignment endpoints without preconditions.

## 10. OpenAPI contract must state clearly what PATCH does

A good OpenAPI spec expresses **patch format, allowed fields, constraints, If-Match, and errors**. Abbreviated OpenAPI 3.0/3.1 example for the Section 9 endpoint:

~~~yaml
paths:
  /products/{id}:
    patch:
      summary: Set product price if version still matches
      description: >
        Supports only Merge Patch updating price with an absolute number.
        Deleting price or modifying other fields is not permitted.
        Clients must send a strong ETag via If-Match.
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
        - in: header
          name: If-Match
          required: true
          description: Strong ETag of the current representation
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              required: [price]
              properties:
                price:
                  type: number
                  minimum: 0
            example:
              price: 15000
      responses:
        "200":
          description: Updated successfully
          headers:
            ETag:
              description: New strong ETag
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
                  price:
                    type: number
        "404":
          description: Product not found
        "412":
          description: If-Match no longer matches
        "422":
          description: Patch document semantically invalid
        "428":
          description: Required If-Match missing
        "415":
          description: Unsupported Content-Type
~~~

If another endpoint supports **increment**, OpenAPI must explicitly state that the operation is **non-idempotent when applied repeatedly**, require **Idempotency-Key** if mandatory, document key TTL, duplicate-key/different-payload behavior, and possible responses.

**OpenAPI does not verify idempotency automatically.** That is a property of the implementation and behavioral contract, which must be verified by integration tests.

## 11. Security and data integrity in PATCH

PATCH can expose a large attack surface if clients can freely submit field names, JSON Pointers, or operations inside an object graph. Core principles:

1. **Resource and field authorization:** a user permitted to edit product name is not necessarily permitted to edit price, ownerId, role, or payment status.
2. **No mass assignment:** PATCHable fields/paths must be allowlisted; never bind arbitrary JSON straight into an entity with privileged fields.
3. **Object-level access:** verify the user/tenant has access to the URI resource and any resources referenced in the patch.
4. **Payload and complexity bounds:** cap JSON Patch operation count, body size, JSON depth, array element count, and path scope.
5. **Pre-commit validation:** validate value constraints, data relationships, invariants, and permissions; if one operation fails, never commit prior operations.
6. **Race condition protection:** transactions, optimistic locking, and unique/foreign-key constraints in the database.
7. **No data leaks via errors:** return structured error codes with correlation IDs, without exposing secrets, stack traces, or other tenants' data.
8. **Consistent event emission:** with events/outbox, emit only committed business changes; workers must tolerate duplicate delivery.

JSON Patch example with two operations:

~~~http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op": "replace", "path": "/price", "value": 15000},
  {"op": "remove", "path": "/field-does-not-exist"}
]
~~~

Because the remove operation is invalid, **the entire patch must fail without leaving price changed to 15,000**. That is the atomicity requirement for applying a patch document, distinct from idempotency when sending the same request multiple times.

## 12. Focused PATCH testing

Testing must look beyond status 200. Verify **resource state after every call**, concurrency conditions, and post-timeout behavior.

### 12.1. Recommended test matrix

| Test | How to execute | Expected outcome |
|---|---|---|
| Repeated price assignment | Send same set-price patch twice under matching conditions | Final price equals set value, no cumulative increase |
| Repeated increment without dedup | Send custom increment twice in test environment | Number increments twice, proving non-idempotency |
| JSON Patch append | Send add to /tags/- twice | Can produce two identical elements per array semantics |
| Mid-document error | Op 1 valid, op 2 fails | No partial commit; data stays intact |
| Two users with same ETag | Read same version then PATCH concurrently | One update accepted; stale update receives 412 |
| Retry after commit with lost response | Simulate server commit then client timeout | No cumulative change if API guarantees replay safety |
| Repeated Idempotency-Key | Two requests with same key/payload sent concurrently | Business effect does not run twice |
| Reused key with different payload | Same key but different amount | Rejected per contract, never uses wrong result |
| Missing If-Match | Precondition-requiring endpoint | 428, data unchanged |
| Weak/stale ETag | Send unsuitable validator | Does not update violating precondition |
| Wrong Content-Type | Send JSON Patch to Merge-Patch-only endpoint | 415 or properly defined contract error |
| Uneditable field | PATCH role/owner/internal field | 403 or 422 per contract; data unchanged |
| Cross-tenant | Tenant A edits tenant B's resource | Rejected, no data or existence leak |
| Event/downstream retry | Deliver duplicate event after commit | No duplicate business action |

### 12.2. Spring MockMvc test example

Integration test example using an existing product fixture, GET with ETag, and an endpoint requiring If-Match. After a successful patch, retrying with **the same old ETag** must fail:

~~~java
String id = "P-100";
String etag = mockMvc.perform(get("/products/{id}", id))
    .andExpect(status().isOk())
    .andExpect(header().exists("ETag"))
    .andReturn()
    .getResponse()
    .getHeader("ETag");

String patchBody = "{\"price\":15000}";

mockMvc.perform(patch("/products/{id}", id)
        .contentType("application/merge-patch+json")
        .header("If-Match", etag)
        .content(patchBody))
    .andExpect(status().isOk())
    .andExpect(header().exists("ETag"));

mockMvc.perform(patch("/products/{id}", id)
        .contentType("application/merge-patch+json")
        .header("If-Match", etag)
        .content(patchBody))
    .andExpect(status().isPreconditionFailed());
~~~

At the integration level, **re-assert GET and DB data** to verify exact state rather than only checking 412. Concurrency and idempotency-key tests need a real storage/transaction environment or testing approach close enough to production to expose race conditions.

## 13. Practice exercise: designing a safely retryable PATCH

### Context

A shopping cart REST API provides:

- **GET /carts/C-01** returns a cart with item quantities and an ETag.
- **PATCH /carts/C-01/items/SKU-9** accepts a request to increase an item's quantity.
- Mobile clients retry when cellular networks are unstable.

Initial state is **quantity = 2**. The client wants to **add 1** and may resend on timeout. The team proposes two contracts:

**Option A — set absolute quantity**

~~~http
PATCH /carts/C-01/items/SKU-9 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "cart-item-v4"

{"quantity": 3}
~~~

**Option B — increment quantity relatively**

~~~http
PATCH /carts/C-01/items/SKU-9 HTTP/1.1
Content-Type: application/json
Idempotency-Key: cart-increment-8d7f-4a2c

{"operation": "increment", "amount": 1}
~~~

### Tasks

1. State whether A and B are inherently idempotent, and the outcome if each request is actually applied twice.
2. Explain in A why retrying with the old If-Match can return 412 even though quantity already equals 3.
3. In B, design the deduplication key: key scope, fingerprint, TTL, transaction, and handling two concurrent requests.
4. If two devices both add 1 starting from quantity = 2, how do you distinguish **two valid operations** from **a retry of one operation**?
5. Choose suitable statuses for missing If-Match, mismatched ETag, negative amount outside policy, unsupported Content-Type, and rate limit exceeded.
6. Propose five tests verifying data correctness and retry safety.

### Evaluation guide

**Option A:** setting quantity = 3 is idempotent with respect to quantity state. If unconditional and applied twice, quantity stays 3. With **If-Match v4**, the first call advances the version to v5, so retrying with ETag v4 typically gets 412 and does not apply again. If another device edited the cart, do not assume every 412 means "the previous attempt definitely succeeded."

**Option B:** increment +1 is non-idempotent if applied twice, so key-based dedup is required. Same key/payload of **one logical operation** changes quantity only once; two separate operations must use **two different keys**, and if both are valid, quantity increases by 2. Keys do not replace authn/authz and must handle concurrency inside a database transaction.

Reference statuses: **428** for missing precondition in A; **412** for mismatched If-Match; **422** for update amount violating business rules; **415** for wrong media type; **429** when exceeding rate limit. In B, same key with different payload must return a contract-appropriate error and not apply the second operation.

A strong test suite includes: sending duplicate requests; two devices updating concurrently; timeout after commit; resending same key across multiple instances; sending same key with different body; testing missing precondition; testing transaction failure; checking events/reconciliation after retry.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "PATCH is never idempotent" | PATCH **has no default guarantee**; a PATCH setting an absolute value can be idempotent |
| "PATCH is always idempotent because it edits one field" | Field count is not decisive; incrementing a single field is still non-idempotent |
| "JSON Patch is idempotent" | JSON Patch is an **instruction format**; each op and path has different semantics |
| "JSON Merge Patch is always safe to retry in every system" | Merging is usually idempotent on the document, but side effects, concurrency, and business rules still matter |
| "If-Match and Idempotency-Key are the same" | If-Match manages version preconditions; keys identify a resent logical operation |
| "412 means my earlier PATCH succeeded" | 412 only says the current precondition fails; another client may have caused the change |
| "Atomic PATCH means sending twice applies only once" | Atomicity covers **one patch document**; request repetition is a separate concern |
| "Retries with exponential backoff are safe" | Backoff does not prevent repeated stock increments or double charges |
| "Same 200 status means idempotent" | Must compare intended effect on state, not just status code |
| "PUT is idempotent, so use PUT instead of every PATCH" | PUT means replacing resource state; choose by resource contract rather than swapping methods arbitrarily |

## 15. Checklist when designing a PATCH endpoint

- [ ] Clearly define the resource URI and update permissions per field or path.
- [ ] Publish the patch document type and semantics of each operation.
- [ ] Know whether operations assign state or accumulate; never infer idempotency from the PATCH name.
- [ ] If timeouts trigger retries, provide a safety strategy: idempotency, If-Match, and/or idempotency key as needed.
- [ ] With If-Match: have proper strong ETags and atomic version check/write.
- [ ] With keys: define scope, fingerprint, TTL, processing state, transactions, and concurrent request handling.
- [ ] Support patch documents atomically, leaving no partial changes on failure.
- [ ] Statuses 200/204, 400/409/412/415/422/428/429, and 5xx are documented appropriately.
- [ ] OpenAPI documents Content-Type, request schema, preconditions, responses, errors, and examples.
- [ ] Test double submit, lost response, stale version, concurrent writes, invalid paths, cross-tenant access, and async side effects.

## 16. Takeaways and authoritative references

**PATCH is not idempotent by default.** Idempotency depends on **the state transformation executed by the patch document and application**: setting a fixed value can be idempotent, whereas accumulating or appending usually is not. **Atomicity** ensures a patch document is not half-applied; **If-Match/ETag** protects versioned updates; **Idempotency-Key** identifies retries of the same logical operation. Clients and servers must agree on the contract, especially when connectivity drops after the server commits.

Official references:

- [RFC 9110 — HTTP Semantics, Idempotent Methods, and Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110).
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789).
- [RFC 6902 — JavaScript Object Notation (JSON) Patch](https://www.rfc-editor.org/rfc/rfc6902).
- [RFC 7386 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7386).
- [RFC 6585 — Additional HTTP Status Codes (including 428)](https://www.rfc-editor.org/rfc/rfc6585).
