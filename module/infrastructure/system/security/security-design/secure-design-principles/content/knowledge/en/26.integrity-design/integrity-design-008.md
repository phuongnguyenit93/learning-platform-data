# Preventing Command Replay

## Learning objectives

After this lesson, you can:

1. Identify **command replay**: the same intent/command re-executed against policy via APIs, message brokers, webhooks, job workers, or already-authenticated connections.
2. Distinguish **authentication, integrity, freshness, authorization, idempotency, deduplication, and exactly-once processing**; understand which layer mitigates which threat.
3. Design a **command envelope** carrying origin identity, scope, operation, idempotency key/command ID, expiration, and business state references.
4. Select controls per threat model: **nonces, timestamps/replay windows, sequence numbers, state machines, unique constraints, conditional updates, transactional inboxes/outboxes, fencing tokens**, and signature/MAC verification.
5. Handle concurrent requests, retries after timeout, worker crashes, webhook redeliveries, broker rebalancing, and external side effects **without unintended duplicate execution**.
6. Enforce **AuthN/AuthZ at the execution point**, binding tenant, actor, resource, and command payload; never letting idempotency keys replace permission proof.
7. Test replayed commands before/after completion, mid-execution, post-expiration, across principals, and across channels; write ADRs and pre-deployment checklists.

## 1. Scenario: one valid request executed three times

A SaaS platform managing payments and documents exposes an API:

```http
POST /api/invoices/inv-901/refund HTTP/1.1
Host: billing.example.invalid
Authorization: Bearer <VALID_ACCESS_TOKEN>
Content-Type: application/json

{"amountMinor":500000,"currency":"VND","reason":"approved"}
```

The user is authorized to refund, and the server completes the operation. However, the response drops due to a timeout. The client retries; meanwhile a reverse proxy retries upon seeing the upstream connection drop, and a worker processes the refund event again after broker redelivery.

If every arrival calls the provider to create a new refund, the buyer can receive **three refunds** when business intent was only one.

Another scenario: an adversary can read a validly signed request yet cannot tamper with its payload. They capture the request and **resend the exact same request** repeatedly. Signatures or TLS remain valid because the issue is not modified bytes, but **an old message accepted as a fresh command**.

The design question to answer:

> **A command is a business intent with an identity and lifecycle. When the same intent arrives repeatedly, the system must recognize it and produce only the side effects permitted by policy — even under concurrency, retries, crashes, or channel switches.**

This is an **integrity design** principle: protecting correctness of state and business outcomes, not just wire bytes.

## 2. What is replay? Do not confuse it with legitimate retries

**Replay** occurs when an old command, message, or authorization proof is resent or re-executed. Replay can originate from:

- An adversary deliberately replaying a captured request.
- SDKs/mobile apps retrying after timeouts or flaky networks.
- Reverse proxies, gateways, or client libraries automatically retrying.
- Message brokers providing **at-least-once delivery** and redelivering after crashes/rebalances.
- Webhook providers resending notifications before receiving ACK.
- Users double-clicking, submitting from two tabs, or refreshing the browser.
- Schedulers firing the same job during leader failover.
- Event replays/backfills or restores from stale snapshots.
- TLS 1.3 **0-RTT early data** when an application accepts replay-prone early data.

**Retries themselves are not malicious.** Distributed systems must tolerate retries for resilience. Good designs let **requests for the same intent** repeat without duplicating side effects while letting **valid new intents** run normally.

### 2.1. Three distinct questions

| Question | Typical controls | Does not solve alone |
| --- | --- | --- |
| Who sent the command, were bytes altered? | TLS/mTLS, tokens, digital signatures, HMAC/MAC | Whether the command was already used |
| Is this command still fresh/validly issued? | Nonces, timestamps, sequences, expiry, replay caches | Whether business side effects committed |
| Could the same business intent run twice? | Idempotency ledgers, state machines, transactions, provider idempotency | Whether caller holds resource rights |

**Never treat HMAC as complete anti-replay proof:** a valid HMAC stays equally valid when replayed verbatim unless the system checks nonces/timestamps/sequences or processed state.

### 2.2. Valid retries and replays depend on business semantics

A `SetDocumentStatus("reviewed")` command is safer to rerun than `ChargeCard(500000)`. Never assume every `PUT` is idempotent, every `POST` is non-idempotent, or vice versa: **handler semantics and actual side effects** decide.

```text
SetBalance(100)       repeated runs may keep value 100
AddToBalance(100)     repeated runs may add multiple times
SendWelcomeEmail      repeated runs may send multiple emails
ApproveRefund(id)     must check state, permissions, and provider side effects
IssueAccessGrant      repeated runs may mint multiple grants with shifting TTLs
```

Even seemingly idempotent value-setting operations can still resend **emails, audit alerts, or webhooks** if handlers fail to manage side effects coherently.

## 3. Threat model of command replay

### 3.1. Assets to protect

| Asset | What replay can cause | Business invariant |
| --- | --- | --- |
| Payments/refunds | Multiple charges/refunds | One approved refund intent → at most one provider refund |
| Invoices | Duplicate invoices/exports | One transaction/event → one logical invoice |
| Accounts/permissions | Re-granting revoked access, duplicate grants | Grants issued only if current policy/state permits |
| Document signing | Re-signing after cancel or version bump | Sign only active version/approval |
| Vouchers/reward points | Double crediting or multiple redemptions | One entitlement consumed at most once |
| Orders | Duplicate orders on user retry | One checkout intent → one order |
| Notifications | Duplicate sends or spam | Delivery counts obey delivery policy |
| Jobs/exports | Re-exporting data post-revocation | Job/permission/resource scope remains valid |
| Audit/change logs | Duplicate/missing events or broken traceability | Separate attempts, decisions, and business outcomes |

### 3.2. Adversary capabilities and assumptions

Assume adversaries can:

1. Replay valid HTTP requests or previously provider-signed webhooks.
2. Guess or know `orderId`, `eventId`, `jobId`.
3. Hold valid personal tokens without rights in another tenant.
4. Compromise a workload allowed to publish to an internal topic.
5. Send two identical requests concurrently across two connections or regions.
6. Attempt reusing the **same idempotency key for a different payload** to confuse commands.
7. Wait for dedup TTL expiration and replay old commands.
8. Exploit worker crashes **after side effects but before ACK**.
9. Exploit role/ACL changes occurring between enqueue and execution.

Never assume attackers must break TLS. A TLS-protected, validly authenticated request can still produce **wrong outcomes** without replay and authorization defenses.

### 3.3. Taxonomy of replays

| Type | Example | Design question |
| --- | --- | --- |
| **Exact replay** | Identical token, body, command ID | Was this command already seen/committed? |
| **Concurrent duplicate** | Two requests arrive before first commits | Is dedup atomic and unique? |
| **Delayed replay** | Old command after days/weeks | How do TTL, state, sequences, and business invariants hold? |
| **Cross-tenant replay** | Tenant A event injected into Tenant B context | Are identity/tenant/resource bound by policy? |
| **Cross-operation replay** | Token for `read` used to `approve` | Are audience/action/purpose bound? |
| **Cross-channel replay** | HTTP command re-submitted via queue/CLI | Do both enforce the same owner policy and logical command ID? |
| **External duplicate** | Provider charged yet DB failed to persist response | Is there provider idempotency and reconciliation? |
| **Stale authorization** | Command approved before ACL/revocation changed | At what instant is permission evaluated, and how does revocation act? |

## 4. Command model: byte copies differ from business intent

Commands should carry **business-meaningful identity** instead of being transient HTTP envelopes:

```json
{
  "commandType": "refund.execute.v1",
  "commandId": "cmd-3b7f",
  "idempotencyKey": "idem-9a02",
  "resourceId": "refund-271",
  "amountMinor": 500000,
  "currency": "VND",
  "requestedAt": "2026-12-03T04:00:00Z",
  "expiresAt": "2026-12-03T04:10:00Z"
}
```

In real systems, attributes like **actor, tenant, workload identity, role, and approval** must come from verified sources — never accept self-asserted `tenantId: "tenant-A"` or `role: "admin"` strings from callers as authority proof.

### 4.1. Three commonly distinct IDs

- **Request ID / correlation ID:** links logs and traces; may change per retry. Should not generally drive dedup.
- **Command ID / idempotency key:** identifies **one intent**; retries of the same intent reuse the key per contract.
- **Resource ID / business operation ID:** identifies the object or business activity (`refundId`, `orderId`, `paymentAttemptId`); needs DB/provider invariants if business demands at-most-one effect.

Minting a fresh UUID **server-side per retry** fails to recognize two requests representing one client intent. Conversely, reusing one key across two distinct valid intents drops the second command.

### 4.2. Fields to bind into a command

| Attribute | Purpose | Verification source/point |
| --- | --- | --- |
| `commandId` / idempotency key | Recognizes logical intent | Caller/issuer per protocol; stored server-side |
| `action` / command type | Prevents cross-action key reuse | Server route/command handler, enum validation |
| `principal/workload` | Prevents cross-caller replay | Verified AuthN context |
| `tenantId` / business scope | Prevents cross-tenant key use | Verified membership/grant + resource owner |
| `resourceId` | Prevents object substitution | Server lookup + AuthZ |
| Payload digest | Prevents key reuse with altered payload | Canonicalization or contracted serialization |
| Timestamp / expiry | Bounds command or token age | Trusted verifier/clock policy |
| Nonce/sequence | Detects prior use or ordering | Server-owned replay store/sequence policy |
| Policy/grant reference | Verifies timely authority | Issuer and owning service |

**An idempotency key is not a bearer authorization token.** It groups repeated requests; it does not prove who is allowed to run an operation.

### 4.3. Never accept self-asserted "already processed" flags

Fields like `alreadyProcessed`, `approvedByAdmin`, `isDuplicate`, or `executorRole` in JSON requests/messages are untrusted input. Dedup state, approvals, and execution outcomes must come from **protected server-side state** or verifiable evidence.

## 5. Idempotency, deduplication, replay protection, and exactly-once

### 5.1. Business-layer idempotency

An operation is **idempotent per contract** when repeating the same logical request yields permitted outcomes equivalent to running once (potentially returning the prior result). It does not require "executing one line of code literally once"; multiple attempts may run without **creating extra unauthorized side effects**.

### 5.2. Deduplication

Dedup uses an identity like `commandId` to detect previously processed messages/requests. Keeping keys only in one process's memory fails across processes or restarts. Important side effects require **shared, durable, atomically checked** storage.

### 5.3. Freshness / anti-replay

Freshness uses timestamps, nonces, or sequences to reject stale evidence past allowed ages/windows. Yet a **brand-new** request can still duplicate business effects if a client sends a fresh command ID for an old business intent.

### 5.4. Exactly-once is usually scoped

"Exactly-once delivery" or "exactly-once processing" in brokers/stream engines carries **specific scope definitions**, such as state updates and output records inside one engine/transaction boundary. It **does not guarantee** external HTTP calls to payment providers or outgoing emails happen once.

Distinguish:

- **At-most-once:** no retries, commands may drop.
- **At-least-once:** retries until delivered, duplicates possible; consumers must handle duplicates.
- **Effectively-once business outcome:** despite multiple deliveries/attempts, business state prevents unauthorized repeat effects.

**Never promise end-to-end exactly-once across systems not sharing one transaction.** Instead, design end-to-end idempotency keys, persistent state, outboxes/inboxes, provider-side dedup, and reconciliation.

### 5.5. Business invariants matter more than cache keys

For example, an invoice must never be refunded beyond the paid amount. An API correctly enforcing idempotency keys could still permit a second refund under a different key, exceeding the cap.

Enforce both simultaneously:

```text
same idempotency key + same canonical command
  → same logical result (no new side effects)

different key + same invoice/refund eligibility
  → verify balance, approval, state, and business invariants
```

## 6. Replay timeline analysis

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Idempotency Store/DB
    participant P as Provider

    C->>A: POST refund + idem-key K
    A->>D: Claim K with scope/payload
    D-->>A: NEW
    A->>P: Execute refund with provider key Kp
    P-->>A: Success
    A->>D: Commit business outcome + result
    A--xC: Response lost due to timeout
    C->>A: Retry same key K, same command
    A->>D: Lookup K + verify scope/payload
    D-->>A: COMPLETED + result
    A-->>C: Return logical outcome, no new refund call
```

This is the **ideal flow**; also account for when the provider succeeded yet **API/DB crashed before persisting the outcome**. Without provider-side idempotency or query/reconciliation, you cannot safely determine whether retrying the external call is safe.

### 6.1. Two concurrent requests

```text
Request A: SELECT idempotency_key K → not found
Request B: SELECT idempotency_key K → not found
Request A: charge()
Request B: charge()
```

Unconstrained `SELECT then INSERT` permits races. Enforce **unique indexes/atomic claims or locks** in shared storage, not cache checks alone.

### 6.2. Worker crash after side effects

```text
Consumer receives event E → calls provider successfully
             ↓
          Worker crashes
             ↓
Broker never got ACK, so redelivers E
             ↓
Consumer reprocesses E
```

You cannot fix this by ACKing "earlier": ACKing before calling the provider **loses commands** on crash. Use outcome state models, provider idempotency, and reconciliation.

### 6.3. Replay after dedup data expires

If keys live only 24 hours while refund rights and business state remain open, replaying a request on day two can trigger a new refund. Dedup TTL must align with **replay windows and business rules**, backed by permanent/long-lived invariants where needed.

## 7. Selecting anti-replay controls by use case

| Use case | Primary control | Supporting controls |
| --- | --- | --- |
| Order-creation API | Actor/tenant-scoped idempotency key + unique record | Business order ID, outcome cache, TTL |
| Payment/refund | Local ledger + provider idempotency | Reconciliation, transactions/outbox, approval state |
| Signed webhook | HMAC/signature verification on raw bytes + timestamp | Durable event ID dedup, state/invariants |
| Message broker consumer | Inbox unique message/event ID + transaction | Outbox, retry/DLQ, idempotent handlers |
| Multi-instance job worker | Unique job state/lease/fencing | Grant scope/expiry, conditional transitions |
| State-mutating command | Optimistic locking/version | Operation permissions, transition policies |
| Ordered device/agent command | Monotonic sequence per device/principal | Signed context, epochs, expirations |
| Signed URL/capability | Scoped short TTL or one-time token | Atomic consume, recipient/action checks, audit |
| Admin operation | Authorization/approval/state constraints | Command ID, nonce/TTL, and audit |
| TLS 1.3 early data | Disable or reject 0-RTT on sensitive mutations | App-level idempotency/replay controls |

**There is no "one size fits all."** Unique nonces alone fail to guard multi-service side effects; idempotency keys do not replace webhook signatures; unique DB rows do not replace permission checks.

## 8. Designing an Idempotency Ledger in the database

For APIs with critical side effects, a ledger tracks whether a **logical command was received, is processing, completed, or has unknown outcome**, alongside scope and request identity.

### 8.1. Conceptual PostgreSQL schema

```sql
CREATE TABLE command_idempotency (
    tenant_id          text NOT NULL,
    principal_id       text NOT NULL,
    operation          text NOT NULL,
    idempotency_key    text NOT NULL,
    payload_sha256     bytea NOT NULL,
    status             text NOT NULL CHECK (
      status IN ('PROCESSING', 'COMPLETED', 'FAILED_FINAL', 'NEEDS_RECONCILIATION')
    ),
    business_resource_id text,
    result_body        jsonb,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    expires_at         timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, principal_id, operation, idempotency_key)
);

CREATE INDEX command_idempotency_expiry_idx
    ON command_idempotency (expires_at);
```

**Explanation:**

- The primary key prevents two records with the same **tenant + principal + operation + idempotency key** from committing concurrently.
- `payload_sha256` ensures the key represents the **same canonical command**, preventing key reuse with altered parameters; hashes never serve as AuthN proof.
- `status` distinguishes in-flight, completed, terminal failure, and **unknown external side effects**.
- `business_resource_id` links to the real order/refund/job without replacing domain invariants.
- `result_body` retains only outcomes **safe to replay**, omitting raw tokens/PII.
- `expires_at` reflects contracted dedup retention; **purging expired rows** must never undermine longer-lived business invariants.

With external providers, a row showing `status=PROCESSING` **does not prove no side effect happened**. Crashes can happen right after the provider succeeded.

### 8.2. Never use guessable idempotency keys as authorization

A key like `invoice-901` aids business identification, yet returning results solely because a caller knows the key leaks data. Every ledger lookup still requires authenticating principal and scope and verifying view permissions where applicable.

Clients can supply **opaque random idempotency keys** with enough entropy to prevent accidental collisions/guessing. Even strong keys are never bearer tokens; **AuthZ remains independent**.

### 8.3. Atomic claim operations

```sql
-- Inside an appropriate primary database transaction:
INSERT INTO command_idempotency (
    tenant_id, principal_id, operation,
    idempotency_key, payload_sha256,
    status, expires_at
)
VALUES (
    :verified_tenant_id, :verified_principal_id, :operation,
    :idempotency_key, :payload_hash,
    'PROCESSING', :expires_at
)
ON CONFLICT DO NOTHING;

-- If INSERT created a new row: this caller proceeds per workflow.
-- On conflict:
SELECT payload_sha256, status, result_body, business_resource_id
FROM command_idempotency
WHERE tenant_id = :verified_tenant_id
  AND principal_id = :verified_principal_id
  AND operation = :operation
  AND idempotency_key = :idempotency_key
FOR UPDATE;
```

Real implementations must branch on **inserted row counts**, row locks/transaction outcomes, and conflict policies; never execute all statements above assuming ownership blindly.

- Conflict + **mismatched hash**: reject, typically HTTP `409 Conflict` or contracted error.
- Conflict + `COMPLETED`: return stored logical result, checking current authorization if required.
- Conflict + `PROCESSING`: return "in progress" or bounded wait; **never start a second side effect**.
- Conflict + `FAILED_FINAL`: return terminal error/rejection; never arbitrarily convert the key into a new command.
- Conflict + `NEEDS_RECONCILIATION`: check provider/business state before retrying.

When two transactions race on the same unique key, the DB resolves contention per its semantics, potentially blocking. **Never rely on default isolation or auto-commit as race prevention**; verify duplicate paths in real integration tests.

### 8.4. DB-only operations: commit effect and ledger together

For example, placing an order that writes **solely** to the same primary DB:

```text
BEGIN TRANSACTION
  -> Require authenticated principal and current authorization
  -> Atomic claim idempotency key / lock existing ledger row
  -> If existing same command: return persisted result (post-policy)
  -> If new: validate business invariants and write Order
  -> Update ledger to COMPLETED with safe result
  -> COMMIT
END
```

If the transaction rolls back, both order and ledger completion roll back; on commit, both exist together. This eliminates the "created order yet forgot to save idempotency outcome" gap **within the same transaction**.

Never invoke email/payment providers **mid-DB-transaction** assuming provider effects roll back with the DB. External providers sit outside the transaction boundary and need separate handling.

### 8.5. Conditional domain invariant example

```sql
-- Example: consume a single-use voucher once, even across different keys.
UPDATE vouchers
SET status = 'redeemed',
    redeemed_by = :verified_actor_id,
    redeemed_at = now(),
    version = version + 1
WHERE voucher_id = :voucher_id
  AND tenant_id = :verified_tenant_id
  AND status = 'available'
RETURNING voucher_id, version;
```

Only one transaction transitions a voucher from `available` to `redeemed` under DB locking/isolation semantics; competing requests see **0 rows updated** and handle denial. Yet this **does not prove** the caller has redemption rights or owns the voucher — check AuthZ separately.

Additional conditions like budget caps spanning multiple rows or tables require transactions, constraints, or synchronization. A single conditional update cannot enforce cross-table invariants alone.

## 9. TypeScript example: stateful API idempotency

The example below defines a service **contract**. `commandLedger` and `orderRepository` are abstractions backed by transactions and unique constraints; this is not a copy-paste SDK.

```ts
type VerifiedPrincipal = Readonly<{
  actorId: string;
  tenantId: string;
}>;

type PlaceOrder = Readonly<{
  cartId: string;
  currency: "VND";
}>;

type PlaceOrderResult = Readonly<{
  orderId: string;
  status: "created";
}>;

type CommandClaim =
  | { kind: "CLAIMED"; claimId: string }
  | { kind: "COMPLETED"; result: PlaceOrderResult }
  | { kind: "PROCESSING" }
  | { kind: "CONFLICTING_PAYLOAD" }
  | { kind: "NEEDS_RECONCILIATION" };

async function placeOrderWithIdempotency(
  principal: VerifiedPrincipal,
  rawCartId: unknown,
  rawIdempotencyKey: unknown
): Promise<PlaceOrderResult | { status: "processing" }> {
  // 1. Validate input; principal originates solely from trusted AuthN middleware.
  const cartId = cartIdSchema.parse(rawCartId);
  const key = idempotencyKeySchema.parse(rawIdempotencyKey);

  // 2. AuthZ is independent of key/ledger.
  await cartPolicy.requireCanCheckout(principal, cartId);
  const command: PlaceOrder = {
    cartId,
    currency: "VND"
  };

  // 3. Canonical command hash must be deterministic per protocol.
  const payloadHash = hashCanonicalPlaceOrder(command);

  // 4. Claim must be atomic on durable storage and properly scoped.
  const claim: CommandClaim = await commandLedger.claim({
    tenantId: principal.tenantId,
    principalId: principal.actorId,
    operation: "order.place",
    idempotencyKey: key,
    payloadHash
  });

  switch (claim.kind) {
    case "CONFLICTING_PAYLOAD":
      throw new ConflictError("Key reused for different command");
    case "PROCESSING":
      return { status: "processing" };
    case "NEEDS_RECONCILIATION":
      throw new TemporarilyUnavailableError();
    case "COMPLETED":
      // Never return data if view permission was revoked.
      await orderPolicy.requireCanView(
        principal, claim.result.orderId
      );
      return claim.result;
    case "CLAIMED":
      // For DB-only operations, implementation must persist order + ledger
      // in the same transaction rather than splitting side effects.
      return await orderService.commitOrderAndResultAtomically({
        principal,
        command,
        claimId: claim.claimId
      });
  }
}
```

### 9.1. Constraints to address during real implementation

- `claim` and `commitOrderAndResultAtomically` **must not be two disconnected steps** without recovery protocols. If `claim` commits before order creation, a crashed worker leaves an orphaned `PROCESSING` row; leases/recovery and fencing are required.
- When `claim` runs and finishes inside **one DB-only transaction**, order creation and completion can share that transaction and row locks without needing a separate exclusive worker lease beforehand.
- `hashCanonicalPlaceOrder` must apply well-defined serialization/canonicalization. Differing JSON key orders, defaults, Unicode normalization, or number formatting can alter hashes for identical intents; conversely, omitting key fields merges distinct commands.
- Avoid putting raw PII payloads in logs/ledgers. Digests usually suffice to **detect mismatched key reuse**, though hashing low-entropy domains does not anonymize data.
- Enforce key length/format bounds against storage abuse; quotas/rate limits remain necessary.
- **Tenant and principal IDs must be verified**, never pulled directly from request bodies.

### 9.2. Idempotency responses and HTTP behavior

Contracts may specify:

| Situation | Sample response | Side effect |
| --- | --- | --- |
| Valid new request | `201 Created` or `202 Accepted` | Creates logical intent once |
| Same key, same payload, completed | Returns prior result/status | Creates no new side effects |
| Same key/payload, processing | `202`/`409` or status URL per contract | Creates no second side effect |
| Same key, different payload | `409 Conflict` | Does not execute new payload |
| Key past TTL | Per policy: reject stale, allow new intent, or check domain state | Never breaks invariants even after ledger cleanup |
| Unauthorized principal | `403` or policy response | Returns no out-of-scope result, executes nothing |
| Unknown whether provider ran | Pending reconciliation status | Never triggers duplicate external calls |

No single HTTP status code is mandated across all idempotent APIs; document clearly **whether retries create new effects and how clients should proceed**.

## 10. Outbox/Inbox: handling duplicates in asynchronous architectures

### 10.1. Transactional Outbox

When mutating business data and emitting events, committing DB yet failing to publish loses events; publishing first then rolling back DB leaves consumers acting on nonexistent state.

**Transactional Outbox** persists **business state + outbox event** inside the same DB transaction. An independent dispatcher publishes from the outbox, potentially duplicating deliveries; consumers deduplicate.

```mermaid
flowchart LR
    API["API + AuthZ"]
    DB[("Business DB")]
    OUT[("Outbox table<br/>same transaction")]
    DIS["Outbox dispatcher<br/>retryable"]
    BROKER["Message broker<br/>at-least-once"]
    WORK["Consumer"]
    IN[("Inbox + business state<br/>transactional dedup")]

    API -->|"Commit domain state"| DB
    API -->|"Commit event in same transaction"| OUT
    OUT -->|"Read pending"| DIS
    DIS -->|"Publish"| BROKER
    BROKER -->|"Redelivery possible"| WORK
    WORK -->|"Claim eventId + apply atomically"| IN
```

### 10.2. Transactional Inbox

Consumers can insert `eventId` into an inbox, update business state, and mark processed **within the same transaction** when all effects target the same DB:

```sql
CREATE TABLE consumer_inbox (
    consumer_name text NOT NULL,
    event_id      text NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

BEGIN;
INSERT INTO consumer_inbox (consumer_name, event_id)
VALUES (:consumer_name, :verified_event_id)
ON CONFLICT DO NOTHING;

-- If eventId already existed: skip domain update.
-- If insert succeeded: perform state transition in same transaction.
UPDATE invoice_projection
SET status = 'paid'
WHERE tenant_id = :verified_tenant
  AND invoice_id = :verified_invoice
  AND status = 'pending';
COMMIT;
```

**This is SQL pseudocode**: run `UPDATE` only if this transaction **actually inserted a new inbox row**, which isn't shown via an SQL `IF` here. Real code must inspect the insert outcome so duplicates skip updates. If the transaction fails, inbox insert and domain update roll back together.

### 10.3. Deduplicating per consumer and event identity

An event may run once **per consumer/use case**, not necessarily once across the entire broker. `consumer_name` namespaces the side effect. Never let Consumer B skip processing merely because Consumer A recorded `eventId` in a shared table lacking consumer separation.

Event IDs must come from trusted sources or be verified via producer identity + message schema. Letting untrusted actors submit arbitrary `eventId` values enables **suppression attacks**, blocking legitimate events carrying the same ID.

### 10.4. Dedup does not replace authorization on delayed events

Events arriving from an authenticated producer queue still require checking **resource/job/actor/grants** before side effects. If user permissions were revoked while queued, apply explicit rules: honor an approved snapshot or re-evaluate; never treat queue residency as eternal permission.

### 10.5. Broker exactly-once has boundaries

Transactional producers/consumers or broker dedup windows help, yet if a consumer calls external email/payment APIs, broker transactions never roll back those external calls. **Never label business outcomes "exactly-once" solely from a broker config flag.**

## 11. External side effects: refunds/payments/emails need state machines

Local DBs and standard payment providers share no atomic transaction. If an API calls a provider and times out or crashes, four cases exist:

1. Provider **never received** the request.
2. Provider received it yet **did not finish**.
3. Provider **completed**, yet the response dropped.
4. Provider returned a definitive error and **did not execute**.

Applications must never assume every timeout means the provider did nothing.

### 11.1. Explicit business states

```text
REQUESTED
  ↓ (approval + authorization)
APPROVED
  ↓ (durable attempt + provider idempotency key)
PROCESSING
  ├──> SUCCEEDED
  ├──> FAILED_FINAL
  └──> NEEDS_RECONCILIATION
           ├──> SUCCEEDED
           └──> FAILED_FINAL / retriable per policy
```

A `NEEDS_RECONCILIATION` state prevents the bug "timeout means uncharged, so retry with a fresh key." Retries must reuse the **same provider idempotency key** per contract after verifying provider scope/TTL.

### 11.2. Sample refund flow

```mermaid
sequenceDiagram
    participant API as Refund API
    participant DB as Local DB + Outbox
    participant W as Refund Worker
    participant P as Payment Provider

    API->>DB: Atomic: create approved refund intent + outbox
    DB-->>API: refundId + accepted status
    DB->>W: Outbox event (at-least-once)
    W->>DB: Claim refund attempt + durable provider key
    DB-->>W: May call provider
    W->>P: Refund with stable idempotency key
    P--xW: Timeout / response unknown
    W->>DB: Mark NEEDS_RECONCILIATION
    W->>P: Query/refetch outcome or retry SAME key if supported
    P-->>W: Existing refund result
    W->>DB: Idempotent final state update
```

### 11.3. Provider idempotency has limits

Every provider defines its own behavior:

- Key namespaced by merchant/account, endpoint, or operation?
- How long are keys retained? Can keys be reused post-retention?
- Does matching key with mismatched payload block or error?
- Does the provider offer query APIs by business reference/provider request ID?
- On timeout, is retrying with the **same key** safe?
- Can an already-succeeded refund be re-invoked via another endpoint?
- Do async/webhook events update final status?

Read the actual provider's contract; **never assume** infinite key retention or universal endpoint idempotency. Local business invariants and reconciliation remain essential in critical systems.

### 11.4. Never call providers inside long DB transactions

Holding DB transactions/row locks across network calls causes lock contention, timeouts, and deadlocks without pulling the provider into rollback. A better sequence is:

1. Commit local intent + outbox + stable provider idempotency key.
2. Worker claims attempt using appropriate lease/fencing.
3. Call provider outside the DB transaction.
4. Persist outcome via conditional state transition.
5. On ambiguous results, reconcile; never blindly "charge again" with a new key.

For emails, providers may **lack** end-to-end idempotency. Pick explicit semantics—tolerate rare duplicates vs risk missed sends—based on business impact, tracking provider message IDs to suppress where possible. Never promise "strictly one inbox delivery" solely from an inbox DB row.

### 11.5. Reconciling two sources of truth

A provider webhook may arrive before synchronous API responses return, or be redelivered. Cross-check:

- Local refund intent and approval.
- Provider transaction/reference and current status.
- Amount/currency/account/resource matching the intent.
- Idempotency key or stable business reference.
- State transition predicates and versions.
- Event signature, event ID, and replay window.

Never trust a webhook body merely saying `"status":"success"` without origin verification and business-resource binding.

## 12. Signatures, HMAC/MAC, and webhook anti-replay

Webhooks are one of the most common replay sources: providers routinely **redeliver events** until receiving a success ACK. A validly signed webhook does not mean it wasn't already processed.

### 12.1. Required defense layers

1. **TLS and server identity** on transport: protects requests per channel hop.
2. **Message authentication:** verify signature/MAC per provider docs using approved keys/trust stores.
3. **Freshness:** check timestamps/replay windows/nonces if supported by protocol.
4. **Durable event dedup:** store event IDs scoped by provider/account/consumer atomically.
5. **Business AuthZ/invariants:** is the event authorized for this object and valid in current state?
6. **Audit/retention:** record minimal outcomes without logging secrets or sensitive raw payloads.

### 12.2. Valid HMAC does not stop replay

Suppose a provider sends:

```text
timestamp: 1796270400
eventId: evt-501
body: {"refundId":"refund-271","status":"succeeded"}
signature: HMAC(secret, timestamp + "." + rawBody)
```

If an attacker replays the exact message inside the verifier's acceptance window, **HMAC remains valid**. Enforce replay windows/nonces or processed event IDs.

This is an **illustrative protocol**, not a specific vendor's wire format. In production, follow the exact vendor specification and algorithm without inventing string concatenations.

### 12.3. TypeScript example verifying HMAC on raw bytes

```ts
import { createHmac, timingSafeEqual } from "node:crypto";

type VerifiedWebhook = Readonly<{
  eventId: string;
  providerAccountId: string;
  occurredAtMs: number;
  refundId: string;
  status: "succeeded" | "failed";
}>;

function verifyWebhookMac(
  rawBody: Buffer,
  rawTimestamp: string,
  receivedSignatureHex: string,
  secret: Buffer
): void {
  // Illustrative protocol: HMAC-SHA256(timestamp + "." + raw body).
  if (!/^\d{10}$/.test(rawTimestamp)) {
    throw new UnauthorizedError();
  }
  if (!/^[a-f0-9]{64}$/i.test(receivedSignatureHex)) {
    throw new UnauthorizedError();
  }

  const signedBytes = Buffer.concat([
    Buffer.from(rawTimestamp + ".", "utf8"),
    rawBody
  ]);
  const expected = createHmac("sha256", secret)
    .update(signedBytes)
    .digest();
  const received = Buffer.from(receivedSignatureHex, "hex");

  // Check length first, then constant-time compare.
  if (
    received.length !== expected.length ||
    !timingSafeEqual(received, expected)
  ) {
    throw new UnauthorizedError();
  }
}

function requireFreshWebhookTimestamp(
  rawTimestamp: string,
  nowMs: number
): void {
  const timestampMs = Number(rawTimestamp) * 1000;
  const allowedSkewMs = 5 * 60 * 1000; // Illustrative value only.
  if (
    !Number.isSafeInteger(timestampMs) ||
    Math.abs(nowMs - timestampMs) > allowedSkewMs
  ) {
    throw new UnauthorizedError();
  }
}

async function receiveProviderWebhook(
  rawBody: Buffer,
  timestamp: string,
  signature: string
): Promise<void> {
  const signingSecret = await providerSecretStore.getCurrentWebhookKey();
  verifyWebhookMac(rawBody, timestamp, signature, signingSecret);
  requireFreshWebhookTimestamp(timestamp, Date.now());

  const event: VerifiedWebhook = webhookSchema.parse(
    JSON.parse(rawBody.toString("utf8"))
  );

  // processOnce uses unique event ID + transactional state transition.
  // Must bind provider account and refund ID to real merchant/tenant.
  await webhookInbox.processOnce({
    providerAccountId: event.providerAccountId,
    eventId: event.eventId,
    event
  });
}
```

**Important limitations of this example:**

- Regex `/^\d{10}$/` illustrates 10-digit timestamps only. Production code must match the protocol/provider **header format**, epoch precision, and exact canonical format.
- `timestamp` must be **bound inside the MAC**, never extracted outside the signature as freshness proof.
- Read **raw body bytes** under size limits; if JSON middleware reformats whitespace/key order before HMAC verification, valid signatures break or ambiguity arises.
- `getCurrentWebhookKey()` shows one key; real rotation may require key IDs or overlapping prior keys within approved windows, revoking trust promptly on expiry.
- `providerAccountId` sits inside the MACed payload yet still must belong to the **provider account verified for that key/issuer**; never let body fields select arbitrary tenant secrets.
- Never treat raw `eventId` as proof an event is unseen without an inbox + unique constraint.
- In Web/Express apps, configure webhook routes to preserve raw bytes before body parsers transform them, enforcing size bounds.

### 12.4. Do not redesign the provider's protocol

Providers may use asymmetric signatures, versioned headers, custom canonical JSON, or non-HMAC key rotation. **Prefer official SDKs or reputable libraries**, verifying format, issuer, key ID, timestamp, and event identity per provider docs.

### 12.5. Webhook ACK and processing outcomes

Once verified, receivers can **persist the verified event into a durable inbox/queue and ACK promptly** for async processing, or handle synchronously if appropriate. Key rules:

- **ACK after durable persistence**, to avoid dropping events on crash.
- Redeliveries never trigger duplicate side effects.
- Already-processed events ACK per contract without re-running business logic.
- Invalid signatures reject immediately without mutating state.
- When origin verifies yet durable storage fails, avoid ACKing "received" if future processing cannot be guaranteed.

## 13. Timestamps, nonces, and replay windows

Freshness mechanisms typically bound message age and require unique nonces/IDs within that window.

### 13.1. Timestamp-only does not stop replays within the window

If a server accepts timestamps ±5 minutes without tracking seen commands, attackers have **5 minutes** to replay requests repeatedly. Timestamps bound replay age; they **do not prove uniqueness**.

### 13.2. Nonces must be unique within the right scope

```text
replay_namespace =
  verified_issuer
  + verified_principal_or_device_id
  + intended_audience
  + operation_type

nonce_key =
  replay_namespace + nonce
```

Scope fields must come from verified context. Using one global `nonce` cache key lets caller A deliberately submit caller B's predictable nonce to deny B's commands (**nonce poisoning**).

For one-time commands, enforce **atomic consumption** via unique constraints/`SET NX` on durable stores matching the risk. A TTL Redis key may fit short-lived protocols, yet cache loss or replica failover forgetting nonces reopens replay.

### 13.3. Clocks and drift

- Size replay windows just wide enough for network latency, clock skew, and valid retries.
- Synchronize time sources and monitor clock drift.
- Never let client-supplied timestamps arbitrarily extend the window.
- Define handling for past/future timestamps, out-of-range integers, malformed formats, and leap/epoch conversions.
- When clocks are untrusted, never fail-open to accept arbitrary messages.

### 13.4. TTL must align with business layers

A 5-minute nonce cache fails if the same command can replay a day later and domain state permits it. **Replay cache TTLs, token expirations, broker retention, and business command lifetimes are distinct policies** that must align.

### 13.5. What should signatures cover?

For signed commands, bind:

```text
protocol version
issuer / audience / key identifier
subject or workload identity
HTTP method / canonical route or command type
tenant/resource/action
timestamp / expiry / nonce
payload digest or raw canonical payload
```

Never sign only `amount` leaving `currency`, `recipient`, `tenant`, or `path` mutable; attackers keep valid signatures while redirecting intent. Conversely, avoid ad-hoc HTTP/JSON canonicalization rules: establish a clear **canonicalization contract** for encoding, duplicate fields, URL normalization, and ordering.

## 14. Sequence numbers, versions, and out-of-order replay prevention

Not all commands are independent. IoT devices, config agents, or account lifecycles may require **monotonic sequences**, accepting only newer commands.

### 14.1. Per-principal sequence

```text
device-17, epoch 4:
  seq=21 -> accepted
  seq=22 -> accepted
  seq=21 -> rejected as replay
  seq=23 -> accepted
```

If `seq=22` arrives after `seq=23`, reject it as stale. On **unordered** channels, decide whether to buffer within a reorder window or require client resubmission; never blindly apply "highest number wins" to every domain.

### 14.2. Atomic database state

```sql
UPDATE device_command_state
SET last_sequence = :incoming_sequence,
    updated_at = now()
WHERE device_id = :verified_device_id
  AND epoch = :verified_epoch
  AND last_sequence < :incoming_sequence
RETURNING device_id, last_sequence;
```

Returning **0 rows** indicates stale/replay or wrong epoch. This stops stale sequence updates atomically on that row, yet **does not execute downstream business effects atomically** if they live elsewhere.

### 14.3. Epochs handle resets and restarts

A device resetting its counter to 1 after reinstall collides with prior sequence state. Issue **epochs/incarnation IDs** from an authoritative issuer, binding them to signed commands and replay state. Never let clients arbitrarily bump epochs to bypass revocations.

### 14.4. Sequences do not replace resource versions

Sequences order commands per principal/device. **Optimistic versions** protect a resource's state against concurrent updates:

```sql
UPDATE documents
SET status = 'published',
    version = version + 1
WHERE document_id = :authorized_document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'reviewed'
  AND version = :expected_version
RETURNING document_id, version;
```

Ensuring only one transaction moves a document from `reviewed` to `published` is a useful invariant, yet never replaces `document.publish` permission, approval, or command signature verification.

## 15. Command state machines and single-execution transitions

An effective anti-replay measure is **forbidding re-execution once business state moved past the transition point**.

```mermaid
flowchart TD
    NEW["NEW"]
    APPROVED["APPROVED"]
    EXEC["PROCESSING"]
    DONE["SUCCEEDED"]
    FAIL["FAILED_FINAL"]
    UNKNOWN["NEEDS_RECONCILIATION"]
    CANCEL["CANCELLED"]

    NEW -->|"AuthZ + approval"| APPROVED
    NEW -->|"Revoke"| CANCEL
    APPROVED -->|"Claim with idempotency"| EXEC
    APPROVED -->|"Cancel before execution"| CANCEL
    EXEC -->|"Confirmed effect"| DONE
    EXEC -->|"Definitive failure"| FAIL
    EXEC -->|"Unknown external outcome"| UNKNOWN
    UNKNOWN -->|"Reconcile success"| DONE
    UNKNOWN -->|"Reconcile final failure"| FAIL
```

### 15.1. Invariants to uphold

- `SUCCEEDED` never reverts to `APPROVED` from a replayed message.
- `CANCELLED` triggers no new effects when policy forbids post-cancel execution.
- `PROCESSING` has at most one **active owner** via lease/fencing/transaction.
- `NEEDS_RECONCILIATION` never spawns fresh external attempts lacking idempotency guarantees.
- Commands never switch **tenant/resource/action** post-approval.
- Approver/creator/issuer constraints are checked authoritatively.

### 15.2. Atomic state transitions

Flow:

```sql
UPDATE refund_requests
SET status = 'PROCESSING',
    version = version + 1
WHERE refund_id = :verified_refund_id
  AND tenant_id = :verified_tenant_id
  AND status = 'APPROVED'
  AND version = :expected_version
RETURNING refund_id, version;
```

Only one worker wins when racing on the same row, while preserving grant and owner invariants. If an external call starts after transitioning, add crash recovery.

### 15.3. Some operations are validly repeatable

For instance, `ResendNotification` is a **new intent** legitimately emitting a fresh side effect. Never let an old ledger block intentional resends forever. Distinguish:

```text
send notification for eventId=evt-1  -> commandId=cmd-a
explicit authorized resend          -> commandId=cmd-b
```

Two commands have distinct identities and require authorization/quotas. **Deduplicating the same intent** does not mean **forbidding intentional repeats**.

## 16. Leases, fencing tokens, and competing workers

Workers can pause due to GC or network partitions, lose their lease, and later resume. If a new worker takes over while the stale worker keeps writing, two executors collide.

### 16.1. Leases alone are insufficient when stale workers keep writing

```text
T0: Worker A claims job, lease valid
T1: Worker A pauses 30 seconds
T2: A's lease expires
T3: Worker B claims job, processes job
T4: Worker A resumes and writes stale output
```

Checking "do I think my lease is valid?" inside Worker A fails. Monotonically increasing **fencing tokens** let downstream storage/services reject stale writes.

### 16.2. Fencing tokens

```text
Claim A → fencingToken=41
Claim B → fencingToken=42

Storage/Resource server tracks highest accepted token:
  write(A, token=41) after accepting 42 → DENY
  write(B, token=42)                    → ALLOW if job/resource policy valid
```

Crucial requirement: **the side-effect target must verify the fencing token** (or equivalent). Incrementing counters in Job Service without enforcement at object stores/providers cannot stop stale workers.

### 16.3. Bind leases to command identity

Leases/fencing must bind `jobId, tenant, resource, operation, issuer`. A global numeric token without resource binding leaves other objects exposed if consumers pick targets freely.

### 16.4. What if a provider does not support fencing?

Against external providers unaware of fencing tokens, rely on **stable provider idempotency keys** or a side-effect proxy checking ownership and business state before calling; if the provider lacks idempotency too, reconciliation and compensation workflows may be necessary.

Never promise absolute protection against external duplicates solely from a distributed lock. A worker that called the provider right before losing its lease may still be processed by the provider.

## 17. Preventing replay across tenants, users, actions, and channels

### 17.1. Idempotency namespaces require verified identity

```text
tenant-A / user-17 / refund.execute / key-X
tenant-B / user-17 / refund.execute / key-X
tenant-A / user-18 / refund.execute / key-X
tenant-A / user-17 / document.export / key-X
```

These combinations represent **distinct scopes**. Using one global key and returning cached results without verifying caller lets attackers learn other users' transactions or **block** valid commands via key collisions.

Conversely, some business intents allow **multiple authorized actors** to retry together (e.g., an approved payout job). There, scope keys to the **business operation ID and access authorization**, rather than locking solely to the initiating actor; document result-read and execution rights explicitly.

### 17.2. Never trust tenant fields inside payloads

```json
{
  "commandId": "cmd-001",
  "tenantId": "tenant-B",
  "actorRole": "admin",
  "action": "refund.execute"
}
```

This is untrusted payload data, not authority. Verify principal/tenant via session/workload/issuer and look up ownership in the data-owning store. If a valid Tenant A token submits a Tenant B payload, return **DENY**, never "same key, return Tenant B's cached result."

### 17.3. Cross-channel bypass

A REST endpoint enforcing an idempotency ledger while a queue handler calls `paymentProvider.refund()` directly creates a bypass. Every entry point executing the **same logical command** must traverse the domain handler/ledger/provider-idempotency layer.

```text
REST → RefundCommandHandler → Ledger/State → Provider
GraphQL → RefundCommandHandler → Ledger/State → Provider
Queue → RefundCommandHandler → Ledger/State → Provider
CLI (authorized) → RefundCommandHandler → Ledger/State → Provider
```

Queues don't reuse HTTP middleware directly, yet workers need **workload AuthN, delegated grants, and equivalent policy** rather than trusting broker messages as permission.

### 17.4. Cached results can leak via side channels

Returning `{"refundId":"r-271","status":"succeeded"}` on matching keys without **re-verifying viewer permissions** leaks existence and status. Store safe projections per policy and enforce view authorization on every response.

### 17.5. AuthZ changes after command creation

A user had export approval at T0, lost access at T1, and the worker runs at T2. Two business models exist:

- **Re-evaluate at execution:** permission must still hold when the worker runs.
- **Approved immutable grant:** approval mints a narrow capability governed by explicit expiration and revocation rules.

Neither default fits every domain. **Specify semantics explicitly** so replaying stale events never grants unbounded authority.

## 18. Canonicalization and payload binding

Bind idempotency keys to **exact command payloads**. If payload shifts under the same key, reject or handle per policy rather than serving stale outcomes for a different command.

### 18.1. Hashing raw JSON differs from hashing business commands

These two JSON payloads carry identical business meaning yet differ in bytes:

```json
{"currency":"VND","amountMinor":500000}
```

```json
{
  "amountMinor": 500000,
  "currency": "VND"
}
```

Raw-byte hashing yields mismatched digests. Over-aggressive normalization risks treating changed recipients/currencies as identical.

Options:

- **Wire-level dedup:** key binds raw bytes per signed/defined protocol. Useful for exact replays.
- **Business-command dedup:** parse/validate into a canonical command, normalize controllably, and hash **semantically meaningful** fields.
- **Domain invariants:** regardless of key/hash differences, a business operation must never breach limits or create invalid states.

### 18.2. Defining a canonical command

```ts
type RefundCommandCanonicalV1 = Readonly<{
  version: 1;
  refundId: string;
  amountMinor: number;
  currency: "VND";
  destinationAccountId: string;
}>;

function toCanonicalRefundCommand(
  rawInput: unknown
): RefundCommandCanonicalV1 {
  const parsed = refundInputSchema.parse(rawInput);
  return {
    version: 1,
    refundId: parsed.refundId,
    amountMinor: parsed.amountMinor,
    currency: parsed.currency,
    destinationAccountId: parsed.destinationAccountId
  };
}

// Pseudocode: serializer must specify versioned rules for
// Unicode, numbers, enums, required/default fields, order, and encoding.
const canonicalBytes = canonicalRefundSerializerV1(
  toCanonicalRefundCommand(rawBody)
);
const digest = sha256(canonicalBytes);
```

Attributes from **verified context** (tenant, actor, operation) must also bind via ledger namespace/metadata, not just raw JSON. Never sign/compare only `amount` while `currency`/`recipient` can vary.

### 18.3. Duplicate JSON keys and parser ambiguity

Payloads like `{"amountMinor":100,"amountMinor":500000}` can be parsed differently across intermediaries. For signed commands and schemas, enforce clear **parser policies**: reject duplicate keys where ambiguity poses risk and inspect post-parse values so verifier and executor never interpret payloads differently.

Similarly, URL encoding, path normalization, header casing, Unicode normalization, and numeric precision affect signed/hashed bytes.

### 18.4. Never treat digests as secrets

SHA-256 digests of low-entropy payloads can be guessed/looked up and do not anonymize data. Restrict read access on stored digests and use them solely for **duplicate matching**, not privacy protection.

To prevent **payload forgery**, keyless digests do not replace HMAC or digital signatures. **Payload equality** in a ledger is distinct from message authentication.

## 19. Distributed dedup, multi-region, and consistency

A unique index on a **single primary database** serializes concurrent duplicates hitting that primary. Yet active-active multi-region systems can accept commands in multiple regions simultaneously.

### 19.1. Cross-region race

```text
Region A                          Region B
  ├─ local cache miss: key K        ├─ local cache miss: key K
  ├─ local DB insert K success      ├─ local DB insert K success
  ├─ call provider                  ├─ call provider
  └─ async replication  ----------> conflict detected too late
```

If both regions execute side effects and conflicts surface **after calling the provider**, eventual consistency cannot ensure at-most-one external effect.

### 19.2. Design options to evaluate

| Model | Benefit | Trade-offs / things to verify |
| --- | --- | --- |
| **Single writer per business key** | Centralized dedup decisions | Routing, failover, regional availability |
| **Strongly consistent/global unique store** | Atomic claims across regions if platform guarantees | Latency, capacity, failure semantics, cost |
| **Partition by tenant/resource** | Clear owner per key | Rebalancing and duplicates during ownership handoffs |
| **Stable provider idempotency key** | Provider prevents external duplicates if supported | Provider TTL/scope limits, external dependency |
| **Domain unique invariants** | Prevents duplicate state at data store | Cannot undo external side effects |
| **Reconciliation/compensation** | Resolves conflicts after crashes/partitions | Not a guarantee against initial duplicates |

Never infer global linearizability merely from the label "distributed database." Verify the **actual consistency/uniqueness guarantees of the product and config**.

### 19.3. Failover and split-brain

During partitions, an old leader may keep accepting requests after a new leader is elected. **Fencing/lease ownership at write-accepting and provider-dispatch paths** must prevent split-brain.

If unique command ownership cannot be established for a sensitive action, the safe choice may be **pausing side effects** until recovery/reconciliation instead of letting both leaders execute.

### 19.4. Sequence gaps from out-of-order delivery

A consumer receives `seq=102` before `seq=101`. When strict ordering is needed:

- Buffer `102` waiting for `101` within a bounded window.
- Reject and request ordered resubmission.
- Use versions/state machines ignoring stale commands when semantics allow.

Never assume all stale events are malicious: event-store backfills or audit replays are valid use cases, yet **must never re-trigger financial side effects** when merely rebuilding projections.

### 19.5. Replay to rebuild read models vs replay to run commands

Event-sourcing/log replays rebuild projections. When replaying history to rebuild:

```text
Allowed:  rebuild "invoice paid" projection from historical events
Disallowed by default:  re-call payment provider to charge again
```

Separate **pure projection handlers** from **effectful command handlers** with explicit replay modes, never letting one multi-purpose listener send emails/charges during rebuilds.

## 20. Retry policies and errors: never mask indeterminate states

### 20.1. Error classification by meaning

| Error | What is known | Handling |
| --- | --- | --- |
| Validation/AuthZ DENY before effect | Action disallowed | Reject; never retry with higher privileges |
| DB unique-key conflict | Command with same scope/key exists | Compare payload and ledger state; no duplicate effect |
| Local DB transaction rollback | No DB effect committed in tx | Retry same key per policy |
| Timeout before knowing if provider received | External effect uncertain | Reconcile/retry same provider key if contract permits |
| Definitive provider rejection | No effect occurred per provider contract | Persist FAILED_FINAL / safe response |
| Worker crashes after provider call | Local completion uncertain | Recover via provider state + idempotency key |
| Broker redelivery | Message may already be processed | Inbox/domain state checks |
| PDP/issuer unavailable | Cannot prove fresh authority | No fail-open; handle per policy |
| Lease expired | Worker no longer owns job | Fencing/conditional side effects; stop executing |
| Dedup retention expired | Ledger rows may be purged | Domain invariants and delayed-replay policies |

### 20.2. Never return ALLOW when replay checks fail

Anti-pattern:

```ts
// UNSAFE for commands with critical side effects.
try {
  await idempotencyStore.reserve(commandId);
} catch {
  // Cache outage; proceed anyway to avoid downtime.
}
await paymentProvider.charge(amount);
```

If the idempotency store fails, you cannot tell whether the key was already used; charging anyway risks double-billing. Return retryable errors, record durable intents via approved fallback paths, or defer to reconciliation; **never treat missing proof as "this must be a new command."**

### 20.3. Replaying responses need not copy old bytes verbatim

Replaying raw historical response bytes can leak expired signed URLs, old tokens, or data the caller lost rights to view. Store **safe business outcomes** (e.g., `orderId/status`) and reconstruct responses under current policy with suitable TTLs.

If contracts promise exact response replay, evaluate data permissions, secret lifetimes, HTTP headers, and PII retention accordingly. Never use "idempotency" as an excuse to store raw access tokens in databases.

### 20.4. Disciplined client retries

Clients should:

1. Generate one idempotency key **once per user intent**.
2. Keep the same key across retries of that intent.
3. Bound retry counts with backoff and jitter on transient errors.
4. Never mint a fresh key right after a timeout to "try again."
5. Poll status endpoints or handle `processing / unknown outcome` boundedly.
6. Mint a distinct command ID and pass authorization/quotas when intentionally initiating a **second intent**.

### 20.5. Do not unconditionally retry every HTTP method

A reverse proxy retrying `POST` after upstream side effects executed causes duplicates. Proxies/clients need explicit retry policies on non-idempotent methods; **servers must tolerate retries in practice** rather than relying solely on disabling client retries.

## 21. Integrity and authorization at execution time

Command replay defense supports **integrity**, yet authorization checks remain non-negotiable.

### 21.1. Never substitute idempotency keys for permissions

```text
Same key + same payload + existing result
  DOES NOT imply current caller may view result.

Valid signature + fresh nonce
  DOES NOT imply actor may approve refund.
```

Resource servers must check issuer, identity, audience, action, tenant, resource, approval/SoD, and state per policy. A signed command resent by an **unauthorized recipient** must fail even if the original signature holds, unless the protocol explicitly defines a scoped, time-bounded bearer capability.

### 21.2. Function-level authorization precedes side effects

If a `viewer` hits `POST /admin/export-all` with a brand-new idempotency key, the ledger must not "grant" access because the key is unseen. Reject at **function-level authorization** before enqueueing or exporting.

### 21.3. Enforce business invariants authoritatively

For example, refund approval requires:

```text
authenticated actor
AND permission refund.approve
AND actor != creator if SoD bans self-approval
AND refund belongs to right tenant/resource
AND amount within limit and remaining budget
AND request.status == PENDING
AND approval/version still valid
AND command identity uncommitted outside contract
```

Unique command IDs do not prevent an actor from minting multiple IDs to breach limits unless the domain checks totals and approvals.

### 21.4. Signed commands and delegated authority

A signed command from a trusted issuer proves only that the issuer emitted it per key/trust policy. The resource server must still check:

- Is `issuer` authorized to issue this command type?
- Does `audience` match this resource server and environment?
- Does `subject/actor/workload` match the authorized principal/holder?
- Are `action/resource/tenant` bound inside the signature and unaltered?
- Are `expiresAt`/nonce/sequence valid?
- Are permissions still active or governed by an approved snapshot/revocation rule?

Never let signed commands valid in **staging** carry authority in **production** through shared CAs/signing keys.

### 21.5. Auditing attempts separately from outcomes

One command may see 12 attempts yet produce one business effect:

```text
commandId=cmd-3b7f
attempts_received=12
authz_decisions=12
business_transitions=1
provider_refunds=1 (verified)
final_outcome=SUCCEEDED
```

Log attempt metadata/correlation without copying raw tokens or sensitive payloads. In audit trails, `REQUEST_ACCEPTED`, `POLICY_ALLOWED`, `PROVIDER_CALLED`, and `EFFECT_CONFIRMED` are distinct events.

## 22. Data protection and secret lifecycle in anti-replay

Anti-replay stores can accidentally accumulate sensitive data: raw request bodies in ledgers, full messages in DLQs, provider tokens in logs, signing keys in workers. Never justify this for "debugging convenience."

### 22.1. Store minimal data

| Data | Safe to store | Avoid storing |
| --- | --- | --- |
| Idempotency key | Normalized/bounded key scoped by principal/tenant | Treating keys as secrets/roles skipping AuthZ |
| Request identity | Action, resource ID, payload digest | Raw PII, passwords, or private keys |
| Ledger outcome | Order/refund ID, safe status | Access tokens, long-lived signed URLs |
| Webhook event | Verified event ID, provider account, outcome | Long-term full raw webhook bodies unnecessarily |
| Job execution | Lease, fencing, status, error category | Provider credentials inside messages |
| Audit | Actor, executor, decision, outcome | Authorization headers, session cookies, raw HMAC secrets |
| Retry/DLQ | Event ID and investigative metadata | Unbounded logging of full entities or tokens |

### 22.2. Hashing does not automatically sanitize data

SHA-256 of emails or low-entropy IDs can be reversed by lookup. Restrict read access on payload digests and limit them strictly to **duplicate matching**, never treating them as non-sensitive data.

### 22.3. Different stores need different retention

- Nonce stores retain across replay windows and valid network skew.
- Idempotency ledgers retain across client retry/attack windows per contract.
- Domain states like executed refunds retain per business/regulatory needs.
- Inbox event IDs retain across broker replay/redelivery horizons.
- Provider reconciliation references retain long enough to settle unknown outcomes.
- Logs/DLQs need separate policies rather than copying entire ledgers.

No single fixed TTL fits all stores. **Cache TTL expiration must never authorize duplicate side effects.**

### 22.4. Secret rotation and signed-command verification

When signing commands with HMAC or private keys:

- Key rotation may accept prior key versions **during an approved overlap window**, never indefinitely.
- Replay caches/nonce state must stay consistent across accepted key versions and issuers.
- On signing-key compromise, **revoke/retire** and constrain stale commands rather than merely adding a new key.
- Rotating to a new key does not automatically expire older commands if the verifier still accepts the prior issuer/key/TTL.
- Keep private keys/secrets out of events, logs, and image layers.

### 22.5. Database backup/restore and replay state

Restoring DB snapshots can roll back ledgers and permissions while providers already processed post-snapshot commands. On restore:

1. Identify recovery checkpoint and potentially missing command outcomes.
2. Reconcile against providers/sources of truth before re-enabling retries.
3. Re-apply deletions/revocations/approval changes.
4. Never replay outbox events to **re-trigger effects** that already happened.
5. Check message IDs/sequences/epochs before restarting consumers.

Never assume a full DB backup restores **external provider** state.

## 23. Testing matrix for command replay defense

Sending two back-to-back requests and checking for `200` **is insufficient**. Verify **real outcomes in business state, providers, queues, inboxes/outboxes, and audit**, especially before and after commits.

### 23.1. Negative tests by attack vector

| # | Scenario | Behavior to prove |
| --- | --- | --- |
| 1 | Same key + same payload sent twice consecutively | One logical business effect, consistent repeated result |
| 2 | Two **concurrent** requests with same key/payload | Atomic claim runs one execution; second sees PROCESSING/outcome |
| 3 | Same key with different amount | Conflict; second payload causes no business mutation |
| 4 | Same key with different currency/recipient | Conflict; never treated as same intent |
| 5 | Same key from different principal | Neither leaks result nor hijacks key scope |
| 6 | Same key in another tenant | Zero cross-tenant suppression or disclosure |
| 7 | Same key for a different action | Operation scopes stay separate; AuthZ enforced |
| 8 | User lacks function permission | Zero enqueue or provider call even with fresh key |
| 9 | Caller has action permission on wrong resource | DENY per owner/resource policy |
| 10 | Replay after role/approval revoked | Follows revocation semantics; key grants no ALLOW |
| 11 | HMAC-signed webhook with tampered body | MAC verification fails; no outcome written |
| 12 | Valid signature with out-of-window timestamp | Rejected per freshness policy |
| 13 | Valid signature, same event ID redelivered in window | Inbox/domain state produces no second effect |
| 14 | Future timestamp beyond skew threshold | Rejected; window not stretched indefinitely |
| 15 | Duplicate nonce sent while first request runs | Atomic consume blocks two executions |
| 16 | Caller A sends nonce matching Caller B's | Zero nonce poisoning with isolated namespaces |
| 17 | Command targeting wrong audience/environment | Staging signed commands rejected in production |
| 18 | Stale device sequence number | Rejected or handled as stale per contract |
| 19 | Two workers race on lease/job | Fencing/conditional transitions reject stale writes |
| 20 | Worker crashes after DB commit before ACK | Broker redelivery never duplicates domain state |
| 21 | Worker crashes after provider success before DB save | Reconciles/reuses provider key; never issues new key |
| 22 | Provider times out with unknown outcome | Enters UNKNOWN, never assumes definitive failure |
| 23 | Outbox dispatcher publishes twice | Consumer inbox dedups matching event ID |
| 24 | Event replay/backfill rebuilding projection | Never calls payment/email APIs outside replay contract |
| 25 | Ledger purged post-TTL then command replayed | Domain invariants block out-of-policy effect |
| 26 | Multi-region simultaneous claim | Single authority or provider dedup; zero double effects |
| 27 | Broker DLQ requeues stale event | Checks idempotency/authorization prior to execution |
| 28 | Signed command uses retired/revoked key | Rejected per actual trust/expiry policy |
| 29 | Dedup store unavailable | No fail-open to charge/approve |
| 30 | Old ledger snapshot restored + outbox replayed | Reconciliation prevents duplicate external effects |
| 31 | Duplicate JSON keys / canonicalization mismatch | Parsed/rejected or handled deterministically |
| 32 | 0-RTT early data replays financial mutation | Early data rejected or app-level replay guard blocks |
| 33 | Retry response after view rights revoked | Cached PII/capabilities withheld out of scope |
| 34 | Oversized/high-rate keys DoS ledger | Bounded size/quotas/rate limits prevent exhaustion |
| 35 | Replay across GraphQL/internal CLI endpoints | Same domain invariants enforced across entry points |
| 36 | Caller injects `alreadyProcessed=false` or `isAdmin=true` | Ignored by ledger/AuthZ decisions |

### 23.2. Positive tests not to overlook

1. Valid authenticated/authorized new request in valid state → effect executes once.
2. Retry with same key/payload after timeout → receives result or job status cleanly.
3. Two distinct intents with **two distinct keys** and valid rights → both execute when invariants allow.
4. Explicit `resend-notification` with approval/quota → creates **new intent** instead of wrong dedup.
5. Valid, unseen webhook within timestamp window → updates state and ACKs per contract.
6. Worker restart/rebalance → resumes/recovers incomplete job without duplicate external side effects.
7. Fresh sequence number / valid epoch → command applies in order per contract.
8. Provider returns definitive failure → stores FAILED_FINAL; retries with same key create no new charge/refund.
9. Reconciliation discovers provider success → marks succeeded without issuing a new command.
10. Broker replay rebuilding projections → read model rebuilds without resending emails/refunds.

### 23.3. Concurrency integration test example

```ts
describe("refund command idempotency", () => {
  it("executes only one logical refund under concurrent replay", async () => {
    const principal = await fixtureAuthorizedRefundActor("tenant-A");
    const idemKey = "idem-refund-test-901";
    const cmd = {
      refundId: "refund-test-901",
      amountMinor: 500000,
      currency: "VND"
    };

    // Test real server with DB unique constraint / transactional handler.
    const [a, b] = await Promise.all([
      apiClient.as(principal).post("/refunds/execute", cmd, idemKey),
      apiClient.as(principal).post("/refunds/execute", cmd, idemKey)
    ]);

    expect([a.status, b.status].every(
      (status) => [200, 202, 409].includes(status)
    )).toBe(true);

    const state = await refundStore.findById(cmd.refundId);
    expect(state.logicalExecutionCount).toBe(1);
    expect(await fakeProvider.refundCountFor(cmd.refundId)).toBe(1);
  });

  it("rejects same key used with a different amount", async () => {
    const principal = await fixtureAuthorizedRefundActor("tenant-A");
    const idemKey = "idem-refund-test-902";

    await apiClient.as(principal).post("/refunds/execute", {
      refundId: "refund-test-902",
      amountMinor: 10000,
      currency: "VND"
    }, idemKey);

    const replay = await apiClient.as(principal)
      .post("/refunds/execute", {
        refundId: "refund-test-902",
        amountMinor: 20000,
        currency: "VND"
      }, idemKey);

    expect(replay.status).toBe(409);
    expect(await fakeProvider.refundCountFor("refund-test-902")).toBe(1);
  });
});
```

This is **test-runner/fixture pseudocode**. Status `409` can be valid for an in-flight request per API contract, yet **must never** return after a duplicate side effect already executed. Inspect **provider calls, DB transitions, and outbox events**, not just status codes.

### 23.4. Fault injection at critical milestones

Points to inject crashes/timeouts in an authorized sandbox:

```text
T1: before atomic claim
T2: after claim, before domain DB write
T3: after domain DB write, before COMMIT
T4: after COMMIT, before HTTP response
T5: after committing outbox, before publish
T6: after broker publish, before mark-dispatched
T7: after consumer business commit, before broker ACK
T8: after provider processes, before worker receives response
T9: after provider response, before persisting outcome
T10: after revocation/grant expiry, before job execution
T11: right as A's lease expires and Worker B takes lease
T12: while two regions concurrently claim the same key
```

**Each point represents a distinct failure mode.** Testing timeout at T4 proves nothing about T8, where the provider may have executed the transaction while the outcome wasn't recorded.

### 23.5. Test with real enforcement, not mocks alone

- Use unique constraints/transactions on a real test DB, never an in-process Map.
- Run **two or more instances** executing commands concurrently; avoid single-process-only tests.
- Test database failovers, process restarts, broker redeliveries, and controlled DLQ requeues.
- Use provider sandboxes/fakes with **realistic idempotency semantics and timeout modes**.
- Test actual worker and resource-server permissions rather than mocking `canExecute()`.
- Test replay-cache persistence/failover and tenant namespaces.
- Use synthetic data; never create real refunds/charges or touch production customers outside approved procedures.

## 24. Monitoring, metrics, and replay incident response

### 24.1. Signals to monitor

| Signal | Purpose |
| --- | --- |
| Repeated command ID within window | Understand retry rates or deliberate replay |
| Key reuse with payload mismatch | Detect client bugs or abuse |
| Spike in expired/stale nonces | Spot clock issues or replay attempts |
| Concurrent claims for one business op | Measure races, double-clicks, duplicate deliveries |
| Ledger PROCESSING stuck too long | Detect worker crashes/stuck jobs |
| Rising NEEDS_RECONCILIATION | Provider timeouts/unknown outcomes |
| Outbox publish retries / inbox dup counts | Track at-least-once deliveries |
| Provider duplicate/conflicting business refs | Alert on external invariant breaches |
| Stale fencing tokens rejected | Detect stale workers still writing |
| Replay after authorization revocation | Catch stale grants or bypass paths |
| Cross-tenant/cross-op key conflicts | Catch namespace/policy flaws |
| Replay cache eviction/TTL drift | Mitigate risk of old commands re-accepted |

**Never put raw payloads in metric labels**, and avoid high-cardinality raw idempotency keys/PII in metrics. Investigative keys/IDs belong in permission-scoped audit logs with bounded retention.

### 24.2. Audit must separate attempts from effects

```json
{
  "event": "refund.command_attempt",
  "commandId": "cmd-3b7f",
  "actorId": "verified-user-17",
  "executorId": "refund-worker-prod",
  "tenantId": "tenant-A",
  "resourceId": "refund-271",
  "operation": "refund.execute",
  "dedupDecision": "DUPLICATE_COMPLETED",
  "authzDecision": "ALLOW",
  "businessOutcome": "SUCCEEDED_ALREADY",
  "providerReference": "provider-ref-safe-91"
}
```

Identifiers can still be sensitive metadata; log only necessary fields. Never log raw payment credentials, private keys, access tokens, PII-heavy provider payloads, or signed URLs.

### 24.3. When duplicate execution is suspected

1. **Contain ingress:** throttle API/queue consumer/provider credentials per procedure without erasing evidence.
2. **Trace logical intent:** command IDs, idempotency key scope, actor, tenant, resource, provider reference.
3. **Reconcile outcomes:** local ledger, domain state, outbox/inbox, and provider source of truth.
4. **Reconstruct timeline:** retries, T8/T9 timeouts, worker restarts, broker redeliveries, policy/role shifts.
5. **Prevent further side effects:** halt uncertain commands and route to reconciliation as needed.
6. **Compensate per business rules:** for payments, follow approved refund/reversal workflows rather than issuing uncontrolled ad-hoc reversals.
7. **Fix invariants and tests:** add constraints/ledgers/provider idempotency/negative tests at the bypass point.
8. **Review permissions and secrets:** if adversarial replay is involved, check leaked tokens/signing keys/grants, revoke/rotate, and audit copies.

A replay incident can be an **operational bug or an intentional attack**. Audits need sufficient evidence to distinguish them without leaking sensitive data further.

## 25. Migrating from "one effect per request" handlers

Legacy apps often call providers straight from controllers and save results afterward:

```text
POST /refund
  -> paymentProvider.refund()
  -> saveRefundResult()
  -> HTTP 200
```

If timeouts/crashes occur between steps, retries cause duplicates. Migration needs a structured path—never slap an in-memory dedup cache onto the controller and declare it safe.

### 25.1. Transition phases

**Step 1 — Command inventory.** List side-effecting operations: payments/refunds, orders, publishing, sharing, role assignments, exports, emails, jobs. Document REST/GraphQL/queue/CLI entry points, retry semantics, providers, and owners.

**Step 2 — Business invariants.** Per operation, define what must never duplicate, what may intentionally repeat, terminal states, and approval/AuthZ needs.

**Step 3 — Identity contract.** Define command IDs, idempotency key scopes, resource/business operation IDs, canonical payloads, issuer/audience/tenant, and TTLs.

**Step 4 — Database enforcement.** Add unique constraints, conditional transitions, command ledgers, and indexes; test transactions/isolation under concurrency.

**Step 5 — Separate side effects.** Persist intent and outbox together; dispatchers/workers use inboxes/leases/fencing where needed, stable provider keys, and reconciliation.

**Step 6 — Standardize APIs.** Clients keep keys across retries; define response contracts for processing/completed/conflict/unknown outcomes; forbid minting fresh keys arbitrarily after timeouts.

**Step 7 — Harden ingress.** Webhooks verify raw bytes/signatures/timestamps and dedup IDs; queues verify producer/consumer identities and execution-time grants.

**Step 8 — Migrate every consumer.** Route legacy endpoints/GraphQL/CLI through the replay-protected domain handler; remove direct provider-call bypasses.

**Step 9 — Negative/chaos tests.** Inject crashes before/after commit/provider call, concurrent requests, redeliveries, wrong tenants/payloads, revocations/expiries, and multi-region races.

**Step 10 — Protect historical data.** Backfill ledgers from domain/provider state where possible; never treat unkeyed legacy commands as unseen new commands.

**Step 11 — Safe rollout and rollback.** Monitor duplicate/conflict metrics and business outcomes, preserving reconciliation; never roll back to paths causing out-of-policy external duplicates.

**Step 12 — Operations.** Assign owners for TTLs, reprocessing, DLQs, manual repairs, incident response, and provider contract upgrades.

### 25.2. Avoid maintaining two independent handlers

If `/v1/refund` calls the provider directly while `/v2/refund` uses the ledger, attackers or buggy clients hit `v1`. Across migrations, keep versions on the **same domain invariant/provider idempotency strategy**, or sunset legacy operations on a verified schedule.

### 25.3. Backfills can be dangerous

If a migration treats every historical refund lacking a `commandId` as "unprocessed," re-running could issue new refunds. Map **business operation identities to existing provider references/outcomes**, flagging ambiguous cases for reconciliation.

### 25.4. Policy and schema versions

`refund.execute.v1` may carry different semantics from `v2`. Include versions in canonical payloads and policy checks; never blindly decode `v1` as `v2` if new critical fields like `destinationAccountId` would be skipped.

When multiple versions coexist, prove **the same intent cannot execute twice across versions** when two commands target the same business operation.

## 26. Practical exercise: refund executed twice

### 26.1. Initial system

```text
Client → Billing API → PostgreSQL → Queue → Refund Worker → Provider
                     |              |
                     |              └─ DLQ + retry
                     └─ Auditing

Current conditions:
  1. Client generates a random new idempotency key on every retry.
  2. Billing API SELECTs cache to see if key exists, then calls refund.
  3. Cache lives in each pod's memory, with no DB unique constraint.
  4. API writes refund result after calling provider.
  5. Provider request omits stable idempotency key.
  6. Broker uses at-least-once delivery; consumer ACKs after calling provider.
  7. DLQ stores full raw payment payloads and Authorization headers.
  8. Webhook receiver verifies HMAC only, skipping timestamp/event ID checks.
  9. Worker A's lease expires yet A writes object after Worker B.
 10. Job event carries self-asserted tenantId/role from producer.
 11. ALLOW policy cache lives 1 day after approval revocation.
 12. Multi-region active-active uses two local Redis caches.
 13. Provider idempotency TTL is unverified.
 14. On dedup store timeout, system runs refund anyway to preserve uptime.
 15. Event-store projection rebuilds also send email/refund side effects.
 16. Backup restores can drop ledger events created post-snapshot.
```

### 26.2. Tasks

1. Draw a **trust-boundary/data-flow diagram** marking where replays happen: client, proxy, queue, webhook, region, restore.
2. List at least **10 failure modes** and evaluate impacts on integrity/authorization/confidentiality.
3. Define business invariants: how many times may a refund run per `refundId`/approval, and how are total amounts capped?
4. Define the **command identity contract**: key scope, actor/tenant, operation, resource, payload digest, TTL, and authorized result access.
5. Design the `command_idempotency` table with unique constraint; describe handling concurrency, completed, and conflicting payloads.
6. Design transactional outbox/inbox plus provider idempotency + reconciliation for unknown outcomes.
7. Design webhook verification: raw bytes, key rotation, signatures, timestamps, event ID dedup, and business state.
8. Pick lease/fencing policy and explain why lease timeouts alone fail to stop stale workers.
9. Pick a multi-region strategy guaranteeing at-most-one external effect per contract, noting latency/availability trade-offs.
10. Fix AuthZ: actor, tenant, resource, function permissions, approval/SoD, and execution-time job grants.
11. Set retention across ledgers/nonces/inboxes/DLQs/audits and explain post-TTL replays.
12. Write at least **12 negative tests, 5 positive tests**, three fault-injection checkpoints, and one no-side-effect-on-DENY test.
13. Draft a migration plan avoiding duplicates during v1→v2 cutover or backfills.
14. Write an ADR documenting rejected options and residual risks.

### 26.3. Solution hints

**Invariants:** each approved `refundId` yields at most one logical provider refund; total refunds never exceed paid amounts; refunds apply only to the exact merchant/tenant/currency/recipient. An `idempotencyKey` is meaningful only after scoping by principal/operation/resource and binding payload.

**Flow:** Billing API checks user/function/tenant/approval; creates refund intent + outbox in one transaction. Worker holds job grant, claims via lease/fencing, and uses a **provider key durably tied to the refund intent**; updates state conditionally on outcome. On timeout, enter reconciliation rather than minting a new key. Provider webhooks authenticate, dedup, and bind to the exact refund ID.

**Extensions:** A primary DB unique constraint serializes concurrent claims within one region; multi-region active-active needs single-writer/strong consistency or provider-side idempotency guarding external effects. Workers accept no roles from messages, hold no DB/secret admin credentials, and cannot edit policies.

**Test evidence:** Two concurrent requests yield one provider refund; conflicting amount blocked; worker crash T8/T9 causes zero extra effects; duplicate events and duplicate webhooks cause no repeat state transitions; wrong-tenant/expired grants denied; post-TTL replay respects business invariants; restore/backfill triggers zero new provider calls.

**Residual risks:** Providers may have limited idempotency/lookup TTLs or uncontrollable outages; when outcome is unknown, halt further effects awaiting reconciliation, accepting slower resolution. Legitimate principals can still issue **new intents** within granted permissions; quotas, approvals, and anomaly detection remain essential.

## 27. Sample Architecture Decision Record (ADR)

```text
ADR-113: Command Replay Prevention for Refund and Export Flows

Context:
- REST, GraphQL, queues, webhooks, and workers may receive duplicate
  requests/events from network retries, at-least-once brokers, and RCE.
- Refunds/payments and exports produce external side effects that do not
  roll back in local database transactions.
- API currently uses in-memory dedup caches, failing under concurrent
  multi-instance deploys, restarts, failovers, and delayed replays.
- Signatures/MACs and TLS authenticate and protect content/channels, yet do
  not prove commands haven't run or callers remain authorized.

Decision:
- Every business operation has a stable logical command/business ID,
  identity/tenant/operation-scoped idempotency key, and verified
  canonical-schema payload digest.
- AuthN/AuthZ verifies actor, issuer/audience, function permission,
  tenant/resource, approval/SoD, and state at execution points.
- Command ledgers use durable storage and DB unique constraints/
  transactional enforcement, never local process caches as truth for
  critical side effects.
- Same key/payload: return appropriate result/status, no new effect;
  same key/different payload: conflict; cross-scope keys enforce AuthZ.
- Domain constraints/conditional transitions protect business invariants
  even if callers mint fresh keys or dedup TTL expires.
- DB-only effects and ledger completion commit in one transaction where
  feasible; never call external providers inside long DB transactions.
- Business state + outbox commit atomically; inbox consumers deduplicate
  event IDs and domain updates inside appropriate transactions.
- External providers receive stable provider idempotency keys/business refs
  if contract supports; ambiguous timeouts enter NEEDS_RECONCILIATION,
  never issuing a new command under a different key.
- Webhooks verify signatures/MACs on raw bodies per exact protocol, check
  freshness/nonces if supported, dedup event IDs, and check business state.
- Workers use job grants and leases/fencing as needed; stale workers cannot
  write out-of-ownership/out-of-policy data.
- Multi-region permits only one logical owner or global atomic claim per
  platform guarantees; if ownership is unproven, prioritize safety over
  emitting external effects.
- Replays/backfills rebuilding projections trigger zero side effects.
- Retention for nonces, ledgers, inboxes, and reconciliation aligns with
  replay/retry windows and invariants; cleanups have assigned owners.
- Dedup/Policy Service outages never fail-open; audit minimal attempts,
  decisions, executions, and provider outcomes.

Alternatives rejected:
- Relying solely on webhook signatures or TLS.
- Relying solely on 5-minute timestamps without tracking used nonces/events.
- Unconstrained two-statement SELECT then INSERT.
- In-memory Maps or non-persistent/non-failover Redis caches for funds.
- Trusting broker exactly-once flags to cover external provider calls.
- Pre-execution ACK to avoid duplicates while risking lost commands on crash.
- Retrying payments with fresh idempotency keys after ambiguous timeouts.
- Sharing admin credentials and trusting roles/tenants inside messages.

Trade-offs:
- Adds ledgers, state machines, indexes, outboxes/inboxes, quotas, and audit.
- Introduces lock/consistency/latency overhead and retention storage.
- Provider reconciliation can delay refunds on ambiguous outcomes or when
  providers lack lookup APIs.
- Global atomic claims/primary routing may lower availability during
  partitions; requires policy-driven failover.
- Clients must retain idempotency keys across retries and handle
  processing/conflict/unknown statuses.

Acceptance tests:
- Concurrent duplicate requests produce one logical business effect.
- Reusing keys with altered payloads fails; tenant/actor/action scopes
  neither leak data nor hijack keys.
- Function/resource AuthZ DENY blocks all side effects.
- Crashes before/after DB COMMIT, broker ACK, and provider calls cause no
  out-of-policy external duplicates after retry/reconciliation.
- Invalid MACs, stale timestamps, and duplicate webhook events blocked.
- Stale fencing tokens fail to write post-lease takeover.
- Post-TTL replays, cross-region races, and restores/backfills uphold
  domain invariants and skip provider calls when rebuilding projections.
- Dedup store / Policy Service outages do not fail-open.
- Legitimate retries return logical outcomes and valid new intents succeed
  within quotas/approvals.
- Audits link command IDs, actors, executors, and decisions/outcomes
  without logging raw secrets, tokens, PII, or signed URLs.

Residual risks:
- Provider idempotency semantics may carry TTL/identity limits requiring
  contracts, monitoring, and periodic reconciliation.
- Not all external side effects can be rolled back or undone.
- Workers holding valid grants can still abuse within scope, requiring
  least privilege, time limits, quotas, and monitoring.
- Issuers, DB primaries, providers, Job Service, and control planes are
  shared authority points needing independent protection and response.
```

## 28. Command replay prevention design checklist

### 28.1. Threat model and business invariants

- [ ] Listed all commands with critical side effects, not just HTTP routes.
- [ ] Checked REST, GraphQL, gRPC, WebSockets, queues, webhooks, CLI, scheduled jobs, and external provider calls.
- [ ] Defined **one logical intent** per command and when a new intent is valid.
- [ ] Clear invariants exist: how many times a refund/order/grant/voucher may execute and under what caps?
- [ ] Distinguished repeat requests, legitimate retries, malicious replays, and authorized new commands.
- [ ] Assessed attackers replaying validly signed requests, key collisions, concurrency, cross-tenant, and delayed replays.
- [ ] Verified actual broker/provider/replay-log semantics; never relied on unscoped "exactly-once" claims.

### 28.2. Identity, scope, and canonical payloads

- [ ] Command IDs/idempotency keys are generated and reused strictly per one-intent contracts.
- [ ] Keys enforce format/size limits and intentional scoping by principal/workload, tenant, operation, or business ID.
- [ ] Ledger scopes prevent callers from reading others' outcomes or colliding across namespaces.
- [ ] Same key + mismatched canonical payload is blocked rather than silently running the new payload.
- [ ] Canonical schemas define version, critical fields, encoding, ordering, number/Unicode normalization, and duplicate-field rules.
- [ ] Unkeyed hashes are never treated as AuthN proof or automatic data anonymization.
- [ ] Principal/tenant/action/resource derive from verified context, never client self-assertions.
- [ ] Signed commands/webhooks bind issuer, audience, action, resource, payload, and timestamp/nonce per protocol.
- [ ] Key rotation, trust anchors, and issuer rights have owners, TTLs, and revocation policies.

### 28.3. Deduplication and transactional integrity

- [ ] Durable idempotency ledger or equivalent domain mechanism exists; never relies solely on per-process caches.
- [ ] Database unique constraints/atomic claims/row locks tested under concurrent load.
- [ ] Duplicate states distinguish PROCESSING, COMPLETED, FAILED_FINAL, and NEEDS_RECONCILIATION where suitable.
- [ ] No `SELECT then side effect` races prior to enforcing unique claims.
- [ ] Business state transitions use conditional updates/versions/transactions where needed.
- [ ] Ledger completion and DB-only effects commit in the same transaction where possible.
- [ ] Outbox state + events commit atomically; dispatchers retry and consumers deduplicate.
- [ ] Inbox dedup scopes by consumer/event inside transactions with domain updates where applicable.
- [ ] Outboxes/inboxes keep raw credentials, full PII, and signed URLs out of logs/DLQs.
- [ ] Ledger TTLs align separately from domain invariants so cleanup never reopens unauthorized replays.

### 28.4. External effects and workers

- [ ] Extent of external provider idempotency/lookup support **verified against actual contracts**.
- [ ] Provider idempotency keys remain stable per business intent across retries/crashes.
- [ ] Timeouts/unknown responses never count as failures; controlled reconciliation and manual resolution exist.
- [ ] DB transaction locks are never held across external provider network calls.
- [ ] Job workers authenticate workload identity and verify grants per job/action/tenant/resource/expiry.
- [ ] Leases/job ownership include recovery; fencing enforced at side-effect destinations where needed.
- [ ] Stale workers cannot overwrite outputs/state after a new owner takes over.
- [ ] Broker retries, redeliveries, DLQ requeues, and message replays never duplicate external effects.
- [ ] Webhooks verify raw body/MAC/signature/timestamp/event ID per protocol before state mutation.
- [ ] Command replays rebuilding projections never call providers or resend notifications unintentionally.

### 28.5. Multi-region, failures, and authorization

- [ ] In active-active/multi-region setups, atomic claims/unique ownership verified across partitions/failovers.
- [ ] Eventually consistent local caches are never treated as global uniqueness guarantees.
- [ ] Sequence/epoch policies clearly define stale, out-of-order, and reset/reinstall behavior.
- [ ] Function-level and resource-level AuthZ execute prior to side effects, including duplicate-result reads.
- [ ] Approval, separation of duties, and revocation semantics evaluated at proper points.
- [ ] Tokens with wrong issuer/audience/subject/TTL rejected despite matching idempotency keys.
- [ ] Dedup/Policy Service outages create no fail-open paths.
- [ ] Client/proxy retry policies preserve keys per intent, apply backoff, and handle unknown outcomes cleanly.
- [ ] Backup restores and event replays reconcile with providers/outboxes/inboxes before executing side effects.
- [ ] Metrics/audit record attempts, dedup decisions, business outcomes, and provider refs without secrets.

### 28.6. Testing and operations

- [ ] Negative tests cover concurrent same-key/same-payload, same-key/different-payload, and cross-principal/tenant/action.
- [ ] Positive tests cover valid retries and permitted second intents.
- [ ] Tests cover post-expiry/TTL replays and post-revocation/grant-expiry replays.
- [ ] Tests cover bad HMAC/signatures, duplicate nonces, stale/future timestamps, old sequences, and wrong audiences.
- [ ] Tests cover broker redelivery, outbox republishing, worker crashes/restarts, and external unknown outcomes.
- [ ] Fault injection covers crashes before/after DB commit, broker ACK, and provider responses.
- [ ] Multi-instance/multi-region consistency tests run if topology uses them, not just single-Map unit tests.
- [ ] Tests confirm zero side effects on AuthZ DENY or dedup store outages.
- [ ] Tests verify legacy routes/GraphQL/queues/CLI cannot bypass domain enforcement.
- [ ] Alerts exist for stuck PROCESSING, reconciliation backlogs, provider mismatches, and abnormal replay rates.
- [ ] Runbooks exist for duplicate-effect incidents and approved compensation workflows.
- [ ] ADR documents trade-offs, owners, scoped exactly-once definitions, retention, and residual risks.

## 29. Self-assessment questions

1. How does command replay differ from legitimate retries?
2. Why can a request with valid TLS, JWT, or HMAC still be replayed?
3. Does function-level authorization prevent an authorized command from repeating? What more is needed?
4. Which types of replays do nonces and timestamps prevent, and what do they leave unsolved?
5. Why does a timestamp inside a 5-minute window **not** prove a message processed only once?
6. When should an idempotency key be created and how should it persist across retries?
7. How do Request ID, Command ID, and Business Resource ID differ?
8. If the same key arrives with altered amount/currency/recipient, what should the server do?
9. Why must tenant/principal/action bind into the ledger namespace?
10. Should a caller knowing someone else's idempotency key be able to view their refund outcome?
11. Is a unique key alone enough to keep two separate refund intents under an aggregate cap?
12. How do at-most-once, at-least-once, and effectively-once business outcomes differ?
13. Why doesn't a broker's exactly-once setting guarantee a payment provider is called only once?
14. Why is `SELECT key exists` before side effects insufficient under concurrent requests?
15. What do unique constraints/transactions protect, and what external provider effects don't they protect?
16. Why should ledger statuses distinguish PROCESSING, COMPLETED, and NEEDS_RECONCILIATION?
17. For DB-only operations, what is gained by committing business state and ledger completion together?
18. How do outboxes and inboxes differ in purpose? Why can dispatchers still publish duplicates?
19. If a worker calls a provider successfully and crashes before ACK, what happens on redelivery?
20. Why is retrying a provider with a **new key** after timeout dangerous?
21. If a provider lacks idempotency or lookup, can you promise "exactly one refund"?
22. Should a valid HMAC with an already-processed event ID trigger a new state transition?
23. Why verify webhooks over **raw bytes** per exact protocol?
24. Is a webhook timestamp omitted from signatures trustworthy for anti-replay?
25. What is nonce poisoning, and how does scoping nonces by issuer/subject/audience help?
26. How does clock drift affect replay windows? Is failing open on clock errors reasonable?
27. What problems arise for business idempotency when hashing two JSON payloads with reordered keys?
28. Why are duplicate JSON fields or differing canonicalization between verifier and executor dangerous?
29. What do per-device sequence numbers solve? How do epochs help on device resets?
30. Does a document's version replace publication authorization/approval?
31. Does an expired lease automatically block a paused worker that wakes up? Where must fencing be enforced?
32. If an object store/provider ignores fencing tokens, what else limits duplicate effects?
33. Why do two active-active Redis caches across regions fail to guarantee global unique claims?
34. During split-brain, why can pausing side effects be safer than accepting both writers?
35. Should replaying events to rebuild projections call providers to send payments again?
36. Why doesn't completing a command before revocation authorize caching/serving its result forever?
37. Must TTLs for nonces, ledgers, inboxes, provider keys, and business states all match?
38. How can a backup restore make an already-executed command "disappear" from a local ledger?
39. Which **business/provider side effects** must concurrency tests inspect beyond HTTP status?
40. Name four crash/fault injection points needed to prove replay safety.
41. When the idempotency store fails, why must commands never default to "new"?
42. If a user genuinely wants to resend an email a second time, should that model as a retry or a new intent?
43. When duplicate refunds are detected, which sources of truth must be reconciled?
44. Which provider, consistency, authorization, and residual-risk assumptions belong in an anti-replay ADR?

**Remember:** **Command replay defense** protects the **intent and correctness of side effects** against resent, delayed, or concurrent messages. TLS/HMAC/signatures authenticate and guard content without stopping replays; nonces/timestamps/sequences establish freshness; and **durable ledgers, unique constraints, transactions, business state machines, outboxes/inboxes, provider idempotency, reconciliation, and fencing** control outcomes. Combine **tenant/action/resource AuthN/AuthZ, fail-secure design, least privilege, data minimization, and concurrency/crash negative tests** so every command yields strictly the business effects permitted by policy — even amid retries, redeliveries, or deliberate attacker replays.
