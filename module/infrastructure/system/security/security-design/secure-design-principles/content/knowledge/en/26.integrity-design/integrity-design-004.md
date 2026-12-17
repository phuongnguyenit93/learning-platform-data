# Idempotency in Mutating Operations

A customer clicks **Pay** once. The API receives the request, calls the payment gateway, and waits for a response. The provider records the transaction, yet the response packet is lost on the network. After a few seconds, the client times out and retries. The API Gateway and server-side SDK also have retry configured. If every attempt is treated as **a new charge command**, a single intent can trigger multiple payments.

Similar incidents happen when a system grants document access twice, deducts inventory repeatedly, creates two shipments, sends two emails carrying sensitive links, or re-runs a job from a dead-letter queue. The root cause is not necessarily an attacker: **networks, clients, load balancers, queues, and workers routinely operate with retry semantics**. Nevertheless, an attacker can deliberately exploit repeat behavior to corrupt state, exhaust resources, or bypass limits.

In the **Integrity design** chapter, **"Idempotency in Mutating Operations"** teaches how to design side-effecting operations so that **repeating the same business intent creates no extra effects outside the contract**. This lesson belongs to the *Secure Design Principles* module: applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, evaluating trust boundaries, reducing attack surfaces, and protecting architectural invariants before deployment.

> **Core principle:** a resent request, attempt, or message **is not automatically a new intent**, yet an idempotency key **is not an access pass**. The system must determine clearly which operation is executing, who is permitted to execute it, which effects have occurred, and what data may be returned.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **idempotent operations**, **retries**, **deduplication**, **atomicity**, **exactly-once business effects**, and **delivery guarantees**.
2. Understand why a response timeout or HTTP `500` **does not prove** prior side effects did not occur.
3. Design **business operation IDs**, **idempotency keys**, **request fingerprints**, and permission namespaces scoped by principal/tenant/action/resource.
4. Use transactions, unique constraints, conditional updates, and state machines to prevent concurrent requests from breaking invariants.
5. Manage **IN_PROGRESS, SUCCEEDED, FAILED, UNKNOWN** states and reconcile with external systems.
6. Coordinate idempotency across HTTP APIs, databases, outboxes, queues, workers, and webhooks.
7. Distinguish **repeating the same intent** from **two separate valid intents**.
8. Prevent idempotency caches from leaking data across tenants or bypassing authorization when permissions change.
9. Build threat models, negative test matrices, fault injection, and ADRs for sensitive operations.
10. Identify idempotency's limits: it does not automatically guarantee consistency, confidentiality, or exactly-once across all systems.

## 2. Defining idempotency by intended effect

An operation \(f\) is idempotent if, when re-applied multiple times to the same state per contract, the **intended effect** equals applying it once:

\[
f(f(x)) = f(x)
\]

For example, `setStatus(order, "CANCELLED")` can be idempotent if setting the same status repeatedly produces no additional business consequences. Conversely, `balance = balance - 100` is inherently non-idempotent: each call subtracts another 100.

In real systems, define **what counts as the effect of the same operation**. Retries may still produce additional:

- Logs/traces and metrics per attempt.
- Authorization checks.
- Requests to dependencies when reconciliation is needed.
- Attempt-status writes or `lastSeenAt` updates.
- Network traffic and latency.

These operational side effects do not necessarily break **business outcome** idempotency, yet they must be controlled. For example, a retried request must not charge twice, even if audit logs record two separate attempts.

### Idempotency does not mean "code runs only once"

Distributed systems cannot easily guarantee a handler runs strictly once. Queues frequently redeliver messages; clients retry on lost responses; processes can crash after commit but before ack.

A more practical goal:

> **Execution may repeat, yet business effects are never duplicated outside the contract.**

Distinguish **invocation count** from **successful effect count**. Never infer from a "handler started" log that the effect completed; nor infer from a response timeout that the effect never happened.

## 3. Distinguishing five commonly confused concepts

| Concept | Question addressed | Not guaranteed on its own |
| --- | --- | --- |
| **Idempotency** | Does repeating the same intent add extra business effects? | Authorization, valid amount, valid state |
| **Deduplication** | Has this message/request already been seen? | Whether the effect actually completed |
| **Atomicity** | Do changes within a transaction commit/roll back together? | Side effects outside the transaction |
| **At-least-once delivery** | Can messages be redelivered to improve processing chance? | That consumers execute only once |
| **Exactly-once processing/effect** | Within what boundary is one logical outcome guaranteed? | Exactly one side effect in external systems without corresponding coordination |

### Example: marking a message as seen

```ts
// WRONG if processed is recorded before the effect occurs.
if (await inbox.hasSeen(event.id)) return;
await inbox.markSeen(event.id);
await shipOrder(event.orderId); // Crash before this line => lost shipment.
```

Marking after shipping creates the inverse crash window:

```ts
// ALSO INSUFFICIENT: shipment succeeds, then crash before markSeen.
if (await inbox.hasSeen(event.id)) return;
await shipOrder(event.orderId);
await inbox.markSeen(event.id);
```

In both cases, a failure gap exists. You must **tie effect state to a transaction or an idempotent operation at the receiving system**, depending on the effect type.

## 4. Why is idempotency an Integrity design principle?

**Integrity** requires that data and system state change only through valid operations and approved invariants.

A repeated request can lead to:

- **Double charge:** one order billed twice.
- **Double refund:** refunding more than permitted.
- **Overselling:** reservations exceeding inventory.
- **Privilege duplication/escalation:** grants or approvals recreated outside scope.
- **Repeated irreversible actions:** multiple delete commands, issued tokens, or export files.
- **Workflow re-entry:** completed job re-triggered onto an earlier step by replay.
- **Resource exhaustion:** thousands of attempts spawning excessive jobs or records.

Idempotency supports **correct business effect cardinality**, working alongside:

- **Authorization:** who may request and view the outcome?
- **Domain invariants:** is the effect valid in the current state?
- **Least privilege:** what is the maximum blast radius of a worker/provider credential?
- **Fail securely:** when outcome is unknown, do we avoid triggering unauthorized new effects?
- **Defense in depth:** do DB constraints, provider idempotency, message dedup, and audit all protect?
- **Minimized sharing:** does the idempotency store retain excessive sensitive payloads?

Idempotency **does not replace those principles**.

## 5. HTTP idempotent methods and business idempotency

In HTTP, **GET, HEAD, PUT, DELETE** are defined with idempotent semantics; **GET and HEAD** are also defined as safe regarding client intent. **POST** and **PATCH** are not idempotent by default, yet can be implemented with suitable idempotency contracts.

| Method/action | Intended effect | Implementation risk |
| --- | --- | --- |
| `GET /orders/O1` | Read authorized order | If GET silently triggers a charge, implementation is no longer safe |
| `PUT /settings/S1` | Set representation per contract | Can emit duplicate webhooks/emails if not deduplicated |
| `DELETE /shares/G1` | Remove grant G1 | Once deleted may return 404; must not delete broadly or notify endlessly |
| `POST /payments` | Create payment operation | Easily duplicates payments if retried with a new key |
| `PATCH /balances/B1` with `increment=10` | Add 10 | Repeats increment on every retry without idempotency |
| `POST /approvals` | Create approval | Can approve twice or keep approval for an old version |

**Never infer absolute implementation safety from the HTTP method.** A GET may normally write access logs, yet must not trigger business mutations. A DELETE that is idempotent on primary resource state still requires checks for authorization, version, and auxiliary effects.

### Idempotency can live at the resource level

For example, `PUT /profiles/U1` sets a fixed address. Even if retried, the final address state does not change further. Yet if every PUT also issues a voucher, the business side effects are **not idempotent**. Document effect scope in the contract, rather than comparing only the final response.

## 6. End-to-end model: one payment, many attempts

Suppose:

- User A belongs to `tenant_A` and is allowed to pay order `O1`.
- Order amount is 149,900 VND; amount/currency are fetched from an authoritative source.
- Payment service calls a provider over TLS.
- Gateway or client may retry.
- Provider may create intents, charges, or refunds per its own contract.
- Confirmation webhooks may arrive duplicated or out of order.
- System runs multiple instances/workers sharing a database.

### Seven invariants

1. One identified **payment operation** never creates multiple charges outside contract merely due to timeouts.
2. No payment operation is created for another tenant's order without authorization.
3. Amount and currency must not silently shift between attempts of the same operation.
4. One idempotency key cannot be used to swap action, tenant, resource, amount, or provider account.
5. Repeated responses must not disclose data to an actor currently lacking view permission.
6. Crashes/retries/redeliveries create no duplicate shipments, emails, or grants outside contract.
7. Timeout after calling a provider is never treated as "definitely never ran."

### Distinct identities

```text
Business operation:
  op_842 = "Pay order O1 once per confirmed intent"

Client HTTP request:
  req_101

Attempt 1:
  req_101 / provider_call_1

Attempt 2:
  req_101 / provider_call_2, or req_102 from client retry

External provider reference:
  pi_abc

Webhook event:
  evt_payment_confirmed_901

Fulfillment job:
  ship_job_842
```

**Never substitute `req_101` for the business operation ID.** One operation can span multiple request IDs and attempts. References must be authoritatively linked for tracing and reconciliation.

## 7. Timeout does not prove an effect did not happen

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Payment API
    participant DB as Local DB
    participant P as Provider
    C->>API: POST pay O1 (key K)
    API->>DB: Reserve payment operation O
    DB-->>API: Commit
    API->>P: Create intent (provider key O)
    P->>P: Intent created / committed
    P--xAPI: Response lost
    API-->>C: Gateway 504 / timeout
    C->>API: Retry same operation K
    API->>DB: Find operation O
    DB-->>API: UNKNOWN or pending
    API->>P: Reconcile O / reuse provider key
    P-->>API: Existing provider intent
    API-->>C: Operation status; no second payment
```

The exact same `504 Gateway Timeout` can occur:

- Before the request leaves the client.
- After the provider receives the request but before commit.
- After the provider commits but before sending a response.
- After the response was sent but dropped on the network.
- When the gateway times out while the service/worker keeps running.

Never assume **every timeout is safe to retry from scratch**. Know the **unit of idempotency** and the authoritative state source.

### Separate transport outcome from business outcome

```text
Transport:
  RESPONSE_RECEIVED | TIMEOUT | CONNECTION_RESET | TLS_ERROR

Business operation:
  RESERVED | IN_PROGRESS | UNKNOWN | SUCCEEDED | FAILED

Authorization:
  PERMIT | DENY | INDETERMINATE
```

These are three separate axes: `TIMEOUT` does not imply `FAILED`; `SUCCEEDED` at the provider does not prove the caller may view the result; `PERMIT` does not mean the operation already completed.

## 8. Separating "business intent" from "communication attempt"

An operation must have a lifecycle independent of the active process or HTTP request.

### Contract example

```text
Operation type: payment.create_for_order
Operation ID: op_842
Idempotency key: K
Scope: tenant_A / actor_A / payment.create / order_O1
Immutable intent:
  amountMinor=149900
  currency=VND
  providerAccount=merchant_A
Preconditions:
  actor granted payment.create on O1
  order has no conflicting payment state
Effects:
  reserve payment attempt
  request provider intent with stable reference
  eventually confirm paid / failed via verified result
Result:
  paymentOperationId, status, scoped result metadata
```

If the client resends the same key and same intent, the backend retrieves the existing operation. **If the client genuinely intends to pay another order or make a new purchase**, a new operation with separate preconditions and authorization is required.

### Payload similarity does not mean same intent

Submitting the same amount twice for two identical items can be **two valid transactions**. Therefore do not hash the amount as a global idempotency key for all transactions.

Conversely, reusing the same key while changing amount/recipient is a **conflict**, not "updating an already-running payment intent."

## 9. Scope of an idempotency key

A key may originate from the client, be issued by the server, or derive from a business operation ID. Regardless of origin, the server must bind it to an authoritative scope.

Namespace example:

```text
scope =
  tenantId
  + authenticated principal / operation owner
  + action
  + logical resource / business workflow

identity =
  scope + idempotencyKey + immutable request fingerprint
```

### Attributes to hold invariant

| Attribute | What if it changes between attempts? |
| --- | --- |
| Tenant | Cross-tenant leak/impact; never share outcomes |
| Principal / owner | Never return another user's operation data |
| Action | `payment.refund` must not reuse a `payment.capture` key |
| Resource | Key paying order O1 does not apply to O2 |
| Amount/currency | Blocks key reuse with a different amount |
| Provider account / destination | Prevents routing transaction to another merchant |
| Policy-sensitive parameters | Approval, recipient, or business version may require binding |
| Expiry / operation lifetime | Key valid per defined lifecycle |

Not every database puts every attribute in `UNIQUE`. Yet **the logical contract must protect them** and never let key collisions return unauthorized data.

### Generating a fresh UUID per retry is an anti-pattern

```ts
// WRONG: each attempt creates a new key => provider treats as new operation.
for (let attempt = 0; attempt < 3; attempt++) {
  await provider.createPayment({
    amountMinor: 149900,
    idempotencyKey: randomUUID()
  });
}
```

The key must remain stable **for the same intent**, invariant across network attempts.

## 10. Request fingerprint and canonicalization

A **request fingerprint** detects reuse of a key with a different payload or action.

Example:

```json
{
  "action": "payment.create_for_order",
  "orderId": "O1",
  "amountMinor": 149900,
  "currency": "VND",
  "merchantAccount": "merchant_A"
}
```

The server normalizes **business-meaningful** attributes, then computes the fingerprint. Store the fingerprint alongside the operation; requests with matching key and mismatched fingerprint must be rejected or return conflict per contract.

### Common mistakes

- Hashing the raw JSON string, causing key reordering/whitespace changes to count as different intents despite identical semantics.
- Omitting `currency` or `recipientId` from the fingerprint.
- Including per-attempt `requestId`, trace ID, or timestamp in the fingerprint, breaking retry matching.
- Trusting client-supplied `amountMinor` instead of loading amount from the authoritative order.
- Sharing keys across tenants and returning another tenant's response.
- Letting the client pass `trusted=true` without backend verification.

### TypeScript illustration

```ts
import { createHash } from "node:crypto";

type PaymentIntentData = Readonly<{
  tenantId: string;
  orderId: string;
  action: "payment.create_for_order";
  amountMinor: number;
  currency: "VND" | "USD";
  merchantAccountRef: string;
}>;

function paymentFingerprint(intent: PaymentIntentData): string {
  // Fixed fields, fixed order, verified sources.
  const canonical = JSON.stringify([
    intent.action,
    intent.tenantId,
    intent.orderId,
    intent.amountMinor,
    intent.currency,
    intent.merchantAccountRef
  ]);
  return createHash("sha256").update(canonical, "utf8").digest("hex");
}
```

The example uses an array to avoid object property-order dependence. Production code must address validation, Unicode, integer types, canonicalization versioning, other meaningful parameters, and schema evolution. Hashing serves to **compare intents**, not as a signature authenticating callers or granting permissions.

## 11. Persistent operation records: store in an authoritative source

Never use an in-memory `Map` in a single API instance for deduplication in systems with multiple replicas or restarts.

PostgreSQL example:

```sql
CREATE TABLE payment_operations (
  operation_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  owner_actor_id uuid NOT NULL,
  order_id uuid NOT NULL,
  action text NOT NULL,
  idempotency_key text NOT NULL,
  request_fingerprint text NOT NULL,
  amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
  currency text NOT NULL,
  provider_account_ref text NOT NULL,
  provider_operation_ref text,
  state text NOT NULL CHECK (
    state IN (
      'RESERVED', 'IN_PROGRESS', 'UNKNOWN',
      'PENDING', 'SUCCEEDED', 'FAILED'
    )
  ),
  version bigint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, owner_actor_id, action, idempotency_key)
);
```

This is an **illustrative schema**, not a production payment schema. Some products scope keys by tenant+action rather than actor; what matters is **never accidentally returning another principal's operation**, and re-enforcing permissions on result-access paths.

### Why use a unique constraint?

If two parallel requests both check "key absent" and then `INSERT`, both may see it missing. A pre-check in application code **is insufficient** to stop races. Unique constraints and transactions enforce the invariant.

### Avoid storing only HTTP responses

An idempotency store may cache HTTP status/response for replay, yet sensitive transactions must retain **business operation state** and external references. Storing only "returned 201" without knowing which provider charge ID was created makes reconciliation difficult.

Furthermore, raw responses can contain PII, tokens, or expired signed URLs. Avoid storing unnecessary full payloads or returning stale raw responses when the caller no longer holds permission.

## 12. Atomic reservation and same-key conflicts

A safe use case must decide **who owns executing an operation** when concurrent requests arrive.

Logic pattern:

```text
1. Authenticate principal.
2. Authorize action + resource + tenant against trusted state.
3. Canonicalize intent and compute fingerprint.
4. Inside transaction, INSERT operation or look up existing one
   by scoped unique key.
5. If existing found:
     verify scope and fingerprint
     if mismatch => CONFLICT
     if SUCCEEDED => authorized status view
     if IN_PROGRESS/UNKNOWN => waiting/reconciliation status
     do not create a new operation.
6. If newly reserved:
     proceed with workflow per state/ownership.
7. Execute side effect as exactly one logical operation per
   transactional/idempotent contract.
```

### PostgreSQL: reserve or detect existing

```sql
INSERT INTO payment_operations (
  operation_id,
  tenant_id, owner_actor_id, order_id, action,
  idempotency_key, request_fingerprint,
  amount_minor, currency, provider_account_ref, state
)
VALUES (
  $1, $2, $3, $4, 'payment.create_for_order',
  $5, $6, $7, $8, $9, 'RESERVED'
)
ON CONFLICT (
  tenant_id, owner_actor_id, action, idempotency_key
) DO NOTHING
RETURNING operation_id;
```

If `RETURNING` yields a row, **this request** reserved it. Otherwise, the backend reads the existing record within **trusted scope**, checking fingerprint and state; never inject another random key and proceed.

**Note:** Transaction isolation, reading uncommitted concurrent rows, DB permissions, and transaction retries must match the actual driver/architecture. Do not assume `ON CONFLICT DO NOTHING` automatically resolves all pending states or external effects.

## 13. Designing a state machine for idempotent mutations

A boolean `processed` cannot express crashes, transient failures, or unknown outcomes.

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Authorized intent accepted
    RESERVED --> IN_PROGRESS: Claim for execution
    IN_PROGRESS --> SUCCEEDED: Effect confirmed
    IN_PROGRESS --> FAILED: Permanent failure confirmed
    IN_PROGRESS --> UNKNOWN: Timeout after request may have arrived
    UNKNOWN --> RECONCILING: Query authoritative source
    RECONCILING --> SUCCEEDED: Confirmed done
    RECONCILING --> FAILED: Confirmed not done
    RECONCILING --> PENDING: Still processing
    PENDING --> SUCCEEDED: Verified event/status
    PENDING --> FAILED: Verified failure
```

### Meaning of each state

| State | What can be asserted | Proper retry |
| --- | --- | --- |
| `RESERVED` | Intent durably recorded | Can claim if preconditions still valid |
| `IN_PROGRESS` | An executor is running or may have executed | Do not spawn a second uncoordinated executor |
| `UNKNOWN` | External request may have caused effect, outcome unknown | Reconcile / reuse provider operation ID |
| `PENDING` | Partner confirmed processing, not yet final | Wait for event / bounded poll per contract |
| `SUCCEEDED` | Business effect verified | Do not re-execute; return authorized status |
| `FAILED` | Evidence of terminal failure per contract | Do not turn retry into a new intent automatically |

**"FAILED" differs from "HTTP call failed."** If the payment gateway times out after creating the transaction, the local network attempt failed yet the operation should enter `UNKNOWN`/`PENDING` until reconciled.

### Every transition needs concurrency control

Use versions, state predicates, locks, or scoped claims so stale workers cannot overwrite newer states. Never let a stale event revert `SUCCEEDED` back to `RESERVED`.

## 14. Claiming by state and version

Example of an executor claiming a reserved operation:

```sql
UPDATE payment_operations
SET state = 'IN_PROGRESS',
    version = version + 1,
    updated_at = NOW()
WHERE operation_id = $1
  AND tenant_id = $2
  AND state = 'RESERVED'
  AND version = $3
RETURNING operation_id, version, request_fingerprint;
```

If 0 rows are updated, the worker must **re-read state and determine why**, never dropping `state`/`version` conditions to "push it through."

### Claiming does not prove authorization

A worker may claim a row using DB credentials, yet must still verify:

- Job/operation was created by an authoritative source.
- Action type and scope the workload is permitted to process.
- Matching resource and tenant.
- Grant validity at execution time per the defined model.
- Side effects stay within assigned scope.

**Idempotency prevents duplication; authorization prevents acting on the wrong principal/resource.** Both are necessary.

## 15. TypeScript pseudocode: idempotent handler

The code below illustrates responsibility boundaries, not a drop-in implementation. Reserve/claim/state operations are assumed atomic in the DB; provider idempotency contracts are verified separately.

```ts
type VerifiedActor = Readonly<{
  userId: string;
  tenantId: string;
}>;

type PaymentCommand = Readonly<{
  orderId: string;
  idempotencyKey: string;
}>;

type OperationView = Readonly<{
  operationId: string;
  status: "PENDING" | "SUCCEEDED" | "FAILED" | "UNKNOWN";
}>;

async function requestOrderPayment(
  actor: VerifiedActor,
  command: PaymentCommand
): Promise<OperationView> {
  const order = await orders.findWithinTenant(
    actor.tenantId, command.orderId
  );
  if (!order) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: actor,
    action: "payment.create_for_order",
    resource: order
  });
  if (decision !== "PERMIT") throw new AccessDenied();

  // Intent takes amount/currency/provider account from server state.
  const intent = {
    tenantId: order.tenantId,
    orderId: order.id,
    action: "payment.create_for_order" as const,
    amountMinor: order.totalMinor,
    currency: order.currency,
    merchantAccountRef: order.providerAccountRef
  };
  const fingerprint = paymentFingerprint(intent);

  // DB unique constraint handles racing requests.
  const operation = await paymentOperations.reserveOrFind({
    actorId: actor.userId,
    key: command.idempotencyKey,
    fingerprint,
    intent
  });

  if (operation.fingerprint !== fingerprint) {
    throw new IdempotencyConflict();
  }
  if (!operation.belongsTo(actor.userId, actor.tenantId, order.id)) {
    throw new AccessDenied();
  }

  // Do not call provider directly on every HTTP retry.
  // Dedicated executor relies on claim/lease + stable provider key.
  await scheduler.ensureScheduled(operation.id);

  return paymentOperations.readAuthorizedStatus(actor, operation.id);
}
```

### Production hardening requirements

- `VerifiedActor` must come from verified authentication/membership; TypeScript types do not make untrusted input trustworthy.
- If `order.totalMinor` changes between requests with the same key, the fingerprint changes; define contracts for order versions and price invariants.
- `reserveOrFind` must resolve races via unique constraints/transactions, never an in-memory map.
- `scheduler.ensureScheduled` can publish duplicates. Use outbox/job idempotency so duplicate publishes do not become multiple provider effects.
- `readAuthorizedStatus` must not return sensitive responses merely because the caller knows the idempotency key.
- Provider calls need a stateful executor handling `UNKNOWN`/reconcile rather than re-running on every endpoint retry.
- Do not promise "only one provider HTTP call" across all crash scenarios; place the guarantee on the **logical effect per contract**.

## 16. Two concurrent requests: same key must converge to one operation

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Operation Store
    participant W as Worker
    A->>DB: INSERT key K, fingerprint F
    B->>DB: INSERT key K, fingerprint F
    DB-->>A: Reserved operation O
    DB-->>B: Conflict, existing operation O
    A->>W: Schedule O
    B->>DB: Read authorized state O
    W->>DB: Atomic claim O
    DB-->>W: Claimed
    Note over A,B: Two requests do not create two logical operations
```

State can advance rapidly: when B reads, O may be reserved, running, completed, or unknown. The API needs response contracts for every state rather than assuming "B definitely arrives after A finishes."

### Same key with different payload

```text
A: key K, order O1, amount 149900
B: key K, order O2, amount 149900

=> Conflict or scope rejection; never reuse O1 for O2.
```

`orderId` and principal/tenant must factor into the decision, not amount alone.

## 17. Simple transactional mutation: creating a grant

Not every operation needs a provider or queue. Suppose a user requests read access to a document for a recipient:

```text
shareDocument(actor, documentId, recipientId, permission):
  authenticate actor
  authorize document.share on document and tenant
  verify recipient and permitted grant scope
  run transaction:
    reserve scoped idempotency key
    create grant if absent
    append audit/outbox if contract requires
    mark operation SUCCEEDED
  return grant reference
```

### Unique constraint matching grant semantics

```sql
CREATE TABLE document_share_grants (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  document_id uuid NOT NULL,
  recipient_id uuid NOT NULL,
  permission text NOT NULL,
  granted_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, document_id, recipient_id, permission)
);
```

A constraint prevents **two identical grants on resource/recipient/permission**, yet consider whether business rules permit:

- Two grants differing in expiration and authority source?
- A grant revoked and later re-issued?
- One recipient holding multiple distinct roles?
- Grants differing by version/policy?

An overly narrow unique constraint blocks valid operations; an overly loose one allows duplicates. **Defining "same effect" is a business decision, not just SQL syntax.**

### Do not treat an existing grant as permission to create it

If actor A requests creating grant G that already exists from another admin, never return sensitive metadata of that grant without checking permissions. Idempotency may indicate "desired state reached" per contract without exposing out-of-scope granter/recipient details.

## 18. Atomic conditional updates for state

Some mutations are naturally more idempotent when expressed as **conditional state transitions**.

Example canceling an order:

```sql
UPDATE orders
SET state = 'CANCELLED',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND state = 'CREATED'
  AND version = $3
RETURNING id, version;
```

If retried after the order reached `CANCELLED`, the system may return a completed state **if the caller is still authorized to view it** and there is proof the prior cancellation belonged to the same operation. Never assume any `CANCELLED` order succeeded due to the current request.

### Never drop version checks on retry

Anti-pattern:

```ts
try {
  await cancelWithVersion(orderId, version);
} catch (err) {
  await forceCancelWithoutVersion(orderId); // WRONG
}
```

A stale request may be retried after the order became `SHIPPED`, entered legal hold, or changed owner. Dropping version/state conditions turns "deduplicating" idempotency into an **invariant bypass**.

## 19. Inventory and reservations: preventing overselling, not just duplicates

Suppose 1 unit remains in stock. Two requests from **two separate purchase intents** arrive concurrently:

```text
A: order OA, reserve SKU X, qty 1
B: order OB, reserve SKU X, qty 1
stock = 1
```

Separate idempotency keys for OA and OB **do not prevent overselling** if both read `stock=1` before decrementing.

### Two layers are needed

1. **Idempotency** so retries of OA do not deduct stock a second time.
2. **Atomic inventory invariant** so competing OA and OB never exceed stock.

```sql
UPDATE inventory
SET available = available - $2
WHERE sku = $1
  AND available >= $2
RETURNING sku, available;
```

To be complete, reservation writes must link to the order/operation ID in an **appropriate transaction** with a business-scoped unique reservation. Decrementing stock and crashing before saving the reservation complicates reconciliation. A local transaction can insert the reservation and decrement stock together when both tables share a database.

### Reservation states

```text
REQUESTED -> RESERVED -> COMMITTED
                 |
                 -> RELEASED / EXPIRED

Retry reservation for same operation:
  no further deduction.
Release same reservation:
  do not restore stock twice.
```

**Releases also require idempotency**: a worker timeout/replay could increment inventory multiple times if it runs `available += qty` without checking reservation state.

## 20. Payments: provider idempotency and UNKNOWN outcomes

A payment provider may support `Idempotency-Key` or merchant references. Verify precisely:

- Which operations are covered?
- Is the key scoped per merchant account, endpoint, method, or time window?
- How long does the provider retain keys?
- What error returns on same key with different payload?
- Does the provider guarantee **no second effect** or only response caching?
- Can retries after timeout return stale results?
- Is there a lookup API by provider operation ID / merchant reference?
- What does `PENDING` imply for capture/refund?

**Never assume an SDK header named Idempotency-Key guarantees exactly-once across all operations.** That depends on the specific provider contract.

### Illustrative executor

```ts
async function executePayment(
  jobId: string,
  workload: VerifiedPaymentWorker
) {
  const job = await jobs.claimAuthorized(jobId, workload);
  if (!job) return;

  const op = await paymentOperations.loadTrusted(job.operationId);
  if (!op) throw new InvalidJob();
  await paymentPolicy.requireExecution(workload, op);

  if (op.state === "SUCCEEDED" || op.state === "FAILED") {
    return;
  }
  if (op.state === "UNKNOWN") {
    await reconcileWithProvider(op);
    return;
  }

  try {
    const result = await provider.createIntent({
      accountRef: op.providerAccountRef,
      amountMinor: op.amountMinor,
      currency: op.currency,
      merchantReference: op.operationId,
      idempotencyKey: op.operationId
    });

    await paymentOperations.observeAndTransition(op, result);
  } catch (err) {
    if (couldHaveReachedProvider(err)) {
      await paymentOperations.markUnknown(op.id);
    } else {
      await paymentOperations.recordTransientFailure(op.id, err);
    }
  }
}
```

This is pseudocode. A crash can occur **after the provider accepts the request but before `markUnknown`**; hence durable `IN_PROGRESS` state is required beforehand, alongside lease-timeout reconciliation. Prevent old and new executors from concurrently sending **two out-of-contract calls**, or rely on stable provider-level idempotency if concurrent attempts cannot be excluded.

### Never issue a new command when the prior outcome is unknown

```text
Provider timeout:
  Do NOT automatically:
    paymentOperations.createNewKey()
    provider.createIntent(newKey)

  Instead:
    queryProviderByStableReference()
    OR retry same operation/key per contract
    OR mark UNKNOWN and await reconciliation
```

If the provider lacks idempotency or reliable lookup, the system must **acknowledge the unresolved risk**, bound attempts, and maintain manual review workflows. Never promise one charge by setting a local boolean.

## 21. Refunds: operation idempotency and aggregate limits are separate invariants

Refunds are a classic case because one payment can allow **multiple valid partial refunds**, yet **a single refund request must not execute twice** on retry.

Suppose a payment captured 1,000,000 VND. An admin refunds 200,000 VND for a delivery issue, and later another workflow refunds 100,000 VND. Placing a unique constraint on `paymentId` alone would block the valid second refund. Having no guard lets two concurrent refunds exceed the refundable balance.

### Two layers to protect

**Per-refund-operation idempotency:**

```text
Refund operation R1:
  paymentId=P1
  amountMinor=200000
  reason=DELIVERY_FAILURE
  approvedBy=approver_A
  key=refund_R1

Retry R1:
  emits no new refund.

Refund operation R2:
  paymentId=P1
  amountMinor=100000
  reason=PRICE_ADJUSTMENT
  key=refund_R2

R2 is a separate intent and may be permitted.
```

**Aggregate amount integrity:**

\[
\sum \text{successful refunds for P1}
\leq
\text{captured amount of P1}
\]

This invariant must be enforced via transactions/locking/conditional reservations, never merely frontend `refundableAmount` checks.

### Illustrative reservation SQL

```sql
-- payment_refund_balance is authoritative state, atomically updatable.
UPDATE payment_refund_balance
SET reserved_minor = reserved_minor + $2,
    version = version + 1
WHERE payment_id = $1
  AND captured_minor - refunded_minor - reserved_minor >= $2
RETURNING payment_id, version;
```

Reservations must bind to **refund operation R1** and roll back/reconcile through appropriate transactions/workflows. Never hold reservations forever after confirmed provider failure, and never release a reservation twice on retry.

### Refund authorization remains independent

- Only actors holding `payment.refund` on that tenant's transaction may request it.
- Amount fits within actor and approval limits (SoD) if required.
- Grants/approvals bind to **amount, target, version**.
- Provider account and customer mappings come from server sources.
- When policy cannot be evaluated, dispatch no refund.
- Retries must not widen scope or use broad admin credentials to "recover."

## 22. Approvals and content versions: preventing repeats on changed state

An `approveInvoice(invoiceId)` workflow can be idempotent if repeating a valid approval creates no extra approvals or payments. Yet if the amount changes post-approval, retries must not execute the new amount under stale authority.

### Anti-pattern

```ts
// WRONG: an approved flag lacking version and purpose binding.
if (invoice.approved) {
  await provider.transfer(invoice.currentAmountMinor);
}
```

The creator could edit the amount from 100,000 to 900,000 after approval; the worker reads `approved` and transfers the new sum.

### Better contract

```text
Approval A1:
  actor = approver_7
  action = invoice.approve
  invoiceId = I1
  invoiceVersion = 12
  approvedAmountMinor = 100000
  approvalPolicyVersion = P7
  expiresAt = ...
  status = APPROVED

Execution E1:
  execute only if invoice/version/amount still match
  and approval remains valid per policy.
```

### Conditional transition

```sql
UPDATE invoices
SET state = 'APPROVED',
    approved_version = version,
    approved_by = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND version = $3
  AND state = 'SUBMITTED'
  AND amount_minor = $5
RETURNING id, version, approved_version;
```

Saving `approved_version` in a transaction is insufficient if the worker fails to check the approved content at execution time. Bind **approved data and executed data**, alongside separation of duties and worker permissions.

Approval idempotency should rely on `approvalOperationId`, never using `approved=true` as proof that subsequent attempts remain valid.

## 23. File uploads and object storage: content hashes are not business keys

File uploads can retry on dropped streams or lost responses. Two distinct questions arise:

1. **Can we avoid storing two identical byte copies?** — content deduplication.
2. **Can we avoid creating two business objects or ACLs when the same upload operation retries?** — business idempotency.

Two files with identical hashes can be **two valid objects belonging to different users/tenants**. Conversely, two attempts of the same upload may differ in bytes due to client bugs and must never be silently merged.

### Upload pattern with operation ID

```text
POST /uploads
  -> authenticate + authorize create file in project P
  -> reserve uploadOperation U with owner/tenant/project
  -> issue scoped upload capability with short TTL

PUT /uploads/U/parts/{partNo}
  -> validate owner/scope, part number, checksum, size
  -> store part via idempotent put/overwrite contract

POST /uploads/U/complete
  -> atomically transition OPEN -> COMPLETING -> COMPLETE
  -> validate manifest/checksum/content checks
  -> create logical file record once
  -> publish file-created event once at business level
```

### Protections needed

- **Upload ID and part manifest** belong to one operation state; reject another tenant's upload ID.
- Object keys must be backend-generated; callers must not write to arbitrary private objects.
- Checksums verifying received content **do not prove authorization**.
- Concurrent complete requests require DB unique/conditional transitions.
- When file scanning fails, do not transition to `VERIFIED` to avoid getting stuck.
- Crashes after storing the object but before committing the file record need safe reconciliation or cleanup.
- Temporary files, orphaned multiparts, and signed URLs need lifecycles/expirations.
- Retries creating metadata or notifications must not emit out-of-contract side effects.

### Do not equate idempotent `PUT object` with workflow idempotency

Object storage may overwrite identical bytes at the same key repeatedly, yet versioning, event notifications, billing, or consumers can observe multiple events. **The workflow must define business effects** and handle notifications/replays separately.

## 24. Email, webhooks, and notifications: where does idempotency live?

An `OrderShipped` event triggers a "Your order has shipped" email. Queue redelivery after a crash can send the same email again.

If the email provider **lacks** an idempotency key or lookup capability, the system cannot promise **strictly one email** via a database row alone. A crash window remains:

```text
Worker sends email successfully
  ↓
Worker crashes before recording delivery=SUCCEEDED
  ↓
Queue redelivers
  ↓
Worker does not know whether the prior email went out
```

### How to reduce the risk

- Every notification intent has a durable `notificationOperationId`.
- Use provider message IDs or idempotency keys where supported by contract.
- Avoid putting full sensitive payloads/documents in emails; send minimal notices.
- Record `UNKNOWN` state and reconcile if the provider supports it.
- Bound retries, backoff, TTLs, and prevent unbounded sending.
- For low-sensitivity emails, **explicitly document** tolerance for occasional duplicates.
- For sensitive actions like access codes or recovery links, use dedicated models for active tokens, TTLs, single-use, and abuse limits.

**Never claim exactly-once notifications** without true provider guarantees or explicit business tolerance for duplicates.

### One event does not automatically equal one email

Users may change language, opt out, or notification policies may change. Consumers must check **recipient and permissions from authoritative sources**, never resending emails containing sensitive data merely because an old event exists.

## 25. Transactional outbox: persisting event intent with mutations

A DB + queue flow has two classic bugs:

**Publishing before DB commit:**

```text
Publish OrderPaid
DB transaction rolls back
Consumer begins fulfillment even though order was never recorded PAID
```

**DB commit then publish:**

```text
DB commits OrderPaid
Process crashes before publish
No fulfillment event emitted; order stuck
```

**Transactional outbox** writes the business mutation and event intent **within the same local transaction**.

```sql
CREATE TABLE outbox_events (
  event_id uuid PRIMARY KEY,
  aggregate_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  event_type text NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);
```

```text
DB transaction:
  validate authorization + domain state
  update order / payment operation
  append outbox event with stable eventId
  append audit if required
  commit

Outbox publisher:
  publish event
  mark published or retry later
```

### Publisher can still duplicate publishes

If the publisher sends an event and crashes before setting `published_at`, it may republish. Therefore **consumers need idempotency/inboxes**. An outbox guarantees **not losing publish intent after DB commit** within transaction boundaries, not exactly-once broker delivery.

Payloads should carry **references and minimal fields**, avoiding dumping full payment/customer objects into queues.

## 26. Inbox and consumers: stateful redelivery protection

A consumer can maintain an inbox table:

```sql
CREATE TABLE consumer_inbox (
  consumer_name text NOT NULL,
  producer_scope text NOT NULL,
  event_id text NOT NULL,
  status text NOT NULL CHECK (status IN ('PROCESSING', 'DONE')),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, producer_scope, event_id)
);
```

When the side effect is a **DB update in the same database as the inbox**, dedup and mutation can share one transaction: commit `DONE` only when the mutation completes. When the side effect targets **another system**, external idempotency or `UNKNOWN`/reconciliation states are needed to cover crash windows.

### Conceptual consumer logic

```text
receive event E
  -> verify producer/message integrity/trusted source
  -> validate event schema + tenant/resource mapping
  -> authorize worker to consume action
  -> claim E atomically under scoped inbox key
  -> if DONE, ack safely
  -> if PROCESSING elsewhere, follow lease/retry policy
  -> execute effect with stable operation reference
  -> record outcome and ack under defined contract
```

### Not every old event should execute

An older `PaymentSucceeded` webhook may be valid to apply on late receipt, whereas a replayed `GrantUserRole` event **after permission revocation** must not re-grant the role. Consumers must enforce event type, state transitions, and authorization rules, not just `eventId`.

## 27. Delivery guarantees and exactly-once boundaries

Queueing systems provide guarantees within **defined boundaries** (producer → broker, broker → consumer, transactional read/write). An internal guarantee does not make **payment providers, email providers, or filesystems** execute once.

### Boundary table

| Claimed guarantee | Scope to verify | Cannot be inferred |
| --- | --- | --- |
| At-most-once delivery | Messages may drop but are not redelivered in scope | Business operation always completes |
| At-least-once delivery | Messages resend until handled/acked | Handler runs only once |
| Broker exactly-once | Specific dedup/transaction inside broker/stream | DB or third-party APIs are also exactly-once |
| DB transaction atomicity | Writes within the same transaction | Email/HTTP side effects roll back |
| HTTP Idempotency-Key | Provider/API contract, scope, and retention | Every endpoint and effect shares identical guarantees |

### "Effectively once" concept

A workflow can achieve **effectively-once** outcomes through:

- Stable operation IDs.
- Durable state + unique constraints.
- Conditional transitions.
- Deduplication on input events.
- External idempotency contracts.
- Reconciliation for UNKNOWN.
- Audit and controlled remediation.

This is an **end-to-end property proven across components**, not achieved by setting `acks=all` or `retries=3`.

## 28. Crash windows and two systems not sharing a transaction

A local database and an external payment provider do not share a transaction. Map every crash point:

```mermaid
flowchart TD
    R[Authorized request] --> O[Reserve durable operation]
    O --> C[Claim executor]
    C --> P[Call external provider]
    P --> Q{Response observed?}
    Q -->|Success verified| S[Store SUCCEEDED]
    Q -->|Permanent failure verified| F[Store FAILED]
    Q -->|Timeout / unknown| U[Store UNKNOWN]
    U --> RE[Reconcile by stable reference]
    RE --> Q
    S --> EVT[Outbox downstream effect]
```

| Crash point | What happened? | Handling approach |
| --- | --- | --- |
| Before reserve commit | Likely no operation exists | Scoped/authorized retry |
| After reserve, before provider call | Durable intent exists, unknown if executor called | Claim and process per state |
| After sending request, before response | Provider may have acted | UNKNOWN/reconcile; stable key |
| After provider response, before local commit | Provider may have succeeded, DB not updated | Lookup/reconcile or retry same key |
| After local commit, before HTTP response | Effect persisted, client unaware | Client retries same key and gets status |
| After outbox publish, before marking published | Event may republish | Consumer idempotency |
| After consumer external effect, before ack | External effect may repeat on redelivery | Target-side idempotency/reconciliation |

**There is no way to infer solely from an HTTP response whether an external side effect completed.** The state model must explicitly represent uncertainty.

## 29. Leases, competing workers, and fencing

A job can be claimed by worker A. Worker A pauses for a long time, its lease expires, and worker B picks up the same job. Later, A resumes.

If both call the provider or write to the database, duplicate effects can occur.

### Leases alone fail when stale workers wake up

```text
t0: Worker A claims job J, lease=30s
t1: Worker A pauses 40s
t2: A's lease expires; B claims job J
t3: B updates state successfully
t4: A wakes up, writes stale output or calls provider
```

### Fencing tokens

A monotonically increasing **fencing token** per claim lets the write destination reject stale writers:

```sql
UPDATE job_results
SET status = $3,
    result_ref = $4
WHERE job_id = $1
  AND current_fencing_token = $2;
```

This token works only if **the destination enforces the comparison**. If a payment provider ignores fencing tokens, local DB fencing cannot stop A and B from both calling the provider. Use stable provider idempotency, stateful call coordination, and reconciliation there.

### Never use a distributed lock as proof of authorization

A worker holding a lock still needs permission for the job/resource/tenant. A malicious process holding a lock is not authorized to refund or export data.

## 30. Retry policies: bounded, jittered, and semantic-aware

Idempotency makes retries **safer**, not infinitely advisable.

### Policy parameters to define

- Which transport/status errors are transient.
- Which operations have strong enough idempotency/reconciliation for retries.
- Total deadline and per-attempt timeout.
- Max attempts, backoff, and jitter.
- Retry budget/quota per dependency, action, and tenant.
- Retry owner: client, gateway, service, SDK, or worker.
- Handling `429`/`Retry-After` and overload.
- State when budget exhausts: PENDING/UNKNOWN/FAILED per evidence.
- How to record audit/metrics without exposing data.

### Exponential backoff example

\[
B_k = \min(B_{\max}, B_0 \cdot 2^k), \qquad
D_k \sim \operatorname{Uniform}(0,B_k)
\]

With \(B_0=100\) ms, \(B_{\max}=800\) ms:

| Retry k | Backoff cap | Full jitter |
| --- | --- | --- |
| 0 | 100 ms | 0–100 ms |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |

**Bounding attempts and deadlines matters more than completing every retry.** Once the deadline expires, never send a new side-effecting request whose result you cannot wait for.

### Retry amplification

Suppose Gateway, BFF, service, and SDK each retry up to three times. When downstream keeps failing, deepest-hop attempts can reach **\(3^4=81\)** in a simple model. Idempotency may stop duplicating the business effect, yet **81 requests still amplify load** and can cause DoS.

Coordinate retry ownership and retry budgets; never stack duplicate retries at every layer.

## 31. Authorization on retry: an idempotency key is not permission

A client may resend key `K` after:

- User's role was revoked.
- Resource moved to another tenant or owner.
- Token expired.
- Approval ceased to be valid.
- Data classification changed.
- Job TTL expired.

Distinguish:

**A. May a previously authorized and committed operation continue?**

This depends on the contract: **recheck at execution** or a **durable scoped grant** with explicit TTL/revocation and bounds. Never assume permission at `t0` grants eternal worker authority at `t1`.

**B. May the current caller view the operation's status/outcome?**

Knowing an idempotency key **does not prove read access**. Status endpoints must verify principal, tenant, action, and projection. If the user lost access to sensitive data, never return stale cached responses merely because the key matches.

### Serious anti-pattern example

```ts
// WRONG: lookup cache by key before authn/authz and return raw response.
const cached = await idempotencyStore.get(req.headers["idempotency-key"]);
if (cached) return res.json(cached.responseBody);

const actor = await authenticate(req);
await authorize(actor, req.body);
```

An actor who knows, guesses, or collides on a key could read someone else's outcome.

### Proper direction

```text
authenticate request
  -> parse key and action
  -> verify related resource/tenant
  -> authorize viewing or creating operation
  -> lookup idempotency record in right scope
  -> fingerprint + owner + action/resource verification
  -> return permitted projection or execute workflow
```

For in-flight operations, permission to **continue execution** and permission to **view status** may differ. Document the contract explicitly rather than using one shared `authorized` boolean.

## 32. Cross-tenant key collisions and data isolation

In SaaS, two unrelated tenants may both pick key `payment-123`. If the idempotency store indexes solely by key, tenant B could:

- Receive tenant A's operation outcome.
- Receive responses exposing A's resource/amount.
- Block A's operation via key collision.
- Probe existence of A's transaction via status/latency.
- Cause cache poisoning when sharing a namespace.

### Invariant

```text
(tenant_A, action, resource_O1, K)
  ≠
(tenant_B, action, resource_O2, K)
```

Even with identical `K`, scopes must stay separated. For multi-tenant users, **active tenant** membership must be verified server-side, never trusting `X-Tenant-ID` headers directly as authority.

### Never hide authorization bugs behind secret keys

Hard-to-guess random idempotency keys reduce collisions, yet are **not default bearer capabilities**. Even with random UUIDs, enforce object-level authorization when creating, retrying, or viewing operations.

## 33. Idempotency retention and post-expiration replays

Idempotency cannot be guaranteed indefinitely via short-TTL cache tables alone.

Suppose a provider retains keys for 24 hours. A client or worker replays the same operation three days later:

- Local idempotency record was purged.
- Provider key retention also expired.
- Backend treats it as a new transaction.
- A second charge can occur.

### Retention tiers

| Data | Role | Design requirements |
| --- | --- | --- |
| Active operation state | Prevents concurrent duplicates | Durable, atomic, has owner/tenant |
| Idempotency key mapping | Recognizes same-intent retries | Scoped, TTL matching retry window |
| Provider reference | Reconciles external effects | Retained per transaction obligation |
| Business invariant record | Prevents out-of-policy duplicate order charges | Often outlives idempotency keys |
| Audit | Investigates actions/attempts | Minimal fields, justified retention |
| Tombstone/finished marker | Prevents re-running old operations | Sized per retention/replay threat model |

**Too short a TTL breaks idempotency.** **Infinite TTL for raw requests/responses** increases privacy and storage risk. Classify by purpose, retaining **minimal references/fingerprints/states** long enough and relying on durable business invariants where needed.

### Avoid post-TTL key reuse

An API can require that expired keys force callers to submit a **new confirmed intent** while still verifying business state before executing. Never silently treat an expired key as a brand-new operation if replay risks dangerous side effects.

## 34. Idempotency response contracts and HTTP statuses

Multiple valid designs exist; choose and document **semantics**, not just status codes.

| Situation | Sample response direction | Required condition |
| --- | --- | --- |
| Valid request, new operation finished | `201 Created` or `200 OK` | Effect verified per contract |
| Accepted for async processing | `202 Accepted` + operation ID | Durable state queryable |
| Retry same key, effect succeeded | `200` or replay initial status | Return only data caller currently may view |
| Retry same key, in progress | `202` / `409` / pending status per contract | Do not start a second operation |
| Same key, mismatched fingerprint | `409 Conflict` or contract error | Never reuse wrong-intent outcome |
| Unauthorized caller | `403` or `404` to hide resource | No side effects and no data leak |
| Unknown provider outcome | `202` / UNKNOWN status or suitable error | Never claim "definitely failed" |
| Terminal business failure | Domain-appropriate status | Evidence no pending effect remains |

**There is no rule forcing every idempotent API to return identical byte-for-byte HTTP status and body across all retries.** Some contracts replay original responses; others return current operation state. What is mandatory is **accurate side effects and access rights**, rather than clients guessing from an HTTP status code.

### Response caches holding sensitive data

Never store raw `Authorization` headers, session cookies, long-lived signed URLs, or full payment payloads in idempotency records merely for fast replay. If an old response held expired or revoked capabilities, return **current permitted references and projections** instead of re-issuing old authority.

## 35. Idempotency and event ordering

An event-driven system may receive:

```text
PaymentCreated
PaymentAuthorized
PaymentCaptured
PaymentAuthorized (late duplicate)
```

If the handler uses "last event wins," the late event can regress state from `CAPTURED` back to `AUTHORIZED`.

### Protecting state transitions

- Define a **state machine** per payment/refund/order type.
- Map external events to verified operations/resources.
- Never use untrusted payload timestamps as sole priority tie-breakers.
- Track provider references, event IDs, versions, or sequences where provided.
- Apply conditional updates and transactions.
- Treat duplicate events as **business no-ops** when already at or past that state.
- Route conflicting events to reconciliation instead of overwriting arbitrarily.
- Emit downstream effects only when a valid transition **actually occurs**.

### Conditional SQL state transition

```sql
UPDATE payment_operations
SET state = 'SUCCEEDED',
    version = version + 1,
    updated_at = NOW()
WHERE operation_id = $1
  AND tenant_id = $2
  AND state IN ('PENDING', 'UNKNOWN')
RETURNING operation_id, version;
```

If 0 rows return, inspect current state and event contract; never force updates by dropping predicates. A `SUCCEEDED` event still needs verified signature/origin, merchant account, amount/currency, and exact operation mapping.

## 36. Webhooks: valid signatures do not replace deduplication

A payment provider sends `payment.succeeded` via webhook. The handler must:

1. Bound size and parse body per signature mechanism.
2. Verify signature/identity and timestamp/freshness per contract.
3. Deduplicate/anti-replay using provider account + event ID.
4. Map provider operation ID to local operation/tenant/order.
5. Verify amount, currency, and state transition.
6. Persist state via transaction/conditional update.
7. Emit fulfillment outbox only on first valid transition.
8. ACK/retry per contract without duplicating business effects.

### Anti-pattern

```ts
// WRONG: duplicate webhooks can create shipments repeatedly.
app.post("/webhook", async (req, res) => {
  if (req.body.status === "paid") {
    await shipments.create(req.body.orderId);
  }
  res.sendStatus(200);
});
```

Besides duplicates, this omits webhook authentication and resource mapping. An attacker can spoof status/IDs to create unauthorized shipments.

### Protecting event validity

A valid signature can still authenticate **a replayed old event**. Combine signatures with event IDs, state machines, and idempotency. Never equate "signed" with "new" or "authorized for any local order."

## 37. Data integrity when inputs change between retries

An initial request sends:

```json
{
  "orderId": "O1",
  "coupon": "PROMO10"
}
```

Between attempts, prices, taxes, or coupon eligibility change. If each retry recomputes the amount under the same operation key, the backend could send different amounts under one intent.

### Two valid models

**Immutable intent snapshot:** When accepted, the server records amount/currency/tax/version and reuses that snapshot across attempts. Business policy governs how long the snapshot remains valid.

**Revalidate-and-reject:** If order/version changes before execution, transition the operation to conflict/expired/failed accordingly. The client must confirm a **new intent** with a new key.

Never silently alter amounts on an operation already holding a provider reference, or lower/tweak values so a retry "goes through."

### Distinguishing metadata from intent

A new trace ID or client IP on retry does not alter the intent's substance. A different recipient ID, account, amount, resource, or permission **changes the effect's meaning**. Fingerprints must capture domain meaning, not uncategorized raw bytes.

## 38. Policy failures: fail securely, never "retry with higher privileges"

Certain errors must never be turned into success via retries:

| Situation | Safe behavior | Anti-pattern |
| --- | --- | --- |
| Authorization `DENY` | Do not execute; audit | Retry as system admin |
| PDP `INDETERMINATE`/timeout | Cause no effect without PERMIT | `catch { return true }` |
| Unverified tenant | Do not touch other data/payments | Fall back to global `lastTenant` |
| Expired token | Refresh within permitted principal/audience/scope | Broad fallback credential |
| DB version conflict | Re-evaluate state/intent | Drop version from UPDATE |
| Unique key conflict with different fingerprint | Report conflict | Generate random new key and run |
| Provider timeout after send | UNKNOWN/reconcile | Assume no effect and create new charge |
| Expired job grant | Recheck/stop per contract | Use worker privilege to bypass |
| TLS certificate error | Fix trust/config | Disable certificate validation |
| Malformed external response | Do not infer success | Default to `SUCCEEDED` |

**Idempotency protects integrity yet can be defeated by fail-open handlers.** When uncertain, the safe choice is **avoiding unauthorized new actions** while preserving state for controlled follow-up.

## 39. Observability: audit operations and attempts separately

If every attempt generated its own operation ID, operators could not easily prove "how many effects one intent produced."

### Fields to track

| Field | Purpose |
| --- | --- |
| `operationId` | Business intent identity |
| `idempotencyKeyRef` | Links retries without logging raw key if sensitive |
| `tenantId`, `actorRef` | Verified scope/owner |
| `action`, `resourceRef` | Operation type and target |
| `requestFingerprintRef` | Detects payload mismatch |
| `attemptNo`, `requestId`, `traceId` | Attempt sequencing |
| `stateBefore`, `stateAfter` | Durable state transition |
| `providerAccountRef`, `externalAttemptRef` | Partner reconciliation |
| `retryReason`, `timeoutPhase` | Explains retries |
| `authzDecision` / policy version | Authority at decision points |
| `jobId`/`eventId` | Tracks queue/worker |
| `duplicateSuppressed` | Measures blocked duplicates |
| `reconciliationStatus` | Status of UNKNOWN outcomes |
| `outcome` | Business vs transport outcome separately |

**Never log full card data, secrets, raw tokens, or unnecessary PII.** Audits also require data minimization, retention, and role-scoped read access.

### Metrics revealing design flaws

- Attempts per logical operation.
- Duplicates suppressed per action.
- Idempotency key conflict counts.
- Operations stuck in `IN_PROGRESS`/`UNKNOWN`.
- Reconciliation latency and manual review rates.
- Failed authorizations on retry/replay.
- Side effects per operation (must match contract).
- Retry amplification per tenant/dependency.
- Stale worker claims/fencing rejections.

Metrics alone **cannot prove zero duplicates**; data constraints and negative tests remain necessary.

## 40. Threat model: how can attackers exploit retries?

| Scenario | Threatened asset | Defense |
| --- | --- | --- |
| Replaying `POST /payments` repeatedly | Balances and transaction integrity | Scoped durable operations + provider idempotency |
| Same key with altered amount | Transaction integrity | Fingerprints + immutable intent |
| Guessing another tenant's key | Confidentiality + authorization | Tenant/actor/action scope, check before result |
| Two concurrent requests with same key | Duplicate grants/orders | Unique constraints + atomic reservation |
| Gateway and SDK both retrying | Availability | Retry ownership/budget/backoff/jitter |
| Worker replays DLQ post-revocation | Privileges/integrity | Scoped grants/recheck at execution |
| Provider timeout after charge | Double charge | UNKNOWN + reconciliation |
| Valid webhook redelivered | Duplicate fulfillment | Event dedup + guarded state transition |
| Stale event arrives after newer event | Workflow integrity | State machines, versions, authoritative mapping |
| Stale worker acts post-lease expiry | Duplicate external effects | Enforced fencing, provider idempotency |
| Client treats key as authorization | Information disclosure | Object-level authorization on status/result |
| Key reused post-cache TTL | Duplicate old effect | Durable business invariants + retention policy |
| Duplicated DELETE triggers emails | Notification spam | Separate idempotent event/notification operations |
| Refund retries exceed cap | Financial loss | Reservations + aggregate invariant + operation keys |
| File complete replay | Duplicate objects/ACLs | Upload operation state + unique file creation |
| Idempotency record caches full response | PII/token disclosure | Minimal stored result + per-request projections |

**Threat-model from a low-privilege actor's perspective:** how can they stall requests, replay calls, swap headers/keys, race concurrent requests, or trigger job replays?

## 41. Acceptance testing matrix

| Test | Invariant to verify |
| --- | --- |
| Valid single POST payment | One operation reserved and processed properly |
| Client retries same key/payload | No second operation/effect created |
| Client retries same key with different payload | Conflict, no silent reuse |
| Tenant B uses same key as Tenant A | Neither leaks A's data nor blocks A's effect |
| Different actor knows Key A | Cannot view Result A without permission |
| Policy DENY before reserve | No new payment/grant/job |
| Policy timeout | No unauthorized side effect |
| Request timeout after provider commit | UNKNOWN/reconcile, no new charge created |
| Crash after local commit before HTTP response | Retry finds already-committed operation |
| Two concurrent requests with same key | One logical operation, zero duplicates |
| Two different keys for same order | Business invariant blocks out-of-contract charge |
| Same key after SUCCEEDED | Returns authorized status, executes nothing further |
| Same key while IN_PROGRESS | Spawns no second uncoordinated executor |
| Provider returns 429/503 | Bounded retry with jitter/deadline |
| Provider returns 403 | No admin fallback |
| Unique constraint conflict | Never forces insert under another key |
| Outbox publishes event twice | Consumer creates no duplicate downstream effect |
| Worker crashes after external effect | Reconcile/stable provider key |
| Duplicate webhook event | No double fulfillment/notification outside contract |
| Valid webhook with wrong account/amount | Not mapped to another order |
| Out-of-order events | No illegal state regression |
| User role revoked while job queued | Follows recheck/grant contract, no escalation |
| Worker lease expired | Stale worker cannot overwrite DB/out-of-control effects |
| Two distinct valid partial refunds | Permitted if within balance and approved |
| Refund R1 retried | Deducts no extra refundable balance |
| Inventory reserve retried | Deducts no stock a second time |
| Inventory reserved by two competing orders | Zero overselling |
| Inventory release retried | Never restores stock twice |
| Upload complete retried | Single logical file record and ACL |
| Idempotency cache expires | No dangerous effect from stale replay |
| Error logging | No leaked raw keys, tokens, or sensitive responses |
| Normal happy path | Completes properly, not blocked by dedup |

### Test construction notes

**Asserting `HTTP 200/409/500` alone is insufficient.** Inspect:

- Operation row counts and states.
- Provider intents/captures/refunds in sandbox.
- Grant or inventory reservation counts.
- Outbox/inbox rows and emitted events.
- Job/executor claims and attempt history.
- File/export objects and ACLs.
- Notification sandbox, webhook redeliveries, and audit.
- Response data scoping per tenant/actor.
- States needing reconciliation post-fault injection.

## 42. Gherkin: testing idempotent mutations

```gherkin
Scenario: Retrying the same intent does not duplicate payment
  Given user A is authorized to pay order O1 in tenant A
  And payment operation OP1 has key K1 and intent fingerprint F1
  When A resends the same payment request with key K1 multiple times
  Then the system binds all retries to OP1
  And creates no extra business payment outside the contract

Scenario: Same key with different payload is rejected
  Given key K1 is reserved for order O1 with amount 149900
  When caller uses K1 for order O2 or a different amount
  Then the system detects a fingerprint/scope conflict
  And creates no new charge and leaks no O1 result unlawfully

Scenario: Timeout after provider commit triggers reconciliation
  Given the provider created a payment intent for OP1
  And the provider response was lost on the network
  When the worker or client retries OP1
  Then the system does not assume the prior attempt failed
  And uses stable references or provider idempotency to reconcile
  And creates no second logical payment outside the contract

Scenario: Two concurrent requests reserve only one operation
  Given no operation exists for tenant A/action payment.create/key K1
  When two valid requests with key K1 run concurrently
  Then unique constraints and transactions guarantee one reservation
  And the other request receives the existing operation's status

Scenario: Idempotency key does not leak results
  Given operation OP1 belongs to tenant A with sensitive outcomes
  And caller B in tenant B knows key K1
  When B attempts to retry or query OP1
  Then B receives no unauthorized metadata/response for OP1
  And the system causes no side effects on OP1 under B's identity

Scenario: Retrying refund does not refund twice
  Given refund operation R1 refunded 200000 on payment P1
  When R1 is retried due to timeout
  Then no new refund operation is created
  And total refunded on P1 does not increase from R1 retries

Scenario: Two independent refunds obey aggregate limit
  Given payment P1 has refundable amount 100000
  When R1 and R2 both request 80000 in separate operations
  Then the system does not reserve beyond the refundable amount
  And the operation lacking balance is validly rejected or queued

Scenario: Replayed event creates no duplicate shipment
  Given event E triggered valid fulfillment for order O1
  When the broker redelivers E
  Then the consumer recognizes the event/operation was already processed
  And creates no duplicate fulfillment outside the contract

Scenario: Policy timeout never opens permissions
  Given the PDP cannot verify permission role.grant
  When the actor retries the role grant request with the same key
  Then no new role is granted
  And the service never falls back to admin credentials

Scenario: Stale-version approval never pays new amount
  Given invoice I1 was approved at version 10 for amount 100000
  And I1 was updated to version 11 and amount 900000
  When the worker retries executing version 10 approval
  Then the system does not disburse 900000
  And reports conflict or requires re-approval per policy

Scenario: File upload complete creates no second record
  Given upload U1 already created logical file F1
  When client resends complete U1 after timeout
  Then the system creates no duplicate file/grant outside contract
  And returns F1 details only if caller remains authorized
```

## 43. Fault injection: testing exact failure windows

A credible test suite should **inject faults at inter-system boundaries** rather than merely throwing HTTP `500` before processing.

```text
A. Before committing operation reservation.
B. After reservation commit, before scheduling worker.
C. Two same-key requests hitting DB simultaneously.
D. After claim, before external provider call.
E. Provider commits, then drops response.
F. Worker receives provider result, crashes before local commit.
G. Gateway times out while downstream continues.
H. DB commits state, then HTTP response drops.
I. Outbox publishes, then crashes before marking published.
J. Consumer sends email, crashes before ack.
K. Worker A lease expires, Worker B re-claims, A resumes.
L. Approval revoked or resource version changed between check/use.
M. Idempotency TTL expires, old message replayed.
N. Two tenants reuse identical idempotency key string.
O. Token expires between attempts.
P. Provider returns unknown/pending while success webhook arrives later.
Q. Validly signed event arrives duplicated or out of order.
R. Policy service times out / INDETERMINATE.
S. Cached result contains expired signed URL/token.
```

### Answer for every scenario

1. **How many business operations** were created?
2. **How many external side effects** were verified?
3. What state is the operation in: IN_PROGRESS, UNKNOWN, SUCCEEDED...?
4. Who is permitted to retry/poll status/cancel/reconcile?
5. Could side effects occur **in another tenant**?
6. Did any response make unproven promises?
7. Is there recovery or manual review?
8. Can audit/traces link all attempts to the same operation?

When testing payments, refunds, or sensitive exports, use **controlled sandboxes and fault injection**; never intentionally trigger real production side effects.

## 44. Sample ADR: idempotency for payments and fulfillment

```text
Title:
  Durable idempotency and reconciliation for payment mutations.

Context:
  Checkout API, gateway, SDK, and workers all perform retries.
  Providers may commit before HTTP responses arrive.
  Fulfillment consumers receive duplicate events.

Security invariants:
  - One business payment intent is never double-charged on retries.
  - Callers cannot access another tenant's results despite knowing the key.
  - Amount/currency/provider account never shift inside an operation.
  - Authorization must hold at creation and execution per contract.
  - Webhooks/replays never duplicate fulfillment.
  - UNKNOWN never auto-transitions to FAILED_NOT_EXECUTED.

Decision:
  - Use durable operationId scoped by owner, tenant, action,
    resource, and immutable request fingerprint.
  - Unique constraints reserve scoped idempotency keys.
  - Conditional state transitions/claims coordinate concurrent workers.
  - Separate request/attempt identities from business operations.
  - Only the provider executor issues external calls with a stable key.
  - Enforce deadlines, bounded retries/backoff/jitter, and budgets.
  - Handle provider timeouts via UNKNOWN/reconciliation.
  - Persist business commits + outbox in local transactions.
  - Consumers use inboxes/state transitions against redelivery.
  - Status/result queries authorize the caller every time.
  - Document idempotency retention and provider key lifetimes.
  - Audit attempts/operations separately without raw PII/tokens.

Alternatives:
  A. Retry POST with a new UUID each time.
  B. In-memory request-key cache only.
  C. Durable operations + DB constraints + provider contracts
     + outbox/inbox + reconciliation.

Chosen:
  C, because A risks double charges and B loses state on restarts
  and fails across replicas.

Tradeoffs:
  Adds operation stores, migrations, workers, reconciliation,
  version/lease state, and fault-injection tests.
  May increase latency to final outcome.
  In return, lowers duplicate effects and clarifies UNKNOWN state.

Residual risks:
  If a provider lacks idempotency or reliable lookup,
  a duplicate-effect window may remain; requires bounded attempts,
  manual review, and remediation runbooks.

Acceptance:
  Lost response after provider commit never double-charges.
  Concurrent same-key requests reserve one operation.
  Same key/different intent triggers conflict.
  Cross-tenant key reuse leaks zero outcomes.
  Duplicate/out-of-order events never double-fulfill.
  Revoked permissions and policy failures never open access.
```

Production ADRs must record **owners per invariant, measured timeout values, actual provider contracts, idempotency TTLs, manual override authorities, and concrete reconciliation procedures**. Never copy illustrative technical values without verification.

## 45. Controlled rollout roadmap

### Step 1 — Inventory mutations and side effects

List endpoints, RPCs, queues/workers, events, webhooks, storage, and partners that change state. Flag **irreversible or high-cost** effects.

### Step 2 — Define business operation identity

How does clicking "pay order" differ from an HTTP attempt? When are two identical payloads one intent vs two valid intents? Document per domain.

### Step 3 — Write security invariants

Examples:

- Never charge twice on retry.
- Never refund above captured amount.
- Never deduct inventory twice for one reservation.
- Never grant roles after approval revocation.
- Never leak Operation A through Tenant B's matching key.

### Step 4 — Design scope and fingerprints

Bind tenant/owner/action/resource to the key, freeze meaningful payload fields, and handle mismatches and key TTLs. Never use keys as credentials.

### Step 5 — Implement a durable operation store

Use unique constraints, transactions/conditional updates, and state machines. Never rely on in-memory mutexes or non-atomic Redis GET–SET across replicas.

### Step 6 — Establish external effect ownership

Separate reserving operations from calling providers. Use durable stateful jobs, claim/version/fencing where suitable, and stable external operation references.

### Step 7 — Design retries and UNKNOWN

Classify transient/permanent/security errors. Enforce bounded attempts, deadlines, jitter, retry budgets, reconciliation, and manual review.

### Step 8 — Protect downstream events

Write outboxes inside transactions; apply inboxes/dedup/conditional state at consumers; never treat broker guarantees as external provider guarantees.

### Step 9 — Narrow privileges

Check authorization on operation creation, job execution, and result reads per contract. Separate IAM/DB roles across payment, notification, fulfillment, and support.

### Step 10 — Test concurrency and crashes

Inject duplicate requests, lost responses post-commit, worker replays, stale leases, cross-tenant key collisions, policy failures, and post-TTL replays.

### Step 11 — Rollout/migration

Older clients may omit keys; design adoption strategies (server-side intents, operation creation, or API versions) and avoid enabling non-idempotent retries prematurely. Monitor conflict/duplicate/UNKNOWN rates.

### Step 12 — Operate and review

Measure reconciliation backlogs, TTL/replay windows, attempts per operation, external effects per operation, and business invariants. Review idempotency contracts on every provider/API upgrade.

## 46. Common misconceptions

**"Idempotent means the handler runs only once."** Handlers may run multiple times; what matters is not duplicating business effects outside the contract.

**"Having an idempotency key is enough."** Keys also need scope, fingerprints, durable storage, concurrency control, expiry, and authorization.

**"Unguessable UUIDs guarantee authorization."** No. Idempotency keys are not licenses to view or execute operations.

**"Hashing raw JSON solves everything."** Canonicalize semantic fields from authoritative sources. Whitespace, key ordering, and server-side values make raw hashing brittle.

**"Same amount means same transaction."** Two valid purchase intents can share amounts. Use business operation identities.

**"Retries should generate fresh UUIDs to avoid key collisions."** That turns retries into new operations and multiplies side effects.

**"HTTP 500/504 means the transaction rolled back."** Providers or downstream systems may have completed effects despite lost responses.

**"A DB transaction rolls back emails/HTTP calls too."** No: local transactions never cover external providers.

**"Outboxes guarantee zero duplicate events."** Publishers can republish; consumers need idempotency.

**"Broker exactly-once means email/payment exactly-once."** Guarantees stay within the broker's defined boundary, not external systems.

**"Distributed locks guarantee only one worker runs."** Expired leases/stale workers can resume; enforce fencing at destinations or provider idempotency.

**"No duplicate keys means no overselling."** Two orders with different keys still race over inventory; atomic invariants are required.

**"Retrying DELETE is always safe in any code."** Primary resource state may be idempotent while notifications, file cleanup, and policies still need guards.

**"Matching key means return the cached response to any caller."** Can leak another tenant's results, tokens, or expired signed URLs.

**"On PDP timeout, retry as admin."** That is fail-open/escalation; without PERMIT, never run sensitive mutations.

**"Any FAILED state means no effect occurred."** Distinguish transport failures, unknown provider states, and verified business failures.

**"Storing keys for 24 hours stops all future replays."** Late replays still happen; align retention, business invariants, and expirations.

**"Deduping eventId handles ordering."** Valid stale events can still corrupt state without state machines and versions.

**"Idempotent means zero auxiliary side effects on retry."** Logs/metrics may repeat; clarify **business effects** and control other side effects.

**"A 200 response proves current permission."** If cached from an old operation, verify current view rights and return permitted projections.

## 47. Scenario exercises

### Scenario A — Payment after lost response

Provider committed the intent yet timed out. Client retries with a new key.

*Task:* draw the timeline and state machine, pick a stable operationId, design provider lookup/UNKNOWN strategy, and test zero double charges.

### Scenario B — Two parallel same-key requests

API runs 8 replicas. Two requests with identical key/payload simultaneously `SELECT` missing, then both create payments.

*Task:* fix via unique constraint/transaction, explaining why in-memory maps and check-then-insert fail.

### Scenario C — Key collision across tenants

Tenants A and B both send `Idempotency-Key: checkout-1`, and the backend caches solely by key string.

*Task:* design namespace, fingerprint, read-time authorization, and negative tests against cross-tenant leaks.

### Scenario D — Same key, changed amount

A client sends a 200,000 VND refund with key R1, then retries with 300,000 VND under the same key after timeout.

*Task:* define conflict logic, preserve immutable intent, prevent extra refunds, and explain how to submit a valid new refund.

### Scenario E — Two competing refunds

Payment has 100,000 VND refundable; two separate refund operations simultaneously request 80,000 each.

*Task:* design atomic reservations and aggregate amount invariant, test concurrent writes, and handle stuck reservations.

### Scenario F — Outbox publisher crash

DB committed payment status + outbox; publisher sent event then crashed before marking published. Consumer creates shipments on receipt.

*Task:* design inbox, shipment operation ID, and atomic state transitions; note risks with external shipping APIs.

### Scenario G — Email sent before worker crash

Email provider succeeded, worker crashed before saving completion. Queue redelivers.

*Task:* identify the crash window, evaluate provider idempotency/reconciliation, and weigh duplicate tolerance vs risk-limiting workflows.

### Scenario H — Revoked grant

User requested read access; grant was later revoked. An old retried job reuses the same key and re-applies the grant.

*Task:* design revocation states, execution-time permissions / durable grant models, and prevent replay from resurrecting out-of-contract access.

### Scenario I — Upload complete twice

Multipart upload completed yet client lost the response. The second attempt creates a new file record and emits two notifications.

*Task:* design upload operation states, manifest/checksum, private object keys, unique file records, and idempotent events.

### Scenario J — Stale lease

Worker A paused, lease expired, and B claimed it. A resumes and calls the provider.

*Task:* identify distributed lock limits, propose DB fencing, provider idempotency, and UNKNOWN handling.

### Scenario K — Expired key TTL

A payment event from three days ago replays after local and provider idempotency caches expired.

*Task:* design retention, tombstones/references, business invariants, and replay/manual review policies.

### Scenario L — GET causing side effects

`GET /receipt` checks a receipt while also capturing payment; browser prefetch and gateway retries hit GET.

*Task:* separate safe reads from mutations, design payment operations/authorization, and test prefetch safety.

### Scenario M — Version-bound approval

Invoice approved at version V; requester raises amount before worker executes. Worker checks only `approved=true`.

*Task:* bind approvals to versions/fingerprints, SoD, conditional updates, and execution-time idempotency.

### Scenario N — One operation, multiple side effects

`shareDocument` writes a grant, sends email, generates a signed URL, and updates an index. Handler times out after email.

*Task:* classify primary/secondary effects, transactional outbox, email duplicate risk, signed URL TTL, and data minimization.

## 48. Pre-deployment idempotency review checklist

1. Is the **business operation** defined independently of HTTP requests/messages?
2. Does the system distinguish retrying one intent from two valid new intents?
3. Does the operation have a durable ID scoped clearly by tenant/principal/action/resource?
4. Does the idempotency key stay stable across attempts rather than regenerating on timeouts?
5. Is same-key with different intent fingerprint rejected instead of running the new effect?
6. Does the fingerprint source semantic fields authoritatively rather than trusting self-asserted amounts/tenants?
7. Is there a unique constraint or atomic reservation mechanism at the source of truth?
8. Can concurrent requests across multiple replicas spawn two operations?
9. Do operation states distinguish RESERVED, IN_PROGRESS, UNKNOWN, SUCCEEDED, and FAILED?
10. Do transitions enforce versions/conditional updates/claim ownership?
11. Can a stale-lease worker still write or emit out-of-contract effects?
12. Do external effects use provider idempotency or reliable reconciliation?
13. On provider timeout, do we avoid assuming "never happened" and issuing a new key?
14. Is retry ownership clearly defined across client/gateway/service/SDK/workers?
15. Are deadlines, max attempts, jitter, backoff, and retry budgets configured?
16. Can retrying an operation emit out-of-contract notifications, audits, or events?
17. Are DB mutations and outbox events committed atomically where required?
18. Do consumers handle redelivery via inboxes/state machines/unique constraints?
19. Can duplicate or out-of-order events regress state or trigger double fulfillment?
20. Do webhooks verify signatures/sources, accounts, amounts/currencies, and local mappings?
21. Is idempotency ever mistaken for proof of authorization?
22. Do status/result reads verify current caller and tenant/object scope?
23. Could cached results replay expired tokens, PII, or signed URLs?
24. Are permissions revoked between enqueue and execution handled per contract?
25. Do policy timeouts/INDETERMINATE avoid mutations and admin fallbacks?
26. Are additional business invariants enforced across competing distinct operations on shared resources?
27. Do refunds enforce aggregate refundable caps rather than duplicate keys alone?
28. Do inventory reserve/release operations prevent double deductions/restores and overselling?
29. Are approvals bound to version/amount/recipient rather than mutable flags?
30. Do file uploads/completes and exports use logical operation IDs and private output lifecycles?
31. Do key retention/expiry match replay windows, provider TTLs, and transaction obligations?
32. Are expired-key behavior and cross-tenant collisions defined?
33. Do audit/metrics link attempts to operations without logging secrets/raw responses?
34. Has fault injection tested **crashes after external commit, before response/ack**?
35. Do negative tests inspect real side effects in DB, queues, storage, and provider sandboxes?
36. Does the ADR document the **exact scope of idempotency guarantees**, trade-offs, and residual risks?

## Key takeaways

- **Mutation idempotency** means **repeating the same intent does not duplicate business effects outside the contract**, not claiming code runs only once.
- **Timeouts are not rollbacks.** A request may already have executed at the server or provider even when the caller gets an error.
- **Use business operation IDs, not just request IDs.** Keys must be stable, namespaced/scoped, fingerprinted, and retained appropriately.
- **Use authoritative state sources** with unique constraints, transactions, conditional updates, and state machines to handle concurrent retries.
- **External side effects need provider idempotency or reconciliation.** Local DBs cannot roll back disbursed funds or sent emails.
- **Outboxes/inboxes coordinate workflows without magically creating global exactly-once**; queues, workers, and webhooks can still duplicate or reorder.
- **Idempotency does not replace authorization.** Verify who may create, execute, and view operations; matching keys never authorize cross-tenant access.
- **Business invariants and idempotency complement each other.** Deduplicating one reservation does not stop two separate orders from overselling.
- **Fail securely:** when lacking authorization, state/version changed, or provider outcome is unknown, never drop predicates, fall back to admin, or guess success/failure.
- **Evidence must come from side-effect and failure-injection tests**, not HTTP status codes or an "already processed" log line.

When reviewing any mutating operation, ask: **"If this request arrives twice concurrently, again three days later, and once more from a worker after the provider committed yet dropped the response, can the system still distinguish identical intent, who remains authorized, and what effects truly occurred?"** A sound integrity design answers through **operation contracts, state machines, scoped authorization, data constraints, reconciliation, and negative tests**, not merely adding an `Idempotency-Key` header.
