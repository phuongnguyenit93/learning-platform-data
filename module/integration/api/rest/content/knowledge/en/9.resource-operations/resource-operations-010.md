# Response Rules When the Same Operation Is Called Repeatedly

## 1. Problem: what should the API return when a client resends an operation?

In practice, clients do not always receive the response to a request they sent. A connection may drop right after the server writes data, a gateway may time out, a mobile app may resend when connectivity returns, or a queue may deliver the same message multiple times. The critical question is: **if the same operation is invoked again, does resource state change another time, and how should the HTTP response express the outcome?**

For example, a user clicks **Create Order**. The first POST persists successfully yet the response is lost. If the client automatically sends a similar POST again, the server could create two orders. Conversely, if the client repeats **DELETE /orders/123**, the API can guarantee the order ultimately no longer exists, even if response status codes differ across calls.

This lesson belongs to the **Resource Operations** chapter of the **INTEGRATION_API_REST** module. Learners combine resources, URIs, HTTP methods, status codes, data contracts, idempotency, authentication/authorization, OpenAPI, and Java/Spring testing to design consistent repeat-response rules.

Objectives:

1. Distinguish **repeated calls**, **retries**, **idempotency**, and **identical responses**.
2. State rules for GET, HEAD, PUT, DELETE, POST, and PATCH when the same operation is resent.
3. Select **200, 201, 202, 204, 304, 404, 409, 410, 412, 428, 429, 503** based on actual state and contract.
4. Use **Idempotency-Key**, **If-Match/If-None-Match** preconditions, ETags, and unique constraints to handle retries and concurrent writes.
5. Write tests proving business side effects are not duplicated, even when the first response is lost.
6. Design API contracts implementable and verifiable with Spring MVC, databases, and OpenAPI.

## 2. Idempotency describes effect, not identical responses

Under HTTP semantics, a method is **idempotent** when the intended effect on the server of multiple **identical** requests equals the effect of a single request. That does **not** mean status codes, response latency, or bodies must stay identical across every call.

Consider deletion:

~~~http
DELETE /api/v1/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

First deletion succeeds:

~~~http
HTTP/1.1 204 No Content
~~~

If the client resends the same DELETE after the order is already gone, one API may keep returning **204 No Content** under an "ensure resource is absent" contract; another API may return **404 Not Found** to report current state. **Both approaches can preserve idempotency** of the deletion effect.

Distinguish three concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Safe method** | Is the request's purpose purely informational, requesting no state change? | GET, HEAD, and OPTIONS are safe in HTTP; recording access logs does not turn GET into a business write. |
| **Idempotent method** | Does sending the same request multiple times have the same intended effect as once? | GET, HEAD, PUT, DELETE, and safe methods are inherently idempotent under HTTP semantics. |
| **Response replay** | Does the API proactively return the exact saved result from a prior request? | POST with Idempotency-Key may replay the 201, Location, and body of the first order creation. |

For GET, representations can change over time as other users edit resources; GET remains idempotent because GET itself does not aim to mutate the resource. For DELETE, a first response of 204 and a second of 404 do not break idempotency.

### What does calling "the exact same operation" mean?

Evaluating idempotency requires **same method, URI, payload, and relevant preconditions within the same permission context**. Two PUT requests with different bodies are not the same operation. Two POSTs with identical bodies lacking deduplication keys can be two requests intending to create two independent resources.

Business-layer actions like sending emails, charging payments, or emitting events can be **non-idempotent** even when the underlying database mutation looks idempotent. Therefore, separate **resource state** from **external side effects** during verification.

## 3. HTTP method matrix on repeated calls

| Method | Primary semantics | Idempotent by default? | Typical response rules |
| --- | --- | --- | --- |
| **GET** | Retrieve representation | Yes, also safe | **200 OK** with content, **304 Not Modified** on conditional request when unchanged, **404** if absent or hidden. |
| **HEAD** | Retrieve metadata matching GET without body | Yes, also safe | **200**, **304** when conditional matches, **404**...; HEAD carries no message body. |
| **PUT** | Create or replace state at a known URI | Yes | First create: **201 Created**; subsequent replace: **200 OK** (with body) or **204 No Content**. |
| **DELETE** | Request removing current link between URI and resource | Yes | Usually **204** on delete; later calls may return **204**, **404**, or **410** per contract; **202** if accepted but incomplete. |
| **POST** | Submit content for target resource to process per its own semantics | No | Each call can create a new resource (**201**), or use business idempotency to return the same resource outcome. |
| **PATCH** | Partially modify via change instructions | Not by default | Can be designed idempotent; typically **200** or **204**; use version preconditions to prevent conflicting overwrites. |

**Note:** PUT and DELETE are idempotent in **intended effect**. If an app attaches uncontrolled side effects to every call (e.g., issuing a fee invoice on every DELETE), the implementation violates idempotent behavior despite using the right HTTP method.

An API using a safe or idempotent method may still return **401/403/429/5xx** due to authentication, authorization, rate limiting, or infrastructure faults. Status codes reflect the outcome of **that specific HTTP request**, while data rules are verified independently.

## 4. GET/HEAD: repeating calls must not cause business mutations

Suppose a client reads:

~~~http
GET /api/v1/orders/123 HTTP/1.1
Accept: application/json
~~~

Server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-123-v4"

{"id":"123","status":"PENDING","version":4}
~~~

A subsequent GET may return 200 with the same data, or 200 with an updated representation if modified by another actor. That does not violate idempotency. **The server must never turn GET into payment confirmation, order deletion, or state transitions** simply because browsers call GET easily.

### Conditional GET to avoid resending unchanged content

Client sends:

~~~http
GET /api/v1/orders/123 HTTP/1.1
If-None-Match: "order-123-v4"
~~~

If the current representation matches that ETag and the unchanged condition holds, the server can return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-123-v4"
~~~

**304 is not an empty JSON 200 representation.** Clients can reuse stored data under applicable caching/validation rules. Never return 304 simply because "this is the second GET"; a conditional request and proper validator evaluation are required.

**HEAD** checks metadata/status without a response body. 404 or 403 responses must also follow the same authorization and resource-hiding policies as GET.

## 5. PUT: idempotent final state even when status changes

PUT normally targets a **predefined resource URI** and requests creating or replacing the representation per contract.

~~~http
PUT /api/v1/settings/users/u-42 HTTP/1.1
Content-Type: application/json

{"theme":"dark","language":"vi"}
~~~

If the URI has no resource yet, the first call creates it and returns:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/settings/users/u-42
~~~

Calling the exact same PUT again when the resource exists:

~~~http
HTTP/1.1 204 No Content
~~~

Two responses carry different codes, yet after both requests the settings remain **theme=dark, language=vi**. This is the canonical example of idempotency **not requiring identical response codes**.

If the server returns the representation after replacement, **200 OK** is also appropriate. When PUT creates a new resource initially, HTTP expects **201 Created**; when replacing an existing representation, servers return **200** or **204** for success.

### PUT is not arbitrary per-field patching

If the contract defines PUT as **replacing the full representation**, sending a body missing fields can mean clearing or resetting those fields. Use PATCH for partial updates when supported by the contract. Never implement PUT as implicit PATCH on one endpoint and full replacement on another without explicit documentation.

PUT idempotency also does not eliminate **lost updates**. For example:

1. Client A GETs version 4.
2. Client B updates the record to version 5.
3. Client A PUTs the stale representation back, overwriting B's edit.

To prevent this, enforce concurrency controls such as **If-Match** or business versions; see Section 9.

## 6. DELETE: choose an explicit policy when the resource is gone

For **DELETE /api/v1/orders/123**, two common designs exist:

| Policy | First successful delete | Repeat call after deletion | Characteristics |
| --- | --- | --- | --- |
| **"Ensure absent"** | 204 No Content | 204 No Content | Client does not need to distinguish just-deleted vs. already-deleted; simple retries. |
| **"Distinguish absent"** | 204 No Content | 404 Not Found | Client learns URI currently has no resource; still effect-idempotent. |

**410 Gone** can fit when the server knows a resource previously existed, is now gone, and that condition is likely permanent. Using 410 for every deleted resource is unnecessary; many systems retain no tombstones or avoid disclosing historical existence.

### DELETE does not always finish immediately

If a large deletion runs asynchronously, the server can return **202 Accepted**, along with an operation status URI and tracking instructions. **202** does not confirm deletion finished, so clients must inspect actual status.

If deletion is forbidden by business rules (e.g., settled order), return **409 Conflict** rather than pretending deletion occurred. If the caller lacks permission, use **403 Forbidden** or **404 Not Found** per existence-hiding policy. Never return 204 unconditionally before verifying constraints.

### Side effects and events must tie to actual state transitions

Consider a draft-deletion endpoint:

~~~text
DELETE #1:
  Exists -> Absent
  Emit one DraftDeleted event -> 204

DELETE #2:
  Already absent -> Still absent
  Emit zero business events -> 204 or 404
~~~

Distinguish **HTTP audit logs**, which may record every incoming request, from **business events**, which should fire only on actual state changes. If every retry fires a "draft deleted" email or repeats undeduplicated side effects, resource state looks right while downstream integrations break.

## 7. POST: two identical requests can mean two distinct creations

In HTTP, **POST is not idempotent by default**. Sending the same payload twice to a collection can create two resources:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
~~~

First response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-1001
~~~

If the client retries and the server lacks deduplication, the second response can be:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-1002
~~~

This may be right in an app permitting multiple separate purchases of the same product, yet **wrong** when the second call is merely a post-timeout retry of one order intent. The API must distinguish these two cases with an explicit contract.

### Idempotency-Key for POST

A widely used pattern is having clients generate a fresh **Idempotency-Key** per **unique business intent** and **reuse that exact key on retries**:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 7b9b9326-5cb8-4c43-8ee6-f955f6595367

{"sku":"BOOK-42","quantity":1}
~~~

The server creates **ord-1001** on the first call:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-1001
Content-Type: application/json

{"id":"ord-1001","sku":"BOOK-42","quantity":1,"status":"PENDING"}
~~~

When receiving **the same key and same request content within the same permission scope**, the server can **replay the stored response**, including 201, Location, and ord-1001's body. Replaying the exact response here is an **API convention**, not an intrinsic property of POST.

Another contract may return **200 OK** with the existing resource. Both approaches can be valid, provided they are documented so clients know what retries return. If replaying 201, guarantee no extra resource is created.

**Avoid** collapsing two intentional purchases of the same product into one order merely because their JSON bodies match. Each new user intent gets a fresh key; keys identify retries of the same intent.

## 8. What must an Idempotency-Key contract define?

The **Idempotency-Key** header name is widely adopted, yet server and client must agree on full rules: the header alone does not guarantee deduplication.

| Aspect | Rule to publish | Bug if omitted |
| --- | --- | --- |
| **Key scope** | Bind to tenant/principal, endpoint, or operation type per policy | Another user could retrieve someone else's saved response/data |
| **Single intent** | One key per valid creation attempt; keep key on retries | Reusing a key for a new command drops the new action |
| **Fingerprint** | Compare method, target, business params, and normalized body | Same key with different payload gets treated as valid retry |
| **Concurrency** | Only one request executes business logic; concurrent duplicates wait, receive pending state, or defined error | Two nodes process the same key and create duplicates |
| **Final outcome** | Store created resource, status, Location/body, or enough data to reconstruct response | Retries cannot tell where the order was created |
| **Retention window** | TTL/retention covering expected retry window | Expired key lets old retry create a duplicate |
| **Failures and retries** | Which errors are cached/replayed vs. retryable; handling indeterminate state | Falsely replaying a 500 error, or doubling side effects on retry |
| **Data protection** | Keep tokens/PII out of keys; never leak responses cross-tenant | Info leaks through idempotency storage |

Sample convention:

- **Missing** key on an endpoint requiring it: return a contract-defined error, e.g., **400 Bad Request** with explanation.
- New key, valid request: execute exactly once, return creation result.
- Same key and **same fingerprint**, already finished: replay saved result.
- Same key with **different fingerprint**: return **409 Conflict** without executing a new command.
- Same key currently in flight for another request: return **409 Conflict** ("in progress"), or **202 Accepted** with an operation resource in async designs, or wait briefly and replay on completion. Pick and document one policy.

**Never treat 409 as an unconditional auto-retry signal.** Clients retry only after confirming the cause is an in-flight identical request and respecting backoff/contract rules. When 409 stems from a mismatched payload or state conflict, fix the request or resolve the conflict first.

### On computing fingerprints

Avoid comparing raw JSON strings if property ordering or whitespace is insignificant under the contract. Compute fingerprints from normalized representations and parameters affecting the outcome. Conversely, never ignore fields that alter business meaning (e.g., currency, amount, resource owner).

### Retention is finite

An idempotency key may be retained for 24 hours, 72 hours, or another business-chosen window. After expiration, the server **may** no longer recognize stale retries; document this clearly. For financial tasks or orders with business keys, pair TTL caches with **unique business constraints** or reconciliation rather than relying solely on expiring keys.

## 9. Conditional requests: avoiding overwriting or deleting the wrong version

Idempotency alone does not regulate **two users editing the same resource concurrently**. HTTP provides precondition headers, notably **If-Match** and **If-None-Match**.

### 9.1. If-Match for updating the expected version

Suppose GET returns an ETag:

~~~http
HTTP/1.1 200 OK
ETag: "task-42-v7"
Content-Type: application/json

{"id":"42","title":"Draft","version":7}
~~~

Client updates the title:

~~~http
PATCH /api/v1/tasks/42 HTTP/1.1
If-Match: "task-42-v7"
Content-Type: application/merge-patch+json

{"title":"Completed"}
~~~

If the current ETag is still **"task-42-v7"**, the server applies the edit and returns 200 with the new representation or 204 without a body. If the resource already moved to version 8, the precondition fails; typical response:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Precondition Failed",
  "status": 412,
  "detail": "Resource version no longer matches"
}
~~~

The client can GET the new version, show the conflict to the user, and submit a new update with the current ETag. **Never retry infinitely with the same stale If-Match.**

When the server requires preconditions on updates prone to lost updates and the client omits the header, use **428 Precondition Required**. 428 differs from 412: one means **a required precondition was omitted**, the other means **a precondition was sent and failed**.

### 9.2. If-None-Match: * to create only if absent

The client has a specific URI and wants creation **only if the resource does not exist yet**:

~~~http
PUT /api/v1/settings/users/u-42 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"theme":"dark"}
~~~

- First call when URI is empty: server creates the resource and returns **201 Created**.
- Repeat call when resource already exists: **If-None-Match: \*** fails; returns **412 Precondition Failed**.

The data outcome remains idempotent. Because the client explicitly requested **create-only**, repeating receives a different response without overwriting.

### 9.3. Avoid non-atomic two-step check-then-write

Checking "GET version, if matching then UPDATE" without concurrency protection is insufficient. Two requests can both read version 7 and both proceed to write.

Use **conditional UPDATE**, optimistic locking via a version column, transactions, or an equivalent mechanism; enforce conditions at the authoritative write point. Use strong ETags when exact representation matching is needed, keeping ETag calculation aligned with database versions.

## 10. PATCH: partial updates may or may not be idempotent

PATCH sends a set of changes rather than replacing the full resource. Idempotency depends on **payload semantics**:

| PATCH type | Example | What happens if sent twice? |
| --- | --- | --- |
| Setting a fixed value | JSON Merge Patch **{"status":"DONE"}** | Usually yields the same final state, absent other conditions |
| Replacing at a specific path | JSON Patch **replace** value | Can be idempotent if applied in compatible state |
| Incrementing a counter | Business command "increment counter by 1" | Increments twice without a deduplication key |
| Appending to a list | JSON Patch **add** to array position | Can insert twice or alter order/result |
| Update with If-Match | PATCH with stale ETag | First may succeed; retry may receive 412 once version advances |

Even "set status=DONE" must consider side effects. If every call publishes **OrderCompleted** and sends a notification, the implementation is not business-idempotent. Emit events only on actual state transitions and deduplicate in consumers.

Because PATCH is not guaranteed idempotent by HTTP, clients **must not blindly auto-retry** arbitrary PATCHes after timeouts. Contracts must state which updates are repeat-safe, or require preconditions/idempotency keys.

## 11. Status codes and handling after repeat calls

| Code | Meaning on repeat call | What should the client do? |
| --- | --- | --- |
| **200 OK** | Operation completed returning representation/result; may be update or replay | Use data per schema; do not assume a new resource was created |
| **201 Created** | Contractual creation completed; on idempotent replay may repeat initial response | Read resource URI from Location and documented body |
| **202 Accepted** | Request accepted, processing incomplete | Poll operation/status endpoint; do not assume final resource is ready |
| **204 No Content** | Operation succeeded, no message body returned | Do not parse JSON body; rely on URI and known contract |
| **304 Not Modified** | Conditional GET/HEAD needs no representation transfer | Reuse cached copy per caching rules |
| **400 Bad Request** | Request violates contract or lacks required idempotency key | Fix request; do not retry identically |
| **404 Not Found** | URI has no visible resource for caller; may be repeat DELETE | Follow client policy: conclude deletion or handle error per endpoint |
| **409 Conflict** | Version/state/business-key conflict or same key with different body | Inspect cause; retry only when contract permits |
| **410 Gone** | Resource known to be no longer available and disclosed as such | Do not auto-resend request to "restore" it |
| **412 Precondition Failed** | If-Match/If-None-Match failed | Re-GET and decide; never blind-retry with stale precondition |
| **428 Precondition Required** | Missing precondition mandated by server for that request | Supply appropriate If-Match/condition and resend |
| **429 Too Many Requests** | Rate limited | Honor Retry-After if present, back off, and cap retries |
| **503 Service Unavailable** | Service temporarily unavailable | Controlled retry if safe/idempotent or protected by dedup key |

A **5xx** error after POST **does not prove the transaction rolled back**. The database may have committed while response serialization failed or the gateway disconnected. That is why retries need idempotency keys and/or status lookup APIs by business ID.

### Does Retry-After guarantee success?

No. **Retry-After** advises when to retry in context; clients still need overall deadlines, backoff, jitter, and attempt caps. For side-effecting POSTs, Retry-After never replaces an idempotency key.

## 12. Designing resilient deduplication across parallel instances

In-memory per-instance caches fail: the first request hits instance A, the retry hits instance B, and both create resources. Deduplication must live at an **authoritative store**, typically via unique constraints and database transactions or equivalent atomic primitives.

### 12.1. Illustrative idempotency storage schema

~~~sql
CREATE TABLE idempotency_records (
    tenant_id        VARCHAR(64)  NOT NULL,
    operation_name   VARCHAR(100) NOT NULL,
    idempotency_key  VARCHAR(200) NOT NULL,
    request_hash     VARCHAR(128) NOT NULL,
    state            VARCHAR(20)  NOT NULL,
    response_status  INTEGER,
    response_location TEXT,
    response_body    TEXT,
    created_at       TIMESTAMP NOT NULL,
    expires_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, operation_name, idempotency_key)
);
~~~

This model is **illustrative**, not copy-paste SQL for every engine. Production deployments must tune column types, tenant partitioning, PII protection inside stored responses, expiration pruning, and index optimization.

### 12.2. Flow with database transactions

~~~mermaid
flowchart TD
  R[POST + Idempotency-Key] --> V{Key and request valid?}
  V -->|No| E[400 / validation error]
  V -->|Yes| C[Look up / claim key atomically]
  C --> D{Key already exists?}
  D -->|Yes, hash differs| X[409 Conflict]
  D -->|Yes, completed| P[Replay saved response]
  D -->|Yes, in progress| I[Wait / 409 / 202 per contract]
  D -->|No| T[Transaction: create resource + save result]
  T --> S{Commit succeeds?}
  S -->|Yes| O[201 + Location + body]
  S -->|No| F[Rollback / appropriate error; safe to retry]
~~~

When creating the resource and saving the idempotency record in **the same database**, wrap both in a transaction so **both commit or both roll back together**. If two requests race on a key, unique constraints/row locks let one proceed while the other waits or reads the outcome. Never write an unlocked **if key absent then insert** check—both requests can pass it simultaneously.

If the domain also calls **payment gateways or sends webhooks outside the DB transaction**, a local DB transaction cannot undo external side effects. Use partner-side idempotency, **outboxes**, workflows/sagas, intermediate states, and reconciliation to safeguard the full flow.

### 12.3. Failures between commit and response

Hard failure scenario:

1. Server creates order **ord-1001** and commits.
2. HTTP connection drops before client receives 201.
3. Client cannot tell whether the first request succeeded.
4. Client resends with the same idempotency key.
5. Server reads the durable outcome and returns **Location /orders/ord-1001**, without creating a second order.

If storing the response in a key store **non-atomically** relative to order creation, step 1 can succeed while saving the key record fails, leaving retries unable to recognize the prior creation. Keep a clear commit point, maintain mappings to created resources, and reconcile failed states.

## 13. Conditional creation and updates in Spring MVC

Examples use Spring MVC and Java 17+ to illustrate **HTTP semantics**. Business services and persistence must add real transactions, locking/optimistic concurrency, authorization checks, and error handling.

### 13.1. Consistent DELETE under "ensure absent" policy

~~~java
@RestController
@RequestMapping("/api/v1/drafts")
public class DraftController {

    private final DraftService drafts;

    public DraftController(DraftService drafts) {
        this.drafts = drafts;
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(
            @PathVariable UUID id,
            Authentication authentication) {

        // Service checks permissions and emits events only when
        // the draft actually transitions to deleted state.
        drafts.deleteIfExistsAuthorized(id, authentication);

        return ResponseEntity.noContent().build();
    }
}
~~~

Under this contract, **204** returns once "ensure no draft remains that caller is allowed to delete" succeeds. The service must handle **403/404 or existence-hiding policies** properly before the controller returns 204; never return 204 to mask database errors or missing permissions.

### 13.2. Create-or-replace PUT

~~~java
@RestController
@RequestMapping("/api/v1/preferences")
public class PreferenceController {

    private final PreferenceService preferences;

    public PreferenceController(PreferenceService preferences) {
        this.preferences = preferences;
    }

    @PutMapping("/{userId}")
    public ResponseEntity<PreferenceResponse> put(
            @PathVariable String userId,
            @Valid @RequestBody PreferenceRequest body,
            Authentication authentication) {

        // Upsert must execute atomically and verify caller
        // is authorized to act on userId.
        PreferenceWriteResult result =
                preferences.upsertAuthorized(userId, body, authentication);

        if (result.created()) {
            URI location = URI.create("/api/v1/preferences/" + userId);
            return ResponseEntity.created(location).body(result.value());
        }

        return ResponseEntity.ok(result.value());
    }
}
~~~

In this example, **PreferenceRequest**, **PreferenceResponse**, **PreferenceWriteResult**, and the service are domain types you define. The code focuses on the HTTP contract; paths containing userId must be encoded/validated against URI and authorization rules.

**First PUT creates and returns 201; subsequent replacement returns 200.** Despite differing codes, with identical payloads and no side effects, the target state stays the same. Never determine `created` via an unlocked existence check followed by insert; handle races in persistence.

### 13.3. Checking preconditions in the right place

Controllers can accept **If-Match** and pass it to services. Yet version comparisons must run **at the authoritative write point**, never comparing ETags in memory before running an unconstrained UPDATE.

Pseudocode:

~~~text
PATCH /tasks/42 with If-Match "v7"
   -> authorize caller
   -> conditional UPDATE tasks
        SET title = ..., version = 8
        WHERE id = 42 AND version = 7
   -> affected rows = 1: 200/204, new ETag if applicable
   -> affected rows = 0:
        distinguish absent, unauthorized, or
        changed version per API policy
        -> appropriate 404/403 or 412
~~~

For server-issued ETags, keep versions and representations tightly synchronized. If data changes without reflecting in the version, validators evaluate inaccurately.

## 14. OpenAPI: documenting responses for repeat calls

OpenAPI should document **repeat and conflict semantics** directly in descriptions, not merely list status codes. Concise example for DELETE and PUT:

~~~yaml
openapi: 3.1.0
info:
  title: Preferences and Drafts API
  version: 1.0.0
paths:
  /api/v1/preferences/{userId}:
    put:
      summary: Create or replace user preferences
      description: >
        PUT has idempotent effects. Creates and returns 201 if no
        preferences exist at the URI; replaces and returns 200 if present.
        Concurrent updates must follow the API's versioning policy.
      parameters:
        - in: path
          name: userId
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [theme, language]
              properties:
                theme: { type: string }
                language: { type: string }
      responses:
        '201':
          description: New preferences created
          headers:
            Location:
              description: URI of the new resource
              schema: { type: string, format: uri-reference }
        '200':
          description: Existing preferences replaced
        '412':
          description: Precondition failed if API supports conditional requests
  /api/v1/drafts/{id}:
    delete:
      summary: Ensure draft no longer exists
      description: >
        After verifying permissions and business rules, returns 204
        whether the resource was just deleted or was already absent.
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string, format: uuid }
      responses:
        '204':
          description: No deletable draft remains
        '403':
          description: Forbidden
        '409':
          description: Cannot delete due to business state
~~~

For POST, document **Idempotency-Key**: whether required, scope, TTL, replay behavior, mismatched-payload errors, in-progress behavior, and whether retries yield 201/200/202/409 per contract. If a response returns a JSON body, declare its schema; **204** must never have a body.

### Example header specification for order creation POST

~~~yaml
parameters:
  - in: header
    name: Idempotency-Key
    required: true
    description: >
      Unique key for a single order-creation intent; reuse on retries.
      Same key with a different payload is rejected.
    schema:
      type: string
      minLength: 1
      maxLength: 200
~~~

This snippet belongs inside an **operation object** under POST in a complete OpenAPI spec. Do not mistake this documentation for automatic HTTP-level idempotency enforcement.

## 15. Client-side retries: when is retrying safe?

Never build middleware that **retries every failed request blindly**. Base retry decisions on method, idempotency contract, error class, and total budget.

| Situation | Suggested client behavior |
| --- | --- |
| GET timeout / transient network error | Bounded retries with backoff and jitter; watch cache/ETag |
| HEAD timeout | Bounded retries |
| PUT with same URI/body and no dangerous side effects | Safe to retry since intended effect is idempotent; review preconditions |
| DELETE timeout | Retryable; understand 204/404/410 policy and permissions |
| Order-creation POST without idempotency key | Do not blind-retry; check status via business identifier or deduplication API |
| POST with durable idempotency key | Retry **same key and payload** within contract TTL; handle replayed responses |
| PATCH incrementing counters or appending items | Do not blind-retry; require key or conditional writes |
| 401/403 | Fix auth/permissions through proper flow; never retry infinitely |
| 409 due to mismatched payload for key | Stop and fix request or issue a new key for a new intent |
| 412/428 | Re-GET/reconcile or attach precondition before resending |
| 429/503 with Retry-After | Respect delay, cap attempts, avoid retry storms |

### Backoff and total deadline

Conceptual algorithm:

~~~text
attempt = 0
while attempt < maxAttempts and totalDeadlineNotExceeded:
    send request with SAME idempotency key if this is a retry
    if successful: return result

    if permanent client error: stop
    if 409/412: apply conflict policy, do not blind retry
    if transient and operation is retry-safe:
        wait respecting Retry-After if present
        otherwise exponential backoff with jitter
        attempt += 1
        continue
    stop

return final error/unknown-outcome status
~~~

If a client times out when the request may have committed, the outcome is **unknown**, not "definitely failed." UIs should represent that clearly and query status by operation ID, business ID, or idempotency key if supported.

## 16. Testing repeat calls with Java/Spring and concurrency cases

### 16.1. HTTP PUT create-then-replace test

A MockMvc test verifying **different statuses yet consistent final representation**:

~~~java
@Test
void repeatedPutDoesNotCreateAnotherPreference() throws Exception {
    String payload = """
        {"theme":"dark","language":"vi"}
        """;

    mockMvc.perform(put("/api/v1/preferences/u-42")
            .contentType(MediaType.APPLICATION_JSON)
            .content(payload))
        .andExpect(status().isCreated());

    mockMvc.perform(put("/api/v1/preferences/u-42")
            .contentType(MediaType.APPLICATION_JSON)
            .content(payload))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.theme").value("dark"));

    mockMvc.perform(get("/api/v1/preferences/u-42"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.language").value("vi"));
}
~~~

Tests require clean data fixtures, valid principals, and real PreferenceService logic; never disable authorization checks to force green tests. Also verify row counts and business events when side effects exist.

### 16.2. Repeated DELETE test

~~~java
@Test
void deleteIsRetrySafe() throws Exception {
    mockMvc.perform(delete("/api/v1/drafts/42"))
        .andExpect(status().isNoContent());

    mockMvc.perform(delete("/api/v1/drafts/42"))
        .andExpect(status().isNoContent());

    mockMvc.perform(get("/api/v1/drafts/42"))
        .andExpect(status().isNotFound());
}
~~~

This test assumes a contract returning **204 on both calls**. If your API returns 404 on the second call, adjust expectations to match the contract while still asserting final absence.

### 16.3. Mandatory test matrix for POST with idempotency key

| Test | Passing evidence |
| --- | --- |
| First request with new key | 201, Location, resource actually persisted |
| Retry same key, same payload | Same resource ID, no extra rows, response matches contract |
| Same key, different payload | 409, zero new side effects |
| Two concurrent requests with same key hitting two instances | Only one resource/transaction committed |
| Timeout after DB commit before response | Retry recovers the already-committed outcome |
| New request with new key and identical payload | Creates a second resource if domain allows |
| Key belonging to another tenant | Cannot read/replay prior tenant's response |
| Expired key | Matches published TTL/reconciliation/unique business rule |
| Failure prior to commit | Rolls back cleanly and allows safe retry |
| External DB/queue side effects | Outbox/consumer deduplicates on replay |

To test real concurrency, run integration tests against a database with unique constraints, launch two synchronized threads/clients concurrently, and assert row counts post-commit. Mock tests merely counting method calls inside one JVM **do not prove** multi-instance race protection.

### 16.4. Optimistic locking tests

- GET version **v4**, client A updates with **If-Match: v4** → succeeds and increments version.
- Client B retries with **If-Match: v4** → **412** per policy; newer data preserved.
- Client omits **If-Match** when required → **428**.
- Authorization tests verify a client cannot inspect ETags or contents of another tenant's resource simply by guessing URIs.

## 17. Common design mistakes

### Mistake 1: Equating idempotency with always returning 200

First-time creation via PUT expects **201**, while subsequent replacements use **200/204**. DELETE can return 204 then 404. Idempotency lies in **effect**, not fixed status codes.

### Mistake 2: Using GET for state-changing actions

For example, **GET /orders/123/confirm** mutating order status. Caches, crawlers, and browsers freely re-issue GETs. Model state mutations using appropriate methods and resources with explicit idempotency.

### Mistake 3: Relying solely on existence checks before insert

~~~text
if not exists(order for key):
    insert(order)
~~~

Two concurrent requests both see "absent" and both insert. Use **unique constraints + transactions/atomic claims**, never just single-process `synchronized` blocks.

### Mistake 4: Generating a fresh key on every retry

If a client retries POST with a new random key after a timeout, the server treats it as a **new intent**. Keep the same key throughout the operation's lifecycle, even across app restarts if required by policy.

### Mistake 5: Deduplicating only inside the database

Avoiding duplicate order rows while sending two confirmation emails or charging a payment gateway twice on retries is still a business bug. Combine **transactional outbox, event IDs, consumer deduplication**, and partner-side idempotency.

### Mistake 6: Returning 204 to mask all DELETE failures

If the database is unreachable, returning 204 misleads clients into thinking deletion succeeded. Distinguish operational failures, permission denials, business locks, and already-absent resources.

### Mistake 7: Treating If-Match as a controller-only check

Non-atomic check-then-update still suffers race conditions. Perform conditional writes or optimistic locking in the database.

### Mistake 8: Confusing "accepted" with "completed"

A running asynchronous job is not equivalent to a created final resource. **202** needs an explicit operation resource/status; **201** applies once contractual creation finishes.

## 18. Practice exercise: event registration confirmation API

An event management system has these resources:

- **POST /api/v1/registrations**: creates a registration, server generates ID.
- **GET /api/v1/registrations/{id}**: reads registration.
- **PUT /api/v1/registrations/{id}/preferences**: resets preferences.
- **PATCH /api/v1/registrations/{id}**: updates status with versioning.
- **DELETE /api/v1/registrations/{id}**: cancels an unconfirmed registration; repeat calls when already cancelled are permitted.

Business rules: users may retry over flaky networks; separate registrations can share identical payloads as distinct intents; never create duplicate registrations from timeouts; send the confirmation email at most once per registration.

### Tasks

1. Create a table showing **method, URI, first-call result, repeat-call result, final resource state** for all five endpoints.
2. Propose an **Idempotency-Key** policy for POST: user/tenant scope, fingerprinting, TTL, replay, concurrent duplicates, and mismatched-payload handling.
3. Diagram the flow from initial POST → DB commit → dropped HTTP response → client retry → returning the same registration ID.
4. Write OpenAPI snippets for **201 Created**, Location, 409/412/428 cases, statuses, and bodies.
5. Implement PUT preferences so resending identical bodies emits no redundant business events.
6. For PATCH, choose **If-Match** to block lost updates and specify the 412 response.
7. Pick either DELETE policy (**204→204** or **204→404**) and explain why it remains idempotent.
8. Write integration tests for two concurrent POSTs with the same key, two different keys with identical payloads, and retry after lost response.
9. Design an idempotent outbox/email worker so replayed events never send two emails.
10. Describe backoff, Retry-After, unknown-outcome behavior, and how the UI queries status.

### Self-check scenarios

| Scenario | Expected outcome |
| --- | --- |
| Send POST twice with same key and payload | One registration; replayed response per contract |
| Send POST twice with different keys and identical payload | Creates two registrations if domain permits |
| Retry POST with same key but changed contact email | 409 or published key-conflict error |
| PUT preferences creating then setting identical state | 201 then 200/204; final state unchanged |
| DELETE a resource then DELETE again | 204 then 204/404 per contract; no duplicate delete side effects |
| PATCH status from v3 when already at v4 | 412; v4 not overwritten |
| Database outage mid-processing | No fake success; safe transactional retry |
| Queue redelivers email event | Single business effect despite multiple deliveries |

## 19. Checklist before publishing repeat-call rules

| Check question | Passing criterion |
| --- | --- |
| Does the method match actual effects? | GET/HEAD cause no business state changes; PUT/DELETE remain idempotent |
| Do clients know what repeat calls mean? | Docs specify first-call and repeat-call codes |
| Is duplicate POST risk mitigated? | Idempotency contract and atomic unique enforcement exist |
| Are same-key/same-payload vs. same-key/different-payload distinguished? | Clear conflict error and fingerprinting |
| Is multi-instance concurrency handled? | Integration tests prove single commit |
| Are lost updates prevented? | If-Match/ETag and atomic conditional writes where needed |
| Are side effects idempotent? | Outbox, event IDs, consumer dedup, and retry rules |
| Are 4xx/5xx/429/503 handled properly? | Client retries are bounded and unknown outcomes classified |
| Are 202/201/204 used accurately? | Acceptance is never conflated with completion |
| Do OpenAPI and tests reflect the contract? | Statuses, headers, bodies, concurrency, permissions, and retries verified |

## 20. Summary

**Response rules when repeating the same operation** begin by asking about **effects on resource state**: after two identical requests, does state change a second time? Only then decide which HTTP status code best describes the **current outcome** and **contract semantics**.

GET/HEAD are safe; PUT and DELETE are idempotent under HTTP semantics; POST and PATCH must be evaluated per operation. **201 followed by 200**, or **204 followed by 404**, can still be an idempotent API; **201 followed by 201 with two different URIs** often signals a POST duplicated by retries.

In real systems, returning the right code is only part of the solution. Safe retries require **atomic write points, deduplication keys, version controls, guarded side effects, and tests covering lost responses**.
