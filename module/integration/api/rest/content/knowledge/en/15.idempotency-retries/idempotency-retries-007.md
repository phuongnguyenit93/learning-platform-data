# Designing Idempotency Keys for Side-Effecting POSTs

## 1. Why Can One POST Produce Two Side Effects?

A client sends `POST /v1/payments` to collect a payment. The server records the payment successfully, yet the network drops before the client receives `201 Created`. Unsure whether the request finished, the client resends it. If the server treats the second call as a brand-new request, the customer may be charged twice.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Payment API
    participant D as Database/Provider
    C->>A: POST /payments (request X)
    A->>D: Create payment/charge
    D-->>A: Success
    Note over A,C: Response lost on the network
    C->>A: Retry POST (still request X)
    A->>D: Without deduplication: executes a second time!
~~~

HTTP requests can be retransmitted by the client, SDK, or a retry-enabled intermediary. Consequently, **"the server finished"** and **"the client knows the server finished"** are two distinct states. You cannot eliminate this ambiguity merely by raising timeouts.

An **idempotency key** identifies **one single business intent**. When a client repeats a POST with the **same key and same request content**, the server recognizes the prior call, avoids re-executing side effects, and returns the contracted outcome.

This lesson belongs to the **Idempotency and Retries** chapter of the **INTEGRATION_API_REST** module: designing REST APIs via resources, URIs, HTTP methods, status codes, and data contracts, combined with authentication/authorization, error handling, OpenAPI, and testing in Java/Spring.

After this lesson, you will be able to design an `Idempotency-Key` contract, choose key scope and retention, prevent races between concurrent POSTs, handle crashes and timeouts, integrate payment gateways or queues, and write tests proving **one intent never creates two side effects**.

## 2. POST, Retries, and Idempotency Are Three Distinct Concepts

| Concept | Meaning | Example |
|---|---|---|
| **HTTP idempotent method** | Sending identical requests multiple times has the same intended effect on server state as once | PUT/DELETE are idempotent per HTTP; responses need not be identical |
| **Retry** | Resending after a timeout, connection drop, or transient error | Client resends POST after receiving no response |
| **Business idempotency** | Multiple deliveries of one intent cause at most one corresponding business effect | One payment request never produces two charges |

**POST is not idempotent by default.** Even so, an API can provide idempotency for a POST endpoint through deduplication keys. That is an **API-specific contract**, not a change to standard HTTP semantics for all POSTs on the Internet.

A common error is relying solely on payloads: "two POSTs with the same amount and item must be the same request". That fails when a user **intentionally buys the same item twice**. Distinguish carefully:

- **Retry of the same intent:** keep the **same** `Idempotency-Key` and semantically identical payload.
- **New intent, even with identical payload:** use a **new key**.
- **Same key with changed payload:** **reject**; never guess it is a valid retry.

### 2.1. Which Endpoints to Prioritize?

Prioritize POSTs with costly or hard-to-reverse consequences: **payments, order creation, refund requests, ticket issuance, reservations, money transfers, and business emails/SMS**. For read queries, use GET with proper semantics; never use keyed POSTs to mask a misdesigned HTTP method.

## 3. Minimum HTTP Contract

Suppose `POST /v1/orders` creates an order. The client mints one fresh random key per **click of "Place Order"**:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "b3d4c0ec-4021-48e1-893f-20bd53acdd52"

{
  "cartId": "cart-51",
  "deliveryOption": "STANDARD"
}
~~~

This example formats **`Idempotency-Key` as a Structured Field String** (enclosed in double quotes); pick one parsing rule and publish it consistently across SDKs and clients. Many production APIs use unquoted UUIDs by custom convention; **never mix both forms inconsistently** when validators accept only one. The UUID here is purely an opaque token—it **does not** authenticate the user.

Initial success:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/o-900
Content-Type: application/json
Cache-Control: no-store

{
  "id": "o-900",
  "status": "CREATED",
  "totalAmount": "250000"
}
~~~

If the client **misses** the first response, it retries with the **same key and payload**:

~~~http
POST /v1/orders HTTP/1.1
Idempotency-Key: "b3d4c0ec-4021-48e1-893f-20bd53acdd52"
Authorization: Bearer <access-token>
Content-Type: application/json

{"cartId":"cart-51","deliveryOption":"STANDARD"}

HTTP/1.1 201 Created
Location: /v1/orders/o-900
Content-Type: application/json
Cache-Control: no-store

{"id":"o-900","status":"CREATED","totalAmount":"250000"}
~~~

This sample API chooses to **replay status, `Location`, and stored body**. Another product may return `200 OK` on replay if clearly documented; the invariant is **never creating a second order** and letting the client access the created resource. Dynamic headers like `Date` or `Request-Id` need not match byte-for-byte, yet business-result headers and payloads must stay consistent.

### 3.1. Four Critical Scenarios

| Key State Within Valid Scope | Condition | Recommended Behavior |
|---|---|---|
| **Unseen** | Fresh key, valid request | Atomically register key, execute once, persist outcome, respond |
| **In progress** | Same key, same fingerprint, prior request still running | Return `409 Conflict` with code `REQUEST_IN_PROGRESS` and `Retry-After`, or bounded wait per contract |
| **Completed** | Same key, same fingerprint | Replay stored outcome; **do not re-run** side effects |
| **Different content** | Same key, different fingerprint | Reject, e.g., `422 Unprocessable Content` with code `IDEMPOTENCY_KEY_REUSED` |

Example error when reusing the key with a modified cart:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/idempotency-key-reused",
  "title": "Unprocessable Content",
  "status": 422,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "This key was already used for a different request."
}
~~~

**No single error-code table is mandatory for every implementation.** This example uses 422 for key/payload mismatch and 409 for in-progress; another API might use 409 for both if documented cleanly. When a **required** header is omitted, return 400 with Problem Details explaining how to fix the request.

### 3.2. Choosing Key Retention Duration

The server must publish a **retention window**, e.g., **24 hours from initial ingestion** (purely illustrative). Clients can rely on replays only within that window. **TTL expiry does not erase prior side effects**: allowing key reuse after record cleanup with no additional business constraint risks creating duplicate orders on late retries.

For payments, refunds, or financial transactions, consider **longer-lived business-ID tombstones/deduplication**, disallowing key reuse, or independent transaction lookup APIs. Never advertise "eternally exactly once" when the ledger retains records for only 24 hours.

## 4. Key Design: Who Generates It, What Scope It Has, and What Data It Binds To

### 4.1. Client-Side Generation

A strong choice is a random UUID (e.g., UUIDv4) or token with equivalent entropy. Clients should:

1. Generate the key **once** when starting the order/payment intent.
2. Keep the key across timeouts, retries, reloads, or network handoffs while it remains the **same intent**.
3. Never reuse the key for a new operation, even if the payload happens to look identical.
4. Never embed access tokens, emails, card numbers, or personal data in keys.

**Never use a bare timestamp** as a key: two tabs or devices can collide on the exact same value. Guessable keys can also become interference vectors without proper scoping and rate limits.

### 4.2. Key Scope

Storing keys globally by `key` alone lets two tenants collide and interfere. A typical scope:

~~~text
(tenantId, authenticatedPrincipalId, operationId, idempotencyKey)
~~~

Here `operationId` can be a stable identifier like `CREATE_ORDER` for `POST /v1/orders`, **not a raw path string**. If multiple principals in the same tenant must be allowed to retry a delegated task, scope can be `(tenantId, operationId, key)`, paired with strict authentication/authorization checks on replay. Pick scope according to the **intent ownership model**, never applying one tuple blindly to every service.

**Never take `tenantId` or `principalId` from a client-supplied request body.** Derive them from verified credentials, and run authentication and permission checks on every replay too.

### 4.3. Request Fingerprint

To block "same key, changed payload", persist a **request fingerprint**:

~~~text
fingerprint = SHA-256(
    operationId
    + canonicalMethodAndPath
    + canonicalSemanticallyRelevantHeaders
    + canonicalValidatedRequestBody
)
~~~

This is a **conceptual formula**. Implementations must define unambiguous serialization, size limits, encoding, and fingerprint versioning. Avoid naive string concatenation without length prefixes or delimiters, which lets two different input tuples produce the same concatenated string.

Decisions to document explicitly:

- Are JSON key order and whitespace considered equivalent? If so, hash **canonical JSON / validated DTOs**, not raw bytes.
- If the API supports optional fields with defaults, decide whether `{"deliveryOption":"STANDARD"}` and `{}` carry identical semantics.
- Should outcome-affecting headers such as currency, locale, API version, or target resource enter the fingerprint?
- Does sensitive data need **keyed hashing/HMAC** inside fingerprints to prevent plain-text leakage?
- Could changing validation schemas or algorithms across deployments turn in-flight keys inside the retention window into false "payload mismatches"? Persist `fingerprintVersion` when needed.

**Never substitute fingerprints for client-supplied idempotency keys**: two legitimate identical purchases represent two distinct intents.

## 5. Ledger States and Two Processing Patterns

An **idempotency ledger** is a durable store recording that an intent was accepted and what outcome resulted. Choose the architecture based on the type of side effect.

~~~mermaid
stateDiagram-v2
    [*] --> PROCESSING: Key claimed successfully
    PROCESSING --> SUCCEEDED: Business effect committed
    PROCESSING --> FAILED_FINAL: Terminal business rejection
    PROCESSING --> NEEDS_RECONCILIATION: External outcome uncertain
    NEEDS_RECONCILIATION --> SUCCEEDED: Verified completed
    NEEDS_RECONCILIATION --> FAILED_FINAL: Verified not executed
    PROCESSING --> PROCESSING: Controlled retry/lease takeover
~~~

**These states are a logical model**; not every endpoint must persist all four states explicitly. Two common architectures:

**A. Side effects inside one database transaction.** Keep **key claim + Order insert + stored response** inside **a single transaction**. If the process crashes before commit, all three roll back. `PROCESSING` may exist only transiently inside the uncommitted transaction while concurrent requests block on locks/unique constraints. This model is clean and strong whenever all side effects reside in the same database.

**B. Side effects spanning external systems.** Charging a payment provider, sending email, or publishing to a broker **cannot participate in the API's database transaction**. Persist durable state, claim via leases/fencing, use provider idempotency or an outbox, and run **reconciliation** on unknown outcomes. Never mark `FAILED_FINAL` merely due to a network timeout after a provider might already have charged.

### 5.1. Ledger Invariants

| Invariant | Reason |
|---|---|
| At most **one record** per scope/key | Prevents two independent handlers from owning one intent |
| Immutable fingerprint within active window | Blocks reusing one key for altered payloads |
| Final outcome persisted durably | Retries after crashes return the original result |
| Ownership claim is **atomic** | Prevents concurrent race conditions |
| Never replay outcomes to unauthorized principals | Idempotency never bypasses authorization |
| When side-effect outcome is unknown, never re-run with a fresh key | Prevents duplicates during uncertainty windows |
| Retention and cleanup never erase promised guarantees | Late retries do not create unintended duplicates |

A `SUCCEEDED` record typically stores HTTP status, `Location`/resource ID, and response body (or durable reference to reconstruct it). If responses contain sensitive fields, encrypt them, restrict read access, and enforce retention; **never** store `Authorization` headers or full card details in the ledger.

## 6. Pattern A: Order-Creation POST in a Single Database Transaction

When order creation and the idempotency ledger share the same PostgreSQL database, use **unique constraints + transactions** rather than Redis locks or single-instance `synchronized` blocks. In-memory locks **fail across multiple pods/instances** and vanish on restarts.

### 6.1. Request-Tracking Schema

~~~sql
CREATE TABLE idempotency_requests (
    tenant_id       UUID        NOT NULL,
    principal_id    UUID        NOT NULL,
    operation_id    TEXT        NOT NULL,
    idem_key        TEXT        NOT NULL,
    request_hash    BYTEA       NOT NULL,
    state           TEXT        NOT NULL
                    CHECK (state IN ('PROCESSING', 'SUCCEEDED', 'FAILED_FINAL')),
    http_status     INTEGER,
    resource_uri    TEXT,
    response_json   JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, principal_id, operation_id, idem_key)
);
~~~

This is an **illustrative schema**. Production systems need appropriate key types, cleanup indexes, response size limits, encryption, and deletion policies. Compute `request_hash` from canonicalized payloads—**never store raw sensitive payloads just for comparison**.

### 6.2. Atomically Claiming Keys and Creating Resources

Transaction outline:

~~~sql
BEGIN;

-- Only one transaction can insert a record for this scope/key.
INSERT INTO idempotency_requests (
    tenant_id, principal_id, operation_id, idem_key,
    request_hash, state, expires_at
)
VALUES (
    :tenantId, :principalId, 'CREATE_ORDER', :key,
    :fingerprint, 'PROCESSING', :expiresAt
)
ON CONFLICT DO NOTHING;

-- Lock the scoped ledger row to branch on committed state.
SELECT request_hash, state, http_status, resource_uri, response_json
FROM idempotency_requests
WHERE tenant_id = :tenantId
  AND principal_id = :principalId
  AND operation_id = 'CREATE_ORDER'
  AND idem_key = :key
FOR UPDATE;

-- If already existed:
--   hash mismatch -> reject, DO NOT create order
--   SUCCEEDED / FAILED_FINAL -> return outcome per policy
-- If newly inserted by this transaction:
--   validate business rules, INSERT orders ...
--   UPDATE idempotency_requests SET state='SUCCEEDED',
--       http_status=201, resource_uri=:location,
--       response_json=:response WHERE ...;
COMMIT;
~~~

In PostgreSQL, two transactions racing on `INSERT ... ON CONFLICT` for the same primary key are **coordinated via the unique index**; the trailing transaction waits for the first to complete, then reads the committed ledger and replays rather than creating a second order. Configure reasonable lock/query timeouts and return an **in-progress** error per contract if unable to wait. Never hold the transaction open across payment provider or external HTTP calls.

**Key distinction:** in Pattern A, the initial `PROCESSING` state is written in the **same transaction** that creates the Order and outcome; if the process dies before `COMMIT`, both ledger row and Order roll back. There is no committed "stuck" `PROCESSING` row requiring takeover. If a service intentionally commits `PROCESSING` first and runs side effects in a separate transaction, that is **Pattern B**, requiring leases and reconciliation.

### 6.3. Business Unique Constraints Remain Essential

The ledger separates intents by key, yet **cannot** stop a client from creating two orders for the same cart using **two different keys**. If business rules mandate "at most one order per checkout session", add a **business uniqueness constraint** such as `(tenant_id, checkout_session_id)`.

Never reflexively add `UNIQUE(tenant_id, cart_id)` if one cart can legitimately be checked out multiple times. Derive invariants from **business rules**, not column names.

### 6.4. Which Error Outcomes Should Be Stored?

A clear policy might define:

- **Malformed syntax / unauthenticated requests:** return 400/401 before claiming the key; persist no outcome.
- **Claimed, then definitively rejected by business rules** (e.g., banned SKU at processing time): may persist `FAILED_FINAL` with status/body so retries with the same key yield the same result; document explicitly if adopted.
- **Deadlocks, DB outages, or transient pre-commit failures:** roll back transaction; allow retry with the same key.
- **Side effects committed, HTTP response lost:** ledger holds outcome; retries replay.
- **External outcome unknown:** never turn into `FAILED_FINAL` and re-run with a new key; route to reconciliation.

Whether to cache **every** 4xx/5xx has no universal answer. Every endpoint must define its **point of execution commitment**, which outcomes are remembered, and when clients may retry.

## 7. Pattern B: Payments or External-System Side Effects

An application's database and a third-party payment gateway cannot share one local ACID transaction. A standard pattern combines **operation resources + transactional outbox + provider idempotency + reconciliation**:

~~~mermaid
flowchart LR
    C["Client POST /payments + key K"] --> API["Payment API"]
    API --> DB[("DB: idempotency + payment intent + outbox")]
    DB --> W["Outbox worker"]
    W --> P["Payment provider with stable key"]
    P --> W
    W --> DB
    API --> C
    C --> STATUS["GET /payment-operations/{id}"]
    STATUS --> DB
~~~

### 7.1. Core Steps

1. **Initial POST:** authenticate/authorize, verify fingerprint; transaction inserts `PROCESSING` ledger row, payment intent, and outbox event, then commits. Return **202 Accepted** with operation `Location` because charge outcome is not yet known.
2. **Worker:** picks up outbox event (potentially multiple times), calls provider using **one fixed provider idempotency key** derived from the saved operation ID.
3. **Provider succeeds:** save provider transaction ID, payment status, and operation outcome; only then transition to `SUCCEEDED`.
4. **Provider times out or returns ambiguous response:** keep undetermined state, **query via provider transaction/reference** or verified webhooks. Never charge again using a new key.
5. **Client retry:** same key and fingerprint return the **same operation ID/current state**, never creating a second payment intent or charge.

Example initial response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/payment-operations/op-784
Content-Type: application/json
Cache-Control: no-store

{"id":"op-784","status":"PROCESSING","paymentId":null}
~~~

After authenticating, clients can poll `GET /v1/payment-operations/op-784`. `202` means only that the server **accepted the request for processing**, not that **payment succeeded**.

### 7.2. Leases, Fencing, and Duplicate Workers

Once a `PROCESSING` ledger record commits, a worker can crash. Another worker takes over via a **time-bounded lease**, owner ID, and **monotonically increasing fencing token** or conditional version check. Increment the token on takeover; any worker writing results must prove its token is still current.

However, **fencing protects only systems that actually validate the token**. It cannot recall a charge call already dispatched to a provider. Thus provider idempotency, outcome lookup, and unique business references remain essential.

### 7.3. Limits of "Exactly Once"

In distributed systems, requests, events, and callbacks can arrive **at least once**. You cannot guarantee absolutely that every external side effect runs once merely because an API maintains a key table. The practical goal is **one verifiable business effect**, achieved through ledgers, transactions, unique keys, provider idempotency, outboxes, and reconciliation.

In particular, if a provider **lacks idempotency and lookup by business reference**, establish policies stopping blind retries, adding manual reconciliation, and documenting guarantee limits. A provider's key TTL may also be **shorter** than your internal ledger's TTL; design around the shorter guarantee window.

## 8. Proper Client Retries

Well-behaved clients **preserve the exact same key** across retries, cap attempts, and distinguish transient errors from business rejections.

| Signal | Recommended Client Reaction |
|---|---|
| Timeout/connection drop, unknown if server committed | Retry with **same key and same payload**, or poll operation |
| `409 REQUEST_IN_PROGRESS` | Wait `Retry-After` if present, apply backoff + jitter, keep key |
| `202 Accepted` + operation URI | Poll operation via GET; do not send a new POST |
| `201` replay succeeded | Use created resource; stop retrying |
| `422 IDEMPOTENCY_KEY_REUSED` | Do not retry blindly; investigate why payload differed |
| `400` missing/malformed key | Fix request; never loop verbatim infinitely |
| `401/403` | Fix authentication/authorization; key grants no permissions |
| `429/503` | Bounded retry per `Retry-After` and policy, same key |
| `500` after side effects might have occurred | Treat outcome as **uncertain**; safe retry with same key or query status |

**Sample backoff:** 0.5 s → 1 s → 2 s → 4 s, adding jitter and a total time limit; numbers are illustrative. Never retry all 4xx codes. Once `202` is received, poll the operation resource instead of repeatedly POSTing.

When users click again after reloading a screen, distinguish **retrying an old intent** from a **genuinely new command**. Frontend/SDK state persistence and key retention must align; minting a new key on every tap prevents server-side deduplication from helping.

## 9. Java/Spring Boot: Ledger-Backed Order Service

This example uses **Java 17+, Spring Boot 3, Spring MVC, and PostgreSQL**. These classes are **illustrative architectural code**, not a standalone runnable app: add JDBC repositories, mappers, security config, exceptions, entities, and DB migrations. The core logic is **transaction + unique constraint + outcome stored prior to commit**.

### 9.1. DTOs and Controller

~~~java
record CreateOrderRequest(
    @NotBlank String cartId,
    @NotBlank String deliveryOption
) {}

record SavedOutcome(
    int status,
    String location,
    String jsonBody
) {}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderCreationService service;
    private final ActorFactory actors;

    OrderController(OrderCreationService service, ActorFactory actors) {
        this.service = service;
        this.actors = actors;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<String> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal Jwt jwt) {

        AuthenticatedActor actor = actors.fromVerifiedJwt(jwt);
        SavedOutcome result = service.create(actor, key, request);

        return ResponseEntity.status(result.status())
            .location(URI.create(result.location()))
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(result.jsonBody());
    }
}
~~~

Spring can automatically return `400` on missing required headers or validation errors once configured; standardize them using `ProblemDetail`. `ActorFactory` must accept only a `Jwt` already verified by Spring Security, validating issuer/audience/tenant claims and permissions per app design. Every replay must still traverse security filters.

### 9.2. Single-Transaction Service

~~~java
@Service
class OrderCreationService {
    private final IdempotencyRepository ledger;
    private final OrderRepository orders;
    private final OrderSecurity policy;
    private final FingerprintService fingerprints;
    private final OrderResponseSerializer serializer;

    // Constructor injection omitted.

    @Transactional
    public SavedOutcome create(
            AuthenticatedActor actor,
            String rawKey,
            CreateOrderRequest request) {

        policy.requireCanCreate(actor);
        String key = parseAndValidateStructuredKey(rawKey);
        Scope scope = new Scope(
            actor.tenantId(), actor.userId(), "CREATE_ORDER", key
        );
        byte[] hash = fingerprints.forCreateOrder(request);

        // INSERT ... ON CONFLICT DO NOTHING, inside current transaction.
        boolean newlyClaimed = ledger.tryClaim(scope, hash);

        // SELECT ... FOR UPDATE; in PostgreSQL, concurrent duplicate claims
        // are serialized by the unique index/transaction.
        LedgerRecord record = ledger.lock(scope);

        if (!newlyClaimed) {
            if (!MessageDigest.isEqual(hash, record.requestHash())) {
                throw new IdempotencyKeyReusedException(); // 422
            }
            if (record.state() != State.SUCCEEDED) {
                throw new RequestInProgressException(); // 409
            }
            policy.requireCanReadOutcome(actor, record.resourceId());
            return record.savedOutcome(); // Never creates Order again.
        }

        // Only the claim owner executes business logic.
        Order order = orders.createFromCart(actor, request);
        SavedOutcome outcome = new SavedOutcome(
            201,
            "/v1/orders/" + order.id(),
            serializer.toStoredJson(order)
        );

        // Persist outcome and Order in the SAME transaction.
        ledger.markSucceeded(scope, order.id(), outcome);
        return outcome; // Transaction commits before returning to controller.
    }
}
~~~

**`parseAndValidateStructuredKey`, `FingerprintService`, `IdempotencyRepository`, and business classes must be implemented.** The chosen header parser must enforce Structured Field String syntax, length, and entropy; the repository must use the SQL/unique constraint from Section 6. If a duplicate hits a lock timeout before reading the record, map it to `REQUEST_IN_PROGRESS` for client retry rather than creating a new order.

On the **first request**, `orders.createFromCart` validates stock, totals, cart ownership, and creates the Order. On **replay**, never re-validate cart state as if creating anew—the cart has already been checked out—verify only **permission to read the outcome**. Request fingerprinting must canonicalize identically across both calls.

**Important limitation:** `markSucceeded` must save the complete outcome before commit. If the controller serializes JSON after transaction commit while the ledger only stores a resource ID, replaying clients might observe a **changed representation** rather than the original response. That can be a valid alternative contract if explicitly documented; this example chooses to persist the original response body.

### 9.3. Problem Details Error Mapping

~~~java
@RestControllerAdvice
class IdempotencyProblemHandler {

    @ExceptionHandler(IdempotencyKeyReusedException.class)
    ResponseEntity<ProblemDetail> reused() {
        return problem(
            HttpStatus.UNPROCESSABLE_ENTITY,
            "IDEMPOTENCY_KEY_REUSED",
            "This key was already used for a different request."
        );
    }

    @ExceptionHandler(RequestInProgressException.class)
    ResponseEntity<ProblemDetail> inProgress() {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "A request with this key is currently in progress."
        );
        body.setProperty("code", "REQUEST_IN_PROGRESS");
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .header(HttpHeaders.RETRY_AFTER, "2")
            .cacheControl(CacheControl.noStore())
            .body(body);
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code, String detail) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        return ResponseEntity.status(status)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

Custom exceptions must align cleanly with transaction rollback rules. When modeling `FAILED_FINAL`, the service can replay stored terminal errors per policy; never require `SUCCEEDED` as the sole replayable state if your API intentionally caches terminal rejections.

## 10. OpenAPI: Publishing Keys, Replay, and Errors

Condensed excerpt for the order-creation endpoint:

~~~yaml
openapi: 3.1.0
info:
  title: Order Creation API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order with an idempotency key
      description: >
        Same key, same payload, same scope within 24 hours will not
        create a second order. Replaying a succeeded result returns the
        stored status, Location, and body. Different keys represent new intents.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: >
            Structured Field String, random token for one intent.
            Keep key unchanged on retry and never reuse with different payloads.
          schema:
            type: string
          example: '"b3d4c0ec-4021-48e1-893f-20bd53acdd52"'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [cartId, deliveryOption]
              properties:
                cartId:
                  type: string
                deliveryOption:
                  type: string
                  enum: [STANDARD, EXPRESS]
      responses:
        "201":
          description: >
            Order created or matching prior creation result replayed.
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400":
          description: Missing key or malformed request
        "401":
          description: Missing or invalid authentication
        "403":
          description: Forbidden from creating or viewing result
        "409":
          description: Same key currently in progress; safe to retry later
          headers:
            Retry-After:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "422":
          description: Same key with different request fingerprint
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, status, totalAmount]
      properties:
        id:
          type: string
        status:
          type: string
        totalAmount:
          type: string
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
~~~

OpenAPI **does not enforce deduplication on its own**. Document retention, key scope, replay semantics, fingerprint-mismatch errors, in-progress behavior, and post-expiration rules in operational/SDK docs and contract tests. For async payment endpoints returning `202`, define dedicated **operation URIs, status schemas, and error codes**—never copy `201` wording from a synchronous order-creation example.

## 11. Testing to Prove Zero Duplicate Creation

A unit test checking only that `Idempotency-Key` exists in headers **proves nothing** about deduplication. Test both HTTP outcomes **and** business state, ideally against real PostgreSQL or an environment with production-equivalent locking semantics.

### 11.1. Minimum Test Matrix

| Case | Scenario | Expectation |
|---|---|---|
| K01 | New key, valid payload | `201`, one Order, ledger `SUCCEEDED` |
| K02 | Resend same key/payload after K01 commits | Same Order/`Location`/outcome; Order count stays **1** |
| K03 | Same key, altered `cartId` or `deliveryOption` | `422`, no extra Order |
| K04 | Different key, identical payload to K01; business allows buying twice | Two independent intents; not falsely deduplicated |
| K05 | Two **concurrent** POSTs, same key/payload | One business effect; second replays or gets `409` in-progress |
| K06 | Two concurrent POSTs, same key, different payloads | One intent claimed; other rejected; never two effects |
| K07 | Crash/rollback before commit in Pattern A | No Order/final ledger from failed attempt; retry can execute |
| K08 | Commit succeeded, HTTP response lost | Retry returns stored outcome; never re-executes |
| K09 | Tenant B sends Tenant A's key | Cannot read/replay A's outcome; isolation holds |
| K10 | Same principal lacks permission during replay | Safe authz denial; no result leaked |
| K11 | Key expired | Matches contract; never claim dedupe past retention |
| K12 | Payment worker receives duplicate event | Same provider key; no extra charge |
| K13 | Provider times out after collecting payment | Reconcile and complete operation; never recharge with a new key |
| K14 | Same key, JSON only changes whitespace/field order | Matches or mismatches strictly per canonicalization rule |
| K15 | Same key, changed currency/API version affecting result | Fingerprint blocks executing under altered contract |

### 11.2. MockMvc Illustration: Replaying After Commit

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderIdempotencyContractTest {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @Test
    void replayKeepsOneOrderAndSameLocation() throws Exception {
        String key = "\"a4a294a1-197b-49cf-9ba9-5dc8bb05c926\"";
        String body =
            "{\"cartId\":\"cart-test-51\",\"deliveryOption\":\"STANDARD\"}";

        MvcResult first = mvc.perform(
                post("/v1/orders")
                    .with(jwt().jwt(j -> j
                        .subject("actor-1")
                        .claim("tenant_id", "tenant-test")
                    ))
                    .header("Idempotency-Key", key)
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isCreated())
            .andReturn();

        MvcResult replay = mvc.perform(
                post("/v1/orders")
                    .with(jwt().jwt(j -> j
                        .subject("actor-1")
                        .claim("tenant_id", "tenant-test")
                    ))
                    .header("Idempotency-Key", key)
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isCreated())
            .andReturn();

        assertEquals(
            first.getResponse().getHeader("Location"),
            replay.getResponse().getHeader("Location")
        );
        assertEquals(
            first.getResponse().getContentAsString(),
            replay.getResponse().getContentAsString()
        );
        assertEquals(1, orders.countForCheckout("cart-test-51"));
    }
}
~~~

This is an **illustrative skeleton**: add imports, valid cart fixtures, repository count queries, and real authorization setup. `spring-security-test`'s `jwt()` mocks a principal without verifying real tokens; write separate integration tests for invalid signatures, issuers, audiences, expired tokens, and missing tenant claims.

### 11.3. Only Concurrency Tests Catch Races

Launch two parallel requests via `ExecutorService` and `CountDownLatch`, starting both together with **one key**. Run against a real DB and assert **exactly one order/payment record**. One request may receive `201` replay or `409` on lock timeout depending on implementation; assert against the **contract** rather than forcing both to return 201.

Also test: process crash after claim yet **before commit** (Pattern A), worker crash after writing `PROCESSING` (Pattern B), duplicate provider callbacks, and TTL cleanup. For external providers, use a controllable sandbox/fake that "charges and drops response" to verify **reconciliation instead of a second charge**.

## 12. Applied Exercise: Checkout and Payment

**Prompt:** a retail system exposes two endpoints:

~~~text
POST /v1/orders   -> creates order from cart
POST /v1/payments -> collects funds via external partner
~~~

Clients may disconnect after server commit. A tenant has multiple staff members, and a cart can be checked out multiple times if a user genuinely initiates a new transaction. The payment provider supports keys with **shorter** retention than the internal ledger.

Answer:

1. How should keys and fingerprints be designed for both endpoints so two valid purchases are never falsely deduplicated?
2. If two order POSTs arrive concurrently with the same key, what mechanism is needed beyond `synchronized`?
3. If a charge times out while the provider may already have collected funds, should the server mint a new key and recharge?
4. When replaying the same key with a different `deliveryOption`, what should happen?
5. If a staff member's permissions are revoked after creating an order, can retrying the old key view the result?

**Suggested answers:** each **intent** gets its own key; fingerprints bind operation and canonicalized request. Order creation uses a single transaction with the ledger and unique constraints—never JVM locks. Payments use operation IDs, stable provider keys, outboxes, and reconciliation—**never recharging with a fresh key when outcomes are uncertain**. Same key with altered payload returns 422 per this contract. Replays still enforce authentication/authorization; if the staff member lost read access to the Order, never return sensitive bodies solely because the key matches. When the provider key expires, look up by business reference or halt for reconciliation rather than trusting internal TTL alone.

## 13. Anti-Patterns and Review Checklist

| Anti-Pattern | Consequence | Replace With |
|---|---|---|
| Server hashes payload to form key | Two valid identical purchases collide | Client-supplied key per **intent** |
| Generating new key on each retry | Retries turn into new transactions | Preserve key across drops/timeouts |
| Writing key to Redis/memory, then separate non-atomic DB write | Mid-crash causes divergence | Shared DB transaction or outbox/workflow |
| `SELECT key` then `INSERT` with no unique constraint | Two concurrent calls both see "absent" | Unique index + atomic claim |
| Leaving `PROCESSING` forever with no recovery | Requests hang after crashes | Leases/fencing/reconciliation for long workflows |
| Storing status without resource/outcome | Replay cannot identify created entity | Durable outcome/operation ID |
| Retrying provider charge with new key after timeout | Double-charging | Preserve provider key; query outcome |
| Caching transient 500s as terminal failures | Blocks recovery even with no side effects | Explicit error policy; reconcile unknowns |
| Executing same key with different payload | Destroys key semantics | Fingerprint and reject mismatches |
| Returning outcomes to anyone holding the key without auth | Unauthorized data disclosure | Identity-based scoping and replay authz checks |
| Purging ledger at 24h while advertising "exactly once" | Late retries create duplicates | Document TTL plus business uniqueness/reconciliation |

**Implementation checklist:**

- [ ] Side-effecting POST endpoints needing deduplication are clearly identified.
- [ ] `Idempotency-Key` rules (syntax, length, entropy, scope, TTL) are published and followed by SDKs.
- [ ] Clients create a key for **one intent** and keep it on retry; new intents use fresh keys.
- [ ] Fingerprints canonicalize requests and include all outcome-affecting fields and versions.
- [ ] Unique constraints, atomic claims, and durable outcomes exist; never rely on single-process locks.
- [ ] Within the same DB, claim + business write + terminal outcome share **one transaction**.
- [ ] External systems use **provider idempotency, outboxes, leases/fencing, and reconciliation** where needed.
- [ ] Defined 201/202 replays, 409 in-progress, 422 key mismatches, 400 missing keys, and auth errors.
- [ ] Replays still authenticate and authorize; ledgers avoid unnecessary credentials/PII.
- [ ] Cleanup/TTL never breaks business guarantees; metrics track duplicates, replays, in-progress, and conflicts.
- [ ] Tests cover post-commit retries, crashes, parallel races, altered payloads, cross-tenant attempts, and provider timeouts.

### Reference Sources

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): POST, PUT, idempotent methods, 201/202/409, and HTTP preconditions.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error bodies using `application/problem+json`.
- [RFC 8941 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc8941): Structured Field String syntax for the chosen header contract.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0): documenting headers, requests, responses, and errors.

**Key takeaway:** `Idempotency-Key` is not magic turning POST into "exactly once". It is an **intent identifier** effective only alongside fingerprints, scopes, unique constraints, transactions, and durable outcomes. External side effects require provider idempotency and reconciliation whenever outcomes are uncertain. Good design makes retrying **the same intent** safe while allowing **new intents** to execute independently.
