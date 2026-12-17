# Idempotency Keys for Write Operations and Server Contracts

An Orders application sends `POST /api/reservations` to reserve stock. The server writes the reservation to the database, but the network connection drops **before the response reaches the client**. The client only sees a `SocketTimeoutException` or an I/O error; if it resends the POST as a brand-new transaction, it may create **two** reservations for the same order. If it never retries at all, the order may be abandoned even though the operation succeeded. This is the problem that an **idempotency key** together with a **client–server contract** solves.

Within the **Safe Retries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, this lesson spans from URIs, headers, and HTTP methods to deduplication state storage, concurrency handling, timeouts, retries, connection management, observability, and testing network failures. The focus is not merely adding an `Idempotency-Key` header to a request, but designing **a single logical operation** referenced by multiple HTTP attempts without multiplying side effects.

> **Guiding Principle:** The client generates one key for **one write intent**, keeping the same key when retrying that intent; the server must record and enforce the key using atomic, durable mechanisms within the published scope and retention period. **A header alone does not make a POST idempotent if the server does not enforce this contract.**

**Standards context:** as of December 2026, the IETF has Internet-Draft `draft-ietf-httpapi-idempotency-key-header-09`, published **21/11/2026**, which is **not yet an official RFC**. The draft proposes the `Idempotency-Key` header along with errors such as 400, 409, and 422; individual API providers may have different rules regarding key syntax, retention period, returned statuses, and retryable errors. This lesson uses the draft for guidance, while real implementations must adhere to the **specific API contract**. [IETF draft source](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09).

## 1. Lost response scenario after server commit

Suppose Orders reserves 2 units for `order-682`:

~~~http
POST /api/reservations HTTP/1.1
Host: inventory.example
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"

{"orderId":"order-682","sku":"SKU-42","quantity":2}
~~~

The server creates reservation `res-9001` and prepares to return:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-9001

{"reservationId":"res-9001","orderId":"order-682","status":"HELD"}
~~~

However, once the server has committed, the response is lost due to a TCP reset, proxy restart, client timeout, or caller cancellation. From the client side, the only observation might be:

~~~text
java.net.SocketTimeoutException: Read timed out
~~~

You cannot infer:

- "The server did not receive the request" — the server may have processed and committed it.
- "The server definitely processed it" — the failure may have happened before the server received the full body.
- "Retrying is safe because the error occurred on the client" — side-effecting operations can still be duplicated.

This is an **ambiguous outcome**: the server may have succeeded while the client has no proof of completion. An idempotency key allows the client to **resend the same intent** so the server can process or recover the outcome without creating a second transaction.

### 1.1. Diagram of lost response and correct retry

~~~mermaid
sequenceDiagram
    participant O as Orders client
    participant N as Network / proxy
    participant I as Inventory API
    participant D as Idempotency ledger + DB
    O->>N: POST reservations, key K, payload P
    N->>I: POST reservations, key K, payload P
    I->>D: Register K / create reservation res-9001
    D-->>I: COMMITTED, outcome saved
    I--xN: 201 Created (response lost)
    N--xO: Timeout / reset
    Note over O: Does not know whether server committed
    O->>N: Retry POST, same K and P
    N->>I: Same K and P
    I->>D: Lookup K, compare fingerprint and state
    D-->>I: COMPLETED, res-9001
    I-->>O: Return old outcome / equivalent result
~~~

A correct system has only **one reservation** despite two HTTP attempts; depending on the contract, the second response may return the same status/body/`Location` as the first or an equivalent response describing the same resource. **Byte-exact replay** is not a universal default across all providers.

### 1.2. Idempotency is not "exactly-once delivery"

The network can still deliver a request twice, the client can still time out, and the server can still receive duplicates. Idempotency aims to keep the **business effect** equivalent to one execution; it does not promise:

- That an HTTP request is sent strictly once.
- That a server function executes strictly once across all crash paths.
- That every out-of-database side effect (email, message, payment provider) automatically occurs only once.
- That the client always receives a response on time.
- That two distinct logical operations that happen to have the same payload are merged into one.

A more accurate term is **deduplicating/replaying requests under a defined contract**, typically combining unique constraints, transactions, outboxes, and state reconciliation mechanisms.

## 2. HTTP idempotency vs. "POST with Idempotency-Key"

Under HTTP semantics in RFC 9110, a method is *idempotent* when the **intended effect** on the server of multiple identical requests is equivalent to a single request. `GET`, `HEAD`, `OPTIONS`, `PUT`, and `DELETE` are defined as semantically idempotent; `POST` and `PATCH` are not by default.

| Method / operation | Idempotent per HTTP? | Is a key needed for writes? |
| --- | --- | --- |
| `GET /api/stocks/SKU-42` | Yes, per GET semantics | Usually no, if truly read-only |
| `PUT /api/orders/682/status` set to `APPROVED` | PUT has idempotent semantics | May still use a key per contract if there are side effects outside main state |
| `DELETE /api/reservations/res-9001` | DELETE has idempotent semantics | May need a key or business dedup if sending notifications/payments |
| `POST /api/reservations` create new resource | Not by default | **Recommended** if safe retries are needed |
| `POST /api/payments` collect payment | Not by default | **Critical**: follow the payment provider's key/contract |
| `PATCH /api/stocks/SKU-42` increment by 2 | Not by default | Needs protection against adding quantity twice |
| `PATCH` setting an absolute value | PATCH method is not idempotent by default | Can achieve idempotent semantics with an explicit contract |

**Do not equate safe with idempotent:** a GET can be repeated because it is defined as safe/idempotent, yet HTTP middleware may write logs/metrics during execution. Idempotency refers to the **effect requested by the client**, not a ban on all internal server mutations.

### 2.1. PUT does not solve every duplicate side effect

Example:

~~~http
PUT /api/orders/order-682/status HTTP/1.1
Content-Type: application/json

{"status":"CONFIRMED"}
~~~

Two PUT calls may both result in `status=CONFIRMED`, matching the idempotent semantics of the resource state. However, if on every execution the server also sends a confirmation email or triggers a new charge, those side effects are **not** automatically eliminated just because the method is PUT. You need an outbox/dedup or a separate contract for side effects.

### 2.2. A key does not replace a business unique identifier

| Identifier | Example | Meaning |
| --- | --- | --- |
| `orderId` | `order-682` | Business entity/intent |
| `reservationId` | `res-9001` | Server-created resource |
| `Idempotency-Key` | Random UUID | Groups attempts of **the same** logical operation |
| `X-Correlation-ID` | Trace/span ID | Tracks requests across logs/traces; does not guarantee dedup |
| HTTP attempt ID | `attempt-2` | Distinguishes individual network transmissions |

Do not use a correlation ID as an idempotency key just because both are UUID strings. One distributed trace may contain **multiple** distinct write operations, whereas the same logical operation may be retried across multiple traces or process restarts.

## 3. When is a key generated, where is it stored, and how is it reused?

**A new key for a new logical operation; the same key for every resend of that logical operation.**

Workflow example:

~~~text
User confirms order-682
   |
Application generates operationId / UUID key K
   |
Persist operationId, key K, immutable payload, status PENDING
   |
HTTP attempt 1: POST /reservations, key K
   |
Read timeout after server may have committed
   |
Orders process restarts
   |
Read PENDING record with same key K, old payload
   |
HTTP attempt 2: POST /reservations, key K
   |
Receive res-9001, save COMPLETED, and finish workflow
~~~

If the client only holds the key in a method's local variable, after a restart it cannot know which key to reuse. For critical write operations, **persist the intent/key before sending** in an outbox/workflow state or the system's own operation table. For browser/mobile clients, consider preserving the operation ID across reloads/reconnects and avoiding generating a new key on every tap of the "Pay" button.

### 3.1. Choosing collision-resistant keys that do not leak sensitive data

Java example:

~~~java
import java.util.UUID;

String idempotencyKey = UUID.randomUUID().toString();
// Example: 45d7df4b-6f94-46b4-a659-9518d9e98e6a
~~~

UUID v4 is a common choice for opaque keys with low collision probability. Systems may use structured identifiers but must guarantee uniqueness within the **scope required by the server**. Do not embed sensitive data such as card numbers, phone numbers, emails, or tokens in the key. A key is not an authentication secret, yet it should still not be arbitrarily logged alongside personal payload data.

**The key must not change on retry**:

~~~java
// WRONG: Each HTTP attempt generates a new key; server treats each as a new transaction.
for (int attempt = 1; attempt <= 3; attempt++) {
    sendReservation(UUID.randomUUID().toString(), request);
}

// RIGHT regarding key lifecycle: generate before the retry loop, keep unchanged.
String key = UUID.randomUUID().toString();
for (int attempt = 1; attempt <= 3; attempt++) {
    sendReservation(key, request);
}
~~~

This is identity pseudocode, **not** a complete retry policy: production also needs error filtering, deadlines, backoff, attempt caps, body replayability checks, and transaction state tracking. The `sendReservation` method is application-defined.

### 3.2. Do not reuse a key for a new intent

Two requests with the same payload that represent **two valid transactions** must have two different keys:

~~~text
Operation A: order-682 reserves 2 SKU-42 -> key K1
Operation B: order-683 reserves 2 SKU-42 -> key K2
Retry of A                            -> key K1 (unchanged)
Changing quantity of A from 2 to 3    -> requires explicit contract:
                                         new intent/new key or 422,
                                         must not silently reuse K1.
~~~

A common bug is deriving the key from a payload hash. When two customers buy the exact same item, the hashes match and cause the server to **erroneously merge two valid orders**. Payload hashes should serve as a **mismatch-checking fingerprint**, not a replacement for the intent identifier key.

## 4. Client–server contract: within what scope is a key interpreted?

An API doc that merely says "send `Idempotency-Key`" is **insufficient**. Client and server need contract documentation specifying:

| Contract element | Questions to answer | Example |
| --- | --- | --- |
| Applicable APIs | Which endpoints/methods require a key? | `POST /api/reservations` |
| Header format | Structured Field `Idempotency-Key` or provider-specific? | UUID string, length limit |
| Uniqueness scope | Is the key unique service-wide, per tenant, account, route, or operation type? | `(tenantId, operationType, key)` |
| Payload match | Does the server compare raw body bytes or normalized business fields? | Hash of canonical request |
| Key retention | How long is it kept? After expiration, can it be treated as a new key? | 24 hours is only an example |
| Result replay | Returns exact status/body/headers or equivalent result? | 201/`res-9001` |
| In-flight collision | What happens if a second request arrives while the first is running? | 409 + backoff guidance |
| Mismatch | How is same key with different payload handled? | 422 or provider-specific error |
| First failure | Cache 4xx? 5xx? Retryable transient errors? | Defined by commit state |
| Timeouts/network loss | When unsure whether server committed, how does client query? | Retry same key / GET status |
| Auth & tenancy | Which caller is authorized to view the result? | Check auth before replay |
| Downstream side effects | How to avoid emitting events/charges twice? | Outbox + downstream key |
| Observability | How are operation/key hashes logged? | Correlation ID, hashed/truncated key |

**The contract must clearly specify what the client should do for each response type.** For instance, 409 "still processing" is not the same as 409 "permanent business conflict"; if both use status 409, an `error code` or Problem Details `type` is required to distinguish them.

### 4.1. IETF draft -09 and provider-specific syntax

IETF `draft-ietf-httpapi-idempotency-key-header-09` defines the header value as an **HTTP Structured Field of type String**, so protocol examples in the draft use **double quotes**:

~~~http
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"
~~~

In many commercial APIs, the header of the same name or `idempotency-key` is documented by the provider as an **unquoted** UUID. Do not arbitrarily add/remove quotes or re-encode the key when calling an existing provider: **the actual endpoint contract dictates the syntax**. HTTP header names are case-insensitive, while the opaque key value must be preserved exactly according to the server's comparison rules.

Because the draft is still undergoing standardization (as of December 2026), its behaviors must not be described as universally mandatory for all HTTP APIs. [IETF draft source 21/11/2026](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09).

## 5. Typical server outcomes

When the server enforces dedup by key and fingerprint, the client may encounter these situations:

| Situation | Idempotency state | Response suggested by IETF draft | Client action |
| --- | --- | --- | --- |
| Key does not exist yet | New | Process normally, 201/200/202 per API | Store operation result |
| Key + payload match, previously completed | `COMPLETED` | Replay equivalent result | Complete logically, do not create a new key |
| Key + payload match, prior request still running | `IN_PROGRESS` | **409 Conflict** | Wait with backoff or check status, then retry same key |
| Key already used with different payload | `MISMATCH` | **422 Unprocessable Content** | **Do not retry as-is**; fix logic/key bug |
| Endpoint requires key but missing | `MISSING_KEY` | **400 Bad Request** | Fix client, do not retry pointlessly |

In this table, "COMPLETED" is a state of the chosen implementation model, not a mandatory HTTP-defined enum. The IETF draft recommends 400/409/422 for the cases above, though providers may use different statuses and error codes. [IETF draft source `2.6–2.7`](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09).

### 5.1. Retrying with the same key after success

~~~http
POST /api/reservations HTTP/1.1
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"
Content-Type: application/json

{"orderId":"order-682","sku":"SKU-42","quantity":2}
~~~

The server already has record `(K, fingerprint(P)) -> res-9001`:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/res-9001
Content-Type: application/json

{"reservationId":"res-9001","orderId":"order-682","status":"HELD"}
~~~

If the server declares **replay response**, it can store and return the chosen original status/body/headers. If the server declares **same outcome**, it might return 200 with the same `reservationId`. Both can satisfy the goal of **not creating another reservation**, but must be clearly documented so the client knows how to decode and reconcile.

### 5.2. Same key with different content

~~~http
POST /api/reservations HTTP/1.1
Idempotency-Key: "45d7df4b-6f94-46b4-a659-9518d9e98e6a"
Content-Type: application/json

{"orderId":"order-682","sku":"SKU-42","quantity":3}
~~~

This differs from `quantity: 2` on the first call. A server with fingerprinting detects the mismatch and returns an error, for example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://inventory.example/problems/idempotency-mismatch",
  "title": "Idempotency key already belongs to a different operation",
  "status": 422
}
~~~

This is a **caller error where intent changed while reusing the old key**, not a transient network failure. Do not retry 422 in a backoff loop. If the business allows changing quantity after ordering, use a reservation-modification endpoint/new operation with a separate key and check the current state.

### 5.3. Duplicate request still processing

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 1

{
  "type": "https://inventory.example/problems/idempotency-in-progress",
  "title": "Request with this key is still processing",
  "status": 409
}
~~~

The `Retry-After` header in this example is a choice **of a specific API**, not a mandatory requirement of the IETF draft. The client must respect its deadline and avoid firing thousands of consecutive retries; if the server exposes `GET /operations/{id}`, prefer polling status instead of repeatedly resending POST.

## 6. The server must enforce idempotency with durable, atomic state

A key is only useful if the server can reliably answer three questions:

1. Has this key been received before within the **appropriate authenticated scope**?
2. If yes, does the new request's fingerprint **match the original logical operation**?
3. Was the previous operation **completed**, **in progress**, or **needing recovery**?

A conceptual state machine:

~~~mermaid
stateDiagram-v2
    [*] --> UNSEEN
    UNSEEN --> IN_PROGRESS: Atomically claim key
    IN_PROGRESS --> COMPLETED: Commit business effect + result
    IN_PROGRESS --> TERMINAL_FAILURE: Deterministic failure, policy caches outcome
    IN_PROGRESS --> RECOVERY_REQUIRED: Worker crash / lease expired
    RECOVERY_REQUIRED --> IN_PROGRESS: Recovery with fencing / reconcile
    RECOVERY_REQUIRED --> COMPLETED: Effect detected as already committed
    COMPLETED --> [*]: Retention expired per contract
    TERMINAL_FAILURE --> [*]: Retention expired per contract
~~~

`UNSEEN` and these labels are conceptual names, not an IETF enum. A different schema can be used, but **there must be a mechanism preventing races between two concurrent requests**.

### 6.1. Why is a simple check-then-insert wrong?

~~~java
// WRONG: two concurrent requests can both read "key does not exist".
if (!repository.existsByKey(key)) {
    createReservation();  // Side effect occurs before protecting the key.
    repository.saveKey(key);
}
~~~

Interleaving causes duplicates:

~~~text
Request A                         Request B
---------                         ---------
SELECT key K: not found
                                  SELECT key K: not found
INSERT reservation A
                                  INSERT reservation B
INSERT idempotency K
                                  INSERT idempotency K: unique violation
~~~

A unique violation at the **final step** does not make reservation B disappear if the reservation already committed independently. You must **atomically claim the key before the side effect**, and commit the business effect together with the idempotency outcome inside the same consistency boundary whenever possible.

### 6.2. Claiming the key via a unique constraint

A relational database design with a unique key:

~~~sql
-- PostgreSQL illustration; not a mandatory migration for every system.
CREATE TABLE api_idempotency (
    tenant_id           varchar(80)  NOT NULL,
    operation_type      varchar(80)  NOT NULL,
    idempotency_key     varchar(128) NOT NULL,
    request_fingerprint char(64)     NOT NULL,
    state               varchar(24)  NOT NULL,
    business_operation_id uuid       NOT NULL,
    resource_id         varchar(120),
    response_status     integer,
    response_body       jsonb,
    lease_version       bigint       NOT NULL DEFAULT 0,
    lease_until         timestamptz,
    created_at          timestamptz  NOT NULL,
    expires_at          timestamptz  NOT NULL,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);

CREATE INDEX api_idempotency_expires_idx
    ON api_idempotency (expires_at);

CREATE TABLE reservations (
    reservation_id       varchar(120) PRIMARY KEY,
    tenant_id            varchar(80) NOT NULL,
    business_operation_id uuid       NOT NULL,
    order_id             varchar(120) NOT NULL,
    sku                  varchar(120) NOT NULL,
    quantity             integer      NOT NULL,
    UNIQUE (tenant_id, business_operation_id)
);
~~~

Real-world keys must bound length, characters, and scope; `tenant_id` comes from the **authenticated principal**, never trusting a self-declared header from the caller. `business_operation_id` is the durable business identifier of the intent, aiding reconciliation even after the key cache expires.

The claim operation must use an atomic statement, such as:

~~~sql
INSERT INTO api_idempotency (
    tenant_id, operation_type, idempotency_key,
    request_fingerprint, state, business_operation_id,
    created_at, expires_at
) VALUES (
    :tenant, 'RESERVE_STOCK', :key,
    :fingerprint, 'IN_PROGRESS', :operationId,
    now(), now() + interval '24 hours'
)
ON CONFLICT DO NOTHING
RETURNING tenant_id, operation_type, idempotency_key;
~~~

If a row is returned from `RETURNING`, this request **successfully claimed the key**. Otherwise, read the existing record, compare the fingerprint, and decide whether to replay, return 409 in-progress, or return 422 mismatch. Do not treat `ON CONFLICT DO NOTHING` as proof that "the second request succeeded" and return 201 with an undetermined resource.

**24 hours is only an example value** to illustrate `expires_at`, not a standard duration for every API. TTL must be agreed in the contract and sized against actual latency/retry/recovery needs.

### 6.3. Claiming the key is not enough if the business effect commits separately

Suppose the server executes:

~~~text
Transaction A: INSERT idempotency(K, IN_PROGRESS) -> commit
Transaction B: INSERT reservation res-9001 -> commit
Crash before UPDATE idempotency(K, COMPLETED)
~~~

On restart, the ledger still shows `IN_PROGRESS`, yet the reservation **already exists**. If recovery deletes the ledger and re-invokes business logic without checking, it will create `res-9002`. Proper design requires:

- A stable `business_operation_id` with a unique constraint on the business table.
- Whenever possible, **writing the business effect and the idempotency outcome in the same database transaction**, so they commit together.
- If the claim must commit first so concurrent requests see `IN_PROGRESS`, subsequent processing must be **recoverable** and preserve the unique business operation ID.
- If side effects live in another database/service, use an outbox/workflow/reconciliation; do not expect a local transaction to guarantee atomicity across multiple systems.

A more resilient flow (conceptual):

~~~mermaid
sequenceDiagram
    participant C1 as First request K
    participant C2 as Concurrent request K
    participant S as ReservationService
    participant DB as DB with unique key
    C1->>S: POST K, fingerprint F
    S->>DB: Atomically claim(K,F) and commit fast
    DB-->>S: OWNED, state IN_PROGRESS
    C2->>S: POST K,F
    S->>DB: Lookup(K,F)
    DB-->>S: IN_PROGRESS
    S-->>C2: 409 in-progress
    S->>DB: Transaction: lock/validate owner, create reservation<br/>+ update COMPLETED
    DB-->>S: Commit together, res-9001
    S-->>C1: 201 Created res-9001
~~~

In this diagram, both steps inside the transaction must execute within the same consistency boundary; `lease_version`/fencing must protect against a worker presumed dead that is actually still running. If it crashes mid-transaction, the database rolls back both the business insert and the outcome update. If it crashes **after** commit but **before** sending the response, the retry reads `COMPLETED` and finds `res-9001`.

### 6.4. Do not hold database locks during network calls

Do not open a transaction and hold a row lock on the idempotency record while waiting 5–30 seconds for an HTTP call to a payment provider. This causes pool exhaustion, deadlocks, and high contention. For external side effects:

1. Durably claim the operation in the DB.
2. Write an outbox record inside the transaction containing the business state/intent.
3. A worker processes the outbox, passing the **same stable operation ID/idempotency key** downstream.
4. Persist the downstream result and finalize state in a controlled manner.
5. Recovery reads unfinished operation/outbox records and reconciles; it never invents a new intent.

An idempotency key at the **inbound API gateway** does not automatically guarantee that message brokers, email services, or payment providers receive only one event. Downstream boundaries must have corresponding dedup/idempotency.

## 7. Fingerprint: detecting same key with different payload

The server should not blindly rely on the key to return the old outcome if the caller accidentally altered the payload. It can store a **request fingerprint**:

~~~text
scope = authenticatedTenantId + operationType
fingerprint = SHA-256(canonicalRepresentationOfOperation)
dedup lookup key = (scope, Idempotency-Key)
~~~

The fingerprint should cover data that determines side effects:

- Corresponding HTTP operation/route, resource ID, or business command type.
- Significant body fields: `orderId`, `sku`, `quantity`, currency/amount, beneficiary, update conditions.
- Query/path parameters affecting the outcome.
- Semantically meaningful headers such as `If-Match` or version if used by the contract.
- Verified scope: authenticated tenant/account; do not hash self-declared headers from the caller.

Normally, **exclude** pure tracing values like `X-Correlation-ID` or rotated bearer tokens from the fingerprint, because they can legitimately change between valid attempts without changing the operation. However, the **caller's identity/tenant** must still be enforced in the scope and authorization checks.

### 7.1. Comparing raw bytes vs. canonical representation?

These two JSON bodies are semantically equivalent:

~~~json
{"orderId":"order-682","sku":"SKU-42","quantity":2}
~~~

~~~json
{
  "quantity": 2,
  "sku": "SKU-42",
  "orderId": "order-682"
}
~~~

Hashing the raw byte stream directly yields two different hashes due to key ordering and whitespace. If the server wants to treat both bodies as the same operation, it must apply published **canonicalization** rules: parse JSON, normalize field order, number/string types, unicode, null/defaults, and schema version consistently, then hash the result. If the server chooses raw byte comparison, the client must send the **exact same byte representation** on every attempt and be informed of this requirement.

| Comparison method | Pros | Risks |
| --- | --- | --- |
| Raw body bytes | Simple, clear, independent of serializer semantics | Semantically identical JSON with different whitespace may be flagged as mismatch |
| Canonical JSON / business fields | Matches the concept of same logical operation | Bug-prone with 2 vs. 2.0, null/defaults, array order, versions, and serializers |
| Hash only a few fields | Less stored data | Missing an important field -> returns outcome of a different operation |
| Hash tokens/traces/random headers | Fewer accidental byte collisions | Valid retries with rotated tokens/traces get blocked |

When payloads contain money, avoid nondeterministic floating-point values; specify amounts in minor units (e.g., cents) or normalized decimals. When payloads contain lists of items, determine whether order affects business semantics. If an API version changes the schema while old keys still exist, you need compatible fingerprint comparison logic or original data for replay.

### 7.2. What if fingerprinting is not used?

The IETF draft permits servers not to compute a fingerprint, though doing so leaves the server **unable to detect** reuse of an old key for a new payload. When designing critical write services like reservations/payments, fingerprinting is a useful safeguard; checking resource/`businessOperationId` also reduces the risk of accidental merging.

**Do not store sensitive raw request bodies indefinitely** just for duplicate comparison. If a hash satisfies the contract, store minimal fingerprint/metadata and redact/encrypt responses as needed. SHA-256 protects comparison integrity rather than turning predictable payloads into secrets; for low-entropy data, consider HMAC or restrict DB/log read permissions per security requirements.

## 8. In-flight requests and concurrency: 409 is not just a "generic error"

Two requests may arrive almost simultaneously with the same key and same payload:

~~~text
T0  Request A sends K
T1  Server claims K = IN_PROGRESS
T2  Request B sends K before A finishes
T3  Server determines B matches K and fingerprint
T4  Server returns 409 "operation still in progress" to B
T5  A commits and returns 201
T6  B retries K after backoff or GETs operation status
T7  Server returns outcome res-9001; does not write a second time
~~~

Here, 409 is usually a **temporary conflict because the same logical operation is still running**, not a signal that the client should generate a new key. Generating a new key to "bypass 409" can immediately create a duplicate.

### 8.1. Distinguishing idempotency 409 from business 409

~~~json
{
  "type": "https://inventory.example/problems/idempotency-in-progress",
  "title": "Operation is already processing",
  "status": 409
}
~~~

versus:

~~~json
{
  "type": "https://inventory.example/problems/out-of-stock",
  "title": "Insufficient inventory",
  "status": 409
}
~~~

Both responses are HTTP 409, yet only the first warrants a **backoff-and-check/retry with the same key** strategy. The second is a business error that cannot be fixed by immediate retries. Therefore, contracts should use Problem Details `type` or explicit business error codes instead of merely checking `status == 409`.

### 8.2. Choosing a strategy for in-flight duplicates

| Server strategy | When suitable | Pros/cons |
| --- | --- | --- |
| Return 409 immediately | Operation may be slow | Does not tie up extra server threads; client needs status query/backoff |
| Wait for prior result with bounded timeout | Operation typically finishes very quickly | Caller may get result right away, but consumes quota/threads/connections |
| Return 202 Accepted + operation status URL | Asynchronous/long-running tasks | Clear ownership, requires polling/webhook/reconciliation |
| Synchronize via long-held distributed lock | Rarely truly needed | Risk of bottlenecks and stale locks; requires leases/fencing |

Whichever approach is chosen must be **documented in the API contract**, including status, `Retry-After`/poll interval, maximum duration, and how to query the operation. Do not assume 409 is always retryable; avoid retry storms while an operation is still running.

## 9. Crash recovery: `IN_PROGRESS` state must not stay stuck forever

An idempotency record in `IN_PROGRESS` can be left behind when a worker/service dies. If the server keeps returning 409 forever, the client cannot make progress; if the server deletes the record immediately and re-runs, it may create a duplicate side effect.

### 9.1. Leases and fencing tokens

To grant a worker the right to process an unfinished operation, the server can use:

~~~text
state = IN_PROGRESS
lease_owner = worker-17
lease_until = 2026-12-11T12:01:00Z
lease_version = 7
business_operation_id = c67f... (unchanged)
~~~

When the lease expires:

1. A recovery worker checks the DB business effect via `business_operation_id`.
2. If the operation already committed, restore `COMPLETED` and return the prior outcome.
3. If not committed, claim processing ownership via **atomic compare-and-swap/transaction**, incrementing `lease_version`.
4. If the old worker wakes up later, it is **not allowed to commit** with fencing token `7` once ownership has advanced to `8`.
5. If downstream already had a side effect whose result wasn't recorded, reconcile by downstream operation ID/idempotency key rather than creating a new operation.

**Lease expiration does not prove the old work has stopped running.** Fencing or DB uniqueness is mandatory whenever two workers could process the same operation. Do not rely on a standalone Redis lock and assume network partitions cannot happen.

### 9.2. Completing business effect and ledger in the same transaction

Within a single database, writing the reservation and updating the ledger should commit together:

~~~sql
BEGIN;

-- Lock the exact claimed record, verify owner/lease_version.
SELECT state, lease_version, business_operation_id
FROM api_idempotency
WHERE tenant_id = :tenant
  AND operation_type = 'RESERVE_STOCK'
  AND idempotency_key = :key
FOR UPDATE;

-- Only a valid, unfinished owner may write business state.
INSERT INTO reservations (
    reservation_id, tenant_id, business_operation_id,
    order_id, sku, quantity
) VALUES (
    :reservationId, :tenant, :operationId,
    :orderId, :sku, :quantity
);

UPDATE api_idempotency
SET state = 'COMPLETED',
    resource_id = :reservationId,
    response_status = 201,
    response_body = :safeResponseJson
WHERE tenant_id = :tenant
  AND operation_type = 'RESERVE_STOCK'
  AND idempotency_key = :key;

COMMIT;
~~~

**This SQL illustrates an already-validated owner flow, not a copy-paste-safe runnable script.** Production code must verify `state`, `lease_version`, row count, fingerprint, tenant authorization, and business constraints inside the transaction; handle unique constraint violations by querying the existing operation rather than issuing a new reservation. On rollback, both the reservation and the completed state must roll back; never return 201 before commit.

### 9.3. When side effects live in other services

For example, the Inventory service writes a local reservation and calls a Payment provider. A single database transaction in Inventory **cannot span** whether Payment has charged:

~~~text
Inventory: create reservation -> COMMITTED
Payment: charge card -> COMMITTED
Inventory: crashes before saving payment result
Recovery: does not know whether Payment charged
~~~

The solution is a **stable downstream operation ID**, a corresponding idempotency key at Payment, and reconciliation/status queries—typically combining transactional outbox, inbox dedup, and workflows/Sagas. Never promise "exactly once across microservices" solely on the strength of Inventory's idempotency ledger.

## 10. TTL, retention, and what happens when a key expires

Idempotency keys must be stored long enough to cover the window where retries/reconciliation can occur. Yet retaining every raw response forever incurs storage costs and personal-data concerns. The contract must state the **validity period** and post-expiration behavior.

| Condition | Behavior to specify |
| --- | --- |
| Key within retention, operation completed | Replay/same outcome |
| Key within retention, operation in progress | 409/202/bounded wait |
| Key past retention, business operation still exists | Use business operation ID/unique constraint/status lookup to prevent duplicates |
| Key past retention and all dedup state purged | Request with old key **may be treated as new** if contract allows |
| Key expired while transaction still running | Do not delete blindly; retain/recover processing state |
| Privacy requires purging body | Purge/restrict response snapshot while keeping fingerprint or business ref sufficient for dedup if lawful |

### 10.1. TTL risk example

~~~text
Day 1, 10:00: POST payment, key K -> charge succeeds
Day 2, 10:01: ledger K hits TTL and is purged
Day 2, 10:02: a late retry resends K
If server no longer has business dedup -> charges a second time
~~~

Thus "server keeps keys for 24 hours" does not permit callers to retry indefinitely over multiple days. Clients must restrict retries within the published retention window; afterward, **reconcile by order/payment ID** or escalate to operators to resolve unknown outcomes. Critical operations often need business uniqueness longer than HTTP request cache TTLs.

### 10.2. TTL must not be chosen based solely on read timeout

If one attempt's read timeout is 2 seconds, while the workflow involves retries, deploy restarts, queue jobs, and 6-hour reconciliation, a 5-second TTL is far too short. Factors to consider:

- Network wait times, retries/backoff, and per-request overall deadlines.
- Lifetimes of messages/outbox records, retry jobs, and mobile offline queues.
- Server crashes, failovers, replication lag, and recovery times.
- How long callers may validly resend the same logical operation.
- Storage cost of keys/results and personal data retention policies.

Do not assume "24 hours is the HTTP standard": providers publish varying retention windows depending on endpoint, account, and version. **Always read the actual API contract.**

## 11. Java client: create intent once and send same key via RestClient

On the client side, the most common mistake is placing `UUID.randomUUID()` **inside each HTTP attempt** or mutating the body on retry. A safe gateway should accept an **immutable, durably persisted intent**, rather than generating keys inside `reserve(...)`.

### 11.1. DTOs and operation intent

~~~java
import java.util.Objects;
import java.util.UUID;

public record ReservationRequest(
        String orderId,
        String sku,
        int quantity) {
    public ReservationRequest {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(sku, "sku");
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}

public record ReservationResponse(
        String reservationId,
        String orderId,
        String status) {}

public record ReservationIntent(
        UUID operationId,
        String idempotencyKey,
        ReservationRequest request) {
    public ReservationIntent {
        Objects.requireNonNull(operationId, "operationId");
        Objects.requireNonNull(idempotencyKey, "idempotencyKey");
        Objects.requireNonNull(request, "request");
    }
}
~~~

When the user confirms:

~~~java
ReservationIntent intent = new ReservationIntent(
        UUID.randomUUID(),
        UUID.randomUUID().toString(),
        new ReservationRequest("order-682", "SKU-42", 2));

// In a real system, persist intent and state before sending HTTP.
operationRepository.savePending(intent);
~~~

`operationRepository` is an application-implemented repository. If the process crashes, a worker reads this intent from storage and resends the **exact same request and key**. `operationId` is the durable key for local workflow reconciliation and can also be sent downstream if the contract allows.

### 11.2. RestClient Gateway — passing the key from intent

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryReservationGateway {
    private final RestClient client;

    public InventoryReservationGateway(RestClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public ReservationResponse reserve(
            ReservationIntent intent, String accessToken) {
        Objects.requireNonNull(intent);
        Objects.requireNonNull(accessToken);

        // Example uses IETF draft Structured Field String.
        // For providers using raw keys, follow the provider contract instead of adding quotes.
        String headerValue = "\"" + intent.idempotencyKey() + "\"";

        ReservationResponse result = client.post()
                .uri("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + accessToken)
                .header("Idempotency-Key", headerValue)
                .body(intent.request())
                .retrieve()
                .body(ReservationResponse.class);

        if (result == null || result.reservationId() == null) {
            throw new IllegalStateException(
                    "Inventory returned no reservation result");
        }
        return result;
    }
}
~~~

This snippet assumes `RestClient` is pre-configured with a trusted base URL, request factory, TLS, connect/read timeouts, and proper observability; DTOs reside in an application package. It does **not** implement retries itself. Share the `RestClient` instance; pass `accessToken` per call rather than storing mutable user tokens in a singleton.

**Important:** many existing providers format the header without double quotes. For instance, `Idempotency-Key: 45d...` may be right for that provider's API, whereas IETF draft -09 uses a Structured Field String with `"..."`. If signing requests with HMAC, request signing must use the actual header/payload per the server's signing rules.

### 11.3. What happens on error branches?

With default `RestClient.retrieve()`:

| Situation | Typical result | Gateway/workflow action |
| --- | --- | --- |
| 201 + valid JSON | `ReservationResponse` | Mark operation completed |
| 201/200 replay | DTO for same logical resource | Mark completed, do not treat as a new transaction |
| 400 missing/invalid key | 4xx exception | Fix client, do not retry as-is |
| 422 mismatch | 4xx exception | Report key/body bug, do not swap key to bypass |
| 409 in-progress | 409 exception with error type | Backoff/status lookup, same key, while deadline remains |
| 409 business conflict | 409 exception with different error type | Do not retry unconditionally |
| 429/503 | HTTP status exception | Retry only per provider contract and budget |
| Connect/read timeout | `ResourceAccessException` or related I/O error | Outcome undetermined; **retain intent/key** |
| HTTP 200 invalid JSON | Converter/validation error | Do not conclude server did not commit; reconcile |

Exception classes may vary depending on Spring/request factory and configured status handlers. Do not use `catch (Exception e) { return new ReservationResponse("new-id", ...) }` to turn failures into successes. Do not log raw authorization headers or bodies containing personal data when classifying errors.

### 11.4. JDK HttpClient: preserving exact request bytes on resend

In a lower-level HTTP client, the client can proactively serialize the payload **once** to ensure all attempts send the exact same bytes:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(intent.request());
String headerValue = "\"" + intent.idempotencyKey() + "\"";

HttpRequest httpRequest = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/reservations"))
        .timeout(Duration.ofSeconds(2))
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .header("Authorization", "Bearer " + accessToken)
        .header("Idempotency-Key", headerValue)
        .POST(HttpRequest.BodyPublishers.ofString(json))
        .build();

HttpResponse<String> response = httpClient.send(
        httpRequest, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() == 201 || response.statusCode() == 200) {
    ReservationResponse result = mapper.readValue(
            response.body(), ReservationResponse.class);
    // Validate result and persist completed operation.
} else {
    // Classify by status + provider error body, do not retry blindly.
}
~~~

`httpClient`, `intent`, and `accessToken` are existing variables; the example runs on a blocking worker thread. `BodyPublishers.ofString(json)` can replay data from an immutable string, making it far more suitable for retries than a one-shot `InputStream`. With streaming `POST` bodies or mutable files, you must guarantee a **repeatable body**; the same key with different bytes may be rejected with 422 by the server.

**Do not treat `HttpRequest.timeout(...)` as the workflow-wide deadline**: it applies per exchange/attempt per JDK semantics, while business queues, backoff, multiple attempts, and reconciliation states sit outside it.

## 12. Retry policy: a key is a necessary condition, not a license for infinite retries

Before retrying a write operation, you must answer:

1. Does the server **guarantee dedup** by key for this endpoint/method?
2. Do the key and payload remain **unchanged** across attempts/restarts?
3. Is the key still **within the server's retention window**?
4. Is the error genuinely transient per contract, or a 400/401/422/business conflict?
5. Is there enough **remaining deadline** for another attempt/backoff?
6. Does the endpoint provide a **query by operation ID** to verify status without resending POST?
7. Are retries in SDK, reverse proxy, service mesh, load balancer, and application all enabled simultaneously?

### 12.1. Recommended retry classification table

| Situation | Immediately retry POST with same key? | Reason |
| --- | --- | --- |
| No response due to TCP reset/read timeout | **Possibly**, after checking contract and deadline; prefer status query if supported | Outcome unknown; key enables dedup |
| 409 `idempotency-in-progress` | Possibly **after backoff/poll** | Prior operation is still running |
| 409 `out-of-stock` | **No** | Business error not fixed by retrying |
| 422 `idempotency-mismatch` | **No** | Key already bound to a different payload |
| 400 missing key | **No** until request is fixed | Contract error |
| 401/403 | Do not retry same request; handle auth/permissions | Invalid token/permissions |
| 429 | Possibly per `Retry-After`/provider error policy | Rate limiting; needs backoff and quota |
| 503 | Possibly per provider policy | Server temporarily overloaded; do not flood |
| 500 | **No universal rule** | Some APIs cache/replay server errors too; needs contract and reconciliation |
| 201/200 success | **No** | Logical operation already completed |
| 202 processing | Use status endpoint or poll per contract | Do not treat as failure to continuously resend POST |

### 12.2. Retry-After and jittered backoff

A typical policy for GET or server-protected idempotent POST:

~~~text
maxTotalAttempts = 3             // 1 initial + up to 2 retries
initialBackoff = 150 ms
maxBackoff = 1 s
jitter = +/- 50% (or full jitter)
operationDeadline = 4 s
perAttemptTimeout = min(2 s, remaining time)
retryable = 429/503 or contract-permitted I/O errors
~~~

If the server returns `Retry-After: 5` while only 2 seconds remain on the deadline, **do not** wait 5 seconds and attempt to send past the deadline. Terminate in a pending/unknown state and schedule reconciliation if the workflow supports it.

For providers using HTTP 409/422 for concurrent duplicates, retry only if the **error code/header** explicitly indicates a temporary conflict. [Adyen API idempotency](https://docs.adyen.com/development-resources/api-idempotency/) documents both `409`/`422` for in-progress duplicate requests along with a `transient-error: true` header on eligible errors. This shows you cannot write a blanket `status == 422 => always permanent` filter for **all providers**; IETF draft 422 mismatch rules and vendor error codes can differ.

### 12.3. Deadline encompassing all attempts

~~~mermaid
flowchart TD
    A["Persisted PENDING intent with key K"] --> B{"Deadline / retention remains?"}
    B -->|No| Z["Stop retrying; reconcile by operation ID"]
    B -->|Yes| C["HTTP attempt with key K and body P"]
    C --> D{"Outcome"}
    D -->|Success/replay| E["Save COMPLETED"]
    D -->|MISMATCH/terminal 4xx| F["Stop, report clear error"]
    D -->|In-progress / transient| G{"Retry policy permits?"}
    D -->|Timeout / lost response| H["UNKNOWN; reconcile or retry same K"]
    H --> G
    G -->|Yes| I["Backoff + jitter, honor Retry-After"]
    G -->|No| Z
    I --> B
~~~

**Separate the final status of an HTTP attempt from the final status of the business operation.** A failed attempt does not prove the operation failed. When uncertain, persist `UNKNOWN/PENDING_RECONCILIATION` rather than reporting a rollback.

### 12.4. Do not let multiple layers retry independently

For example, if the application retries up to 3 attempts, the service mesh retries each attempt 2 more times, and the SDK also retries 2 more times, total HTTP exchanges can escalate rapidly:

~~~text
App attempts:              3
SDK attempts per app:      2
Mesh attempts per SDK:     2
Max network transmissions: 3 * 2 * 2 = 12
~~~

This is a general multiplicative model, not a claim that every library always retries this way. Inspect the **effective retry policy** of JDK client, OkHttp, Spring Retry, Resilience4j, OpenFeign, LoadBalancer, sidecar/proxy, and API gateway. For side-effecting POSTs, it is best to have **a single owner of the deadline/attempt budget**; other layers should only auto-retry when authorized and with the exact same key/payload.

## 13. Idempotency keys do not automatically traverse every infrastructure tier

A request may travel through:

~~~mermaid
flowchart LR
    A["Mobile/browser"] --> B["API Gateway"]
    B --> C["Orders service"]
    C --> D["Inventory service"]
    D --> E["Payment service"]
    D --> F["Message broker / worker"]
~~~

At each boundary, determine who generates and who understands the key:

| Boundary | Operation | What to note |
| --- | --- | --- |
| Browser → Orders | `POST /orders` | Order-creation key generated/recovered by client per intent |
| Orders → Inventory | `POST /reservations` | **Separate key per reservation operation**; do not reuse one key across all side effects |
| Orders → Payment | `POST /charges` | Use key per payment provider's contract; do not assume same scope as Inventory |
| Orders → Message broker | Publish `OrderConfirmed` | Durable outbox event ID; consumer must deduplicate |
| Retry job → provider | Resend pending operation | Read key/payload from storage; do not regenerate arbitrarily |

**Do not use a single global key for an entire multi-step workflow** when each provider only understands keys within its own endpoint/account scope. One logical order may comprise three distinct logical write operations, each needing its own key linked by `orderId`/`operationId`.

### 13.1. Proxies and load balancers

Check:

- Does the API gateway **forward** `Idempotency-Key`? Does it alter casing or value syntax under header policies?
- Does the WAF impose limits on header length, characters, quotes, or HMAC signatures?
- Load balancer routing the same key to another instance: is the ledger **shared/strongly consistent**? A per-instance `ConcurrentHashMap` is insufficient.
- Is there active-active multi-region? Could replication lag/partitions allow two regions to both claim the key?
- 502/503 errors from the proxy differ from business errors from upstream; retries may hit another instance, yet must keep the same key.
- Are per-caller token/correlation headers preserved properly and not forwarded to untrusted hosts on redirects?

### 13.2. When the deduplication system fails

If the idempotency database/ledger cannot check the key, the server **must not silently skip dedup and perform the write like a normal request**. For tasks carrying duplicate risk, the safe behavior is to fail closed—e.g., `503 Service Unavailable` with a clear error code and retry/reconciliation guidance—rather than creating an unprotected charge or reservation.

Some providers have specific policies when the idempotency layer is unavailable. Read their documentation; **clients must never strip the header to "bypass the error"** if doing so can cause duplicate side effects. Correctness takes precedence over forcing an HTTP 200 at all costs.

## 14. Storing responses and errors: replay does not always mean returning 201

An API must decide **which outcomes are stored** after the first attempt:

| Initial outcome | Should store/replay? | Notes |
| --- | --- | --- |
| 201 Created + resource ID | Usually **yes** | Key points to the exact created resource |
| 200 business success | Usually **yes** | Returns result for same operation |
| 202 Accepted with operation ID | Can store state and allow status query | Final state may not have arrived yet |
| 400 validation without side effects | Depends on contract | No need to claim key if validated before claim; must document |
| 409 deterministic business conflict | Depends on contract | May be a terminal outcome or data could change later |
| 409 in-progress | Do not treat as completed outcome | Must re-read state after original operation finishes |
| 422 key mismatch | Must not alter initial outcome | Do not overwrite prior fingerprint/result |
| 500 before any side effect | Depends on contract | May allow retry, provided true state is known |
| 500 **after business commit** | Must retrieve committed operation/result | Do not re-run side effect |
| Network disconnect while sending body | Client-side outcome is UNKNOWN | Server must protect via key/business ID |

Some providers choose to **store the exact status/body of the first processing**, even HTTP 500, to return consistent replay results; others allow retrying certain temporary errors. Do not assume "same key always returns 201" or "500 is always retryable" for every API. If a provider replays a stored HTTP 500, the client may need to query operation status or reconcile instead of resending the same key forever.

### 14.1. Never return stored data to an unauthorized caller

When a new request with the same key hits the API, the server must still:

1. Authenticate the caller.
2. Determine the real tenant/account from the principal.
3. Verify the caller is authorized to access that specific resource/operation.
4. Look up the ledger within the right scope.
5. Return the cached outcome only after authorization checks, complying with personal-data policies.

An attacker must never be able to retrieve a `reservationId`, payment metadata, or prior body simply by guessing or colliding with an idempotency key. A key is **not an authentication token**.

## 15. Security, observability, and operability

Idempotency is **part of business correctness**, yet needs to be observed as an operational component independent of HTTP success statuses.

### 15.1. Recommended metrics

| Metric | Example labels with controlled cardinality | Purpose |
| --- | --- | --- |
| `idempotency.claimed` | operation type, service, result | Rate of new operations |
| `idempotency.replayed` | operation type, outcome class | How many retries were successfully deduplicated |
| `idempotency.in_progress_conflict` | route template, operation type | Monitor concurrent duplicates and rising 409s |
| `idempotency.payload_mismatch` | operation type | Detect improper key reuse and client bugs |
| `idempotency.recovery_required` | operation type, age bucket | Detect operations stuck after crashes |
| `idempotency.ledger_unavailable` | dependency, error class | Dedup store down; requires fail closed |
| `http.client.attempts` | method, route template, status group | Distinguish HTTP attempts from logical operations |
| `operation.deadline_exceeded` | dependency, logical outcome | Overall deadline exhausted while business status remains UNKNOWN |
| `downstream.idempotency_replay` | downstream dependency | Detect retries happening beyond the API gateway |

**Do not** put raw keys, `orderId`, SKU, user ID, email, bearer tokens, or full URLs with sensitive query strings into **metric labels**, as this causes cardinality explosions and data exposure.

### 15.2. Logging a logical operation vs. logging each attempt

Structured log example:

~~~json
{
  "event": "reservation_idempotency_replay",
  "operationType": "RESERVE_STOCK",
  "dependency": "inventory",
  "keyHashPrefix": "a21d7e82",
  "attempt": 2,
  "result": "COMPLETED",
  "httpStatus": 201,
  "elapsedMs": 142
}
~~~

`keyHashPrefix` is merely a compact identifier for bounded log correlation, **not** a uniqueness key for the DB or a basis for replay decisions. Use tracing/correlation IDs to link attempts; distinguish the stable `operationId` from trace/span IDs that may change. When logging more detail, enforce access control and retention policies.

### 15.3. Essential security controls

- **Authenticate before replay:** never let a client fetch another tenant's cached response even if the key matches.
- **Scope isolation:** database key records tie to tenant/account/operation type; do not trust client-supplied `X-Tenant-ID` unless verified by the gateway.
- **Prevent header abuse:** validate length, encoding, and character set per provider/draft; reject control characters, log injection, or multi-MB keys.
- **Ensure entropy:** opaque keys must be sufficiently collision-resistant; avoid simple global auto-increment integers that attackers can guess.
- **No PII in keys:** never concatenate card numbers, emails, or phone numbers directly.
- **Minimal data retention:** response snapshots may contain PII; encrypt, restrict access, and enforce appropriate TTLs.
- **Do not leak key existence across tenants:** mismatch/replay errors must obey authorization to prevent resource-probing side channels.
- **Rate limiting:** attackers could generate millions of distinct keys to bloat the ledger; apply auth, rate limits, storage quotas, and cleanup.
- **TLS and host allowlists:** headers/keys do not replace HTTPS, certificate validation, and redirect controls; never forward bearer tokens/keys to unknown hosts.

### 15.4. Stuck operation states require a dedicated handling process

Do not blindly purge all `IN_PROGRESS` records older than 5 minutes. Some operations legitimately take 10 minutes or are awaiting downstream responses. Design scheduled reconciliation:

~~~text
Select IN_PROGRESS records with expired leases
    |
Check business_operation_id in DB
    |
    +-- Already committed -> repair ledger to COMPLETED, return prior outcome
    |
    +-- Not committed -> acquire new ownership via fencing token
    |                    and reprocess the same logical operation
    |
    +-- Downstream unknown -> query/reconcile with provider
                              do not blindly charge/reserve again
~~~

For payments, logs/audits must record every recovery action; avoid turning incident support procedures into a shortcut that bypasses idempotency for a "quick fix."

## 16. Testing from client to server: must prove a single side effect

Mocking a client method or asserting a header was sent **does not prove the server prevents duplicates**. You must test over a real HTTP stack combined with a database/ledger and concurrency scenarios.

### 16.1. Client unit/integration test: same key across two HTTP attempts

Spring `MockRestServiceServer` example testing the RestClient layer (Spring Framework 6.1+, JUnit 5, `spring-test`):

~~~java
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class IdempotencyClientTest {
    @Test
    void sendsSameKeyForSameIntent() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient restClient = builder.build();

        ReservationIntent intent = new ReservationIntent(
                UUID.randomUUID(),
                "45d7df4b-6f94-46b4-a659-9518d9e98e6a",
                new ReservationRequest("order-682", "SKU-42", 2));

        String target = "https://inventory.example/api/reservations";
        String keyHeader = "\"" + intent.idempotencyKey() + "\"";
        String body =
                "{\"reservationId\":\"res-9001\","
                        + "\"orderId\":\"order-682\",\"status\":\"HELD\"}";

        // Two expectations: two HTTP attempts but the same key.
        for (int i = 0; i < 2; i++) {
            server.expect(requestTo(target))
                    .andExpect(method(HttpMethod.POST))
                    .andExpect(header("Idempotency-Key", keyHeader))
                    .andRespond(withSuccess(body, MediaType.APPLICATION_JSON));
        }

        InventoryReservationGateway gateway =
                new InventoryReservationGateway(restClient);
        ReservationResponse first =
                gateway.reserve(intent, "test-token");
        ReservationResponse second =
                gateway.reserve(intent, "test-token");

        assertEquals(first.reservationId(), second.reservationId());
        server.verify();
    }
}
~~~

In this example, `ReservationIntent`/`ReservationRequest`/`ReservationResponse` and the gateway are the types defined in section 11; Jackson converters/record support must be on the classpath. This test proves **the client sends the same key and decodes the response properly**. Because the mock server is pre-configured with two canned responses, it does **not** prove server-side dedup logic. An end-to-end test must use a real server or an in-memory/fake ledger with unique constraints/atomicity tied to the business DB.

### 16.2. Server test: two concurrent requests must not create two reservations

Integration test pattern:

~~~text
Server: Inventory running against a test DB with unique constraints
Concurrent callers: 50
Barrier: simultaneously send POST with key K and payload P
Expected:
    - Only ONE business_operation_id is processed
    - Only ONE reservation row exists for that operation
    - Remaining requests receive same outcome or "in-progress"
    - After completion, same K+P returns the same resource
    - No request creates res-9002 for the same business intent
~~~

Use `CountDownLatch`/`CyclicBarrier` and a real HTTP server, **not** direct Java method calls testing `synchronized`. When running multiple replicas, test through a load balancer across **multiple instances sharing the ledger**. A per-instance `ConcurrentHashMap` is insufficient for production.

### 16.3. Server contract matrix

| # | Input / fault | Valid server response per sample contract | What it proves |
| --- | --- | --- | --- |
| 1 | First POST K+P | 201 and res-9001 | Creates one resource |
| 2 | Repeat POST K+P after completion | 201 replay or same outcome | Still res-9001 |
| 3 | Concurrent POST K+P | 409 in-progress, 202, or bounded wait | No duplicate |
| 4 | POST K+P' with different quantity | 422 mismatch per draft (or vendor code) | Does not write second resource |
| 5 | Missing key on required endpoint | 400 | Does not execute side effect |
| 6 | Same key, different tenant | Operation belongs to different scope | Does not leak other tenant's resource |
| 7 | Same key, different operation type | Per scope contract | Does not replay across wrong API |
| 8 | First request fails validation | Status per contract | Does not create side effect or corrupt cache |
| 9 | 201 commits then TCP reset | Client sees UNKNOWN, retries K+P | Returns res-9001; only one row |
| 10 | 500 before business commit | Per first-failure policy | No duplicate, no "ghost success" |
| 11 | 500 after business commit | Recovery/replay reflects true state | Does not re-run side effect |
| 12 | Worker crashes while `IN_PROGRESS` | Recover lease/operation | Not permanently stuck in 409, no duplicate |
| 13 | Old worker wakes up past lease | Fencing rejects stale owner | Does not commit a second time |
| 14 | Key just past retention | Per expiry contract | Business constraint prevents duplicate charge/reserve if required |
| 15 | Ledger DB unavailable | Explicit error, fail closed | Does not bypass dedup |
| 16 | 100 distinct keys | 100 valid logical operations (if permitted) | Does not merge identical payloads due to fingerprint |
| 17 | Large headers/key abuse | 400/431 or appropriate limit | Does not cause OOM/log injection |
| 18 | Different JSON field order | Per canonicalization policy | Consistent fingerprint comparison |
| 19 | Retry after process restart | Key/payload read from durable intent | Does not generate a new key |
| 20 | Multi-region replication lag | Consistency/failover test | Does not let two regions simultaneously claim K |

Some tests require fault injection at precise points: *after commit but before writing response*, *after claim before business transaction*, *after downstream commit before saving result*. You cannot accurately simulate all of these with mocked interfaces alone.

### 16.4. Testing lost responses properly

"Server returns 503 before commit" is **different** from "server returned 201 but the packet was dropped." For the second case:

1. Place an interception point after database commit and idempotency ledger update to `COMPLETED`.
2. Sever the response/network before the client receives the full body.
3. Verify the client records `UNKNOWN`/pending reconciliation and **retains the key**.
4. Resend the exact key+payload or query operation status per contract.
5. Assert there is only **one** reservation and one business operation ID.
6. Verify response replay/consistent outcome and connection cleanup.

This is the single most important test to catch cases where "the idempotency header exists, yet the server executes twice."

### 16.5. Load testing and resource bounds

Measure logical operations, HTTP attempts, ledger writes/reads, unique-conflict rates, in-flight operations, pool leased/pending, retry backoff, and p95/p99 simultaneously. A system with accurate dedup that returns widespread 409s because workers are too slow or DB lock contention is high still suffers poor SLA.

Beyond correctness tests, verify:

- No database transaction is kept open while waiting on slow downstream HTTP calls.
- App and DB connection pools do not saturate due to excessive polling/retries.
- Retention cleanup does not lock tables too long or delete in-progress records.
- Per-tenant rate limits stop attackers from creating unbounded unique keys.
- Response snapshots/PII are protected and do not cause unbounded DB growth.

## 17. Example of a complete API contract and cross-provider differences

An agreement for `POST /api/reservations` can be documented for both client and server as follows. This is a **sample contract designed for this lesson**, not an actual provider's live API:

| Attribute | Sample RESERVE_STOCK contract |
| --- | --- |
| Endpoint | `POST /api/reservations` over HTTPS |
| Authentication | Bearer token; server derives `tenantId` from principal |
| Required header | `Idempotency-Key` as a Structured Field String per draft -09 |
| Key constraints | UUID v4 string, max length 128 bytes on sample backend |
| Scope | `(authenticated tenantId, "RESERVE_STOCK", key)` |
| Caller intent | One stock reservation for one business operation ID |
| Payload | `{orderId, sku, quantity}`; validated before processing |
| Fingerprint | SHA-256 of canonical business fields + schema version |
| Concurrency policy | Same key/payload while `IN_PROGRESS` returns 409 + error code |
| Duplicate after commit | Returns same `reservationId`, status 201, equivalent body |
| Mismatch | 422 + `idempotency-mismatch`, does not mutate original outcome |
| Missing key | 400 + `idempotency-key-required`, does not write reservation |
| Retention | 48 hours from claim, **hypothetical value only** |
| Past TTL | Do not auto-retry POST; caller reconciles via `businessOperationId` |
| Ledger 503 error | Fail closed; do not drop header and proceed with write |
| Status query | `GET /api/operations/{operationId}`, authenticated |
| Client retry | Max 3 attempts, exponential backoff + jitter, 4-second deadline |
| Guarantee model | At-most-once **business effect per deduplicated operation** within designed boundaries; does not promise exactly-once delivery |

### 17.1. Why is a status-query API needed?

When a user orders over a mobile network, a 4-second deadline may expire while the reservation is still running. If Orders only has `POST`, it might keep retrying/hitting 409 repeatedly. A read endpoint by operation ID allows:

~~~http
GET /api/operations/1ec0cc4f-4fde-4693-a102-603f90a4cb14 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "1ec0cc4f-4fde-4693-a102-603f90a4cb14",
  "state": "COMPLETED",
  "resourceId": "res-9001"
}
~~~

Access permissions must be scoped to the tenant and operation owner. `GET` is a status read and must never secretly create an extra reservation when the caller polls. If `IN_PROGRESS`, return that state and guidance on when to poll again. When the server does not yet know the outcome due to downstream failures, it may return `UNKNOWN/RECONCILING` rather than declaring definitive failure.

### 17.2. Server error format

So clients do not treat all `409`s identically, the server should return stable error codes and Problem Details:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "https://inventory.example/problems/idempotency-in-progress",
  "title": "Operation with this key is processing",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS",
  "operationId": "1ec0cc4f-4fde-4693-a102-603f90a4cb14"
}
~~~

`type` and `code` here are **illustrative values** defined by the server; HTTP `Retry-After` is also a server choice. Clients retry only per contract and remaining budget, never creating a new key to bypass the error.

### 17.3. Why can't you copy retry policies between Stripe and Adyen?

Providers publish different policies, demonstrating that "idempotency key" is a **shared concept whose enforcement contract varies**:

| Characteristic | Stripe API v1 (per official docs) | Stripe API v2 / Adyen (per respective docs) |
| --- | --- | --- |
| Success replay | Stripe v1 saves status code/body of the request once the endpoint begins executing | Stripe v2 emphasizes not repeating successful operations while allowing failed/incomplete work to finish and return updated responses |
| Initial HTTP 500 | Stripe v1 may replay **the same saved 500** | Do not infer v2/Adyen policy is identical to v1 |
| Retention | Stripe v1 states keys may be purged after at least 24 hours | Check per-provider retention |
| Payload comparison | Stripe v1 compares new params against first request; mismatch errors | IETF draft suggests fingerprint; Adyen has provider-contract rules |
| Concurrent duplicate | Stripe v1 does not save conflict results before the endpoint starts handling | Adyen can return HTTP 409 or 422 with error code 704 when a duplicate request is in flight |
| Retry decision | Per error response and version docs | Adyen provides `transient-error: true` header when retryable per policy |

Sources: [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests), [Stripe — Low-level errors](https://docs.stripe.com/error-low-level), [Adyen — API idempotency](https://docs.adyen.com/development-resources/api-idempotency/).

**Design takeaway:** If a client treats every 500 as transient and retries endlessly with the same key, Stripe v1 may keep returning a cached 500 per v1's contract. If a client treats every 422 as a permanent mismatch, it may mishandle an **Adyen concurrent duplicate** carrying `transient-error`. Therefore, inspect **status + provider error code/headers + operation state**, not just the integer status.

### 17.4. Is a key contract a security contract?

No. The server must still guarantee:

1. A key never allows bypassing authentication/authorization.
2. Never returning another user's cached response if a key is guessed or collides.
3. Result retention durations comply with personal-data rules.
4. Mismatch errors do not leak the original payload in error messages.
5. Retries do not forward bearer tokens to other hosts via redirects.

An idempotency key is a **retry identifier**, not a password, signature, or authorization token.

## 18. Anti-patterns and fixes

| Anti-pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| Generating a new UUID per attempt | Each attempt becomes a new operation | Generate once, persist with logical intent |
| Using `orderId` as a universal key for all task types | Reserve, charge, and refund have different scopes | Use distinct operation types/keys, linked via orderId |
| Using payload fingerprint as idempotency key | Two valid transactions with matching payloads get merged | UUID/opaque key for operation; hash only for mismatch detection |
| Using trace ID as key | One trace holds multiple side effects; retries have different traces | Use stable operation ID |
| Changing body on retry while keeping key | Server 422 or unintended replay | Keep payload immutable; changes are new intents |
| Checking `existsByKey` then writing | Two concurrent requests both pass the check | Unique constraint/atomic claim before side effects |
| Deduplicating only in one pod's memory | Restarts/multi-instance lose state | Durable ledger with appropriate consistency |
| Committing business effect before saving ledger | Crashes can cause retries to duplicate | Commit business + completed ledger in one transaction when possible |
| Calling payment provider while holding long DB lock | Pool/transaction saturation, deadlocks | Transactional outbox and downstream idempotency |
| Deleting `IN_PROGRESS` right when lease expires | Old worker may still be running | Reconciliation + fencing + unique business ID |
| Using generic 409 for both "in progress" and out-of-stock | Client retries non-retryable business error | Stable error codes/Problem Details |
| Retrying every 422 with backoff | Mismatches cannot self-heal | Stop and fix client, except specific vendor errors permitting it |
| Retrying every HTTP 500 infinitely | Some providers cache 500s; causes retry storms | API/version-specific policy, deadlines, reconciliation |
| Retrying POST without verifying server key support | Header is ignored by server | Verify contract and run integration tests |
| 1-minute TTL for a multi-hour retry workflow | Key expires and operation is recreated | Match retention to workflow, use unique business ID |
| Unbounded keys per tenant | Ledger abused / disk fills up | Quotas, rate limits, and validation |
| Caching sensitive responses and returning on key match | Risk of cross-tenant PII leak | Auth before replay, strict scoping, encryption/retention |
| Dropping key when idempotency service fails | Unprotected writes, risk of double charges | Fail closed, retry/reconcile per contract |
| Letting mesh + SDK + app retry independently | Attempts multiply, exceeding deadlines | Design a single owned retry budget |
| Swapping key immediately on 409 in-progress | Creates new operation while first is still running | Wait/poll or retry with the same key |
| Reporting "definitive failure" after read timeout | Server may have committed | Record UNKNOWN and reconcile |
| Putting raw key/operationId in metric labels | High cardinality, data exposure | Counters by outcome class/route template |
| Unit-testing header only without testing races | Server may still insert twice | Concurrency tests against a real DB unique constraint |

### 18.1. Client-side code review checklist

- Is the key generated **outside** the retry loop and persisted to storage for important operations?
- Can the payload/body be replayed intact across all attempts?
- Does header syntax match the API provider and its version?
- Does the code distinguish `HTTP 409 in-progress` from `409 business conflict`?
- Are timeouts/lost responses classified as `UNKNOWN` rather than definitive `FAILED`?
- Do retries enforce max attempts, backoff/jitter, `Retry-After`, and an overall deadline?
- Is there a way to check status if the key expires or the request committed without a response?
- Are there no uncontrolled dual retry layers across SDK, mesh, and app?
- Are tokens/tenants properly scoped, with no secrets logged?

### 18.2. Server-side code review checklist

- Is authorization checked on the key scope combining tenant/account/operation type?
- Does the unique constraint/atomic claim prevent multiple concurrent requests?
- Does the fingerprint cover all side-effecting fields with clear canonicalization?
- Are `IN_PROGRESS`, `COMPLETED`, `MISMATCH`, and `RECOVERY_REQUIRED` clearly distinguished?
- Do business effect and completed ledger commit atomically when in the same DB?
- For external side effects, are outbox/downstream keys/reconciliation in place?
- Can crashes at any point recover without duplicate writes?
- Does retention cleanup avoid purging in-progress keys or keys still needed for reconciliation?
- Is the 400/409/422/500/503 policy documented and tested with clients?
- Does an unavailable ledger fail closed instead of skipping dedup?
- Does replay verify access permissions and response snapshot retention?

## 19. Hands-on lab: designing a safe-retry Reservation API

### 19.1. Problem statement

Build **two test applications**:

- **Orders client:** accepts `orderId` and reservation demand; sends `POST /api/reservations` via JDK HttpClient, Spring RestClient, or WebClient. Persists `ReservationIntent`/idempotency key before sending.
- **Inventory server:** enforces required keys, fingerprints, unique constraints, `IN_PROGRESS`/`COMPLETED` state machine, replays, and status lookups. Includes fault injection to cut responses at specified moments.

Assumptions:

~~~text
Logical operation: RESERVE_STOCK
Business key:       order-682 + operationId
Payload:            {"orderId":"order-682","sku":"SKU-42","quantity":2}
Expected result:    res-9001, HELD
HTTP method:        POST
Idempotency scope:  authenticatedTenant + RESERVE_STOCK + key
Retry policy:       max 3 attempts, exponential backoff + jitter
Total deadline:     4 seconds
Key retention:      48 hours (lab value, not a standard)
~~~

### 19.2. Server-side API

The REST controller should separate **header parsing/validation** from claiming and executing side effects. Structural template:

~~~java
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class ReservationController {
    private final IdempotentReservationService service;
    private final IdempotencyKeyParser keyParser;
    private final TenantAuthorization tenantAuthorization;

    public ReservationController(
            IdempotentReservationService service,
            IdempotencyKeyParser keyParser,
            TenantAuthorization tenantAuthorization) {
        this.service = service;
        this.keyParser = keyParser;
        this.tenantAuthorization = tenantAuthorization;
    }

    @PostMapping("/api/reservations")
    public ResponseEntity<?> reserve(
            @RequestHeader("Idempotency-Key") String rawHeader,
            @RequestBody ReservationRequest request,
            Principal principal) {

        String key = keyParser.parseAndValidate(rawHeader);
        String tenantId = tenantAuthorization.tenantOf(principal);
        return service.execute(tenantId, key, request);
    }
}
~~~

**This is a design guidance skeleton**, not a standalone runnable application. `IdempotentReservationService`, `IdempotencyKeyParser`, and `TenantAuthorization` are components you must implement; `parseAndValidate` must enforce the published header format. This skeleton omits 400 mapping for missing/invalid headers, 409/422 handling, locking/transactions, auth failures, and exception handlers; complete those in the lab. Do not blindly trust `X-Tenant-ID` or parse UUIDs loosely while bypassing the contract's Structured Fields format.

Desired service flow:

~~~text
1. AuthN/AuthZ, verify tenant + permission to create reservation.
2. Validate payload/required key and determine operationId.
3. Build canonical fingerprint from request.
4. Atomically claim(scope, key, fingerprint) on shared ledger.
5. If COMPLETED:
       Verify authorization; replay/same outcome, do not create new.
   If IN_PROGRESS:
       Return 409 + error code or 202 per contract.
   If MISMATCH:
       Return 422, preserve original outcome.
   If OWNED:
       Transaction: create unique reservation by business operation ID
                    + write COMPLETED outcome in the same DB commit.
       Return 201 and resourceId.
6. If crash/infrastructure error:
       Do not delete ledger blindly; recovery reconciles business resource,
       using lease/fencing if worker takeover occurs.
7. Save event/outbox for downstream side effects in transaction;
   consumers use separate operation IDs/keys to prevent duplicate processing.
~~~

### 19.3. Three mandatory pitfalls to test

**Pitfall 1 — Retrying with a new key:** intentionally write a client generating `UUID.randomUUID()` inside `catch (IOException)`, then simulate server commit followed by TCP reset. Measure reservation count growth. Fix using a durable intent with the same key.

**Pitfall 2 — Concurrent check-then-insert:** intentionally use `if (!exists(key)) createReservation()` and send 50 requests past a barrier. Observe two or more business effects without an atomic unique claim, then fix with a DB unique constraint and transaction.

**Pitfall 3 — Unsynchronized claim and commit:** intentionally crash between committing the reservation and updating the ledger. Observe `IN_PROGRESS` lingering even though the resource exists, then fix with a shared transaction or reconciliation based on the business operation ID.

### 19.4. Quantitative acceptance criteria

| Scenario | Mandatory metric/verification | Pass criteria |
| --- | --- | --- |
| 1 successful POST | Reservation count, response status | Exactly one resource |
| 10 retries with same K, P | Business rows count, returned IDs | Still exactly one resource ID |
| 50 concurrent K, P | Race log, rows count, 409/replay | No two business effects |
| K+P then K+P' | HTTP status/error code | Mismatch blocked, row count unchanged |
| Crash after commit before response | Fault injection + retry same K | One resource, replayable/reconcilable |
| Crash after claim before commit | Recovery state, lease/fencing | Not stuck forever and no duplicates created |
| Ledger 503 | Business rows count | Fail closed, no new reservation written |
| 429 and `Retry-After` | Attempt count, elapsed time | Backoff applied, does not exceed deadline |
| 409 in-progress | Error type and policy | Same key kept, no immediate infinite retries |
| 409 out-of-stock | Error type and policy | Not retried like in-progress |
| Key expired after TTL | Business ID lookup | No duplicate created on late retry |
| Two tenants using same key | Access permissions, response body | Does not leak other tenant's outcome |
| Two intents with same payload, different keys | Business rows count | Two independent operations processed if valid |
| Orders restart | Durable intent key | Key/body still match after restart |
| Response cut after 201 | Client logical state | UNKNOWN then reconciled, not reported as definitive FAILED |

To avoid fake tests, run requests through a **real HTTP server and test database**, rather than mocking `ReservationService` or pre-loading canned responses into `MockRestServiceServer`. Configure pools, timeouts, retry layers, and network faults in an isolated environment. Measure in-flight operations and ledger contention to avoid being functionally correct yet failing SLAs.

### 19.5. Lab report template

| Field | Value to record |
| --- | --- |
| Spring/Java/HTTP engine version | *(fill in)* |
| Contract key syntax/scope | *(fill in)* |
| Retention policy | *(fill in)* |
| Fingerprint canonicalization | *(fill in)* |
| DB constraints/transaction boundary | *(fill in)* |
| Fault-injected crash scenarios | *(fill in)* |
| Retry/filter/deadline policy | *(fill in)* |
| Business resource count after 50 concurrent calls | *(measure)* |
| p95/p99 logical operation latency | *(measure)* |
| Replay/409/mismatch rate | *(measure)* |
| Unprotected failure modes remaining | *(state clearly)* |

**Success** is not merely "seeing the `Idempotency-Key` header in logs," but proving the entire system withstands duplicate network attempts, lost responses, process restarts, and concurrency **without re-executing committed side effects** within contract boundaries.

## 20. Self-check questions

1. Why does a read timeout after POST not prove the server has not committed?
2. Does idempotency mean "the HTTP request is sent strictly once"?
3. Distinguish `Idempotency-Key`, `orderId`, `reservationId`, and `X-Correlation-ID`.
4. Why must the key be generated **outside** the retry loop and persisted before the HTTP call for critical operations?
5. Should two different orders with identical payloads use the same key?
6. PUT/DELETE have idempotent HTTP semantics, yet why do side effects outside main state still need dedup?
7. How should uniqueness scope combine tenant/account, operation type, and endpoint?
8. When should a server use a request fingerprint? How does a fingerprint differ in role from a key?
9. Why can hashing raw JSON bytes yield different results even when business payloads are equivalent?
10. If a client rotates its bearer token while preserving the logical operation, should the fingerprint include the token?
11. Two concurrent requests with the same key arrive: why is `SELECT exists` followed by `INSERT` insufficient?
12. Is a DB unique constraint on the key enough if the reservation commits before the key is saved?
13. Why should the reservation and `COMPLETED` ledger entry commit in one transaction when in the same DB?
14. If an external payment charged but the local ledger has not updated, what must recovery do?
15. An `IN_PROGRESS` operation crashes: why not delete the row immediately after lease timeout?
16. How does a fencing token protect against an old worker waking up late?
17. How does HTTP 409 "idempotency-in-progress" differ from 409 "out-of-stock"?
18. Under IETF draft -09, what cases do HTTP 400/409/422 typically correspond to? Do those statuses apply to every provider?
19. If Stripe API v1 replays cached 500s too, what happens when retrying 500 continuously with the same key?
20. When Adyen returns 422 with error code 704 and `transient-error: true`, why shouldn't it be handled like the draft's 422 fingerprint mismatch?
21. Why can retrying after the server purges an expired-TTL key cause the side effect a second time?
22. What factors beyond connect/read timeout must key retention account for?
23. Why is a status-query endpoint needed for long-running operations or unknown outcomes?
24. If the ledger is unavailable, should the server skip idempotency and still execute the charge?
25. Why shouldn't the same Orders idempotency key be blindly reused across Inventory, Payment, and the message broker?
26. If App, SDK, and service mesh all retry, how can attempt counts grow?
27. How should a `Retry-After` longer than remaining deadline be handled?
28. How should fingerprints/response snapshots protect PII and avoid high metric cardinality?
29. How do you write a test proving **the side effect executed only once**, rather than just checking headers?
30. Why does an HTTP 201 sent by the server not prove the client definitely received the result?

## 21. Official references

- [IETF Internet-Draft — The Idempotency-Key HTTP Header Field, draft-ietf-httpapi-idempotency-key-header-09 (21/11/2026)](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09): defines keys, Structured Field syntax, uniqueness, fingerprints, scope/retention, duplicate handling, and suggested 400/409/422 errors. **Not yet an official RFC at the time of writing.**
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): idempotent meaning of HTTP methods and status codes.
- [IETF RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651): Structured Fields syntax (String item) referenced by the `Idempotency-Key` draft.
- [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error response format with `type`/`title`/`status` to distinguish 409/422 cases.
- [Stripe — API Idempotent Requests](https://docs.stripe.com/api/idempotent_requests): key usage, replay, retention, and differences between API v1/v2.
- [Stripe — Advanced Error Handling / Idempotency](https://docs.stripe.com/error-low-level): low-level error handling and retries under Stripe's contract.
- [Adyen — API Idempotency](https://docs.adyen.com/development-resources/api-idempotency/): transient-error, 409/422 duplicate errors, retention, and retries.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, `retrieve()`, status handling, and HTTP client configuration.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html): unit/integration tests for RestClient.
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): foundation for atomic row claims with unique constraints.

**Conclusion:** An idempotency key binds **multiple network transmissions to a single write intent**, but only works properly when the server has an explicit contract covering key scope, payload matching, concurrency, retention, replay, and failure recovery. Clients must persist the key/payload before the first attempt, preserve them across all retries, enforce deadlines/backoff, and know when to stop and reconcile unknown outcomes. Servers must claim keys atomically, protect business effects with transactions/unique constraints, and handle crashes and downstream side effects using appropriate outbox/fencing/reconciliation mechanisms. **There is no "safe retry" merely from attaching a header if the server does not enforce those commitments.**
